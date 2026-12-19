#!/usr/bin/env python3
"""Bonus (RUA) 3: an arm agent. The model points at a pixel, a tool turns it into a 3D point, and the model moves the hand.

    ./scripts/robotworld start spawn:=drinks rviz:=false camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
    ./scripts/robotworld exec python lessons/11_rua/03_arm_agent.py "Pick up the blue cup and hold it in the carry pose."

There is no pick skill here and no object detector: locate(u, v) only converts a pixel the model chose into
metres (depth image), move_hand / move_hand_by go through MoveIt (collision-checked), and the gripper reports
whether it closed on something.
"""
import argparse
import os
import sys
import time
import traceback

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent import ruler, run  # noqa: E402
from robot_tools import REACH, Robot  # noqa: E402

SYSTEM = f"""You control a mobile robot with two arms through tools. You see the image of its head camera after every
tool call; the yellow rulers on the image border give pixel coordinates (u to the right, v down, 640 x 480).
Robot frame (all positions, metres): x forward, y left, z up, origin on the floor under the robot centre.
Rules:
- Call exactly one tool per turn. Before each call, say in one short sentence what you see and why you choose it.
- locate(u, v) converts a pixel of the NEWEST image into a 3D point of the visible surface. Read u, v from the rulers
  every time: after the base or an arm has moved, objects are at other pixels. The result names the colour of the pixel
  and returns the image with a red cross where you pointed; if the cross is not on the object, point again.
  For a cup, point at the middle of its side; the cup centre is about 0.025 m further in x than that surface point.
- The hand point (TCP) is between the fingertips; fingers point forward and stay horizontal. The left arm reaches
  y > -0.10, the right arm y < +0.10. Allowed targets: x {REACH['x']}, z {REACH['z']}.
- Grasp height: the fingers must close around the body of the object, not above it. For a cup standing on a table,
  locate a point of the table top right beside the cup to get the table height, and grasp 0.045 m above that.
- To grasp: open the gripper, move_hand to about 0.10 m before the object (smaller x) at the grasp height,
  then move_hand_by straight forward so the hand point is at the object centre, then close the gripper.
  The gripper result tells you whether it holds something. Then lift straight up before moving away.
- The table top must not be touched: keep the hand point at least 0.04 m above it when nothing is held.
- move(distance_m) drives the base (+ forward); it works only while both arms are in a drive pose
  (transport or carry). A safety guard stops it close to obstacles. Objects on a table are in reach (x under 0.60)
  only when the robot stands right at the table: drive forward until the guard stops the robot, then use the arms.
- When the task is complete, or you are sure it cannot be done, call done."""


def heights(robot):
    """Height of every object in the simulator (truth), to score the run afterwards."""
    end = time.monotonic() + 5.0
    while robot.objects is None and time.monotonic() < end:
        time.sleep(0.1)
    return {n: o.position.z for n, o in zip(robot.object_names, robot.objects or [])}


def colour_name(bgr):
    """Rough colour word for a pixel, so the model can check that it pointed at what it meant."""
    h, sat, val = (int(c) for c in cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2HSV)[0, 0])
    if sat < 50:
        return "white" if val > 190 else "grey" if val > 80 else "black"
    for limit, name in ((8, "red"), (22, "orange"), (35, "yellow"), (85, "green"), (130, "blue"), (150, "purple"), (172, "pink")):
        if h <= limit:
            return name
    return "red"


def locate(robot, u, v):
    """robot.locate plus feedback about the pixel itself: its colour in words, and the image with a cross on it."""
    point, sentence = robot.locate(u, v)
    image = robot.seen["head_camera"][0]
    u, v = int(round(u)), int(round(v))
    if not (0 <= u < image.shape[1] and 0 <= v < image.shape[0]):
        return sentence
    colour = colour_name(image[max(v - 1, 0):v + 2, max(u - 1, 0):u + 2].reshape(-1, 3).mean(axis=0))
    marked = ruler(image)
    cv2.drawMarker(marked, (u, v), (0, 0, 255), cv2.MARKER_CROSS, 26, 2)
    cv2.circle(marked, (u, v), 14, (0, 0, 255), 1)
    return f"{sentence}. The pixel is {colour}; the red cross in the returned picture shows where you pointed.", marked


def make_tools(robot):
    """{name: (description, parameters, function)}"""
    num, side = {"type": "number"}, {"type": "string", "enum": ["left", "right"]}
    return {
        "locate": ("Pixel (u, v) of the current image -> 3D point (x, y, z) in the robot frame, from the depth image.",
                   {"u": num, "v": num}, lambda u, v: locate(robot, u, v)),
        "move_hand": ("Plan a collision-free motion of the hand point to (x, y, z) in the robot frame.",
                      {"side": side, "x": num, "y": num, "z": num}, robot.move_hand),
        "move_hand_by": ("Move the hand point in a straight line by (dx, dy, dz) metres, at most 0.20 per axis.",
                         {"side": side, "dx": num, "dy": num, "dz": num}, robot.move_hand_by),
        "gripper": ("Open or close a gripper.", {"side": side, "action": {"type": "string", "enum": ["open", "close"]}}, robot.gripper),
        "arm_pose": ("Move an arm to a named pose: transport (driving, hand low), ready, carry (holding a cup upright, close to the body).",
                     {"side": {"type": "string", "enum": ["left", "right", "both"]},
                      "name": {"type": "string", "enum": ["transport", "ready", "carry"]}}, robot.arm_pose),
        "move": ("Drive the base straight. + forward, - backward, metres.", {"distance_m": num}, robot.move),
    }


def main():
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("--max-steps", type=int, default=30)
    ap.add_argument("--model", help="default: models.vision in config/llm.yaml")
    a = ap.parse_args()
    robot = Robot(arm=True)
    before = heights(robot)
    tools = make_tools(robot)
    try:
        result, steps = run(robot, a.task, tools, SYSTEM, rulers=True, max_steps=a.max_steps, model=a.model)
        print(f"\nthe model says: success={result.get('success')}  {result.get('summary')}\n{len(steps)} tool calls.")
        after = heights(robot)                                   # ground truth; the model never sees this
        print("ground truth: " + ", ".join(f"{n} {'lifted' if after[n] - before[n] > 0.03 else 'fell' if after[n] - before[n] < -0.03 else 'not lifted'} "
                                           f"({(after[n] - before[n]) * 100:+.0f} cm)" for n in before))
    except Exception:
        traceback.print_exc()                 # os._exit below would swallow it
    finally:
        robot.stop()
        os._exit(0)


if __name__ == "__main__":
    main()
