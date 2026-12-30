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

| Coloană | Ce scrii |
|---|---|
| `experiment_id` | Experimentul independent: EXP1, EXP2… |
| `technical_replicate_id` | Godeul: G1, G2, G3 |
| `strain`, `treatment` | Tulpina și tratamentul (opțional) |
| `wavelength` | Dark, Red, Green, Yellow, Blue |
| `time_h` | Timpul în ore |
| `OD600_t0` | OD600 inițial al aceluiași godeu |
| `OD600` | OD600 măsurat la timpul respectiv |
| `blank` | Valoarea blank-ului; goală dacă a fost deja scăzut |

## Cum adaugi experimente independente

1. Fă o copie a tabelului Excel; originalul rămâne cum este.
2. În copie, adaugă rândurile noi sub cele vechi, cu `EXP2`, `EXP3`… în `experiment_id`.
3. Alege copia în program.

Programul calculează întâi media godeurilor din fiecare experiment, apoi media și SD între experimente. Trei godeuri din același
experiment nu devin experimente diferite dacă le schimbi numele: scrie EXP2 doar pentru un experiment refăcut independent.

## De ce nu apar asteriscuri

Godeurile dintr-un singur experiment arată cât de precisă este măsurarea, nu dacă efectul se repetă. Un test statistic pe ele ar
părea mai sigur decât este. Raportul salvat explică acest lucru pentru datele tale.
