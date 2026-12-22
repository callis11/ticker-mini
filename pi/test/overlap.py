"""Every game screen at every logo size, with a wide spread of scores, clocks, betting lines and channels: no writing
may land on a logo, run off the panel, or cross into the next box.  Run by run_tests.py."""
import time

import tp_data
import tp_screens as S

LIVE = {"NFL": ["9:12 - 3rd", "0:02 - 4th", "15:00 - 1st", "Halftime", "End of 3rd", "12:44 - OT", "Delayed", "End of 4th"],
        "CFB": ["9:12 - 3rd", "Halftime", "0:45 - 2OT", "End of 1st", "Delayed"],
        "NBA": ["4:31 - 3rd", "0:45.3 - 2nd", "Halftime", "End of 3rd", "11:59 - OT", "2:00 - 2OT", "0:00.4 - 4th"],
        "CBB": ["4:31 - 2nd Half", "19:59 - 1st Half", "Halftime", "0:45.3 - 2nd Half", "3:12 - OT", "0:02.1 - 2OT", "End of 1st Half"],
        "NHL": ["12:10 - 2nd", "End of 1st", "0:30.5 - 3rd", "4:59 - OT", "Shootout", "1st Intermission", "2nd Intermission"],
        "MLB": ["Top 7th", "Bottom 10th", "Middle 3rd", "End 9th", "Rain Delay", "Bot 11th"],
        "EPL": ["45'+2", "90'+7", "HT", "12'", "ET 105'", "Pens"]}
POST = ["Final", "Final/OT", "Final/2OT", "F/10", "Final/SO", "Postponed", "Canceled", "FT", "AET", "FT-Pens", "Final/3OT"]
SCORES = {"NFL": [("14", "17"), ("0", "0"), ("45", "42"), ("3", "56")], "CFB": [("55", "58"), ("70", "63"), ("7", "0")],
          "NBA": [("118", "121"), ("61", "70"), ("145", "143"), ("9", "12")], "CBB": [("61", "70"), ("101", "100"), ("8", "4")],
          "NHL": [("2", "3"), ("10", "9"), ("0", "0")], "MLB": [("5", "4"), ("12", "11"), ("0", "1"), ("21", "20")],
          "EPL": [("2", "1"), ("0", "0"), ("10", "0")]}
ODDS = [("", ""), ("DET -3.5", "47.5"), ("OKC -11.5", "219.5"), ("MICH -21.5", "147.5"), ("EVEN", "8.5"), ("WSH -1.5", "5.5"), ("BAMA -13.5", "52.5"), ("PK", "")]
TVS = ["", "ESPN", "FOX", "NBA League Pass", "Prime Video", "ESPN+", "Big Ten Network", "CBS Sports Network", "Peacock", "FanDuel SN Detroit", "ABC/ESPN+"]
ABBRS = [("GB", "DET"), ("MICH", "MSU"), ("WSH", "OKC"), ("BAMA", "UGA"), ("WMMM", "WWWW"), ("I", "II")]
SIZES = ((48, None), (48, 40), (40, None), (40, 40), (0, None), (48, "grid"))
BLACK = (0, 0, 0)


class NoLogos:
    """Stands in for the logos: draws nothing, and notes the box each one would have filled."""
    on = True

    def __init__(self):
        self.boxes = []

    def draw(self, im, lg, s, x, cy, size, h=None):
        h = h or size
        self.boxes.append((int(x), int(cy - h / 2), int(x) + size, int(cy - h / 2) + h))


def side(i, ab, sc, **kw):
    return tp_data.Side(id=str(i), abbr=ab, score=sc, color="0076b6", alt="bbbbbb", rec="10-3", **kw)


def games():
    now = time.time()
    for lg in LIVE:
        for aa, hh in ABBRS:
            for sa, sh in SCORES[lg]:
                a, h = side(1, aa, sa, rank=1), side(2, hh, sh, home=True)
                for d in LIVE[lg]:
                    for extra in ({}, {"down": "3rd & 7", "poss": "1"}, {"down": "1st & Goal", "rz": True, "poss": "2"}, {"down": "4th & Inches"}, {"down": "2nd & 10"}) if lg in ("NFL", "CFB") \
                            else ({"bases": (True, False, True), "outs": 2},) if lg == "MLB" else ({},):
                        yield "live %s %r %s" % (lg, d, sorted(extra)), tp_data.Game(lg=lg, id="1", state="in", detail=d, when=now - 3000, a=a, h=h, **extra)
                for off, st in (("DELAYED", "in"), ("SUSPENDED", "in"), ("POSTPONED", "post"), ("CANCELED", "post"), ("POSTPONED", "pre")):
                    yield "%s %s %s" % (lg, off, st), tp_data.Game(lg=lg, id="1", state=st, detail=off.title(), when=now - 3000, a=a, h=h, off=off)
                for d in POST:
                    for ago in (9000, 5 * 86400):
                        yield "over %s %r" % (lg, d), tp_data.Game(lg=lg, id="1", state="post", detail=d, when=now - ago, a=a, h=h)
            for od, ou in ODDS:
                for tv in TVS:
                    for dt in (1800, 30 * 3600, 6 * 86400):
                        yield "to come %s odds=%r ou=%r tv=%r" % (lg, od, ou, tv), tp_data.Game(
                            lg=lg, id="1", state="pre", when=now + dt, a=side(1, aa, "", rank=3), h=side(2, hh, "", home=True), odds=od, ou=ou, tv=tv)


def run(app):
    """(how many screens were drawn, the ones with something wrong)."""
    real, logo = app.logos, app.cfg["logo"]
    stand = app.logos = NoLogos()
    bad, n = {}, 0
    try:
        for tag, g in games():
            for logo_size, size in SIZES:
                app.cfg["logo"] = logo_size
                del stand.boxes[:]
                im = S.grid(app, [g, g, g, g]) if size == "grid" else S.sports(app, g, size)
                n += 1
                px = im.load()
                on = sum(1 for x0, y0, x1, y1 in stand.boxes for y in range(max(0, y0), min(S.H, y1)) for x in range(max(0, x0), min(S.W, x1)) if px[x, y] != BLACK)
                if size == "grid":
                    off = sum(1 for y in range(S.H) if y != 31 and (px[63, y] not in (BLACK, S.LINE) or px[64, y] != BLACK))
                else:
                    off = sum(1 for y in range(10, S.H) if px[0, y] != BLACK or px[S.W - 1, y] != BLACK)
                if on or off:
                    bad.setdefault((tag, logo_size, size), "%d dots on a logo, %d at an edge: %s %s at %s %s" % (on, off, g.a.abbr, g.a.score, g.h.abbr, g.h.score))
    finally:
        app.logos, app.cfg["logo"] = real, logo
    return n, bad
