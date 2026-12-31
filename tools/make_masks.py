"""Maska auta z surowego wyniku isnet: próg, największy spójny obszar, wypełnione otwory.

python tools/make_masks.py            (czyta local/photos/*_mask_raw.png, zapisuje *_mask.png)
Surowe maski: model isnet-general-use z wydań rembg, wejście 1024 x 1024, wynik przeskalowany do zdjęcia.
"""
import sys
import cv2
import numpy as np
from views import PHOTOS, FILES

for v, name in FILES.items():
    raw = cv2.imread(str(PHOTOS / f"{name}_mask_raw.png"), 0)
    m = (raw > 127).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    m = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    ff = m.copy(); h, w = m.shape
    cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 2)
    m = np.where(ff == 2, 0, 255).astype(np.uint8)
    cv2.imwrite(str(PHOTOS / f"{name}_mask.png"), m)
    print(v, name, m.shape, "pokrycie", round(float((m > 0).mean()), 3))
