"""Średnica kołpaka na wzorcu (zdjęcie BF) z obrysu zaznaczonego ręcznie i skalibrowanej kamery.

Okrąg o nieznanym promieniu leży w płaszczyźnie koła (z = const) ze środkiem nad osią przednią.
Dopasowanie: promień, wysokość środka, położenie płaszczyzny w poprzek auta.
Porównanie: kołnierz obręczy 15" ma około 416 mm, 16" około 441 mm (381 lub 406 mm + 2 x 17,5 mm).
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from silhouette import load_cameras

RIM_PX = [[2146, 1309], [2094, 1360], [2060, 1449], [2037, 1557], [2033, 1626], [2040, 1717], [2060, 1786], [2089, 1829], [2103, 1836],
          [2151, 1803], [2186, 1717], [2209, 1626], [2220, 1534], [2214, 1449], [2200, 1386], [2177, 1334]]
cam = load_cameras()["BF"]
uv = np.array(RIM_PX, float)
ang = np.linspace(0, 2 * np.pi, 720, endpoint=False)


def circle(p):
    r, h, zc, x0 = p
    X = np.stack([x0 + r * np.cos(ang), h + r * np.sin(ang), np.full_like(ang, -zc)], 1)
    return cam.project(X)[0]


def res(p):
    c = circle(p)
    d = np.sqrt(((uv[:, None, :] - c[None, :, :]) ** 2).sum(-1)).min(1)
    return np.concatenate([d, [(p[3] - 1.32) / 0.01]])


out = least_squares(res, [0.21, 0.30, 0.87, 1.32])
r, h, zc, x0 = out.x
J = out.jac; cov = np.linalg.inv(J.T @ J) * (out.fun[:-1] ** 2).sum() / max(len(uv) - 4, 1)
rep = {"view": "BF", "cover_diameter_mm": round(2000 * r, 1), "sigma_mm": round(2000 * float(np.sqrt(cov[0, 0])), 1), "centre_height_mm": round(1000 * h, 1),
       "plane_from_centreline_mm": round(1000 * zc, 1), "rms_px": round(float(np.sqrt((out.fun[:-1] ** 2).mean())), 2), "points": len(uv), "rim_px": RIM_PX,
       "reference": {"15 cali": 416, "16 cali": 441}}
(ROOT / "reference" / "wheel_size.json").write_text(json.dumps(rep, indent=1))
print(rep["cover_diameter_mm"], "±", rep["sigma_mm"], "mm; środek", rep["centre_height_mm"], "mm nad jezdnią; płaszczyzna", rep["plane_from_centreline_mm"], "mm od osi auta; rms", rep["rms_px"], "px")
