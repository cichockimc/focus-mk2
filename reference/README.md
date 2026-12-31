# Dane odniesienia

Wszystko, z czego powstał model, i wszystko, z czym jest porównywany. Zdjęć tu nie ma (`local/` jest pomijany);
piksele w plikach odnoszą się do oryginałów z Wikimedia Commons w rozmiarach podanych w `landmarks.json`.

| Plik | Co zawiera | Skąd |
| --- | --- | --- |
| `variant.json` | wariant modelu: rocznik, strona kierownicy, tablice, wzorzec | ustalenia z 31.12.2026 |
| `dimensions.json` | wymiary z dokumentów ze źródłami, sprzeczności i pomiary własne | ADAC, L'argus, AutoScout24, Honest John |
| `measure.json` | wymiary sprawdzane przez `cmt measure` i testy, każdy z odnośnikiem | `dimensions.json` |
| `landmarks.json` | punkty zaznaczone ręcznie na zdjęciach BF, AF, AR, FR, ER | zdjęcia |
| `outlines.json` | obrysy detali obrysowane ręcznie na zdjęciach | zdjęcia |
| `sym_pairs.json` | pary punktów symetrycznych i krzywe widoczne na dwóch zdjęciach | zdjęcia |
| `cameras.json`, `fit_state.json` | kamery pięciu zdjęć | `tools/fit_joint.py`, `tools/triangulate.py` |
| `reconstruction.json` | punkty 3D z co najmniej dwóch zdjęć | `tools/triangulate.py` |
| `sym_points.json` | punkty 3D z symetrii na jednym zdjęciu i z krzywych na dwóch | `tools/sym_points.py` |
| `photo_features.json` | obrysy detali przeniesione na poszycie | `tools/photo_features.py` |
| `shape_initial.json` | tabele startowe i odniesienie gładkości dla dopasowania | wersja sprzed liftingu + nowe końce |
| `height_check.json` | pomiar wysokości na czterech zdjęciach | `tools/height_check.py` |
| `wheel_size.json` | pomiar średnicy kołpaka na zdjęciu BF | `tools/wheel_size.py` |
| `cap_rear.png`, `cap_front.png` | przekroje czół: pole głębokości, tabele, punkty zmierzone | `tools/cap_plot.py` |
| `aux_views.json`, `aux_points.json` | zdjęcie pomocnicze DR (auto D): kamera z punktów modelu i rzut czujników parkowania | `tools/aux_view.py` |
| `heldout_points.json` | punkty zaznaczone na zdjęciu odłożonym BR, tylko do ustawienia kamery | zdjęcie BR |
| `heldout.json` | kamera zdjęcia BR i błędy punktów | `tools/heldout.py` |
| `results.json` | porównanie obrysów zdjęcie / render dla dziewięciu zdjęć | `tools/compare_all.py` (`cmt compare`) |

## Zasady

- Zdjęcie BR (tył wzorca) nie występuje w `landmarks.json`, `outlines.json`, `sym_pairs.json` ani w plikach
  z nich wyliczonych. Pilnuje tego test `HeldOut`.
- Punkt trafia do `reconstruction.json` jako położenie 3D tylko wtedy, gdy widać go na co najmniej dwóch
  zdjęciach albo gdy ma na jednym zdjęciu parę symetryczną.
- Auto G (zdjęcia GS, GF, GR z carsized.com) służy tylko do pomiaru; zdjęć nie ma w repozytorium ani w `docs/`.
- Auta A, E, F to inne egzemplarze tego samego nadwozia. Z nich pochodzi kształt i detale tyłu; kolor, koła
  i przód są ze wzorca B.
- Dokładność: kamery 3-7 px na punktach kontrolnych, punkty 3D około 1-1,5 cm, głębokość z symetrii na zdjęciu
  ER gorsza (kamera tego zdjęcia ma słabo wyznaczone położenie boczne), dlatego narożnik tyłu pochodzi
  z krzywych widocznych na dwóch zdjęciach (ER i AR).
