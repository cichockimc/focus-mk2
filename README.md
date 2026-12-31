# Ford Focus II 5d, 2007, model 3D

Model Forda Focusa II (DA3, przed liftem), pięciodrzwiowy hatchback, kierownica po lewej.
Wzorzec: niebieski egzemplarz z czterech zdjęć z Wikimedia Commons. Tablice WE 5082F.

Podgląd w przeglądarce: https://cichockimc.github.io/focus-mk2/ (źródło strony: `docs/index.html`). Model: `docs/focus.glb`.

![Zdjęcie i render z tej samej kamery, przód](docs/compare_front.jpg)
![Zdjęcie i render z tej samej kamery, tył](docs/compare_rear.jpg)

Model powstał według procedury z [car-model-toolkit](https://github.com/cichockimc/car-model-toolkit):
wymiary z dokumentów, kształt z pomiaru na zdjęciach przez skalibrowane kamery, testy względem wartości ze źródeł.

## Odmiana

| | |
| --- | --- |
| Nadwozie | 5-drzwiowy hatchback, Focus II przed liftem (2004–2007) |
| Wzorzec | niebieski metalik, chromowana ramka wlotu, halogeny, lusterka i klamki w kolorze nadwozia, znaczek TDCi |
| Koła | stalowe z kołpakami, 205/55 R16. Rozmiar wynika z pomiaru: kołpak ma na zdjęciach 439 mm |
| Tablice | WE 5082F, białe, z pasem UE |

Nazwy wersji wyposażenia nie da się potwierdzić ze zdjęć, dlatego jej nie podaję.

## Wymiary i źródła

| Wymiar | Źródło, mm | Model, mm |
| --- | --- | --- |
| Długość | 4342 | 4342 |
| Szerokość bez lusterek | 1840 | 1840 |
| Szerokość z lusterkami | 1991 | 1990 |
| Wysokość | 1497 (homologacja CH: 1454) | 1497 |
| Rozstaw osi | 2640 | 2640 |
| Zwis przedni / tylny | 871 / 833 | 870 / 832 |
| Rozstaw kół przód / tył | 1535 / 1531 | 1535 / 1531 |

Źródła (pełna lista w [reference/dimensions.json](reference/dimensions.json)):

- [Szwajcarska homologacja typu 1FH414](https://www.rupteur.ch/de/targa/1fh414), Focus DA3 „5 portes", e13\*70/156-2001/116\*0144, dane ASTRA: długość, szerokość, wysokość, rozstaw osi.
- [Technische Daten Ford Focus, 1.11.2005](https://www.fordfan.de/technische-daten/2005/11/01/technische-daten-ford-focus), przedruk danych Forda: długość, szerokości, wysokość, rozstaw osi i kół, koła.
- [Auto Katalog SAMAR, Focus II C307 5d](https://autokatalog.pl/ford/focus/ii-c307/dane-techniczne?nadwozie=Hatchback-5d&paliwo=Benzyna&silnik=1.6%20Duratec%20(100KM)&skrzynia=Manualna-5&wersja=Platinium%20X): zwisy. To jedyne źródło zwisów, jakie znalazłem.
- [AutoCentrum, Focus II 5d](https://www.autocentrum.pl/dane-techniczne/ford/focus/ii/hatchback-5d/silnik-benzynowy-1.6-duratec-100km-2005-2011/): rozstaw kół.

Źródła różnią się co do wysokości (1454 albo 1497). Pomiar na zdjęciach dał 1514 mm z niepewnością około 20 mm, więc model ma 1497. Szczegóły w [reference/README.md](reference/README.md).

## Zdjęcia

Autor wszystkich: M 93, licencja CC BY-SA 3.0, Wikimedia Commons. Zdjęć nie ma w repozytorium.

| Ujęcie | Plik | Rola |
| --- | --- | --- |
| A | [Blau front](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Vorfacelift_(2004-2008)_Blau_front.jpg) | kalibracja, dopasowanie |
| B | [Blau front-1](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Vorfacelift_(2004-2008)_Blau_front-1.jpg) | kalibracja, dopasowanie |
| C | [Blau rear](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Vorfacelift_(2004-2008)_Blau_rear.jpg) | kalibracja, dopasowanie |
| D | [Blau rear-1](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Vorfacelift_(2004-2008)_Blau_rear-1.jpg) | kalibracja, dopasowanie |
| E | [Focus II (2004-2008) front MJ](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_(2004-2008)_front_MJ.JPG) | odłożone do kontroli: inny egzemplarz, lewa strona |

## Jak mierzony był kształt

1. Na zdjęciach A–D zaznaczone ręcznie 49 punktów ([reference/landmarks.json](reference/landmarks.json)) i wykryte obrysy kołpaków.
2. `tools/bundle.py` wyznacza kamery i położenia punktów. Skalę ustala rozstaw osi 2640 mm, oś symetrii pary punktów lewy/prawy, szerokość rozstaw kół. Długość, wysokość i zwisy nie są narzucane.
3. `cmt calibrate` liczy kamery z tych punktów, co czwarty punkt jest kontrolny.
4. `tools/fit_silhouette.py` dopasowuje tabele przekrojów nadwozia ([generator/shape.json](generator/shape.json)) do obrysów auta na zdjęciach i do punktów 3D. Końce auta zostają na wymiarach z dokumentów.
5. `tools/photo_features.py` przenosi ze zdjęć na poszycie obrys reflektora, lampy tylnej, wnęki halogenu i listwy zderzaka oraz mierzy łuki nadkoli.
6. `cmt measure` i `cmt compare` sprawdzają wynik. Zdjęcie E nie brało udziału w dopasowaniu.

### Wyniki ([reference/results.json](reference/results.json))

| Ujęcie | Szerokość zdjęcia | Kalibracja, punkty kontrolne (RMSE) | IoU obrysu | Odchyłka obrysu: średnia / p95 |
| --- | --- | --- | --- | --- |
| A | 2513 px | 4,1 px | 0,984 | 5,7 / 14,0 px |
| B | 2518 px | 7,3 px | 0,983 | 5,7 / 15,8 px |
| C | 2332 px | 3,2 px | 0,965 | 12,7 / 40,5 px |
| D | 2532 px | 3,3 px | 0,966 | 12,5 / 41,8 px |
| E, odłożone | 960 px | 5,4 px | 0,966 | 5,1 / 11,4 px |

Na zdjęciach A–D jeden piksel to około 2 mm na aucie, na E około 5 mm. Czyli obrys zgadza się średnio na 1–2,5 cm, a w najgorszych 5% miejsc na 3–8 cm.
W C maska zdjęcia obejmuje mokrą plamę pod progiem, w D usunąłem z maski obce auto w tle. Kalibracja E jest zgrubna, bo punkty zaznaczałem na zdjęciu 960 px.

![Zdjęcie odłożone do kontroli i render](docs/compare_heldout.jpg)

## Co różni model od auta

Kształt i położenie:

- Tył jest najsłabszy. Powierzchnia klapy i zderzaka ma nierówności, których w aucie nie ma. Obrys się zgadza, ale wnętrze obrysu z tyłu opiera się na punktach widzianych tylko z dwóch bliskich ujęć.
- Lampy tylne mają obrys ze zdjęcia, ale leżą na zbyt zaokrąglonym narożniku, więc z boku wyglądają na węższe. Nie mają bezbarwnej wstawki.
- Szyba tylna jest mniejsza niż w aucie i nie dochodzi do lamp. Spojler dachowy jest częścią poszycia, nie osobną bryłą.
- Szyby boczne: narożniki przy słupku B i dół szyb pochodzą z punktów ze zdjęć, górna krawędź i szyba trójkątna są przybliżone.
- Nadkola: promień z pomiaru na zdjęciach (351 mm przód, 335 mm tył), przód z rozrzutem 18 mm.
- Listwa tylnego zderzaka ma przerwę po lewej stronie. Brak czujników parkowania.
- Listwy boczne wystają 3 mm, w aucie więcej. Inaczej model przekroczyłby szerokość 1840 mm.

Detale uproszczone:

- Reflektory: obrys ze zdjęcia, w środku misa z dwiema wnękami zamiast soczewek i kierunkowskazu.
- Kratka wlotu: siatka ukośnych żeber zamiast plastra, ramka chromowana cieńsza niż w aucie.
- Kołpaki: pięć okien i pięć szczelin zamiast wzoru Forda. Opony bez bieżnika.
- Emblematy bez napisu Ford, brak napisu Focus na klapie, znaczek TDCi jako płytka.
- Tablice: znaki są bryłami, ale krój to DejaVu Sans Bold, nie urzędowy.
- Lusterka i klamki to proste bryły. Klapka wlewu to sama szczelina.
- Wnętrze: fotele, deska, kierownica, konsola i półka są bryłami zastępczymi.
- Wycieraczki to pojedyncze pręty. Brak spryskiwaczy na masce i uszczelek.

## Testy

```sh
python -m unittest discover -s tests -v
cmt measure docs/focus.glb reference/measure.json
```

Testy czytają wartości oczekiwane z `reference/measure.json` i sprawdzają, że każda z nich jest w `reference/dimensions.json` razem ze źródłem. Osobno sprawdzają, że szyby, lampy, koła, wnętrze i znaki tablic są geometrią i że model nie ma tekstur.

## Odtworzenie

```sh
python -m pip install numpy scipy pillow opencv-python-headless shapely mapbox-earcut matplotlib
python -m pip install -e ../car-model-toolkit
python generator/build.py out/focus.glb
cmt optimize out/focus.glb -o docs/focus.glb
```

Publikacja: GitHub Pages serwuje gałąź `gh-pages`, która jest kopią katalogu `docs/`. Po zmianie w `docs/`:

```sh
git subtree push --prefix docs origin gh-pages
```

Kroki pomiarowe (`tools/`) wymagają zdjęć A–D w `local/photos/` jako `blau_front.png`, `blau_front1.png`, `blau_rear.png`, `blau_rear1.png` oraz masek `*_mask.png` (białe auto na czarnym tle).

## Licencje

Zdjęcia w `docs/compare_*.jpg`: M 93, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/), te zestawienia są na tej samej licencji.
`docs/vendor/three`: three.js, licencja MIT.
