"""Fluxul complet de calcul: acelasi fisier + aceleasi setari = acelasi rezultat."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import describe, design, importer, normalize, validation
from . import stats as statistics
from .validation import ERROR, SUBSET, Problem

BLANK_MODES = {
    "coloana": "blank-ul din fișier, scăzut din OD600 și din OD600 inițial",
    "deja_scazut": "blank-ul era deja scăzut din valorile din fișier (declarat de utilizatoare)",
    "fara_corectie": "fără corecție de blank (declarat de utilizatoare)",
}


@dataclass
class Settings:
    sheet: str | None = None
    mapping: dict[str, str | None] | None = None
    blank_mode: str | None = None
    exclude_errors: bool = False
    subset: dict[str, str] | None = None
    min_denominator: float = 0.001
    independent_confirmed: bool = False  # utilizatoarea confirma ca experimentele sunt independente
    figure: dict = field(default_factory=dict)


@dataclass
class Analysis:
    settings: Settings
    view: pd.DataFrame  # tabelul asa cum este in fisier
    table: pd.DataFrame  # un rand pe godeu
    mapping: dict[str, str | None]
    missing_columns: list[str]
    needs_blank_choice: bool = False
    needs_subset_choice: bool = False
    subsets: list[dict[str, str]] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    points: pd.DataFrame = field(default_factory=pd.DataFrame)
    summary: pd.DataFrame = field(default_factory=pd.DataFrame)
    experiment_means: pd.DataFrame = field(default_factory=pd.DataFrame)
    error_kind: str = describe.TECHNICAL
    design: design.Design | None = None
    stats: statistics.Stats | None = None
    synthetic: bool = False

    @property
    def errors(self) -> list[Problem]:
        return [p for p in self.problems if p.level == ERROR]


class AnalysisBlocked(Exception):
    """Mai este nevoie de o decizie a utilizatoarei; mesajul spune care."""


def analyze(path, settings: Settings) -> Analysis:
    view = importer.read_table(path, settings.sheet)
    table = importer.to_long(view)
    mapping = settings.mapping or importer.propose_mapping(c for c in table.columns if c != importer.ROW)
    missing = [c for c in importer.REQUIRED if not mapping.get(c)]
    result = Analysis(settings, view, table, mapping, missing)
    if missing:
        return result

    data = importer.apply_mapping(table, mapping)
    result.synthetic = any(str(v).upper().startswith(("SINTETIC", "SYNTH")) for v in data["experiment_id"])
    no_blank = validation.blank_is_missing(data)
    result.needs_blank_choice = settings.blank_mode not in BLANK_MODES or (no_blank and settings.blank_mode == "coloana")
    if not no_blank and settings.blank_mode is None:
        result.needs_blank_choice = False  # coloana exista si este completata: se foloseste
    use_column = not no_blank and settings.blank_mode in (None, "coloana")

    valid, result.problems = validation.check(data, use_column, settings.min_denominator, wide=table is not view)
    result.problems += validation.replicate_in_subset(valid)
    result.subsets = valid[SUBSET].drop_duplicates().to_dict("records")
    if settings.subset is not None:
        for column, value in settings.subset.items():
            valid = valid[valid[column] == value]
        valid = valid.reset_index(drop=True)
    result.needs_subset_choice = settings.subset is None and len(result.subsets) > 1
    result.points = normalize.percent_of_initial(valid)
    result.problems += validation.design_warnings(result.points)
    result.experiment_means = describe.experiment_means(result.points)
    result.design = design.assess(result.points, result.experiment_means, settings.independent_confirmed)
    if len(result.points):
        result.summary, result.error_kind = describe.summarize(result.points, result.experiment_means)
    if result.design.inference_allowed and not result.needs_subset_choice:
        result.stats = statistics.run(result.experiment_means)
    return result


def require_ready(a: Analysis) -> None:
    """Opreste figura si exportul cat timp exista o decizie nerezolvata."""
    if a.missing_columns:
        raise AnalysisBlocked("Lipsesc coloane obligatorii: " + ", ".join(importer.LABELS[c] for c in a.missing_columns) + ".")
    if a.needs_blank_choice:
        raise AnalysisBlocked("Fișierul nu conține valori de blank. Alege cum trebuie tratat blank-ul.")
    if a.points.empty:
        raise AnalysisBlocked("Nu există niciun rând complet și valid. Completează fișierul și încarcă-l din nou.")
    if a.needs_subset_choice:
        raise AnalysisBlocked("Fișierul conține mai multe combinații de tulpină / tratament. Alege una pentru această figură.")
    if a.errors and not a.settings.exclude_errors:
        raise AnalysisBlocked(f"{len(a.errors)} rânduri au erori. Corectează fișierul sau confirmă continuarea fără ele.")
