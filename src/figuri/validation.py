"""Verificari de integritate. Orice rand exclus este raportat cu numarul lui din fisier."""
from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from .importer import LABELS, ROW, is_empty, parse_number

ERROR, WARNING = "eroare", "avertisment"
NUMERIC = ["time_h", "OD600_t0", "OD600"]
IDS = ["experiment_id", "biological_replicate_id", "technical_replicate_id"]
SUBSET = ["strain", "treatment", "dose", "dilution"]

CONDITIONS = ["Dark", "Red", "Green", "Yellow", "Blue"]
_CONDITION_ALIASES = {
    "intuneric": "Dark", "întuneric": "Dark", "rosu": "Red", "roșu": "Red", "verde": "Green",
    "galben": "Yellow", "albastru": "Blue", **{c.lower(): c for c in CONDITIONS},
}


@dataclass(frozen=True)
class Problem:
    level: str
    code: str
    message: str
    row: int | None = None


def clean_condition(value) -> str:
    text = " ".join(str(value).split())
    return _CONDITION_ALIASES.get(text.lower(), text)


def _text(value) -> str:
    if is_empty(value):
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def blank_is_missing(data: pd.DataFrame) -> bool:
    return all(is_empty(v) for v in data["blank"])


def check(data: pd.DataFrame, use_blank_column: bool, threshold: float, wide: bool = False) -> tuple[pd.DataFrame, list[Problem]]:
    """Intoarce randurile valide (numerice) si lista completa a problemelor."""
    problems: list[Problem] = []
    good: list[dict] = []
    has_experiment = not all(is_empty(v) for v in data["experiment_id"])
    has_wells = not all(is_empty(v) for v in data["technical_replicate_id"])
    if not has_experiment:
        problems.append(Problem(WARNING, "experiment_lipsa", "Nu există identificator de experiment: toate datele sunt "
                                "tratate ca provenind dintr-un singur experiment."))
    if not has_wells:
        problems.append(Problem(WARNING, "godeu_lipsa", "Nu există identificator de godeu: rândurile duplicate nu pot fi detectate."))

    for record in data.to_dict("records"):
        row = int(record[ROW])
        errors: list[tuple[str, str]] = []
        clean = {ROW: row, **{c: _text(record[c]) for c in IDS + SUBSET}}
        if is_empty(record["wavelength"]):
            errors.append(("valoare_lipsa", "lipsește condiția de lumină"))
        else:
            clean["wavelength"] = clean_condition(record["wavelength"])
        if has_experiment and not clean["experiment_id"]:
            errors.append(("valoare_lipsa", "lipsește identificatorul experimentului"))
        if has_wells and not clean["technical_replicate_id"]:
            errors.append(("valoare_lipsa", "lipsește identificatorul godeului"))
        clean["experiment_id"] = clean["experiment_id"] or "nespecificat"
        for column in NUMERIC + (["blank"] if use_blank_column else []):
            value = clean[column] = parse_number(record[column])
            if is_empty(record[column]):
                errors.append(("blank_lipsa" if column == "blank" else "valoare_lipsa", f"lipsește {LABELS[column]}"))
            elif pd.isna(value):
                errors.append(("valoare_invalida", f"{LABELS[column]} nu este un număr clar: „{record[column]}”"))
        if not use_blank_column:
            clean["blank"] = 0.0
        if not errors:
            if clean["time_h"] < 0:
                errors.append(("valoare_invalida", "timpul este negativ"))
            if use_blank_column and min(clean["OD600"], clean["OD600_t0"], clean["blank"]) < 0:
                errors.append(("valoare_invalida", "valoare OD600 brută negativă"))
        if not errors:
            denominator = clean["OD600_t0"] - clean["blank"]
            if denominator < threshold:
                errors.append(("numitor", f"OD600 inițial minus blank = {denominator:.4g}, sub pragul {threshold:g}; "
                               "procentul nu poate fi calculat fiabil"))
        if errors:
            well = f"godeul {clean['technical_replicate_id']}: " if wide else ""
            problems.append(Problem(ERROR, errors[0][0], well + "; ".join(m for _, m in errors) + ".", row))
        else:
            good.append(clean)

    columns = [ROW, *IDS, *SUBSET, "wavelength", *NUMERIC, "blank"]
    valid = pd.DataFrame(good, columns=columns)
    if has_wells and not valid.empty:
        copies = valid.duplicated([*IDS, *SUBSET, "wavelength", "time_h"], keep=False)
        for row in valid.loc[copies, ROW]:
            problems.append(Problem(ERROR, "duplicat", "același experiment, godeu, condiție și timp apar de mai multe ori; "
                                    "nu se poate ști care valoare este corectă.", int(row)))
        valid = valid[~copies].reset_index(drop=True)
    return valid, problems


_REPLICATE = re.compile(r"^(g|r|t|rep|replica|replicate|godeu|godeul)?[\s._-]*\d$", re.IGNORECASE)


def replicate_in_subset(valid: pd.DataFrame) -> list[Problem]:
    """Replicile notate la tulpina sau tratament ar fi luate drept seturi de date diferite."""
    for column in ("strain", "treatment"):
        values = set(valid[column]) - {""}
        if len(values) > 1 and all(_REPLICATE.match(v) for v in values):
            return [Problem(WARNING, "replici_ca_tratament", f"Coloana {LABELS[column]} conține {', '.join(sorted(values))}, care "
                            "par numere de replici. Scrie replicile la godeu (G1, G2, G3); altfel sunt tratate ca date diferite "
                            "și poate fi aleasă doar una.")]
    return []


def design_warnings(points: pd.DataFrame) -> list[Problem]:
    """Avertismente despre structura datelor selectate; nu exclud nimic."""
    out: list[Problem] = []
    if points.empty:
        return out
    for row in points.loc[points["OD600"] < points["blank"], ROW]:
        out.append(Problem(WARNING, "sub_blank", "OD600 este sub blank, deci creșterea iese negativă. Verifică blank-ul.", int(row)))
    wells = points.groupby(["experiment_id", "wavelength", "time_h"])
    same = sum(len(g) > 1 and g["OD600_t0"].nunique() == 1 for _, g in wells)
    if same:
        out.append(Problem(WARNING, "t0_identic", f"În {same} din {wells.ngroups} grupuri, toate godeurile au exact același OD600 "
                           "inițial. Dacă t0 nu a fost măsurat separat pe fiecare godeu, SD nu include variația lui t0."))
    sizes = points.groupby(["wavelength", "time_h"]).size()
    if sizes.nunique() > 1:
        out.append(Problem(WARNING, "n_inegal", f"Numărul de godeuri diferă între grupuri (de la {sizes.min()} la {sizes.max()})."))
    expected = points["wavelength"].nunique() * points["time_h"].nunique()
    if len(sizes) < expected:
        out.append(Problem(WARNING, "grup_lipsa", f"Lipsesc date pentru {expected - len(sizes)} combinații lumină × timp."))
    per_group = points.groupby(["experiment_id", "wavelength", "time_h"]).size()
    if points["experiment_id"].nunique() > 1 and (per_group == 1).all():
        out.append(Problem(WARNING, "un_godeu_pe_experiment", "Fiecare experiment are câte un singur godeu. Dacă sunt de fapt godeuri "
                           "din aceeași cultură, scrie același experiment la toate și numește-le G1, G2, G3."))
    if points.groupby("experiment_id")["biological_replicate_id"].nunique().max() > 1:
        out.append(Problem(WARNING, "culturi_in_experiment", "Există mai multe culturi în același experiment. Ele nu cresc n biologic: "
                           "dacă au fost experimente independente, dă-le identificatori de experiment diferiți."))
    return out
