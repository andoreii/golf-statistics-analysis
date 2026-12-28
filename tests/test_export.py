import json
from datetime import date

import pytest

from pipeline import export

TABLES = {
    "summary": [{"total_rounds": 2, "first_day": date(2026, 1, 31), "is_made_up": True}],
    "rounds": [
        {"played_on": date(2026, 1, 31), "course_name": "=Sample", "putts": None, "average": 13.5},
        {"played_on": date(2026, 2, 1), "course_name": "1-2", "putts": 30, "average": 14.0},
    ],
}


class FakeSheet:
    """Answers like the Sheets API for a sheet that already has some tabs."""

    def __init__(self, *titles, ok=True):
        self.ids = {title: number for number, title in enumerate(titles)}
        self.calls, self.ok, self.status_code, self.text = [], ok, 403, "no access"

    def request(self, method, url, params=None, json=None):
        self.calls.append((method, url.split("/sheet-id")[1], json))
        for step in (json or {}).get("requests", []):
            if "addSheet" in step:
                self.ids[step["addSheet"]["properties"]["title"]] = 100 + len(self.ids)
        return self

    def json(self):
        return {"sheets": [{"properties": {"title": t, "sheetId": i}} for t, i in self.ids.items()]}


def test_sheet_values_keep_their_types():
    sheet = FakeSheet("notes", "rounds")
    export.update_sheet(sheet, "sheet-id", TABLES)

    added = [step["addSheet"]["properties"]["title"] for _, _, body in sheet.calls
             for step in (body or {}).get("requests", []) if "addSheet" in step]
    assert added == ["summary"]

    paths = [path for _, path, _ in sheet.calls]
    assert paths[-2:] == ["/values:batchClear", "/values:batchUpdate"]  # old values go before new ones arrive
    assert sheet.calls[-2][2] == {"ranges": ["'summary'", "'rounds'"]}  # and "notes" is left alone
    sent = sheet.calls[-1][2]
    assert sent["valueInputOption"] == "RAW"
    assert sent["data"][1] == {"range": "'rounds'!A1", "values": [
        ["played_on", "course_name", "putts", "average"],
        [46053, "=Sample", None, 13.5],
        [46054, "1-2", 30, 14.0],
    ]}


def test_tabs_are_resized_and_only_date_columns_get_a_date_format():
    sheet = FakeSheet("summary", "rounds")
    export.update_sheet(sheet, "sheet-id", TABLES)
    steps = [step for _, path, body in sheet.calls if path == ":batchUpdate" for step in body["requests"]]
    sizes = {step["updateSheetProperties"]["properties"]["sheetId"]:
             step["updateSheetProperties"]["properties"]["gridProperties"]
             for step in steps if "updateSheetProperties" in step}
    assert sizes == {0: {"rowCount": 2, "columnCount": 3}, 1: {"rowCount": 3, "columnCount": 4}}
    dates = [step["repeatCell"]["range"] for step in steps if "repeatCell" in step]
    assert [(d["sheetId"], d["startColumnIndex"]) for d in dates] == [(0, 1), (1, 0)]


def test_a_refused_request_stops_the_export():
    with pytest.raises(SystemExit, match="403"):
        export.update_sheet(FakeSheet(ok=False), "sheet-id", TABLES)


def test_web_copy():
    text = export.web_copy(TABLES)
    assert text.startswith("window.GOLF = {\nsummary: {")
    assert '"played_on": "2026-01-31"' in text
    rows = text.split("rounds: ")[1].removesuffix("\n};\n")
    assert json.loads(rows)[0]["putts"] is None


def test_no_sheet_and_no_file_does_nothing(monkeypatch, capsys):
    monkeypatch.setenv("GOOGLE_SHEET_ID", "")  # GitHub passes an unset secret as empty
    monkeypatch.setattr(export, "read", lambda sql: pytest.fail("should not read"))
    export.main()
    assert "not set" in capsys.readouterr().out


def test_writes_only_the_web_copy_without_a_sheet(monkeypatch, tmp_path):
    monkeypatch.delenv("GOOGLE_SHEET_ID", raising=False)
    monkeypatch.setattr(export, "read", lambda sql: [{"share": 0.123456}])
    monkeypatch.setattr(export, "update_sheet", lambda *_: pytest.fail("should not touch a sheet"))
    export.main(str(tmp_path / "data.js"))
    assert '{"share": 0.1235}' in (tmp_path / "data.js").read_text()
