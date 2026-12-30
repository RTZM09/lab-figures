"""Sablonul Excel gol si exemplul sintetic."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .validation import CONDITIONS

HEADER = ["experiment_id", "technical_replicate_id", "strain", "treatment", "wavelength", "time_h", "OD600_t0", "OD600", "blank"]
TIMES = [0.5, 24, 48]
WELLS = ["G1", "G2", "G3"]
HELP = [
    "Cum completezi foaia „Date”",
    "1. Fiecare rând este un godeu măsurat la un anumit timp.",
    "2. Completează coloanele galbene: OD600_t0 (OD600 inițial al aceluiași godeu), OD600 (valoarea măsurată) și blank.",
    "3. Dacă blank-ul a fost deja scăzut, lasă coloana blank goală. Programul te va întreba.",
    "4. Pentru un experiment nou, independent (altă zi, altă cultură de pornire), adaugă rânduri sub cele existente "
    "și scrie EXP2, EXP3… în coloana experiment_id.",
    "5. Trei godeuri din același experiment sunt replici tehnice. Ele NU sunt experimente diferite.",
    "6. Șterge rândurile pe care nu le folosești. Poți scrie numerele cu virgulă sau cu punct.",
]


def _write(path, measure, experiment: str) -> None:
    book = Workbook()
    sheet = book.active
    sheet.title = "Date"
    sheet.append(HEADER)
    for condition in CONDITIONS:
        for time in TIMES:
            for well in WELLS:
                sheet.append([experiment, well, "WT", None, condition, time, *measure(condition, time)])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        fill = "FFE699" if cell.column > 6 else "D9E1F2"
        cell.fill = PatternFill("solid", fgColor=fill)
    for row in sheet.iter_rows(min_row=2, min_col=7, max_col=9):
        for cell in row:
            cell.fill = PatternFill("solid", fgColor="FFF9E5")
    for column in "ABCDEFGHI":
        sheet.column_dimensions[column].width = 22 if column in "AB" else 13
    sheet.freeze_panes = "A2"
    info = book.create_sheet("Instrucțiuni")
    info.column_dimensions["A"].width = 100
    for line in HELP:
        info.append([line])
        info.cell(info.max_row, 1).alignment = Alignment(wrap_text=True)
    info["A1"].font = Font(bold=True, size=13)
    book.save(Path(path))


def write_template(path) -> None:
    _write(path, lambda condition, time: (None, None, None), "EXP1")


def write_example(path) -> None:
    """Valori SINTETICE, generate determinist; nu sunt rezultate experimentale."""
    rng = np.random.default_rng(600)

    def measure(condition, time):
        level = {0.5: 1.1, 24: 4.0, 48: 5.0}[time] * (1 - 0.04 * CONDITIONS.index(condition))
        t0 = round(0.140 + rng.uniform(-0.01, 0.01), 3)
        return t0, round(0.04 + (t0 - 0.04) * level * rng.uniform(0.96, 1.04), 3), 0.04

    _write(path, measure, "SINTETIC_1")
