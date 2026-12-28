from datetime import date

import pytest

from pipeline.handicap import (adjusted_score, handicap_history, index_from, round_half_up,
                               strokes_received)


def play(strokes, day=1, slope=113, rating=72.0):
    """A par-72 round of 18 par 4s, where hole n has handicap index n."""
    return {"round_id": str(day), "date_key": date(2026, 1, day), "par": 72, "rating": rating, "slope": slope,
            "holes": [{"par": 4, "hcp_index": n, "strokes": s} for n, s in enumerate(strokes, 1)]}


@pytest.mark.parametrize("value, expected", [(1.25, 1.3), (-1.55, -1.5), (-1.56, -1.6)])
def test_half_rounds_up_even_below_zero(value, expected):
    assert round_half_up(value, 1) == expected


@pytest.mark.parametrize("differentials, expected", [
    ([10, 12], None),
    ([10, 12, 14], 8.0),                  # lowest 1, minus 2
    ([10, 12, 14, 16, 18, 20], 10.0),     # average of lowest 2, minus 1
    (list(range(1, 21)), 4.5),            # average of lowest 8 of 20
    ([0] + list(range(1, 21)), 4.5),      # the 21st-oldest round has dropped out
    ([70, 70, 70], 54.0),                 # the maximum
])
def test_index(differentials, expected):
    assert index_from(differentials) == expected


@pytest.mark.parametrize("course_handicap, hcp_index, expected", [
    (0, 1, 0), (10, 10, 1), (10, 11, 0), (20, 2, 2), (20, 3, 1), (36, 18, 2),
    (-2, 18, -1), (-2, 17, -1), (-2, 16, 0), (-18, 1, -1),
])
def test_strokes_received(course_handicap, hcp_index, expected):
    assert strokes_received(course_handicap, hcp_index) == expected


def test_hole_scores_are_capped():
    blow_up = play([12] + [4] * 16 + [12])
    assert adjusted_score(blow_up, None) == 64 + 9 + 9   # par + 5 each
    assert adjusted_score(blow_up, 1.0) == 64 + 7 + 6    # net double bogey, one shot on hole 1
    assert adjusted_score(blow_up, 54.0) == 64 + 9 + 9   # never more than par + 5


def test_new_index_counts_from_the_next_day():
    level = [4] * 18
    rounds = [play(level, 1), play(level, 2), play(level, 3), play([12] + level[1:], 3), play([12] + level[1:], 4)]
    history = handicap_history(rounds)
    assert [h["handicap_index"] for h in history[:3]] == [None, None, -2.0]
    assert history[3]["adjusted_score"] == 68 + 9  # same day as the third round: still no index
    assert history[4]["adjusted_score"] == 68 + 6
