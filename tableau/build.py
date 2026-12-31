"""Writes the Tableau workbook from the chart definitions in charts.py.

Each table is packed in as a Hyper file. Without a second file name, that is all the workbook holds,
so it is safe to publish.

    uv run --env-file .env --with tableauhyperapi python -m tableau.build golf-dashboard.twbx

To also link it to the Google Sheet, add a workbook that Tableau saved with that connection. The result
then holds my account and sheet ID, so don't publish it.

    uv run --env-file .env --with tableauhyperapi python -m tableau.build golf-dashboard.twbx saved-by-tableau.twb
"""

import re
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

INK, SOFT, DOT, GRID = "#141414", "#5c625f", "#b9bebb", "#e3e6e4"
FONT = "Open Sans"
WIDTH = 1100
KINDS = {"sum": "Sum", "avg": "Avg", "min": "Min", "max": "Max", "none": "None", "attr": "Attribute"}
SQL = {"integer": "big_int", "real": "double", "date": "date", "boolean": "bool", "string": "text"}


def kind(values):
    values = [v for v in values if v is not None]
    for name, type_ in (("boolean", bool), ("integer", int), ("real", (int, float)), ("date", date)):
        if values and all(isinstance(v, type_) for v in values):
            return name
    return "string"


def text(runs):
    """Runs of (words, size, color, bold). '|' starts a new line, and <field> inserts a field."""
    out = ""
    for words, size, color, bold in runs:
        ink = f"fontcolor='{color}' " if color else ""  # without one, words take the color of their mark
        look = f"bold='{str(bold).lower()}' {ink}fontname='{FONT}' fontsize='{size}'"
        out += f"\n<run>Æ&#10;</run>\n".join(f"<run {look}>{escape(part)}</run>" if part else ""
                                             for part in words.split("|"))
    return f"<formatted-text>{out}</formatted-text>".replace("\n", "")


class Source:
    """One Tableau data source per tab of the Google Sheet.

    calcs: name -> (type, formula). colors and shapes: field -> {value: color or shape}. formats: field -> number format.
    """

    def __init__(self, name, rows, calcs=None, colors=None, shapes=None, formats=None):
        self.name, self.id, self.data = name, f"federated.{name}", rows
        self.types = {c: kind([r[c] for r in rows]) for c in rows[0]}
        self.calcs, self.connection = calcs or {}, ""
        self.looks = {"color": colors or {}, "shape": shapes or {}}
        self.formats = formats or {}

    def column(self, field):
        type_, formula = self.calcs.get(field) or (self.types[field], None)
        inner = f"<calculation class='tableau' formula={quoteattr(formula)} />" if formula else ""
        number = type_ in ("integer", "real")
        look = f"default-format={quoteattr(self.formats[field])} " if field in self.formats else ""
        kind_ = "quantitative" if number else "ordinal" if type_ == "date" else "nominal"
        return (f"<column caption={quoteattr(field.replace('_', ' ').capitalize())} datatype='{type_}' {look}name='[{field}]' "
                f"role='{'measure' if number else 'dimension'}' type='{kind_}'>{inner}</column>")

    def xml(self):
        file = ("<connection access_mode='readonly' author-locale='en_US' "
                f"class='hyper' dbname='Data/Extracts/{self.name}.hyper' default-settings='hyper' schema='Extract' "
                "sslmode='' tablename='Extract' username='tableau_internal_user'")
        inside = "<relation name='Extract' table='[Extract].[Extract]' type='table' />"
        columns = "".join(f"<column datatype='{t}' name='{c}' ordinal='{i}' />"
                          for i, (c, t) in enumerate(self.types.items()))
        marks = "".join(
            f"<encoding attr='{attr}' field='[none:{field}:nk]' type='{'palette' if attr == 'color' else 'shape'}'>"
            + "".join(f"<map to='{to}'><bucket>{escape(chr(34) + value + chr(34))}</bucket></map>" for value, to in m.items())
            + "</encoding>" for attr, fields in self.looks.items() for field, m in fields.items())
        names = "".join(f"<column-instance column='[{f}]' derivation='None' name='[none:{f}:nk]' pivot='key' "
                        "type='nominal' />" for f in dict.fromkeys(f for fields in self.looks.values() for f in fields))
        style = f"<style><style-rule element='mark'>{marks}</style-rule></style>" if marks else ""
        if self.connection:  # the Google Sheet, with the file as a saved copy of it
            link = re.search(r"<named-connection [^>]*name='([^']+)'", self.connection)[1]
            origin = (f"{self.connection}<relation connection='{link}' name='{self.name}' "
                      f"table='[{self.name}$]' type='table'><columns header='yes' outcome='2'>{columns}</columns></relation>")
            copy = f"<extract count='-1' enabled='true' units='records'>{file}>{inside}</connection></extract>"
        else:  # only the file, so the workbook holds no account or sheet ID
            origin = (f"<named-connections><named-connection caption='{self.name}' name='hyper.{self.name}'>{file} />"
                      "</named-connection></named-connections>" + inside.replace("<relation", f"<relation connection='hyper.{self.name}'"))
            copy = ""
        return (f"<datasource caption='{self.name}' inline='true' name='{self.id}' version='18.1'>"
                f"<connection class='federated'>{origin}</connection><aliases enabled='yes' />"
                + "".join(self.column(c) for c in [*self.types, *self.calcs]) + names + f"{copy}{style}</datasource>")

    def extract(self, hyper, folder):
        from tableauhyperapi import Connection, CreateMode, Inserter, SqlType, TableDefinition, TableName
        table = TableDefinition(TableName("Extract", "Extract"),
                                [TableDefinition.Column(c, getattr(SqlType, SQL[t])()) for c, t in self.types.items()])
        path = Path(folder, f"{self.name}.hyper")
        with Connection(hyper.endpoint, path, CreateMode.CREATE_AND_REPLACE) as db:
            db.catalog.create_schema("Extract")
            db.catalog.create_table(table)
            with Inserter(db, table) as insert:
                insert.add_rows([[float(r[c]) if t == "real" and r[c] is not None else r[c]
                                  for c, t in self.types.items()] for r in self.data])
                insert.execute()
        return path


class Sheet:
    """One worksheet.

    Fields are written 'sum:to_par' (continuous) or 'none:course_name:n' (discrete).
    axes: field -> options (min, max, reverse, hide, format). panes: one mark, or one per axis.
    """

    def __init__(self, name, source, title=(), cols=(), rows=(), panes=(), dual=None, axes=None, sort=None, keep=None,
                 grid="none", heads=True, shades=None, detail=(), header=None, upright=()):
        self.name, self.source, self.used, self.dual, self.grid, self.heads = name, source, {}, dual, grid, heads
        self.shades, self.header, self.upright = shades, header, upright
        self.cols, self.rows = self.shelf(cols), self.shelf(rows)
        self.side = "cols" if any(self.measure(f) for f in cols) and not any(self.measure(f) for f in rows) else "rows"
        self.axes = {self.field(f): o for f, o in (axes or {}).items()}
        self.sort, self.keep = sort or {}, keep or {}
        for f in detail:
            self.field(f)
        self.title = text([(self.fill(w), *look) for w, *look in title])
        shelf = [f for f in (cols if self.side == "cols" else rows) if self.measure(f)]
        self.panes = [self.pane(i, self.field(shelf[i]) if len(panes) > 1 else None, detail=detail, **p)
                      for i, p in enumerate(panes)]

    @staticmethod
    def measure(field):
        return len(field.split(":")) < 3

    def field(self, name):
        how, column, *rest = name.split(":")
        letter = rest[0] if rest else "q"
        full = f"[{how}:{column}:{letter}k]"
        type_ = {"q": "quantitative", "n": "nominal", "o": "ordinal"}[letter]
        self.used[full] = (column, f"<column-instance column='[{column}]' derivation='{KINDS[how]}' name='{full}' "
                                   f"pivot='key' type='{type_}' />")
        return f"[{self.source.id}].{full}"

    def fill(self, words):
        return re.sub(r"<([^>]+)>", lambda m: f"<{self.field(m[1])}>", words)

    def shelf(self, fields):
        dims = [self.field(f) for f in fields if not self.measure(f)]
        nums = [self.field(f) for f in fields if self.measure(f)]
        tail = [f"({' + '.join(nums)})" if len(nums) > 1 else nums[0]] if nums else []
        return " / ".join(dims + tail) if len(dims) < 2 else f"({' / '.join(dims + tail)})"

    def pane(self, number, axis, mark, color=INK, size=None, encode=None, label=None, tip=None, detail=(), extra=""):
        which = f" id='{number + 1}' {'x' if self.side == 'cols' else 'y'}-axis-name='{axis}'" if axis else ""
        fields = {**{k: [v] if isinstance(v, str) else v for k, v in (encode or {}).items()}}
        fields["lod"] = [*fields.get("lod", []), *detail]
        encodings = "".join(f"<{k} column='{self.field(f)}' />" for k, fs in fields.items() for f in fs)
        for tag, runs in (("tooltip", tip), ("label", label)):
            for f in re.findall(r"<([^>]+)>", "".join(r[0] for r in runs or [])):
                # Tableau already knows the fields that are on a shelf or split the marks
                if tag == "label" or not f.startswith("none:") and self.field(f) not in encodings + self.cols + self.rows:
                    encodings += f"<{'text' if tag == 'label' else 'tooltip'} column='{self.field(f)}' />"
        words = "".join(f"<customized-{tag}>{text([(self.fill(w), *look) for w, *look in runs])}</customized-{tag}>"
                        for tag, runs in (("tooltip", tip), ("label", label)) if runs)
        size = f"<format attr='size' value='{size}' />" if size else ""
        show = "<format attr='mark-labels-show' value='true' /><format attr='mark-labels-cull' value='false' />" if label else ""
        return (f"<pane{which} selection-relaxation-option='selection-relaxation-allow'><view><breakdown value='auto' /></view>"
                f"<mark class='{mark}' /><encodings>{encodings}</encodings>{words}<style><style-rule element='mark'>"
                f"<format attr='mark-color' value='{color}' />{size}{show}{extra}</style-rule></style></pane>")

    def look(self):
        axis, labels, grid = "", "", ""
        for field, o in self.axes.items():
            scope = "cols" if field in self.cols else "rows"
            limits = f" major-origin='0' major-show='true' major-spacing='{o['step']}'" if "step" in o else ""
            limits += f" max='{o['max']}' min='{o['min']}' range-type='fixed'" if "max" in o else ""
            fold = " fold='true' synchronized='true'" if self.dual and field == self.field(self.dual) else ""
            back = " reverse='true'" if o.get("reverse") else ""
            axis += (f"<encoding attr='space' class='0' field='{field}' field-type='quantitative'{fold}{limits}{back} "
                     f"scope='{scope}' type='space' />")
            axis += f"<format attr='title' class='0' field='{field}' scope='{scope}' value={quoteattr(o.get('title', ''))} />"
            if o.get("hide"):
                axis += f"<format attr='display' class='0' field='{field}' scope='{scope}' value='false' />"
            if o.get("format"):
                labels += f"<format attr='text-format' field='{field}' value={quoteattr(o['format'])} />"
        for field, width in (self.header or {}).items():
            labels += f"<format attr='width' field='{self.field(field)}' value='{width}' />"
        for field in self.upright:
            labels += f"<format attr='text-orientation' field='{self.field(field)}' value='0' />"
        for scope in ("rows", "cols"):
            if scope not in self.grid:
                grid += f"<format attr='line-visibility' scope='{scope}' value='off' />"
            else:
                grid += f"<format attr='stroke-color' scope='{scope}' value='{GRID}' />"
        rules = {"axis": axis, "label": labels, "header": labels if self.header else "", "gridline": grid, "cell": "<format attr='text-align' value='center' />" if self.shades else "",
                 "zeroline": "<format attr='line-visibility' value='off' />",
                 "table-div": "<format attr='line-visibility' scope='rows' value='off' /><format attr='line-visibility' scope='cols' value='off' />",
                 "worksheet": f"<format attr='font-family' value='{FONT}' /><format attr='font-size' value='10' /><format attr='color' value='{SOFT}' /><format attr='show-null-value-warning' value='false' />"
                              "<format attr='display-field-labels' scope='cols' value='false' /><format attr='display-field-labels' scope='rows' value='false' />"}
        if not self.heads:
            rules["header"] = "".join(f"<format attr='display' field='{f}' value='false' />" for f in self.heads_off())
        if self.shades:
            field, *colors = self.shades
            rules["mark"] = (f"<encoding attr='color' field='{self.field(field)}' type='custom-interpolated'><color-palette custom='true' "
                             f"name='' type='ordered-sequential'>{''.join(f'<color>{c}</color>' for c in colors)}</color-palette></encoding>")
        return "".join(f"<style-rule element='{k}'>{v}</style-rule>" for k, v in rules.items() if v)

    def heads_off(self):
        return [f for f in re.findall(r"\[federated\.\w+\]\.\[[^\]]+\]", self.cols + self.rows) if not f.endswith(":qk]")]

    def xml(self):
        s, filters = self.source, ""
        for field, members in self.keep.items():
            name = self.field(field)
            level = name.split("].", 1)[1]
            filters += (f"<filter class='categorical' column='{name}'><groupfilter function='union' user:op='manual'>"
                        + "".join(f"<groupfilter function='member' level='{level}' member='{escape(chr(34) + m + chr(34), {chr(34): '&quot;', chr(39): '&apos;'})}' />"
                                  for m in members) + "</groupfilter></filter>")
        order = "".join(f"<sort class='computed' column='{self.field(f)}' direction='{way}' using='{self.field(by)}' />"
                        for f, (by, way) in self.sort.items())
        needed = "".join(s.column(n) for n in dict.fromkeys(n for n, _ in self.used.values()))
        return (f"<worksheet name={quoteattr(self.name)}><layout-options><title>{self.title}</title></layout-options><table><view>"
                f"<datasources><datasource caption='{s.name}' name='{s.id}' /></datasources><datasource-dependencies "
                f"datasource='{s.id}'>{needed}{''.join(x for _, x in self.used.values())}</datasource-dependencies>{filters}{order}"
                f"<aggregation value='true' /></view><style>{self.look()}</style><panes>{''.join(self.panes)}</panes>"
                f"<rows>{self.rows}</rows><cols>{self.cols}</cols></table></worksheet>")


class Page:
    """One dashboard, laid out in pixels. zones: (sheet, text runs or image path, x, y, width, height)."""

    def __init__(self, name, height, zones):
        self.name, self.height, self.zones = name, height, zones

    def xml(self):
        out = ""
        for i, (what, x, y, w, h) in enumerate(self.zones, 3):
            place = (f"h='{round(h / self.height * 1e5)}' id='{i}' w='{round(w / WIDTH * 1e5)}' x='{round(x / WIDTH * 1e5)}' "
                     f"y='{round(y / self.height * 1e5)}'")
            if isinstance(what, Sheet):
                out += f"<zone {place} name={quoteattr(what.name)} />"
            elif isinstance(what, str):
                out += f"<zone {place} is-centered='0' is-scaled='1' param='{what}' type-v2='bitmap' />"
            else:
                out += f"<zone {place} type-v2='text'>{text(what)}</zone>"
        size = f"maxheight='{self.height}' maxwidth='{WIDTH}' minheight='{self.height}' minwidth='{WIDTH}'"
        return (f"<dashboard name={quoteattr(self.name)}><style><style-rule element='table'><format attr='background-color' "
                f"value='#ffffff' /></style-rule></style><size {size} /><zones><zone h='100000' id='2' type-v2='layout-basic' "
                f"w='100000' x='0' y='0'>{out}</zone></zones></dashboard>")

    def window(self):
        views = "".join(f"<viewpoint name={quoteattr(z[0].name)}><zoom type='entire-view' /></viewpoint>"
                        for z in self.zones if isinstance(z[0], Sheet))
        return f"<window class='dashboard' name={quoteattr(self.name)}><viewpoints>{views}</viewpoints><active id='-1' /></window>"


CARDS = ("<cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' /><card type='marks' /></strip>"
         "</edge><edge name='top'><strip size='2147483647'><card type='columns' /></strip><strip size='2147483647'>"
         "<card type='rows' /></strip><strip size='31'><card type='title' /></strip></edge></cards>")


def workbook(saved, pages):
    sheets = list({id(z[0]): z[0] for p in pages for z in p.zones if isinstance(z[0], Sheet)}.values())
    sources = list({id(s.source): s.source for s in sheets}.values())
    for source in sources:
        source.connection = re.search(r"<named-connections>.*?</named-connections>", saved, re.S)[0] if saved else ""
    return ("<?xml version='1.0' encoding='utf-8' ?>\n<workbook original-version='18.1' source-build='2026.2.2' "
            "source-platform='mac' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>"
            f"<datasources>{''.join(s.xml() for s in sources)}</datasources><worksheets>{''.join(s.xml() for s in sheets)}"
            f"</worksheets><dashboards>{''.join(p.xml() for p in pages)}</dashboards><windows source-height='30'>"
            + "".join(p.window() for p in pages)
            + "".join(f"<window class='worksheet' hidden='true' name={quoteattr(s.name)}>{CARDS}</window>" for s in sheets)
            + "</windows></workbook>\n"), sources


def main(out, saved=None):
    from tableauhyperapi import HyperProcess, Telemetry  # only needed here, so the tests run without it

    from tableau.charts import pages
    pages, out = pages(), Path(out)
    body, sources = workbook(saved and Path(saved).read_text(), pages)
    with (tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as package,
          HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_dir": folder}) as hyper):
        package.writestr(out.stem + ".twb", body)
        for source in sources:
            package.write(source.extract(hyper, folder), f"Data/Extracts/{source.name}.hyper")
        for image in {z[0] for p in pages for z in p.zones if isinstance(z[0], str)}:
            package.write(Path(__file__).parent / Path(image).name, image)
    print("Wrote", out)


if __name__ == "__main__":
    from tableau import build  # so charts.py and this file share the same classes
    build.main(*sys.argv[1:3])
