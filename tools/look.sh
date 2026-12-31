#!/bin/sh
# Podgląd kontrolny: tools/look.sh out/focus.glb "X1 X2" [clay|calibrated] -> out/look.jpg (kafle obok siebie)
GLB=$(realpath "$1"); ROOT=$(cd "$(dirname "$0")/.." && pwd); TK=${TOOLKIT:-$ROOT/../car-model-toolkit}; MODE=${3:-clay}; L=""
for v in $2; do
  if [ "$MODE" = clay ]; then (cd "$TK" && npm run render --silent -- "$GLB" --camera "$ROOT/out/camera_$v.json" --mode clay --out "$ROOT/out/l_$v" >/dev/null 2>&1)
  else (cd "$TK" && npm run render --silent -- "$GLB" --camera "$ROOT/out/camera_$v.json" --out "$ROOT/out/l_$v" >/dev/null 2>&1); fi
  L="$L $ROOT/out/l_$v/calibrated.png"
done
python3 - $L <<'PY'
import sys
from PIL import Image
ims = []
for p in sys.argv[1:]:
    r = Image.open(p); bg = Image.new("RGB", r.size, (188, 190, 193)); bg.paste(r, mask=r.split()[3] if r.mode == "RGBA" else None); ims.append(bg)
h = 620; ims = [i.resize((int(i.size[0] * h / i.size[1]), h), Image.LANCZOS) for i in ims]
s = Image.new("RGB", (sum(i.size[0] for i in ims) + 6 * (len(ims) - 1), h), (255, 255, 255)); x = 0
for i in ims:
    s.paste(i, (x, 0)); x += i.size[0] + 6
s.save(__import__("os").environ.get("LOOK_OUT", "out/look.jpg"), quality=86)
PY
