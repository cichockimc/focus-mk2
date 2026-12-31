# Ford Focus II 5d po liftingu, 2009, model 3D

Model Forda Focusa II (DA3) po liftingu, pięciodrzwiowy hatchback, kierownica po lewej, tablice WE 5098T.
Wzorzec: szaroniebieski egzemplarz z dwóch zdjęć z Wikimedia Commons (przód i tył). Zdjęcie tyłu wzorca
było odłożone i służy tylko do kontroli.

Stan z 31.12.2026: tył zbudowany od nowa na dodatkowych zdjęciach (rzuty z boku, przodu i tyłu jednego auta
oraz zbliżenie tyłu). Co się poprawiło, a co nie: rozdziały „Wyniki” i „Różnice”.

Podgląd w przeglądarce: https://cichockimc.github.io/focus-mk2/ (źródło strony: `docs/index.html`, widok
startowy można wybrać parametrem, np. `?view=rear`). Model: `docs/focus.glb`.

Wersja sprzed liftingu, która była tu wcześniej, została w historii repozytorium (commit `b5f6a84`).
Pierwsza wersja po liftingu (tył jako interpolacja przez punkty): commit `76f4cde`.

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
| Długość | 4337 | 4336 | ADAC, AutoScout24, Honest John |
| Rozstaw osi | 2640 | 2640 | ADAC, AutoScout24, L'argus |
| Szerokość bez lusterek | 1839 | 1839 | ADAC, AutoScout24, Honest John |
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
w modelu pochodzi z pomiaru na zdjęciach: przód 870, tył 826 mm, z dokładnością około 10 mm. Po dodaniu
rzutu z boku (zdjęcie GS) pomiar dał 871 / 826, czyli przód zgodny z L'argus co do milimetra; to drugie,
niezależne potwierdzenie podziału, ale z pomiaru, nie z dokumentu.

**Szerokość i wysokość a zdjęcia.** Dopasowanie do siedmiu zdjęć dało nadwozie o szerokości 1810 mm
i wysokości 1508 mm. Dokumenty mają pierwszeństwo, więc przekroje zostały przeskalowane do 1839 i 1497 mm
(`generator/shape.json`, pole `note`), a kamery dopasowane ponownie. Różnica 1,6 % w szerokości mieści się
w niepewności odległości kamer rzutów z przodu i z tyłu, ale kosztuje zgodność punktów przodu (niżej).

**Wysokość.** Dane producenta po liftingu podają 1497 mm; 1454 mm pochodzi ze szwajcarskiej homologacji
wersji sprzed liftingu. Pomiar na czterech zdjęciach (`tools/height_check.py`): obrys dachu modelu pokrywa
się z obrysem na zdjęciu przy 1501, 1501, 1502 i 1517 mm, średnio 1505 ± 7. To potwierdza 1497 i wyklucza
1454 (dach leżałby 24-42 mm pod obrysem na każdym zdjęciu). Model ma 1497.

**Koła.** ADAC podaje 205/55 R16 dla wersji Titanium, L'argus 195/65 R15 dla wersji Trend. Pomiar kołpaka
na zdjęciu przodu wzorca: 445,5 ± 3 mm, czyli 16 cali (obrzeże felgi 16" ma około 441 mm, 15" około 416 mm).

## Zdjęcia

Zdjęć nie ma w repozytorium (`local/` jest pomijany). Zdjęcia B, A, F, E, D pochodzą z Wikimedia Commons;
zdjęcia auta G z carsized.com nie są na wolnej licencji, więc służą tylko do pomiaru i nie ma ich
w zestawieniach `docs/compare_*.jpg`.

| Znak | Plik na Commons | Auto | Autor, licencja | Rola |
| --- | --- | --- | --- | --- |
| BF | [Ford_Focus_II_(Modellpflege,_seit_2008)_front_MJ.JPG](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_(Modellpflege,_seit_2008)_front_MJ.JPG) | B, wzorzec | M 93, CC BY-SA 3.0 | dopasowanie, detale przodu |
| BR | [Ford_Focus_II_(Modellpflege,_seit_2008)_rear_MJ.JPG](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_(Modellpflege,_seit_2008)_rear_MJ.JPG) | B, wzorzec | M 93, CC BY-SA 3.0 | **odłożone: tylko kontrola** |
| AF | [Ford_Focus_II_Facelift_20090321_front.jpg](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Facelift_20090321_front.jpg) | A, ciemnoszary | M 93, domena publiczna | dopasowanie |
| AR | [Ford_Focus_II_Facelift_20090321_rear.jpg](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Facelift_20090321_rear.jpg) | A | M 93, domena publiczna | dopasowanie, tył |
| FR | [Ford_Focus_II_rear_MJ.JPG](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_rear_MJ.JPG) | F, czarny | M 93, domena publiczna | dopasowanie, obrysy szyb bocznych, drzwi i lampy |
| GS, GF, GR | [carsized.com, Ford Focus 2008-2011 5d](https://www.carsized.com/en/cars/ford-focus-2008-5-door-hatchback/): rzut z boku, z przodu, z tyłu | G, ciemnoszary, 16" | carsized.com, bez wolnej licencji | dopasowanie (tylko pomiar): profil, półka zderzaka, krawędź lampy |
| DR | [Ford_Focus_II_Ghia_Facelift_Heck.JPG](https://commons.wikimedia.org/wiki/File:Ford_Focus_II_Ghia_Facelift_Heck.JPG) | D, jasnoniebieski Ghia | Thomas doerfer, Commons | pomocnicze: położenie czujników parkowania |
| ER | [Ford_Focus_facelift_ECOnetic_(rear).jpg](https://commons.wikimedia.org/wiki/File:Ford_Focus_facelift_ECOnetic_(rear).jpg) | E, auto wystawowe | Overlaet, CC BY-SA 3.0 | detale tyłu; kadr ucina lewy bok auta |

Czystego profilu 5d po liftingu na wolnej licencji nie znalazłem (jedyny na Commons to auto oklejone
portretem polityka, nieużyte). Dlatego rzut z boku pochodzi z carsized.com i służy tylko do pomiaru.

## Jak powstał kształt

1. **Kamery.** Punkty zaznaczone na zdjęciach (`reference/landmarks.json`), koła, symetria nadwozia
   i obrysy aut (maski isnet) dają kamery ośmiu zdjęć (`reference/cameras.json`).
2. **Boki, dach, szyby.** Przekroje poprzeczne z `generator/shape.json` są dopasowane do obrysów na siedmiu
   zdjęciach i do punktów zmierzonych (`tools/fit_joint.py`), potem przeskalowane do szerokości i wysokości
   z dokumentów. Koniec dachu i spojler: krawędź spływu z obrysu na zdjęciu GS i z punktu trzeciego światła
   stopu; spojler jest osobną bryłą nad szybą.
3. **Tył.** Wszystko za przekrojem 41 cm od końca auta to jedna gładka powierzchnia (`tools/sweep2.py`):
   profil w osi auta plus obrys w planie (łuk środkowy i narożnik styczny do boków nadwozia na szwie).
   Profil wynika z krawędzi tyłu na zdjęciu z boku (wiersz po wierszu), plan z punktów zmierzonych:
   triangulacja z dwóch zdjęć, symetria na jednym zdjęciu (`tools/sym_points.py`) i krawędź lampy widoczna
   jednocześnie z boku i z tyłu (GS i GR). Długość auta jest trzymana na wartości z dokumentów.
   Poprzednia wersja (najgładsza powierzchnia przez punkty, `tools/end_caps.py`) dawała wgniecenia
   i za wąski narożnik pod lampą (5-7 cm).
   **Przód** został przy starszej metodzie (`tools/sweep_caps.py`).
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
| BF | dopasowanie | 4,5 / 2,2 (14 + 4 punkty) | 0,982 | 9,4 / 25,6 |
| AF | dopasowanie | 5,0 / 5,8 (14 + 4) | 0,977 | 8,7 / 28,8 |
| AR | dopasowanie | 6,5 / 7,5 (12 + 3) | 0,976 | 7,0 / 20,2 |
| FR | dopasowanie | 4,8 / 7,7 (9 + 2) | 0,969 | 8,8 / 34,4 |
| ER | detale tyłu; kamera z punktów tyłu | 4,5 / 3,9 (7 + 2) | 0,788 | 40,7 / 124,6 |
| GS | dopasowanie (tylko pomiar) | za mało punktów z dwóch zdjęć na `cmt calibrate` | 0,967 | 6,8 / 19,0 |
| GF | dopasowanie (tylko pomiar) | jw. | 0,969 | 3,5 / 11,2 |
| GR | dopasowanie (tylko pomiar) | jw. | 0,949 | 6,6 / 14,0 |
| **BR** | **kontrola (odłożone)** | 12 punktów, RMS 21,8 px | **0,971** | **14,7 / 44,0** |

Liczby na zdjęciu odłożonym są gorsze niż w poprzedniej wersji (IoU 0,977, punkty 14,9 px, obrys 11,3 / 35,4 px),
chociaż tył wygląda wyraźnie lepiej: obrys nie mierzy reliefu, kształtu lamp ani gładkości powierzchni.
Pogorszenie pochodzi głównie z przeskalowania do szerokości z dokumentów i z kamery dopasowywanej do całego
obrysu (koła na BR leżą 15-27 px od modelu). Zdjęcie ER: kamera wyznaczona z punktów tyłu zgadza się na
punktach (4-5 px), ale obrys całego auta wystawowego się z nią nie pokrywa; to zdjęcie służy tylko do detali
środkowej części klapy.

Punkty zmierzone na zdjęciach (60 sztuk): mediana odległości od modelu 9 mm, 90 procent do 24 mm, najdalszy
49 mm. Tył (45 punktów): mediana 7 mm, najdalszy 34 mm. Przód (15 punktów): mediana 21 mm, najdalszy 49 mm;
po przeskalowaniu punkty przodu leżą 2-3 cm przed powierzchnią, a długość z dokumentów nie pozwala jej wysunąć.

Testy: `python -m unittest discover -s tests -v`: 14 z 15 przechodzi. **Nie przechodzi** test punktów
zmierzonych (mediana 15 mm przy progu 12 mm), przez przód opisany wyżej. Progu nie zmieniałem. Wymiary są
porównywane z `reference/measure.json`, gdzie każda wartość ma odnośnik do źródła (9 z 9 w tolerancji).

## Różnice względem zdjęcia odłożonego

Render z kamery zdjęcia BR obok zdjęcia: `docs/compare_heldout.jpg`. Co się nie zgadza:

1. **Klapa.** Listwa z uchwytem nad tablicą ma na aucie wyraźny relief; w modelu to płaska nakładka 8 mm
   z cienkim obrysem, prawie niewidoczna. Wnęka tablicy jest płytsza i ma uproszczone ścianki. Dolna linia
   klapy w modelu faluje (obrys z punktów), na aucie jest prosta.
2. **Półka zderzaka.** Jest, ale łagodniejsza: na aucie stopień ma około 8 cm na 6 cm wysokości, w modelu
   około 5 cm na 11 cm.
3. **Zderzak.** Brak ciemnej dolnej wstawki o właściwym kształcie (w modelu wąski pas), brak linii podziału
   zderzak / błotnik, dolna krawędź przy narożnikach jest pomarszczona. Światło w zderzaku zachodzi za daleko
   na bok.
4. **Lampy.** Położenie i długość zgodne, ale w modelu są szersze u góry i mają inny podział na część
   czerwoną i bezbarwną; od tyłu część bezbarwna zlewa się z lakierem.
5. **Szyba tylna.** W modelu wyższa, z węższym czarnym pasem u dołu; w poprzek szyby widać słabą zmianę
   odbicia na szwie powierzchni.
6. **Narożnik pod lampą.** Krawędź lampy zmierzona z dwóch zdjęć leży 3 cm na zewnątrz modelu; po prawej
   stronie przy dole lampy widać zagięcie.
7. **Nadkole i bok.** Poszerzenie nadkola jest słabsze niż na aucie, krawędź nadkola nierówna.
8. **Koła.** Na zdjęciu odłożonym koła modelu leżą 15-27 px od kół auta (kamera dopasowana do całego obrysu).
9. **Szyby i wnętrze.** Wnętrze jest schematyczne i nie było mierzone.
10. **Przód.** Nie był poprawiany w tej wersji; reflektor i zderzak przedni są uproszczone, punkty przodu
    odstają od modelu o 2-3 cm.

Poprawione względem poprzedniej wersji: brak wgnieceń i „uszu” w narożnikach, gładkie odbicia na klapie
i zderzaku, spojler jako osobna bryła z trzecim światłem stopu, lampy jako pasy wzdłuż słupka, cztery czujniki
parkowania (położenie z rzutu zdjęcia auta D), kolor lakieru i przyciemnione szyby.

## Czego nie zmierzyłem

- Profilu tyłu w osi auta wprost: zdjęcie z boku pokazuje krawędź narożnika, więc profil w osi wynika z niej
  razem z obrysem w planie; niezależnie potwierdza go tylko znaczek (profil 10 mm przed punktem z czterech zdjęć).
- Reliefu przodu między punktami zmierzonymi: tam powierzchnia jest interpolacją.
- Przekroju spojlera: zmierzona jest krawędź spływu w osi i jej cofnięcie ku bokom, grubość jest przyjęta.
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
python tools/fit_joint.py cameras && python tools/triangulate.py ER   # po przeskalowaniu do wymiarów z dokumentów
TOOLKIT=../car-model-toolkit CHROME=/usr/bin/google-chrome tools/final_chain.sh      # 5. czoła (sweep_caps: przód, sweep2: tył), detale, model, rendery, porównania
cmt optimize out/focus.glb -o docs/focus.glb
cmt measure docs/focus.glb reference/measure.json
python -m unittest discover -s tests -v
```

Publikacja strony: GitHub Pages z gałęzi `gh-pages` (kopia `docs/`):
`git subtree push --prefix docs origin gh-pages`.

## Licencje

Zestawienia `docs/compare_*.jpg` zawierają tylko zdjęcia z Wikimedia Commons (zdjęć z carsized.com w repozytorium nie ma). Zdjęcia M 93 oznaczone jako CC BY-SA 3.0
(wzorzec B) i zdjęcie Overlaet (auto E) są na licencji CC BY-SA 3.0, więc zestawienia z nimi też;
pozostałe zdjęcia M 93 są w domenie publicznej. Autorzy i pliki: tabela wyżej.
