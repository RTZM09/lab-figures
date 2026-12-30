"""Ce permite designul experimental. ANOVA se deblocheaza doar pentru experimente independente, confirmate."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

MIN_EXPERIMENTS = 3


@dataclass(frozen=True)
class Design:
    n_experiments: int
    can_test: bool  # designul permite ANOVA; mai ramane confirmarea independentei
    inference_allowed: bool
    reason: str


def _obstacle(means: pd.DataFrame, n: int) -> str:
    """Primul motiv pentru care ANOVA nu este potrivita; gol daca nu exista."""
    if n <= 1:
        return ("Datele provin dintr-un singur experiment biologic (n biologic = 1). Godeurile sunt replici tehnice: arată "
                "precizia măsurătorii, nu variația dintre experimente. O ANOVA pe godeuri ar fi pseudoreplicare, "
                "deci se raportează doar media, SD tehnic și punctele individuale, fără valori p și fără asteriscuri.")
    if n < MIN_EXPERIMENTS:
        return f"Există {n} experimente. Pentru ANOVA este nevoie de cel puțin {MIN_EXPERIMENTS} experimente independente."
    grid = means.pivot_table(index="experiment_id", columns=["wavelength", "time_h"], values="crestere_pct")
    if means["wavelength"].nunique() < 2 or means["time_h"].nunique() < 2:
        return "ANOVA cu doi factori cere cel puțin două condiții de lumină și doi timpi."
    full = pd.MultiIndex.from_product([means["wavelength"].unique(), sorted(means["time_h"].unique())])
    empty = grid.reindex(columns=full).isna().stack([0, 1], future_stack=True)
    missing = [f"{e}: {light} la {time:g} h" for (e, light, time), gone in empty.items() if gone]
    if missing:
        shown = "; ".join(missing[:5]) + ("; …" if len(missing) > 5 else "")
        return f"ANOVA cere toate combinațiile lumină × timp în fiecare experiment. Lipsesc: {shown}."
    if (grid <= 0).any().any():
        return "ANOVA folosește logaritmul creșterii, deci toate valorile trebuie să fie pozitive. Verifică blank-ul și OD600."
    values = grid.to_numpy()
    for i in range(len(values)):
        for j in range(i):
            if np.allclose(values[i], values[j], rtol=1e-9):
                return (f"Experimentele {grid.index[j]} și {grid.index[i]} au valori identice, deci par copiate. "
                        "ANOVA cere măsurători independente.")
    return ""


def assess(points: pd.DataFrame, means: pd.DataFrame, confirmed: bool) -> Design:
    n = int(points["experiment_id"].nunique()) if len(points) else 0
    obstacle = _obstacle(means, n)
    if obstacle:
        return Design(n, False, False, obstacle)
    if not confirmed:
        return Design(n, True, False, f"Există {n} experimente cu date complete. ANOVA nu a fost calculată, pentru că nu s-a "
                      "confirmat că sunt experimente refăcute independent.")
    return Design(n, True, True, f"ANOVA a fost calculată pe mediile a {n} experimente declarate independente.")
