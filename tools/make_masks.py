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
    # otwory: składowe tła, które nie dotykają krawędzi kadru (auto może sięgać obu boków zdjęcia)
    k, bg, sb, _ = cv2.connectedComponentsWithStats(1 - m, 4); h, w = m.shape
    for i in range(1, k):
        x, y, bw, bh = sb[i, :4]
        if x > 0 and y > 0 and x + bw < w and y + bh < h:
            m[bg == i] = 1
    m = (m * 255).astype(np.uint8)
    cv2.imwrite(str(PHOTOS / f"{name}_mask.png"), m)
    print(v, name, m.shape, "pokrycie", round(float((m > 0).mean()), 3))
