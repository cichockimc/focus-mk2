"""Rysunek kontrolny czoła: przekroje pionowe i poziome pola głębokości na tle tabel i punktów zmierzonych.
Użycie: python tools/cap_plot.py rear|front out.png"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator")); sys.path.insert(0, str(ROOT / "tools"))
from surface import Body
from end_caps import table_x

end = sys.argv[1]; sign = -1 if end == "rear" else 1
body = Body(); tab = Body(json.loads((ROOT / "generator" / "shape.json").read_text()), caps=None)
cap = [c for c in body.caps if c.sign == sign][0]
pts = [(q["name"], np.array(q["xyz"])) for q in json.loads((ROOT / "reference" / "sym_points.json").read_text())["points"] if (q["xyz"][0] > 0) == (sign > 0)]
rec = json.loads((ROOT / "reference" / "reconstruction.json").read_text())["points"]
pts += [(n, np.array([q["xyz"][0], q["xyz"][1], abs(q["xyz"][2])])) for n, q in rec.items() if (q["xyz"][0] > 1.8 if sign > 0 else q["xyz"][0] < -1.8) and not n.endswith("_L")]
fig, ax = plt.subplots(1, 3, figsize=(19, 6.5))
ys = np.linspace(cap.cy.min() + 0.01, cap.cy.max() - 0.01, 90)
for z, col in ((0.0, "k"), (0.3, "C0"), (0.5, "C1"), (0.65, "C2")):
    ax[0].plot([cap.H.ev(z, y) for y in ys], ys, col, label=f"czoło z={z}")
    ax[0].plot([table_x(tab, z, y, sign) for y in ys[::3]], ys[::3], col + ":" if col == "k" else ":", color=None if col == "k" else col)
for n, p in pts:
    ax[0].plot(p[0], p[1], "r.", ms=5)
ax[0].set_title("przekroje pionowe x(y); kropkowane: tabele; czerwone: punkty zmierzone (wszystkie z)"); ax[0].legend(); ax[0].set_aspect("equal"); ax[0].grid(alpha=0.3)
zs = np.linspace(0, cap.cz.max() - 0.005, 90)
for y, col in ((0.40, "C3"), (0.47, "C0"), (0.70, "C1"), (0.90, "C2"), (1.0, "k")):
    if not (cap.cy.min() < y < cap.cy.max()):
        continue
    ax[1].plot(zs, [cap.H.ev(z, y) for z in zs], color=col, label=f"czoło y={y}")
    ax[1].plot(zs[::3], [table_x(tab, z, y, sign) for z in zs[::3]], ":", color=col)
    for n, p in pts:
        if abs(p[1] - y) < 0.04:
            ax[1].plot(p[2], p[0], "o", color=col, ms=4)
ax[1].set_title("przekroje poziome x(z); kółka: punkty zmierzone w pasie ±4 cm"); ax[1].legend(); ax[1].set_aspect("equal"); ax[1].grid(alpha=0.3)
Z, Y = np.meshgrid(np.linspace(0, cap.cz.max() + 0.03, 160), np.linspace(cap.cy.min() - 0.03, cap.cy.max() + 0.03, 200), indexing="ij")
cs = ax[2].contour(Z, Y, cap.H.ev(Z, Y), levels=np.arange(-2.2, 2.3, 0.01) if True else 20, linewidths=0.6)
ax[2].plot(cap.cz, cap.cy, "k-", lw=1.5, label="szew")
for n, p in pts:
    ax[2].plot(p[2], p[1], "r.", ms=5)
ax[2].set_title("warstwice co 10 mm, szew, punkty zmierzone"); ax[2].set_aspect("equal"); ax[2].legend()
fig.tight_layout(); fig.savefig(sys.argv[2], dpi=70)
