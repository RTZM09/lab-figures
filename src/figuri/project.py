"""Proiect local: copia read-only a originalului, setarile, jurnalul si rezultatele."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import matplotlib as mpl
import pandas as pd

from . import plot_fig1, report
from .pipeline import Settings, analyze, require_ready


class ProjectError(Exception):
    pass


def sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _new_folder(parent: Path, name: str) -> Path:
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "Figura 1"
    parent.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        folder = parent / (safe if number == 1 else f"{safe} ({number})")
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            number += 1


def _journal(a) -> list[dict]:
    return [
        {"pas": "import", "randuri": len(a.table), "coloane": {k: v for k, v in a.mapping.items() if v}},
        {"pas": "blank", "mod": report.blank_mode(a)},
        {"pas": "excluderi", "confirmate": a.settings.exclude_errors, "randuri": [{"rand": p.row, "motiv": p.message} for p in a.errors]},
        {"pas": "selectie", "valori": a.settings.subset, "godeuri": len(a.points)},
        {"pas": "normalizare", "tip": report.normalize.INITIAL_OD, "formula": report.normalize.FORMULA},
        {"pas": "rezumat", "sd": a.error_kind, "experimente": a.design.n_experiments, "inferenta": a.stats is not None},
    ]


def _discard(folder: Path) -> None:
    """Sterge un folder abia creat de noi, ramas incomplet."""
    for item in folder.rglob("*"):
        if item.is_file():
            item.chmod(0o644)  # pe Windows, fisierele read-only nu pot fi sterse
    shutil.rmtree(folder)


def _write(folder: Path, source: Path, before: str, a, settings: Settings, fig) -> None:
    (folder / "original").mkdir()
    copy = folder / "original" / source.name
    shutil.copyfile(source, copy)
    if sha256(copy) != before:
        raise ProjectError("Fișierul sursă s-a schimbat în timpul salvării. Închide-l în Excel și încearcă din nou.")
    copy.chmod(0o444)

    plot_fig1.export(fig, folder)
    points = a.points.rename(columns={"_rand": "rand_in_fisier"})
    a.summary.to_csv(folder / "rezumat.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    points.to_csv(folder / "godeuri.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    with pd.ExcelWriter(folder / "tabele.xlsx", engine="openpyxl") as book:
        a.summary.to_excel(book, sheet_name="Rezumat", index=False)
        a.experiment_means.to_excel(book, sheet_name="Medii pe experiment", index=False)
        points.to_excel(book, sheet_name="Godeuri", index=False)
        if a.stats:
            a.stats.anova.to_excel(book, sheet_name="ANOVA", index=False)
            a.stats.comparisons.to_excel(book, sheet_name="Comparatii", index=False)
    if a.stats:
        with mpl.rc_context(plot_fig1.STYLE):
            plot_fig1.diagnostic(a.stats).savefig(folder / "diagnostic_anova.png", dpi=200, facecolor="white")
    (folder / "raport_metode.md").write_text(report.methods(a, source.name, before), encoding="utf-8")
    (folder / "legenda_figura.txt").write_text(report.legend(a), encoding="utf-8")
    record = {
        "format": 1, "creat": datetime.now().isoformat(timespec="seconds"), "versiuni": report.versions(),
        "original": source.name, "sha256": before, "date_sintetice": a.synthetic, "setari": asdict(settings),
        "jurnal": _journal(a), "avertismente": [asdict(p) for p in a.problems],
    }
    (folder / "proiect.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")


def save(source, settings: Settings, parent, name: str) -> Path:
    """Recalculeaza totul din fisier si scrie un folder nou. Nu suprascrie nimic."""
    source = Path(source)
    before = sha256(source)
    a = analyze(source, settings)
    require_ready(a)
    fig = plot_fig1.build(a, plot_fig1.FigureOptions(**settings.figure))

    folder = _new_folder(Path(parent), name)
    try:
        _write(folder, source, before, a, settings, fig)
    except BaseException:
        _discard(folder)
        raise
    return folder


def load(folder) -> tuple[Path, Settings]:
    folder = Path(folder)
    try:
        record = json.loads((folder / "proiect.json").read_text(encoding="utf-8"))
        source = folder / "original" / Path(record["original"]).name
        settings = Settings(**record["setari"])
        expected = record["sha256"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ProjectError("Folderul ales nu este un proiect salvat de această aplicație.") from exc
    if not source.is_file():
        raise ProjectError("Copia fișierului original lipsește din proiect.")
    if sha256(source) != expected:
        raise ProjectError("Copia fișierului original a fost modificată după salvare; rezultatele nu mai pot fi garantate.")
    return source, settings
