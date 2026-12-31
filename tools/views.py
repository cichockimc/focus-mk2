"""Zdjęcia używane w projekcie: pliki, egzemplarze, role i obszary wyłączone z porównania obrysów."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = Path(os.environ.get("FOCUS_PHOTOS", ROOT / "local" / "photos"))
LANDMARKS = json.loads((ROOT / "reference" / "landmarks.json").read_text())
FIT = ["BF", "AF", "AR", "FR", "ER", "GS", "GF", "GR"]          # dopasowanie kształtu (G: rzuty z boku, przodu i tyłu)
HELD_OUT = "BR"                               # tył wzorca: tylko kontrola końcowa
FILES = {v: q["file"][:-4] for v, q in LANDMARKS["views"].items()}
FILES["BR"] = "b_rear"

# Obszary zdjęcia (piksele oryginału), w których obrys maski nie jest obrysem auta: obce auto w tle,
# krawędź kadru, odbicie w podłodze. Wielokąty.
IGNORE_PX = {
    "FR": [[(1700, 0), (2253, 0), (2253, 400), (1700, 400)]],                       # drugi Focus za klapą
    "GF": [[(95, 690), (520, 690), (520, 780), (95, 780)]],                         # cień pod autem między kołami
    "GR": [[(105, 700), (510, 700), (510, 780), (105, 780)]],
    "BR": [[(280, 180), (770, 180), (770, 330), (430, 650), (280, 670)]],          # srebrne auto stojące za lewym przednim narożnikiem (maska je złapała)
    "ER": [[(0, 640), (2548, 640), (2548, 1911), (0, 1911)], [(0, 0), (380, 0), (380, 1911), (0, 1911)],
           [(2120, 0), (2548, 0), (2548, 1911), (2120, 1911)]],                    # auto wystawowe: tylko górny obrys nadwozia
}
# Części wystające poza bryłę poszycia (metry, układ auta): lusterka, antena.
IGNORE_BOXES = [((0.60, 0.88, 0.80), (1.12, 1.22, 1.10)), ((0.60, 0.88, -1.10), (1.12, 1.22, -0.80)), ((-0.10, 1.38, -0.12), (0.55, 1.80, 0.12))]

# Rzuty auta G mają małą rozdzielczość (około 3 mm na piksel): obrysy liczone są w pełnej skali zdjęcia,
# a odległości w pikselach mnożone, żeby centymetr ważył podobnie jak na dużych zdjęciach.
VIEW_SCALE = {"GS": 1.0, "GF": 1.0, "GR": 1.0}
PX_WEIGHT = {"GS": 2.0, "GF": 2.0, "GR": 2.0}
