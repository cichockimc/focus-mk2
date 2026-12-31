"""Kamera kontrolna spoza zdjęć: python tools/free_cam.py nazwa ex ey ez tx ty tz [f=1400] [W=1400] [H=1000] -> out/camera_<nazwa>.json"""
import json, sys
from pathlib import Path
import numpy as np
from car_model_toolkit.vision import _three_matrices
name = sys.argv[1]; e = np.array(sys.argv[2:5], float); t = np.array(sys.argv[5:8], float)
f = float(sys.argv[8]) if len(sys.argv) > 8 else 1400.0; W = int(sys.argv[9]) if len(sys.argv) > 9 else 1400; H = int(sys.argv[10]) if len(sys.argv) > 10 else 1000
z = t - e; z /= np.linalg.norm(z); x = np.cross(z, [0, 1, 0]); x /= np.linalg.norm(x); y = np.cross(z, x)
R = np.stack([x, y, z]); tt = -R @ e; K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1.0]])
view, proj = _three_matrices(W, H, K, R, tt, 0.01, 1000.0)
out = Path(__file__).resolve().parent.parent / "out" / f"camera_{name}.json"
out.write_text(json.dumps({"width": W, "height": H, "near": 0.01, "far": 1000.0, "K": K.tolist(), "R": R.tolist(), "t": tt.tolist(), "viewMatrix": view, "projectionMatrix": proj, "focal_px": f}, indent=1))
