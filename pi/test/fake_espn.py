"""A stand-in for ESPN, Open-Meteo, the weather service and GitHub, so the Pi ticker can be run and tested at a desk.

Every page has the shape the program expects of the real one; the scores are made up and the team pictures are
drawn here (plain shapes with letters: no real logo is in this repository).
    python3 fake_espn.py 8766        then run the ticker with SBT_FAKE=127.0.0.1:8766
"""
import io
import json
import random
import re
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image, ImageDraw, ImageFont
import os
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "BarlowCondensed-Bold.ttf")


def T(s):
    return [tuple(x.split(",")) for x in s.split(";")]


TEAMS = {
    "NFL": T("8,DET,Lions,0076b6,bbbbbb;9,GB,Packers,204e32,ffb612;3,CHI,Bears,0b1c3a,e64100;16,MIN,Vikings,4f2683,ffc62f;6,DAL,Cowboys,002a5c,b0b7bc;"
             "21,PHI,Eagles,06424d,a5acaf;12,KC,Chiefs,e31837,ffb612;2,BUF,Bills,00338d,d50a0a;33,BAL,Ravens,29126f,9e7c0c;23,PIT,Steelers,000000,ffb612;"
             "25,SF,49ers,aa0000,b3995d;14,LAR,Rams,003594,ffd100;26,SEA,Seahawks,002a5c,69be28;22,ARI,Cardinals,a40227,ffffff;15,MIA,Dolphins,008e97,fc4c02;17,NE,Patriots,002a5c,c60c30"),
    "NBA": T("8,DET,Pistons,1d42ba,c8102e;2,BOS,Celtics,008348,ffffff;5,CLE,Cavaliers,860038,bc945c;4,CHI,Bulls,ce1141,000000;13,LAL,Lakers,552583,fdb927;"
             "9,GS,Warriors,fdb927,1d428a;25,OKC,Thunder,007ac1,ef3b24;15,MIL,Bucks,00471b,eee1c6;18,NY,Knicks,1d428a,f58426;14,MIA,Heat,98002e,000000"),
    "NHL": T("5,DET,Red Wings,e30526,ffffff;4,CHI,Blackhawks,ce1126,000000;10,MTL,Canadiens,c41230,013a81;21,TOR,Maple Leafs,003e7e,ffffff;1,BOS,Bruins,231f20,fdb71a;17,COL,Avalanche,860038,005ea3"),
    "MLB": T("6,DET,Tigers,0a2240,ff4713;5,CLE,Guardians,002b5c,e31937;10,NYY,Yankees,132448,c4ced4;2,BOS,Red Sox,0d2b56,bd3039"),
    "CFB": T("127,MSU,Michigan St,18453b,ffffff;130,MICH,Michigan,00274c,ffcb05;194,OSU,Ohio State,ba0c2f,a8adb4;213,PSU,Penn State,061440,ffffff;"
             "333,ALA,Alabama,9e1632,ffffff;61,UGA,Georgia,ba0c2f,000000;251,TEX,Texas,c15d26,ffffff;2483,ORE,Oregon,007030,fee11a;87,ND,Notre Dame,0c2340,c99700;84,IU,Indiana,990000,edebeb"),
    "EPL": T("359,ARS,Arsenal,e20520,132257;364,LIV,Liverpool,d11317,ffffff;382,MNC,Man City,99c5ea,ffffff;363,CHE,Chelsea,144992,ffffff"),
}
TEAMS["CBB"] = TEAMS["CFB"]
TEAMS["MLS"] = TEAMS["UCL"] = TEAMS["EPL"]
PATH = {"football/nfl": "NFL", "basketball/nba": "NBA", "hockey/nhl": "NHL", "baseball/mlb": "MLB", "football/college-football": "CFB",
        "basketball/mens-college-basketball": "CBB", "soccer/eng.1": "EPL", "soccer/usa.1": "MLS", "soccer/uefa.champions": "UCL",
        "golf/pga": "PGA", "racing/nascar-premier": "NASCAR"}
RANK = {"127": 7, "194": 1, "2483": 2, "84": 3, "61": 5, "251": 12, "130": 18, "87": 9}


class World:
    """What is going on: tests change these while the ticker runs."""
    def __init__(self):
        self.quiet = False            # nothing live
        self.det = (17, 14, "in", "9:12 - 3rd")
        self.warn = False
        self.down = False             # ESPN not answering
        self.hits = {}
        self.release = None           # {path: bytes} for the update test
        self.yahoo_down = 0           # 1 = Yahoo's first address is not answering, 2 = neither is
        self.google_down = False      # Google News turning us away
        self.fox_down = False         # one outlet's own feeds turning us away
        self.market_open = True
        self.old = None               # a small board's /s page


W = World()


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(t))


def team(lg, i, full=True):
    t = TEAMS[lg][i]
    folder = "ncaa" if lg in ("CFB", "CBB") else "soccer" if lg in ("EPL", "MLS", "UCL") else lg.lower()
    d = {"id": t[0], "abbreviation": t[1], "shortDisplayName": t[2], "displayName": "The " + t[2], "logo": "https://a.espncdn.com/i/teamlogos/%s/500/%s.png" % (
        folder, t[0] if folder in ("ncaa", "soccer") else t[1].lower())}
    if full:
        d.update(color=t[3], alternateColor=t[4])
    return d


def ev(lg, n, a, h, sa, sh, state, detail, when, objscore=False, **sit):
    def side(i, s, ha):
        r = {"id": TEAMS[lg][i][0], "homeAway": ha, "team": team(lg, i, not objscore), "curatedRank": {"current": RANK.get(TEAMS[lg][i][0], 99) if lg in ("CFB", "CBB") else 99},
             "records": [{"type": "total", "summary": "%d-%d" % (11 - i % 6, 3 + i % 5)}]}
        if state != "pre":
            r["score"] = {"value": float(s), "displayValue": str(s)} if objscore else str(s)
        else:
            r["score"] = "0"
        if state == "post":
            r["winner"] = s > (sh if ha == "away" else sa)
        return r
    m = re.match(r"(\d+:\d\d)", detail)
    q = re.search(r"(\d)(st|nd|rd|th)", detail, re.I)
    st = {"displayClock": m.group(1) if m else "0:00", "period": int(q.group(1)) if q else 0, "type": {"state": state, "shortDetail": detail, "name": "STATUS_X", "completed": state == "post"}}
    c = {"id": str(n), "date": iso(when), "competitors": [side(h, sh, "home"), side(a, sa, "away")], "status": st,
         "broadcasts": [{"market": "home", "names": ["Local 9"]}, {"market": "national", "names": ["FOX"]}] if n % 3 else [{"market": "national", "names": ["NBA League Pass"]}]}
    if state == "pre":
        c["odds"] = [{"details": TEAMS[lg][h][1] + " -3.5", "overUnder": 44.5}]
    if sit:
        c["situation"] = sit
    return {"id": str(n), "date": iso(when), "name": 'He said "go" \u2019 \u00e9', "competitions": [c], "status": st}


def board(lg, day=""):
    now = time.time()
    if day:
        d = now - (3 * 86400 if lg in ("NFL", "CFB") else 86400)
        T_ = TEAMS[lg]
        return [ev(lg, 9000 + i, 2 * i, 2 * i + 1, 20 + 3 * i, 17 + 5 * (i % 3), "post", "Final" + ("/OT" if i == 2 else ""), d) for i in range(len(T_) // 2)]
    if lg == "PGA":
        names = "S. Scheffler;R. McIlroy;X. Schauffele;C. Morikawa;L. Aberg;V. Hovland;T. Fleetwood;P. Cantlay;J. Thomas;J. Spieth;S. Lowry;H. Matsuyama".split(";")
        return [{"id": "77", "name": "The Stand-in Championship", "shortName": "Stand-in Champ", "date": iso(now - 86400), "status": {"type": {"state": "in", "shortDetail": "Round 3"}},
                 "competitions": [{"status": {"type": {"state": "in", "shortDetail": "Round 3 - In Progress"}}, "competitors": [
                     {"id": str(i), "order": i + 1, "athlete": {"shortName": n, "displayName": n}, "score": ["-14", "-12", "-12", "-9", "-8", "-6", "-5", "-3", "-1", "E", "+1", "+2"][i],
                      "status": {"position": {"displayName": "T2" if i in (1, 2) else str(i + 1)}, "thru": 14}} for i, n in enumerate(names)]}]}]
    if lg == "NASCAR":
        return [{"id": "88", "name": "Stand-in 400", "shortName": "Stand-in 400", "date": iso(now - 86400), "status": {"type": {"state": "post", "shortDetail": "Final"}},
                 "competitions": [{"competitors": [{"id": str(i), "order": i + 1, "athlete": {"shortName": n}} for i, n in enumerate("K. Larson;C. Bell;W. Byron;R. Blaney;D. Hamlin;C. Elliott".split(";"))]}]}]
    q = W.quiet
    live = "post" if q else "in"
    D = lambda s: "Final" if q else s
    late = now + 4 * 3600
    if lg == "NFL":
        a, h, st, dt = W.det
        if q:
            st, dt = "post", "Final"
        out = [ev(lg, 401, 1, 0, h, a, st, dt, now - 6000, down=1, shortDownDistanceText="3rd & 7", possessionText="GB 34", possession="8", isRedZone=False,
                  lastPlay={"text": "(9:20) J.Goff pass short right to A.St. Brown to GB 34 for 12 yards (K.Nixon).", "probability": {"homeWinPercentage": .64}}),
               ev(lg, 402, 2, 3, 10, 13, live, D("0:22 - 2nd"), now - 5000, shortDownDistanceText="1st & Goal", possessionText="MIN 6", possession="3", isRedZone=True),
               ev(lg, 403, 4, 5, 24, 27, live, D("End of 3rd"), now - 7000), ev(lg, 404, 6, 7, 31, 28, "post", "Final/OT", now - 9000),
               ev(lg, 405, 8, 9, 0, 0, "pre", "x", late), ev(lg, 406, 10, 11, 7, 3, live, D("Halftime"), now - 4000), ev(lg, 407, 12, 13, 0, 0, "pre", "x", now + 86400 * 1.1)]
    elif lg == "NBA":
        out = [ev(lg, 501, 1, 0, 99, 102, live, D("4:12 - 4th"), now - 7000), ev(lg, 502, 2, 3, 55, 48, live, D("0:45.3 - 2nd"), now - 3000),
               ev(lg, 503, 4, 5, 118, 121, "post", "Final/2OT", now - 12000), ev(lg, 504, 6, 7, 0, 0, "pre", "x", late)]
    elif lg == "NHL":
        out = [ev(lg, 601, 1, 0, 2, 3, live, D("11:05 - 3rd"), now - 6000), ev(lg, 602, 2, 3, 0, 0, "pre", "x", late)]
    elif lg == "MLB":
        out = [ev(lg, 701, 1, 0, 4, 5, live, D("Bot 7th"), now - 8000, onFirst=True, onSecond=False, onThird=True, outs=1, balls=2, strikes=1,
                  lastPlay={"text": "Greene singled to right, Torres to third."})]
    elif lg in ("CFB", "CBB"):
        dt = "4:31 - 2nd Half" if lg == "CBB" else "6:40 - 4th"
        out = [ev(lg, 801 if lg == "CFB" else 851, 1, 0, 61, 70, live if lg == "CBB" else "pre", D(dt), now - 5000 if lg == "CBB" else now + 86400 * 5),
               ev(lg, 802 if lg == "CFB" else 852, 2, 9, 55, 58, live, D(dt), now - 5000), ev(lg, 803 if lg == "CFB" else 853, 4, 5, 0, 0, "pre", "x", late)]
        if lg == "CBB":                                                   # a big Saturday
            r = random.Random(4)
            for i in range(24):
                a, b = r.sample(range(10), 2)
                e = ev(lg, 900 + i, a, b, 40 + r.randrange(40), 40 + r.randrange(40), live, D("%d:%02d - 2nd Half" % (r.randrange(20), r.randrange(60))), now - 4000)
                for c in e["competitions"][0]["competitors"]:
                    c["curatedRank"]["current"] = 99
                    c["team"]["id"] = str(int(c["team"]["id"]) + 5000 + i)
                out.append(e)
    else:
        out = [ev(lg, 951, 0, 1, 2, 1, live, D("67'"), now - 4000), ev(lg, 952, 2, 3, 0, 0, "pre", "x", late)]
    return out


def summary(lg, gid):
    a, h = (team(lg, 1), team(lg, 0))
    L = lambda t, rows: {"team": t, "leaders": [{"name": n, "displayName": d, "leaders": [{"displayValue": v, "athlete": {"shortName": w, "displayName": w}}]} for n, d, w, v in rows]}
    foot = lg in ("NFL", "CFB")
    if foot:
        lead = [L(h, [("passingYards", "Passing Yards", "J. Goff", "21/28, 243 YDS, 2 TD"), ("rushingYards", "Rushing Yards", "J. Gibbs", "14 CAR, 88 YDS, 1 TD"), ("receivingYards", "Receiving Yards", "A. St. Brown", "8 REC, 101 YDS")]),
                L(a, [("passingYards", "Passing Yards", "J. Love", "17/29, 198 YDS, 1 INT"), ("rushingYards", "Rushing Yards", "J. Jacobs", "15 CAR, 61 YDS")])]
        st = [("totalYards", "331", "259"), ("netPassingYards", "243", "198"), ("rushingYards", "88", "61"), ("turnovers", "0", "1"), ("possessionTime", "24:10", "18:38")]
        sp = [("8", 1, "6:02", "Jahmyr Gibbs 4 Yd Run (Jake Bates Kick)", 0, 7), ("9", 2, "11:40", "Christian Watson 22 Yd pass from Jordan Love (Kick good)", 7, 7),
              ("8", 2, "0:41", "Jake Bates 48 Yd Field Goal", 7, 10), ("9", 3, "12:20", "Josh Jacobs 1 Yd Run (Kick good)", 14, 10), ("8", 3, "9:12", "Amon-Ra St. Brown 18 Yd pass from Jared Goff (Jake Bates Kick)", 14, 17)]
    else:
        lead = [L(h, [("points", "Points", "C. Cunningham", "31"), ("rebounds", "Rebounds", "J. Duren", "14")]), L(a, [("points", "Points", "J. Tatum", "28"), ("assists", "Assists", "D. White", "9")])]
        st = [("fieldGoalPct", "48", "44"), ("threePointFieldGoalPct", "38", "33"), ("totalRebounds", "41", "36"), ("assists", "24", "22")]
        sp = [("5", 1, "8:15", "Lucas Raymond (12) Wrist Shot", 0, 1), ("4", 2, "3:33", "Connor Bedard (18) Snap Shot", 1, 1)] if lg == "NHL" else []
    j = {"leaders": lead, "boxscore": {"teams": [{"homeAway": k, "team": t, "statistics": [{"name": n, "displayValue": v[i], "label": n} for n, *v in [(x[0], x[1], x[2]) for x in st]]}
                                                 for k, t, i in (("away", a, 1), ("home", h, 0))]},
         "winprobability": [{"homeWinPercentage": .5}, {"homeWinPercentage": .64}], "drives": {"current": {"plays": [{"text": "J.Goff up the middle for 3 yards."}]}}}
    rows = [{"team": {"id": t}, "period": {"number": p}, "clock": {"displayValue": c}, "text": x, "awayScore": a_, "homeScore": h_, "scoringPlay": True} for t, p, c, x, a_, h_ in sp]
    j["scoringPlays" if foot else "plays"] = rows
    return j


def standings(lg):
    ts = TEAMS[lg]
    n = 4
    names = {"NFL": ["NFC North", "NFC East", "AFC West", "NFC West"], "NBA": ["Central Division", "Atlantic Division", "Pacific Division"],
             "CFB": ["Big Ten Conference", "Southeastern Conference"], "CBB": ["Big Ten Conference", "Southeastern Conference"]}.get(lg, ["Atlantic Division", "Central Division", "East"])
    if lg in ("CFB", "CBB"):
        n = 9
    kids = []
    for k, nm in enumerate(names):
        es = []
        for i, t in enumerate(ts[k * n:k * n + n]):
            w, l_ = 12 - i, 2 + i
            es.append({"team": {"id": t[0], "abbreviation": t[1], "shortDisplayName": t[2]}, "stats": [
                {"name": "wins", "value": float(w)}, {"name": "losses", "value": float(l_)}, {"name": "ties", "value": 0.0}, {"name": "winPercent", "value": w / (w + l_)},
                {"name": "points", "value": 2.0 * w + 1}, {"name": "otLosses", "value": 1.0}, {"name": "streak", "value": 2.0, "displayValue": "W%d" % (3 - i) if i < 2 else "L%d" % i}]})
        if es:
            kids.append({"name": nm, "standings": {"entries": es}})
    return {"children": [{"name": "Conference", "children": kids}]}


def team_page(lg, tid):
    ts = TEAMS[lg]
    i = next((k for k, t in enumerate(ts) if t[0] == tid), 0)
    g = next((e for e in board(lg) if any(c["team"]["id"] == tid for c in e["competitions"][0]["competitors"])), None)
    if g:
        for c in g["competitions"][0]["competitors"]:
            if isinstance(c.get("score"), str):
                c["score"] = {"displayValue": c["score"], "value": float(c["score"])}
    return {"team": dict(team(lg, i), record={"items": [{"type": "total", "summary": "10-3", "stats": []}]},
                         standingSummary={"NFL": "1st in NFC North", "NBA": "1st in Central Division", "NHL": "3rd in Atlantic Division"}.get(lg, "2nd in Big Ten"), nextEvent=[g] if g else [])}


def schedule(lg, tid):
    n = len(TEAMS[lg])
    me = next((k for k, t in enumerate(TEAMS[lg]) if t[0] == tid), 0)
    out = []
    for i in range(16):
        o = (me + 1 + i) % n
        o = o if o != me else (o + 1) % n
        when = time.time() + (i - 11.6) * 7 * 86400 / (1 if lg in ("NFL", "CFB") else 3)
        past = when < time.time()
        s = (20 + i, 13 + (i % 3) * 7) if i > 8 else (10, 20)
        out.append(ev(lg, 3000 + i, *((o, me, s[1], s[0]) if i % 2 else (me, o, s[0], s[1])), "post" if past else "pre", "Final" if past else "x", when, objscore=True))
    return {"events": out}


WX = {"utc_offset_seconds": -18000, "timezone": "America/Detroit", "current": {"temperature_2m": 27.6, "apparent_temperature": 18.9, "weather_code": 73},
      "daily": {"time": ["2026-12-20", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"], "weather_code": [73, 3, 61, 0, 71], "temperature_2m_max": [30.6, 34.9, 41.2, 37.5, 29.4],
                "temperature_2m_min": [21.8, 25.1, 33.0, 19.6, 15.2], "sunrise": ["2026-12-20T08:04"], "sunset": ["2026-12-20T17:06"]},
      "hourly": {"time": ["2026-12-20T15:00", "2026-12-20T16:00"], "snowfall": [0, .2]}}
GEO = {"results": [{"name": "Somerset Center", "latitude": 42.04, "longitude": -84.38, "country_code": "US", "admin1": "Michigan"}, {"name": "Elsewhere", "latitude": 1, "longitude": 2, "country_code": "DE"}]}


def picture(folder, key):
    """A made-up team picture: a shape in the team's colours with its letters, soft edges and an empty border like ESPN's."""
    for lg, ts in TEAMS.items():
        f = "ncaa" if lg in ("CFB", "CBB") else "soccer" if lg in ("EPL", "MLS", "UCL") else lg.lower()
        for i, t in enumerate(ts):
            if f == folder and key == (t[0] if f in ("ncaa", "soccer") else t[1].lower()):
                im = Image.new("RGBA", (500, 500), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                c1, c2 = "#" + t[3], "#" + t[4]
                k = (i + len(lg)) % 4
                if k == 0:
                    d.ellipse((60, 60, 440, 440), fill=c2), d.ellipse((90, 90, 410, 410), fill=c1)
                elif k == 1:
                    d.polygon([(250, 40), (450, 110), (420, 330), (250, 460), (80, 330), (50, 110)], fill=c2), d.polygon([(250, 75), (418, 132), (390, 315), (250, 422), (110, 315), (82, 132)], fill=c1)
                elif k == 2:
                    d.rounded_rectangle((40, 110, 460, 390), 60, fill=c2), d.rounded_rectangle((65, 135, 435, 365), 45, fill=c1)
                else:
                    d.polygon([(250, 30), (470, 250), (250, 470), (30, 250)], fill=c2), d.polygon([(250, 75), (425, 250), (250, 425), (75, 250)], fill=c1)
                ft = ImageFont.truetype(FONT, 190 if len(t[1]) < 3 else 160)
                d.text((250, 250), t[1], font=ft, fill="white", anchor="mm", stroke_width=6, stroke_fill="#101010")
                b = io.BytesIO()
                im.save(b, "PNG")
                return b.getvalue()
    return None


STOCKS = {"^GSPC": (6123.45, 6072.10, "INDEX"), "^DJI": (44210.3, 44388.9, "INDEX"), "^IXIC": (21345.67, 21290.1, "INDEX"), "AAPL": (278.52, 276.2, "EQUITY"),
          "NVDA": (1023.4, 1061.9, "EQUITY"), "F": (11.02, 11.02, "EQUITY"), "BTC-USD": (104233.5, 101900.0, "CRYPTOCURRENCY")}
# Made-up headlines from made-up papers (nothing here is real news).
STORIES = {"top": ["City council approves new riverfront park after two-year debate - The Daily Example", "Scientists map a deep-sea canyon with robot submarines - Example Wire",
                   "Winter storm expected to bring a foot of snow to the Great Lakes - Stand-in News", "Local bakery sets a record with the world&apos;s largest cinnamon roll - The Sample Times"],
           "BUSINESS": ["Automaker announces a new battery plant in the Midwest - Example Wire", "Coffee prices ease after a strong harvest - The Sample Times"],
           "TECHNOLOGY": ["New phone folds into thirds and still fits in a pocket - Stand-in News", "Libraries lend out telescopes as stargazing takes off - The Daily Example"],
           "SPORTS": ["Rookie goalie stops 45 shots in a debut to remember - Example Wire"]}


def _rss(titles, cdata=False):
    items = "".join("<item><title>%s</title><link>https://example.com/x</link><pubDate>Mon, 21 Dec 2026 09:02:39 -0500</pubDate>%s</item>" % (
        "<![CDATA[%s]]>" % t if cdata else t, '<source url="https://example.com">%s</source>' % t.rsplit(" - ", 1)[1] if " - " in t and not cdata else "") for t in titles)
    return '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Stand-in feed</title>%s</channel></rss>' % items


FEEDS = {"news.google.com": lambda p: _rss(STORIES[p.rsplit("/", 1)[-1]] if p.rsplit("/", 1)[-1] in STORIES else STORIES["top"]),
         "feeds.npr.org": lambda p: _rss(["Stand-in headline number one for the fallback test", "Stand-in headline number two &amp; a little more"]),
         "feeds.bbci.co.uk": lambda p: _rss(["Stand-in headline from the third feed in line", "Another stand-in headline from the third feed"], True),
         "www.espn.com": lambda p: _rss(["Stand-in sports headline from the sports feed"], True),
         # one outlet's own feeds: its headlines carry no paper's name, and come wrapped the way that outlet wraps them
         "moxie.foxnews.com": lambda p: _rss([t.rsplit(" - ", 1)[0] for t in STORIES[{"sports.xml": "SPORTS", "tech.xml": "TECHNOLOGY"}.get(p.rsplit("/", 1)[-1], "top")]], True),
         "moxie.foxbusiness.com": lambda p: _rss([t.rsplit(" - ", 1)[0] for t in STORIES["BUSINESS"]], True)}


def answer(host, path):
    """(status, bytes, type)"""
    p, _, q = path.partition("?")
    J = lambda o: (200, json.dumps(o).encode(), "application/json")
    if W.down:
        return 503, b"", "text/plain"
    if host in ("site.api.espn.com", "site.web.api.espn.com"):
        m = re.match(r"^/apis/(site/)?v2/sports/([a-z-]+/[a-z0-9.-]+)/(.*)$", p)
        if not m:
            return 404, b"", "text/plain"
        lg, rest = PATH.get(m[2]), m[3]
        if rest == "scoreboard":
            d = re.search(r"dates=(\d+)", q)
            return J({"events": board(lg, d[1] if d else "")})
        if rest == "summary":
            return J(summary(lg, q))
        if rest == "standings":
            return J(standings(lg))
        if rest == "rankings":
            return J({"rankings": [{"name": "AP Top 25", "ranks": [{"current": i + 1, "previous": [2, 1, 3, 7, 4, 6, 9, 5, 0, 10][i], "recordSummary": "%d-%d" % (12 - i // 2, i // 2),
                                                                    "team": {"id": t[0], "abbreviation": t[1], "nickname": t[2]}} for i, t in enumerate(TEAMS[lg])]}]})
        if rest == "news":
            return J({"articles": [{"headline": "Lions clinch the NFC North with a comeback win over Green Bay", "published": iso(time.time() - 3600)}, {"headline": "Injury report: two starters back at practice", "published": iso(time.time() - 7200)}]})
        if rest == "teams":
            return J({"sports": [{"leagues": [{"teams": [{"team": team(lg, i)} for i in range(len(TEAMS[lg]))]}]}]})
        m = re.match(r"^teams/(\d+)(/schedule)?$", rest)
        if m:
            return J(schedule(lg, m[1]) if m[2] else team_page(lg, m[1]))
    if host == "a.espncdn.com":
        m = re.match(r"^/i/teamlogos/(\w+)/500-dark/([\w]+)\.png$", p)
        b = picture(m[1], m[2]) if m else None
        return (200, b, "image/png") if b else (404, b"", "text/plain")
    if host == "api.open-meteo.com":
        return J(WX)
    if host == "geocoding-api.open-meteo.com":
        name = urllib.parse.parse_qs(q).get("name", [""])[0]
        if name.lower().startswith("zzz"):                     # a town nobody has heard of: the real service leaves "results" out
            return J({"generationtime_ms": 0.2})
        if name.lower() == "chicago":
            return J({"results": [{"name": "Chicago", "latitude": 41.85, "longitude": -87.65, "country_code": "US", "admin1": "Illinois"}]})
        return J(GEO)
    if host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        if W.yahoo_down >= (1 if host.startswith("query1") else 2):
            return 429, b"Too Many Requests", "text/plain"
        sym = urllib.parse.unquote(p.rsplit("/", 1)[-1])
        if sym not in STOCKS:
            return 404, json.dumps({"chart": {"result": None, "error": {"code": "Not Found", "description": "No data found, symbol may be delisted"}}}).encode(), "application/json"
        price, prev, kind = STOCKS[sym]
        now = time.time()
        a, b = (now - 3600, now + 3600) if W.market_open else (now - 30000, now - 9000)
        return J({"chart": {"result": [{"meta": {"symbol": sym, "currency": "USD", "instrumentType": kind, "regularMarketPrice": price, "chartPreviousClose": prev,
                                                 "regularMarketTime": int(now - 40 if W.market_open else b), "currentTradingPeriod": {"regular": {"start": int(a), "end": int(b)}}},
                                        "timestamp": [int(now)], "indicators": {"quote": [{"close": [price]}]}}], "error": None}})
    if host in FEEDS:
        if host == "news.google.com" and W.google_down:
            return 503, b"", "text/plain"
        if host.startswith("moxie.fox") and W.fox_down:
            return 503, b"", "text/plain"
        return 200, FEEDS[host](p).encode(), "text/xml"
    if host == "api.weather.gov":
        return J({"features": [{"properties": {"event": "Winter Storm Warning", "severity": "Severe", "ends": "2026-12-20T19:00:00-05:00"}}] if W.warn else []})
    if host == "raw.githubusercontent.com" and W.release:
        k = p.split("/", 3)[-1]
        if k in W.release:
            return 200, W.release[k], "text/plain"
    return 404, b"", "text/plain"


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        host = self.headers.get("X-Host", "")
        W.hits[host + self.path.split("?")[0]] = W.hits.get(host + self.path.split("?")[0], 0) + 1
        code, body, ct = answer(host, self.path)
        self.send_response(code)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start(port=0):
    s = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_address[1]


if __name__ == "__main__":
    print("stand-in ESPN on port", start(int(sys.argv[1]) if len(sys.argv) > 1 else 8766), flush=True)
    while True:
        time.sleep(3600)
