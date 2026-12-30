"""Statistica descriptiva, cu n tehnic si n biologic separate."""
from __future__ import annotations

import pandas as pd

from .validation import CONDITIONS

GROUP = ["wavelength", "time_h"]
TECHNICAL, EXPERIMENTS = "tehnic", "experimente"


def condition_order(values) -> list[str]:
    seen = list(dict.fromkeys(values))
    return sorted(seen, key=lambda c: (CONDITIONS.index(c) if c in CONDITIONS else len(CONDITIONS), seen.index(c)))


def experiment_means(points: pd.DataFrame) -> pd.DataFrame:
    """Godeuri -> cultura -> experiment. Un rand pe experiment, conditie si timp."""
    cultures = points.groupby([*GROUP, "experiment_id", "biological_replicate_id"], as_index=False)["crestere_pct"].mean()
    return cultures.groupby([*GROUP, "experiment_id"], as_index=False)["crestere_pct"].mean()


def summarize(points: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """(rezumat, medii pe experiment, sursa SD). Sursa SD este aceeasi pentru toata figura."""
    means = experiment_means(points)
    kind = EXPERIMENTS if points["experiment_id"].nunique() > 1 else TECHNICAL
    unit = means if kind == EXPERIMENTS else points
    # pandas .std() foloseste ddof=1 (SD de esantion)
    summary = unit.groupby(GROUP)["crestere_pct"].agg(medie="mean", sd="std").reset_index()
    counts = points.groupby(GROUP).agg(n_tehnic=("crestere_pct", "size"), n_biologic=("experiment_id", "nunique")).reset_index()
    summary = summary.merge(counts, on=GROUP)
    order = condition_order(points["wavelength"])
    summary = summary.sort_values(GROUP, key=lambda s: s.map(order.index) if s.name == "wavelength" else s)
    return summary.sort_values("time_h", kind="stable").reset_index(drop=True), means, kind
