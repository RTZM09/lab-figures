"""ANOVA pe date SINTETICE, comparata cu calcule de referinta independente."""
import itertools

import numpy as np
import pytest
from scipy import stats as ref

from conftest import well
from figuri.pipeline import Settings, analyze

LIGHTS = ["Dark", "Red", "Blue"]
TIMES = [0.5, 24, 48]


def rows(n_exp=3, lights=LIGHTS, times=TIMES, wells=2, seed=3):
    rng = np.random.default_rng(seed)
    out = []
    for e, l, t in itertools.product(range(n_exp), lights, times):
        level = (1 + t / 12) * (1 - .1 * lights.index(l)) * np.exp(rng.normal(0, .06))
        for w in range(wells):
            t0 = round(.1 + rng.uniform(0, .01), 4)
            out.append(well(f"G{w + 1}", l, t, t0, round(t0 * level * rng.uniform(.98, 1.02), 5), exp=f"EXP{e + 1}"))
    return out


def run(path, confirmed=True):
    return analyze(path, Settings(blank_mode="coloana", independent_confirmed=confirmed))


def cube(a):
    m = a.experiment_means.assign(y=np.log(a.experiment_means.crestere_pct))
    return m.pivot_table(index="experiment_id", columns=["wavelength", "time_h"], values="y")


def test_anova_matches_sums_of_squares_computed_by_hand(write_csv):
    a = run(write_csv(rows()))
    p = cube(a)
    y = np.array([[[p.loc[e, (l, t)] for t in TIMES] for l in LIGHTS] for e in p.index])  # exp x lumina x timp
    n, L, T = y.shape
    g = y.mean()
    e, l, t = y.mean((1, 2)), y.mean((0, 2)), y.mean((0, 1))
    el, et, lt = y.mean(2), y.mean(1), y.mean(0)
    ss_l = n * T * ((l - g) ** 2).sum()
    ss_el = T * ((el - e[:, None] - l[None] + g) ** 2).sum()
    ss_t = n * L * ((t - g) ** 2).sum()
    ss_et = L * ((et - e[:, None] - t[None] + g) ** 2).sum()
    ss_lt = n * ((lt - l[:, None] - t[None] + g) ** 2).sum()
    fit = (el[:, :, None] + et[:, None, :] + lt[None] - e[:, None, None] - l[None, :, None] - t[None, None, :] + g)
    ss_elt = ((y - fit) ** 2).sum()
    expected = [
        (ss_l / (L - 1)) / (ss_el / ((L - 1) * (n - 1))),
        (ss_t / (T - 1)) / (ss_et / ((T - 1) * (n - 1))),
        (ss_lt / ((L - 1) * (T - 1))) / (ss_elt / ((L - 1) * (T - 1) * (n - 1)))]
    table = a.stats.anova
    assert list(table.efect) == ["Lumină", "Timp", "Lumină × timp"]
    np.testing.assert_allclose(table.F, expected, rtol=1e-6)
    np.testing.assert_allclose(table.p, ref.f.sf(table.F, table.df1, table.df2), rtol=1e-9)
    assert (table.p_conservator >= table.p - 1e-12).all()


def test_two_lights_reduce_to_paired_t_test(write_csv):
    a = run(write_csv(rows(lights=["Dark", "Blue"])))
    p = cube(a)
    for r in a.stats.comparisons.itertuples():
        t = ref.ttest_rel(p[("Blue", r.time_h)], p[("Dark", r.time_h)])
        assert r.p == pytest.approx(t.pvalue)
        assert r.raport == pytest.approx(np.exp((p[("Blue", r.time_h)] - p[("Dark", r.time_h)]).mean()))


def test_holm_correction_and_interval_cover_all_comparisons(write_csv):
    c = run(write_csv(rows())).stats.comparisons
    assert len(c) == 6 and set(c.comparatie) == {"Red / Dark", "Blue / Dark"}
    order = c.sort_values("p")
    holm = np.maximum.accumulate(order.p.to_numpy() * np.arange(6, 0, -1)).clip(max=1)
    np.testing.assert_allclose(order.p_holm, holm)
    assert ((c.ic_jos < c.raport) & (c.raport < c.ic_sus)).all()


def test_wells_do_not_change_degrees_of_freedom(write_csv):
    few = run(write_csv(rows(wells=1), name="a.csv")).stats.anova
    many = run(write_csv(rows(wells=6), name="b.csv")).stats.anova
    assert list(few.df2) == list(many.df2) == [4, 4, 8]


@pytest.mark.parametrize("n_exp,text", [(1, "pseudoreplicare"), (2, "cel puțin 3")])
def test_blocked_below_three_experiments_even_if_confirmed(write_csv, n_exp, text):
    a = run(write_csv(rows(n_exp)))
    assert a.stats is None and not a.design.can_test
    assert text in a.design.reason


def test_blocked_until_independence_is_confirmed(write_csv):
    a = run(write_csv(rows()), confirmed=False)
    assert a.design.can_test and a.stats is None
    assert "confirm" in a.design.reason


def test_blocked_when_a_cell_is_missing(write_csv):
    data = [r for r in rows() if not (r[0] == "EXP2" and r[5] == "Red" and r[6] == 24)]
    a = run(write_csv(data))
    assert a.stats is None and "EXP2" in a.design.reason and "Red" in a.design.reason


def test_blocked_with_a_single_time_or_light(write_csv):
    assert run(write_csv(rows(times=[24]))).stats is None
    assert run(write_csv(rows(lights=["Dark"]))).stats is None


def test_blocked_when_growth_is_not_positive(write_csv):
    data = [(*r[:8], 0, r[9]) if r[0] == "EXP1" and r[5] == "Blue" and r[6] == 24 else r for r in rows()]
    a = run(write_csv(data))
    assert a.stats is None and "pozitiv" in a.design.reason


def test_identical_experiments_are_refused(write_csv):
    data = [well("G1", l, t, .1, round(.1 * (1 + t / 12), 4), exp=f"EXP{e}") for e in range(3) for l in LIGHTS for t in TIMES]
    a = run(write_csv(data))
    assert a.stats is None and "identice" in a.design.reason


def test_single_well_experiments_raise_a_warning(write_csv):
    a = run(write_csv(rows(wells=1)))
    assert "un_godeu_pe_experiment" in [p.code for p in a.problems]


def test_without_dark_there_are_no_comparisons(write_csv):
    s = run(write_csv(rows(lights=["Red", "Blue"]))).stats
    assert len(s.anova) == 3 and s.comparisons.empty


def test_conservative_p_is_never_smaller_even_when_f_is_below_one(tmp_path):
    from figuri import template
    path = tmp_path / "e.xlsx"
    template.write_example(path, experiments=3)
    s = run(path).stats
    assert (s.anova.F < 1).any()
    assert (s.anova.p_conservator >= s.anova.p).all()
    assert list(s.comparisons.comparatie[:4]) == ["Red / Dark", "Green / Dark", "Yellow / Dark", "Blue / Dark"]
