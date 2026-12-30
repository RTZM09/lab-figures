import pandas as pd
import pytest

COLS = ["experiment_id", "biological_replicate_id", "technical_replicate_id", "strain",
        "treatment", "wavelength", "time_h", "OD600_t0", "OD600", "blank"]


@pytest.fixture
def write_csv(tmp_path):
    """Scrie un CSV SINTETIC din tupluri in ordinea COLS."""
    def _write(rows, name="date.csv", cols=COLS, sep=","):
        path = tmp_path / name
        lines = [sep.join(cols)] + [sep.join(str(v) for v in r) for r in rows]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path
    return _write


@pytest.fixture
def write_xlsx(tmp_path):
    def _write(rows, name="date.xlsx", cols=COLS, sheet="Date"):
        path = tmp_path / name
        pd.DataFrame(rows, columns=cols).to_excel(path, index=False, sheet_name=sheet)
        return path
    return _write


def well(tech="G1", cond="Dark", time=24, t0=0.1, od=0.2, blank=0, exp="EXP1", bio="B1",
         strain="WT", treat="none"):
    return (exp, bio, tech, strain, treat, cond, time, t0, od, blank)
