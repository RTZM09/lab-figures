"""Normalizari. Fiecare are nume si formula explicite, ca sa nu fie confundate intre ele."""
import pandas as pd

INITIAL_OD = "pct_od600_initial"
FORMULA = "creștere (%) = 100 × (OD600 − blank) / (OD600_t0 − blank), pentru fiecare godeu"
DESCRIPTION = "% din OD600 inițial al aceluiași godeu (NU % din controlul Dark și NU % din controlul solventului)"


def percent_of_initial(points: pd.DataFrame) -> pd.DataFrame:
    """Pastreaza coloanele brute si adauga crestere_pct."""
    result = points.copy()
    result["crestere_pct"] = 100 * (result["OD600"] - result["blank"]) / (result["OD600_t0"] - result["blank"])
    return result
