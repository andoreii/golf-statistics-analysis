"""Run against a throwaway database on the local Postgres (docker compose up -d --wait)."""

import csv
import os
from pathlib import Path

import psycopg
import pytest

from pipeline.load import LoadError, load

ROOT = Path(__file__).parent.parent
SAMPLE = ROOT / "data" / "sample"
# Never DATABASE_URL: these tests drop the database they use.
SERVER = os.environ.get("TEST_SERVER_URL", "postgresql://postgres:postgres@localhost:54329")
TABLES = ["club", "course", "course_hole", "tee", "tee_hole", "round", "hole_score"]


@pytest.fixture
def conn():
    with psycopg.connect(f"{SERVER}/postgres", autocommit=True) as admin:
        admin.execute("drop database if exists golf_test with (force)")
        admin.execute("create database golf_test")
        with psycopg.connect(f"{SERVER}/golf_test", autocommit=True) as c:
            c.execute((ROOT / "db" / "schema.sql").read_text())
            yield c
        admin.execute("drop database golf_test with (force)")


def snapshot(conn):
    return {t: sorted(conn.execute(f"select * from golf.{t}").fetchall(), key=str) for t in TABLES}


def sample_rows(name):
    with open(SAMPLE / name, newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path, rows):
    with open(path, "w", newline="") as f:
        out = csv.DictWriter(f, list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def test_loading_twice_changes_nothing(conn):
    assert load(conn, SAMPLE, SAMPLE) == []
    first = snapshot(conn)
    rows = [r for level in ("strokes", "putts", "full") for r in sample_rows(f"rounds_{level}.csv")]
    assert len(first["hole_score"]) == len(rows)
    total = conn.execute("select sum(strokes), sum(putts), sum(penalties) from golf.hole_score").fetchone()
    assert total == tuple(sum(int(r.get(c) or 0) for r in rows) for c in ("strokes", "putts", "penalties"))

    assert load(conn, SAMPLE, SAMPLE) == []
    assert snapshot(conn) == first


def test_bad_file_loads_nothing_and_lists_every_problem(conn, tmp_path):
    load(conn, SAMPLE, SAMPLE)
    before = snapshot(conn)
    rows = [r for r in sample_rows("rounds_full.csv") if r["segment"] == "full"][:18]
    par = {(h["course"], h["hole_number"]): h["par"] for h in sample_rows("holes.csv")}
    par3 = next(i for i, r in enumerate(rows) if par[r["course"], r["hole_number"]] == "3")
    others = [i for i in range(18) if i != par3]
    rows[par3]["tee_result"] = "Fairway"
    rows[others[0]]["tee_club"] = "banana"
    rows[others[1]]["putts"] = "9"
    rows[others[2]]["strokes"] = "four"
    rows[others[3]]["tee"] = "Purple"
    rows[others[4]]["played_on"] = "7/8/2025"
    write_rows(tmp_path / "rounds_full.csv", rows)

    with pytest.raises(LoadError) as e:
        load(conn, SAMPLE, tmp_path)
    problems = str(e.value).splitlines()
    assert len(problems) == 6
    for i, text in [(par3, "par 3"), (others[0], "banana"), (others[1], "check constraint"),
                    (others[2], "four"), (others[3], "Purple"), (others[4], "7/8/2025")]:
        assert any(p.startswith(f"rounds_full.csv:{i + 2}:") and text in p for p in problems), text
    assert snapshot(conn) == before


def test_corrections_and_spreadsheet_style_codes(conn, tmp_path):
    load(conn, SAMPLE, SAMPLE)
    rounds = conn.execute("select count(*) from golf.round").fetchone()
    rows = sample_rows("rounds_full.csv")
    par = {(h["course"], h["hole_number"]): h["par"] for h in sample_rows("holes.csv")}
    row = next(r for r in rows if par[r["course"], r["hole_number"]] != "3")
    row |= {"strokes": "12", "tee_result": " Bunker  Left "}
    write_rows(tmp_path / "rounds_full.csv", rows)

    load(conn, SAMPLE, tmp_path)
    assert conn.execute("select tee_result from golf.hole_score where strokes = 12").fetchall() == [("bunker_left",)]
    assert conn.execute("select count(*) from golf.round").fetchone() == rounds

    # A round dropped from the file is reported, never deleted.
    first = [rows[0][c] for c in ("played_on", "course", "tee", "segment", "round_number")]
    write_rows(tmp_path / "rounds_full.csv", [r for r in rows if r["played_on"] != first[0]])
    assert load(conn, SAMPLE, tmp_path) == ["|".join(first)]
    assert conn.execute("select count(*) from golf.round").fetchone() == rounds


def test_handicap_indexes_can_be_swapped(conn, tmp_path):
    load(conn, SAMPLE, SAMPLE)
    for name in ("courses.csv", "tees.csv"):
        (tmp_path / name).write_text((SAMPLE / name).read_text())
    holes = sample_rows("holes.csv")
    holes[0]["hcp_index"], holes[1]["hcp_index"] = holes[1]["hcp_index"], holes[0]["hcp_index"]
    write_rows(tmp_path / "holes.csv", holes)
    load(conn, tmp_path, SAMPLE)
    found = conn.execute("select hcp_index from golf.course_hole join golf.course using (course_id) "
                         "where name = %s and hole_number <= 2 order by hole_number", [holes[0]["course"]])
    assert [i for i, in found] == [int(holes[0]["hcp_index"]), int(holes[1]["hcp_index"])]


def test_real_course_files_have_the_right_columns(conn):
    with pytest.raises(LoadError, match="unknown course or tee"):
        load(conn, ROOT / "data" / "courses", SAMPLE)


# Rules the loader leaves to Postgres. Hole 1 is a par 4 and hole 3 a par 3; the round is a front nine.
@pytest.mark.parametrize("values", [
    {"hole_number": 3, "strokes": 3, "approach_club": "7i"},
    {"hole_number": 1, "strokes": 4, "approach_result": "fairway"},
    {"hole_number": 1, "strokes": 2, "putts": 2},
    {"hole_number": 1, "strokes": 4, "putts": 2, "penalties": 2},
    {"hole_number": 1, "strokes": 4, "first_putt_distance_ft": 10},
    {"hole_number": 1, "strokes": 4, "tee_result": "sideways"},
    {"hole_number": 10, "strokes": 4},
    {"hole_number": 2, "strokes": 4},
])
def test_database_rejects(conn, values):
    conn.execute("""
        insert into golf.course (name, city, region, country) values ('C', 'c', 'r', 'x');
        insert into golf.course_hole select course_id, n, case n when 3 then 3 else 4 end, n
          from golf.course, unnest(array[1, 3, 10]) n;
        insert into golf.tee (course_id, name, course_rating, slope_rating)
          select course_id, 'White', 70, 120 from golf.course;
        insert into golf.club values ('7i', '7 iron', 'iron', 1);
        insert into golf.round (played_on, tee_id, segment, tracking_level)
          select '2025-08-01', tee_id, 'front', 'full' from golf.tee;
        insert into golf.hole_score (round_id, hole_number, strokes, putts)
          select round_id, 1, 1, 0 from golf.round;  -- a hole in one is fine
        delete from golf.hole_score;
        """)
    columns = ", ".join(values)
    with pytest.raises(psycopg.Error):
        conn.execute(f"insert into golf.hole_score (round_id, {columns}) "
                     f"select round_id, {', '.join(['%s'] * len(values))} from golf.round",
                     list(values.values()))
