"""Skleja obrazy w arkusz kontrolny: python tools/sheet.py out.jpg kolumny obraz1 obraz2 ..."""
import sys
from PIL import Image
out, cols, files = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
ims = []
for f in files:
    im = Image.open(f)
    if im.mode == "RGBA":
        bg = Image.new("RGB", im.size, (235, 235, 235)); bg.paste(im, mask=im.split()[3]); im = bg
    ims.append(im.convert("RGB"))
w = max(i.size[0] for i in ims); h = max(i.size[1] for i in ims)
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (w * cols, h * rows), (255, 255, 255))
for k, im in enumerate(ims):
    sheet.paste(im, ((k % cols) * w, (k // cols) * h))
if sheet.size[0] > 1800:
    s = 1800 / sheet.size[0]; sheet = sheet.resize((1800, int(sheet.size[1] * s)), Image.LANCZOS)
sheet.save(out, quality=85)
