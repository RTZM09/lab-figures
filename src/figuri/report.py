"""Raportul de metode (romana) si legenda figurii (engleza)."""
from __future__ import annotations

import platform
from importlib.metadata import PackageNotFoundError, version

import matplotlib
import numpy
import pandas

from . import normalize
from .describe import EXPERIMENTS
from .pipeline import BLANK_MODES, Analysis
from .validation import ERROR


def versions() -> dict[str, str]:
    try:
        app = version("figuri-od600")
    except PackageNotFoundError:
        app = "0.1.0"
    return {"aplicatie": app, "python": platform.python_version(), "numpy": numpy.__version__,
            "pandas": pandas.__version__, "matplotlib": matplotlib.__version__}


def blank_mode(a: Analysis) -> str:
    return a.settings.blank_mode or "coloana"


def _range(values) -> str:
    low, high = min(values), max(values)
    return str(low) if low == high else f"{low}–{high}"


def _sd(value) -> str:
    return "–" if pandas.isna(value) else f"{value:.2f}"


def sd_name(a: Analysis) -> str:
    return "SD între experimente" if a.error_kind == EXPERIMENTS else "SD tehnic"


def methods(a: Analysis, source_name: str, sha256: str) -> str:
    out = ["# Raport de metode – Figura 1", ""]
    if a.synthetic:
        out += ["**ATENȚIE: DATE SINTETICE, de exemplu. Nu sunt rezultate experimentale.**", ""]
    used = {k: v for k, v in (a.settings.subset or (a.subsets[0] if a.subsets else {})).items() if v}
    names = {"strain": "tulpină", "treatment": "tratament", "dose": "doză", "dilution": "diluție"}
    out += [
        "## Datele", "",
        f"- Fișier sursă (copiat nemodificat în `original/`): `{source_name}`",
        f"- Amprentă SHA-256: `{sha256}`",
        f"- Rânduri în fișier: {len(a.table)}; godeuri folosite în figură: {len(a.points)}",
        f"- Selecție: {', '.join(f'{names[k]} = {v}' for k, v in used.items()) or 'toate datele'}",
        "- Coloane folosite: " + ", ".join(f"{k} ← „{v}”" for k, v in a.mapping.items() if v), "",
        "## Ce s-a calculat, în ordine", "",
        f"1. Blank: {BLANK_MODES[blank_mode(a)]}.",
        f"2. {normalize.FORMULA[0].upper()}{normalize.FORMULA[1:]}. Normalizare: {normalize.DESCRIPTION}.",
        f"3. Godeurile cu numitor (OD600_t0 − blank) sub {a.settings.min_denominator:g} sunt raportate ca erori.",
    ]
    if a.error_kind == EXPERIMENTS:
        out += ["4. Media godeurilor în fiecare experiment (dacă există mai multe culturi: godeuri → cultură → experiment).",
                "5. Media și SD de eșantion (n−1) între mediile experimentelor. Punctele din figură sunt medii de experiment."]
    else:
        out += ["4. Media și SD de eșantion (n−1) între godeuri. Acesta este SD tehnic. Punctele din figură sunt godeuri."]
    out += ["", "Valorile brute (OD600, OD600_t0, blank) se află lângă procentul calculat în `godeuri.csv`, deci orice "
            "transformare poate fi refăcută.", "",
            "## Rezultate descriptive", "",
            f"| Lumină | Timp (h) | n tehnic | n biologic | Medie (%) | {sd_name(a)} (%) |", "|---|---|---|---|---|---|"]
    out += [f"| {r.wavelength} | {r.time_h:g} | {r.n_tehnic} | {r.n_biologic} | {r.medie:.2f} | {_sd(r.sd)} |"
            for r in a.summary.itertuples()]
    out += ["", "## De ce nu există teste statistice", "", a.design.reason, "", "## Verificarea datelor", ""]
    for p in a.problems:
        where = f"rândul {p.row}: " if p.row else ""
        out.append(f"- [{'EXCLUS' if p.level == ERROR else 'AVERTISMENT'}] {where}{p.message}")
    if not a.problems:
        out.append("Nu au fost găsite probleme.")
    out += ["", "## Versiuni", "", ", ".join(f"{k} {v}" for k, v in versions().items()), ""]
    return "\n".join(out)


def legend(a: Analysis) -> str:
    conditions = ", ".join(dict.fromkeys(a.summary["wavelength"]))
    times = ", ".join(f"{t:g}" for t in sorted(a.summary["time_h"].unique()))
    text = (f"Relative growth under {conditions} conditions at {times} h, expressed as a percentage of the initial OD600 "
            "of each well. ")
    if a.error_kind == EXPERIMENTS:
        n = _range(a.summary["n_biologic"])
        text += (f"Bars show the mean of {n} independent experiments and error bars the standard deviation between experiments; "
                 "each point is the mean of the technical wells of one experiment. ")
    else:
        n = _range(a.summary["n_tehnic"])
        text += (f"Bars show the mean and error bars the standard deviation of {n} technical wells from a single experiment "
                 "(biological n = 1); points are individual wells. ")
    text += "No statistical inference was performed."
    if a.error_kind == EXPERIMENTS and a.summary["sd"].isna().any():
        text += " Groups with a single experiment have no error bar."
    if a.synthetic:
        text = "[SYNTHETIC EXAMPLE DATA – NOT EXPERIMENTAL RESULTS] " + text
    return text + "\n"
