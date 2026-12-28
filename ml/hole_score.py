"""How many strokes will I take on a hole, using only what is known before I play it?"""

import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from ml.compare import compare
from pipeline.warehouse import read, save

# recent_form: average strokes over par per hole in the 60 days before the round, not counting that day.
HOLES = """
    with form as (
        select round_id, avg(to_par / holes_recorded) over (
            order by unix_date(date_key) range between 60 preceding and 1 preceding) as recent_form
        from marts.fct_round where holes_recorded > 0
    )
    select h.round_id, h.hole_number, h.date_key, h.strokes, d.par, d.yardage, d.hcp_index,
           t.slope_rating, form.recent_form
    from marts.fct_hole h
    join marts.dim_hole d using (tee_id, hole_number)
    join marts.dim_tee t using (tee_id)
    join form using (round_id)
    order by h.date_key, h.round_id, h.hole_number"""
NUMBERS = ["yardage", "hcp_index", "slope_rating", "recent_form"]
par = (OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["par"])

CANDIDATES = {
    "baseline": make_pipeline(make_column_transformer(par), LinearRegression()),  # average by par
    "linear": make_pipeline(make_column_transformer(par, (SimpleImputer(), NUMBERS)), LinearRegression()),
    "boosting": make_pipeline(
        make_column_transformer(par, ("passthrough", NUMBERS)),
        HistGradientBoostingRegressor(max_iter=80, learning_rate=0.05, max_leaf_nodes=6,
                                      min_samples_leaf=40, random_state=0)),
}


def main():
    holes = pd.DataFrame(read(HOLES))
    holes["recent_form"] = holes["recent_form"].astype(float)
    _, used, test, metrics = compare(
        "hole_score", CANDIDATES, holes[["par"] + NUMBERS], holes["strokes"].to_numpy(),
        holes["date_key"].to_numpy(),
        {"mean_absolute_error": mean_absolute_error, "root_mean_squared_error": root_mean_squared_error})

    predictions = holes.loc[test, ["round_id", "hole_number"]].assign(
        run_id=used["run_id"], predicted_strokes=used["predicted"], actual_strokes=holes["strokes"])
    save("ml.hole_score_predictions", "round_id STRING, hole_number INT64, run_id STRING, "
         "predicted_strokes FLOAT64, actual_strokes INT64", predictions.to_dict("records"))
    return metrics
