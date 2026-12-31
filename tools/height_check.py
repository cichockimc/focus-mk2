"""Wysokość auta z pomiaru na zdjęciach: 1454 mm (homologacja CH wersji sprzed liftu) czy 1497 mm (dane Forda)?

Dla kilku wysokości kandydujących część nadwozia powyżej linii barku jest skalowana tak, żeby dach miał
zadaną wysokość. Kamery są dopasowywane od nowa do każdego wariantu (koła, obrys, punkty), po czym
mierzona jest odległość obrysu dachu modelu od obrysu dachu na zdjęciu. Wysokość, przy której ta odległość
przechodzi przez zero, to wynik pomiaru z danego zdjęcia.
Wynik: reference/height_check.json. Użycie: python tools/height_check.py
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
import fit_joint as fj
from silhouette import Camera, View, load_cameras
from surface import Body

CANDIDATES = [1454, 1475, 1497, 1510, 1525]
Y0 = 1.05                      # poniżej tej wysokości nadwozie zostaje bez zmian


def with_height(shape, H):
    s = json.loads(json.dumps(shape))
    xs = np.linspace(-1.5, 1.0, 400)
    ymax = float(Body(shape).keys(xs)[:, 0, 1].max())
    k = (H / 1000.0 - Y0) / (ymax - Y0)
    for key in ("ytop", "yr"):
        for row in s[key]:
            if row[1] > Y0:
                row[1] = Y0 + (row[1] - Y0) * k
    return s, ymax


def roof_gap(view, model):
    """Średnia odległość ze znakiem w górnej części obrysu (dach): + gdy model wyższy niż auto na zdjęciu."""
    c = view.contour
    ys = c[:, 1]; top = ys.min(); band = ys < top + 0.10 * (ys.max() - top)
    d = view.distances(model)
    return float(np.median(d[band])), int(band.sum())


shape = json.loads(fj.SHAPE.read_text())
cams = load_cameras(); state = json.loads((ROOT / "reference" / "fit_state.json").read_text())
rows = {}
for H in CANDIDATES:
    s, fitted = with_height(shape, H)
    ms = fj.shell(s)
    for vn in fj.VIEWS:
        v = View(vn, Camera(cams[vn].p, (cams[vn].W, cams[vn].H)))
        fj.fit_camera(v, ms, state["zc"][vn])
        m = v.render(ms)
        gap, n = roof_gap(v, m)
        dist = float(np.linalg.norm(-v.cam.R.T @ v.cam.t))
        rows.setdefault(vn, []).append({"height_mm": H, "roof_gap_px": round(gap, 2), "roof_gap_mm": round(gap * dist / v.cam.p[0] * 1000, 1),
                                        "mean_px": round(v.stats(m)["mean_px"], 2), "points": n})
out = {"fitted_height_mm": round(fitted * 1000, 1), "candidates_mm": CANDIDATES, "views": rows, "estimate_mm": {}}
print(f"dach po dopasowaniu kształtu: {fitted*1000:.0f} mm")
for vn, r in rows.items():
    h = np.array([q["height_mm"] for q in r], float); g = np.array([q["roof_gap_mm"] for q in r])
    a, b = np.polyfit(h, g, 1)
    out["estimate_mm"][vn] = round(float(-b / a), 0)
    print(vn, " ".join(f"{int(q['height_mm'])}: {q['roof_gap_mm']:+.0f} mm ({q['mean_px']:.1f} px)" for q in r), f"-> zero przy {-b / a:.0f} mm")
est = np.array(list(out["estimate_mm"].values()))
out["mean_mm"] = round(float(est.mean()), 0); out["spread_mm"] = round(float(est.std()), 0)
print(f"średnio {est.mean():.0f} mm, rozrzut między zdjęciami {est.std():.0f} mm")
(ROOT / "reference" / "height_check.json").write_text(json.dumps(out, indent=1))
