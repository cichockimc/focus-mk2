"""Punkty 3D przy ustalonych kamerach (reference/cameras.json) oraz kamery zdjęć, które nie mają własnych kół w kadrze.

Kamery widoków z kołami pochodzą ze wspólnego dopasowania obrysów (tools/fit_joint.py) i są tu stałe.
Wynik: reference/reconstruction.json (punkty) i uzupełnione reference/cameras.json.
python tools/triangulate.py [widoki do wyznaczenia, np. ER]
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools")); sys.path.insert(0, str(ROOT / "generator"))
from bundle import Problem, project, rodrigues
from silhouette import Camera, load_cameras, save_cameras

data = json.loads((ROOT / "reference" / "landmarks.json").read_text())
free_views = sys.argv[1:]
cams = load_cameras()
state = json.loads((ROOT / "reference" / "fit_state.json").read_text())
pr = Problem(data)
p = pr.initial()
for v in pr.views:
    if v in cams and v not in free_views:
        i = pr.cam0 + 9 * pr.views.index(v); p[i:i + 9] = cams[v].p
for c in pr.cars:                     # środek koła: średnia z widoków danego egzemplarza
    z = [state["zc"][v] for v in pr.views if pr.car[v] == c and v in state["zc"]]
    i = 2 * pr.cars.index(c); p[i] = 0.299; p[i + 1] = np.mean(z) if z else 0.865
mask = np.zeros(pr.n, bool)
for name in pr.names:
    mask[pr.slices[name]] = True
for v in free_views:
    i = pr.cam0 + 9 * pr.views.index(v); mask[i:i + 9] = True


def res(q):
    x = p.copy(); x[mask] = q
    return pr.residuals(x)


out = least_squares(res, p[mask], loss="soft_l1", f_scale=2.0, x_scale="jac", max_nfev=800)
p[mask] = out.x
rep = pr.report(p)
for v in free_views:
    i = pr.cam0 + 9 * pr.views.index(v); cams[v] = Camera(p[i:i + 9], tuple(pr.size[v]))
save_cameras(cams)
(ROOT / "reference" / "reconstruction.json").write_text(json.dumps(rep, indent=1))
for v, c in rep["views"].items():
    worst = sorted(c["err_px"].items(), key=lambda kv: -kv[1])[:4]
    print(f"{v}: f={c['focal_px']:.0f} poz={np.round(c['camera_position_m'], 2).tolist()} rms={c['rms_px']:.1f}px n={c['n']} najgorsze: {worst}")
for n, q in rep["points"].items():
    if not n.endswith("_L"):
        print(f"  {n:22s} {np.round(q['xyz'], 3).tolist()}  {q['views']}")
