"""Wykrywa obrys kołpaków (elipsy) na zdjęciach. Środek startowy bierze z reference/landmarks.json."""
import json, sys
import cv2
import numpy as np

import os
PHOTOS = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("FOCUS_PHOTOS", "local/photos")
lm = json.load(open("reference/landmarks.json"))
out = {}
dbg = []
for v, info in lm["views"].items():
    img = cv2.imread(f"{PHOTOS}/{info['file']}")
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    for wheel in ("wheel_FR_cap", "wheel_RR_cap"):
        cx, cy = lm["points"][wheel]["obs"][v]
        best = None
        for half in (330, 240, 170):
            x0, y0 = int(max(cx - half, 0)), int(max(cy - half, 0))
            x1, y1 = int(min(cx + half, img.shape[1])), int(min(cy + half, img.shape[0]))
            roi = hsv[y0:y1, x0:x1]
            m = ((roi[..., 2] > 105) & (roi[..., 1] < 95)).astype(np.uint8)
            m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
            # obszar połączony z okolicą środka
            n, lab = cv2.connectedComponents(m)
            py, px = int(cy - y0), int(cx - x0)
            ids = np.unique(lab[max(py - 25, 0):py + 25, max(px - 25, 0):px + 25]); ids = ids[ids > 0]
            if len(ids) == 0:
                continue
            comp = np.isin(lab, ids).astype(np.uint8)
            touches = comp[0].any() or comp[-1].any() or comp[:, 0].any() or comp[:, -1].any()
            cnt, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            hull = cv2.convexHull(np.vstack(cnt))
            if len(hull) < 8:
                continue
            (ex, ey), (d1, d2), ang = cv2.fitEllipse(hull)
            hp = hull.reshape(-1, 2).astype(float)
            cand = {"center": [ex + x0, ey + y0], "axes": [d1 / 2, d2 / 2], "angle_deg": ang, "touches_roi": bool(touches),
                    "hull": (hp + [x0, y0]).round(1).tolist()}
            if not touches:
                best = cand; break
            best = best or cand
        out.setdefault(v, {})[wheel] = best
        print(v, wheel, None if best is None else (np.round(best["center"], 1).tolist(), np.round(best["axes"], 1).tolist(), round(best["angle_deg"], 1), best["touches_roi"]))
        if best:
            c = img[int(max(cy-340,0)):int(cy+340), int(max(cx-340,0)):int(cx+340)].copy()
            ox, oy = int(max(cx-340,0)), int(max(cy-340,0))
            cv2.ellipse(c, ((best["center"][0]-ox, best["center"][1]-oy), (2*best["axes"][0], 2*best["axes"][1]), best["angle_deg"]), (0, 0, 255), 2)
            dbg.append(cv2.resize(cv2.copyMakeBorder(c, 0, 680-c.shape[0], 0, 680-c.shape[1], cv2.BORDER_CONSTANT), (340, 340)))
json.dump(out, open("reference/wheel_ellipses.json", "w"))
cv2.imwrite("out/wheel_ellipses.jpg", np.vstack([np.hstack(dbg[:4]), np.hstack(dbg[4:8])]))
