# Ford Focus II 5d po liftingu, 2009, model 3D

Model Forda Focusa II (DA3) po liftingu, pięciodrzwiowy hatchback, kierownica po lewej, tablice WE 5098T.
Wzorzec: szaroniebieski egzemplarz z dwóch zdjęć z Wikimedia Commons (przód i tył). Zdjęcie tyłu wzorca
było odłożone i służy tylko do kontroli.

Podgląd w przeglądarce: https://cichockimc.github.io/focus-mk2/ (źródło strony: `docs/index.html`, widok
startowy można wybrać parametrem, np. `?view=rear`). Model: `docs/focus.glb`.

Wersja sprzed liftingu, która była tu wcześniej, została w historii repozytorium (commit `b5f6a84`).

![Wzorzec, przód: zdjęcie i render z tej samej kamery](docs/compare_front.jpg)
![Wzorzec, tył: zdjęcie odłożone i render z tej samej kamery](docs/compare_heldout.jpg)

Praca szła według procedury z [car-model-toolkit](https://github.com/cichockimc/car-model-toolkit):
wymiary z dokumentów, kształt z pomiaru na zdjęciach przez skalibrowane kamery, testy względem wartości ze
źródeł, jedno zdjęcie odłożone do kontroli.

## Odmiana

| | |
| --- | --- |
| Nadwozie | 5-drzwiowy hatchback, Focus II po liftingu (produkcja 02/2008-2011), rocznik modelu 2009 |
| Wzorzec | egzemplarz B: szaroniebieski metalik, chromowana listwa nad wlotem, halogeny, lusterka i klamki w kolorze nadwozia |
| Koła | 205/55 R16, kołpaki pięcioramienne. Rozmiar wynika z pomiaru: kołpak ma na zdjęciu 445,5 ± 3 mm |
| Tablice | WE 5098T, białe, z pasem UE |

Silnika i wersji wyposażenia wzorca nie da się odczytać ze zdjęć, dlatego ich nie podaję. Zapis wariantu:
`reference/variant.json`.

## Wymiary i źródła

| Wymiar | Źródło, mm | Model, mm | Skąd |
| --- | --- | --- | --- |
| Długość | 4337 | 4335 | ADAC, AutoScout24, Honest John |
| Rozstaw osi | 2640 | 2640 | ADAC, AutoScout24, L'argus |
| Szerokość bez lusterek | 1839 | 1838 | ADAC, AutoScout24, Honest John |
| Szerokość z lusterkami | 1995 | 1998 | ADAC (jedno źródło) |
| Wysokość | 1497 | 1497 | ADAC, AutoScout24, Honest John |
| Rozstaw kół przód / tył | 1535 / 1531 | 1535 / 1531 | L'argus (jedno źródło) |
| Zwis przedni | 871 | 870 | L'argus (jedno źródło, patrz niżej) |
| Zwis tylny | 833 | 826 | L'argus (jedno źródło, patrz niżej) |

Odnośniki:
[ADAC Autokatalog, Focus 2.0 TDCi Titanium 5-Türer 02/08-12/09](https://www.adac.de/rund-ums-fahrzeug/autokatalog/marken-modelle/ford/focus/ii-facelift/212176/),
[L'argus, Focus 1.6 100ch Trend 5p (2008)](https://www.largus.fr/fiche-technique/Ford/Focus/Ii/2008/Berline+5+Portes/16+100+Trend+5p-957874.html),
[AutoScout24, Focus 1,6 TDCi ECOnetic](https://www.autoscout24.at/auto/technische-daten/ford/focus/focus-1-6-tdci-dpf-econetic-limousine-diesel-16987/),
[Honest John, Focus 2008-2011](https://honestjohn.co.uk/ford/focus/2008).
Pełny zapis z uwagami: `reference/dimensions.json`.

**Zwisy.** Jedynym źródłem dla wersji po liftingu jest L'argus (871 / 833 mm). Suma 871 + 2640 + 833 daje
4344, o 7 mm więcej niż długość 4337, a te same liczby SAMAR podaje dla wersji sprzed liftingu, więc
wyglądają na przeniesione. Drugiego, niezależnego źródła nie znalazłem. Podział sumy zwisów (1697 mm)
w modelu pochodzi z pomiaru na zdjęciach: przód 869, tył 828 mm, z dokładnością około 10 mm.

**Wysokość.** Dane producenta po liftingu podają 1497 mm; 1454 mm pochodzi ze szwajcarskiej homologacji
wersji sprzed liftingu. Pomiar na czterech zdjęciach (`tools/height_check.py`): obrys dachu modelu pokrywa
się z obrysem na zdjęciu przy 1501, 1501, 1502 i 1517 mm, średnio 1505 ± 7. To potwierdza 1497 i wyklucza
1454 (dach leżałby 24-42 mm pod obrysem na każdym zdjęciu). Model ma 1497.

**Koła.** ADAC podaje 205/55 R16 dla wersji Titanium, L'argus 195/65 R15 dla wersji Trend. Pomiar kołpaka
na zdjęciu przodu wzorca: 445,5 ± 3 mm, czyli 16 cali (obrzeże felgi 16" ma około 441 mm, 15" około 416 mm).

## Zdjęcia

Zdjęć nie ma w repozytorium (`local/` jest pomijany). Wszystkie pochodzą z Wikimedia Commons.

| Znak | Plik na Commons | Auto | Autor, licencja | Rola |
| --- | --- | --- | --- | --- |
| BF | [Ford_Focus_II_(Modellpflege,_seit_2008)_front_MJ.JPG](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_(Modellpflege,_seit_2008)_front_MJ.JPG) | B, wzorzec | M 93, CC BY-SA 3.0 | dopasowanie, detale przodu |
| BR | [Ford_Focus_II_(Modellpflege,_seit_2008)_rear_MJ.JPG](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_(Modellpflege,_seit_2008)_rear_MJ.JPG) | B, wzorzec | M 93, CC BY-SA 3.0 | **odłożone: tylko kontrola** |
| AF | [Ford_Focus_II_Facelift_20090321_front.jpg](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Facelift_20090321_front.jpg) | A, ciemnoszary | M 93, domena publiczna | dopasowanie |
| AR | [Ford_Focus_II_Facelift_20090321_rear.jpg](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Facelift_20090321_rear.jpg) | A | M 93, domena publiczna | dopasowanie, tył |
| FR | [Ford_Focus_II_rear_MJ.JPG](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_rear_MJ.JPG) | F, czarny | M 93, domena publiczna | dopasowanie, obrysy szyb bocznych, drzwi i lampy |
| ER | [Ford_Focus_facelift_ECOnetic_(rear).jpg](https://commons.wikimedia.org/wiki/File:Ford_Focus_facelift_ECOnetic_(rear).jpg) | E, auto wystawowe | Overlaet, CC BY-SA 3.0 | detale tyłu; kadr ucina lewy bok auta |

Czystego zdjęcia z boku wersji 5d po liftingu na wolnej licencji nie znalazłem. Jedyny taki profil na
Commons przedstawia auto oklejone portretem polityka i nie został użyty.

## Jak powstał kształt

1. **Kamery.** Punkty zaznaczone na zdjęciach (`reference/landmarks.json`), koła, symetria nadwozia
   i obrysy aut (maski isnet) dają kamery pięciu zdjęć (`reference/cameras.json`).
2. **Boki, dach, szyby.** Przekroje poprzeczne z `generator/shape.json` są dopasowane do obrysów na czterech
   zdjęciach i do punktów zmierzonych (`tools/fit_joint.py`). Długość jest trzymana na 4337 mm.
3. **Tył i przód.** Prawie pionowych czół nie da się dobrze opisać przekrojami, więc poniżej szyby i przed
   maską powierzchnia jest polem głębokości (`generator/caps.json`, `tools/end_caps.py`): najgładsza
   powierzchnia przez punkty zmierzone na zdjęciach. Punkty pochodzą z triangulacji z dwóch zdjęć oraz
   z symetrii na jednym zdjęciu (`tools/sym_points.py`): para punktów symetrycznych daje położenie
   w przestrzeni z jednej kamery. Rysunki kontrolne: `reference/cap_rear.png`, `reference/cap_front.png`.
4. **Detale.** Obrysy szyb, lamp, wlotów, klapy, wnęki tablicy i drzwi są obrysowane na zdjęciach
   (`reference/outlines.json`) i przeniesione na poszycie przez kamery (`tools/photo_features.py`).
   Szyby, lampy, koła, wnętrze i znaki tablic są geometrią; w pliku nie ma tekstur.
5. **Kontrola.** Kamera zdjęcia odłożonego jest dopasowana do gotowego modelu (`tools/heldout.py`),
   model się pod nie nie zmienia.

## Wyniki

Obrysy: `cmt compare`, maska zdjęcia kontra maska renderu WebGL z kamery zdjęcia (`reference/results.json`).
Kamery: `cmt calibrate` na punktach widocznych na co najmniej dwóch zdjęciach, co czwarty punkt kontrolny.

| Zdjęcie | Rola | Kamera: RMSE dopasowania / kontrolne, px | IoU obrysu | Odległość obrysów: średnia / p95, px |
| --- | --- | --- | --- | --- |
| BF | dopasowanie | 4,9 / 3,5 (14 + 4 punkty) | 0,984 | 8,0 / 22,8 |
| AF | dopasowanie | 4,9 / 5,2 (14 + 4) | 0,977 | 8,2 / 28,3 |
| AR | dopasowanie | 5,8 / 4,9 (12 + 3) | 0,975 | 6,9 / 17,7 |
| FR | dopasowanie | 6,1 / 6,1 (9 + 2) | 0,968 | 9,0 / 31,0 |
| ER | dopasowanie, tylko górny obrys | 6,4 / 6,6 (7 + 2) | 0,955 | 7,4 / 34,2 |
| **BR** | **kontrola (odłożone)** | 12 punktów, RMS 14,9 px | **0,977** | **11,3 / 35,4** |

Na zdjęciu BR jeden piksel to 0,8-1,0 mm na aucie (bliżej przy tyle), więc średnia odległość obrysów
to około 1 cm, a p95 około 3-4 cm. Punkty zmierzone na zdjęciach (51 sztuk) leżą od modelu średnio
(mediana) 4 mm, 90 procent w granicach 20 mm, najdalszy 30 mm.

Testy: `python -m unittest discover -s tests -v` (15 testów, wszystkie przechodzą). Wymiary są
porównywane z `reference/measure.json`, gdzie każda wartość ma odnośnik do źródła.

## Różnice względem zdjęcia odłożonego

Render z kamery zdjęcia BR obok zdjęcia: `docs/compare_heldout.jpg`. Co się nie zgadza:

1. **Zderzak tylny.** Na aucie jest wyraźna półka pod klapą i dwa przetłoczenia; w modelu powierzchnia jest
   gładką interpolacją między punktami zmierzonymi i ma widoczne w odbiciach nierówności. Dolna krawędź
   zderzaka w modelu leży około 3 cm za wysoko.
2. **Czujniki parkowania.** Wzorzec ma cztery czujniki w zderzaku. W modelu ich nie ma: jedyne zdjęcie tyłu
   wzorca było odłożone, a innego egzemplarza z czujnikami nie opracowałem.
3. **Dolna wstawka zderzaka.** W modelu jest ciemna i niska (górna krawędź z rzutu zdjęcia ER); na wzorcu
   jest wyższa i ma inny kształt końców.
4. **Klapa.** Listwa z uchwytem nad tablicą ma na aucie wyraźny relief i jasny pas nad wnęką; w modelu jest
   tylko obrys listwy. Wnęka tablicy ma dno w zmierzonej płaszczyźnie tablicy, ale jej ścianki są uproszczone.
5. **Lampy tylne.** W modelu są węższe (w tym ujęciu około 2/3 szerokości) i mają inny podział na część
   czerwoną i bezbarwną.
6. **Narożnik pod lampą.** W modelu widać załamanie powierzchni między dołem lampy a klapą; na aucie
   przejście jest gładkie. Punkt dołu lampy leży w modelu około 2 cm od położenia zmierzonego.
7. **Tylny prawy narożnik.** Obrys modelu jest tam węższy o około 3 cm.
8. **Nadkole tylne.** Krawędź nadkola w modelu jest poszarpana, na aucie to gładkie wywinięcie.
9. **Szyby i wnętrze.** Szyby w modelu są przejrzyste i widać schematyczne wnętrze; na zdjęciu szyby odbijają
   otoczenie. Wnętrze nie było mierzone.
10. **Kolor.** Lakier w renderze jest ciemniejszy i bardziej zielonkawy niż na zdjęciu.

Zgadza się w granicach 1-2 cm: położenie napisu FOCUS (3 px), znaczka (7 px), tablicy (9-26 px), świateł
w zderzaku (około 20 px), dołu lampy (11 px) i klamek (8-14 px); do tego proporcje szyby tylnej i spojlera.

## Czego nie zmierzyłem

- Reliefu tyłu i przodu między punktami zmierzonymi: tam powierzchnia jest interpolacją.
- Głębokości wnęki tablicy poza położeniem samej tablicy (dno przyjęte 10 mm przed licem tablicy).
- Wzoru kołpaka: zmierzona jest średnica, ramiona są narysowane na podstawie zdjęcia przodu.
- Wnętrza, lusterek i środka reflektorów: są schematyczne.
- Koloru dolnej wstawki tylnego zderzaka na wzorcu: w modelu ciemna, jak na autach A i F.
- Kamera zdjęcia ER ma słabo wyznaczone położenie boczne (znane tylko punkty tyłu auta wystawowego),
  dlatego z tego zdjęcia brane są obrysy detali i punkty środkowej części klapy, a narożnik pochodzi
  z dwóch zdjęć.

## Odtworzenie

Kolejność kroków. Kroki 2-4 były powtarzane w pętli, aż kamery i kształt przestały się zmieniać; całości
nie uruchamiałem od zera jednym poleceniem.

```sh
pip install -e ../car-model-toolkit            # daje polecenie cmt
(cd ../car-model-toolkit && npm ci)            # renderer WebGL
export FOCUS_PHOTOS=local/photos               # zdjęcia i surowe maski isnet (*_mask_raw.png)
python tools/make_masks.py                     # 1. maski aut
python tools/bundle.py reference/landmarks.json out/bundle.json   # kamery startowe z punktów
python tools/fit_joint.py cameras              # 2. kamery: obrysy + koła + punkty
python tools/triangulate.py ER                 # 3. punkty 3D, kamera auta wystawowego
python tools/sym_points.py                     #    punkty z symetrii i krzywe z dwóch zdjęć
python tools/fit_joint.py shape 8              # 4. przekroje: cała bryła
python tools/fit_joint.py shape-rear 12 && python tools/fit_joint.py shape-front 10   # końce auta
python tools/height_check.py                   # pomiar wysokości
python tools/wheel_size.py                     # pomiar kołpaka
TOOLKIT=../car-model-toolkit CHROME=/usr/bin/google-chrome tools/final_chain.sh      # 5. czoła, detale, model, rendery, porównania
cmt optimize out/focus.glb -o docs/focus.glb
cmt measure docs/focus.glb reference/measure.json
python -m unittest discover -s tests -v
```

Publikacja strony: GitHub Pages z gałęzi `gh-pages` (kopia `docs/`):
`git subtree push --prefix docs origin gh-pages`.

## Licencje

Zestawienia `docs/compare_*.jpg` zawierają zdjęcia z Wikimedia Commons. Zdjęcia M 93 oznaczone jako CC BY-SA 3.0
(wzorzec B) i zdjęcie Overlaet (auto E) są na licencji CC BY-SA 3.0, więc zestawienia z nimi też;
pozostałe zdjęcia M 93 są w domenie publicznej. Autorzy i pliki: tabela wyżej.
