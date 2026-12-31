"""The four dashboard pages. The numbers in every title are worked out in Tableau, so they stay right after a refresh."""

from concurrent.futures import ThreadPoolExecutor
from functools import cache

from pipeline.export import TABLES, rounded
from pipeline.warehouse import read
from tableau.build import DOT, INK, SOFT, Page, Sheet, Source

GREEN, RED = "#17803f", "#d93f25"
PALE_GREEN, PINK, PALE_RED = "#5fb37e", "#f8cabf", "#ec7a66"  # light enough for black numbers on top
SIGNED = 'c"+"0.0;"−"0.0;0'
WHOLE = 'c"+"0;"−"0;"Par"'
OVER = "IF ROUND({0}) = 0 THEN 'level par' ELSE STR(ABS(ROUND({0}))) + IIF({0} > 0, ' over par', ' under par') END"


ENOUGH = 10  # a course or hole played fewer times is drawn, but never named in a title. Same as in docs/dashboard/lib.js


def head(words):
    return (words, 13, INK, True)


def note(words):
    return ("|" + words, 9, SOFT, False)


def tip(first, rest=""):
    return [(first, 10, INK, True)] + ([("|" + rest, 9, SOFT, False)] if rest else [])


@cache
def everything():
    with ThreadPoolExecutor(8) as pool:
        return dict(zip(TABLES, pool.map(read, TABLES.values())))


def load(name, calcs=None, **looks):
    return Source(name, [rounded(row) for row in everything()[name]], calcs, **looks)


def opening(source, name, title, lead):
    """The big sentence at the top of a page, on a sheet with nothing drawn in it."""
    source.calcs |= {"headline": ("string", title), "lead": ("string", lead), "nothing": ("real", "0.0")}
    return Sheet(name, source, title=[("<attr:headline:n>", 22, INK, True), ("|<attr:lead:n>", 11, SOFT, False)],
                 rows=["min:nothing"], axes={"min:nothing": {"hide": True}}, detail=["attr:headline:n", "attr:lead:n"],
                 panes=[dict(mark="Circle", color="#ffffff", size=0.1)])


def scoring(about):
    first = "{AVG(IF [played_on] < DATEADD('year', 1, {MIN([played_on])}) THEN [to_par] END)}"
    last = "{AVG(IF [played_on] > DATEADD('year', -1, {MAX([played_on])}) THEN [to_par] END)}"
    rounds = load("rounds", {
        "early": ("real", first), "late": ("real", last), "change": ("integer", "INT(ROUND([early]) - ROUND([late]))"),
        "trend": ("string", "'Single rounds jump around, ' + IF [change] > 0 THEN 'but the trend is slowly down' "
                            "ELSEIF [change] < 0 THEN 'but the trend is slowly up' ELSE 'but the trend is flat' END"),
        "best": ("string", "IF [to_par] = {MIN([to_par])} THEN 'Best round: ' + STR([strokes]) + ', ' + "
                           + OVER.format("[to_par]") + " END"),
    }, formats={"to_par": WHOLE, "average_last_10": SIGNED})
    top = opening(rounds, "Scoring headline",
                  "IF [change] = 0 THEN 'My scores are about the same as when I started' ELSE 'I now take about ' + "
                  "STR(ABS([change])) + IIF([change] > 0, ' fewer', ' more') + IIF(ABS([change]) = 1, ' stroke', ' strokes') "
                  "+ ' a round than when I started' END",
                  "'My finished 18-hole rounds averaged ' + " + OVER.format("[early]") + " + ' in the first 12 months and ' + "
                  + OVER.format("[late]") + " + ' in the last 12. Par is the number of strokes a hole is meant to take, so lower is better.'")
    trend = Sheet("Trend", rounds, title=[head("<attr:trend:n>"), note("Each grey dot is one finished 18-hole round. The line is the average of the 10 rounds up to that point.")],
                  cols=["none:played_on"], rows=["sum:to_par", "sum:average_last_10"], dual="sum:average_last_10", grid="rows",
                  axes={"none:played_on": {}, "sum:to_par": {}, "sum:average_last_10": {"hide": True}},
                  detail=["attr:trend:n"],
                  panes=[dict(mark="Circle", color=DOT, size=0.8, encode={"lod": ["none:round_id:n"]}, label=[("<attr:best:n>", 10, INK, True)],
                              tip=tip("<sum:strokes> strokes (<sum:to_par>)", "<attr:course_name:n>")),
                         dict(mark="Line", color=INK, size=0.6, tip=tip("Average of these 10 rounds: <sum:average_last_10>"))])

    card = load("scorecard", {
        "strokes": ("string", "CASE [sort_order] WHEN 1 THEN '3' WHEN 2 THEN '4' WHEN 3 THEN '5' ELSE '6+' END"),
        "when": ("string", "IIF([period] = 'first_12_months', 'First 12 months', 'Last 12 months')"),
        "spot_name": ("string", "RIGHT('0' + STR([spot]), 2)"), "level": ("real", "0.0"), "level_too": ("real", "0.0"),
        **{f"{when}_{n}": ("integer", f"{{SUM(IF [period] = '{when}_12_months' AND [sort_order] = {n} THEN 1 ELSE 0 END)}}")
           for when in ("first", "last") for n in (2, 4)},
        "changes": ("string", "IF [last_2] = [first_2] AND [last_4] = [first_4] THEN 'A typical round looks much the same as it did at the start' "
                              "ELSE 'A typical round now has ' + STR([last_2]) + ' pars and ' + STR([last_4]) + ' holes two or more over par. "
                              "It was ' + STR([first_2]) + ' and ' + STR([first_4]) END"),
    }, colors={"result": {"Birdie or better": GREEN, "Par": "#ffffff", "Bogey": SOFT, "Double bogey or worse": RED}},
        shapes={"result": {"Birdie or better": "circle", "Par": "circle", "Bogey": "square", "Double bogey or worse": "square"}})
    line = dict(min=-1, max=1, hide=True)
    scorecard = Sheet("Scorecard", card, title=[head("<attr:changes:n>"), note(
        "An average round as 18 whole holes, sorted from best to worst, with strokes written as if every hole were a par 4. "
        "Circle: one under par (birdie). No mark: par. Grey square: one over (bogey). Red square: two or more over.")],
        cols=["none:spot_name:n"], rows=["none:when:n", "avg:level", "avg:level_too"], dual="avg:level_too", heads=False,
        axes={"avg:level": line, "avg:level_too": line}, detail=["attr:changes:n"], header={"none:when:n": 110},
        panes=[dict(mark="Shape", size=2.6, encode={"color": "none:result:n", "shape": "none:result:n"}, tip=tip("<attr:when:n>")),
               dict(mark="Text", label=[("<attr:strokes:n>", 12, INK, True)], tip=tip("<attr:when:n>"))])

    # A handicap uses the latest 20 rounds. Before that it swings on a handful of scores, so the line starts at round 20
    caps = load("handicap", {
        "settled": ("real", "IF [rounds_counted] >= 20 OR {MAX([rounds_counted])} < 20 THEN [handicap_index] END"),
        "now": ("real", "{MAX(IF [rounds_counted] = {MAX(IF NOT ISNULL([settled]) THEN [rounds_counted] END)} THEN [settled] END)}"),
        "says": ("string", "'My handicap is ' + STR(ROUND([now], 1)) + ', and has moved between ' + STR(ROUND({MIN([settled])}, 1)) "
                           "+ ' and ' + STR(ROUND({MAX([settled])}, 1))"),
    }, formats={"settled": "n0.0"})
    handicap = Sheet("Handicap", caps, title=[head("<attr:says:n>"), note("Roughly how many strokes over par my better rounds are, so lower is better. My own estimate, not an official one. Starts at my 20th round, when it settles.")],
                     cols=["none:played_on"], rows=["avg:settled"], grid="rows", detail=["attr:says:n"],
                     axes={"none:played_on": {}, "avg:settled": {"format": "n0"}},
                     panes=[dict(mark="Line", color=INK, size=0.6, tip=tip("Handicap <avg:settled>"))])

    places = load("courses", {
        # Courses are only compared from the same tees, so a tee needs two of them with enough rounds
        "known": ("real", f"IF [rounds] >= {ENOUGH} THEN [avg_to_par] END"),
        "tee_rounds": ("integer", "IF {FIXED [tee_name] : COUNT([known])} > 1 THEN {FIXED [tee_name] : SUM(IF NOT ISNULL([known]) THEN [rounds] END)} END"),
        "main_tee": ("string", "{MAX(IF [tee_rounds] = {MAX([tee_rounds])} THEN [tee_name] END)}"),
        "usual_average": ("real", "{MAX(IF [rounds] = {MAX([rounds])} THEN [avg_to_par] END)}"),
        "easiest": ("string", "IF ISNULL([main_tee]) THEN 'From the ' + LOWER({MAX(IF [rounds] = {MAX([rounds])} THEN [tee_name] END)}) + ' tees at ' + "
                              "{MAX(IF [rounds] = {MAX([rounds])} THEN [course_name] END)} + ', which I play most, I average ' + "
                              + OVER.format("[usual_average]") + " ELSE 'From the ' + LOWER([main_tee]) + ' tees, I score best at ' + "
                              "{MAX(IF [tee_name] = [main_tee] AND [known] = {FIXED [tee_name] : MIN([known])} THEN [course_name] END)} END"),
        "tees": ("string", "[tee_name] + ' tees'"),
    }, formats={"avg_to_par": SIGNED, "best_to_par": WHOLE})
    courses = Sheet("Courses", places, title=[head("<attr:easiest:n>"), note("The bar is my average strokes over par and the dot is my best round there. Shorter is better. Compare courses from the same tees, because the tees change a course's length. With fewer than 10 rounds, an average can be luck.")],
                    cols=["avg:avg_to_par", "avg:best_to_par"], rows=["none:tees:n", "none:course_name:n"], dual="avg:best_to_par", detail=["attr:easiest:n"],
                    axes={"avg:avg_to_par": {"hide": True}, "avg:best_to_par": {"hide": True}}, header={"none:tees:n": 90, "none:course_name:n": 190},
                    sort={"none:course_name:n": ("avg:avg_to_par", "ASC")},
                    panes=[dict(mark="Bar", color=DOT, size=0.9, label=[("\u00a0\u00a0<avg:avg_to_par>", 10, INK, True)],
                                tip=tip("<avg:avg_to_par> on average", "<sum:rounds> rounds")),
                           dict(mark="Circle", color=INK, size=0.9, tip=tip("Best round: <avg:best_to_par>"))])
    return Page("Scoring", 1500, [(about, 20, 10, 1060, 60), (top, 20, 75, 1060, 100), (trend, 20, 215, 1060, 470),
                                  (scorecard, 20, 715, 1060, 250), (handicap, 20, 1000, 450, 440), (courses, 500, 1000, 580, 440)])


def strokes(about):
    names = "CASE [step] WHEN 'Getting to the green' THEN {0} WHEN 'Penalties' THEN {1} WHEN 'Putting' THEN {2} END"
    value = "STR(ROUND(ABS({MAX(IF [step] = '%s' THEN [strokes] END)}), 1))"
    signed = "{MAX(IF [step] = '%s' THEN [strokes] END)}"
    bridge = load("waterfall", {
        "tone": ("string", "IF [step] = 'My average' THEN 'total' ELSEIF [strokes] > 0 THEN 'lost' ELSE 'saved' END"),
        "worst": ("string", "{MAX(IF [step] <> 'My average' AND [strokes] = {MAX(IF [step] <> 'My average' THEN [strokes] END)} THEN [step] END)}"),
        "meaning": ("string", "IF [step] = 'My average' THEN 'Strokes over par per 18 holes' ELSE "
                    + names.format("'Extra shots to reach the green'", "'Lost balls, water, out of bounds'",
                                   "IIF([strokes] > 0, 'More than two putts a hole', 'Fewer than two putts a hole')") + " END"),
        "sums": ("string", "'Getting to the green ' + IIF(" + signed % "Getting to the green" + " > 0, 'adds ', 'saves ') + "
                 + value % "Getting to the green" + " + ' strokes a round, penalties add ' + " + value % "Penalties" + " + ' and putting ' + "
                 "IIF(" + signed % "Putting" + " > 0, 'adds ', 'gives back ') + " + value % "Putting"),
    }, colors={"tone": {"total": DOT, "lost": PALE_RED, "saved": PALE_GREEN}}, formats={"strokes": SIGNED})
    top = opening(bridge, "Strokes headline",
                  "'Most of my extra strokes ' + CASE [worst] WHEN 'Getting to the green' THEN 'go on getting to the green' "
                  "WHEN 'Penalties' THEN 'come from penalties' ELSE 'come from putting' END",
                  "'Over 18 holes I average ' + " + value % "My average" + " + ' over par in the rounds where I recorded putts and penalties. "
                  "Every stroke over par was lost somewhere, and this page shows where.'")
    steps = Sheet("Where strokes go", bridge, title=[head("<attr:sums:n>"), note(
        "A hole played to par, as drawn above: reach the green in the expected shots, then two putts. The bars count what I add to that over 18 holes, each starting where the last one ended.")],
        cols=["avg:starts_at"], rows=["none:step:n", "none:meaning:n"], axes={"avg:starts_at": {"hide": True}},
        sort={"none:step:n": ("min:sort_order", "ASC")}, header={"none:step:n": 150, "none:meaning:n": 270}, detail=["attr:sums:n"],
        panes=[dict(mark="GanttBar", size=1.2, encode={"size": "avg:strokes", "color": "none:tone:n"},
                    label=[("<avg:strokes>", 14, INK, True)], tip=tip("<avg:strokes> strokes per 18 holes"))])

    split = load("strokes_split", {
        "quarter": ("string", "IF [period] <> 'all' THEN MID([period], 3, 2) + ' ' + RIGHT([period], 2) END"),
        "tone": ("string", "IF [strokes_per_18] > 0 THEN 'lost' ELSE 'saved' END"),
        "scope": ("string", "IIF([period] = 'all', 'all', 'quarter')"),
        "ends": ("string", "'Getting to the green costs ' + STR(ROUND({MAX(IF [category] = 'Getting to the green' AND [period] = {MAX(IF [period] <> 'all' THEN [period] END)} "
                           "THEN [strokes_per_18] END)}, 1)) + ' strokes a round now. It was ' + STR(ROUND({MAX(IF [category] = 'Getting to the green' AND [period] = "
                           "{MIN(IF [period] <> 'all' THEN [period] END)} THEN [strokes_per_18] END)}, 1)) + ' when I began recording every shot'"),
    }, colors={"tone": {"lost": RED, "saved": GREEN}}, formats={"strokes_per_18": SIGNED})
    quarters = Sheet("By quarter", split, title=[head("<attr:ends:n>"), note("Strokes against par per 18 holes, one column for every three months (25 Q3 is July to September 2025). Red above the line is strokes lost, green below it is strokes saved.")],
                     cols=["none:category:n", "none:quarter:n"], rows=["avg:strokes_per_18"], grid="rows", keep={"none:scope:n": ["quarter"]}, detail=["attr:ends:n"],
                     axes={"avg:strokes_per_18": {}}, sort={"none:category:n": ("min:sort_order", "ASC")}, upright=["none:quarter:n"],
                     panes=[dict(mark="Bar", size=1.1, encode={"color": "none:tone:n"}, label=[("<avg:strokes_per_18>", 9, INK, True)],
                                 tip=tip("<avg:strokes_per_18> strokes per 18 holes", "<sum:holes> holes"))])

    grid = load("hole_grid", {
        "ranked": ("real", f"IF [times_played] >= {ENOUGH} OR {{MAX([times_played])}} < {ENOUGH} THEN [avg_to_par] END"),
        "hardest": ("string", "'Hole ' + STR({MAX(IF [ranked] = {MAX([ranked])} THEN [hole_number] END)}) + ' at ' + "
                              "{MAX(IF [ranked] = {MAX([ranked])} THEN [course_name] END)} + ' has been my hardest, ' + "
                              "STR(ROUND({MAX([ranked])}, 1)) + ' over par on average'"),
    }, formats={"avg_to_par": "n0.0"})
    holes = Sheet("Hole grid", grid, title=[head("<attr:hardest:n>"), note("Laid out like a scorecard. Each number is my average strokes over par on that hole, and the deeper the red, the harder the hole. Gaps of 0.1 or 0.2 can be luck, and holes played fewer than 10 times are not ranked.")],
                  cols=["none:hole_number:o"], rows=["none:course_name:n"], detail=["attr:hardest:n"], header={"none:course_name:n": 190},
                  shades=("avg:avg_to_par", "#fdf3f0", "#f6b9ab", "#e8705a"),
                  panes=[dict(mark="Square", size=4, encode={"color": "avg:avg_to_par"}, label=[("<avg:avg_to_par>", 11, INK, True)],
                              tip=tip("<avg:avg_to_par> over par", "Par <avg:par>, <avg:yardage> yards, played <sum:times_played> times"))])

    ended = load("par_results", {
        "order": ("integer", "CASE [result] WHEN 'Birdie or better' THEN 4 WHEN 'Par' THEN 3 WHEN 'Bogey' THEN 2 ELSE 1 END"),
        "result_name": ("string", "STR([order]) + ' ' + [result]"),
        "holes_like_this": ("string", "'Par ' + STR([par]) + 's: +' + STR(ROUND([avg_to_par], 2))"),
        "costly": ("string", "'Par ' + STR({MAX(IF [avg_to_par] = {MAX([avg_to_par])} THEN [par] END)}) + 's cost me the most per hole, ' + "
                             "STR(ROUND({MAX([avg_to_par])}, 2)) + ' over par on average'"),
    }, colors={"result_name": {"4 Birdie or better": PALE_GREEN, "3 Par": DOT, "2 Bogey": PINK, "1 Double bogey or worse": PALE_RED}}, formats={"share": "p0%"})
    kinds = Sheet("By par", ended, title=[head("<attr:costly:n>"), note("How each kind of hole ended, with my average beside it. From left: birdie or better in green, par in grey, bogey (one over) in pink, double bogey or worse in red.")],
                  cols=["sum:share"], rows=["none:holes_like_this:n"], axes={"sum:share": {"hide": True, "min": 0, "max": 1}}, detail=["attr:costly:n"],
                  header={"none:holes_like_this:n": 130},
                  panes=[dict(mark="Bar", size=1.2, encode={"color": "none:result_name:n"}, label=[("<sum:share>", 11, INK, True)],
                              tip=tip("<sum:share> of these holes", "<attr:result:n>, over <avg:holes> holes"))])
    return Page("Lost strokes", 1990, [(about, 20, 10, 1060, 60), (top, 20, 75, 1060, 100), ("Image/hole.png", 20, 215, 1060, 240), (steps, 20, 465, 1060, 330),
                                       (quarters, 20, 830, 1060, 380), (holes, 20, 1245, 1060, 330), (kinds, 20, 1610, 1060, 260),
                                       ([("This is a simple count of strokes against par. It is not the \"strokes gained\" measure used for professionals, which needs the position of every shot.", 9, SOFT, False)], 20, 1890, 1060, 50)])


def shots(about):
    side = "{FIXED [shot], [direction] : SUM([share])}"
    miss = "{MAX(IF [shot] = '%s' AND [direction] <> 'on_target' AND " + side + " = {FIXED [shot] : MAX(IF [direction] <> 'on_target' THEN " + side + " END)} THEN %s END)}"
    went = "CASE {0} WHEN 'left' THEN 'goes left' WHEN 'right' THEN 'goes right' WHEN 'short' THEN 'comes up short' ELSE 'goes too long' END"
    misses = load("misses", {
        "tee_side": ("string", miss % ("tee", "[direction]")), "green_side": ("string", miss % ("green", "[direction]")),
        "tee_miss": ("real", miss % ("tee", side)), "green_miss": ("real", miss % ("green", side)),
    })
    top = opening(misses, "Shots headline",
                  "IF [tee_side] = [green_side] THEN 'My most common miss ' + " + went.format("[tee_side]") +
                  " ELSE 'My tee shots miss ' + [tee_side] + ' most, my shots at the green ' + [green_side] END",
                  "'It is the biggest single miss on both kinds of shot: ' + STR(ROUND(100 * [tee_miss])) + '% of tee shots and ' + STR(ROUND(100 * [green_miss])) + '% of shots at the green.'"
                  .replace("'It is the biggest single miss on both kinds of shot: '", "IIF([tee_side] = [green_side], 'It is the biggest single miss on both kinds of shot: ', 'That is ')"))

    ground = {"4": "#e2ecdd", "3": "#c3dbb9", "2": "#9cc692", "1": "#f8ebc8"}  # Tableau draws the last name first
    drawing = load("hole_map")
    drawing.looks["color"] = {
        "item": {name: ground[name[0]] for name in sorted({r["item"] for r in drawing.data if r["kind"] == "ground"})},
        "landing": {"good": GREEN, "rough": SOFT, "bunker": "#b98a10", "out": RED, "label": INK}}
    drawing.calcs = {
        "ground": ("real", "IF [kind] = 'ground' THEN [y] END"), "marks": ("real", "IF [kind] <> 'ground' THEN [y] END"),
        "dot": ("string", "IIF([kind] = 'dot', '●', '')"),
        "words": ("string", "IF [kind] = 'label' THEN STR(ROUND(100 * [share])) + '%' + CHAR(10) + CASE [direction] WHEN 'on_target' THEN 'on target' WHEN 'short' THEN 'too short' "
                            "WHEN 'long' THEN 'too long' ELSE [direction] END ELSE '' END"),
        "story": ("string", "CASE [landing] WHEN 'good' THEN 'On target' WHEN 'rough' THEN 'Missed ' + [direction] + ', in rough' WHEN 'bunker' THEN 'Missed ' + [direction] + ', in sand' "
                            "WHEN 'out' THEN 'Missed ' + [direction] + ', out of play' ELSE STR([shots]) + ' shots' END"),
        **{f"{shot}_hit": ("integer", f"INT(ROUND(100 * {{MAX(IF [kind] = 'label' AND [shot] = '{shot}' AND [direction] = 'on_target' THEN [share] END)}}))") for shot in ("tee", "green")},
        "tee_says": ("string", "STR([tee_hit]) + ' of every 100 tee shots reach the fairway'"),
        "green_says": ("string", "STR([green_hit]) + ' of every 100 shots at the green land on it'"),
    }
    frame = dict(min=-3, max=103, hide=True)
    maps = [Sheet(f"{name} map", drawing, title=[head(f"<attr:{shot}_says:n>"), note(words)], cols=["avg:x"], rows=["avg:ground", "avg:marks"], dual="avg:marks",
                  keep={"none:shot:n": [shot]}, detail=[f"attr:{shot}_says:n"], axes={"avg:x": frame, "avg:ground": frame, "avg:marks": frame},
                  panes=[dict(mark="Polygon", encode={"color": "none:item:n", "path": "none:path:q"}, tip=tip("The hole from above")),
                         dict(mark="Text", encode={"color": "none:landing:n", "lod": ["none:kind:n", "none:item:n"]},
                              label=[("<attr:dot:n>", 11, None, False), ("<attr:words:n>", 13, None, True)], tip=tip("<attr:story:n>"))])
            for shot, name, words in (("tee", "Tee", "First shot on a longer hole, aimed at the mown strip in the middle. Hit from the bottom."),
                                      ("green", "Green", "Aimed at the green, the short grass around the flag. Hit from the bottom."))]
    key = [("Each dot is 1 shot in every 100, placed on the side it went.  ", 10, SOFT, False), ("● on target   ", 10, GREEN, True), ("● rough   ", 10, SOFT, True),
           ("● sand   ", 10, "#8a660a", True), ("● out of play", 10, RED, True), ("  Dots show the side and what the ball landed in, not the exact spot.", 10, SOFT, False)]

    enough = "[shots] >= 30"
    at = "{%s(IF " + enough + " THEN [from_yards] END)}"
    far = load("green_by_distance", {
        "yards": ("real", "IF [shots] >= 10 THEN [from_yards] + 10.0 END"), "spread": ("real", "[high] - [low]"),
        "says": ("string", "'From ' + {MAX(IF [from_yards] = %s THEN [label] END)} + ' yards I hit the green ' + STR(ROUND(100 * {MAX(IF [from_yards] = %s THEN [hit_rate] END)})) + "
                           "'%% of the time. From ' + {MAX(IF [from_yards] = %s THEN [label] END)} + ', ' + STR(ROUND(100 * {MAX(IF [from_yards] = %s THEN [hit_rate] END)})) + '%%'"
                           % (at % "MIN", at % "MIN", at % "MAX", at % "MAX")),
    }, formats={"hit_rate": "p0%", "low": "p0%", "high": "p0%"})
    full, room = dict(min=0, max=1), dict(min=-0.06, max=1)  # room for the numbers under the lowest dots
    distance = Sheet("By distance", far, title=[head("<attr:says:n>"), note("Each dot is the share of shots that landed on the green from that distance. Higher is better. The pale band is where the true number probably lies: a taller band means fewer shots, so more guesswork. Distances with fewer than 10 shots are left out.")],
                     cols=["avg:yards"], rows=["avg:low", "avg:hit_rate"], dual="avg:hit_rate", grid="rows", detail=["attr:says:n", "none:label:n"],
                     axes={"avg:yards": {"title": "Yards from the hole", "step": 50}, "avg:low": {**room, "step": 0.25}, "avg:hit_rate": {**room, "hide": True}},
                     panes=[dict(mark="GanttBar", color="#d3e8da", size=0.7, encode={"size": "avg:spread"}, tip=tip("Likely between <avg:low> and <avg:high>")),
                            dict(mark="Circle", color=GREEN, size=1.6, label=[("<avg:hit_rate>", 10, INK, True)], tip=tip("<avg:hit_rate> hit the green", "<attr:label:n> yards, <sum:shots> shots"))])

    judged = "[role] = '%s' AND " + enough
    pick = "{MAX(IF " + judged + " AND [hit_rate] = {%s(IF " + judged + " THEN [hit_rate] END)} THEN %s END)}"
    clubs = load("clubs", {
        "judged": ("string", "IF " + enough + " THEN [role] ELSE 'too few' END"),
        "used": ("string", "STR(ROUND([typical_yards])) + ' yards, ' + STR([shots]) + ' shots'"),
        "times": ("string", "STR([shots]) + ' shots'"),
        "best": ("string", "'I find the green ' + STR(ROUND(100 * " + pick % ("green", "MAX", "green", "[hit_rate]") + ")) + '% of the time with my ' + LOWER("
                 + pick % ("green", "MAX", "green", "[club_name]") + ") + ', and ' + STR(ROUND(100 * " + pick % ("green", "MIN", "green", "[hit_rate]")
                 + ")) + '% with my ' + LOWER(" + pick % ("green", "MIN", "green", "[club_name]") + ")"),
        **{f"tee_{end}_{what}": ("string" if what == "name" else "real", pick % ("tee", most, "tee", field))
           for end, most in (("top", "MAX"), ("low", "MIN")) for what, field in (("name", "LOWER([club_name])"), ("rate", "[hit_rate]"), ("shots", "FLOAT([shots])"))},
        "tee_all": ("real", "([tee_top_rate] * [tee_top_shots] + [tee_low_rate] * [tee_low_shots]) / ([tee_top_shots] + [tee_low_shots])"),
        # Only name a winner when the gap is bigger than luck would explain 19 times out of 20
        "tee_best": ("string", "IF [tee_top_rate] - [tee_low_rate] > 1.96 * SQRT([tee_all] * (1 - [tee_all]) * (1 / [tee_top_shots] + 1 / [tee_low_shots])) "
                     "THEN 'From the tee, my ' + [tee_top_name] + ' hits the fairway more often than my ' + [tee_low_name] "
                     "ELSE 'From the tee, no club is clearly safer: the gap could be luck' END"),
    }, formats={f: "p0%" for f in ("hit_rate", "left_share", "right_share", "out_share", "short_share", "long_share")})
    bar = lambda c, field, more, size=1.1: dict(mark="Bar", color=c, size=size, label=[(f"<avg:{field}>", 10, INK, True)], tip=tip(f"<avg:{field}>{more}"))
    third = {"min": 0, "max": 1.15, "step": 0.5}
    table = Sheet("Clubs", clubs, title=[head("<attr:best:n>"), note("Clubs used for shots at the green, longest first. A longer green bar is better. The grey bars show which side the misses go. Short clubs are used closer in, so part of their lead is an easier shot. Clubs with fewer than 30 shots are left out.")],
                  cols=["avg:hit_rate", "avg:left_share", "avg:right_share"], rows=["none:club_name:n", "none:used:n"], keep={"none:judged:n": ["green"]}, detail=["attr:best:n"],
                  axes={"avg:hit_rate": {**third, "title": "Hit the green"}, "avg:left_share": {**third, "title": "Missed left"}, "avg:right_share": {**third, "title": "Missed right"}},
                  sort={"none:club_name:n": ("avg:typical_yards", "DESC")}, header={"none:club_name:n": 120, "none:used:n": 150},
                  panes=[bar(GREEN, "hit_rate", " hit the green"), bar(DOT, "left_share", " missed left"), bar(DOT, "right_share", " missed right")])
    tees = Sheet("Tee clubs", clubs, title=[head("<attr:tee_best:n>"), note("Out of all tee shots with each club. A longer green bar and a shorter red bar are better.")],
                 cols=["avg:hit_rate", "avg:out_share"], rows=["none:club_name:n", "none:times:n"], keep={"none:judged:n": ["tee"]}, detail=["attr:tee_best:n"],
                 axes={"avg:hit_rate": {**third, "title": "Hit the fairway"}, "avg:out_share": {**third, "title": "Out of play"}},
                 sort={"none:club_name:n": ("min:sort_order", "ASC")}, header={"none:club_name:n": 80, "none:times:n": 80},
                 panes=[bar(GREEN, "hit_rate", " hit the fairway", 0.5), bar(RED, "out_share", " went out of play", 0.5)])

    putts = load("putt_results", {
        "order": ("integer", "CASE [result] WHEN 'One putt' THEN 3 WHEN 'Two putts' THEN 2 ELSE 1 END"), "result_name": ("string", "STR([order]) + ' ' + [result]"),
        "shown": ("real", "IF [share] >= 0.05 THEN [share] END"),  # thinner slices have no room for a number
        "share_of": ("string", "[band] + ' (' + STR([holes]) + ')'"),
        "long_putts": ("string", "'From ' + LOWER({MAX(IF [sort_order] = {MAX([sort_order])} THEN [band] END)}) + ', ' + STR(ROUND(100 * {MAX(IF [sort_order] = {MAX([sort_order])} "
                                 "AND [result] = 'Three or more' THEN [share] END)})) + '% of holes take three putts or more'"),
    }, colors={"result_name": {"3 One putt": PALE_GREEN, "2 Two putts": DOT, "1 Three or more": PALE_RED}}, formats={"share": "p0%", "shown": "p0%"})
    putting = Sheet("Putting", putts, title=[head("<attr:long_putts:n>"), note("By length of the first putt, with the number of holes in brackets. Green is one putt, grey is two and red is three or more. Covers only the holes where I recorded the distance.")],
                    cols=["sum:share"], rows=["none:share_of:n"], axes={"sum:share": {**full, "hide": True}}, detail=["attr:long_putts:n"], header={"none:share_of:n": 120},
                    sort={"none:share_of:n": ("min:sort_order", "ASC")},
                    panes=[dict(mark="Bar", size=1.2, encode={"color": "none:result_name:n"}, label=[("<sum:shown>", 10, INK, True)], tip=tip("<sum:share> of these holes", "<attr:result:n>"))])
    return Page("Shots", 2370, [(about, 20, 10, 1060, 60), (top, 20, 75, 1060, 100), (key, 20, 200, 1060, 40), (maps[0], 20, 245, 510, 620), (maps[1], 570, 245, 510, 620),
                                (distance, 20, 900, 1060, 420), (table, 20, 1355, 1060, 540), (tees, 20, 1930, 510, 380), (putting, 570, 1930, 510, 380)])


def practice(about):
    say = lambda *words: "CASE [scenario] " + " ".join(f"WHEN '{s}' THEN '{w}'" for s, w in zip(
        ("more greens hit", "more up-and-downs", "fewer penalties", "fewer three-putts", "more fairways hit"), words)) + " END"
    first, second = "[strokes_saved] = {MAX([strokes_saved])}", "[strokes_saved] = [runner_up]"
    fixes = load("practice", {
        "fix": ("string", say("Hit more greens", "More up-and-downs", "Fewer penalty strokes", "Fewer three-putts", "Hit more fairways")),
        "mistake": ("string", say("Missed greens", "Failed up-and-downs", "Penalty strokes", "Three-putts", "Missed fairways")),
        "runner_up": ("real", "{MAX(IF [strokes_saved] < {MAX([strokes_saved])} THEN [strokes_saved] END)}"),
        "tied": ("boolean", "{MAX(IF " + second + " THEN [saved_high] END)} >= {MAX(IF " + first + " THEN [saved_low] END)}"),
        "leads": ("string", "IF " + first + " OR ([tied] AND " + second + ") THEN 'yes' ELSE 'no' END"),
        "top_mistake": ("string", "{MAX(IF " + first + " THEN [mistake] END)}"), "next_mistake": ("string", "{MAX(IF " + second + " THEN [mistake] END)}"),
        "range": ("real", "[saved_high] - [saved_low]"), "cost": ("real", "[strokes_saved] / ([per_18] * 0.25)"),
        "saving": ("string", "'saves ' + STR(ROUND([strokes_saved], 1))"),
        "after": ("string", "'to ' + STR(ROUND([average_now] - [strokes_saved], 1)) + ' over par'"),
        "ranked": ("string", "'Fixing one in four ' + LOWER([top_mistake]) + ' would save about ' + STR(ROUND({MAX([strokes_saved])}, 1)) + ' strokes a round'"),
        "why": ("string", "[top_mistake] + ' happen about ' + STR(ROUND({MAX(IF " + first + " THEN [per_18] END)})) + ' times a round and cost about ' + "
                          "STR(ROUND({MAX(IF " + first + " THEN [cost] END)}, 1)) + IIF(ROUND({MAX(IF " + first + " THEN [cost] END)}, 1) = 1, ' stroke', ' strokes') + ' each'"),
    }, colors={"leads": {"yes": PALE_GREEN, "no": DOT}}, formats={"strokes_saved": "n0.0", "saved_low": "n0.0", "saved_high": "n0.0", "per_18": "n0.0", "cost": "n0.0"})
    top = opening(fixes, "Practice headline",
                  "IF [tied] THEN [top_mistake] + ' and ' + LOWER([next_mistake]) + ' cost me the most' ELSE [top_mistake] + ' cost me the most' END",
                  "IIF([tied], 'The top two are too close to call. ', '') + 'An up-and-down is missing the green but still making par: one shot onto it, then one putt.'")
    ranking = Sheet("What to practise", fixes, title=[head("<attr:ranked:n>"), note(
        "Strokes saved per 18 holes if one in four of these mistakes went away, and what my average would drop to. The thin line shows how far the answer could move with a different set of rounds.")],
        cols=["avg:strokes_saved", "avg:saved_low"], rows=["none:fix:n", "none:saving:n", "none:after:n"], dual="avg:saved_low", detail=["attr:ranked:n"],
        axes={"avg:strokes_saved": {"hide": True}, "avg:saved_low": {"hide": True}}, sort={"none:fix:n": ("avg:strokes_saved", "DESC")},
        header={"none:fix:n": 170, "none:saving:n": 90, "none:after:n": 130},
        panes=[dict(mark="Bar", size=1.1, encode={"color": "none:leads:n"}, tip=tip("<avg:strokes_saved> strokes a round")),
               dict(mark="GanttBar", color=INK, size=0.1, encode={"size": "avg:range"}, tip=tip("Likely between <avg:saved_low> and <avg:saved_high>"))])
    reasons = Sheet("Why it ranks", fixes, title=[head("<attr:why:n>"), note("Often is not enough: a mistake matters when it happens a lot and costs a lot. Both bars have to be long.")],
                    cols=["avg:per_18", "avg:cost"], rows=["none:mistake:n"], detail=["attr:why:n"], sort={"none:mistake:n": ("avg:strokes_saved", "DESC")}, header={"none:mistake:n": 170},
                    axes={"avg:per_18": {"title": "Times in a round"}, "avg:cost": {"title": "Strokes each one costs"}},
                    panes=[dict(mark="Bar", color=RED, size=1.1, label=[("<avg:per_18>", 11, INK, True)], tip=tip("<avg:per_18> times a round")),
                           dict(mark="Bar", color=PINK, size=1.1, label=[("<avg:cost>", 11, INK, True)], tip=tip("<avg:cost> strokes each"))])
    value = "{MAX(IF [model_name] = '%s' AND [metric] = '%s' THEN [%s] END)}"
    used = "{MAX(IF [is_used] AND STARTSWITH([model_name], '%s/') THEN [model_name] END)}"
    checks = load("model_metrics", {
        "green_used": ("string", used % "green_hit"), "hole_used": ("string", used % "hole_score"),
        "green_gain": ("real", "{MAX(IF [is_used] AND STARTSWITH([model_name], 'green_hit/') AND [metric] = 'log_loss' THEN 1 - [value] / [baseline_value] END)}"),
        "nothing": ("real", "0.0"),
        "checks": ("string", "IIF([green_used] = 'green_hit/baseline', 'Distance and club do not predict a green better than guessing my average, so the average is used. ', "
                             "'Distance and club predict a green ' + STR(ROUND(100 * [green_gain])) + '% better than guessing my average. ') + "
                             "IIF([hole_used] = 'hole_score/baseline', 'For my score on a hole, the simple average beat the models, so the average is used. ', "
                             "'Hole details predict my score on a hole better than my average does. ') + 'Simulated rounds average ' + STR(ROUND("
                             + value % ("round_simulator", "average_to_par", "value") + ", 1)) + ' over par, against ' + STR(ROUND("
                             + value % ("round_simulator", "average_to_par", "baseline_value") + ", 1)) + ' in the rounds they are built from.'"),
    })
    trust = Sheet("Checks", checks, title=[("How I checked the predictions", 13, INK, True), ("|<attr:checks:n>", 11, SOFT, False)], rows=["min:nothing"], axes={"min:nothing": {"hide": True}},
                  detail=["attr:checks:n"], panes=[dict(mark="Circle", color="#ffffff", size=0.1)])
    caution = [("This shows where my strokes are, not what practice guarantees", 13, INK, True),
               ("|For greens and fairways, the cost is the gap between my holes with the mistake and my holes without it. The other three count the extra strokes directly. "
                "The fixes overlap, because every failed up-and-down is also a missed green, so the savings cannot be added together.", 10, SOFT, False)]
    return Page("Practice", 1310, [(about, 20, 10, 1060, 60), (top, 20, 75, 1060, 100), (ranking, 20, 205, 1060, 400), (reasons, 20, 640, 1060, 400),
                                   (caution, 20, 1070, 510, 130), (trust, 570, 1070, 510, 200)])


def pages():
    summary = load("summary", {
        "about": ("string", "STR([total_rounds]) + ' rounds and ' + STR([total_holes]) + ' holes, ' + LEFT(DATENAME('month', [first_day]), 3) + ' ' + "
                            "STR(YEAR([first_day])) + ' to ' + LEFT(DATENAME('month', [last_day]), 3) + ' ' + STR(YEAR([last_day])) + '.' + "
                            "IIF([is_made_up], ' These are made-up sample rounds, used to build the dashboard until my own are loaded.', '')"),
        "nothing": ("real", "0.0")})
    about = Sheet("About", summary, title=[("Where my strokes go", 14, INK, True), ("|<attr:about:n>", 9, SOFT, False)], rows=["min:nothing"],
                  axes={"min:nothing": {"hide": True}}, detail=["attr:about:n"], panes=[dict(mark="Circle", color="#ffffff", size=0.1)])
    return [scoring(about), strokes(about), shots(about), practice(about)]
