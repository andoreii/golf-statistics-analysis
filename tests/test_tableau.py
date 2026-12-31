import re
import xml.etree.ElementTree as ET
from datetime import date

from tableau.build import Page, Sheet, Source, kind, workbook

SAVED = "<named-connections><named-connection name='drive'><connection class='google-drive' /></named-connection></named-connections>"


def build(saved=SAVED):
    rows = [{"played_on": date(2026, 1, 31), "course_name": "A & B's", "to_par": 9, "average": 13},
            {"played_on": date(2026, 2, 1), "course_name": "C", "to_par": 12, "average": None}]
    source = Source("rounds", rows, {"says": ("string", "IIF([to_par] < 10, 'under \"10\"', 'over')")}, colors={"course_name": {"A & B's": "#17803f"}})
    sheet = Sheet("Trend", source, title=[("<attr:says:n>|Second line & more", 13, "#141414", True)], cols=["none:played_on"],
                  rows=["sum:to_par", "sum:average"], dual="sum:average", keep={"none:course_name:n": ["A & B's"]},
                  panes=[dict(mark="Circle", label=[("<sum:to_par>", 10, None, True)]), dict(mark="Line")])
    body, _ = workbook(saved, [Page("Scoring", 500, [(sheet, 0, 0, 1100, 400), ([("A note", 9, "#5c625f", False)], 0, 400, 1100, 100)])])
    return body, ET.fromstring(body)


def test_every_field_a_sheet_uses_is_declared():
    body, root = build()
    declared = {c.get("name") for c in root.iter("column-instance")}
    used = set(re.findall(r"\[federated\.rounds\]\.(\[[a-z]+:[^\]]+\])", body))
    assert used and used <= declared


def test_without_a_saved_connection_it_only_uses_the_packed_file():
    linked, plain = build()[0], build(None)[0]
    assert "google" in linked and "<extract " in linked
    assert "google" not in plain and "<extract " not in plain and "dbname='Data/Extracts/rounds.hyper'" in plain


def test_two_axes_make_two_layers():
    _, root = build()
    sheet = root.find("worksheets/worksheet")
    assert [m.get("class") for m in sheet.iter("mark")] == ["Circle", "Line"]
    assert len({p.get("y-axis-name") for p in sheet.iter("pane")}) == 2


def test_zones_fill_the_page_in_hundred_thousandths():
    _, root = build()
    zones = root.findall("dashboards/dashboard/zones/zone/zone")
    assert [(z.get("y"), z.get("h")) for z in zones] == [("0", "80000"), ("80000", "20000")]


def test_column_types_ignore_empty_cells():
    assert [kind(v) for v in ([None, 3], [1, 2.5], [True, None], [date(2026, 1, 1)], [None], ["x"])] == [
        "integer", "real", "boolean", "date", "string", "string"]
