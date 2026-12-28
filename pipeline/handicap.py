"""Work out an unofficial Handicap Index after every finished 18-hole round.

Follows the World Handicap System, without the playing-conditions adjustment, the
exceptional-score reduction or the caps on upward movement.

Usage: python -m pipeline.handicap
"""

import math
from itertools import groupby

from pipeline.warehouse import read, save

# Rule 5.2a: scores on record -> (how many of the lowest to average, adjustment)
LOWEST = {3: (1, -2), 4: (1, -1), 5: (1, 0), 6: (2, -1), 7: (2, 0), 8: (2, 0), 9: (3, 0),
          10: (3, 0), 11: (3, 0), 12: (4, 0), 13: (4, 0), 14: (4, 0), 15: (5, 0), 16: (5, 0),
          17: (6, 0), 18: (6, 0), 19: (7, 0), 20: (8, 0)}
MAX_INDEX = 54.0

ROUNDS = """
    select r.round_id, r.date_key, r.par, cast(t.course_rating as float64) as rating,
           t.slope_rating as slope,
           array_agg(struct(d.par, d.hcp_index, h.strokes) order by h.hole_number) as holes
    from marts.fct_round r
    join marts.dim_tee t using (tee_id)
    join marts.fct_hole h using (round_id)
    join marts.dim_hole d on d.tee_id = r.tee_id and d.hole_number = h.hole_number
    where r.is_complete and r.segment = 'full'
    group by 1, 2, 3, 4, 5
    order by r.date_key, r.round_id"""


def round_half_up(value, digits=0):
    """The rules round .5 upwards, even below zero. Python's round() doesn't."""
    scale = 10 ** digits
    return math.floor(round(value * scale, 6) + 0.5) / scale


def index_from(differentials):
    recent = differentials[-20:]
    if len(recent) < 3:
        return None
    count, adjustment = LOWEST[len(recent)]
    return min(MAX_INDEX, round_half_up(sum(sorted(recent)[:count]) / count + adjustment, 1))


def strokes_received(course_handicap, hcp_index):
    """Shots given on a hole. Better-than-scratch players give shots back, easiest hole first."""
    if course_handicap >= 0:
        return course_handicap // 18 + (hcp_index <= course_handicap % 18)
    return -(-course_handicap // 18) - (hcp_index > 18 - -course_handicap % 18)


def adjusted_score(played, index):
    """Total score with each hole capped at net double bogey, or par + 5 without an index."""
    if index is None:
        return sum(min(h["strokes"], h["par"] + 5) for h in played["holes"])
    course_handicap = int(round_half_up(
        index * played["slope"] / 113 + played["rating"] - played["par"]))
    return sum(min(h["strokes"], h["par"] + min(5, 2 + strokes_received(course_handicap, h["hcp_index"])))
               for h in played["holes"])


def handicap_history(rounds):
    """Rounds must be in date order."""
    history, differentials = [], []
    for _, same_day in groupby(rounds, key=lambda r: r["date_key"]):
        index = index_from(differentials)  # a new index only counts from the next day
        for played in same_day:
            score = adjusted_score(played, index)
            differentials.append(round_half_up(113 / played["slope"] * (score - played["rating"]), 1))
            history.append({"round_id": played["round_id"], "adjusted_score": score,
                            "differential": differentials[-1],
                            "handicap_index": index_from(differentials)})
    return history


def main():
    history = handicap_history(read(ROUNDS))
    save("ml.handicap_history", "round_id STRING, adjusted_score INT64, differential FLOAT64, "
         "handicap_index FLOAT64", history)
    print("Latest index:", history[-1]["handicap_index"] if history else None)


if __name__ == "__main__":
    main()
