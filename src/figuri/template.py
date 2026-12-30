"""Sablonul Excel gol si exemplul sintetic."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .validation import CONDITIONS

TIMES = [0.5, 24, 48]
WELLS = ["G1", "G2", "G3"]
HEADER = ["experiment_id", "strain", "treatment", "wavelength", "time_h",
          *(f"OD600_t0 {w}" for w in WELLS), *(f"OD600 {w}" for w in WELLS), "blank"]
FIRST_MEASURE = HEADER.index("OD600_t0 G1") + 1
HELP = [
    "Cum completezi foaia „Date”",
    "1. Fiecare rând este o condiție de lumină la un anumit timp. Cele 3 godeuri (G1, G2, G3) stau unul lângă altul.",
    "2. Completează coloanele galbene: OD600_t0 (OD600 inițial al fiecărui godeu), OD600 (valoarea măsurată) și blank.",
    "3. Dacă blank-ul a fost deja scăzut, lasă coloana blank goală. Programul te va întreba.",
    "4. Cele 3 godeuri din aceeași cultură sunt replici tehnice. Pentru ele experiment_id rămâne același.",
    "5. Pentru un experiment refăcut independent (altă cultură de pornire), copiază toate rândurile dedesubt și scrie EXP2, "
    "apoi EXP3, în coloana experiment_id. De la 3 experimente independente se poate calcula ANOVA.",
    "6. Folosește strain și treatment doar pentru tulpină și tratament, nu pentru numărul replicii.",
    "7. Șterge rândurile pe care nu le folosești. Poți scrie numerele cu virgulă sau cu punct.",
]


def _write(path, measure, experiments: list[str]) -> None:
    book = Workbook()
    sheet = book.active
    sheet.title = "Date"
    sheet.append(HEADER)
    for experiment in experiments:
        for condition in CONDITIONS:
            for time in TIMES:
                sheet.append([experiment, "WT", None, condition, time, *measure(condition, time)])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="FFE699" if cell.column >= FIRST_MEASURE else "D9E1F2")
    for row in sheet.iter_rows(min_row=2, min_col=FIRST_MEASURE, max_col=len(HEADER)):
        for cell in row:
            cell.fill = PatternFill("solid", fgColor="FFF9E5")
    for i in range(1, len(HEADER) + 1):
        sheet.column_dimensions[get_column_letter(i)].width = 14
    sheet.freeze_panes = "A2"
    info = book.create_sheet("Instrucțiuni")
    info.column_dimensions["A"].width = 100
    for line in HELP:
        info.append([line])
        info.cell(info.max_row, 1).alignment = Alignment(wrap_text=True)
    info["A1"].font = Font(bold=True, size=13)
    book.save(Path(path))


def write_template(path) -> None:
    _write(path, lambda condition, time: [None] * (2 * len(WELLS) + 1), ["EXP1"])


def write_example(path, experiments: int = 1) -> None:
    """Valori SINTETICE, generate determinist; nu sunt rezultate experimentale."""
    rng = np.random.default_rng(600)

    def measure(condition, time):
        level = {0.5: 1.1, 24: 4.0, 48: 5.0}[time] * (1 - 0.04 * CONDITIONS.index(condition))
        if experiments > 1:
            level *= np.exp(rng.normal(0, 0.06))
        t0 = [round(0.140 + rng.uniform(-0.01, 0.01), 3) for _ in WELLS]
        return [*t0, *(round(0.04 + (t - 0.04) * level * rng.uniform(0.96, 1.04), 3) for t in t0), 0.04]

    _write(path, measure, [f"SINTETIC_{i + 1}" for i in range(experiments)])
