from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from ml.compare import split_by_day
from ml.green_hit import calibration_error
from ml.simulate import simulate_rounds, strokes_saved

COLUMNS = ["round_id", "par", "strokes", "putts", "penalties", "is_gir", "is_fairway_hit", "is_scramble"]


@pytest.fixture
def holes():
    frame = pd.DataFrame([
        ("a", 4, 4, 2, 0, True, True, None),
        ("a", 4, 7, 3, 1, False, False, False),
        ("b", 4, 5, 2, 0, False, True, False),
        ("b", 3, 3, 1, 0, False, None, True),
    ], columns=COLUMNS)
    return frame.assign(to_par=frame["strokes"] - frame["par"], is_full_round=True)


def test_savings_worked_out_by_hand(holes):
    saved = {k: v[0] for k, v in strokes_saved(holes, np.ones((1, 2))).items()}
    per_mistake = 0.25 * 18 / 4  # a quarter fixed, four holes scaled up to 18
    assert saved == pytest.approx({
        "fewer three-putts": 1 * per_mistake,
        "fewer penalties": 1 * per_mistake,
        # Par 4s missed in 6 and 5 without penalties, against 4 when hit. No par 3 green was hit to compare.
        "more greens hit": 3 * per_mistake,
        "more fairways hit": 1.5 * per_mistake,  # 6 against an average of 4.5
        "more up-and-downs": 3 * per_mistake,  # 2 over par without the penalty, and 1 over
    })


def test_resampling_only_the_first_round(holes):
    saved = strokes_saved(holes, np.array([[2, 0]]))
    assert saved["fewer three-putts"][0] == pytest.approx(0.25 * 18 / 2)


def test_simulated_rounds_keep_the_pars_and_scores_of_real_ones(holes):
    assert set(simulate_rounds(holes, np.random.default_rng(0), runs=500)) <= set(range(0, 7))
    level = holes.assign(to_par=1)
    assert set(simulate_rounds(level, np.random.default_rng(0), runs=50)) == {2}


def test_no_day_is_used_for_both_training_and_testing():
    dates = np.array([date(2026, 1, 1) + timedelta(days=i // 3) for i in range(60)])
    train = split_by_day(dates)
    assert dates[train].max() < dates[~train].min()
    assert (~train).sum() == 15


def test_calibration_error():
    actual = np.array([0, 0, 1, 1])
    assert calibration_error(actual, np.array([0.0, 0.0, 1.0, 1.0]), groups=2) == 0
    assert calibration_error(actual, np.array([0.2, 0.2, 0.9, 0.9]), groups=2) == pytest.approx(0.15)
