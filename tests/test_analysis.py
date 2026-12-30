"""Teste pe date SINTETICE. Valorile asteptate sunt calculate manual sau cu NumPy/SciPy."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from conftest import COLS, well
from figuri.pipeline import AnalysisBlocked, Settings, analyze, require_ready

DATA = Path(__file__).parent / "date"


def run(path, **kw):
    kw.setdefault("blank_mode", "coloana")
    return analyze(path, Settings(**kw))


def codes(a, level=None):
    return [p.code for p in a.problems if level is None or p.level == level]


def test_growth_percent_subtracts_blank_from_both(write_csv):
    a = run(write_csv([well(t0=0.15, od=0.35, blank=0.05)]))
    assert a.points["crestere_pct"].iloc[0] == pytest.approx(300.0)


def test_each_well_uses_its_own_t0(write_csv):
    a = run(write_csv([well("G1", t0=0.1, od=0.2), well("G2", t0=0.2, od=0.2)]))
    assert list(a.points["crestere_pct"]) == pytest.approx([200.0, 100.0])


def test_mean_and_sample_sd_of_technical_wells(write_csv):
    a = run(write_csv([well("G1", t0=1, od=.9), well("G2", t0=1, od=1.0), well("G3", t0=1, od=1.1)]))
    g = a.summary.iloc[0]
    assert (g.medie, g.sd) == pytest.approx((100.0, 10.0))
    assert (g.n_tehnic, g.n_biologic) == (3, 1)
    assert a.error_kind == "tehnic"


def test_matches_reference_statistics_package(write_csv):
    rng = np.random.default_rng(1)
    t0, od = rng.uniform(.08, .12, 6), rng.uniform(.3, .6, 6)
    a = run(write_csv([well(f"G{i}", t0=x, od=y) for i, (x, y) in enumerate(zip(t0, od))]))
    ref = stats.describe(100 * od / t0, ddof=1)
    assert a.summary.medie[0] == pytest.approx(ref.mean)
    assert a.summary.sd[0] == pytest.approx(np.sqrt(ref.variance))


def test_matches_independent_rust_implementation():
    a = run(DATA / "date_sintetice_figura1.csv")
    ref = pd.read_csv(DATA / "tabela_descriptiva_figura1.csv")
    m = a.summary.merge(ref, left_on=["wavelength", "time_h"], right_on=["conditie", "time_h"])
    assert len(m) == len(ref) == 15
    # referinta e tiparita cu 4 zecimale
    np.testing.assert_allclose(m.medie, m.medie_pct, atol=6e-5)
    np.testing.assert_allclose(m.sd, m.sd_tehnic_pct, atol=6e-5)


def test_single_well_has_no_sd(write_csv):
    assert np.isnan(run(write_csv([well()])).summary.sd[0])


def test_independent_experiments_are_averaged_before_summary(write_csv):
    # EXP1: 100 si 200 -> 150; EXP2: 300 -> 300. Media experimentelor 225, nu media godeurilor 200.
    a = run(write_csv([well("G1", t0=1, od=1), well("G2", t0=1, od=2), well("G1", t0=1, od=3, exp="EXP2")]))
    g = a.summary.iloc[0]
    assert g.medie == pytest.approx(225)
    assert g.sd == pytest.approx(np.std([150, 300], ddof=1))
    assert (g.n_tehnic, g.n_biologic) == (3, 2)
    assert a.error_kind == "experimente"


def test_group_with_one_experiment_gets_no_sd_when_others_have_more(write_csv):
    a = run(write_csv([well("G1"), well("G1", exp="EXP2"), well("G1", "Blue"), well("G2", "Blue", od=.3)]))
    blue = a.summary[a.summary.wavelength == "Blue"].iloc[0]
    assert np.isnan(blue.sd)


def test_cultures_inside_one_experiment_do_not_raise_biological_n(write_csv):
    a = run(write_csv([well("G1", bio="B1"), well("G1", bio="B2", od=.3)]))
    assert a.summary.n_biologic[0] == 1
    assert "culturi_in_experiment" in codes(a)


def test_missing_blank_requires_explicit_choice(write_csv):
    path = write_csv([well()[:-1]], cols=COLS[:-1])
    a = analyze(path, Settings())
    assert a.needs_blank_choice
    with pytest.raises(AnalysisBlocked, match="blank"):
        require_ready(a)
    ok = run(path, blank_mode="deja_scazut")
    require_ready(ok)
    assert ok.summary.medie[0] == pytest.approx(200)


def test_empty_blank_column_counts_as_missing(write_csv):
    assert analyze(write_csv([well(blank="")]), Settings()).needs_blank_choice


def test_partly_filled_blank_column_is_a_row_error(write_csv):
    a = run(write_csv([well("G1", blank=.01), well("G2", blank="")]))
    assert codes(a, "eroare") == ["blank_lipsa"]
    assert len(a.points) == 1


@pytest.mark.parametrize("t0,code", [(0.05, "numitor"), (0.0505, "numitor"), (0.02, "numitor"), ("", "valoare_lipsa"), ("abc", "valoare_invalida")])
def test_bad_denominator_or_t0_is_reported_with_row(write_csv, t0, code):
    a = run(write_csv([well("G1", t0=t0, blank=.05), well("G2", t0=.15, blank=.05)]))
    err = [p for p in a.problems if p.level == "eroare"]
    assert [(p.code, p.row) for p in err] == [(code, 2)]
    assert list(a.points._rand) == [3]


def test_errors_block_until_exclusion_is_confirmed(write_csv):
    path = write_csv([well("G1"), well("G2", od="")])
    with pytest.raises(AnalysisBlocked, match="confirm"):
        require_ready(run(path))
    require_ready(run(path, exclude_errors=True))


def test_conflicting_duplicates_are_all_excluded(write_csv):
    a = run(write_csv([well("G1", od=.2), well("G1", od=.4), well("G2")]))
    assert [(p.code, p.row) for p in a.problems if p.level == "eroare"] == [("duplicat", 2), ("duplicat", 3)]
    assert list(a.points._rand) == [4]


def test_condition_spelling_variants_are_one_group(write_csv):
    a = run(write_csv([well("G1", "blue"), well("G2", " Blue "), well("G3", "Albastru")]))
    assert list(a.summary.wavelength) == ["Blue"]


def test_identical_t0_in_group_warns(write_csv):
    assert "t0_identic" in codes(run(write_csv([well("G1", t0=.1), well("G2", t0=.1)])))
    assert "t0_identic" not in codes(run(write_csv([well("G1", t0=.1), well("G2", t0=.11)])))


def test_growth_below_blank_warns_but_is_kept(write_csv):
    a = run(write_csv([well(t0=.2, od=.04, blank=.05)]))
    assert "sub_blank" in codes(a, "avertisment")
    assert a.points.crestere_pct[0] < 0


def test_multiple_strains_must_be_chosen(write_csv):
    path = write_csv([well(strain="WT"), well(strain="M1", od=.4)])
    a = run(path)
    assert len(a.subsets) == 2 and a.needs_subset_choice
    with pytest.raises(AnalysisBlocked, match="tulpin"):
        require_ready(a)
    b = run(path, subset=a.subsets[1])
    require_ready(b)
    assert len(b.points) == 1


def test_missing_required_column_blocks(write_csv):
    a = run(write_csv([("Dark", 24, .1)], cols=["wavelength", "time_h", "OD600_t0"]))
    assert a.missing_columns == ["OD600"]
    with pytest.raises(AnalysisBlocked, match="OD600"):
        require_ready(a)


def test_missing_experiment_column_warns_and_counts_one(write_csv):
    a = run(write_csv([("Dark", 24, .1, .2, 0)], cols=["wavelength", "time_h", "OD600_t0", "OD600", "blank"]))
    assert "experiment_lipsa" in codes(a)
    assert a.summary.n_biologic[0] == 1


def test_conditions_follow_manuscript_order(write_csv):
    a = run(write_csv([well(cond=c) for c in ("Blue", "Yellow", "Dark", "Green", "Red")]))
    assert list(a.summary.wavelength) == ["Dark", "Red", "Green", "Yellow", "Blue"]


def test_synthetic_ids_are_flagged(write_csv):
    assert run(write_csv([well(exp="SINTETIC_1")])).synthetic
    assert not run(write_csv([well()])).synthetic


def test_same_input_gives_identical_results(write_csv):
    path = write_csv([well("G1", t0=.11), well("G2", od=.33)])
    pd.testing.assert_frame_equal(run(path).summary, run(path).summary)


WIDE = ["experiment_id", "strain", "wavelength", "time_h", "OD600_t0 G1", "OD600_t0 G2", "OD600 G1", "OD600 G2", "blank"]


def test_wells_side_by_side_equal_one_row_per_well(write_csv):
    wide = run(write_csv([("EXP1", "WT", "Dark", 24, .1, .2, .3, .4, .05)], cols=WIDE, name="w.csv"))
    long = run(write_csv([well("G1", t0=.1, od=.3, blank=.05), well("G2", t0=.2, od=.4, blank=.05)]))
    pd.testing.assert_frame_equal(wide.summary, long.summary)
    assert list(wide.points.technical_replicate_id) == ["G1", "G2"]
    assert len(wide.view) == 1


def test_error_in_wide_table_names_row_and_well(write_csv):
    a = run(write_csv([("EXP1", "WT", "Dark", 24, .1, .2, .3, "", .05)], cols=WIDE))
    [error] = a.errors
    assert error.row == 2 and "G2" in error.message
    assert len(a.points) == 1


def test_replicates_written_as_treatment_are_explained(write_csv):
    a = run(write_csv([well("", treat=f"R{i}") for i in (1, 2, 3)]))
    assert "replici_ca_tratament" in codes(a)
    real = run(write_csv([well(treat="CAF"), well(treat="CGA")]))
    assert "replici_ca_tratament" not in codes(real)
