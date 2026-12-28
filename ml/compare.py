"""Compare models with a simple baseline, the same way for every question."""

import logging
import os

os.environ.setdefault("MLFLOW_LOGGING_LEVEL", "WARNING")
import mlflow
import numpy as np
from sklearn.base import clone
from sklearn.model_selection import TimeSeriesSplit

logging.getLogger("alembic").setLevel(logging.WARNING)
TEST_SHARE = 0.25


def split_by_day(dates, share=TEST_SHARE):
    """True for the training rows. The latest days are for testing, and no day is on both sides."""
    days = np.unique(dates)
    return dates < days[int(len(days) * (1 - share))]


def cross_validate(model, X, y, dates, loss):
    """Average loss when training on earlier days and checking on the days that follow."""
    days = np.unique(dates)
    losses = []
    for earlier, later in TimeSeriesSplit(5).split(days):
        fit, check = np.isin(dates, days[earlier]), np.isin(dates, days[later])
        losses.append(loss(y[check], predict(clone(model).fit(X[fit], y[fit]), X[check])))
    return float(np.mean(losses))


def predict(model, X):
    return model.predict_proba(X)[:, 1] if hasattr(model, "predict_proba") else model.predict(X)


def compare(question, candidates, X, y, dates, measures):
    """Pick a model on the training days, then score every candidate once on the test days.

    candidates: name -> model, with "baseline" among them. measures: name -> loss, the first
    one decides. A model that doesn't also beat the baseline on the test days isn't used.
    """
    train = split_by_day(dates)
    decider, loss = next(iter(measures.items()))
    mlflow.set_experiment(question)
    results = {}
    for name, model in candidates.items():
        cv = cross_validate(model, X[train], y[train], dates[train], loss)
        predicted = predict(clone(model).fit(X[train], y[train]), X[~train])
        scores = {m: float(f(y[~train], predicted)) for m, f in measures.items()}
        results[name] = {"cv": cv, "scores": scores, "predicted": predicted}
    best = min(results, key=lambda n: results[n]["cv"])
    baseline = results["baseline"]["scores"]
    if results[best]["scores"][decider] >= baseline[decider]:
        best = "baseline"

    rows = []
    for name, result in results.items():
        with mlflow.start_run(run_name=name) as run:
            mlflow.log_params({"model": str(candidates[name]), "features": list(X.columns),
                               "train_rows": int(train.sum()), "test_rows": int((~train).sum()),
                               "last_train_day": str(dates[train].max())})
            mlflow.log_metrics({f"cv_{decider}": result["cv"], **result["scores"]})
            mlflow.set_tag("is_used", name == best)
        result["run_id"] = run.info.run_id
        rows += [{"model_name": f"{question}/{name}", "run_id": run.info.run_id, "metric": m,
                  "value": v, "baseline_value": baseline[m], "is_used": name == best}
                 for m, v in result["scores"].items()]
        print(f"{question}/{name}: cv {result['cv']:.4f}, test",
              ", ".join(f"{m} {v:.4f}" for m, v in result["scores"].items()),
              "<- used" if name == best else "")
    return best, results[best], ~train, rows
