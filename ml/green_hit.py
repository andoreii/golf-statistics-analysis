"""How likely am I to hit the green, from each distance with each club?"""

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import make_column_transformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.compare import compare, predict
from pipeline.warehouse import read, save

# On a par 3 the tee shot is the shot at the green, so its distance is the hole's yardage.
SHOTS = """
    select h.date_key, if(d.par = 3, d.yardage, h.approach_distance_yds) as distance_yds,
           if(d.par = 3, h.tee_club, h.approach_club) as club_code,
           if(d.par = 3, h.tee_result, h.approach_result) = 'green' as hit
    from marts.fct_hole h
    join marts.dim_hole d using (tee_id, hole_number)
    where if(d.par = 3, d.yardage, h.approach_distance_yds) is not null
      and if(d.par = 3, h.tee_club, h.approach_club) is not null
      and if(d.par = 3, h.tee_result, h.approach_result) is not null
    order by h.date_key, h.round_id, h.hole_number"""


def features(numbers):
    return make_column_transformer(
        (numbers, ["distance_yds"]),
        (OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["club_code"]))


CANDIDATES = {
    "baseline": DummyClassifier(strategy="prior"),
    "logistic": make_pipeline(features(StandardScaler()), LogisticRegression()),
    "boosting": make_pipeline(features("passthrough"), HistGradientBoostingClassifier(
        max_iter=60, learning_rate=0.05, max_leaf_nodes=6, min_samples_leaf=40, random_state=0)),
}


def calibration_error(actual, predicted, groups=5):
    """Average gap between the predicted and real hit rate, over equal groups of shots."""
    order = np.argsort(predicted, kind="stable")
    return sum(len(g) * abs(actual[g].mean() - predicted[g].mean())
               for g in np.array_split(order, groups)) / len(order)


def main():
    shots = pd.DataFrame(read(SHOTS))
    X, y = shots[["distance_yds", "club_code"]], shots["hit"].to_numpy(dtype=int)
    best, _, _, metrics = compare("green_hit", CANDIDATES, X, y, shots["date_key"].to_numpy(),
                                  {"log_loss": log_loss, "calibration_error": calibration_error})

    # Only distances and clubs I have really used, in 10-yard steps.
    grid = (X.assign(distance_yds=(X["distance_yds"] + 5) // 10 * 10)
            .value_counts().rename("shots_observed").reset_index()
            .sort_values(["distance_yds", "club_code"]))
    grid["green_probability"] = predict(clone(CANDIDATES[best]).fit(X, y), grid[X.columns])
    save("ml.green_hit_predictions", "distance_yds INT64, club_code STRING, green_probability FLOAT64, "
         "shots_observed INT64", grid.to_dict("records"))
    return metrics
