#!/usr/bin/env python3
"""Bonus (RUA) 4: the same tools for an agent that lives outside this program (for example a coding agent in a terminal).

    ./scripts/robotworld exec python lessons/11_rua/04_tool_server.py drive      # or: arm   (keeps running)
    ./scripts/robotworld exec python lessons/11_rua/04_tool_server.py call move distance_m=0.5
    ./scripts/robotworld exec python lessons/11_rua/04_tool_server.py call done

The server holds the robot (odometry start, held objects) between calls. Each call prints the tool result and
writes the image the agent should look at next to /dev/shm/robotworld_rua/agent_view.jpg (and tool_view.jpg when
the tool returned a picture). Steps are logged like agent.py does: artifacts/rua_runs/<time>_ext/steps.jsonl.
"""
import importlib.util
import json
import os
import sys
import time
import traceback
from pathlib import Path

import cv2

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
BOX = Path("/dev/shm/robotworld_rua")
CMD, OUT = BOX / "call.json", BOX / "result.json"


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def call(argv):
    args = {}
    for pair in argv[1:]:
        k, v = pair.split("=", 1)
        try:
            args[k] = float(v)
        except ValueError:
            args[k] = v
    OUT.unlink(missing_ok=True)
    CMD.write_text(json.dumps({"tool": argv[0], "args": args}))
    while not OUT.exists():
        time.sleep(0.05)
    time.sleep(0.05)
    print(json.loads(OUT.read_text())["result"])


def serve(mode):
    from agent import ruler
    from robot_tools import Robot
    robot = Robot(arm=mode == "arm")
    if mode == "arm":
        m = load("03_arm_agent")
        tools, check = m.make_tools(robot), None
        before = m.heights(robot)
    else:
        m = load("02_drive_agent")
        tools = m.make_tools(robot, point=True)
    log = Path(f"artifacts/rua_runs/{time.strftime('%m%d_%H%M%S')}_ext")
    log.mkdir(parents=True, exist_ok=True)

    def view(step, picture=None):
        image, _, _ = robot.frame()
        shown = ruler(image)
        cv2.imwrite(str(BOX / "agent_view.jpg"), shown)
        cv2.imwrite(str(log / f"step{step:02d}.jpg"), shown)
        (BOX / "tool_view.jpg").unlink(missing_ok=True)
        if picture is not None:
            cv2.imwrite(str(BOX / "tool_view.jpg"), picture)
            cv2.imwrite(str(log / f"step{step:02d}_tool.jpg"), picture)

    view(0)
    print(f"ready ({mode}); tools: {', '.join(tools)}, done. " + robot.get_scan(), flush=True)
    step, t0, last = 0, time.monotonic(), time.monotonic()
    while True:
        if not CMD.exists():
            time.sleep(0.05)
            continue
        request = json.loads(CMD.read_text())
        CMD.unlink()
        step += 1
        name, args = request["tool"], request["args"]
        think, t_tool, picture = time.monotonic() - last, time.monotonic(), None
        if name == "done":
            x = "ground truth: " + (", ".join(f"{n} {(m.heights(robot)[n] - before[n]) * 100:+.0f} cm" for n in before)
                                    if mode == "arm" else m.check_drinks(robot))
            result = f"finished after {step} calls, {time.monotonic() - t0:.0f} s. {x}"
        elif name not in tools:
            result = f"refused: unknown tool {name!r}"
        else:
            try:
                result = tools[name][2](**{k: v for k, v in args.items() if k in tools[name][1]})
            except Exception as error:
                result = f"failed: {type(error).__name__}: {error}"
        if isinstance(result, tuple):
            result, picture = result
        record = dict(step=step, tool=name, args=args, result=result, llm_s=round(think, 1),
                      tool_s=round(time.monotonic() - t_tool, 1), t=round(time.monotonic() - t0, 1))
        with (log / "steps.jsonl").open("a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"[{step:2d}] {name}({args})  agent {think:.1f} s, tool {record['tool_s']:.1f} s -> {result}", flush=True)
        view(step, picture)
        OUT.write_text(json.dumps({"result": result}))
        last = time.monotonic()
        if name == "done":
            robot.stop()
            os._exit(0)


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    try:
        call(sys.argv[2:]) if sys.argv[1] == "call" else serve(sys.argv[1])
    except Exception:
        traceback.print_exc()
        os._exit(1)
