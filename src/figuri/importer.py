"""Citirea fisierelor XLSX/CSV. Originalul este doar citit, niciodata modificat."""
from __future__ import annotations

import csv
import io
import math
import re
import unicodedata
from pathlib import Path

import pandas as pd

ROW = "_rand"  # numarul randului din fisierul original

REQUIRED = ["wavelength", "time_h", "OD600_t0", "OD600"]
COLUMNS = ["experiment_id", "biological_replicate_id", "technical_replicate_id", "strain", "treatment",
           "dose", "dilution", *REQUIRED, "blank"]

LABELS = {
    "experiment_id": "Experiment", "biological_replicate_id": "Cultură / replică biologică",
    "technical_replicate_id": "Godeu / replică tehnică", "strain": "Tulpină", "treatment": "Tratament",
    "dose": "Doză", "dilution": "Diluție", "wavelength": "Lumină (condiție)", "time_h": "Timp (ore)",
    "OD600_t0": "OD600 inițial (t0)", "OD600": "OD600 măsurat", "blank": "Blank",
}

_ALIASES = {
    "experiment_id": ["experiment", "experimentid", "exp"],
    "biological_replicate_id": ["replicabiologica", "biologicalreplicate", "biologicalreplicateid", "bioreplicateid", "cultura"],
    "technical_replicate_id": ["replicatehnica", "technicalreplicate", "technicalreplicateid", "techreplicateid", "godeu", "well"],
    "strain": ["strain", "tulpina"],
    "treatment": ["treatment", "tratament"],
    "dose": ["dose", "doza", "concentratie"],
    "dilution": ["dilution", "dilutie"],
    "wavelength": ["wavelength", "lumina", "luminaconditie", "conditie", "condition", "light", "lungimedeunda", "lungimeunda"],
    "time_h": ["timeh", "time", "timp", "timph", "timpore", "ore"],
    "OD600_t0": ["od600t0", "od600initial", "od600initialt0", "odinitial", "odt0"],
    "OD600": ["od600", "od600masurat", "od"],
    "blank": ["blank", "od600blank"],
}


class ImportError_(Exception):
    """Fisierul nu poate fi folosit; mesajul este destinat utilizatoarei."""


def parse_number(value) -> float:
    """Numar cu punct sau virgula zecimala; NaN daca lipseste sau este ambiguu."""
    if isinstance(value, bool) or value is None:
        return math.nan
    if isinstance(value, str):
        text = value.strip()
        if "," in text and "." in text:
            return math.nan  # 1.234,5 sau 1,234.5: nu ghicim
        try:
            number = float(text.replace(",", "."))
        except ValueError:
            return math.nan
    else:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return math.nan  # de ex. o data calendaristica creata automat de Excel
    return number if math.isfinite(number) else math.nan


def is_empty(value) -> bool:
    if value is None or (isinstance(value, str) and not value.strip()):
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _key(name) -> str:
    text = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text.lower())


def propose_mapping(columns) -> dict[str, str | None]:
    keys = {}
    for column in columns:
        keys.setdefault(_key(column), column)
    return {name: next((keys[a] for a in [_key(name), *_ALIASES[name]] if a in keys), None) for name in COLUMNS}


def list_sheets(path) -> list[str]:
    path = Path(path)
    if path.suffix.lower() == ".csv":
        return []
    try:
        with pd.ExcelFile(path, engine="openpyxl") as book:
            return list(book.sheet_names)
    except Exception as exc:
        raise ImportError_(f"Fișierul „{path.name}” nu poate fi citit ca Excel (.xlsx). Deschide-l în Excel și "
                           "salvează-l din nou ca „Registru de lucru Excel (.xlsx)”.") from exc


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1250"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ImportError_("Fișierul CSV are o codificare necunoscută. Salvează-l ca „CSV UTF-8” sau .xlsx.")


def _read_csv(path: Path) -> pd.DataFrame:
    text = _decode(path.read_bytes())
    first = next((line for line in text.splitlines() if line.strip()), "")
    if not first:
        raise ImportError_(f"Fișierul „{path.name}” este gol.")
    delimiter = max(";\t,", key=first.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    header, rows, numbers = None, [], []
    for record in reader:
        if not any(cell.strip() for cell in record):
            continue
        if header is None:
            header = [cell.strip() for cell in record]
            continue
        if len(record) > len(header) and any(cell.strip() for cell in record[len(header):]):
            raise ImportError_(f"Rândul {reader.line_num} are mai multe valori decât coloane. Dacă folosești virgulă "
                               "zecimală, salvează fișierul ca .xlsx.")
        rows.append((record + [""] * len(header))[: len(header)])
        numbers.append(reader.line_num)
    table = pd.DataFrame(rows, columns=header, dtype=object)
    table[ROW] = numbers
    return table


def _read_sheet(path: Path, sheet: str) -> pd.DataFrame:
    raw = pd.read_excel(path, sheet_name=sheet, header=None, dtype=object, engine="openpyxl")
    filled = [i for i in range(len(raw)) if not all(is_empty(v) for v in raw.iloc[i])]
    if not filled:
        return pd.DataFrame()
    head = filled[0]
    table = raw.iloc[filled[1:]].copy()
    table.columns = [f"(coloana {i + 1})" if is_empty(v) else str(v).strip() for i, v in enumerate(raw.iloc[head])]
    table[ROW] = [i + 1 for i in filled[1:]]
    return table.reset_index(drop=True)


def read_table(path, sheet: str | None = None) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() == ".csv":
        table = _read_csv(path)
    elif sheet:
        list_sheets(path)
        table = _read_sheet(path, sheet)
    else:
        tables = [_read_sheet(path, name) for name in list_sheets(path)]
        # foaia in care se recunosc cele mai multe coloane; la egalitate, prima
        table = max(tables, key=lambda t: sum(v is not None for v in propose_mapping(t.columns).values()))
    if table.empty:
        raise ImportError_(f"Fișierul „{path.name}” este gol sau conține doar antetul.")
    if table.columns.duplicated().any():
        names = ", ".join(sorted(set(table.columns[table.columns.duplicated()])))
        raise ImportError_(f"Există coloane cu același nume: {names}. Redenumește-le și încearcă din nou.")
    return table


_WIDE = re.compile(r"^(od600|od600t0|od600initial)(?:g|godeu|godeul)(\d+)$")


def to_long(table: pd.DataFrame) -> pd.DataFrame:
    """Transforma tabelul cu godeurile alaturate (OD600 G1, OD600 G2…) intr-un rand pe godeu.

    Tabelele care au deja un rand pe godeu sunt intoarse neschimbate.
    """
    wells: dict[int, dict[str, str]] = {}
    for column in table.columns:
        match = _WIDE.match(_key(column))
        if match:
            wells.setdefault(int(match[2]), {})["OD600" if match[1] == "od600" else "OD600_t0"] = column
    if not any(len(pair) == 2 for pair in wells.values()):
        return table
    used = {column for pair in wells.values() for column in pair.values()}
    names = {"technical_replicate_id", "OD600", "OD600_t0"}
    shared = [c for c in table.columns if c not in used and c not in names]
    parts = []
    for number, pair in sorted(wells.items()):
        part = table[shared].copy()
        part["technical_replicate_id"] = f"G{number}"
        for name in ("OD600_t0", "OD600"):
            part[name] = table[pair[name]] if name in pair else None
        parts.append(part)
    return pd.concat([p.astype(object) for p in parts]).sort_values(ROW, kind="stable").reset_index(drop=True)


def apply_mapping(table: pd.DataFrame, mapping: dict[str, str | None]) -> pd.DataFrame:
    data = pd.DataFrame({ROW: table[ROW]})
    for name in COLUMNS:
        column = mapping.get(name)
        data[name] = table[column] if column in table.columns else None
    return data.astype({c: object for c in COLUMNS})
