"""ANOVA lumina x timp pe medii de experiment. Calculele statistice sunt facute de statsmodels si SciPy.

Unitatea de analiza este experimentul: godeurile sunt mediate inainte, deci nu cresc gradele de libertate.
In fiecare experiment se masoara toate conditiile si toti timpii, asa ca ambii factori sunt tratati ca masuratori
repetate. Analiza se face pe ln(crestere), deoarece variatia procentelor creste odata cu media.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats as sps
from statsmodels.stats.anova import AnovaRM
from statsmodels.stats.multitest import multipletests

from .describe import condition_order

ALPHA = 0.05
EFFECTS = {"light": "Lumină", "time": "Timp", "light:time": "Lumină × timp"}


@dataclass
class Stats:
    anova: pd.DataFrame
    comparisons: pd.DataFrame
    n_experiments: int
    residuals: np.ndarray
    fitted: np.ndarray
    shapiro_p: float


def _data(means: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"exp": means["experiment_id"].astype(str), "light": means["wavelength"].astype(str),
                         "time": means["time_h"].map(lambda t: f"{t:g}"), "time_h": means["time_h"],
                         "y": np.log(means["crestere_pct"].astype(float))})


def run(means: pd.DataFrame) -> Stats:
    data = _data(means)
    n = data["exp"].nunique()
    raw = AnovaRM(data, depvar="y", subject="exp", within=["light", "time"]).fit().anova_table
    anova = pd.DataFrame({
        "efect": [EFFECTS[i] for i in raw.index], "F": raw["F Value"].to_numpy(),
        "df1": raw["Num DF"].astype(int).to_numpy(), "df2": raw["Den DF"].astype(int).to_numpy(), "p": raw["Pr > F"].to_numpy()})
    # limita inferioara a corectiei Greenhouse-Geisser: cel mai prudent p cand sfericitatea nu poate fi verificata
    anova["p_conservator"] = np.maximum(anova["p"], sps.f.sf(anova["F"], 1, n - 1))

    additive = smf.ols("y ~ C(light) * C(time) + C(exp)", data).fit()
    return Stats(anova, _versus_dark(data), n, additive.resid.to_numpy(), additive.fittedvalues.to_numpy(),
                 float(sps.shapiro(additive.resid).pvalue))


def _versus_dark(data: pd.DataFrame) -> pd.DataFrame:
    """Fiecare lumina fata de Dark, la fiecare timp, cu experimentul ca bloc si eroarea estimata la acel timp."""
    columns = ["time_h", "comparatie", "raport", "ic_jos", "ic_sus", "t", "df", "p", "p_holm"]
    others = [c for c in condition_order(data["light"]) if c != "Dark"]
    if "Dark" not in set(data["light"]) or not others:
        return pd.DataFrame(columns=columns)
    total = len(others) * data["time"].nunique()
    rows = []
    for time_h, part in data.groupby("time_h"):
        fit = smf.ols("y ~ C(light, Treatment('Dark')) + C(exp)", part).fit()
        interval = fit.conf_int(alpha=ALPHA / total)  # Bonferroni: acoperire simultana de 95%
        for light in others:
            name = f"C(light, Treatment('Dark'))[T.{light}]"
            rows.append((time_h, f"{light} / Dark", np.exp(fit.params[name]), np.exp(interval.loc[name, 0]),
                         np.exp(interval.loc[name, 1]), fit.tvalues[name], int(fit.df_resid), fit.pvalues[name]))
    table = pd.DataFrame(rows, columns=columns[:-1])
    table["p_holm"] = multipletests(table["p"], method="holm")[1]
    return table


def format_p(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"
