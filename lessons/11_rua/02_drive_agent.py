#!/usr/bin/env python3
"""Bonus (RUA) 2: a driving agent. The model sees the head camera and the lidar summary and has three motion tools.

    ./scripts/robotworld drive camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
    ./scripts/robotworld exec python lessons/11_rua/02_drive_agent.py "Find the stand with three cups and stop in front of it."
    ./scripts/robotworld exec python lessons/11_rua/02_drive_agent.py --no-scan "..."     # camera only (compare)

No map, no Nav2, no place names: the model has to look, turn, and approach. The safety guard in robot_tools.py
stops a move before the robot body reaches an obstacle, whatever the model asked for.
"""
import argparse
import math
import os
import sys

import cv2
import numpy as np
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent import run  # noqa: E402
from robot_tools import FRONT, MAX_MOVE, MAX_TURN, Robot  # noqa: E402

SYSTEM = f"""You control a mobile robot in an exhibition booth through tools. You see the image of its head camera
(1.1 m above the floor, looking forward and slightly down, 60 deg vertical field of view) after every tool call.
Rules:
- Call exactly one tool per turn. Before each call, say in one short sentence what you see and why you choose it.
- move(distance_m): straight, + forward / - backward, at most {MAX_MOVE} m per call. rotate(angle_deg): in place,
  + left (counter-clockwise) / - right, at most {MAX_TURN:.0f} deg per call. Tool results report what really happened.
- A safety guard stops a move when an obstacle is close; you cannot override it. If it stops you short of the goal,
  that is as close as the robot can get in that direction.
- The image is 640 px wide and covers about 75 deg: the centre column is straight ahead, and 100 px to the side is
  about 12 deg. To face something, rotate by its angle from the centre column (left of centre = positive).
- Look before you drive: if the target is not in the image, rotate in steps of about 60 deg until you see it.
  Never drive further when the target is not in the newest image; the booth is only a few metres wide.
- Distances are hard to judge from the image alone; use the lidar numbers when you have them.
- Seeing the target is not arriving. "In front of it" means: the target is centred in the image, the robot faces it,
  and the last move toward it was stopped by the safety guard (or the free distance ahead is under 0.15 m).
- Other things (people, tables, other stands) also stop the guard: check in the image that it is the target you reached.
- When the task is complete, or you are sure it cannot be done, call done and say which evidence you have."""


POINT = """
- point_at(u, v) measures what you point at: name a pixel ON the target (read the rulers) and it answers with the
  angle to turn and the distance. Use it instead of guessing angles and distances from the image, and use it to check
  that the thing right in front of the robot is the target before you call done."""

LOOK = """
- Start with look_around(): several things in the booth look alike (small tables with one cup, display tables).
  Compare all six views, pick the one that matches the WHOLE description, then turn to it with the label's rotate()."""

STAND = (7.65, -1.80)        # worlds/booth.yaml: middle of the drinks stand's front edge; the robot faces it at +90 deg


def check_drinks(robot):
    """Score with the simulator's ground truth (the model never sees this): close to the stand's front edge and facing it."""
    x, y, yaw = robot.pose_truth()
    dist = math.hypot(STAND[0] - x, STAND[1] - y)
    off = abs(math.degrees(math.atan2(math.sin(yaw - math.pi / 2), math.cos(yaw - math.pi / 2))))
    ok = dist < 0.70 and abs(x - STAND[0]) < 0.45 and off < 30
    return f"ground truth: robot centre {dist:.2f} m from the stand's front edge, {off:.0f} deg off facing it -> {'AT the stand' if ok else 'NOT at the stand'}"


def point_at(robot, u, v):
    """Pixel -> 'how far, which way' for driving (the depth image and the camera matrix do the geometry)."""
    p, sentence = robot.locate(u, v)
    if p is None:
        return sentence
    bearing, ground = math.degrees(math.atan2(p[1], p[0])), math.hypot(p[0], p[1])
    return (f"pixel ({u:.0f}, {v:.0f}) is a surface {ground:.2f} m from the robot centre, {abs(bearing):.0f} deg to the "
            f"{'left' if bearing > 0 else 'right'}, {p[2]:.2f} m above the floor. To face it: rotate({bearing:+.0f}). "
            f"The robot body would touch it after about {max(ground - FRONT, 0):.2f} m of driving.")


def look_around(robot, views=6):
    """Turn a full circle in equal steps and hand back all views in one picture, each labelled with the turn
    that would face it. The robot ends where it started."""
    step = 360 // views
    tiles = []
    for k in range(views):
        image, _, _ = robot.frame()
        turn = k * step if k * step <= 180 else k * step - 360
        cv2.rectangle(image, (0, 0), (250, 34), (0, 0, 0), -1)
        cv2.putText(image, f"rotate({turn:+d})", (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2, cv2.LINE_AA)
        tiles.append(image)
        robot.rotate(step)
    sheet = np.vstack([np.hstack(tiles[:views // 2]), np.hstack(tiles[views // 2:])])
    return (f"looked around: {views} views, {step} deg apart, in one picture. The label on each view is the rotate() call "
            "that turns the robot to face that view. The robot is back at its heading from before the call."), sheet


def make_tools(robot, point=False, look=False, scan=True):
    """{name: (description, parameters, function)}"""
    num = {"type": "number"}
    tools = {
        "move": ("Drive straight. + forward, - backward, metres.", {"distance_m": num}, robot.move),
        "rotate": ("Turn in place. + left (counter-clockwise), - right, degrees.", {"angle_deg": num}, robot.rotate),
        "get_scan": ("Lidar: nearest obstacle distance in eight directions and the free distance straight ahead.", {}, robot.get_scan),
    }
    if point:
        tools["point_at"] = ("Depth camera: direction and distance of the surface at pixel (u, v) of the newest image. "
                             "Read u, v from the yellow rulers on the image border.", {"u": num, "v": num},
                             lambda u, v: point_at(robot, u, v))
    if look:
        tools["look_around"] = ("Turn a full circle and get six labelled views in one picture. Use it first, to compare "
                                "everything around the robot before choosing where to go.", {}, lambda: look_around(robot))
    if not scan:
        del tools["get_scan"]
        robot.get_scan = lambda: "(no lidar in this run)"
    return tools


def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--no-scan", action="store_true", help="camera only: remove the get_scan tool")
    ap.add_argument("--point", action="store_true", help="add the point_at tool (depth) and pixel rulers on the image")
    ap.add_argument("--look", action="store_true", help="add the look_around tool (six views in one picture)")
    ap.add_argument("--max-steps", type=int, default=25)
    ap.add_argument("--model", help="default: models.vision in config/llm.yaml")
    ap.add_argument("--no-why", action="store_true", help="do not ask for the 'why' argument (compare)")
    a = ap.parse_args()
    robot = Robot(arm=False)
    tools = make_tools(robot, point=a.point, look=a.look, scan=not a.no_scan)
    try:
        result, steps = run(robot, a.task, tools, SYSTEM + (POINT if a.point else "") + (LOOK if a.look else ""), rulers=a.point, max_steps=a.max_steps, model=a.model, why=not a.no_why)
        print(f"\nthe model says: success={result.get('success')}  {result.get('summary')}\n{len(steps)} tool calls. {robot.pose_text()}")
        print(check_drinks(robot))
    except Exception:
        traceback.print_exc()                 # os._exit below would swallow it
    finally:
        robot.stop()
        os._exit(0)


if __name__ == "__main__":
    main()
