"""Dopasowanie tabel kształtu (generator/shape.json) do obrysów ze zdjęć.

Kamery są stałe (out/camera_*.json). Końce auta zostają na wymiarach z dokumentacji.
Widoki dopasowania: A, B, C. Widok D zostaje do kontroli.
Użycie: python tools/fit_silhouette.py [iteracje]
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
from surface import Body
import raw
from glb import Scene
from silhouette import default_views, SCALE

FIT, HOLD = "ABCD", ""
SHAPE = ROOT / "generator" / "shape.json"
shape0 = json.loads(SHAPE.read_text())

# które punkty kontrolne są wolne: (cecha, warunek na x)
FREE = {k: (lambda x: -2.152 < x < 2.190) for k in ("w", "zb", "zr", "ytop", "ybot", "ys", "yw", "yb", "yr", "zsr")}
# punkty ze zdjęć leżące na poszyciu: (nazwa, sigma w m). Punkty widziane tylko z dwóch bliskich ujęć mają większą sigmę.
ON_SURFACE = {"handle_front": 0.012, "handle_rear": 0.012, "plate_rear_top_R": 0.015, "plate_rear_bot_R": 0.015, "repeater": 0.015, "bpillar_belt_front": 0.012, "bpillar_belt_rear": 0.012, "reardoor_glass_rear_low": 0.015,
              "bpillar_top_front": 0.012, "door1_front_bottom": 0.03, "doorgap_bottom": 0.03, "strip_front_end": 0.03,
              "strip_rear_end": 0.03, "reardoor_rear_bottom": 0.03, "fuel_cap": 0.03, "quarter_glass_tip": 0.03,
              "badge_front": 0.01, "grille_top_R": 0.02, "grille_low_R": 0.03, "headlamp_R_inner_low": 0.03,
              "headlamp_R_rear_low": 0.03, "fogbezel_TL": 0.03, "fogbezel_TR": 0.03, "fogbezel_BR": 0.03, "fogbezel_BL": 0.03,
              "plate_front_top_R": 0.03, "plate_front_bot_R": 0.03, "washer_R": 0.02, "hood_rear_R": 0.02, "antenna": 0.015,
              "windshield_top_R": 0.02, "sail_tip": 0.02, "badge_rear": 0.01, "tdci_badge": 0.03, "taillamp_low_inner_R": 0.02,
              "rearfog_TL": 0.03, "rearfog_TR": 0.03, "rearfog_bottom": 0.03, "bumperstrip_R_tip": 0.03}
_b = json.loads((ROOT / "reference" / "reconstruction.json").read_text())["points"]
LM = np.array([_b[n]["xyz"] for n in ON_SURFACE]); LM_SIG = np.array(list(ON_SURFACE.values()))
# o ile dany element wystaje ponad poszycie (klamki, znaczki) albo jest w nie wpuszczony (wnęka tablicy)
PROUD = {"handle_front": 0.035, "handle_rear": 0.035, "badge_front": 0.008, "badge_rear": 0.008, "repeater": 0.006,
         "plate_rear_top_R": 0.012, "plate_rear_bot_R": 0.012}
LM_TARGET = np.array([PROUD.get(n, 0.0) for n in ON_SURFACE])
index = [(k, i) for k, cond in FREE.items() for i, (x, _) in enumerate(shape0[k]) if cond(x)]
p0 = np.array([shape0[k][i][1] for k, i in index])
# odniesienie dla gładkości i priorytetu: gładkie tabele początkowe (te same indeksy stacji)
_ref = json.loads((ROOT / "reference" / "shape_initial.json").read_text())
pref = np.array([_ref[k][i][1] for k, i in index])
PRIOR = 0.07      # m, luźne trzymanie przy wartościach startowych
SMOOTH = 0.006   # m, gładkość wzdłuż x


def shape_of(p):
    s = json.loads(json.dumps(shape0))
    for (k, i), val in zip(index, p):
        s[k][i][1] = float(val)
    return s


def boxes_to_ignore(view):
    boxes = [((0.70, 0.88, 0.84), (1.20, 1.18, 1.08)),      # prawe lusterko
             ((0.1, 1.38, -0.1), (0.5, 1.75, 0.1))]          # antena
    for lo, hi in boxes:
        c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        uv, d = view.project(c)
        if (d < 0.1).any():
            continue
        a = np.floor(uv.min(0)).astype(int) - 6; b = np.ceil(uv.max(0)).astype(int) + 6
        view.ignore[max(a[1], 0):b[1], max(a[0], 0):b[0]] = True


views = default_views(names=FIT + HOLD)  # wszystkie cztery ujęcia; kontrola na osobnym zdjęciu szarego egzemplarza
# Błędy segmentacji zdjęć (obce auta w masce), piksele pełnej skali
MASK_ERRORS = {"D": [[(1810, 0), (2532, 0), (2532, 524), (2410, 524), (2340, 360), (2200, 240), (2000, 120), (1810, 56)]]}
import cv2
for v in views:
    boxes_to_ignore(v)
    for poly in MASK_ERRORS.get(v.name, []):
        m = np.zeros((v.h, v.w), np.uint8)
        cv2.fillPoly(m, [np.round(np.array(poly) * SCALE).astype(np.int32)], 1)
        v.ignore |= m.astype(bool)
        keep = ~v.ignore[v.contour[:, 1], v.contour[:, 0]]
        v.contour = v.contour[keep]
wheel_scene = None


def meshes_for(shape, nx=130, nv=6):
    body = Body(shape)
    return [("Body", P, tri) for P, N, tri in raw.shell(body, nx, nv)]


def wheel_meshes():
    sc = Scene(); raw.wheels(sc, sc.material("t", (0, 0, 0)), sc.material("r", (1, 1, 1)))
    sc.save("/tmp/_wheels.glb")
    from silhouette import load_glb
    return load_glb("/tmp/_wheels.glb")


WHEELS = wheel_meshes()
wheel_mask = {v.name: v.render(WHEELS) for v in views}


def view_residuals(shape, names):
    ms = meshes_for(shape)
    out = {}
    for v in views:
        if v.name not in names:
            continue
        m = v.render(ms) | wheel_mask[v.name]
        d, _ = v.distances(m)
        out[v.name] = (d, m)
    return out


def residuals(p):
    shape = shape_of(p)
    r = []
    for d, _ in view_residuals(shape, FIT).values():
        d = np.clip(d, -80, 80) / 5.0
        r.append(np.sign(d) * np.sqrt(2 * (np.sqrt(1 + d * d) - 1)) * 0.5)   # odporna strata tylko dla obrysów
    r.append((p - pref) / PRIOR)
    r.append((landmark_distances(shape) - LM_TARGET) / LM_SIG)
    # gładkość: drugie różnice w obrębie każdej cechy
    start = 0
    for k in FREE:
        n = sum(1 for kk, _ in index if kk == k)
        seg = p[start:start + n] - pref[start:start + n]
        if n > 2:
            r.append(np.diff(seg, 2) / SMOOTH)
        start += n
    return np.concatenate(r)


_XS = np.linspace(-2.15, 2.188, 420); _VS = np.linspace(0, 5, 101)
_XG, _VG = np.meshgrid(_XS, _VS, indexing="ij")


def landmark_distances(shape):
    """Odległość punktów ze zdjęć od prawej połowy poszycia (m)."""
    S = Body(shape).point(_XG, _VG, 1.0).reshape(-1, 3)
    d = np.sqrt(((LM[:, None, :] - S[None, :, :]) ** 2).sum(-1))
    return d.min(1)


def stats(shape, names):
    return {n: (float(np.abs(d).mean()), float(np.percentile(np.abs(d), 95))) for n, (d, _) in view_residuals(shape, names).items()}


if __name__ == "__main__":
    iters = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    print("parametrów:", len(p0), "start:", stats(shape0, FIT + HOLD), flush=True)
    t0 = time.time()
    res = least_squares(residuals, p0, loss="linear", diff_step=0.008, x_scale=0.02,
                        jac="2-point", max_nfev=iters, verbose=0, bounds=(p0 - 0.15, p0 + 0.15))
    shape = shape_of(res.x)
    print("punkty na poszyciu, mm:", np.round(landmark_distances(shape)*1000).astype(int).tolist()); print(f"po {time.time()-t0:.0f}s:", stats(shape, FIT + HOLD), "max zmiana [m]:", float(np.abs(res.x - p0).max()), flush=True)
    SHAPE.write_text(json.dumps(shape).replace("]],", "]],\n"))
    for v in views:
        m = v.render(meshes_for(shape, 200, 10)) | wheel_mask[v.name]
        v.overlay(m, ROOT / "out" / f"overlay_{v.name}.jpg")
