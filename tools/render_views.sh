#!/bin/sh
# Rendery modelu z kamer zdjęć (toolkit: npm run render) i zestawienia zdjęcie | render.
# Użycie: tools/render_views.sh out/focus.glb "BF AF AR FR ER"   (wymaga ../car-model-toolkit, CHROME=/ścieżka/do/chrome)
GLB=$(realpath "$1"); VIEWS=${2:-"BF AF AR FR ER"}; ROOT=$(cd "$(dirname "$0")/.." && pwd); TK=${TOOLKIT:-$ROOT/../car-model-toolkit}
for v in $VIEWS; do
  (cd "$TK" && npm run render --silent -- "$GLB" --camera "$ROOT/out/camera_$v.json" --out "$ROOT/out/r_$v" >/dev/null 2>&1)
  (cd "$TK" && npm run render --silent -- "$GLB" --camera "$ROOT/out/camera_$v.json" --mode mask --out "$ROOT/out/m_$v" >/dev/null 2>&1)
done
