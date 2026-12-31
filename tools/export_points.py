"""Zapisuje punkty z out/bundle.json w formacie `cmt calibrate` (po jednym pliku na zdjęcie).

Co czwarty punkt jest odkładany jako kontrolny (validation), zgodnie z docs/vision.md toolkitu.
"""
import json, sys
rep = json.load(open(sys.argv[1])); out = sys.argv[2]
for v, cam in rep["views"].items():
    pts = []
    k = 0
    for name, q in sorted(rep["points"].items()):
        if v not in q["uv"]:
            continue
        p = {"name": name, "xyz": [round(c, 4) for c in q["xyz"]], "uv": q["uv"][v]}
        k += 1
        if k % 4 == 0:
            p["validation"] = True
        pts.append(p)
    W, H = cam["size"]
    json.dump({"width": W, "height": H, "principal": [round(c, 2) for c in cam["principal"]],
               "focal_px": round(cam["focal_px"], 2), "points": pts}, open(f"{out}/points_{v}.json", "w"), indent=1)
    print(v, len(pts), "punktów,", sum(1 for p in pts if p.get("validation")), "kontrolnych")
