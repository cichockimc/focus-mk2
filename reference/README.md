# Dane odniesienia

- `dimensions.json`: wymiary z niezależnych źródeł z odnośnikami.
- `measure.json`: specyfikacja dla `cmt measure` i dla `tests/test_model.py`. Każda wartość pochodzi z `dimensions.json`.
- `landmarks.json`: 49 punktów zaznaczonych ręcznie na czterech zdjęciach (piksele).
- `wheel_ellipses.json`: obrysy kołpaków wykryte na zdjęciach (elipsy).
- `reconstruction.json`: wynik `tools/bundle.py`, czyli kamery i położenia punktów w układzie auta.
- `photo_features.json`: obrysy reflektora, lampy tylnej, wnęki halogenu i listwy zderzaka przeniesione ze zdjęć na poszycie oraz promienie nadkoli.

## Wysokość: 1454 czy 1497 mm

Szwajcarska homologacja typu podaje 1454 mm, dane Forda i polskie katalogi 1497 mm.
Rekonstrukcja ze zdjęć, w której skalę ustala rozstaw osi, a okrągłość kołpaków pilnuje równej skali w pionie i poziomie,
dała dach na wysokości 1514 mm. Niepewność tego pomiaru oceniam na około 20 mm, bo dach nie ma punktów do zaznaczenia
i jego wysokość wynika z dopasowania obrysu. Wynik zgadza się z 1497, a nie z 1454, więc model ma 1497 mm.

## Koła

Fordowskie dane dla wersji podstawowej podają 195/65 R15. Na zdjęciach wzorcowego egzemplarza średnica kołpaka wychodzi 439 mm,
co odpowiada kołnierzowi obręczy 16" (441 mm). Model ma opony 205/55 R16. Wysokość osi nad jezdnią z pomiaru: 299 mm.

## Długość i zwisy

Zwisy 871 i 833 mm pochodzą z jednego źródła (SAMAR) i razem z rozstawem osi dają 4344 mm, o 2 mm więcej niż długość
z trzech źródeł. Model trzyma długość 4342 mm, zwisy ma 870 i 832 mm.
