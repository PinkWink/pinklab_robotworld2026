"""Bonus (RUA): the robot as a set of tools.

Every tool is one blocking Python method that returns a short English sentence: what happened, in which units,
and what to do next when it was refused. The agent (an LLM) only ever sees these sentences and the camera image,
so the wording here is the robot's whole interface.

Safety lives here, not in the LLM: one call moves at most MAX_MOVE metres / MAX_TURN degrees at a fixed speed,
and a forward (backward) move stops by itself when the lidar sees something closer than STOP_FRONT (STOP_BACK).

    robot = Robot(arm=False)        # driving tools only (./scripts/robotworld drive ...)
    robot = Robot(arm=True)         # + arm tools, needs MoveIt (./scripts/robotworld start ...)
"""
import json
import math
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import rclpy
from geometry_msgs.msg import PoseStamped, Twist
from nav_msgs.msg import Odometry
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from tf2_ros import Buffer, TransformException, TransformListener

FRAMES = Path("/dev/shm/robotworld_rua")
MAX_MOVE, MAX_TURN = 1.0, 180.0          # one call: metres, degrees
SPEED, TURN_SPEED = 0.20, 0.5            # m/s, rad/s
FRONT, REAR, HALF_WIDTH = 0.38, 0.38, 0.32   # robot outline from base_footprint (the Nav2 footprint), m
STOP_FRONT, STOP_BACK = 0.05, 0.15       # the guard brakes so that at least this much free distance is left, m
BRAKE = SPEED ** 2 / (2 * 0.45)           # braking distance at the bridge's acceleration limit (0.45 m/s^2)
SECTORS = [("front", 0), ("front_left", 45), ("left", 90), ("back_left", 135),
           ("back", 180), ("back_right", -135), ("right", -90), ("front_right", -45)]
OPEN, CLOSE, EFFORT = 0.044, 0.012, 25.0     # gripper finger positions (m) and force (N), as in skills.yaml
REACH = dict(x=(0.25, 0.75), y=(-0.55, 0.55), z=(0.45, 1.25))   # TCP targets the arm tools accept, base_footprint


class Robot(Node):
    def __init__(self, arm=False):
        if not rclpy.ok():
            rclpy.init()
        super().__init__("rua_robot_tools", parameter_overrides=[Parameter("use_sim_time", value=True)])
        self.cmd = self.create_publisher(Twist, "/cmd_vel", 10)
        self.odom = self.scan = None
        self.seen = {}
        self.create_subscription(Odometry, "/odom", lambda m: setattr(self, "odom", m), 10)
        self.create_subscription(LaserScan, "/scan", lambda m: setattr(self, "scan", m), qos_profile_sensor_data)
        self.truth = None                                  # simulator ground truth: for scoring a run, never shown to the model
        self.create_subscription(PoseStamped, "/ground_truth", lambda m: setattr(self, "truth", m.pose), 10)
        self.tf = Buffer()
        self.tf_listener = TransformListener(self.tf, self, spin_thread=False)
        self.moveit = None
        if arm:
            from warehouse_skills.moveit_client import MoveItClient
            from warehouse_skills.pick_place_server import load_skills, srdf_states
            cfg = load_skills()
            self.arms = cfg["arms"]
            self.moveit = MoveItClient(self, cfg, self.arms)
            self.states = srdf_states()
            # Planning-scene bookkeeping only (the agent never sees these): the course's scene node keeps the cups in
            # MoveIt's world from simulator truth, so a cup in the hand must be re-declared as "attached" or every
            # plan after the grasp starts in collision with it.
            from geometry_msgs.msg import PoseArray
            from mobile_openarm_mujoco.model import load_world
            self.object_names = [o["name"] for o in load_world()["objects"]]
            self.object_size = cfg["objects"]
            self.objects = self.truth = None
            self.held = {}
            self.create_subscription(PoseArray, "/warehouse/object_poses", lambda m: setattr(self, "objects", m.poses), 10)
        self.executor_ = MultiThreadedExecutor(num_threads=4)
        self.executor_.add_node(self)
        threading.Thread(target=self.executor_.spin, daemon=True).start()
        end = time.monotonic() + 20.0
        while (self.odom is None or self.scan is None) and time.monotonic() < end:
            time.sleep(0.1)
        if self.odom is None or self.scan is None:
            raise RuntimeError("no /odom or /scan: is the simulator running? (./scripts/robotworld drive ...)")
        self.laser = self.lookup("laser_link")       # lidar mount in base_footprint: (x, y, z, yaw)
        if arm:
            self.moveit.ready(timeout=60.0)
        self.start = self.pose_odom()

    def close(self):
        self.stop()
        self.executor_.shutdown()
        self.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

    # --- state ---------------------------------------------------------------------------------------
    def lookup(self, frame, timeout=5.0):
        """(x, y, z, yaw) of a robot frame in base_footprint, from TF."""
        end = time.monotonic() + timeout
        while True:
            try:
                t = self.tf.lookup_transform("base_footprint", frame, rclpy.time.Time()).transform
                return t.translation.x, t.translation.y, t.translation.z, 2 * math.atan2(t.rotation.z, t.rotation.w)
            except TransformException:
                if time.monotonic() > end:
                    raise RuntimeError(f"no TF base_footprint <- {frame}") from None
                time.sleep(0.1)

    def scan_points(self):
        """Lidar hits as (x forward, y left) in base_footprint. The lidar is not at the robot centre and its
        zero direction is not the robot's forward direction, so the raw angles must not be used as they are."""
        s = self.scan
        r = np.asarray(s.ranges, dtype=float)
        lx, ly, _, lyaw = self.laser
        a = s.angle_min + s.angle_increment * np.arange(len(r)) + lyaw
        ok = np.isfinite(r)
        return lx + r[ok] * np.cos(a[ok]), ly + r[ok] * np.sin(a[ok])

    def sim_time(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def pose_odom(self):
        p, q = self.odom.pose.pose.position, self.odom.pose.pose.orientation
        return p.x, p.y, 2 * math.atan2(q.z, q.w)

    def pose_truth(self):
        """(x, y, yaw) in the world from the simulator. Only for checking the result after a run."""
        p, q = self.truth.position, self.truth.orientation
        return p.x, p.y, 2 * math.atan2(q.z, q.w)

    def pose_text(self):
        """Pose in the frame of the robot when this program started: x forward, y left (m), heading +left (deg)."""
        x0, y0, yaw0 = self.start
        x, y, yaw = self.pose_odom()
        dx, dy = x - x0, y - y0
        fx = math.cos(yaw0) * dx + math.sin(yaw0) * dy
        fy = -math.sin(yaw0) * dx + math.cos(yaw0) * dy
        heading = math.degrees(math.atan2(math.sin(yaw - yaw0), math.cos(yaw - yaw0)))
        return f"pose since start: x={fx:+.2f} m, y={fy:+.2f} m, heading={heading:+.0f} deg"

    def free(self, direction=0.0, half_width=HALF_WIDTH + 0.03):
        """Free distance (m) from the robot outline to the nearest lidar point in the swept corridor.
        direction 0 = ahead, pi = behind."""
        x, y = self.scan_points()
        if abs(direction) > 1e-6:
            x, y = -x, -y
        ahead = x[(np.abs(y) < half_width) & (x > 0)]
        edge = FRONT if abs(direction) < 1e-6 else REAR
        return float(ahead.min() - edge) if len(ahead) else float("inf")

    # --- observation tools ---------------------------------------------------------------------------
    def frame(self, camera="head_camera", fresh=True, timeout=15.0):
        """(bgr image, depth in metres, meta) of the newest frame; fresh=True waits for one rendered after now."""
        need = self.sim_time() if fresh else -1.0
        end = time.monotonic() + timeout
        while True:
            try:
                meta = json.loads((FRAMES / "meta.json").read_text())[camera]
                if meta["sim_time"] >= need or time.monotonic() > end:
                    image = cv2.imread(str(FRAMES / f"{camera}.jpg"))
                    depth = np.load(FRAMES / f"{camera}_depth.npy")
                    self.seen[camera] = (image, depth, meta)      # locate() answers about this image
                    return image, depth, meta
            except (FileNotFoundError, KeyError, json.JSONDecodeError, ValueError):
                if time.monotonic() > end:
                    raise RuntimeError(f"no frame for {camera}: start the simulator with "
                                       "camera_handler:=lessons/11_rua/rua_tap.py:RuaTap") from None
            time.sleep(0.1)

    def get_scan(self):
        """Lidar as eight directions: nearest distance from the robot centre in each 45 degree sector."""
        x, y = self.scan_points()
        r, a = np.hypot(x, y), np.degrees(np.arctan2(y, x))
        parts = []
        for name, centre in SECTORS:
            v = r[np.abs((a - centre + 180) % 360 - 180) <= 22.5]
            parts.append(f"{name} {v.min():.2f}" if len(v) else f"{name} >20")
        return ("nearest obstacle per direction, metres from the robot centre: " + ", ".join(parts) +
                f". free distance straight ahead of the robot body: {min(self.free(), 20.0):.2f} m")

    def locate(self, u, v, camera="head_camera"):
        """Pixel (u right, v down) of the image last returned by frame() -> 3D point in base_footprint (depth image).
        It answers about the image the caller has seen, not about a newer one."""
        _, depth, meta = self.seen[camera] if camera in self.seen else self.frame(camera)
        u, v = int(round(u)), int(round(v))
        if not (0 <= u < meta["width"] and 0 <= v < meta["height"]):
            return None, f"refused: pixel ({u}, {v}) is outside the {meta['width']}x{meta['height']} image"
        window = depth[max(v - 2, 0):v + 3, max(u - 2, 0):u + 3]
        window = window[np.isfinite(window)]
        if not len(window):
            return None, f"no depth at pixel ({u}, {v}) (nothing within range there)"
        z = float(np.median(window))
        K, T = np.array(meta["K"]), np.array(meta["T_base_optical"])
        p = T @ np.array([(u - K[0, 2]) * z / K[0, 0], (v - K[1, 2]) * z / K[1, 1], z, 1.0])
        return p[:3], (f"pixel ({u}, {v}) is the point x={p[0]:.3f} (forward), y={p[1]:+.3f} (left), z={p[2]:.3f} (up) m "
                       f"in the robot frame; this is the visible surface, {z:.2f} m from the camera")

    # --- driving tools -------------------------------------------------------------------------------
    def publish(self, v, w):
        msg = Twist()
        msg.linear.x, msg.angular.z = float(v), float(w)
        self.cmd.publish(msg)

    def stop(self):
        """Zero velocity, then wait until the base has really stopped (the bridge refuses arm and gripper goals
        while the base is still decelerating)."""
        end = time.monotonic() + 3.0
        while time.monotonic() < end:
            self.publish(0.0, 0.0)
            time.sleep(0.05)
            t = self.odom.twist.twist
            if abs(t.linear.x) < 0.005 and abs(t.angular.z) < 0.005:
                break
        return "stopped. " + self.pose_text()

    def move(self, distance_m):
        """Straight drive, + forward / - backward, measured with wheel odometry."""
        asked = float(distance_m)
        d = max(-MAX_MOVE, min(MAX_MOVE, asked))
        note = "" if d == asked else f" (asked {asked:+.2f}, one call is limited to {MAX_MOVE:.1f} m)"
        sign = 1.0 if d >= 0 else -1.0
        direction, margin = (0.0, STOP_FRONT) if sign > 0 else (math.pi, STOP_BACK)
        x0, y0, _ = self.pose_odom()
        deadline, guard = self.sim_time() + abs(d) / SPEED + 5.0, time.monotonic() + 60.0
        travelled, reason, moved_at = 0.0, "", self.sim_time()
        while self.sim_time() < deadline and time.monotonic() < guard:
            x, y, _ = self.pose_odom()
            now = math.hypot(x - x0, y - y0)
            if now > travelled + 0.002:
                moved_at = self.sim_time()
            travelled = max(travelled, now)
            if travelled >= abs(d) - 0.005:
                break
            free = self.free(direction)
            if free < margin + BRAKE:
                side = "ahead" if sign > 0 else "behind"
                reason = f" stopped by the safety guard: an obstacle is close {side}."
                break
            if self.sim_time() - moved_at > 2.0:
                reason = (" the base did not move: it accepts velocity only while both arms are in a drive pose "
                          "(arm_pose both transport) and no arm motion is running.")
                break
            remaining = abs(d) - travelled
            self.publish(sign * min(SPEED, max(0.04, remaining * 1.5, )), 0.0)
            time.sleep(0.05)
        self.stop()
        x, y, _ = self.pose_odom()
        travelled = math.hypot(x - x0, y - y0)
        if "guard" in reason:
            reason += f" free distance left {side} of the robot body: {max(self.free(direction), 0.0):.2f} m."
        return f"moved {sign * travelled:+.2f} m of {d:+.2f} m{note}.{reason} " + self.pose_text()

    def rotate(self, angle_deg):
        """Turn in place, + left (counter-clockwise) / - right, measured with wheel odometry."""
        asked = float(angle_deg)
        a = max(-MAX_TURN, min(MAX_TURN, asked))
        note = "" if a == asked else f" (asked {asked:+.0f}, one call is limited to {MAX_TURN:.0f} deg)"
        target, sign = math.radians(a), (1.0 if a >= 0 else -1.0)
        yaw_prev, done = self.pose_odom()[2], 0.0
        deadline, guard = self.sim_time() + abs(target) / TURN_SPEED + 5.0, time.monotonic() + 60.0
        moved_at, reason = self.sim_time(), ""
        while self.sim_time() < deadline and time.monotonic() < guard:
            yaw = self.pose_odom()[2]
            step = math.atan2(math.sin(yaw - yaw_prev), math.cos(yaw - yaw_prev))
            if abs(step) > 1e-4:
                moved_at = self.sim_time()
            done, yaw_prev = done + step, yaw
            remaining = abs(target) - sign * done
            if remaining <= math.radians(0.3):
                break
            if self.sim_time() - moved_at > 2.0:
                reason = (" the base did not turn: it accepts velocity only while both arms are in a drive pose "
                          "(arm_pose both transport) and no arm motion is running.")
                break
            self.publish(0.0, sign * min(TURN_SPEED, max(0.08, remaining * 1.5)))
            time.sleep(0.05)
        self.stop()
        return f"rotated {math.degrees(done):+.0f} deg of {a:+.0f} deg{note}.{reason} " + self.pose_text()

    # --- arm tools (need MoveIt) ---------------------------------------------------------------------
    def tcp(self, side):
        return self.lookup(self.arms[side]["tcp_link"])[:3]

    def tcp_text(self, side):
        x, y, z = self.tcp(side)
        return f"{side} hand is at x={x:.3f}, y={y:+.3f}, z={z:.3f} m"

    def sides(self, side):
        return ["left", "right"] if side == "both" else [side]

    def arm_pose(self, side, name):
        """Named joint pose: transport (driving), ready, carry (holding a cup upright)."""
        from warehouse_skills.moveit_client import SkillError
        try:
            for s in self.sides(side):
                if name not in self.states[s]:
                    return f"refused: unknown pose {name!r}; use one of transport, ready, carry"
                self.moveit.move_named(s, name, self.states)
        except SkillError as e:
            return f"failed: {e}. " + "; ".join(self.tcp_text(s) for s in self.sides(side))
        return f"{side} arm is in the {name} pose. " + "; ".join(self.tcp_text(s) for s in self.sides(side))

    def check_reach(self, side, x, y, z):
        for axis, value in zip("xyz", (x, y, z)):
            lo, hi = REACH[axis]
            if not lo <= value <= hi:
                return f"refused: {axis}={value:.3f} is outside the allowed range {lo} .. {hi} m (robot frame)"
        if (side == "left" and y < -0.10) or (side == "right" and y > 0.10):
            return f"refused: y={y:+.3f} is on the other side of the body; use the {'right' if side == 'left' else 'left'} arm"
        return ""

    def move_hand(self, side, x, y, z):
        """Plan (collision-free, joint space) and move the hand to a point; fingers forward, horizontal."""
        from warehouse_skills.moveit_client import SkillError, make_pose
        refusal = self.check_reach(side, x, y, z)
        if refusal:
            return refusal
        try:
            self.moveit.move_pose(side, make_pose((x, y, z)))
        except SkillError as e:
            return f"failed: {e}. {self.tcp_text(side)}"
        hx, hy, hz = self.tcp(side)
        return f"moved. {self.tcp_text(side)} (error {math.dist((hx, hy, hz), (x, y, z)) * 1000:.0f} mm)"

    def move_hand_by(self, side, dx, dy, dz):
        """Straight-line move of the hand relative to where it is now (each axis at most 0.20 m)."""
        from warehouse_skills.moveit_client import SkillError, make_pose
        if max(abs(dx), abs(dy), abs(dz)) > 0.20:
            return "refused: one straight move is limited to 0.20 m per axis"
        x, y, z = self.tcp(side)
        try:
            fraction = self.moveit.move_cartesian(side, [make_pose((x + dx, y + dy, z + dz))])
        except SkillError as e:
            return f"failed: {e}. {self.tcp_text(side)}"
        return f"followed {fraction * 100:.0f} % of the straight line. {self.tcp_text(side)}"

    def object_in_hand(self, side, within=0.06):
        """(name, how far its centre is below the hand) of the simulator object within `within` metres of the hand
        (truth; bookkeeping only)."""
        if self.objects is None or self.truth is None:
            return None, 0.0
        p, q = self.truth.position, self.truth.orientation
        yaw = 2 * math.atan2(q.z, q.w)
        hx, hy, hz = self.tcp(side)
        wx, wy = p.x + math.cos(yaw) * hx - math.sin(yaw) * hy, p.y + math.sin(yaw) * hx + math.cos(yaw) * hy
        best = min(zip(self.object_names, self.objects),
                   key=lambda o: math.dist((o[1].position.x, o[1].position.y, o[1].position.z), (wx, wy, hz)))
        d = math.dist((best[1].position.x, best[1].position.y, best[1].position.z), (wx, wy, hz))
        return (best[0], hz - best[1].position.z) if d < within else (None, 0.0)

    def gripper(self, side, action):
        """open | close. Closing on a cup stalls before the fingers meet: that is a grasp."""
        from warehouse_skills.moveit_client import SkillError
        if action == "close" and side in self.held and self.object_in_hand(side)[0] == self.held[side]:
            return f"{side} gripper is already closed and still holding something."     # closing again would report nothing new
        try:
            r = self.moveit.gripper(side, OPEN if action == "open" else CLOSE, EFFORT)
        except SkillError as e:
            return f"failed: {e}"
        gap = r.position * 2000
        if action == "open":
            if side in self.held:
                self.moveit.detach(side, self.held.pop(side))
            return f"{side} gripper open, gap {gap:.0f} mm"
        held = r.stalled and r.position > CLOSE + 0.003
        name, below = self.object_in_hand(side) if held else (None, 0.0)
        if name:
            w, d, h = self.object_size[name]["size"]
            self.moveit.attach(side, name, [h - 0.01, d, w], below_tcp=below)     # 1 cm short: it stands on the table
            self.held[side] = name
        return (f"{side} gripper closed and stopped at a gap of {gap:.0f} mm: " +
                ("it is holding something." if held else "it closed on nothing (the gap of an empty hand is 24 mm)."))
