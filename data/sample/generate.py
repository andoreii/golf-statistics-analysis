"""Write made-up courses and rounds in the same format as the real files.

The numbers are invented. They exist to build and test the project, not to describe anyone's golf.
Same seed, same files: python data/sample/generate.py
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
rng = random.Random(2024)

PARS = {
    "Sample Links": [4, 5, 4, 3, 4, 4, 3, 5, 4, 4, 4, 3, 5, 4, 4, 3, 4, 5],
    "Sample Meadows": [4, 4, 3, 5, 4, 4, 4, 3, 4, 5, 4, 3, 4, 4, 5, 4, 3, 4],
    "Sample Pines": [5, 4, 4, 3, 4, 4, 5, 3, 4, 4, 3, 4, 5, 4, 4, 4, 3, 5],
}
TEES = {"White": (1.0, 69.8, 124), "Blue": (1.07, 71.6, 131)}
YARDS = {3: (130, 195), 4: (310, 420), 5: (465, 540)}
CLUB_REACH = [(80, "lw"), (100, "sw"), (115, "gw"), (130, "pw"), (142, "9i"), (155, "8i"),
              (167, "7i"), (178, "6i"), (190, "5i"), (205, "4h"), (225, "5w"), (999, "3w")]

ROUND = ["played_on", "course", "tee", "segment", "round_number"]
FULL = ["penalties", "tee_result", "tee_club", "approach_distance_yds", "approach_result",
        "approach_club", "first_putt_distance_ft", "weather", "temperature_f", "wind_mph",
        "course_condition"]


def write(name, header, rows):
    with open(HERE / name, "w", newline="") as f:
        out = csv.DictWriter(f, header, extrasaction="ignore", lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def club_for(distance):
    return next(club for reach, club in CLUB_REACH if distance <= reach)


def miss(out_chance, new_codes):
    side = rng.choices(["left", "right", "short", "long"], [30, 38, 24, 8])[0]
    roll = rng.random()
    if roll < out_chance:
        return f"{rng.choice(['water', 'ob', 'lost']) if new_codes else 'out'}_{side}"
    return f"bunker_{side}" if roll < out_chance + 0.15 else side


def is_out(result):
    return result.startswith(("out_", "water_", "ob_", "lost_"))


def play_hole(par, yards, hcp_index, skill, wind, new_codes):
    trouble = 0.06 + (18 - hcp_index) * 0.004
    distance, reached = yards, par - 2  # shots needed to reach the green in regulation
    penalties = 0
    hole = {}
    if par > 3:
        hole["tee_club"] = "driver" if yards > 340 or rng.random() < 0.5 else "3w"
        hit = rng.random() < 0.5 * skill
        hole["tee_result"] = "fairway" if hit else miss(trouble * 2, new_codes)
        penalties += is_out(hole["tee_result"])
        distance -= rng.gauss(238 if hole["tee_club"] == "driver" else 215, 16)
        if par == 5:
            distance -= rng.gauss(185, 15)
        distance = round(max(distance, 35))
    chance = 0.92 - distance / 260 - wind * 0.006
    if par > 3 and hole["tee_result"] != "fairway":
        chance -= 0.12
    green = rng.random() < max(chance, 0.04) * skill
    result = "green" if green else miss(trouble, new_codes)
    penalties += is_out(result)
    if par > 3:
        hole |= {"approach_distance_yds": distance, "approach_result": result,
                 "approach_club": club_for(distance)}
    else:
        hole |= {"tee_result": result, "tee_club": club_for(distance)}
    if not green:
        reached += 1 + (rng.random() < 0.18)
    first_putt = max(1, round(rng.gauss(26, 11) if green else rng.gauss(12, 7)))
    roll = rng.random()
    putts = 1 if roll < min(0.95, 2.2 / first_putt) else 3 if roll > 1 - first_putt / 220 else 2
    if new_codes:
        hole["first_putt_distance_ft"] = first_putt
    return hole | {"strokes": reached + penalties + putts, "putts": putts, "penalties": penalties}


courses, holes, tees = [], [], []
layout = {}
for course, pars in PARS.items():
    courses.append({"name": course, "city": "Sampleville", "region": "Nowhere", "country": "Made up"})
    # Odd indexes on the front nine and even on the back, as on most scorecards.
    odd, even = rng.sample(range(1, 18, 2), 9), rng.sample(range(2, 19, 2), 9)
    base = [rng.randint(*YARDS[p]) for p in pars]
    for n, (par, index) in enumerate(zip(pars, odd + even), 1):
        holes.append({"course": course, "hole_number": n, "par": par, "hcp_index": index})
    for tee, (scale, rating, slope) in TEES.items():
        yards = [round(y * scale) for y in base]
        tees.append({"course": course, "tee": tee, "course_rating": rating, "slope_rating": slope,
                     **{f"yards_{n}": y for n, y in enumerate(yards, 1)}})
        layout[course, tee] = list(zip(pars, yards, odd + even))

ERAS = [("strokes", date(2024, 3, 9), date(2025, 1, 12), 110),
        ("putts", date(2025, 1, 13), date(2025, 7, 6), 70),
        ("full", date(2025, 7, 7), date(2026, 12, 20), 170)]
start, end = ERAS[0][1], ERAS[-1][2]
for level, first, last, count in ERAS:
    days = sorted(rng.sample(range((last - first).days + 1), count))
    rows = []
    for i, day in enumerate(days):
        played = first + timedelta(days=day)
        course, tee = rng.choice(list(PARS)), rng.choices(list(TEES), [75, 25])[0]
        segment = rng.choices(["full", "front", "back"], [70, 18, 12])[0]
        numbers = {"full": range(1, 19), "front": range(1, 10), "back": range(10, 19)}[segment]
        if rng.random() < 0.04:  # walked off early
            numbers = numbers[:-rng.randint(1, 5)]
        recent = level == "full" and i >= count - 40  # new codes, putt distance and weather
        wind = rng.randint(0, 22)
        info = dict(zip(ROUND, [played.isoformat(), course, tee, segment, 1]))
        if recent:
            info |= {"weather": rng.choice(["sunny", "cloudy", "rain"]), "wind_mph": wind,
                     "temperature_f": rng.randint(45, 92),
                     "course_condition": rng.choice(["dry", "normal", "wet"])}
        skill = 0.9 + 0.2 * (played - start).days / (end - start).days
        for n in numbers:
            par, yards, index = layout[course, tee][n - 1]
            rows.append(info | {"hole_number": n} | play_hole(par, yards, index, skill, wind, recent))
    header = ROUND + ["hole_number", "strokes"]
    header += {"strokes": [], "putts": ["putts"], "full": ["putts"] + FULL}[level]
    write(f"rounds_{level}.csv", header, rows)

write("courses.csv", ["name", "city", "region", "country"], courses)
write("holes.csv", ["course", "hole_number", "par", "hcp_index"], holes)
write("tees.csv", list(tees[0]), tees)
