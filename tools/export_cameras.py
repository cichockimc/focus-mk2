"""Zapisuje kamery z reference/cameras.json w formacie toolkitu (out/camera_<widok>.json dla `npm run render --camera`)
oraz pary punktów 3D-2D dla `cmt calibrate` (out/points_<widok>.json, co czwarty punkt kontrolny).
Punkty 3D: reference/reconstruction.json (triangulacja z co najmniej dwóch zdjęć) i środki kół."""
import json
import sys
from pathlib import Path

import numpy as np
from car_model_toolkit.vision import _three_matrices

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from silhouette import load_cameras

out = ROOT / "out"; out.mkdir(exist_ok=True)
cams = load_cameras()
for v, c in cams.items():
    view, proj = _three_matrices(c.W, c.H, c.K, c.R, c.t, 0.01, 1000.0)
    j = {"width": c.W, "height": c.H, "near": 0.01, "far": 1000.0, "K": c.K.tolist(), "R": c.R.tolist(), "t": c.t.tolist(),
         "viewMatrix": view, "projectionMatrix": proj, "focal_px": float(c.p[0])}
    (out / f"camera_{v}.json").write_text(json.dumps(j, indent=1))
rep = json.loads((ROOT / "reference" / "reconstruction.json").read_text())
for v, q in rep["views"].items():
    pts = []; k = 0
    for name in sorted(q["xyz"]):
        if name.startswith("ground"):
            continue
        base = rep["points"].get(name)
        if base is not None:
            other = rep["points"].get(name[:-2] + ("_L" if name.endswith("_R") else "_R"), {"views": []}) if name[-2:] in ("_R", "_L") else {"views": []}
            if len(set(base["views"]) | set(other["views"])) < 2:
                continue          # punkt z jednego zdjęcia nie ma niezależnego położenia 3D
        k += 1
        p = {"name": name, "xyz": [round(float(c), 4) for c in q["xyz"][name]], "uv": q["uv"][name]}
        if k % 4 == 0:
            p["validation"] = True
        pts.append(p)
    c = cams[v]
    (out / f"points_{v}.json").write_text(json.dumps({"width": c.W, "height": c.H, "principal": [round(float(c.p[1]), 2), round(float(c.p[2]), 2)],
                                                      "focal_px": round(float(c.p[0]), 2), "points": pts}, indent=1))
    print(v, len(pts), "punktów,", sum(1 for p in pts if p.get("validation")), "kontrolnych")
