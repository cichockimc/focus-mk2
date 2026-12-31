"""Rysuje punkty zaznaczone (czerwone) i ich rzuty z rozwiązania (zielone). python tools/show_points.py out/bundle.json WIDOK wynik.jpg [skala]"""
import json, sys
import cv2, numpy as np
rep = json.load(open(sys.argv[1])); v = sys.argv[2]; out = sys.argv[3]; s = float(sys.argv[4]) if len(sys.argv) > 4 else 0.6
lm = json.load(open("reference/landmarks.json"))
c = rep["views"][v]
im = cv2.imread("local/photos/" + lm["views"][v]["file"]); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
R = np.array(c["R"]); t = np.array(c["t"]); f = c["focal_px"]; cx, cy = c["principal"]
for name, xyz in c["xyz"].items():
    Xc = R @ np.array(xyz) + t; p = np.array([f * Xc[0] / Xc[2] + cx, f * Xc[1] / Xc[2] + cy]) * s
    q = np.array(c["uv"][name]) * s
    cv2.line(im, tuple(q.astype(int)), tuple(p.astype(int)), (0, 255, 255), 1)
    cv2.circle(im, tuple(q.astype(int)), 5, (0, 0, 255), 1); cv2.drawMarker(im, tuple(p.astype(int)), (0, 255, 0), cv2.MARKER_CROSS, 10, 1)
    cv2.putText(im, name, (int(q[0]) + 6, int(q[1]) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 0, 0), 3); cv2.putText(im, name, (int(q[0]) + 6, int(q[1]) - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1)
cv2.imwrite(out, im, [cv2.IMWRITE_JPEG_QUALITY, 85])
