"""Ce permite designul experimental. In aceasta versiune inferenta nu este activata niciodata automat."""
from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class Design:
    n_experiments: int
    inference_allowed: bool
    reason: str


def assess(points: pd.DataFrame) -> Design:
    n = int(points["experiment_id"].nunique()) if len(points) else 0
    if n <= 1:
        reason = ("Datele provin dintr-un singur experiment biologic (n biologic = 1). Godeurile sunt replici tehnice: arată "
                  "precizia măsurătorii, nu variația dintre experimente. Un test statistic pe godeuri ar fi pseudoreplicare, "
                  "deci se raportează doar media, SD tehnic și punctele individuale, fără valori p și fără asteriscuri.")
    else:
        reason = (f"Există {n} experimente independente declarate. Se raportează media și SD între experimente. Testele statistice "
                  "nu sunt incluse în această versiune: ele cer verificarea designului (blocare pe experiment, structura "
                  "măsurătorilor în timp, reziduuri) și corecție pentru comparații multiple.")
    return Design(n, False, reason)
