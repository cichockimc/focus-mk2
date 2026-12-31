#!/bin/sh
# Od gotowych tabel (generator/shape.json) i kamer do modelu, renderów i porównań.
# Użycie: TOOLKIT=../car-model-toolkit CHROME=/usr/bin/google-chrome tools/final_chain.sh
set -e
cd "$(dirname "$0")/.."
python3 tools/sym_points.py > out/sym_points.log
python3 tools/sweep_caps.py front > out/sweep.log          # przód
python3 tools/sweep2.py 16 > out/sweep2.log                 # tył (podmienia "rear" w generator/caps.json)
python3 tools/photo_features.py > out/photo_features.log
python3 tools/heldout.py > out/heldout.log
python3 tools/aux_view.py > out/aux_view.log
python3 tools/export_cameras.py > /dev/null
python3 generator/build.py out/focus.glb
tools/render_views.sh out/focus.glb "BF AF AR FR ER GS GF GR BR" > out/render.log 2>&1 || true
python3 tools/compare_all.py > out/compare.log
