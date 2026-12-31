"""Zdjęcie i render z tej samej (skalibrowanej) kamery obok siebie.

python tools/side_by_side.py zdjecie.png render.png wynik.jpg "podpis zdjęcia"
"""
import sys
from PIL import Image, ImageDraw, ImageFont
photo, render, out = sys.argv[1:4]
credit = sys.argv[4] if len(sys.argv) > 4 else ""
p = Image.open(photo).convert("RGB")
r = Image.open(render)
bg = Image.new("RGB", r.size, (188, 190, 193)); bg.paste(r, mask=r.split()[3] if r.mode == "RGBA" else None)
if bg.size != p.size:
    bg = bg.resize(p.size, Image.LANCZOS)
W = 1100; h = int(W * p.size[1] / p.size[0])
sheet = Image.new("RGB", (2 * W + 12, h + 34), (255, 255, 255))
sheet.paste(p.resize((W, h), Image.LANCZOS), (0, 0)); sheet.paste(bg.resize((W, h), Image.LANCZOS), (W + 12, 0))
d = ImageDraw.Draw(sheet); f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
d.text((8, h + 8), "Zdjęcie. " + credit, fill=(40, 40, 40), font=f); d.text((W + 20, h + 8), "Render modelu z tej samej kamery", fill=(40, 40, 40), font=f)
sheet.save(out, quality=88)
