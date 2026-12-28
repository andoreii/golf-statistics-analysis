"""Copy the dashboard tables out of BigQuery, for Tableau and for the web pages.

Usage: python -m pipeline.export                          update the Google Sheet in GOOGLE_SHEET_ID
       python -m pipeline.export docs/dashboard/data.js   also write the web copy to that file
"""

import json
import os
import sys
from datetime import date

import google.auth
from google.auth.transport.requests import AuthorizedSession

from pipeline.warehouse import read

TABLES = {
    "summary": "select * from dashboard.dash_summary",
    "rounds": "select * from dashboard.dash_rounds order by played_on, round_id",
    "score_mix": "select * from dashboard.dash_score_mix order by period, sort_order",
    "strokes_split": "select * from dashboard.dash_strokes_split order by period, sort_order",
    "by_par": "select * from dashboard.dash_by_par order by par",
    "hole_grid": "select * from dashboard.dash_hole_grid order by course_name, hole_number",
    "courses": "select * from dashboard.dash_courses order by course_name, tee_name",
    "misses": "select * from dashboard.dash_misses order by shot, direction, landing",
    "clubs": "select * from dashboard.dash_clubs order by role, sort_order",
    "green_by_distance": "select * from dashboard.dash_green_by_distance order by from_yards",
    "putting": "select * from dashboard.dash_putting order by sort_order",
    "mistakes": "select * from dashboard.dash_mistakes order by per_18 desc, scenario",
    "handicap": """
        select r.played_on, h.handicap_index, h.differential
        from ml.handicap_history h
        join dashboard.dash_rounds r using (round_id)
        order by r.played_on, r.round_id""",
    "practice": """
        select scenario, strokes_saved, saved_low, saved_high
        from ml.simulation_results order by strokes_saved desc""",
    "green_model": """
        select distance_yds, club_code, green_probability, shots_observed
        from ml.green_hit_predictions order by distance_yds, club_code""",
    "model_metrics": """
        select model_name, metric, value, baseline_value, is_used
        from ml.model_metrics order by model_name, metric""",
}
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"


def rounded(row):
    return {name: round(value, 4) if isinstance(value, float) else value for name, value in row.items()}


def web_copy(tables):
    """JavaScript rather than JSON, so the pages also work when opened straight from disk."""
    parts = []
    for name, rows in tables.items():
        lines = [json.dumps(row, default=date.isoformat, allow_nan=False) for row in rows]
        parts.append(f"{name}: " + (lines[0] if name == "summary" else "[\n" + ",\n".join(lines) + "\n]"))
    return "window.GOLF = {\n" + ",\n".join(parts) + "\n};\n"


def cell(value):
    """Google Sheets stores a date as the number of days since 30 December 1899."""
    return (value - date(1899, 12, 30)).days if isinstance(value, date) else value


def update_sheet(session, sheet_id, tables):
    """Replace one tab per table. Other tabs are left alone.

    RAW stores exactly the types sent: text stays text, so nothing becomes a formula or gets
    guessed into a date, and numbers stay numbers. It would also leave "2026-01-31" as text, so
    dates go in as day numbers and their columns get a date format, which makes them real dates.
    """
    def call(method, path, **options):
        response = session.request(method, f"{SHEETS}/{sheet_id}{path}", **options)
        if not response.ok:
            raise SystemExit(f"Google Sheets said no ({response.status_code}): {response.text}")
        return response.json()

    def tabs():
        found = call("GET", "", params={"fields": "sheets.properties(sheetId,title)"}).get("sheets", [])
        return {sheet["properties"]["title"]: sheet["properties"]["sheetId"] for sheet in found}

    existing = tabs()
    missing = [name for name in tables if name not in existing]
    if missing:
        call("POST", ":batchUpdate", json={
            "requests": [{"addSheet": {"properties": {"title": name}}} for name in missing]})
    ids = tabs()

    # Each tab is resized to fit first, because writing past its last row can fail.
    setup, values = [], []
    for name, rows in tables.items():
        columns = list(rows[0]) if rows else []
        values.append({"range": f"'{name}'!A1", "values": [columns] + [
            [cell(row[column]) for column in columns] for row in rows]})
        setup.append({"updateSheetProperties": {
            "properties": {"sheetId": ids[name], "gridProperties": {
                "rowCount": len(rows) + 1, "columnCount": max(len(columns), 1)}},
            "fields": "gridProperties.rowCount,gridProperties.columnCount"}})
        for position, column in enumerate(columns):
            if any(isinstance(row[column], date) for row in rows):
                setup.append({"repeatCell": {
                    "range": {"sheetId": ids[name], "startRowIndex": 1,
                              "startColumnIndex": position, "endColumnIndex": position + 1},
                    "cell": {"userEnteredFormat": {"numberFormat": {"type": "DATE", "pattern": "yyyy-mm-dd"}}},
                    "fields": "userEnteredFormat.numberFormat"}})
    call("POST", ":batchUpdate", json={"requests": setup})
    # An empty value means "leave this cell alone", so old values have to be cleared first.
    call("POST", "/values:batchClear", json={"ranges": [f"'{name}'" for name in tables]})
    call("POST", "/values:batchUpdate", json={"valueInputOption": "RAW", "data": values})


def main(web_path=None):
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    if not sheet_id:
        print("GOOGLE_SHEET_ID is not set, so no Google Sheet was updated.")
        if not web_path:
            return
    tables = {name: [rounded(row) for row in read(sql)] for name, sql in TABLES.items()}
    if web_path:
        with open(web_path, "w", encoding="utf-8") as file:
            file.write(web_copy(tables))
        print("Wrote", web_path)
    if sheet_id:
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/spreadsheets"])
        update_sheet(AuthorizedSession(credentials), sheet_id, tables)
        print("Updated the Google Sheet")
    for name, rows in tables.items():
        print(f"{name}: {len(rows)} rows")


if __name__ == "__main__":
    main(*sys.argv[1:])
