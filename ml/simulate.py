"""Which improvement would save me the most strokes per 18 holes?

Each scenario fixes one in four of the same kind of mistake, so they can be compared fairly.
Savings are what my own better holes suggest, not proof of what practice would achieve.
Scenarios overlap (a missed fairway often leads to a missed green), so don't add them up.
"""

import mlflow
import numpy as np
import pandas as pd

from pipeline.warehouse import read, save

RUNS = 10_000
FIXED = 0.25

HOLES = """
    select h.round_id, h.strokes - h.to_par as par, h.strokes, h.to_par, h.putts, h.penalties,
           h.is_gir, h.is_fairway_hit, h.is_scramble, r.is_complete and r.segment = 'full' as is_full_round
    from marts.fct_hole h
    join marts.fct_round r using (round_id)
    where r.tracking_level = 'full' and h.putts is not null and h.penalties is not null
    order by h.round_id, h.hole_number"""


def scenarios(holes):
    """name -> (holes with the mistake, strokes that count, good holes to compare with).

    With no comparison holes, the strokes that count are the saving itself.
    """
    without_penalties = holes["strokes"] - holes["penalties"]  # penalties have their own scenario
    gir, fairway = holes["is_gir"].eq(True), holes["is_fairway_hit"].eq(True)
    return {
        "fewer three-putts": (holes["putts"] >= 3, holes["putts"] - 2, None),
        "fewer penalties": (holes["penalties"] > 0, holes["penalties"], None),
        "more greens hit": (~gir, without_penalties, gir),
        "more fairways hit": (holes["is_fairway_hit"].eq(False), without_penalties, fairway),
        # an up-and-down makes par, so a failed one costs every stroke over it
        "more up-and-downs": (holes["is_scramble"].eq(False), without_penalties - holes["par"], None),
    }


def strokes_saved(holes, weights):
    """Strokes saved per 18 holes. weights: one row per resample, one column per round (sorted by id)."""
    def total(values):  # by resample and par
        by_round = values.groupby([holes["round_id"], holes["par"]]).sum().unstack(fill_value=0)
        return weights @ by_round.to_numpy(dtype=float)

    played = total(pd.Series(1, holes.index)).sum(axis=1)
    saved = {}
    for name, (mistake, strokes, good) in scenarios(holes).items():
        saving = total(strokes * mistake)
        if good is not None:
            count, mistakes = total(good), total(mistake)
            average = np.divide(total(strokes * good), count, out=np.zeros_like(saving), where=count > 0)
            # No good holes on that par to compare with means no evidence, so no saving.
            saving = np.where(count > 0, saving - mistakes * average, 0)
        saved[name] = FIXED * 18 * saving.sum(axis=1) / played
    return saved


def simulate_rounds(holes, rng, runs=RUNS):
    """Scores over par of made-up rounds: a real round's pars, filled with my real holes on those pars."""
    pars = np.stack(list(holes[holes["is_full_round"]].groupby("round_id")["par"].agg(np.array)))
    layout = pars[rng.integers(len(pars), size=runs)]
    scores = np.zeros_like(layout)
    for par, pool in holes.groupby("par")["to_par"]:
        spots = layout == par
        scores[spots] = rng.choice(pool.to_numpy(), size=spots.sum())
    return scores.sum(axis=1)


def main():
    holes = pd.DataFrame(read(HOLES))
    rng = np.random.default_rng(0)
    rounds = holes["round_id"].nunique()

    # Resampling whole rounds shows how much each answer depends on which rounds I happened to play.
    actual = strokes_saved(holes, np.ones((1, rounds)))
    resampled = strokes_saved(holes, rng.multinomial(rounds, np.full(rounds, 1 / rounds), size=RUNS))
    results = []
    for name in sorted(actual, key=lambda n: -actual[n][0]):
        low, high = np.percentile(resampled[name], [2.5, 97.5])
        results.append({"scenario": name, "strokes_saved": float(actual[name][0]),
                        "saved_low": float(low), "saved_high": float(high)})
        print(f"{name}: {actual[name][0]:.2f} ({low:.2f} to {high:.2f})")
    save("ml.simulation_results", "scenario STRING, strokes_saved FLOAT64, saved_low FLOAT64, "
         "saved_high FLOAT64", results)

    real = holes[holes["is_full_round"]].groupby("round_id")["to_par"].sum()
    simulated = simulate_rounds(holes, rng)
    checks = {"average_to_par": (simulated.mean(), real.mean()), "score_spread": (simulated.std(), real.std())}
    mlflow.set_experiment("round_simulator")
    with mlflow.start_run() as run:
        mlflow.log_params({"runs": RUNS, "share_of_mistakes_fixed": FIXED, "rounds": rounds})
        mlflow.log_metrics({f"{who}_{m}": float(v) for m, pair in checks.items()
                            for who, v in zip(("simulated", "real"), pair)})
    for name, (made, true) in checks.items():
        print(f"{name}: simulated {made:.2f}, real {true:.2f}")
    return [{"model_name": "round_simulator", "run_id": run.info.run_id, "metric": m,
             "value": float(made), "baseline_value": float(true), "is_used": True}
            for m, (made, true) in checks.items()]
