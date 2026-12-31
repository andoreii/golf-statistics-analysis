"""Turn my own round files into the course and round files that pipeline.load reads.

Usage: python -m pipeline.convert "folder with my CSVs" [courses_dir] [rounds_dir]
"""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

COUNTRY = "Japan"  # my files only give the city and region
CLUBS = {"4Hy": "4h", "54 Degree Wedge": "54", "58 Degree Wedge": "58"}
ROUND = ["played_on", "course", "tee", "segment", "round_number", "hole_number", "strokes"]
PUTTS = [*ROUND, "putts"]
FULL = [*PUTTS, "penalties", "tee_result", "tee_club", "approach_distance_yds", "approach_result",
        "approach_club", "first_putt_distance_ft"]
HEADERS = {"strokes": ROUND, "putts": PUTTS, "full": FULL}


def result_code(text):
    """My files say "Left Out" and "Short Bunker", the database says out_left and bunker_short."""
    return "_".join(reversed(text.lower().split()))


def level_of(holes):
    if any(h.get("penalties") for h in holes):
        return "full"
    return "putts" if any(h.get("putts") for h in holes) else "strokes"


def segment_of(holes):
    # shortcut: an 18-hole round abandoned before hole 10 looks like a front nine
    numbers = [int(h["hole"]) for h in holes]
    return "front" if max(numbers) <= 9 else "back" if min(numbers) >= 10 else "full"


def convert_hole(hole, level):
    row = {"hole_number": hole["hole"], "strokes": hole["strokes"]}
    if level != "strokes":
        row["putts"] = hole["putts"]
    if level == "full":
        tee = (result_code(hole["tee_shot_result"]), hole["tee_shot_club"])
        approach = (result_code(hole["approach_result"]), hole["approach_club"])
        row |= {"penalties": hole["penalties"], "tee_result": tee[0],
                "tee_club": CLUBS.get(tee[1], tee[1].lower()),
                "first_putt_distance_ft": hole["first_putt_distance_ft"]}
        if hole["par"] != "3":
            row |= {"approach_distance_yds": hole["approach_distance_yd"], "approach_result": approach[0],
                    "approach_club": CLUBS.get(approach[1], approach[1].lower())}
        elif tee != approach:  # on a par 3 my files repeat the tee shot as the approach
            raise ValueError(f"round {hole['round_id']} hole {hole['hole']}: "
                             "the tee shot and approach differ on a par 3")
    return row


def convert_rounds(holes):
    """Return {tracking level: rows}, deciding the level of each round by what was filled in."""
    by_round = defaultdict(list)
    for hole in holes:
        by_round[hole["round_id"]].append(hole)
    rows, same_day = {level: [] for level in HEADERS}, Counter()
    for played in by_round.values():
        level = level_of(played)
        key = (played[0]["date"], played[0]["course"], played[0]["tee_played"], segment_of(played))
        same_day[key] += 1
        info = dict(zip(ROUND, [*key, same_day[key]]))
        rows[level] += [info | convert_hole(hole, level) for hole in played]
    return rows


def convert_courses(holes):
    """Return the course, hole and tee rows, including tees I have not played."""
    courses, layout, tees = {}, {}, {}

    def keep(found, key, value):
        if found.setdefault(key, value) != value:
            raise ValueError(f"{key} is described in two ways: {found[key]} and {value}")

    for h in holes:
        city, region = h["location"].split(", ")
        keep(courses, h["course"], {"name": h["course"], "city": city, "region": region, "country": COUNTRY})
        keep(layout, (h["course"], int(h["hole"])), {"par": h["par"], "hcp_index": h["hcp_index"]})
        names, yards, ratings, slopes = (h[c].split("|") for c in
                                         ["all_tees", "all_tee_yards", "all_tee_ratings", "all_tee_slopes"])
        for tee, yardage, rating, slope in zip(names, yards, ratings, slopes, strict=True):
            row = tees.setdefault((h["course"], tee), {})
            for column, value in [("course_rating", rating), ("slope_rating", slope),
                                  (f"yards_{h['hole']}", yardage)]:
                keep(row, column, value)
        played = tees[h["course"], h["tee_played"]]
        if (h["yards"], h["course_rating"], h["slope"]) != (
                played[f"yards_{h['hole']}"], played["course_rating"], played["slope_rating"]):
            raise ValueError(f"round {h['round_id']} hole {h['hole']}: the tee played doesn't match all_tees")
    return (list(courses.values()),
            [{"course": c, "hole_number": n, **row} for (c, n), row in sorted(layout.items())],
            [{"course": c, "tee": t, **row} for (c, t), row in sorted(tees.items())])


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, header, lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    print(f"{path}: {len(rows)} rows")


def main(source, courses_dir="data/courses", rounds_dir="data/raw"):
    holes = []
    for path in sorted(Path(source).glob("*.csv")):
        with open(path, newline="", encoding="utf-8-sig") as f:
            holes += csv.DictReader(f)
    if not holes:
        sys.exit(f"No CSV files with rounds in {source}")
    courses, layout, tees = convert_courses(holes)
    rounds = convert_rounds(holes)
    courses_dir, rounds_dir = Path(courses_dir), Path(rounds_dir)
    write(courses_dir / "courses.csv", ["name", "city", "region", "country"], courses)
    write(courses_dir / "holes.csv", ["course", "hole_number", "par", "hcp_index"], layout)
    write(courses_dir / "tees.csv", ["course", "tee", "course_rating", "slope_rating",
                                     *(f"yards_{n}" for n in range(1, 19))], tees)
    for level, rows in rounds.items():
        write(rounds_dir / f"rounds_{level}.csv", HEADERS[level], rows)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(*sys.argv[1:])
