"""Porównanie obrysów: maska zdjęcia vs maska renderu WebGL gotowego modelu (cmt compare) dla każdego zdjęcia.

Wymaga wcześniej: tools/render_views.sh out/focus.glb "BF AF AR FR ER BR" (maski w out/m_<widok>/calibrated.png).
Maski zdjęć są przycinane o obszary, w których obrys nie jest obrysem auta (tools/views.py: obce auto, krawędź kadru,
auto wystawowe poniżej linii dachu); te same obszary są wycinane z maski renderu.
Wynik: reference/results.json. Użycie: python tools/compare_all.py
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from views import PHOTOS, FILES, IGNORE_PX, HELD_OUT

ROLE = {"BF": "dopasowanie (wzorzec B, przód)", "AF": "dopasowanie (auto A, przód)", "AR": "dopasowanie (auto A, tył)", "FR": "dopasowanie (auto F, tył z boku)",
        "ER": "dopasowanie, tylko górny obrys (auto wystawowe E, tył)", "GS": "dopasowanie (auto G, rzut z boku)", "GF": "dopasowanie (auto G, rzut z przodu)",
        "GR": "dopasowanie (auto G, rzut z tyłu)", "BR": "KONTROLA: zdjęcie odłożone (wzorzec B, tył)"}
out = {"note": "IoU i odległości obrysów (px zdjęcia) z `cmt compare`: maska zdjęcia (isnet) vs maska renderu WebGL docs/focus.glb z kamery zdjęcia.", "views": {}}
tmp = ROOT / "out" / "cmp"; tmp.mkdir(exist_ok=True)
for v in ["BF", "AF", "AR", "FR", "ER", "GS", "GF", "GR", "BR"]:
    ref = cv2.imread(str(PHOTOS / f"{FILES[v]}_mask.png"), 0)
    ren = cv2.imread(str(ROOT / "out" / f"m_{v}" / "calibrated.png"), cv2.IMREAD_UNCHANGED)
    if ren is None:
        print(v, "brak renderu"); continue
    ren = (ren[..., 3] if ren.ndim == 3 and ren.shape[2] == 4 else (ren if ren.ndim == 2 else ren.max(2)))
    ren = (ren > 127).astype(np.uint8) * 255
    if ren.shape != ref.shape:
        ren = cv2.resize(ren, (ref.shape[1], ref.shape[0]), interpolation=cv2.INTER_NEAREST)
    ig = np.zeros(ref.shape, np.uint8)
    for poly in IGNORE_PX.get(v, []):
        cv2.fillPoly(ig, [np.array(poly, np.int32)], 1)
    ref = np.where(ig > 0, 0, ref); ren = np.where(ig > 0, 0, ren)
    a, b = tmp / f"{v}_photo.png", tmp / f"{v}_render.png"
    cv2.imwrite(str(a), ref); cv2.imwrite(str(b), ren)
    rep = tmp / f"{v}.json"
    subprocess.run(["cmt", "compare", str(a), str(b), "-o", str(rep), "--heatmap", str(tmp / f"{v}_heat.png")], capture_output=True)
    r = json.loads(rep.read_text())
    out["views"][v] = {"role": ROLE[v], "report": r}
    flat = {k: (round(x, 4) if isinstance(x, float) else x) for k, x in r.items() if not isinstance(x, (dict, list))}
    print(v, ROLE[v], flat)
(ROOT / "reference" / "results.json").write_text(json.dumps(out, indent=1))
