"""Zdjęcia pomocnicze: kamera z punktów modelu zaznaczonych na zdjęciu, potem rzut wybranych pikseli na poszycie.

Służy do detali, których nie ma na zdjęciach użytych do kształtu (np. czujniki parkowania z egzemplarza D).
Wejście: reference/aux_views.json. Wynik: reference/aux_points.json (położenia na poszyciu: xyz, strona, parametry u, v).
Kamera jest liczona z punktów o znanym położeniu 3D (reference/reconstruction.json, środki kół); model się nie zmienia.
Użycie: python tools/aux_view.py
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
from silhouette import Camera
from photo_features import Mapper

spec = json.loads((ROOT / "reference" / "aux_views.json").read_text())
rec = json.loads((ROOT / "reference" / "reconstruction.json").read_text())["points"]
body = Body()
out = {"note": "Punkty przeniesione ze zdjęć pomocniczych na poszycie (tools/aux_view.py).", "views": {}, "points": {}}
for vn, q in spec.items():
    if vn == "note":
        continue
    W, H = q["size"]
    names = [n for n in q["points"] if n in rec]
    X = [rec[n]["xyz"] for n in names]; UV = [q["points"][n] for n in names]
    for key, x in (("front", AXLE), ("rear", -AXLE)):
        for side, sg in (("L", -1.0), ("R", 1.0)):
            if f"{key}_{side}" in q.get("wheels", {}):
                X.append([x, raw.AXLE_Y, sg * 0.865]); UV.append(q["wheels"][f"{key}_{side}"]); names.append(f"koło {key}_{side}")
    X = np.array(X, float); UV = np.array(UV, float)
    best = None
    for f0 in (1200.0, 2000.0, 3200.0):
        K = np.array([[f0, 0, W / 2], [0, f0, H / 2], [0, 0, 1.0]])
        ok, rv, tv = cv2.solvePnP(X, UV, K, None, flags=cv2.SOLVEPNP_EPNP)
        p0 = np.concatenate([[f0, W / 2, H / 2], rv.ravel(), tv.ravel()])
        res = lambda p: np.concatenate([(Camera(p, (W, H)).project(X)[0] - UV).ravel(), [(p[1] - W / 2) / 8, (p[2] - H / 2) / 8]])
        r = least_squares(res, p0, x_scale=[100, 10, 10, 0.01, 0.01, 0.01, 0.05, 0.05, 0.2], loss="soft_l1", f_scale=6.0)
        if best is None or r.cost < best.cost:
            best = r
    cam = Camera(best.x, (W, H))
    e = np.linalg.norm(cam.project(X)[0] - UV, axis=1)
    print(f"{vn}: f={cam.p[0]:.0f} poz={np.round(-cam.R.T @ cam.t, 2).tolist()} rms={np.sqrt((e ** 2).mean()):.1f} px (n={len(X)})")
    for n, d in zip(names, e):
        print(f"   {n:24s} {d:5.1f} px")
    out["views"][vn] = {"camera": cam.to_json(), "rms_px": round(float(np.sqrt((e ** 2).mean())), 1), "source": q.get("source", "")}
    mp = Mapper(body, cam)
    for name, px in q.get("project", {}).items():
        par = mp.lookup(np.array([px], float))[0]
        if not np.isfinite(par[0]):
            print(f"   {name}: piksel nie trafia w poszycie"); continue
        P = body.point(np.array(par[0]), np.array(par[1]), par[2])
        out["points"][name] = {"view": vn, "px": px, "u": round(float(par[0]), 4), "v": round(float(par[1]), 4), "side": "R" if par[2] > 0 else "L", "xyz": np.round(P, 4).tolist()}
        print(f"   {name:24s} -> x={P[0]:+.3f} y={P[1]:.3f} z={P[2]:+.3f}")
(ROOT / "reference" / "aux_points.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
