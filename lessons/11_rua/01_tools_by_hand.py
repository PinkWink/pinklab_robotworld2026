#!/usr/bin/env python3
"""Bonus (RUA) 1: call the robot's tools by hand, without any LLM. What the agent will read is what you read here.

    ./scripts/robotworld drive spawn:=drinks camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
    ./scripts/robotworld exec python lessons/11_rua/01_tools_by_hand.py                 # the sequence below
    ./scripts/robotworld exec python lessons/11_rua/01_tools_by_hand.py move 0.3        # one tool
    ./scripts/robotworld exec python lessons/11_rua/01_tools_by_hand.py rotate -90
    ./scripts/robotworld exec python lessons/11_rua/01_tools_by_hand.py locate 320 410
"""
import os
import sys

import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from robot_tools import Robot  # noqa: E402


def main():
    sys.stdout.reconfigure(line_buffering=True)
    robot = Robot(arm=False)
    args = sys.argv[1:]
    try:
        if not args:
            image, _, meta = robot.frame()
            cv2.imwrite("artifacts/rua_head.jpg", image)
            print(f"look     -> artifacts/rua_head.jpg ({meta['width']}x{meta['height']}, sim time {meta['sim_time']:.1f} s)")
            print("get_scan ->", robot.get_scan())
            print("rotate   ->", robot.rotate(30))
            print("rotate   ->", robot.rotate(-30))
            print("move     ->", robot.move(0.3))
            print("move     ->", robot.move(2.0))          # asks for more than one call allows, and the stand is in the way
            print("get_scan ->", robot.get_scan())
            print("move     ->", robot.move(-0.5))
        elif args[0] == "locate":
            robot.frame()
            print(robot.locate(float(args[1]), float(args[2]))[1])
        else:
            print(getattr(robot, args[0])(*[float(a) for a in args[1:]]))
    finally:
        robot.stop()
        os._exit(0)


if __name__ == "__main__":
    main()
