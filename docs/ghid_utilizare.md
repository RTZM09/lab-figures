# Ghid de utilizare

## Pornire

1. Descarcă `Figuri-OD600.exe` și dă dublu-click pe el. Prima pornire poate dura câteva zeci de secunde.
2. Windows poate afișa „Windows protected your PC”, pentru că programul nu este semnat digital. Apasă **More info**
   (Mai multe informații), apoi **Run anyway** (Executare oricum). Fă asta doar pentru fișierul descărcat de la adresa primită.

## Cei patru pași

1. **Alege fișierul.** Prima dată, apasă „Vezi un exemplu” ca să parcurgi programul cu date inventate. Apoi apasă
   „Creează un tabel Excel de completat”, completează coloanele galbene, salvează și alege fișierul.
2. **Verifică datele.** Dacă este nevoie de o decizie, programul te întreabă. Rândurile cu probleme sunt colorate în tabel.
   Cel mai bine este să corectezi fișierul în Excel și să îl alegi din nou.
3. **Figura.** Poți schimba textele, dimensiunea și punctele.
4. **Salvează.** Totul ajunge într-un folder nou din Documente → Figuri OD600. Nimic nu se suprascrie.

## Coloanele tabelului

Fiecare rând este o condiție de lumină la un anumit timp, cu cele 3 godeuri unul lângă altul.

| Coloană | Ce scrii |
|---|---|
| `experiment_id` | Experimentul independent: EXP1, EXP2… Rămâne același pentru cele 3 godeuri |
| `strain`, `treatment` | Tulpina și tratamentul (opțional). **Nu** scrie aici numărul replicii |
| `wavelength` | Dark, Red, Green, Yellow, Blue |
| `time_h` | Timpul în ore |
| `OD600_t0 G1`, `G2`, `G3` | OD600 inițial al fiecărui godeu |
| `OD600 G1`, `G2`, `G3` | OD600 măsurat la timpul respectiv, în aceleași godeuri |
| `blank` | Valoarea blank-ului; goală dacă a fost deja scăzut |

Tabelele din prima versiune, cu un rând pentru fiecare godeu, funcționează în continuare.

## Cum adaugi experimente independente

1. Fă o copie a tabelului Excel; originalul rămâne cum este.
2. În copie, copiază rândurile sub cele vechi, scrie `EXP2` (apoi `EXP3`…) în `experiment_id` și completează valorile noi.
3. Alege copia în program.

Programul calculează întâi media godeurilor din fiecare experiment, apoi media și SD între experimente. Scrie EXP2 doar pentru un
experiment refăcut cu altă cultură de pornire. Trei godeuri din aceeași cultură nu devin experimente dacă le schimbi numele.

## ANOVA cu doi factori (lumină × timp)

Se poate calcula când există cel puțin 3 experimente independente, fiecare cu toate luminile și toți timpii. La pasul 2 bifezi
confirmarea că experimentele au fost refăcute separat. Rezultatele apar la pasul 3 și, complet, în `raport_metode.md` și `tabele.xlsx`:

- efectul luminii, al timpului și interacțiunea lor;
- comparația fiecărei lumini cu Dark la fiecare timp, ca raport, cu interval de încredere și p corectat;
- `diagnostic_anova.png`, pentru verificarea modelului.

Dacă ai un singur experiment, ANOVA rămâne blocată: godeurile arată cât de precisă este măsurarea, nu dacă efectul se repetă. Un test
pe ele ar părea mai sigur decât este. Figura nu primește asteriscuri; folosește valorile din raport.
