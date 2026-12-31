"""Kamera zdjęcia odłożonego (tył wzorca B) i porównanie z gotowym modelem.

Zdjęcie b_rear.png nie brało udziału w dopasowaniu kształtu ani w obrysowywaniu detali. Tutaj dopasowywana
jest wyłącznie kamera (ogniskowa, punkt główny, położenie): do punktów modelu zaznaczonych na zdjęciu
(reference/heldout_points.json) i do obrysu auta. Model się nie zmienia.
Wynik: reference/heldout.json, out/camera_BR.json. Użycie: python tools/heldout.py
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
import raw
from surface import Body, AXLE
from silhouette import Camera, View
import fit_joint as fj
from car_model_toolkit.vision import _three_matrices

spec = json.loads((ROOT / "reference" / "heldout_points.json").read_text())
rec = json.loads((ROOT / "reference" / "reconstruction.json").read_text())["points"]
W, H = spec["size"]
names = [n for n in spec["points"] if n in rec]
X = np.array([rec[n]["xyz"] for n in names]); UV = np.array([spec["points"][n] for n in names], float)
WX = np.array([[AXLE, raw.AXLE_Y, -0.865], [-AXLE, raw.AXLE_Y, -0.865]]); WUV = np.array([spec["wheels"]["front_L"], spec["wheels"]["rear_L"]], float)

# 1. kamera z samych punktów (start)
best = None
for f0 in (2500.0, 4000.0, 6000.0):
    K = np.array([[f0, 0, W / 2], [0, f0, H / 2], [0, 0, 1.0]])
    ok, rv, tv = cv2.solvePnP(np.vstack([X, WX]), np.vstack([UV, WUV]), K, None, flags=cv2.SOLVEPNP_EPNP)
    p0 = np.concatenate([[f0, W / 2, H / 2], rv.ravel(), tv.ravel()])
    res = lambda p: np.concatenate([(Camera(p, (W, H)).project(np.vstack([X, WX]))[0] - np.vstack([UV, WUV])).ravel(), [(p[1] - W / 2) / 60, (p[2] - H / 2) / 60]])
    r = least_squares(res, p0, x_scale=[100, 10, 10, 0.01, 0.01, 0.01, 0.05, 0.05, 0.2])
    if best is None or r.cost < best.cost:
        best = r
cam = Camera(best.x, (W, H))
e = np.linalg.norm(cam.project(np.vstack([X, WX]))[0] - np.vstack([UV, WUV]), axis=1)
print(f"kamera z punktów: f={cam.p[0]:.0f} poz={np.round(-cam.R.T @ cam.t, 2).tolist()} rms={np.sqrt((e ** 2).mean()):.1f} px")

# 2. doprecyzowanie obrysem gotowej bryły (z czołami) i punktami
view = View("BR", cam, with_photo=True)
meshes = [("Body", P, tri) for P, N, tri in raw.shell(Body(), 130, 6)] + fj.WHEELS
step = np.array([30.0, 10, 10, 2e-3, 2e-3, 2e-3, 0.02, 0.02, 0.05])


def res2(p):
    c = Camera(p, (W, H))
    m = view.render(meshes, c)
    return np.concatenate([fj.robust(view.distances(m)) * 0.5, fj.robust((c.project(X)[0] - UV).ravel(), 6.0, 80.0), ((c.project(WX)[0] - WUV) / 4.0).ravel(),
                           [(p[1] - W / 2) / 4, (p[2] - H / 2) / 4]])        # punkt główny przy środku kadru (zdjęcie nieprzycięte: 3276x2164)


for _ in range(2):
    r = least_squares(res2, view.cam.p, x_scale=step, diff_step=step / np.maximum(np.abs(view.cam.p), 1e-3) * 0.5, max_nfev=50)
    view.cam = Camera(r.x, (W, H)); view.update_ignore()
cam = view.cam
m = view.render([("Body", P, tri) for P, N, tri in raw.shell(Body(), 200, 10)] + fj.WHEELS)
st = view.stats(m); view.overlay(m, ROOT / "out" / "overlay_BR.jpg")
e = np.linalg.norm(cam.project(X)[0] - UV, axis=1); ew = np.linalg.norm(cam.project(WX)[0] - WUV, axis=1)
print(f"kamera końcowa: f={cam.p[0]:.0f} pp=({cam.p[1]:.0f},{cam.p[2]:.0f}) poz={np.round(-cam.R.T @ cam.t, 2).tolist()}")
print("obrys bryły (CPU):", {k: round(v, 3) for k, v in st.items()})
for n, d in list(zip(names, e)) + [("koło przednie L", ew[0]), ("koło tylne L", ew[1])]:
    print(f"  {n:24s} {d:5.1f} px")
out = {"note": "Kamera zdjęcia odłożonego BR dopasowana do gotowego modelu (punkty + obrys). Model nie był zmieniany pod to zdjęcie.",
       "camera": cam.to_json(), "points_px_error": {n: round(float(d), 1) for n, d in zip(names, e)}, "wheels_px_error": [round(float(d), 1) for d in ew],
       "points_rms_px": round(float(np.sqrt((e ** 2).mean())), 1), "silhouette_cpu": st}
(ROOT / "reference" / "heldout.json").write_text(json.dumps(out, indent=1))
vm, pm = _three_matrices(W, H, cam.K, cam.R, cam.t, 0.01, 1000.0)
(ROOT / "out" / "camera_BR.json").write_text(json.dumps({"width": W, "height": H, "near": 0.01, "far": 1000.0, "K": cam.K.tolist(), "R": cam.R.tolist(), "t": cam.t.tolist(),
                                                         "viewMatrix": vm, "projectionMatrix": pm, "focal_px": float(cam.p[0])}, indent=1))
