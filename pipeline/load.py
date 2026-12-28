"""Load course and round CSVs into Postgres. All or nothing, and safe to re-run.

Usage: python -m pipeline.load [courses_dir] [rounds_dir]
"""

import csv
import os
import sys
from datetime import date
from pathlib import Path

import psycopg

CLUBS = Path(__file__).parent.parent / "data" / "clubs.csv"

ROUND = ["played_on", "course", "tee", "segment"]
CONDITIONS = ["weather", "temperature_f", "wind_mph", "course_condition"]
HOLE = ["hole_number", "strokes", "putts", "first_putt_distance_ft", "penalties",
        "tee_result", "tee_club", "approach_distance_yds", "approach_result", "approach_club"]
OPTIONAL = {"round_number", "first_putt_distance_ft", *CONDITIONS}
CODES = ["segment", "tee_result", "tee_club", "approach_result", "approach_club"]

# One file per tracking level, with the columns each must have.
REQUIRED = {
    "strokes": {*ROUND, "hole_number", "strokes"},
    "putts": {*ROUND, "hole_number", "strokes", "putts"},
    "full": {*ROUND, *HOLE} - OPTIONAL,
}


class LoadError(Exception):
    pass


def read(path, required, optional=frozenset()):
    """Return [(file:line, row)], with blanks as None."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, restkey="_extra")
        header = set(reader.fieldnames or [])
        problems = [f"{path.name}: missing column {c}" for c in sorted(required - header)]
        problems += [f"{path.name}: unknown column {c}" for c in sorted(header - required - optional)]
        if problems:
            raise LoadError("\n".join(problems))
        rows = []
        for row in reader:
            where = f"{path.name}:{reader.line_num}"
            if "_extra" in row:
                raise LoadError(f"{where}: more values than columns")
            row = {k: (v or "").strip() or None for k, v in row.items()}
            if any(row.values()):
                rows.append((where, row))
        return rows


def write(conn, sql, rows, errors):
    """Insert [(where, params)] in bulk. If that fails, retry one by one to name every bad row."""
    try:
        with conn.transaction():
            conn.cursor().executemany(sql, [params for _, params in rows])
        return
    except psycopg.Error:
        if conn.broken:
            raise
    for where, params in rows:
        try:
            with conn.transaction():
                conn.execute(sql, params)
        except psycopg.Error as e:
            if conn.broken:
                raise
            detail = f" ({e.diag.message_detail})" if e.diag.message_detail else ""
            errors.append(f"{where}: {e.diag.message_primary}{detail}")


def load_courses(conn, folder, errors):
    write(conn, """
        insert into golf.club (club_code, name, club_type, sort_order)
        values (%(club_code)s, %(name)s, %(club_type)s, %(sort_order)s)
        on conflict (club_code) do update set
          name = excluded.name, club_type = excluded.club_type, sort_order = excluded.sort_order
        """, read(CLUBS, {"club_code", "name", "club_type", "sort_order"}), errors)

    # Files refer to courses by name, so a corrected city updates the course instead of adding one.
    known = dict(conn.execute("select name, course_id from golf.course").fetchall())
    new, changed, seen = [], [], set()
    for where, row in read(folder / "courses.csv", {"name", "city", "region", "country"}):
        if row["name"] in seen:
            errors.append(f"{where}: course {row['name']} is listed twice")
        seen.add(row["name"])
        (changed if row["name"] in known else new).append((where, row))
    write(conn, "insert into golf.course (name, city, region, country) "
                "values (%(name)s, %(city)s, %(region)s, %(country)s)", new, errors)
    write(conn, "update golf.course set city = %(city)s, region = %(region)s, country = %(country)s "
                "where name = %(name)s", changed, errors)
    courses = dict(conn.execute("select name, course_id from golf.course").fetchall())

    def with_course(rows):
        for where, row in rows:
            if row["course"] in courses:
                yield where, {**row, "course_id": courses[row["course"]]}
            else:
                errors.append(f"{where}: unknown course {row['course']}")

    # Replaced rather than updated, so two holes can swap handicap indexes.
    holes = list(with_course(read(folder / "holes.csv", {"course", "hole_number", "par", "hcp_index"})))
    conn.execute("delete from golf.course_hole where course_id = any(%s)",
                 [[r["course_id"] for _, r in holes]])
    write(conn, "insert into golf.course_hole (course_id, hole_number, par, hcp_index) "
                "values (%(course_id)s, %(hole_number)s, %(par)s, %(hcp_index)s)", holes, errors)

    yards = [f"yards_{n}" for n in range(1, 19)]
    tees = list(with_course(read(folder / "tees.csv",
                                 {"course", "tee", "course_rating", "slope_rating", *yards})))
    write(conn, """
        insert into golf.tee (course_id, name, course_rating, slope_rating)
        values (%(course_id)s, %(tee)s, %(course_rating)s, %(slope_rating)s)
        on conflict (course_id, name) do update set
          course_rating = excluded.course_rating, slope_rating = excluded.slope_rating
        """, tees, errors)
    ids = tee_ids(conn)
    yardages = [(f"{where} {y}", (ids[r["course"], r["tee"]], n, r[y]))
                for where, r in tees if (r["course"], r["tee"]) in ids
                for n, y in enumerate(yards, 1)]
    conn.execute("delete from golf.tee_hole where tee_id = any(%s)", [[p[0] for _, p in yardages]])
    write(conn, "insert into golf.tee_hole (tee_id, hole_number, yardage) values (%s, %s, %s)",
          yardages, errors)


def tee_ids(conn):
    return {(course, tee): tee_id for course, tee, tee_id in conn.execute(
        "select c.name, t.name, t.tee_id from golf.tee t join golf.course c using (course_id)")}


def load_rounds(conn, folder, errors):
    """Load the round files that exist. Return database rounds that the files no longer contain."""
    files = {level: folder / f"rounds_{level}.csv" for level in REQUIRED}
    files = {level: path for level, path in files.items() if path.exists()}
    if not files:
        raise LoadError(f"No rounds_strokes.csv, rounds_putts.csv or rounds_full.csv in {folder}")

    ids = tee_ids(conn)
    rounds, holes = {}, []
    for level, path in files.items():
        for where, row in read(path, REQUIRED[level], OPTIONAL):
            try:  # Postgres would guess at 3/4/2025, so insist on 2025-03-04
                row["played_on"] = date.fromisoformat(row["played_on"] or "").isoformat()
            except ValueError:
                errors.append(f"{where}: played_on must look like 2025-03-04, not {row['played_on']}")
                continue
            if (row["course"], row["tee"]) not in ids:
                errors.append(f"{where}: unknown course or tee {row['course']} / {row['tee']}")
                continue
            for c in CODES:  # "Out Right" -> out_right
                if row.get(c):
                    row[c] = "_".join(row[c].lower().split())

            key = "|".join([*(row[c] or "" for c in ROUND), row.get("round_number") or "1"])
            info = {"source_key": key, "played_on": row["played_on"], "segment": row["segment"],
                    "tee_id": ids[row["course"], row["tee"]], "tracking_level": level,
                    **{c: row.get(c) for c in CONDITIONS}}
            first_where, first = rounds.setdefault(key, (where, info))
            if first != info:
                errors.append(f"{where}: tracking level or conditions differ from the same round "
                              f"at {first_where} (use round_number for a second round that day)")
            holes.append((where, {"source_key": key, **{c: row.get(c) for c in HOLE}}))

    fields = ["source_key", "played_on", "tee_id", "segment", "tracking_level", *CONDITIONS]
    write(conn, f"""
        insert into golf.round ({", ".join(fields)})
        values ({", ".join(f"%({c})s" for c in fields)})
        on conflict (source_key) do update set
          {", ".join(f"{c} = excluded.{c}" for c in fields[1:])}
        """, list(rounds.values()), errors)

    loaded = dict(conn.execute("select source_key, round_id from golf.round "
                               "where source_key = any(%s)", [list(rounds)]).fetchall())
    conn.execute("delete from golf.hole_score where round_id = any(%s)", [list(loaded.values())])
    # A rejected round is already reported once, so its holes are skipped.
    holes = [(where, {**h, "round_id": loaded[h["source_key"]]})
             for where, h in holes if h["source_key"] in loaded]
    write(conn, f"""
        insert into golf.hole_score (round_id, {", ".join(HOLE)})
        values (%(round_id)s, {", ".join(f"%({c})s" for c in HOLE)})
        """, holes, errors)

    print(f"{len(rounds)} rounds and {len(holes)} holes read")
    return [key for key, in conn.execute(
        "select source_key from golf.round where tracking_level = any(%s) "
        "and source_key <> all(%s) order by 1", [list(files), list(rounds)])]


def load(conn, courses_dir, rounds_dir):
    errors = []
    with conn.transaction():
        load_courses(conn, Path(courses_dir), errors)
        missing = load_rounds(conn, Path(rounds_dir), errors)
        if errors:
            raise LoadError("\n".join(errors))
    return missing


if __name__ == "__main__":
    args = sys.argv[1:] + ["data/courses", "data/raw"][len(sys.argv) - 1:]
    if "DATABASE_URL" not in os.environ:
        sys.exit("DATABASE_URL is not set. Copy .env.example to .env and use: uv run --env-file .env ...")
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
            missing = load(conn, *args)
    except (LoadError, FileNotFoundError) as e:
        sys.exit(f"Nothing was loaded.\n{e}")
    print("Loaded.")
    if missing:
        print("In the database but no longer in the files (not deleted):", *missing, sep="\n  ")
