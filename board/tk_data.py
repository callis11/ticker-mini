# Ticker Mini - where the scores, weather and trivia come from.
#
# Scores: ESPN's public score pages (the same ones the bar ticker uses).
# Weather: Open-Meteo (free, no account).  Trivia: trivia.txt on the board.
import asyncio
import json
import time
import random
from array import array

import tk_net
from tk_json import Walker

ESPN = "site.api.espn.com"
BASE = "/apis/site/v2/sports/"
LEAGUES = {"NFL": "football/nfl", "NBA": "basketball/nba", "NHL": "hockey/nhl", "MLB": "baseball/mlb",
           "CFB": "football/college-football", "CBB": "basketball/mens-college-basketball"}
LEAGUE_ORDER = ("NFL", "NBA", "NHL", "MLB", "CFB", "CBB")
LOGO_DIR = {"NFL": "nfl", "NBA": "nba", "NHL": "nhl", "MLB": "mlb", "CFB": "ncaa", "CBB": "ncaa"}
DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")

TLS = False         # ESPN and the weather service answer on a plain connection, which needs almost no memory;
                    # a secure one needs a big piece the board often cannot spare.  main.py switches after 3 failures.


class Side:
    # Values every team starts with live here on the class, not on each team: a busy night holds over a hundred
    # teams in the board's small memory, and each team only stores what ESPN actually gave it.
    id = ""
    abbr = ""
    name = ""
    score = ""
    color = ""
    alt = ""
    rec = ""
    rank = 99
    home = False
    logo = ""               # where ESPN keeps this team's picture, when it is not the usual place


class Game:
    id = ""
    date = ""
    when = 0                # start time, seconds (UTC), 0 if unknown
    state = "pre"           # pre / in / post
    detail = ""
    a = None                # away side
    h = None                # home side
    mine = False
    play = ""               # the play that just happened ("K.Williams up the middle for 5 yards")
    down = ""               # "2nd & 5"
    spot = ""               # "SF 42"
    rz = False              # inside the red zone
    poss = ""               # team id with the ball
    odds = ""               # betting line from ESPN, e.g. "DET -3.5" (upcoming games only)
    ou = ""                 # over/under, e.g. "47.5"
    tv = ""                 # channel, e.g. "FOX"
    tvn = False

    def __init__(self, lg):
        self.lg = lg

    def side(self, tid):
        if self.a and self.a.id == tid:
            return self.a
        if self.h and self.h.id == tid:
            return self.h
        return None


def late_close(lg, detail, margin):
    """Is a game being played in its last minutes and within one score?  detail is ESPN's short line for it
    ("4:32 - 4th", "45.3 - 4th", "3:21 - 2nd Half", "End of 3rd", "Halftime", "0:45 - OT", "Bot 9th")."""
    d = detail.upper()
    clock, sep, per = d.partition(" - ")
    if not sep:
        per, clock = clock, ""
    n = 0
    for ch in per:                                   # the first number in "4TH", "2ND HALF", "BOT 10TH"
        if "0" <= ch <= "9":
            n = n * 10 + ord(ch) - 48
        elif n:
            break
    if lg == "MLB":
        return n >= 8 and margin <= 1
    secs = None
    try:
        if ":" in clock:
            m, _, sc = clock.partition(":")
            secs = int(m) * 60 + int(float(sc))
        elif clock:
            secs = int(float(clock))                 # under a minute ESPN shows "45.3"
    except ValueError:
        secs = None
    over = "OT" in per or "SO" in per.split()        # overtime (or a shootout): late whatever the clock says
    last, left, by = {"NFL": (4, 300, 8), "CFB": (4, 300, 8), "NBA": (4, 180, 5), "CBB": (2, 180, 5),
                      "NHL": (3, 300, 1)}.get(lg, (99, 0, 0))
    if margin > by:
        return False
    return over or n > last or (n == last and secs is not None and secs <= left)


class _Sink:
    """Collects games out of a score page as the reader walks through it."""

    def __init__(self, lg, out, limit=20, now=0, mine=()):
        self.lg = lg
        self.out = out
        self.limit = limit
        self.now = now          # the time, for leaving out games too far off to be shown (0 = keep them all)
        self.mine = mine        # ids of "my" teams in this league: only their games keep the last play
        self.g = None
        self.s = None
        self.ncomp = 0
        self.me = {}
        self.bm = ""            # the broadcast being read: its market and channel
        self.bn = ""

    def enter(self, t):
        if t == "B":
            self.bm = self.bn = ""
        elif t == "E":
            self.g = Game(self.lg)
            self.ncomp = 0
        elif t == "M":
            self.ncomp += 1
        elif t == "C":
            self.s = Side() if (self.g is not None and self.ncomp == 1) else None

    def leave(self, t):
        g = self.g
        if t == "B":
            # a national channel (FOX, ESPN) beats a local one; otherwise the first one listed
            if g is not None and self.bn and (not g.tv or ("nation" in self.bm and not g.tvn)):
                g.tv = self.bn[:24]
                g.tvn = "nation" in self.bm
            return
        if t == "C":
            s = self.s
            if s is not None and g is not None:
                if s.home:
                    g.h = s
                else:
                    g.a = s
            self.s = None
        elif t == "E":
            if g is not None and g.a is not None and g.h is not None:
                g.when = parse_iso(g.date)
                if g.date:
                    del g.date                      # not needed again: every game kept costs memory
                if g.play and g.a.id not in self.mine and g.h.id not in self.mine:
                    del g.play
                self.keep(g)
            self.g = None

    def keep(self, g):
        # A league's page lists the whole week. Games more than 30 hours away, or over for more than 30, are
        # never shown from here ("my" teams' games come from their own pages), so they are not kept:
        # each game held takes about 1.5 KB of the board's small memory.
        if self.now > 1700000000 and g.when and g.state != "in":
            d = g.when - self.now
            if (g.state == "pre" and d > 108000) or (g.state == "post" and d < -108000):
                return
        if getattr(self, "only_final", False) and g.state != "post":
            return
        if len(self.out) < self.limit:
            self.out.append(g)

    def val(self, t, v):
        if t == "bm":
            self.bm = v.lower()
            return
        if t == "bn":
            if not self.bn:
                self.bn = v
            return
        if t[0] == "m":                       # facts about "my" team on a team page
            if t not in self.me:
                self.me[t] = v
            return
        g = self.g
        if g is None:
            return
        s = self.s
        if t == "state":
            g.state = "in" if v == "in" else "post" if v == "post" else "pre"
        elif t == "play":
            g.play = " ".join(v.split())[:240]
        elif t == "down":
            g.down = v
        elif t == "spot":
            g.spot = v
        elif t == "rz":
            g.rz = v == "true"
        elif t == "poss":
            g.poss = v
        elif t == "detail":
            g.detail = v
        elif t == "odds":
            if not g.odds:
                g.odds = v[:12]
        elif t == "ou":
            if not g.ou:
                try:
                    f = float(v)
                    g.ou = ("%d" % f) if f == int(f) else ("%.1f" % f)
                except ValueError:
                    pass
        elif t == "id":
            if s is None and not g.id:
                g.id = v
        elif t == "date":
            if not g.date:
                g.date = v
        elif s is not None:
            if t == "home":
                s.home = (v == "home")
            elif t == "score":
                s.score = v
            elif t == "tid":
                s.id = v
            elif t == "abbr":
                s.abbr = v
            elif t == "name":
                pass                                 # (not shown anywhere: not kept)
            elif t == "color":
                s.color = v
            elif t == "alt":
                s.alt = v
            elif t == "logo":
                i = v.find("/i/teamlogos/")
                # only worth keeping when it is not where the logo fetch looks anyway (.../<team>.png)
                if i >= 0 and not v.endswith("/%s.png" % (s.id if LOGO_DIR.get(self.lg) == "ncaa" else s.abbr.lower())):
                    s.logo = v[i + 13:]
            elif t == "rec":
                if not s.rec:
                    s.rec = v
            elif t == "rank":
                try:
                    s.rank = int(v)
                except ValueError:
                    pass


def _paths(ev):
    """The handful of places in ESPN's page that matter. ev is where the list of games sits."""
    cm = ev + "/competitions"
    cp = cm + "/competitors"
    ty = {"state": "state", "shortDetail": "detail"}
    branch = {"", ev, ev + "/status", ev + "/status/type", cm, cm + "/status", cm + "/status/type",
              cp, cp + "/team", cp + "/records", cp + "/record", cp + "/curatedRank", cp + "/score",
              cm + "/situation", cm + "/situation/lastPlay", cm + "/odds",
              cm + "/broadcasts", cm + "/broadcasts/names", cm + "/broadcasts/market", cm + "/broadcasts/media"}
    leaf = {ev: {"id": "id", "date": "date"},
            ev + "/status/type": ty, cm + "/status/type": ty,
            cp: {"homeAway": "home", "score": "score"},
            cp + "/score": {"displayValue": "score"},
            cp + "/team": {"id": "tid", "abbreviation": "abbr", "shortDisplayName": "name",
                           "color": "color", "alternateColor": "alt", "logo": "logo"},
            cp + "/records": {"summary": "rec"},
            cp + "/record": {"summary": "rec", "displayValue": "rec"},
            cp + "/curatedRank": {"current": "rank"},
            cm + "/situation": {"shortDownDistanceText": "down", "possessionText": "spot", "isRedZone": "rz",
                                "possession": "poss"},
            cm + "/situation/lastPlay": {"text": "play"},
            cm + "/odds": {"details": "odds", "overUnder": "ou"},
            cm + "/broadcasts": {"market": "bm"},              # score page: {"market": "national", "names": [...]}
            cm + "/broadcasts/names": {"names": "bn"},
            cm + "/broadcasts/market": {"type": "bm"},         # team page: {"market": {"type": "National"},
            cm + "/broadcasts/media": {"shortName": "bn"}}     #             "media": {"shortName": "FOX"}}
    mark = {ev: "E", cm: "M", cp: "C", cm + "/broadcasts": "B"}
    return branch, leaf, mark


_B = _paths("/events")
_T = _paths("/team/nextEvent")
_T[0].update(("/team", "/team/record", "/team/record/items"))
_T[1]["/team"] = {"id": "mid", "abbreviation": "mabbr", "color": "mcolor", "alternateColor": "malt",
                  "shortDisplayName": "mname", "standingSummary": "mstand"}
_T[1]["/team/record/items"] = {"summary": "mrec"}


async def fetch_board(lg, mine=(), day=None):
    """The games on a league's score page that could be shown. Returns a list of Game, or None if it could not
    be read. mine = ids of "my" teams in this league. day = "YYYYMMDD" for one past day's finished games."""
    out = []
    if day:
        sink = _Sink(lg, out, 16, 0, mine)
        sink.only_final = True
    else:
        sink = _Sink(lg, out, 12 if LOGO_DIR[lg] == "ncaa" else 16, time.time(), mine)
    w = Walker(_B[0], _B[1], _B[2], sink)
    st = await tk_net.get(ESPN, BASE + LEAGUES[lg] + "/scoreboard" + ("?dates=" + day if day else ""), w.feed, TLS)
    return out if st == 200 else None


async def fetch_team(lg, tid):
    """One team's current or next game (works for any team, ranked or not).
    Returns (game or None, facts about the team) or None if it could not be read."""
    out = []
    sink = _Sink(lg, out, 1, 0, (tid,))
    w = Walker(_T[0], _T[1], _T[2], sink)
    st = await tk_net.get(ESPN, BASE + LEAGUES[lg] + "/teams/" + tid, w.feed, TLS)
    if st != 200:
        return None
    me = sink.me
    g = out[0] if out else None
    if g is not None:
        s = g.side(me.get("mid", tid))
        if s is not None:
            s.color = me.get("mcolor", "")
            s.alt = me.get("malt", "")
            if not s.rec:
                s.rec = me.get("mrec", "")
    return g, me


class _LastSink(_Sink):
    """Reads a team's whole season and keeps only its most recent finished game."""

    def keep(self, g):
        if g.state == "post" and (not self.out or g.when >= self.out[0].when):
            self.out[:] = [g]


async def fetch_last(lg, tid):
    """A team's last finished game (last night's, or last week's). Game, False if none yet, None if not read."""
    out = []
    w = Walker(_B[0], _B[1], _B[2], _LastSink(lg, out, 1))
    st = await tk_net.get(ESPN, BASE + LEAGUES[lg] + "/teams/" + tid + "/schedule", w.feed, TLS, timeout=120)
    if st != 200:
        return None
    return out[0] if out else False


class _TeamSink:
    def __init__(self, f):
        self.f = f
        self.t = None
        self.n = 0

    def enter(self, t):
        self.t = {}

    def leave(self, t):
        d = self.t
        if d and d.get("id") and d.get("abbr"):
            self.f.write("%s|%s|%s|%s|%s|%s\n" % (d["id"], d["abbr"], d.get("color", ""), d.get("alt", ""),
                                                 d.get("short", d["abbr"]).replace("|", " "),
                                                 d.get("name", d["abbr"]).replace("|", " ")))
            self.n += 1
        self.t = None

    def val(self, t, v):
        if self.t is not None:
            self.t[t] = v


async def fetch_team_list(lg, path):
    """Download a league's list of teams into a small file on the board (done once per league).
    Each line: id|abbreviation|colour|second colour|short name|full name. Returns how many teams."""
    tp = "/sports/leagues/teams/team"
    branch = {"", "/sports", "/sports/leagues", "/sports/leagues/teams", tp}
    leaf = {tp: {"id": "id", "abbreviation": "abbr", "color": "color", "alternateColor": "alt",
                 "shortDisplayName": "short", "displayName": "name"}}
    tmp = path + ".part"
    n = 0
    with open(tmp, "w") as f:
        sink = _TeamSink(f)
        w = Walker(branch, leaf, {tp: "T"}, sink)
        st = await tk_net.get(ESPN, BASE + LEAGUES[lg] + "/teams?limit=1000", w.feed, TLS, timeout=180)
        n = sink.n
    import os
    if st == 200 and n:
        try:
            os.remove(path)
        except OSError:
            pass
        os.rename(tmp, path)
        return n
    try:
        os.remove(tmp)
    except OSError:
        pass
    return 0


# ---------------------------------------------------------------- time helpers
def parse_iso(s):
    """'2026-09-11T00:35Z' -> seconds on the board's clock (UTC). 0 if it cannot be read."""
    try:
        return time.mktime((int(s[0:4]), int(s[5:7]), int(s[8:10]), int(s[11:13]), int(s[14:16]), 0, 0, 0))
    except Exception:
        return 0


def clock_text(t):
    h = t[3] % 12 or 12
    return "%d:%02d %s" % (h, t[4], "AM" if t[3] < 12 else "PM")


def when_text(when, off, now):
    """Start time of a game in local time: '7:15 PM' today, 'SUN 1:00 PM' on another day."""
    if not when:
        return ""
    t = time.gmtime(when + off)
    n = time.gmtime(now + off)
    txt = clock_text(t)
    if t[0:3] == n[0:3]:
        return txt
    return DAYS[t[6]] + " " + txt


# ---------------------------------------------------------------- colours
def rgb(hexs, default=(200, 200, 200)):
    try:
        v = int(hexs, 16)
        return (v >> 16) & 255, (v >> 8) & 255, v & 255
    except Exception:
        return default


def team_rgb(color, alt):
    """A team's colour, made bright enough to read on a black screen. Dark colours (navy, forest
    green) are turned up rather than swapped; only a black or grey main colour falls back to the second."""
    for h in (color, alt):
        if not h:
            continue
        c = rgb(h)
        m = max(c)
        if m >= 230:
            return c
        if m >= 40 and (m - min(c)) >= 30:       # a real colour (not grey): lift it to full strength, same hue,
            k = 230 / m                           # so it still reads once the panel is dimmed for the room
            return int(c[0] * k), int(c[1] * k), int(c[2] * k)
        if m >= 110:
            return c
    return (200, 200, 200)


# ---------------------------------------------------------------- weather
WX = {0: "CLEAR", 1: "MOSTLY CLEAR", 2: "PARTLY CLOUDY", 3: "CLOUDY", 45: "FOG", 48: "FOG",
      51: "DRIZZLE", 53: "DRIZZLE", 55: "DRIZZLE", 56: "ICY DRIZZLE", 57: "ICY DRIZZLE",
      61: "LIGHT RAIN", 63: "RAIN", 65: "HEAVY RAIN", 66: "FREEZING RAIN", 67: "FREEZING RAIN",
      71: "LIGHT SNOW", 73: "SNOW", 75: "HEAVY SNOW", 77: "SNOW", 80: "SHOWERS", 81: "SHOWERS",
      82: "HEAVY SHOWERS", 85: "SNOW SHOWERS", 86: "SNOW SHOWERS", 95: "STORMS", 96: "STORMS", 99: "STORMS"}


def wx_kind(code):
    if code in (0, 1):
        return "sun"
    if code == 2:
        return "part"
    if code in (3, 45, 48):
        return "cloud"
    if code in (71, 73, 75, 77, 85, 86, 56, 57, 66, 67):
        return "snow"
    if code >= 95:
        return "storm"
    return "rain"


def _q(s):
    out = ""
    for x in s.strip().encode():
        if 48 <= x <= 57 or 65 <= x <= 90 or 97 <= x <= 122:
            out += chr(x)
        else:
            out += "%%%02X" % x
    return out


async def locate(place):
    """ZIP code or 'Town, State' -> {'lat','lon','title'} or None."""
    name, _, hint = place.partition(",")
    hint = hint.strip().lower()
    path = "/v1/search?name=" + _q(name) + "&count=5&language=en&format=json"
    b = await tk_net.get_small("geocoding-api.open-meteo.com", path, TLS)
    if not b:                                  # looked up once per town: worth trying the other kind of connection
        b = await tk_net.get_small("geocoding-api.open-meteo.com", path, not TLS)
    if not b:
        return None
    try:
        res = json.loads(b).get("results") or []
    except ValueError:
        return None
    best = None
    bs = -1
    for r in res:
        reg = (str(r.get("admin1", "")) + " " + str(r.get("country_code", ""))).lower()
        sc = (2 if hint and hint in reg else 0) + (1 if r.get("country_code") == "US" else 0)
        if sc > bs:
            best = r
            bs = sc
    if best is None:
        return None
    return {"lat": best["latitude"], "lon": best["longitude"], "title": str(best.get("name", place))}


async def fetch_weather(lat, lon):
    path = ("/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,apparent_temperature,weather_code"
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset&temperature_unit=fahrenheit"
            "&hourly=snowfall&forecast_hours=24&timezone=auto&forecast_days=5" % (lat, lon))
    b = await tk_net.get_small("api.open-meteo.com", path, TLS)
    if not b:
        return None
    try:
        j = json.loads(b)
        c = j["current"]
        d = j["daily"]
        days = []
        for i in range(len(d["time"])):
            s = d["time"][i]
            wd = time.gmtime(time.mktime((int(s[0:4]), int(s[5:7]), int(s[8:10]), 12, 0, 0, 0, 0)))[6]
            days.append((DAYS[wd], d["weather_code"][i], round(d["temperature_2m_max"][i]),
                         round(d["temperature_2m_min"][i])))
        sun = []
        for k in ("sunrise", "sunset"):                       # today's, local time: "2026-12-18T07:58"
            v = (d.get(k) or [""])[0]
            sun.append(_hm(v[11:16]) if len(v) >= 16 else "")
        snow = None                                          # the first of the next 24 hours with snow in it
        hr = j.get("hourly") or {}
        for i, v in enumerate(hr.get("snowfall") or ()):
            if v and v > 0:
                snow = "NOW" if i == 0 else _hm(hr["time"][i][11:16], False)
                break
        return {"temp": round(c["temperature_2m"]), "feels": round(c["apparent_temperature"]),
                "code": c["weather_code"], "days": days, "off": int(j.get("utc_offset_seconds", 0)),
                "sun": sun, "snow": snow}
    except (ValueError, KeyError, TypeError, IndexError) as e:
        print("weather unreadable", repr(e))
        return None


def _hm(s, mins=True):
    """'17:05' -> '5:05 PM' ('5 PM' without minutes)."""
    try:
        h = int(s[0:2])
        m = int(s[3:5])
    except ValueError:
        return ""
    t = ("%d:%02d" % (h % 12 or 12, m)) if mins else "%d" % (h % 12 or 12)
    return t + (" AM" if h < 12 else " PM")


class _WarnSink:
    def __init__(self, out):
        self.out = out
        self.p = None

    def enter(self, t):
        self.p = {}

    def leave(self, t):
        p = self.p
        if p and p.get("ev"):
            sev = p.get("sev", "")
            ev = p["ev"]
            # warnings, and anything the weather service itself rates severe or extreme
            if ev.endswith("Warning") or sev in ("Severe", "Extreme"):
                end = p.get("end") or p.get("exp") or ""
                x = (ev.upper()[:40], _hm(end[11:16]) if len(end) >= 16 else "")
                if x not in self.out and len(self.out) < 3:
                    self.out.append(x)
        self.p = None

    def val(self, t, v):
        if self.p is not None and v != "null":
            self.p[t] = v


async def fetch_warnings(lat, lon):
    """Active National Weather Service warnings for a spot: [(event, until), ...], [] if none,
    None if it could not be read (outside the US the service has nothing)."""
    out = []
    w = Walker({"", "/features", "/features/properties"},
               {"/features/properties": {"event": "ev", "severity": "sev", "ends": "end", "expires": "exp"}},
               {"/features/properties": "P"}, _WarnSink(out))
    st = await tk_net.get("api.weather.gov", "/alerts/active?point=%.4f,%.4f" % (float(lat), float(lon)),
                          w.feed, True, timeout=30)      # this service only answers on a secure connection
    return out if st == 200 else None


# ---------------------------------------------------------------- this day in Detroit sports history
def history_today(month, day, path="history.txt"):
    """[(year, what happened), ...] for this date from history.txt (MM-DD|year|text lines)."""
    key = "%02d-%02d|" % (month, day)
    out = []
    try:
        with open(path) as f:
            for line in f:
                if line.startswith(key):
                    p = line.strip().split("|")
                    if len(p) == 3:
                        out.append((p[1], p[2]))
    except OSError:
        pass
    return out


# ---------------------------------------------------------------- trivia
class Trivia:
    """trivia.txt holds one question per line:  CATEGORY|question|answer"""

    def __init__(self, path="trivia.txt"):
        self.path = path
        self.offs = array("H")
        self.cat_of = bytearray()
        self.cats = []
        self.bag = []
        try:
            with open(path, "rb") as f:
                pos = 0
                while True:
                    line = f.readline()
                    if not line:
                        break
                    bar = line.find(b"|")
                    if bar > 0 and pos < 65536:
                        c = str(line[:bar], "utf-8")
                        if c not in self.cats:
                            self.cats.append(c)
                        self.offs.append(pos)
                        self.cat_of.append(self.cats.index(c))
                    pos += len(line)
        except OSError:
            print("no trivia file")

    def pick(self, off=()):
        """A random question not in the switched-off categories: (category, question, answer) or None."""
        if not self.bag:
            skip = [i for i, c in enumerate(self.cats) if c in off]
            self.bag = [i for i in range(len(self.offs)) if self.cat_of[i] not in skip]
            if not self.bag:
                return None
        i = self.bag.pop(random.randrange(len(self.bag)))
        with open(self.path, "rb") as f:
            f.seek(self.offs[i])
            parts = str(f.readline(), "utf-8").strip().split("|")
        if len(parts) < 3:
            return None
        return parts[0], parts[1], parts[2]
