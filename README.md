# Lab Figures: figuri OD600 reproductibile

Aplicație locală, în română, pentru grafice de creștere (OD600): importă un tabel Excel/CSV, verifică datele, desenează bare
grupate (medie ± SD, puncte individuale) și salvează figura editabilă împreună cu un raport de metode. Funcționează fără internet.

**Pentru utilizare:** descarcă `Figuri-OD600.exe` din pagina *Releases* și urmează [ghidul](docs/ghid_utilizare.md).

## Principii

- Fișierul original este doar citit; proiectul salvat păstrează o copie și amprenta ei SHA-256.
- Replicile tehnice (godeuri) nu sunt numărate ca replici biologice. Cu un singur experiment se raportează doar statistică descriptivă.
- Rândurile excluse, lipsa blank-ului și numitorii apropiați de zero sunt semnalate, nu ascunse.
- Aceleași date și setări dau aceleași valori. Ipotezele sunt în [docs/ipoteze.md](docs/ipoteze.md).

- ANOVA cu doi factori (statsmodels) este disponibilă doar de la 3 experimente independente, complete și confirmate, nu pe godeuri.

Versiunea curentă face un singur tip de figură (creștere relativă, condiții de lumină × timp).
Verifică rezultatele înainte de publicare.

## Dezvoltare

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock.txt
.venv/bin/pytest
PYTHONPATH=src .venv/bin/python -m figuri
```

Un tag `v*` pornește pe GitHub Actions testele, construirea `.exe`-ului pe Windows, o probă automată a lui și publicarea.
Toate datele din repo sunt sintetice. Nu adăuga date experimentale: `.gitignore` exclude fișierele Excel și CSV.

Fontul Liberation Sans este distribuit sub SIL Open Font License 1.1 (vezi `src/figuri/resurse/`).
