"""ScoreBoxTicker (Raspberry Pi) - where the scores, weather and trivia come from.

Scores: ESPN's public pages (the same ones the bar ticker uses).  Weather: Open-Meteo.  Warnings: weather.gov.
Everything here is plain functions that take simple values and give back simple objects: the program runs them in a
helper process, so unpacking a big page never makes the scrolling line stutter.

ESPN does not document these pages.  Every reader below steps over anything missing instead of failing.
"""
import gzip
import html
import io
import json
import os
import random
import re
import time
import calendar
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime

HOSTS = ["site.api.espn.com", "site.web.api.espn.com"]      # the second one answers when the first turns us away
SITE = "/apis/site/v2/sports/"
STAND = "/apis/v2/sports/"
#          key: (ESPN path, logo folder, words on the phone page, extra for "every game")
LEAGUES = {
    "NFL": ("football/nfl", "nfl", "NFL", ""),
    "NBA": ("basketball/nba", "nba", "NBA", ""),
    "NHL": ("hockey/nhl", "nhl", "NHL", ""),
    "MLB": ("baseball/mlb", "mlb", "MLB", ""),
    "CFB": ("football/college-football", "ncaa", "College football", "groups=80&limit=500"),
    "CBB": ("basketball/mens-college-basketball", "ncaa", "College basketball", "groups=50&limit=500"),
    "EPL": ("soccer/eng.1", "soccer", "Premier League soccer", ""),
    "MLS": ("soccer/usa.1", "soccer", "MLS soccer", ""),
    "UCL": ("soccer/uefa.champions", "soccer", "Champions League soccer", ""),
    "PGA": ("golf/pga", "", "PGA golf", ""),
    "NASCAR": ("racing/nascar-premier", "", "NASCAR", ""),
}
LEAGUE_ORDER = tuple(LEAGUES)
FIELD = ("PGA", "NASCAR")                 # a whole field of players instead of two teams
SOCCER = ("EPL", "MLS", "UCL")
TEAM_LEAGUES = tuple(k for k in LEAGUES if k not in FIELD)
DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")

# Tests point this at a stand-in server: SBT_FAKE=127.0.0.1:8766
FAKE = os.environ.get("SBT_FAKE", "")
UA = "ScoreBoxTicker-Pi"


class NetError(Exception):
    pass


def get(host, path, timeout=20, headers=None, cap=24_000_000):
    """The page as bytes.  Raises NetError("404 ...") and the like."""
    url = ("http://%s%s" % (FAKE, path)) if FAKE else "https://%s%s" % (host, path)
    h = {"User-Agent": UA, "Accept-Encoding": "gzip"}
    if FAKE:
        h["X-Host"] = host
    h.update(headers or {})
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
            data = r.read(cap)
            if r.headers.get("Content-Encoding") == "gzip":
                data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(cap * 4)
            return data
    except urllib.error.HTTPError as e:
        raise NetError("%d from %s" % (e.code, host)) from None
    except Exception as e:
        raise NetError("%s: %s" % (host, str(e)[:80] or type(e).__name__)) from None


_host = 0


def espn(path):
    """An ESPN page as JSON, trying ESPN's other address if the first one refuses."""
    global _host
    err = None
    for i in range(len(HOSTS)):
        k = (_host + i) % len(HOSTS)
        try:
            j = json.loads(get(HOSTS[k], path))
            _host = k
            return j
        except NetError as e:
            err = e
            if str(e).startswith("404"):
                break
        except ValueError:
            err = NetError("unreadable page from " + HOSTS[k])
    raise err


def server_date():
    """The time according to ESPN's web server (used only if the Pi cannot set its own clock)."""
    try:
        r = urllib.request.urlopen("http://%s/" % (FAKE or HOSTS[0]), timeout=10)
        d = r.headers.get("Date")
    except urllib.error.HTTPError as e:
        d = e.headers.get("Date")
    except Exception:
        return 0
    try:
        return parsedate_to_datetime(d).timestamp()
    except Exception:
        return 0


# ---------------------------------------------------------------- games
class Side:
    __slots__ = ("id", "abbr", "name", "score", "color", "alt", "rec", "rank", "home", "logo", "won")

    def __init__(self, id="", abbr="", name="", score="", color="", alt="", rec="", rank=99, home=False, logo="", won=None):
        self.id, self.abbr, self.name, self.score, self.color, self.alt = id, abbr, name, score, color, alt
        self.rec, self.rank, self.home, self.logo, self.won = rec, rank, home, logo, won

    def __getstate__(self):
        return [getattr(self, k) for k in self.__slots__]

    def __setstate__(self, v):
        for k, x in zip(self.__slots__, v):
            setattr(self, k, x)

    @property
    def n(self):
        try:
            return int(self.score)
        except ValueError:
            return 0


class Game:
    F = (("lg", ""), ("id", ""), ("when", 0), ("state", "pre"), ("detail", ""), ("a", None), ("h", None), ("play", ""),
         ("down", ""), ("spot", ""), ("rz", False), ("poss", ""), ("odds", ""), ("ou", ""), ("tv", ""), ("wp", None),
         ("bases", None), ("outs", None), ("count", ""), ("note", ""), ("period", 0), ("secs", None), ("tbd", False),
         ("off", ""), ("leaders", ()))
    __slots__ = tuple(k for k, _ in F)

    def __init__(self, **kw):
        for k, v in self.F:
            setattr(self, k, kw.get(k, v))

    def __getstate__(self):
        return [getattr(self, k) for k in self.__slots__]

    def __setstate__(self, v):
        for k, x in zip(self.__slots__, v):
            setattr(self, k, x)

    def side(self, tid):
        if self.a and self.a.id == tid:
            return self.a
        if self.h and self.h.id == tid:
            return self.h
        return None

    def other(self, s):
        return self.h if s is self.a else self.a


class Field:
    """A golf tournament or a race: one name, many players.  rows = [(place, name, score, extra), ...]"""
    def __init__(self, lg, id, name, state, detail, when, rows):
        self.lg, self.id, self.name, self.state, self.detail, self.when, self.rows = lg, id, name, state, detail, when, rows


def parse_iso(s):
    try:
        return calendar.timegm((int(s[0:4]), int(s[5:7]), int(s[8:10]), int(s[11:13]), int(s[14:16]), 0))
    except Exception:
        return 0


def _d(x):
    return x if isinstance(x, dict) else {}


def _l(x):
    return x if isinstance(x, list) else []


def _s(x):
    return str(x) if isinstance(x, (str, int, float)) else ""


def _score(v):
    if isinstance(v, dict):
        v = v.get("displayValue", v.get("value"))
        if isinstance(v, float):
            v = int(v)
    return _s(v)


def _side(c, lg):
    t = _d(c.get("team"))
    recs = _l(c.get("records")) or _l(c.get("record"))
    rec = ""
    for r in recs:
        if _d(r).get("type", "total") in ("total", "overall", "ytd"):
            rec = _s(r.get("summary") or r.get("displayValue"))
            break
    if not rec and recs:
        rec = _s(_d(recs[0]).get("summary") or _d(recs[0]).get("displayValue"))
    try:
        rank = int(_d(c.get("curatedRank")).get("current") or 99)
    except (TypeError, ValueError):
        rank = 99
    logo = _s(t.get("logo")) or _s(_d((_l(t.get("logos")) or [{}])[0]).get("href"))
    won = c.get("winner")
    return Side(_s(t.get("id") or c.get("id")), _s(t.get("abbreviation")) or _s(t.get("shortDisplayName"))[:4].upper(),
                _s(t.get("shortDisplayName") or t.get("displayName")), _score(c.get("score")), _s(t.get("color")),
                _s(t.get("alternateColor")), rec, rank, c.get("homeAway") == "home",
                logo if "/teamlogos/" in logo else "", won if isinstance(won, bool) else None)


def _play(t):
    """A play's words, without the "(9:20)" clock or "(Shotgun)" the NFL puts in front."""
    return re.sub(r"^(\((\d*:\d\d|Shotgun|No Huddle[^)]*)\)\s*)+", "", " ".join(_s(t).split()))[:300]


def _tv(comp):
    best = ""
    for b in _l(comp.get("broadcasts")):
        b = _d(b)
        m = b.get("market")
        m = _s(m.get("type") if isinstance(m, dict) else m).lower()
        n = _s((_l(b.get("names")) or [""])[0]) or _s(_d(b.get("media")).get("shortName"))
        if n and "nation" in m:
            return n[:24]
        best = best or n
    return best[:24]


def parse_event(lg, ev):
    """One ESPN event -> Game, or None if it is not a game between two teams."""
    comp = _d((_l(ev.get("competitions")) or [{}])[0])
    sides = [_side(_d(c), lg) for c in _l(comp.get("competitors"))[:2]]
    if len(sides) < 2:
        return None
    h = next((s for s in sides if s.home), sides[0])
    a = sides[1] if h is sides[0] else sides[0]
    st = _d(comp.get("status")) or _d(ev.get("status"))
    ty = _d(st.get("type"))
    state = ty.get("state") if ty.get("state") in ("in", "post") else "pre"
    g = Game(lg=lg, id=_s(ev.get("id") or comp.get("id")), when=parse_iso(_s(ev.get("date") or comp.get("date"))),
             state=state, detail=_s(ty.get("shortDetail") or ty.get("detail")), a=a, h=h, tv=_tv(comp))
    nm = _s(ty.get("name")).upper()
    for w in ("POSTPONED", "CANCELED", "DELAYED", "SUSPENDED"):
        if w in nm:
            g.off = w
    g.tbd = bool(st.get("isTBDFlex")) or comp.get("timeValid") is False
    try:
        g.period = int(st.get("period") or 0)
    except (TypeError, ValueError):
        pass
    c = st.get("displayClock")
    m = re.match(r"^(\d+):(\d\d)", _s(c))
    if m:
        g.secs = int(m.group(1)) * 60 + int(m.group(2))
    elif re.match(r"^\d+(\.\d+)?$", _s(c)):
        g.secs = float(c)
    for o in _l(comp.get("odds")):
        o = _d(o)
        if not g.odds:
            g.odds = _s(o.get("details"))[:12]
        if not g.ou and o.get("overUnder") not in (None, ""):
            try:
                f = float(o["overUnder"])
                g.ou = "%g" % f
            except (TypeError, ValueError):
                pass
    s = _d(comp.get("situation"))
    lp = _d(s.get("lastPlay"))
    g.play = _play(lp.get("text"))
    g.down, g.spot = _s(s.get("shortDownDistanceText")), _s(s.get("possessionText"))
    g.rz, g.poss = s.get("isRedZone") is True, _s(s.get("possession"))
    wp = _d(lp.get("probability")).get("homeWinPercentage")
    if isinstance(wp, (int, float)):
        g.wp = float(wp)
    if "onFirst" in s:
        g.bases = (bool(s.get("onFirst")), bool(s.get("onSecond")), bool(s.get("onThird")))
        g.outs = s.get("outs") if isinstance(s.get("outs"), int) else None
        if isinstance(s.get("balls"), int) and isinstance(s.get("strikes"), int):
            g.count = "%d-%d" % (s["balls"], s["strikes"])
    for n in _l(comp.get("notes")):
        if _d(n).get("headline"):
            g.note = _s(n["headline"])[:80]
            break
    return g


def parse_field(lg, ev):
    comps = _l(ev.get("competitions"))
    comp = _d(comps[-1] if comps else {})
    ty = _d((_d(comp.get("status")) or _d(ev.get("status"))).get("type"))
    if not ty:
        ty = _d(_d(ev.get("status")).get("type"))
    rows = []
    for i, c in enumerate(_l(comp.get("competitors"))):
        c = _d(c)
        who = _d(c.get("athlete")) or _d((_l(c.get("roster")) or [{}])[0]).get("athlete") or _d(c.get("team"))
        who = _d(who)
        n = _s(who.get("shortName") or who.get("displayName") or who.get("fullName"))
        if not n:
            continue
        cs = _d(c.get("status"))
        pos = _s(_d(cs.get("position")).get("displayName")) or _s(c.get("order") or i + 1)
        thru = _s(cs.get("thru") or cs.get("displayValue") or "")
        try:
            order = int(c.get("order") or i + 1)
        except (TypeError, ValueError):
            order = i + 1
        rows.append((order, pos, n, _score(c.get("score")), thru))
    rows.sort(key=lambda r: r[0])
    st = ty.get("state") if ty.get("state") in ("in", "post") else "pre"
    return Field(lg, _s(ev.get("id")), _s(ev.get("shortName") or ev.get("name")), st,
                 _s(ty.get("shortDetail") or ty.get("detail")), parse_iso(_s(ev.get("date"))), [r[1:] for r in rows[:40]])


def fetch_board(lg, day="", everyone=True):
    """Every game on a league's score page.  day = YYYYMMDD for one past day (finished games only).
    everyone = all of Division I for the colleges, not just ESPN's short list of ranked teams."""
    q = [x for x in (LEAGUES[lg][3] if everyone else "", "dates=" + day if day else "") if x]
    j = espn(SITE + LEAGUES[lg][0] + "/scoreboard" + ("?" + "&".join(q) if q else ""))
    out = []
    for ev in _l(j.get("events")):
        try:
            g = parse_field(lg, ev) if lg in FIELD else parse_event(lg, ev)
        except Exception as e:                       # one odd game never loses the rest
            print("odd game", lg, repr(e))
            continue
        if g is not None and (not day or g.state == "post"):
            out.append(g)
    return out


def fetch_past(lg, days, whole):
    """Finished games from earlier days (YYYYMMDD, newest first).  whole = all of those days (football's week);
    otherwise only the newest day that had any games."""
    out, seen = [], set()
    for d in days:
        for g in fetch_board(lg, d):
            if g.id not in seen and not g.off:
                seen.add(g.id)
                out.append(g)
        if out and not whole:
            break
    return out


def fetch_team(lg, tid):
    """(current or next game or None, {"rec", "stand", "color", "alt", "abbr"}) for one team."""
    t = _d(espn(SITE + LEAGUES[lg][0] + "/teams/" + tid).get("team"))
    items = _l(_d(t.get("record")).get("items"))
    me = {"rec": _s(_d(items[0]).get("summary")) if items else "", "stand": _s(t.get("standingSummary")),
          "color": _s(t.get("color")), "alt": _s(t.get("alternateColor")), "abbr": _s(t.get("abbreviation"))}
    g = None
    nx = _l(t.get("nextEvent"))
    if nx:
        g = parse_event(lg, _d(nx[0]))
        s = g.side(tid) if g else None
        if s is not None:
            s.color, s.alt = me["color"], me["alt"]
            s.rec = s.rec or me["rec"]
    return g, me


def fetch_schedule(lg, tid):
    """(last finished game or None, the next games, streak like "W3") from a team's season."""
    j = espn(SITE + LEAGUES[lg][0] + "/teams/" + tid + "/schedule")
    past, nxt = [], []
    for ev in _l(j.get("events")):
        try:
            g = parse_event(lg, _d(ev))
        except Exception:
            g = None
        if g is None or not g.when or g.side(tid) is None or g.off in ("POSTPONED", "CANCELED"):
            continue
        (past if g.state == "post" else nxt).append(g)
    past.sort(key=lambda g: g.when)
    nxt.sort(key=lambda g: g.when)
    run, kind = 0, ""
    for g in reversed(past):
        s = g.side(tid)
        o = g.other(s)
        k = "W" if s.n > o.n else "L" if s.n < o.n else "T"
        if kind and k != kind:
            break
        kind = k
        run += 1
    return past[-1] if past else None, nxt[:6], (kind + str(run)) if run else ""


def fetch_team_list(lg):
    """Text for the phone page's picker: id|abbreviation|colour|second colour|short name|full name per line."""
    j = espn(SITE + LEAGUES[lg][0] + "/teams?limit=1000")
    out = []
    for sp in _l(j.get("sports")):
        for le in _l(_d(sp).get("leagues")):
            for t in _l(_d(le).get("teams")):
                t = _d(_d(t).get("team"))
                if t.get("id") and t.get("abbreviation"):
                    c = lambda k, alt="": _s(t.get(k) or alt).replace("|", " ").replace("\n", " ")
                    out.append("|".join((c("id"), c("abbreviation"), c("color"), c("alternateColor"),
                                         c("shortDisplayName", t["abbreviation"]), c("displayName", t["abbreviation"]))))
    return "\n".join(out) + "\n" if out else ""


# ---------------------------------------------------------------- everything about one live game
STATS = {"football": (("totalYards", "YARDS"), ("netPassingYards", "PASS YDS"), ("rushingYards", "RUSH YDS"),
                      ("turnovers", "TURNOVERS"), ("thirdDownEff", "3RD DOWN"), ("possessionTime", "BALL TIME")),
         "basketball": (("fieldGoalPct", "FG %"), ("threePointFieldGoalPct", "3PT %"), ("totalRebounds", "REBOUNDS"),
                        ("assists", "ASSISTS"), ("turnovers", "TURNOVERS"), ("totalTurnovers", "TURNOVERS"),
                        ("steals", "STEALS")),
         "hockey": (("shotsTotal", "SHOTS"), ("shots", "SHOTS"), ("powerPlayGoals", "PP GOALS"), ("hits", "HITS"),
                    ("faceoffPercent", "FACEOFF %"), ("faceoffsWon", "FACEOFFS"), ("blockedShots", "BLOCKS")),
         "baseball": (("hits", "HITS"), ("homeRuns", "HOME RUNS"), ("strikeouts", "STRIKEOUTS"), ("walks", "WALKS"),
                      ("errors", "ERRORS"), ("leftOnBase", "LEFT ON")),
         "soccer": (("possessionPct", "BALL %"), ("totalShots", "SHOTS"), ("shotsOnTarget", "ON TARGET"),
                    ("wonCorners", "CORNERS"), ("foulsCommitted", "FOULS"))}
LEAD_WORD = {"passingYards": "PASS", "passingLeader": "PASS", "rushingYards": "RUSH", "rushingLeader": "RUSH",
             "receivingYards": "REC", "receivingLeader": "REC", "points": "PTS", "rebounds": "REB", "assists": "AST",
             "goals": "GOALS", "saves": "SAVES", "avg": "BAT", "homeRuns": "HR", "RBIs": "RBI", "battingAverage": "BAT",
             "strikeouts": "K", "savePct": "SAVE"}


class Detail:
    """leaders [(team id, word, player, line)], stats [(word, away, home)], scoring [(team id, when, text, a, h)]"""
    def __init__(self):
        self.play, self.wp, self.leaders, self.stats, self.scoring = "", None, [], [], []


def fetch_detail(lg, gid):
    return parse_detail(lg, espn(SITE + LEAGUES[lg][0] + "/summary?event=" + urllib.parse.quote(gid)))


def _ordp(lg, n):
    if not n:
        return ""
    if lg == "MLB":
        return "%d%s" % (n, {1: "ST", 2: "ND", 3: "RD"}.get(n if n < 20 else n % 10, "TH"))
    if lg == "NHL":
        return "P%d" % n if n <= 3 else "OT"
    return "Q%d" % n if n <= 4 else "OT"


def parse_detail(lg, j):
    d = Detail()
    sport = LEAGUES[lg][0].split("/")[0]
    for t in _l(j.get("leaders")):
        tid = _s(_d(_d(t).get("team")).get("id"))
        for c in _l(_d(t).get("leaders")):
            c = _d(c)
            top = _d((_l(c.get("leaders")) or [{}])[0])
            who = _d(top.get("athlete"))
            n = _s(who.get("shortName") or who.get("displayName"))
            if n and top.get("displayValue"):
                w = LEAD_WORD.get(_s(c.get("name"))) or _s(c.get("shortDisplayName") or c.get("displayName")).upper()[:6]
                d.leaders.append((tid, w, n, _s(top["displayValue"])))
    box = {}
    for t in _l(_d(j.get("boxscore")).get("teams")):
        t = _d(t)
        st = {}
        for s in _l(t.get("statistics")):
            s = _d(s)
            for x in (_l(s.get("stats")) or [s]):         # baseball groups them: batting, pitching, fielding
                x = _d(x)
                if x.get("name") and _s(x["name"]) not in st:
                    st[_s(x["name"])] = _s(x.get("displayValue"))
        box[_s(t.get("homeAway")) or ("away" if not box else "home")] = st
    a, h = box.get("away", {}), box.get("home", {})
    done = set()
    for k, w in STATS.get(sport, ()):
        if a.get(k) and h.get(k) and w not in done:
            done.add(w)
            d.stats.append((w, a[k], h[k]))
    plays = _l(j.get("scoringPlays"))
    if not plays and sport in ("hockey", "baseball"):
        plays = [p for p in _l(j.get("plays")) if _d(p).get("scoringPlay")]
    if not plays and sport == "soccer":
        plays = [p for p in _l(j.get("keyEvents")) if _d(p).get("scoringPlay")]
    for p in plays[-12:]:
        p = _d(p)
        per = _d(p.get("period")).get("number")
        per = _ordp(lg, per if isinstance(per, int) else 0)
        ck = _s(_d(p.get("clock")).get("displayValue"))
        if sport == "soccer":
            per = ""
        elif sport == "baseball":
            ck = ""
        d.scoring.append((_s(_d(p.get("team")).get("id")), (per + " " + ck).strip(),
                          " ".join(_s(p.get("text") or _d(p.get("type")).get("text")).split())[:160],
                          _s(p.get("awayScore")), _s(p.get("homeScore"))))
    wp = _l(j.get("winprobability"))
    if wp and isinstance(_d(wp[-1]).get("homeWinPercentage"), (int, float)):
        d.wp = float(wp[-1]["homeWinPercentage"])
    pl = _l(_d(_d(j.get("drives")).get("current")).get("plays")) or _l(j.get("plays"))
    if pl:
        d.play = _play(_d(pl[-1]).get("text"))
    return d


# ---------------------------------------------------------------- standings, rankings, news
def fetch_standings(lg):
    """[(title, [(id, abbr, record, streak, colour, second colour), ...]), ...] best team first."""
    q = "?level=3" if lg in ("NFL", "NBA", "NHL", "MLB") else "?group=80" if lg == "CFB" else "?group=50" if lg == "CBB" else ""
    j = espn(STAND + LEAGUES[lg][0] + "/standings" + q)
    out = []

    def walk(node, depth=0):
        node = _d(node)
        rows = []
        for e in _l(_d(node.get("standings")).get("entries")):
            t, st = _d(_d(e).get("team")), {}
            for s in _l(_d(e).get("stats")):
                s = _d(s)
                if _s(s.get("name")) not in st or (s.get("type") or "total") in ("total", "overall"):
                    st[_s(s.get("name"))] = s

            def num(*ks):
                for k in ks:
                    v = _d(st.get(k)).get("value")
                    if isinstance(v, (int, float)):
                        return float(v)
                return 0.0
            w, l_, ti, otl = int(num("wins")), int(num("losses")), int(num("ties")), int(num("otLosses", "overtimeLosses"))
            rec = "%d-%d" % (w, l_)
            if lg == "NHL":
                rec += "-%d" % otl
            elif lg in SOCCER:
                rec = "%d PTS" % num("points")
            elif ti:
                rec += "-%d" % ti
            ov = _d(st.get("overall"))
            m = re.match(r"(\d+)-(\d+)(?:-(\d+))?$", _s(ov.get("displayValue") or ov.get("summary")))
            if m and lg in ("CFB", "CBB") and int(m[1]) + int(m[2]) >= w + l_:
                rec, w, l_ = m[0], int(m[1]), int(m[2])
            pts = num("points") if lg in SOCCER + ("NHL",) else 0
            pct = num("winPercent", "leagueWinPercent") or (w / (w + l_) if w + l_ else 0)
            sk = _s(_d(st.get("streak")).get("displayValue"))
            rows.append(((-pts, -pct, -w), (_s(t.get("id")), _s(t.get("abbreviation")) or _s(t.get("shortDisplayName"))[:4].upper(),
                                            rec, sk if re.match(r"^[WLTD]\d+$", sk) else "", _s(t.get("color")), _s(t.get("alternateColor")))))
        if rows and any(r[1][2] not in ("0-0", "0-0-0", "0 PTS") for r in rows):
            rows.sort(key=lambda r: r[0])
            nm = re.sub(r"\s+(Conference|Division)$", "", _s(node.get("name") or lg))
            nm = nm.replace("American Football Conference", "AFC").replace("National Football Conference", "NFC")
            out.append((nm, [r[1] for r in rows]))
        for c in _l(node.get("children")):
            walk(c, depth + 1)
    walk(j)
    return out


def fetch_rankings(lg):
    """(poll name, [(place, abbr, id, record, move)]) - the playoff ranking for football when there is one, else AP."""
    best, bs = None, -1
    for r in _l(espn(SITE + LEAGUES[lg][0] + "/rankings").get("rankings")):
        r = _d(r)
        n = _s(r.get("name")).lower()
        sc = 3 if "playoff" in n and lg == "CFB" else 2 if n.startswith("ap") or "ap top" in n else 1 if "coaches" in n else 0
        if _l(r.get("ranks")) and sc > bs:
            best, bs = r, sc
    if not best:
        return None
    rows = []
    for x in _l(best["ranks"])[:25]:
        x = _d(x)
        t = _d(x.get("team"))
        try:
            cur, prev = int(x.get("current") or 0), int(x.get("previous") or 0)
        except (TypeError, ValueError):
            continue
        rows.append((cur, _s(t.get("abbreviation")) or _s(t.get("nickname") or t.get("location"))[:8].upper(), _s(t.get("id")),
                     _s(x.get("recordSummary")), (prev - cur) if prev else 0, _s(t.get("color")), _s(t.get("alternateColor"))))
    name = {3: "PLAYOFF TOP 25", 2: "AP TOP 25", 1: "COACHES TOP 25"}.get(bs, "TOP 25")
    return name, rows


def fetch_news(lg, tid):
    """The newest few headlines about a team."""
    j = espn(SITE + LEAGUES[lg][0] + "/news?team=" + tid)
    out = []
    for a in _l(j.get("articles")):
        a = _d(a)
        t = parse_iso(_s(a.get("published")))
        h = " ".join(_s(a.get("headline")).split())
        if h and (not t or time.time() - t < 5 * 86400) and h not in out:
            out.append(h[:140])
    return out[:4]


# ---------------------------------------------------------------- team pictures
def logo_urls(lg, tid, abbr, feed=""):
    d = LEAGUES[lg][1]
    if not d:
        return []
    k = abbr.lower() if d in ("nfl", "nba", "nhl", "mlb") else tid
    out = ["/i/teamlogos/%s/500-dark/%s.png" % (d, k)]
    i = feed.find("/i/teamlogos/")
    if i >= 0:
        f = feed[i:].split("&")[0].split("?")[0]
        out += [f.replace("/500/", "/500-dark/"), f]
    out.append("/i/teamlogos/%s/500/%s.png" % (d, k))
    return list(dict.fromkeys(out))


def fetch_logo(lg, tid, abbr, feed, path):
    """ESPN's 500-dot picture, trimmed of its empty border and kept at 160 dots.
    True = saved, False = ESPN has none.  Raises NetError when it could not ask."""
    from PIL import Image
    for u in logo_urls(lg, tid, abbr, feed):
        try:
            im = Image.open(io.BytesIO(get("a.espncdn.com", u, cap=4_000_000)))
            if im.width > 2000 or im.height > 2000:
                continue
            im = im.convert("RGBA")
        except NetError as e:
            if str(e)[:3] in ("404", "403", "400"):
                continue
            raise
        except Exception:
            continue
        box = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
        if not box:
            continue
        im = im.crop(box)
        im.thumbnail((160, 160), Image.LANCZOS)
        with open(path + ".part", "wb") as f:
            im.save(f, "PNG")
        os.replace(path + ".part", path)
        return True
    return False


# ---------------------------------------------------------------- colours
def rgb(hexs, default=(200, 200, 200)):
    try:
        v = int(hexs, 16)
        return (v >> 16) & 255, (v >> 8) & 255, v & 255
    except (TypeError, ValueError):
        return default


def team_rgb(color, alt):
    """A team's colour, bright enough to read on black: dark colours are turned up, same hue."""
    for h in (color, alt):
        if not h:
            continue
        c = rgb(h)
        m = max(c)
        if m >= 230:
            return c
        if m >= 40 and (m - min(c)) >= 30:
            k = 230 / m
            return tuple(int(x * k) for x in c)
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


def locate(place):
    """ZIP code or 'Town, State' -> (title, lat, lon) or None."""
    name, _, hint = place.partition(",")
    hint = hint.strip().lower()
    q = urllib.parse.urlencode({"name": name.strip(), "count": 5, "language": "en", "format": "json"})
    res = _l(json.loads(get("geocoding-api.open-meteo.com", "/v1/search?" + q)).get("results"))
    best, bs = None, -1
    for r in res:
        reg = (_s(r.get("admin1")) + " " + _s(r.get("country_code"))).lower()
        sc = (2 if hint and hint in reg else 0) + (1 if r.get("country_code") == "US" else 0)
        if sc > bs:
            best, bs = r, sc
    return (_s(best.get("name") or place), best["latitude"], best["longitude"]) if best else None


def _hm(s, mins=True):
    try:
        h, m = int(s[0:2]), int(s[3:5])
    except ValueError:
        return ""
    return (("%d:%02d" % (h % 12 or 12, m)) if mins else "%d" % (h % 12 or 12)) + (" AM" if h < 12 else " PM")


def fetch_weather(lat, lon):
    j = json.loads(get("api.open-meteo.com",
                       "/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,apparent_temperature,weather_code"
                       "&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset&temperature_unit=fahrenheit"
                       "&hourly=snowfall&forecast_hours=24&timezone=auto&forecast_days=5" % (float(lat), float(lon))))
    c, d = j["current"], j["daily"]
    days = []
    for i, s in enumerate(d["time"]):
        wd = time.gmtime(calendar.timegm((int(s[0:4]), int(s[5:7]), int(s[8:10]), 12, 0, 0)))[6]
        days.append((DAYS[wd], d["weather_code"][i], round(d["temperature_2m_max"][i]), round(d["temperature_2m_min"][i])))
    sun = []
    for k in ("sunrise", "sunset"):
        v = (d.get(k) or [""])[0]
        sun.append(_hm(v[11:16]) if len(v) >= 16 else "")
    snow, hr = None, _d(j.get("hourly"))
    for i, v in enumerate(_l(hr.get("snowfall"))):
        if v and v > 0:
            snow = "NOW" if i == 0 else _hm(hr["time"][i][11:16], False)
            break
    return {"temp": round(c["temperature_2m"]), "feels": round(c["apparent_temperature"]), "code": c["weather_code"],
            "days": days, "off": int(j.get("utc_offset_seconds", 0)), "tz": _s(j.get("timezone")), "sun": sun, "snow": snow}


def fetch_warnings(lat, lon):
    """[(event, until), ...] from the National Weather Service: warnings, and anything it rates severe."""
    j = json.loads(get("api.weather.gov", "/alerts/active?point=%.4f,%.4f" % (float(lat), float(lon)),
                       headers={"Accept": "application/geo+json"}))
    out = []
    for f in _l(j.get("features")):
        p = _d(_d(f).get("properties"))
        ev = _s(p.get("event"))
        if ev and (ev.endswith("Warning") or p.get("severity") in ("Severe", "Extreme")):
            end = _s(p.get("ends") or p.get("expires"))
            x = (ev.upper()[:40], _hm(end[11:16]) if len(end) >= 16 else "")
            if x not in out and len(out) < 3:
                out.append(x)
    return out


# ---------------------------------------------------------------- stocks
# Yahoo Finance's public chart feed: no account or key, prices about 15 minutes behind (the same one the bar ticker uses).
YAHOO = ("query1.finance.yahoo.com", "query2.finance.yahoo.com")
BROWSER = {"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) ScoreBoxTicker"}       # Yahoo turns plain programs away
STOCK_NAMES = {"^GSPC": "S&P 500", "^DJI": "DOW", "^IXIC": "NASDAQ", "^RUT": "RUSSELL", "^VIX": "VIX"}
STOCK_PICKS = (("^GSPC", "S&P 500"), ("^DJI", "Dow"), ("^IXIC", "Nasdaq"), ("BTC-USD", "Bitcoin"))    # one-tap ones on the phone page
MAX_STOCKS = 12


def clean_symbols(lst):
    """Symbols as typed on the phone: capitals, letters / numbers / . - = and a leading ^ for the indexes."""
    out = []
    for s in lst if isinstance(lst, list) else []:
        s = str(s).strip().upper()
        if re.fullmatch(r"\^?[A-Z0-9.\-=]{1,10}", s) and s not in out:
            out.append(s)
    return out[:MAX_STOCKS]


def stock_name(sym):
    return STOCK_NAMES.get(sym, sym[:-4] if sym.endswith("-USD") else sym.lstrip("^"))


def price_text(p):
    return "{:,.0f}".format(p) if p >= 1000 else "{:,.2f}".format(p) if p >= 1 else "{:.4f}".format(p)


def pct_text(p, sign=False):
    t = ("%.2f%%" if abs(p) < 10 else "%.1f%%") % abs(p)
    return (("+" if p >= 0 else "-") + t) if sign else t


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def us_market_open(now):
    """New York trading hours, Monday to Friday (used only when Yahoo does not say)."""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        t = datetime.fromtimestamp(now, ZoneInfo("America/New_York"))
    except Exception:
        return False
    return t.weekday() < 5 and (9, 30) <= (t.hour, t.minute) < (16, 0)


def parse_quote(sym, j, now=None):
    """Yahoo's answer for one symbol -> {"sym", "name", "price", "pct", "open", "hours"}.  NetError if it holds no price."""
    now = time.time() if now is None else now
    m = _d(_d((_l(_d(_d(j).get("chart")).get("result")) or [{}])[0]).get("meta"))
    price = _num(m.get("regularMarketPrice"))
    if price is None or price <= 0:
        raise NetError("no price for " + sym)
    prev = _num(m.get("previousClose")) or _num(m.get("chartPreviousClose")) or price
    reg = _d(_d(m.get("currentTradingPeriod")).get("regular"))
    a, b, t = _num(reg.get("start")), _num(reg.get("end")), _num(m.get("regularMarketTime"))
    if _s(m.get("instrumentType")).upper() == "CRYPTOCURRENCY" or sym.endswith("-USD"):
        hours = is_open = True                           # coins trade round the clock
    elif a and b:
        hours = a <= now < b
        is_open = hours and (t is None or now - t < 6 * 3600)             # (on a holiday the last trade is a day old)
    else:
        hours = is_open = us_market_open(now)
    # "hours": inside trading hours by the clock, so worth asking again soon even if the day's first trade is not in yet
    return {"sym": sym, "name": stock_name(sym), "price": price, "pct": 100.0 * (price - prev) / prev if prev else 0.0,
            "open": bool(is_open), "hours": bool(hours)}


def fetch_stocks(symbols):
    """{"quotes": [...in the order asked...], "bad": [symbols Yahoo does not know]}.
    NetError when Yahoo cannot be reached at all (a symbol that merely fails keeps its last price in the program)."""
    quotes, bad, down, err = [], [], 0, None
    for sym in symbols:
        got = None
        for host in YAHOO:
            try:
                got = parse_quote(sym, json.loads(get(host, "/v8/finance/chart/%s?range=1d&interval=1d" % urllib.parse.quote(sym),
                                                      timeout=8, headers=BROWSER, cap=400_000)))
                break
            except NetError as e:
                err = e
                if str(e).startswith(("404", "400", "no price")):
                    got = False                                # Yahoo answered: it has no such symbol
                    break
            except ValueError:
                err = NetError("unreadable page from Yahoo")
        if not FAKE:
            time.sleep(.3)                                     # Yahoo turns away anything that asks too fast
        if got:
            quotes.append(got)
            down = 0
        elif got is False:
            bad.append(sym)
            down = 0
        else:
            down += 1
            if down >= 2 and not quotes:
                raise err                                      # Yahoo is not answering: no point trying the rest now
    if not quotes and not bad and symbols:
        raise err or NetError("no prices")
    return {"quotes": quotes, "bad": bad}


# ---------------------------------------------------------------- news headlines
# Each kind of news has a list of free feeds, tried in order until one answers: (host, path, whose headlines).
# With no name given, each headline carries its own (Google News gathers them from many papers and stations).
GOOGLE = "?hl=en-US&gl=US&ceid=US:en"
NEWS = {
    "top": ("Top stories", "NEWS", (("news.google.com", "/rss" + GOOGLE, ""), ("feeds.npr.org", "/1001/rss.xml", "NPR"),
                                    ("feeds.bbci.co.uk", "/news/rss.xml", "BBC"))),
    "sports": ("Sports", "SPORTS NEWS", (("espn", "", "ESPN"), ("www.espn.com", "/espn/rss/news", "ESPN"),
                                         ("news.google.com", "/rss/headlines/section/topic/SPORTS" + GOOGLE, ""))),
    "business": ("Business", "BUSINESS NEWS", (("news.google.com", "/rss/headlines/section/topic/BUSINESS" + GOOGLE, ""),
                                               ("feeds.npr.org", "/1006/rss.xml", "NPR"), ("feeds.bbci.co.uk", "/news/business/rss.xml", "BBC"))),
    "tech": ("Technology", "TECH NEWS", (("news.google.com", "/rss/headlines/section/topic/TECHNOLOGY" + GOOGLE, ""),
                                         ("feeds.npr.org", "/1019/rss.xml", "NPR"), ("feeds.bbci.co.uk", "/news/technology/rss.xml", "BBC"))),
}
# Whose news (3.17; Andrew: "only have fox news but options for more").  Each outlet's own free feed for each kind of news
# it has; not every outlet has every kind.  A name of "" means each headline says whose it is.
OUTLETS = {
    "fox": ("Fox News", {"top": ("moxie.foxnews.com", "/google-publisher/latest.xml", "Fox News"),
                         "sports": ("moxie.foxnews.com", "/google-publisher/sports.xml", "Fox News"),
                         "business": ("moxie.foxbusiness.com", "/google-publisher/latest.xml", "Fox Business"),
                         "tech": ("moxie.foxnews.com", "/google-publisher/tech.xml", "Fox News")}),
    "espn": ("ESPN (sports)", {"sports": ("espn", "", "ESPN")}),
    "npr": ("NPR", {"top": ("feeds.npr.org", "/1001/rss.xml", "NPR"), "business": ("feeds.npr.org", "/1006/rss.xml", "NPR"),
                    "tech": ("feeds.npr.org", "/1019/rss.xml", "NPR")}),
    "bbc": ("BBC", {"top": ("feeds.bbci.co.uk", "/news/rss.xml", "BBC"), "business": ("feeds.bbci.co.uk", "/news/business/rss.xml", "BBC"),
                    "tech": ("feeds.bbci.co.uk", "/news/technology/rss.xml", "BBC")}),
    "google": ("Google News (many papers)", {"top": ("news.google.com", "/rss" + GOOGLE, ""),
                                             "sports": ("news.google.com", "/rss/headlines/section/topic/SPORTS" + GOOGLE, ""),
                                             "business": ("news.google.com", "/rss/headlines/section/topic/BUSINESS" + GOOGLE, ""),
                                             "tech": ("news.google.com", "/rss/headlines/section/topic/TECHNOLOGY" + GOOGLE, "")}),
}
_KEEP = set("\u2018\u2019\u201c\u201d\u2013\u2014\u2026")          # curly quotes, long dashes, "..." (the drawing turns them plain)


def _text(x):
    """The words inside a feed's tag: CDATA wrapper off, entities turned back into letters, no tags, one line."""
    m = re.match(r"\s*<!\[CDATA\[(.*?)\]\]>\s*$", x, re.S)
    x = m.group(1) if m else html.unescape(x)
    x = html.unescape(re.sub(r"<[^>]{0,200}>", "", x))
    return " ".join("".join(c for c in x if (" " <= c and ord(c) < 0x250) or c in _KEEP or c in "\n\t").split())


def parse_feed(text, source=""):
    """Headlines from an RSS or Atom feed: [(headline, whose)], newest first as the feed has them."""
    out, seen = [], set()
    for m in re.finditer(r"<(item|entry)\b.*?</\1\s*>", text, re.S | re.I):
        t = re.search(r"<title\b[^>]*>(.*?)</title\s*>", m.group(0), re.S | re.I)
        if not t:
            continue
        h, who = _text(t.group(1)), source
        if not who:
            s = re.search(r"<source\b[^>]*>(.*?)</source\s*>", m.group(0), re.S | re.I)
            who = _text(s.group(1)) if s else ""
            if who and h.endswith(" - " + who):
                h = h[:-len(who) - 3].rstrip()
            elif not who and " - " in h:
                h, who = [x.strip() for x in h.rsplit(" - ", 1)]
        k = h.lower()
        if "<" in h or ">" in h:
            continue                                      # half a tag left behind: a damaged feed, not a headline
        if 15 <= len(h) <= 170 and k not in seen:
            seen.add(k)
            out.append((h, re.sub(r"[<>]", "", who)[:24].strip()))
        if len(out) >= 12:
            break
    return out


def fetch_feed(host, path, source, leagues=()):
    if host == "espn":                                    # ESPN's own headline lists for the leagues followed
        rows = []
        for lg in list(leagues)[:3] or ["NFL"]:
            try:
                arts = _l(espn(SITE + LEAGUES[lg][0] + "/news").get("articles"))
            except (NetError, KeyError):
                continue
            rows.append([" ".join(_s(_d(a).get("headline")).split()) for a in arts][:6])
        mixed = [r[i] for i in range(6) for r in rows if i < len(r)]
        return [(h, source) for h in dict.fromkeys(mixed) if 15 <= len(h) <= 170][:12]
    return parse_feed(get(host, path, timeout=12, headers=BROWSER, cap=3_000_000).decode("utf-8", "replace"), source)


def fetch_headlines(topic, leagues=(), outlets=None):
    """[(headline, whose)] for one kind of news.  With outlets chosen: theirs and only theirs, a turn each (one that is
    down is left out; one with no news of this kind too).  If none of the chosen ones has this kind of news, or none was
    chosen, the usual feeds stand in: the first of them that answers."""
    err = None
    feeds = [OUTLETS[o][1][topic] for o in (outlets or ()) if o in OUTLETS and topic in OUTLETS[o][1]]
    if feeds:
        lists = []
        for host, path, source in feeds:
            try:
                rows = fetch_feed(host, path, source, leagues)
                if rows:
                    lists.append(rows)
            except NetError as e:
                err = e
        if not lists:
            raise err or NetError("no headlines for " + topic)
        mixed = [r[i] for i in range(12) for r in lists if i < len(r)]
        return list({h.lower(): (h, who) for h, who in reversed(mixed)}.values())[::-1][:12]
    for host, path, source in NEWS[topic][2]:
        try:
            rows = fetch_feed(host, path, source, leagues)
            if rows:
                return rows
        except NetError as e:
            err = e
    raise err or NetError("no headlines for " + topic)


# ---------------------------------------------------------------- trivia and this day in history
def history_today(path, month, day):
    key = "%02d-%02d|" % (month, day)
    try:
        with open(path, encoding="utf-8") as f:
            return [tuple(x.strip().split("|")[1:3]) for x in f if x.startswith(key) and x.count("|") == 2]
    except OSError:
        return []


class Trivia:
    """trivia.txt: CATEGORY|question|answer per line"""
    def __init__(self, path):
        self.q, self.cats, self.bag = [], [], []
        try:
            with open(path, encoding="utf-8") as f:
                for x in f:
                    p = x.strip().split("|")
                    if len(p) >= 3:
                        self.q.append(tuple(p[:3]))
                        if p[0] not in self.cats:
                            self.cats.append(p[0])
        except OSError:
            print("no trivia file")

    def pick(self, off=()):
        if not self.bag:
            self.bag = [q for q in self.q if q[0] not in off]
            random.shuffle(self.bag)
        return self.bag.pop() if self.bag else None
