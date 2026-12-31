import pytest

from pipeline.convert import convert_courses, convert_rounds

HOLE = {
    "round_id": "1", "date": "2026-04-02", "course": "Links", "location": "Uruma, Okinawa", "hole": "1", "par": "4",
    "hcp_index": "6", "tee_played": "White", "yards": "300", "course_rating": "68.2", "slope": "118",
    "all_tees": "Blue|White", "all_tee_yards": "340|300", "all_tee_ratings": "70.7|68.2", "all_tee_slopes": "124|118",
    "strokes": "6",
}
PUTTS = {**HOLE, "putts": "2"}
FULL = {**PUTTS, "penalties": "1", "tee_shot_club": "Driver", "tee_shot_result": "Left Out", "approach_distance_yd": "90",
        "approach_club": "54 Degree Wedge", "approach_result": "Short Bunker", "first_putt_distance_ft": "12"}


def test_results_and_clubs_get_the_database_codes():
    row, = convert_rounds([FULL])["full"]
    assert (row["tee_result"], row["tee_club"]) == ("out_left", "driver")
    assert (row["approach_result"], row["approach_club"]) == ("bunker_short", "54")
    assert (row["penalties"], row["approach_distance_yds"], row["segment"]) == ("1", "90", "front")


def test_level_depends_on_what_was_filled_in():
    blank = {**FULL, "round_id": "2", "date": "2026-04-03", "penalties": "", "tee_shot_result": ""}
    rows = convert_rounds([HOLE, {**blank}, {**FULL, "round_id": "3", "date": "2026-04-04"}])
    assert {level: [r["played_on"] for r in found] for level, found in rows.items()} == {
        "strokes": ["2026-04-02"], "putts": ["2026-04-03"], "full": ["2026-04-04"]}


def test_par_3_keeps_only_the_tee_shot():
    par_3 = {**FULL, "par": "3", "tee_shot_club": "8i", "tee_shot_result": "Green",
             "approach_club": "8i", "approach_result": "Green"}
    row, = convert_rounds([par_3])["full"]
    assert (row["tee_result"], row["tee_club"]) == ("green", "8i")
    assert not any(column.startswith("approach") for column in row)
    with pytest.raises(ValueError, match="differ on a par 3"):
        convert_rounds([{**par_3, "approach_result": "Short"}])


def test_second_round_the_same_day_gets_its_own_number():
    rows = convert_rounds([HOLE, {**HOLE, "round_id": "2"}])["strokes"]
    assert [r["round_number"] for r in rows] == [1, 2]


def test_courses_include_tees_not_played():
    courses, holes, tees = convert_courses([HOLE])
    assert courses == [{"name": "Links", "city": "Uruma", "region": "Okinawa", "country": "Japan"}]
    assert holes == [{"course": "Links", "hole_number": 1, "par": "4", "hcp_index": "6"}]
    assert [(t["tee"], t["course_rating"], t["yards_1"]) for t in tees] == [("Blue", "70.7", "340"), ("White", "68.2", "300")]


def test_a_hole_that_changes_is_reported():
    with pytest.raises(ValueError, match="described in two ways"):
        convert_courses([HOLE, {**HOLE, "par": "5"}])
