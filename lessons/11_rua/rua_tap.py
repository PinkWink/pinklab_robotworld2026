"""Bonus (RUA): camera handler that hands the newest camera frames to a process outside the simulator.

The simulator has no ROS image topics (cameras are rendered in-process), so an agent in another terminal
cannot subscribe to an image. This handler keeps the usual pipeline (ArUco docking markers, truth labels,
FMS streaming) and additionally writes, for every rendered camera, into /dev/shm/robotworld_rua:

    <camera>.jpg         colour image
    <camera>_depth.npy   float32 depth in metres (optical Z), inf where nothing was hit
    meta.json            per camera: sim_time, width, height, K (3x3), T_base_optical (4x4, optical -> base_footprint)

Files are replaced atomically, so a reader never sees half a file. Start the simulator with:

    ./scripts/robotworld drive camera_handler:=lessons/11_rua/rua_tap.py:RuaTap camera_size:=640x480
"""
import json
import math
import os
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "fms"))
from frame_tap import FmsPipeline  # noqa: E402  (the default handler of this repository)

FRAMES = Path(os.environ.get("ROBOTWORLD_RUA_FRAMES", "/dev/shm/robotworld_rua"))


def replace(path, write):
    """Write through a temporary file, then rename: the reader gets the old file or the new one, never a mix."""
    tmp = path.with_name("." + path.name)
    write(tmp)
    os.replace(tmp, path)


class RuaTap(FmsPipeline):
    def setup(self, context):
        super().setup(context)
        self.physics = context.physics
        FRAMES.mkdir(parents=True, exist_ok=True)

    def base_from_world(self):
        """4x4 transform world -> base_footprint (the robot's planar pose, z = 0)."""
        x, y, yaw = self.physics.pose()
        c, s = math.cos(yaw), math.sin(yaw)
        world_from_base = np.array([[c, -s, 0, x], [s, c, 0, y], [0, 0, 1, 0], [0, 0, 0, 1]])
        return np.linalg.inv(world_from_base)

    def __call__(self, frames):
        super().__call__(frames)
        base_from_world = self.base_from_world()
        meta = {}
        for name, frame in frames.items():
            bgr = cv2.cvtColor(frame.rgb, cv2.COLOR_RGB2BGR)
            replace(FRAMES / f"{name}.jpg", lambda p: cv2.imwrite(str(p), bgr, [cv2.IMWRITE_JPEG_QUALITY, 90]))
            if frame.depth_m is not None:
                replace(FRAMES / f"{name}_depth.npy", lambda p: np.save(open(p, "wb"), frame.depth_m))
            meta[name] = dict(sim_time=frame.sim_time, width=frame.rgb.shape[1], height=frame.rgb.shape[0],
                              K=frame.K.tolist(), T_base_optical=(base_from_world @ frame.T_world_optical).tolist())
        replace(FRAMES / "meta.json", lambda p: p.write_text(json.dumps(meta)))
