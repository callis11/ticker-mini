#!/usr/bin/env python3
"""All the Pi version's tests, on any computer with Python 3 and Pillow:   python3 pi/test/run_tests.py
(the update test also needs the "cryptography" package; the phone-page test needs playwright; both are skipped without)
Pictures land in pi/test/out/: contact_sheet.png has every screen."""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.dirname(HERE)
ROOT = os.path.dirname(PI)
sys.path[:0] = [HERE, PI]
import screens                                               # noqa: E402  (starts the stand-in ESPN)
import fake_espn                                             # noqa: E402
import tp_data                                               # noqa: E402
import tp_net                                                # noqa: E402
import tp_update                                             # noqa: E402
import ticker_pi                                             # noqa: E402
W = fake_espn.W
LIONS = screens.TEAMS[0]


def stage(name):
    print("== " + name, flush=True)


def http(port, path, data=None, pin=None, method=None):
    h = {"X-Pin": pin} if pin else {}
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=json.dumps(data).encode() if data is not None else None, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as x:
            return x.status, x.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


# ---------------------------------------------------------------- 1
stage("1. every screen, drawn from the stand-in ESPN's pages")
app = screens.main()

said = []                                                    # the words on a screen, for checking what a card says
real_ink = app.scr.ink
app.scr.ink = lambda im, x, y, s, f, c, *a: (said.append(s), real_ink(im, x, y, s, f, c, *a))[1]
import tp_draw                                               # noqa: E402
real_center, app.scr.center = app.scr.center, lambda im, y, s, *a: (said.append(s), real_center(im, y, s, *a))[1]
real_right, app.scr.right = app.scr.right, lambda im, x, y, s, *a: (said.append(s), real_right(im, x, y, s, *a))[1]
app.scr.team_card(app, LIONS)
assert "PLAYING NOW" in said and "10-3" in said and "WON 3" in said and "1ST NFC NORTH" in said, said
said.clear()
app.scr.team_card(app, screens.TEAMS[1])
assert "VS MICH" in said and "IN 5 DAYS" in said and "NO GAME SCHEDULED YET" not in said, said
app.scr.ink, app.scr.center, app.scr.right = real_ink, real_center, real_right
print("team cards say the right things")
import overlap                                               # noqa: E402
W_, H_ = 128, 64
n, wrong = overlap.run(app)
assert not wrong, "writing on a logo or off the screen:\n" + "\n".join("%s (logo %s, %s): %s" % (k + (v,)) for k, v in list(wrong.items())[:12])
S = app.scr
assert S.shorter("0:45.3 2ND HALF") == ["0:45.3 2ND HALF", "0:45.3 2ND", "0:45 2ND"] and S.shorter("BOT 11TH")[-2:] == ["BOT 11", "B11"]
assert S.fit("1ST INTERMISSION", 31, ("b12", "b10", "s10"))[0] == "1ST INT" and S.fit("FINAL", 31, ("b12", "b10"))[0] == "FINAL"
assert S.short_down("4th & Inches", 31) == "4TH&IN" and S.short_down("1st & Goal", 31) == "1ST&G" and S.short_down("3rd & 7", 60) == "3RD & 7"
print(n, "game screens (every logo size, long clocks, lines and channels): no writing on a logo, none off the edge")
def code_clear(im, text):
    """The code to scan is whole (no words drawn over it) and has a dark column beside it."""
    q = tp_draw.qr(text)
    x, y = 128 - q.width - 1, (64 - q.height) // 2
    return list(im.crop((x, y, x + q.width, y + q.height)).getdata()) == list(q.convert("RGB").getdata()) and all(im.getpixel((x - 1, yy)) == (0, 0, 0) for yy in range(64))


for pw in ("", "58205820"):                                   # the first screens a friend sees
    for lost in (False, True):
        for el in (0, 3, 11):
            im = S.setup(app, ticker_pi.AP_NAME, "192.168.4.1", pw, lost, el)
            text = "http://192.168.4.1" if el > 10 else "WIFI:T:%s;S:%s;%s;" % ("WPA" if pw else "nopass", ticker_pi.AP_NAME, "P:%s;" % pw if pw else "")
            assert code_clear(im, text), ("words run into the code to scan", pw, lost, el)
for ip, pin in (("192.168.100.200", "4821"), ("10.0.0.7", ""), ("192.168.4.84", "1234")):
    assert code_clear(S.link(app, ip, pin), "http://" + ip), "words run into the phone page's code"
print("Wi-Fi setup and phone-page screens: the words stop short of the code to scan")

# ---------------------------------------------------------------- what gets to a ticker (3.11)
stage("1b. a ticker has every file the screens need: by update, and by install.sh")
sys.path.insert(0, os.path.join(PI, "..", "pi"))
import release                                                # noqa: E402
used = {os.path.basename(x) for x in re.findall(r"[a-z0-9]+\.fnt", " ".join(v + ".fnt" for v in tp_draw.CRISP.values()) + " " + " ".join(
    f + ".fnt" for f, _ in tp_draw.TEXT_SIZES + S.HEAD_SIZES if f[0] == "h"))}
with open(os.path.join(PI, "install.sh")) as f:
    inst = f.read()
for n in sorted(used):
    assert "board/" + n in release.names(), n + " is not in the update package"
    assert n in inst, n + " is not copied by install.sh"
keep, tp_draw.BOARD = tp_draw.BOARD, tempfile.mkdtemp()        # and with only the two old files there: smaller letters, no crash
for n in ("h8.fnt", "h10.fnt"):
    shutil.copy(os.path.join(keep, n), tp_draw.BOARD)
tp_draw._dots.cache_clear(), tp_draw.mask.cache_clear(), tp_draw._capdots.cache_clear()
assert tp_draw.width("TRIVIA", "h14") > 0 and tp_draw.width("TRIVIA", "b18") > 0
tp_draw.BOARD = keep
tp_draw._dots.cache_clear(), tp_draw.mask.cache_clear(), tp_draw._capdots.cache_clear()
print("letters used:", ", ".join(sorted(used)))

# ---------------------------------------------------------------- which games (3.9)
stage("1c. Which games: only the kinds picked on the phone page take turns")
app = screens.ready(extras=False, mode="sports", live="turns", cards=False)
assert screens.settle(app)


def shown():
    out = set()
    for _ in range(12):
        out |= {(app.find(d).state, d.id) for k, d, _ in app.build_plan() if k in ("sports", "main")}
    return out


everything = {s for s, _ in shown()}
assert everything == {"in", "pre", "post"}, everything
app.apply({"show": ["live"]})
now_on = shown()
assert now_on and {s for s, _ in now_on} == {"in"}, now_on
assert {i for _, i in now_on} == {g.id for g in app.live()}, "every live game gets a turn, my teams' too"
app.apply({"show": ["close"]})
assert all(app.tight(g) for g in app.live() if ("in", g.id) in shown()) and {s for s, _ in shown()} <= {"in"}
app.apply({"show": ["done"]})
assert {s for s, _ in shown()} == {"post"}
app.apply({"show": ["next"]})
assert {s for s, _ in shown()} == {"pre"}
app.apply({"show": []})
assert app.cfg["show"] == ["next"], "the last one stays on"
app.apply({"show": ["live"], "standings": True})
assert screens.settle(app)                                     # the tables arrive
assert any(k == "table" for _ in range(4) for k, _, _ in app.build_plan()), "standings go with live games only"
assert ticker_pi.clean_cfg({"show": ["junk", 4]})["show"] == ticker_pi.DEFAULT["show"]
for g in app.live():
    for b in app.boards.values():
        b[:] = [x for x in b if x.state != "in"]
app.apply({"standings": False, "leagues": ["NFL", "NBA", "NHL", "MLB", "CFB", "CBB"]})      # (golf and racing have pages of their own)
assert app.build_plan() == [("clock", "NO LIVE GAMES NOW", 6)]
print("live only, close only, coming up, finished, and standings with them: ok")

# ---------------------------------------------------------------- 2
stage("2. ESPN pages with pieces missing or odd never stop it")
import random                                                # noqa: E402


def chew(x, r):
    """The same page with things missing, empty, or the wrong kind."""
    if isinstance(x, dict):
        return {k: r.choice([None, "", [], {}, 7]) if r.random() < .06 else chew(v, r) for k, v in x.items() if r.random() > .04}
    if isinstance(x, list):
        return [chew(v, r) for v in x if r.random() > .05]
    return x


n = 0
for seed in range(150):
    r = random.Random(seed)
    lg = r.choice(list(tp_data.LEAGUES))
    page = chew({"events": fake_espn.board(lg)}, r)
    old = tp_data.espn
    try:
        tp_data.espn = lambda p, page=page: page
        gs = tp_data.fetch_board(lg)
        n += len(gs)
        for g in gs:
            if lg not in tp_data.FIELD:
                app.boards = {lg: [g]}
                for f in (lambda: app.scr.sports(app, g), lambda: app.scr.grid(app, [g]), lambda: app.scr.play(app, g, None, 0), lambda: app.scr.build_strip(app), app.build_plan, app.check_alerts):
                    f()
        if lg not in tp_data.FIELD:
            tp_data.espn = lambda p, page=chew(fake_espn.standings(lg), r): page
            tp_data.fetch_standings(lg)
            tp_data.espn = lambda p, page=chew(fake_espn.team_page(lg, "8"), r): page
            tp_data.fetch_team(lg, "8")
            tp_data.espn = lambda p, page=chew(fake_espn.schedule(lg, "8"), r): page
            tp_data.fetch_schedule(lg, "8")
            tp_data.parse_detail(lg, chew(fake_espn.summary(lg, "1"), r))
    finally:
        tp_data.espn = old
print("150 damaged pages read,", n, "games kept and drawn")
feed = fake_espn.FEEDS["news.google.com"]("/rss") + fake_espn.FEEDS["feeds.bbci.co.uk"]("/x")
assert tp_data.parse_feed(feed)[0] == ("City council approves new riverfront park after two-year debate", "The Daily Example")
assert ("Local bakery sets a record with the world's largest cinnamon roll", "The Sample Times") in tp_data.parse_feed(feed)
assert tp_data.parse_feed(fake_espn.FEEDS["feeds.bbci.co.uk"]("/x"), "BBC")[0] == ("Stand-in headline from the third feed in line", "BBC")
r = random.Random(7)
for _ in range(300):                                          # feeds cut short, scrambled, or not feeds at all
    a, b = sorted(r.sample(range(len(feed)), 2))
    junk = feed[:a] + "".join(r.sample(feed[a:b], min(40, b - a))) + feed[b:] if r.random() < .5 else feed[a:b]
    for h, who in tp_data.parse_feed(junk):
        assert 15 <= len(h) <= 170 and "<" not in h and len(who) <= 24
        app.scr.headline(app, (h, who, "top"))
yj = json.loads(fake_espn.answer("query1.finance.yahoo.com", "/v8/finance/chart/AAPL")[1])
q = tp_data.parse_quote("AAPL", yj)
assert q["name"] == "AAPL" and q["open"] and abs(q["pct"] - 0.84) < .01
for seed in range(150):
    try:
        q = tp_data.parse_quote("AAPL", chew(yj, random.Random(seed)))
        app.quotes["AAPL"] = q
        app.scr.stocks(app, ["AAPL"])
    except tp_data.NetError:
        pass
app.quotes.clear()
print("news feeds and stock pages: cut short, scrambled, pieces missing: ok")
fx = os.path.join(ROOT, "test", "fixtures", "nfl_sample.json")
if os.path.exists(fx):                                       # one real ESPN page (fetched by test/run.sh, not in the repository)
    g = tp_data.parse_event("NFL", json.load(open(fx))["events"][0])
    assert g.a.abbr and g.h.abbr and g.when and g.a.color, "real page"
    print("a real ESPN page: %s %s at %s %s, %s, %r, %s" % (g.a.abbr, g.a.score, g.h.abbr, g.h.score, g.detail, g.down, g.play[:50]))
else:
    print("(no recorded real page here: run test/run.sh once to fetch it)")

# ---------------------------------------------------------------- 3
stage("3. what takes a turn")
app = screens.ready()
assert screens.settle(app)
kinds = set()
for _ in range(12):
    p = app.build_plan()
    kinds |= {x[0] for x in p}
need = {"sports", "play", "grid", "weather", "trivia", "answer", "teams", "card", "sched", "rank", "table", "news", "field", "stocks", "headline"}
assert need <= kinds, need - kinds
seen = set()
for _ in range(40):
    for k, d, s in app.build_plan():
        if k == "grid":
            seen |= {g.id for g in app.live()[d * 4:d * 4 + 4]}
assert seen == {g.id for g in app.live()} and len(seen) > 30, "the grid reaches every live game"
print("every live game reached by the 4-at-once screens:", len(seen))
app.apply({"grid": False, "cards": False, "standings": False, "rankings": False, "news": False, "detail": False})
kinds = {x[0] for _ in range(12) for x in app.build_plan()}
assert not kinds & {"grid", "teams", "card", "sched", "rank", "table", "news", "leaders", "stats", "scoring", "winprob"}, kinds
app.apply({"hold": True, "detail": True})
assert {x[0] for x in app.build_plan()} <= {"sports", "play", "leaders", "stats", "scoring", "winprob"}
assert app.cfg["live"] == "full", "a small board's switch means the same thing here"
app.apply({"live": "line"})
p = app.build_plan()
assert p[0][0] == "main" and {x[0] for x in p} <= {"main", "play", "leaders", "stats", "scoring", "winprob"} and all(x[1].side(t) for x, t in [(p[0], "8")])
app.cur, app.plan, app.msg, app.ip, app.link_until, app.alerts = None, [], None, "1.2.3.4", 0, []
im, w = app.step(time.monotonic())
assert w < .05 and app.strip is not None, "the other scores move under my team's game"
app.apply({"bot": "off"})
assert app.scr.build_strip(app) is not None
app.apply({"bot": "scores"})
# a game picked on the phone
gs = app.games()
assert {g["state"] for g in gs} == {"in", "pre", "post"} and any(g["mine"] for g in gs)
g = [g for g in gs if g["lg"] == "NBA" and not g["mine"] and g["state"] == "in"][0]
app.apply({"pick": [g["lg"], g["id"]], "mode": "trivia"})
p = app.build_plan()
assert p[0][0] == "main" and all(x[1].id == g["id"] for x in p) and app.state()["pick_name"]
assert g["id"] not in {x.id for _, v in app.strip_games("live", time.time()) for x in v}, "not repeated underneath"
app.apply({"pick": ["NFL", "../../x"]})
assert app.cfg["pick"] is None
app.apply({"pick": [g["lg"], g["id"]]})
app.picked()
x = app.board_game([g["lg"], g["id"]])
x.state = "post"
assert app.picked() is x
app.pick_end -= 1801
assert app.picked() is None and app.cfg["pick"] is None, "half an hour after it ends: automatic again"
app.due.clear()
screens.settle(app)
app.apply({"live": "turns", "mode": "trivia"})
assert {x[0] for x in app.build_plan()} <= {"trivia", "answer", "history"}
app.apply({"mode": "weather"})
assert {x[0] for x in app.build_plan()} == {"weather"}
app.apply({"mode": "sports", "leagues": ["NFL", "NBA"], "teams": []})
W.quiet = True
app.due.clear()
screens.settle(app)
mine, rest = app.featured()
assert rest[0].lg != rest[1].lg, "a different sport each time"
assert not app.live() and any(g.id.startswith("90") for g in rest if g.lg == "NFL"), "last week's football when nothing is on"
assert any(g.id.startswith("90") for g in rest if g.lg == "NBA"), "last night's basketball when nothing is on"
W.quiet = False
app.apply({"bot": "live", "teams": screens.TEAMS})
app.due.clear()
screens.settle(app)
sg = dict(app.strip_games("live", time.time()))
assert all(g.state == "in" or g.side("8") for g in sg["NFL"]) and any(g.side("8") for g in sg["NFL"])
assert not any(g.side("8") for g in dict(app.strip_games("scores", time.time()))["NFL"]), "my teams are not repeated under the big screen"
calls = []
real_board, tp_data.fetch_board = tp_data.fetch_board, lambda lg, d="", e=True: (calls.append(d), real_board(lg, d) if d in ("3", "5") else [])[1]
assert tp_data.fetch_past("NBA", ["1", "2", "3", "4", "5"], False) and calls == ["1", "2", "3"], "the last day they played"
calls.clear()
assert tp_data.fetch_past("NFL", ["1", "2", "3", "4", "5"], True) and len(calls) == 5, "football: the whole week"
tp_data.fetch_board = real_board
a = screens.ready(leagues=["NFL", "NHL"], teams=[])
assert screens.settle(a, 90)
for t in fake_espn.TEAMS["NFL"] + fake_espn.TEAMS["NHL"]:
    assert any(n in a.logos.have for n in ("nfl_%s.png" % t[1].lower(), "nhl_%s.png" % t[1].lower())), t
assert "Every team's logo is saved" in a.status(), a.status()
print("every team's logo is fetched ahead of time")
# a brand-new ticker: the simple set, with stocks and news
W.quiet = True
a = screens.ready(extras=False, live="line", leagues=["NFL", "NBA", "NHL", "MLB", "CFB", "CBB"])
assert screens.settle(a, 90) and not a.errors, a.errors
kinds = {x[0] for _ in range(12) for x in a.build_plan()}
assert {"sports", "weather", "stocks", "headline", "trivia", "answer", "card"} <= kinds, kinds
assert not kinds & {"grid", "play", "leaders", "stats", "scoring", "winprob", "rank", "table", "news", "field"}, kinds
assert [q["name"] for q in a.stock_list()] == ["S&P 500", "DOW", "NASDAQ"] and a.news_items()[0][1] == "Fox News"
jobs = lambda: [k.split(":")[0] for k, *_ in a.jobs(time.time()) if k.startswith(("stk", "hl:"))]
assert jobs() == ["stk", "hl"]
a.apply({"stocks_on": False, "headlines": False})
assert not {x[0] for _ in range(6) for x in a.build_plan()} & {"stocks", "headline"} and jobs() == ["hl"], "switched off: not shown (news still fetched for the bottom line)"
a.apply({"bots": ["scores", "weather"]})
assert jobs() == [], "off everywhere: not fetched"
a.apply({"bots": ["weather", "clock", "nonsense", "news"]})
assert a.cfg["bots"] == ["weather", "news"] and a.cfg["bot"] == "weather", a.cfg["bots"]
a.apply({"bots": ["clock"]})
assert a.cfg["bots"] == ["clock"]
a.apply({"bot": "scores"})
assert a.cfg["bots"] == ["scores", "weather", "news"], "an old phone page's one choice"
a.apply({"bots": ["scores", "weather"], "layout": "full"})
assert a.cfg["layout"] == "full"
a.apply({"layout": "line"})
a.apply({"mode": "stocks", "stocks": ["^GSPC", "aapl", "APPL", "nvda", "F", "BTC-USD", "not a symbol"]})
assert a.cfg["stocks"] == ["^GSPC", "AAPL", "APPL", "NVDA", "F", "BTC-USD"] and jobs() == ["stk"]
assert screens.settle(a)
p = a.build_plan()
assert {x[0] for x in p} == {"stocks"} and [x[1] for x in p] == [["^GSPC", "AAPL", "NVDA"], ["F", "BTC-USD"]], p
st = a.state()
assert st["stocks_bad"] == ["APPL"] and st["quotes"]["NVDA"] == ["NVDA", "1,023", "-3.63%"] and st["quotes"]["F"][2] == "+0.00%" and "APPL" not in st["quotes"]
a.apply({"mode": "news", "topics": ["business", "top", "nonsense", "sports"]})
assert a.cfg["topics"] == ["top", "sports", "business"]
assert screens.settle(a)
p = a.build_plan()
assert {x[0] for x in p} == {"headline"} and {x[1][2] for x in p} == {"top", "sports", "business"} and p[0][1][2] != p[1][1][2], "the kinds of news take turns"
# 3.17: whose news, and only the outlets that are switched on.  3.20: "news default Fox and ESPN"
assert a.cfg["outlets"] == ["fox", "espn"] and ticker_pi.fresh()["outlets"] == ["fox", "espn"] and a.state()["outlets"] == ["fox", "espn"]
assert [x[0] for x in a.state()["all_outlets"]] == ["fox", "espn", "npr", "bbc", "google"]
assert {x[1] for x in a.stories["top"]} == {"Fox News"} and {x[1] for x in a.stories["sports"]} == {"Fox News", "ESPN"} and {x[1] for x in a.stories["business"]} == {"Fox Business"}
assert [x[1] for x in a.stories["sports"]][:2] == ["Fox News", "ESPN"], "a turn each, Fox first"
assert a.stories["top"][0][0] == "City council approves new riverfront park after two-year debate"
a.apply({"outlets": ["google", "nonsense", "fox"]})
assert a.cfg["outlets"] == ["fox", "google"] and a.stories == {}, "the old outlets' headlines go at once"
assert screens.settle(a)
top = a.stories["top"]
assert [x[1] for x in top] == ["Fox News"] * 4 and len({x[0].lower() for x in top}) == 4, "the same headline from two outlets is shown once"
a.apply({"outlets": ["npr", "fox"]})
assert screens.settle(a)
assert [x[1] for x in a.stories["top"]] == ["Fox News", "NPR", "Fox News", "NPR", "Fox News", "Fox News"], "a turn each"
a.apply({"outlets": ["espn", "fox"]})
assert screens.settle(a)
assert {x[1] for x in a.stories["sports"]} == {"ESPN", "Fox News"} and {x[1] for x in a.stories["top"]} == {"Fox News"}
a.apply({"outlets": []})
assert a.cfg["outlets"] == ["fox", "espn"], "never none: the usual two come back"
assert screens.settle(a) and {x[1] for x in a.stories["top"]} == {"Fox News"}
assert ticker_pi.clean_cfg(dict(a.cfg, outlets="x"))["outlets"] == ["fox", "espn"] and ticker_pi.clean_cfg(dict(a.cfg, outlets=["bbc", "zz"]))["outlets"] == ["bbc"]
# a ticker from 3.17 to 3.19 started on Fox alone: it gets ESPN once; any other choice, and ESPN turned off afterwards, stays
now = ticker_pi.DEFAULT["cfgv"]
assert now >= 8 and ticker_pi.clean_cfg(dict(a.cfg, cfgv=7, outlets=["fox"]))["outlets"] == ["fox", "espn"]
assert ticker_pi.clean_cfg(dict(a.cfg, cfgv=7, outlets=["fox"]))["cfgv"] == now
assert ticker_pi.clean_cfg(dict(a.cfg, cfgv=now, outlets=["fox"]))["outlets"] == ["fox"], "only once"
assert ticker_pi.clean_cfg(dict(a.cfg, cfgv=7, outlets=["fox", "npr"]))["outlets"] == ["fox", "npr"]
assert ticker_pi.clean_cfg(dict(a.cfg, cfgv=7, outlets=["bbc"]))["outlets"] == ["bbc"]
assert ticker_pi.clean_cfg({k: v for k, v in dict(a.cfg, cfgv=5).items() if k != "outlets"})["outlets"] == ["fox", "espn"], "a ticker from before there was a choice"
a.apply({"outlets": ["fox"]})
assert a.cfg["outlets"] == ["fox"] and screens.settle(a)
W.fox_down = True                                            # the one outlet chosen is away: its last headlines stay, nobody else's come in
a.due.clear()
a.errors.clear()
kept = dict(a.stories)
assert screens.settle(a) and a.errors and a.stories == kept and {x[1] for x in a.stories["top"]} == {"Fox News"}
W.fox_down = False
a.errors.clear()
a.apply({"outlets": ["espn"]})                               # an outlet with only sports: for the other kinds the usual feeds stand in
assert screens.settle(a)
assert {x[1] for x in a.stories["sports"]} == {"ESPN"} and a.stories["top"][0][1] == "The Daily Example"
S = a.scr
long = "Senate passes sweeping transportation bill after marathon overnight session, sending it to the president's desk before the holiday recess begins on Friday"
assert S.headline_fits("Automaker announces a new battery plant in the Midwest") and not S.headline_fits(long)
cutdown = S._headline_words(long)
assert cutdown.endswith("...") and S.headline_fits(cutdown) and long.startswith(cutdown[:-3]) and len(cutdown) > 90, cutdown
keep = a.stories["top"]
a.stories["top"] = [(long, "Stand-in News")] + keep[:2]
assert [x[0] for x in a.news_pages() if x[2] == "top"] == [h for h, _ in keep[:2]], "a headline too long for the screen gives its turn to the next"
a.stories["top"] = [(long, "Stand-in News")]
a.apply({"topics": ["top"]})
assert a.news_pages()[0][0] == long and S.headline(a, a.news_pages()[0]), "unless every one is long: then it is shown cut, with three dots"
a.stories["top"] = keep
a.apply({"topics": ["top", "sports", "business"]})
assert S.paper("The Wall Street Journal") == "WALL STREET JOURNAL" and S.paper("The Hill") == "THE HILL"
for b in ("stocks", "news"):
    a.apply({"bot": b, "mode": "trivia"})
    assert a.scr.build_strip(a).width > 300 and jobs(), b
W.yahoo_down = 1
a.quotes.clear()
a.apply({"stocks": ["AAPL"], "stocks_on": True, "headlines": True, "bot": "scores"})
assert jobs() == ["stk", "hl", "hl", "hl"]
assert screens.settle(a) and a.state()["quotes"]["AAPL"][1] == "278.52", "Yahoo's other address when the first one says no"
W.yahoo_down, W.google_down = 2, True
a.due.clear()
a.errors.clear()
assert screens.settle(a) and a.errors and a.stock_list(), "Yahoo away: the last prices stay for now"
assert a.stories["top"][0][1] == "NPR", "Google away: the next feed in line"
a.quotes_at -= 3700
assert a.stock_list() == []
a.apply({"mode": "stocks"})
assert a.build_plan()[0][0] == "clock", "hour-old prices are not shown as if they were new"
W.yahoo_down, W.google_down, W.market_open = 0, False, False
a.due.clear()
assert screens.settle(a) and a.stock_list()[0]["open"] is False
W.market_open, W.quiet = True, False
print("stocks and news: in the mix, switches, their own modes, bottom line, a wrong symbol, sources that fail: ok")
print("turns, switches, modes, quiet nights, bottom line, picking a game: ok")

# ---------------------------------------------------------------- 4
stage("4. big moments")


def game(lg, tid, n, o, state="in", detail="1:00 - 4th", **kw):
    t = [x for x in screens.TEAMS if x[0] == lg and x[1] == tid][0]
    s = tp_data.Side(id=tid, abbr=t[2], score=str(n), rank=kw.pop("rank", 99), home=True)
    return tp_data.Game(lg=lg, id="55", state=state, detail=detail, when=time.time() - 3600, h=s, a=tp_data.Side(id="999", abbr="OPP", score=str(o)), **kw)


def moment(lg, tid, *steps):
    a = screens.ready(leagues=[lg])
    a.boards = {}
    for g in steps:
        a.boards[lg] = [g]
        a.check_alerts()
    return [(x.word, x.kind) for x in a.alerts]


assert moment("NFL", "8", game("NFL", "8", 7, 0), game("NFL", "8", 14, 0)) == [("TOUCHDOWN", "td")]
assert moment("NFL", "8", game("NFL", "8", 7, 0), game("NFL", "8", 10, 0)) == [("FIELD GOAL", "fg")]
assert moment("NFL", "8", game("NFL", "8", 7, 0), game("NFL", "8", 8, 0)) == []
assert moment("NHL", "5", game("NHL", "5", 1, 0), game("NHL", "5", 2, 0)) == [("GOAL", "goal")]
assert moment("MLB", "6", game("MLB", "6", 1, 0), game("MLB", "6", 3, 0, play="Greene homers (24) on a fly ball to right, Torres scores.")) == [("HOME RUN", "homer")]
assert moment("MLB", "6", game("MLB", "6", 1, 0), game("MLB", "6", 5, 0, play="Greene homers to center. 3 score")) == [("GRAND SLAM", "homer")]
assert moment("MLB", "6", game("MLB", "6", 1, 0), game("MLB", "6", 2, 0, play="Torres singles.")) == [("RUN SCORES", "plain")]
assert moment("NBA", "8", game("NBA", "8", 101, 102, secs=2.1, period=4), game("NBA", "8", 104, 102, "post", "Final")) == [("BUZZER BEATER", "buzzer"), ("FINAL", "win")]
assert moment("NBA", "8", game("NBA", "8", 105, 102, secs=2.1, period=4), game("NBA", "8", 105, 104, "post", "Final")) == [("FINAL", "win")]
assert moment("NBA", "8", game("NBA", "8", 90, 102), game("NBA", "8", 91, 104, "post", "Final")) == [("FINAL", "plain")]
assert moment("NFL", "8", game("NFL", "8", 21, 0, "post", "Final")) == [], "switched on after the game: no flood"
up = [game("CBB", "127", 50, 60, detail="19:00 - 2nd Half", secs=1140, rank=7), game("CBB", "127", 60, 66, detail="3:00 - 2nd Half", secs=180, rank=7), game("CBB", "127", 70, 72, "post", "Final", rank=7)]
assert [w for w, k in moment("CBB", "127", *up) if k == "upset"] == ["UPSET ALERT", "UPSET"]
print("touchdown, field goal, goal, home run, grand slam, buzzer-beater, win, loss, upset: ok")
app.apply({"delay": 1})
app.boards["NFL"] = []
late = game("NFL", "8", 7, 0)
app.later(app.boards, "NFL", [late])
app.release()
assert app.boards["NFL"] == [], "held back"
time.sleep(1.1)
app.data_step()
assert app.boards["NFL"] == [late]
app.boards["NFL"] = []
print("TV delay: ok")

# ---------------------------------------------------------------- 5
stage("5. settings: old ones carry over, damage is repaired")
old = {"ssid": "Home", "pw": "secret-pw", "name": "ticker", "place": "49282", "town": "Somerset Center", "lat": 42.0, "lon": -84.4, "off": -18000, "mode": "sports", "bright": 60,
       "amps": 3, "tone": 2, "logo": 40, "logos": True, "teams": [["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"]], "bot": "weather", "pin": "4821", "hold": True, "sleep": [23, 7], "welcomed": True,
       "leagues": ["NFL", "NHL"], "delay": 30, "last_ip": "192.168.1.9", "unknown": 1}
c = ticker_pi.clean_cfg(old)
for k in ("ssid", "pw", "mode", "bright", "tone", "logo", "teams", "bot", "pin", "sleep", "welcomed", "leagues", "delay"):
    assert c[k] == old[k], k
assert c["amps"] == 4 and c["places"] == [["49282", "Somerset Center", 42.0, -84.4]] and "unknown" not in c
assert not any(c[k] for k in ("grid", "college_all", "detail", "standings", "rankings", "news")) and c["cards"] and c["anim"], "a gift starts simple"
v31 = dict(c, grid=True, news=True)
del v31["cfgv"]
assert ticker_pi.clean_cfg(v31)["grid"] is False, "3.1 had the extras on: 3.2 starts them off once"
assert ticker_pi.clean_cfg(dict(c, grid=True))["grid"] is True, "after that, the owner's own choice stays"
assert c["stocks_on"] and c["stocks"] == ["^GSPC", "^DJI", "^IXIC"] and c["headlines"] and c["topics"] == ["top"], "older settings gain stocks and news"
j = ticker_pi.clean_cfg(dict(c, stocks="x", topics=[5, "tech", "zzz"], stocks_on="yes"))
assert j["stocks"] == c["stocks"] and j["topics"] == ["tech"] and j["stocks_on"] is True
assert c["live"] == "full" and c["pwm_bits"] == 8, "the steady picture (what the bar ticker runs) is the usual one"
for was, v, now in ((11, 3, 8), (9, 3, 8), (9, None, 8), (7, 3, 7), (11, 4, 11), (9, 4, 9)):      # 3.10: flicker seen on the first real panel
    got = ticker_pi.clean_cfg({k: x for k, x in dict(c, pwm_bits=was, cfgv=v).items() if x is not None})
    assert got["pwm_bits"] == now and got["cfgv"] == ticker_pi.DEFAULT["cfgv"], (was, v, got["pwm_bits"])
assert ticker_pi.clean_cfg(dict(c, live="x", pick=[1]))["live"] == "line"
assert ticker_pi.clean_cfg(dict(c, amps=3))["amps"] == 3, "but the owner's own choice on the Pi stays"
d = os.environ["SBT_DATA"]
ticker_pi.save_cfg(c)
open(ticker_pi.cfg_path(), "w").write('{"mode": "spo')          # power pulled half way through a write
assert ticker_pi.load_cfg()["pin"] == "4821"
for junk in ("[]", "null", '{"teams": 5, "places": [1], "leagues": {}, "bright": "x", "sleep": [1]}', ""):
    open(ticker_pi.cfg_path(), "w").write(junk)
    assert ticker_pi.load_cfg()["bright"]
open(os.path.join(ticker_pi.BOOT, "scoreboxticker-config.json"), "w").write(json.dumps(old))
a2 = ticker_pi.App("none", 0, processes=False, wifi=False)
assert a2.cfg["pin"] == "4821" and not os.path.exists(os.path.join(ticker_pi.BOOT, "scoreboxticker-config.json"))
b = a2.cfg["bright"]
a2.apply({"bright": "abc", "teams": "x", "sleep": 5, "logo": 77, "order": "XYZ", "zone": "../../etc/passwd", "mapping": "rm -rf", "nonsense": 1, "leagues": [["x"]], "delay": None})
assert a2.cfg["bright"] == b and a2.cfg["order"] == "RGB" and a2.cfg["zone"] == "" and a2.cfg["mapping"] == "auto"
a2.apply({"teams": [["NFL", str(i), "T%d" % i, "Team", "112233", "445566"] for i in range(30)]})
assert len(a2.cfg["teams"]) == 30
# how the panel is connected: a bonnet works itself out (3.8); before that it was picked by hand
assert ticker_pi.MAPPINGS == tp_draw.MAPPINGS and ticker_pi.DEFAULT["mapping"] == "auto"
for was, v, now in (("regular", 2, "auto"), ("adafruit-hat-pwm", 2, "auto"), ("adafruit-hat", 2, "adafruit-hat"), ("regular", 3, "regular"),
                    ("adafruit-hat-pwm", 3, "adafruit-hat-pwm"), ("rm -rf", 3, "auto"), ("auto", 3, "auto")):
    got = ticker_pi.clean_cfg(dict(c, mapping=was, cfgv=v))
    assert got["mapping"] == now and got["cfgv"] == ticker_pi.DEFAULT["cfgv"], (was, v, got["mapping"])
a2.apply({"mapping": "regular"})
assert a2.cfg["mapping"] == "regular" and ticker_pi.clean_cfg(a2.cfg)["mapping"] == "regular", "jumper wires picked on the phone page stay"
a2.apply({"mapping": "auto"})


def pins(joined, broken=False):
    """A stand-in for the Pi's pinctrl: GPIO4 and GPIO18, joined by the bonnet's wire or not."""
    st = {"4": ("ip", "pu"), "18": ("ip", "pn")}
    log = []

    def run(*a):
        log.append(a)
        if broken:
            raise OSError("no pinctrl")
        if a[0] == "set":
            st[a[1]] = a[2:]
            return ""
        other = st["4" if a[1] == "18" else "18"]
        mine = st[a[1]]
        lev = mine[1] == "dh" if mine[0] == "op" else other[1] == "dh" if joined and other[0] == "op" else mine[1] == "pu"
        return "%s: %s    %s | %s // GPIO%s = %s" % (a[1], mine[0], mine[1], "hi" if lev else "lo", a[1], "input" if mine[0] == "ip" else "output")
    return run, st, log


for joined, want, name in ((True, True, "adafruit-hat-pwm"), (False, False, "adafruit-hat")):
    run, st, log = pins(joined)
    assert tp_draw.bonnet_wire(run) is want
    assert st == {"4": ("ip", "pu"), "18": ("ip", "pn")}, "both pins are let go again, so nothing pushes against the LED library"
    assert tp_draw.pick_mapping("auto", lambda: tp_draw.bonnet_wire(pins(joined)[0])) == name
run, st, log = pins(True, broken=True)
assert tp_draw.bonnet_wire(run) is None and tp_draw.pick_mapping("auto", lambda: None) == "adafruit-hat", "when it cannot tell: the way that lights up on every bonnet"
assert tp_draw.bonnet_wire(lambda *a: "18: ip    pn | hi // GPIO18 = input") is None and tp_draw.bonnet_wire(lambda *a: "") is None
assert [tp_draw.pick_mapping(m, lambda: 1 / 0) for m in tp_draw.MAPPINGS[1:]] == list(tp_draw.MAPPINGS[1:]), "a hand-picked one is used as it is, nothing is tested"
assert tp_draw.pick_mapping("nonsense", lambda: True) == "adafruit-hat-pwm" and tp_draw.pick_mapping(None, lambda: False) == "adafruit-hat"
assert a2.state()["mapping"] == "auto" and a2.state()["mapping_now"] == "", "no panels here: nothing was worked out"
print("bonnet: with the wire the smooth signal, without it the plain one, pins let go afterwards; old hand-picked settings move over")


def creep(speed, render, secs=6.0):
    """The bottom line as the Pi's loop moves it: draw (takes `render` seconds), then sleep the rest of the wait."""
    a2.apply({"speed": speed})
    a2.creep_t, a2.scroll, now, steps = 0.0, 0, 100.0, []
    while now < 100.0 + secs:
        before = int(a2.scroll)
        wait = a2.creep(now)
        steps.append(int(a2.scroll) - before)
        now += max(render + .002, wait)
    return int(a2.scroll) / secs, set(steps[40:])


assert ticker_pi.DEFAULT["speed"] == 2 and ticker_pi.clean_cfg(dict(c, speed=9))["speed"] == 2 and ticker_pi.clean_cfg(dict(c, speed=1))["speed"] == 1
a2.apply({"speed": 7})
assert a2.cfg["speed"] in ticker_pi.SPEEDS and a2.state()["speed"] == a2.cfg["speed"]
for sp, want in ticker_pi.SPEEDS.items():
    for render in (.004, .010, .022, .035, .055):                # a quick Pi, and ones that cannot keep up
        rate, kinds = creep(sp, render)
        assert len(kinds) == 1, ("the line must move the same number of dots every picture", sp, render, kinds)
        assert rate <= want * 1.02 and (render + .002 > 1 / want or rate >= want * .97), (sp, render, rate)
assert creep(1, .01)[0] < creep(2, .01)[0] < creep(3, .01)[0]


class FakeMatrix:
    """Stands in for the LED library: a swap waits for the end of a redraw, 5 ms each, now and then 8."""
    brightness = 50

    def __init__(self):
        self.n = 0

    def SetImage(self, im, *a):
        self.last = im

    def SwapOnVSync(self, c, every=1):
        self.n += 1
        self.every = every
        time.sleep(.008 if self.n % 7 == 0 else .005)
        return c


class OldMatrix(FakeMatrix):
    """An older LED library: a swap cannot be told to wait for every so-many-th redraw."""
    def SwapOnVSync(self, c):
        return FakeMatrix.SwapOnVSync(self, c)


pn = tp_draw.Panel({}, "none")
assert pn.measure() is None and a2.state()["hz"] is None, "no panel, nothing measured"
pn.m = pn.canvas = FakeMatrix()
pn.show(tp_draw.blank(), 60)
usual, slowest = pn.measure()
assert 150 <= usual <= 205 and 90 <= slowest <= 130 and slowest < usual, (usual, slowest)
pn.show(tp_draw.blank(), 60, every=3)
assert pn.m.every == 3, "a moving line goes up on every third redraw"
pn.m = pn.canvas = OldMatrix()
pn.show(tp_draw.blank(), 60, every=3)
assert pn.m.n == 1, "an older LED library still gets the picture"
# 3.13: a Pi 3 cannot keep interrupts off the LED core, so the panel is held at a steady rate, as bright as before
assert ticker_pi.DEFAULT["refresh"] == 100 and ticker_pi.DEFAULT["pwm_lsb"] == 260 and tp_draw.REFRESH == ticker_pi.REFRESH
for was, lsb, v, now in ((0, 130, 4, (100, 260)), (200, 130, 4, (100, 260)), (120, 130, 4, (120, 130)), (0, 130, 5, (0, 130)), (0, 200, 4, (0, 200)), (77, 130, 5, (100, 130))):
    got = ticker_pi.clean_cfg(dict(c, refresh=was, pwm_lsb=lsb, cfgv=v))
    assert (got["refresh"], got["pwm_lsb"]) == now and got["cfgv"] == ticker_pi.DEFAULT["cfgv"], (was, lsb, v, got["refresh"], got["pwm_lsb"])
a2.apply({"refresh": 150})
assert a2.cfg["refresh"] == 150 and "refresh" in ticker_pi.KEEP and "pwm_lsb" in ticker_pi.KEEP
a2.apply({"refresh": 33})
assert a2.cfg["refresh"] == 150
a2.apply({"refresh": 100})
real_m = a2.panel.m
a2.panel.m = object()                                        # a real panel, held at 100 redraws a second
for sp, (every, rate) in {1: (4, 25), 2: (3, 100 / 3), 3: (2, 50)}.items():
    a2.apply({"speed": sp})
    a2.creep_t, a2.scroll, now, steps = 0.0, 0, 100.0, []
    for _ in range(200):                                     # the swap lets the picture up on every `every`-th redraw: 10 ms each
        before = int(a2.scroll)
        wait = a2.creep(now)
        steps.append(int(a2.scroll) - before)
        assert a2.beat == every and abs(wait - every / 100) < 1e-9, (sp, a2.beat, wait)
        now += every / 100
    assert set(steps[5:]) == {1} and abs(a2.scroll / (now - 100.0) - rate) < 1, (sp, set(steps), a2.scroll)
a2.panel.m = real_m
a2.apply({"speed": 2})
root = tempfile.mkdtemp(prefix="sbt-calm-")
for f in ("sys/devices/system/cpu/cpufreq/policy0/scaling_governor", "sys/devices/virtual/workqueue/cpumask", "proc/irq/default_smp_affinity",
          "proc/irq/17/smp_affinity", "proc/irq/56/smp_affinity"):
    os.makedirs(os.path.dirname(os.path.join(root, f)), exist_ok=True)
    open(os.path.join(root, f), "w").write("f\n")
os.makedirs(os.path.join(root, "proc/irq/99"))               # an interrupt that cannot be moved: no file to write
done = tp_draw.calm(root + "/")
if (os.cpu_count() or 1) >= 4:
    assert open(os.path.join(root, "sys/devices/system/cpu/cpufreq/policy0/scaling_governor")).read() == "performance"
    assert open(os.path.join(root, "proc/irq/17/smp_affinity")).read() == "7" and open(os.path.join(root, "sys/devices/virtual/workqueue/cpumask")).read() == "7"
    assert len(done) == 3 and "2 interrupts" in done[2], done
assert tp_draw.calm(os.path.join(root, "nothing-here") + "/") == [], "a system without those files is left alone, quietly"
print("the panel is held at a steady rate (as bright as before), a moving line keeps step with it, the LED core is kept quiet; all measured")
# 3.14: what interrupts the LED core is counted, and a Pi 3's USB side can be switched off (off unless someone asks)
root = tempfile.mkdtemp(prefix="sbt-usb-") + "/"
PI3 = """           CPU0       CPU1       CPU2       CPU3
 13:     100000     100000     100000     %d  bcm2836-timer   1 Level     arch_timer
 35:     900000     900000     900000     %d  ARMCTRL-level  56 Edge      dwc_otg, dwc_otg_pcd, dwc_otg_hcd:usb1
 39:       5000       5000       5000     %d  ARMCTRL-level  88 Edge      mmc1
 41:          0          0          0          0  ARMCTRL-level  86 Edge      3f204000.spi
IPI0:      1000       1000       1000     %d       Rescheduling interrupts
Err:          0
"""


def sysfile(rel, text):
    os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
    open(os.path.join(root, rel), "w").write(text)


def counts(timer, usbn, mmc, ipi):
    sysfile("proc/interrupts", PI3 % (timer, usbn, mmc, ipi))


assert tp_draw.irqs(root) == {} and tp_draw.irq_rate({}, {}, 30) is None, "a system that cannot say is left alone"
counts(3000, 60000, 300, 30)
one = tp_draw.irqs(root)
assert one == {"timer": 3000, "USB": 60000, "mmc1": 300, "3f204000.spi": 0, "Rescheduling": 30}, one
counts(6000, 120000, 3900, 60)
assert tp_draw.irq_rate(one, tp_draw.irqs(root), 30) == (2221, [("USB", 2000), ("mmc1", 120), ("timer", 100)])
assert tp_draw.irq_rate(one, {"USB": 5}, 30) == (0, []), "counts that start again (a restart) are not taken for a rate"
assert tp_draw.usb_off(root) is None and tp_draw.usb_why(root) == "this is not a Raspberry Pi 3" and not tp_draw.usb(False, root)
sysfile("proc/device-tree/model", "Raspberry Pi 4 Model B Rev 1.4\x00")
assert tp_draw.usb_why(root) == "this is not a Raspberry Pi 3"
sysfile("proc/device-tree/model", "Raspberry Pi 3 Model B Plus Rev 1.3\x00")
assert tp_draw.usb_why(root) == "this system has no switch for them"
HUB = os.path.join(root, "sys/bus/usb/drivers/usb")
for f in ("bind", "unbind"):
    sysfile("sys/bus/usb/drivers/usb/" + f, "")
os.mkdir(os.path.join(HUB, "1-1"))
sysfile("sys/class/net/eth0/carrier", "1\n")
os.makedirs(os.path.join(root, "sys/class/net/end0/carrier"))          # a socket that cannot be read: no cable there
assert tp_draw.usb_off(root) is False and tp_draw.usb_why(root) == "a network cable is plugged in"
sysfile("sys/class/net/eth0/carrier", "0\n")
assert tp_draw.usb_why(root) == ""
real_usb, real_sleep = tp_draw.usb, tp_draw.time.sleep
tp_draw.time.sleep = lambda s: None
assert not tp_draw.usb(False, root) and open(os.path.join(HUB, "unbind")).read() == "1-1", "asked, and the kernel did not do it: that is a no"
assert tp_draw.usb(True, root), "already on"
tp_draw.time.sleep = real_sleep
calls, stuck = [], []


def fake_usb(on, r="/"):
    """The kernel's side of it: the hub's entry goes when it is switched off and comes back when it is switched on."""
    calls.append(on)
    here = os.path.join(r, "sys/bus/usb/drivers/usb/1-1")
    if not stuck:
        if on and not os.path.exists(here):
            os.mkdir(here)
        elif not on and os.path.exists(here):
            os.rmdir(here)
    return tp_draw.usb_off(r) == (not on)


tp_draw.usb = fake_usb
MARK = a2.usb_mark()
up, a2.up = a2.up, lambda: 999
a2.leds, a2.sysroot, a2.ip, a2.setup, a2.confirmed, a2.proven = True, root, "192.168.1.5", False, True, False
assert "quiet" not in ticker_pi.KEEP
assert ticker_pi.clean_cfg(dict(c, cfgv=6, quiet="yes"))["quiet"] is True, "a damaged setting goes back to the usual"
assert ticker_pi.clean_cfg(dict(c, cfgv=6, quiet=True))["quiet"] is True and ticker_pi.clean_cfg(dict(c, cfgv=6, quiet=0))["quiet"] is True
# 3.16: ON, after the first real Pi 3B+ showed it was the cure.  Turned on once for every ticker (one that had it off under
# 3.14 / 3.15, one from before there was such a thing); from then on it is theirs to turn off.
assert ticker_pi.DEFAULT["quiet"] is True and ticker_pi.DEFAULT["cfgv"] >= 6 and ticker_pi.fresh()["quiet"] is True
was = ticker_pi.clean_cfg(dict(c, cfgv=5, quiet=False))
assert was["quiet"] is True and was["cfgv"] == ticker_pi.DEFAULT["cfgv"]
older = dict(c, cfgv=4)
older.pop("quiet", None)
assert ticker_pi.clean_cfg(older)["quiet"] is True
assert ticker_pi.clean_cfg(dict(c, cfgv=6, quiet=False))["quiet"] is False, "someone who turned it off keeps it off"
a2.apply({"quiet": False})                                   # start from off, to walk through all of it
seen = {"t": 1000.0, "n": [3000, 60000, 300, 30]}


def at(t):
    """The Pi at time t: the clock, the Wi-Fi chip and the cores go on interrupting; the USB chip only while it is on."""
    dt = int(t - seen["t"])
    for i, rate in enumerate((100, 0 if tp_draw.usb_off(root) else 2000, 120, 1)):
        seen["n"][i] += rate * dt
    seen["t"] = t
    counts(*seen["n"])
    a2.hush(t)


at(1000.0)
assert a2.irq is None and not calls and not os.path.exists(MARK)
at(1003.0)                                                   # too soon: it looks every 5 seconds
at(1030.0)
assert a2.irq == (2221, [("USB", 2000), ("mmc1", 120), ("timer", 100)]) and not calls, a2.irq
assert "interrupted 2221 times a second (USB 2000, mmc1 120, timer 100)" in a2.status() and "sockets" not in a2.status()
assert a2.state()["irq"][0] == 2221 and a2.state()["usb_off"] is False
a2.apply({"quiet": True})
a2.up = lambda: 100                                          # a NEW version, still on trial: not until this start has proved
at(1032.0)                                                   # itself, so a ticker that stops over it is not taken for a bad update
a2.up, a2.confirmed = (lambda: 999), False
at(1040.0)
assert not calls and not os.path.exists(MARK) and a2.cfg["quiet"] is True
a2.confirmed = True
sysfile("sys/class/net/eth0/carrier", "1\n")                 # a cable doing the work: never
at(1050.0)
assert not calls and "left on: a network cable is plugged in" in a2.status() and a2.state()["usb_note"].endswith("plugged in.")
sysfile("sys/class/net/eth0/carrier", "0\n")
a2.ip = None                                                 # no Wi-Fi: never
at(1060.0)
assert not calls and "left on: the ticker is not on Wi-Fi" in a2.status()
a2.ip = "192.168.1.5"
at(1070.0)
assert calls == [False] and a2.usb_off and tp_draw.usb_off(root) and os.path.exists(MARK) and a2.irq_was == 2221 and a2.irq is None
assert "sockets are off (2221 a second before)" in a2.status() and "left on" not in a2.status()
at(1075.0)
at(1105.0)
assert a2.irq == (221, [("mmc1", 120), ("timer", 100), ("Rescheduling", 1)]) and a2.state()["irq_was"] == 2221, a2.irq
assert os.path.exists(MARK), "not a keeper until two minutes have gone by"
at(1195.0)
assert not os.path.exists(MARK) and a2.usb_off and calls == [False]
a2.net_ok = 1200.0 - 200                                     # the Wi-Fi goes: the sockets come back, for a cable ...
at(1200.0)
assert calls == [False, True] and not a2.usb_off and not tp_draw.usb_off(root) and not a2.usb_wait and a2.cfg["quiet"] is True
assert "back on while the Wi-Fi is away" in a2.status()
at(1210.0)
a2.net_ok = 1250.0                                           # ... it is back, but may be coming and going: not yet ...
at(1250.0)
assert calls == [False, True]
a2.net_ok = 1330.0                                           # ... and two minutes on they go off again, by themselves
at(1330.0)
assert calls == [False, True, False] and a2.usb_off and os.path.exists(MARK) and a2.usb_note == "" and "sockets are off" in a2.status()
a2.apply({"quiet": False})                                   # switched off from the phone
at(1331.0)
assert calls == [False, True, False, True] and not a2.usb_off and not tp_draw.usb_off(root) and not os.path.exists(MARK)
at(1400.0)
assert len(calls) == 4 and a2.cfg["quiet"] is False
os.rmdir(os.path.join(HUB, "1-1"))                           # the program starts again with the sockets already off:
a2.apply({"quiet": True})                                    # nothing to do, and nothing to prove
a2.net_ok = 1500.0
at(1500.0)
assert len(calls) == 4 and a2.usb_off and a2.irq_was is None and not os.path.exists(MARK)
a2.up = lambda: 60                                           # ... and it is given time to find its Wi-Fi first
a2.usb_off, a2.ip = False, None
at(1510.0)
assert len(calls) == 4 and a2.usb_off
a2.up, a2.ip = (lambda: 999), "192.168.1.5"
a2.apply({"quiet": False})
at(1520.0)
assert calls[-1] is True and len(calls) == 5 and not tp_draw.usb_off(root)
a2.proven = True                                             # a version that has run before (every start but the first after
a2.apply({"quiet": True})                                    # an update): no waiting, so a ticker that is plugged in is steady
a2.net_ok = 1600.0                                           # within half a minute
a2.up = lambda: 10
at(1600.0)
assert len(calls) == 5
a2.up, a2.net_ok = (lambda: 30), 1606.0
at(1606.0)
assert calls[5:] == [False] and a2.usb_off and a2.irq_was is None and os.path.exists(MARK)
assert "sockets are off. " in a2.status() and "before" not in a2.status()
a2.up = lambda: 999
a2.apply({"quiet": False})
at(1610.0)
assert calls[6:] == [True] and not os.path.exists(MARK)
a2.proven = False
stuck.append(1)                                              # the kernel will not do it: said so, not tried over and over
a2.apply({"quiet": True})
a2.net_ok = 1700.0
at(1700.0)
a2.net_ok = 1800.0
at(1800.0)
a2.net_ok = 1900.0
at(1900.0)
assert calls[7:] == [False, True] and not a2.usb_off and a2.usb_wait and not os.path.exists(MARK) and "could not be switched off" in a2.status()
stuck.clear()
sysfile("proc/device-tree/model", "Raspberry Pi 4 Model B Rev 1.4\x00")
a2.apply({"quiet": True})                                    # not a Pi 3 (it is on for everyone now): nothing to do, nothing said
a2.net_ok = 2000.0
at(2000.0)
at(2040.0)
assert len(calls) == 9 and a2.usb_wait and "sockets" not in a2.status()
sysfile("proc/device-tree/model", "Raspberry Pi 3 Model B Plus Rev 1.3\x00")
real_irqs, tp_draw.irqs = tp_draw.irqs, lambda r="/": 1 / 0      # whatever goes wrong in there, the ticker carries on without it
a2.irq_due = 0.0
at(2050.0)
assert a2.leds is False and len(calls) == 9
tp_draw.irqs = real_irqs
a2.leds = True
at(2060.0)
a2.leds = False                                              # no real panel (a desk, the emulator): none of it
a2.apply({"quiet": True})
at(2100.0)
assert len(calls) == 9
a2.apply({"quiet": False})
a2.up = up
tp_draw.usb = real_usb
# the ticker stopped within two minutes of switching them off (it hung, or the plug was pulled): the switch is off again
keep = dict(a2.cfg)
a2.cfg["quiet"] = True
ticker_pi.save_cfg(a2.cfg)
open(MARK, "w").write("3.14")
a3 = ticker_pi.App("none", 0, processes=False, wifi=False)
assert a3.cfg["quiet"] is False and ticker_pi.load_cfg()["quiet"] is False and not os.path.exists(MARK)
assert "turned itself off" in a3.status() and a3.leds is False
a3.cfg["quiet"] = True                                       # an ordinary stop is not that
ticker_pi.save_cfg(a3.cfg)
a3.mark(True)
a3.quit = True
a3.go_online = lambda: None
a3.run()
assert not os.path.exists(MARK)
a4 = ticker_pi.App("none", 0, processes=False, wifi=False)
assert a4.cfg["quiet"] is True and "turned itself off" not in a4.status()
a2.cfg.update(keep)
ticker_pi.save_cfg(a2.cfg)
print("what interrupts the LED core is counted; a Pi 3's USB side goes off only when asked, on Wi-Fi, once proven, and undoes itself")
# 3.15: the core set aside for the LEDs is recognised however the start-up line spells it, and Status names the kernel
SA = ticker_pi.set_aside
assert SA("console=tty1 root=PARTUUID=1-02 rootwait isolcpus=3") and SA("overlayroot=tmpfs isolcpus=3 quiet")
assert SA("root=x isolcpus=domain,managed_irq,3 nohz_full=3 rcu_nocbs=3 irqaffinity=0,1,2"), "the line Andrew was given on Dec 22"
assert SA("root=x isolcpus=domain,managed_irq,2,3 nohz_full=2,3 rcu_nocbs=2,3 irqaffinity=0,1 idle=poll"), "the LED library guide's line"
assert SA("isolcpus=2-3") and SA("isolcpus=1,3") and SA("isolcpus=managed_irq,0-3")
assert not SA("root=x rootwait") and not SA("isolcpus=2") and not SA("isolcpus=0-2") and not SA("isolcpus=domain,managed_irq,1,2 nohz_full=3")
assert not SA("isolcpus=") and not SA("isolcpus=domain") and not SA("xisolcpus=3") and not SA("isolcpus=13") and not SA("isolcpus=30-31")
assert "The Pi's kernel is" not in a2.status(), "only where there are real LEDs"
a2.leds = True
assert "The Pi's kernel is %s. " % os.uname().release in a2.status()
a2.leds = False
print("the LED core is recognised in every spelling of the start-up line; Status names the kernel")
# 3.18: seen on Andrew's panel: on a team's NEXT UP list a game this week ("TUE 8:00 PM") ran into the team beside it
# ("VS PENNUE 8:00 PM"), and the team card's "NO GAME SCHEDULED YET" ran off both ends
TS = a2.scr
assert [TS.brief(x) for x in ("TUE 8:00 PM", "8:30 PM", "WED 10:00 PM", "12:05 AM", "JAN 2", "TBD", "SAT TBD", "POSTPONED")] == [
    "TUE 8PM", "8:30PM", "WED 10PM", "12:05AM", "JAN 2", "TBD", "SAT TBD", "POSTPONED"]
assert TS.brief("8:30 PM", True) == "8:30P" and TS.brief("TUE 8:00 PM", True) == "TUE 8PM" and TS.brief("JAN 2", True) == "JAN 2"
assert TS.sched_fit([("VS PENN", "TUE 8:00 PM"), ("AT #20 NEB", "JAN 2"), ("VS WASH", "JAN 5")], 104) == (
    "b13", [("VS PENN", "TUE 8PM"), ("AT #20 NEB", "JAN 2"), ("VS WASH", "JAN 5")]), "his list: the usual letters, the time said briefly"
assert TS.sched_fit([("VS GB", "SUN 1:00 PM"), ("AT CHI", "JAN 4")], 104) == ("b13", [("VS GB", "SUN 1:00 PM"), ("AT CHI", "JAN 4")]), "room: nothing changes"
whos = ["VS GB", "AT CHI", "VS PENN", "AT #20 NEB", "VS #3 MICH", "AT #25 WASH", "VS #12 SDSU", "AT #24 MISS ST", "VS MSU"]
whens = ["7:15 PM", "TUE 8:00 PM", "WED 10:30 PM", "SAT 12:30 PM", "SUN 1:00 PM", "JAN 2", "DEC 31", "TBD", "SAT TBD", "POSTPONED", "CANCELED"]
small = 0
for who in whos:
    for when in whens:
        for other in (("VS GB", "JAN 4"), ("AT #25 WASH", "SAT 12:30 PM")):
            f, out = TS.sched_fit([(who, when), other], 104)
            assert all(TS.width(x, f) + 5 + TS.width(y, f) <= 104 for x, y in out), (who, when, f, out)      # never run together
            assert out[0][0] == who or f == "s10", "nobody's name is cut while smaller letters would do"
            small += f != "b13"
assert small < len(whos) * len(whens) * 2 * .75
G2 = [g for v in app.boards.values() for g in v if hasattr(g, "a") and g.state == "pre"][:3]
assert len(G2) == 3
G2 = [copy.copy(g) for g in G2]
for i, g in enumerate(G2):
    g.when, g.off, g.tbd = time.time() + 86400 * (i + 1) + 600, "", False          # this week: a day and a time, the widest kind
t0 = [G2[0].lg, G2[0].h.id, G2[0].h.abbr, "Michigan St", "18453b", "ffffff"]
for g in G2:
    g.lg, g.h = t0[0], G2[0].h
im = TS.team_sched(app, t0, G2)
for y0 in (13, 30, 47):
    cols = [x for x in range(23, 128) if any(im.getpixel((x, y)) != (0, 0, 0) for y in range(y0 + 2, y0 + 15))]
    gap = max(b - c for c, b in zip(cols, cols[1:]))
    assert cols and gap >= 4, ("who and when have run together", y0, gap)
real_next, app.next_game = app.next_game, lambda t: None
im = TS.team_card(app, ["CFB", "127", "MSU", "Michigan St", "18453b", "ffffff"])
app.next_game = real_next
lit = [x for x in range(128) if any(im.getpixel((x, y)) != (0, 0, 0) for y in range(47, 64))]
assert lit and lit[0] >= 2 and lit[-1] <= 125, ("the card's last line runs off the panel", lit[0], lit[-1])
print("a team's NEXT UP list never runs who into when; the team card's last line fits")
# 3.19: a team whose season is over has no card, no NEXT UP and no row in MY TEAMS until it has a game again
t9 = list(app.cfg["teams"][0])
k9 = t9[0] + t9[1]
kept9 = (app.nexts.get(k9), app.last.get(k9), app.my_game)
now9 = time.time()


def game9(days):
    g = copy.copy(G2[0])
    g.when, g.state, g.off = now9 + days * 86400, "pre" if days > 0 else "post", ""
    return g


def shown9():
    seen = [x for group in app.extras() for x in group]
    return any(x[0] in ("card", "sched") and list(x[1][:2]) == t9[:2] for x in seen), sum(1 for t in app.cfg["teams"] if app.tstats.get(t[0] + t[1]) and app.in_season(t))


cards9, app.cfg["cards"] = app.cfg["cards"], True
assert k9 in app.tstats and app.in_season(t9) and shown9()[0], "as the stand-in has it: in season, and shown"
all9 = shown9()[1]
pages9 = TS.teams_pages(app)
app.my_game = lambda t, real=kept9[2]: None if t[:2] == t9[:2] else real(t)
app.nexts[k9] = []
app.last.pop(k9, None)
assert not app.in_season(t9) and shown9() == (False, all9 - 1), "nothing played lately and nothing to come: not shown"
assert TS.teams_pages(app) == max(1, (all9 - 1 + 3) // 4) <= pages9
app.last[k9] = game9(-30)
assert not app.in_season(t9), "its last game was a month ago"
app.last[k9] = game9(-2)
assert app.in_season(t9) and shown9()[0], "it played the day before yesterday: the result is still worth a card"
app.last[k9] = game9(-30)
app.nexts[k9] = [game9(60)]
assert not app.in_season(t9), "next season's opener, two months off, does not bring it back yet"
app.nexts[k9] = [game9(60), game9(20)]
assert app.in_season(t9) and shown9()[0], "a game within five weeks (a bowl, the opener in August) does"
app.nexts[k9] = [game9(-.05)]
assert app.in_season(t9), "a game that started an hour ago still counts"
app.nexts[k9], app.my_game = [], lambda t, real=kept9[2]: (G2[0] if t[:2] == t9[:2] else real(t))
G2[0].state = "in"
assert app.in_season(t9), "playing now"
G2[0].state = "pre"
app.my_game = kept9[2]
app.nexts[k9] = kept9[0]
if kept9[1] is not None:
    app.last[k9] = kept9[1]
else:
    app.last.pop(k9, None)
assert shown9() == (True, all9)
app.cfg["cards"] = cards9
print("a team with nothing left to play is left off the screens until it has a game")
# 3.19: "With a bottom line" puts it under the games too, whatever the logos were set to (before, big logos quietly kept
# games full screen, and the switch looked broken); the two settings keep each other honest
assert ticker_pi.DEFAULT["logo"] == 40 and ticker_pi.DEFAULT["layout"] == "line" and ticker_pi.fresh()["logo"] == 40
assert ticker_pi.clean_cfg(dict(c, cfgv=6, layout="line", logo=48))["logo"] == 40, "a ticker from before: the setting now says what the panel shows"
assert ticker_pi.clean_cfg(dict(c, cfgv=6, layout="full", logo=48))["logo"] == 48 and ticker_pi.clean_cfg(dict(c, cfgv=6, layout="line", logo=0))["logo"] == 0
assert ticker_pi.clean_cfg(dict(c, cfgv=7, layout="line", logo=48))["logo"] == 48, "only once"
kept19 = {k: app.cfg[k] for k in ("layout", "logo", "logos", "bots", "mode", "live")}
app.apply({"layout": "line", "logo": 40, "bots": ["scores"], "mode": "sports", "live": "turns"})
app.apply({"logo": 48})
assert app.cfg["layout"] == "full" and app.cfg["logo"] == 48, "big logos fill the screen: Screen goes to Full screen with them"
app.apply({"layout": "line"})
assert app.cfg["logo"] == 40 and app.cfg["layout"] == "line", "a bottom line: the logos make room"
app.apply({"layout": "full"})
assert app.cfg["logo"] == 40, "full screen with medium logos is theirs to choose"
app.apply({"logo": 0, "layout": "line"})
assert app.cfg["logo"] == 0 and app.cfg["layout"] == "line"
drawn19 = []
real_bottom, app.scr.bottom = app.scr.bottom, lambda *a: drawn19.append(1)
real_sports, app.scr.sports = app.scr.sports, lambda ap, g, size=None: (drawn19.append(size), real_sports(ap, g, size))[1]
game19 = next(g for v in app.boards.values() for g in v if hasattr(g, "a") and g.state == "in")
for lay, logo, want in (("line", 40, [40, 1]), ("line", 0, [40, 1]), ("full", 48, [None]), ("full", 40, [None])):
    app.cfg["layout"], app.cfg["logo"], app.cfg["logos"] = lay, logo, logo != 0
    app.plan, app.cur, app.replan, app.msg, app.link_until, app.alerts, app.test_until, app.setup = [("sports", game19, 5)], None, False, None, 0, [], 0, False
    del drawn19[:]
    app.step(time.monotonic())
    assert drawn19 == want, (lay, logo, drawn19)
app.cfg["layout"], app.cfg["logo"] = "line", 48          # (cannot be set any more; if it were, the bottom line still wins)
app.plan, app.cur, app.replan, app.msg, app.link_until, app.alerts, app.test_until, app.setup = [("sports", game19, 5)], None, False, None, 0, [], 0, False
del drawn19[:]
app.step(time.monotonic())
assert drawn19 == [40, 1]
app.scr.bottom, app.scr.sports = real_bottom, real_sports
app.cur, app.plan = None, []
app.apply(kept19)
print("the bottom line runs under the games whenever it is asked for; logo size and screen layout keep each other honest")
a2.apply({"speed": 2})
print("bottom line: slow, normal and fast; always whole dots and the same step every picture, also on a Pi that cannot keep up")
errs = []


def hammer():
    try:
        for _ in range(40):
            ticker_pi.save_cfg(a2.cfg)
    except Exception as e:
        errs.append(e)


th = [threading.Thread(target=hammer) for _ in range(4)]
[x.start() for x in th], [x.join() for x in th]
assert not errs, errs
a2.quit = False
real_save, ticker_pi.save_cfg = ticker_pi.save_cfg, lambda c: 1 / 0
a2.dirty = 1
a2.restart_soon()
time.sleep(2)
ticker_pi.save_cfg = real_save
assert a2.quit, "a failed save never leaves it stuck on RESTARTING"
a2.quit, a2.last_ok, a2.t0 = False, time.monotonic() - 9999, time.monotonic() - 9999
a2.look_after()
assert not a2.quit, "internet down from the start: no restarting over and over"
a2.got_any = True
a2.look_after()
assert a2.quit, "it worked earlier and stopped for 45 minutes: one restart"
a2.quit, a2.confirmed = False, False
seen = []
import tp_update as tu                                       # noqa: E402
real_confirm, tu.confirm = tu.confirm, lambda d, v: seen.append(v)
a2.t0, a2.cur, a2.msg = time.monotonic() - 200, None, [("X", (255, 255, 255))]
real_step = a2.step
a2.step = lambda now: (setattr(a2, "quit", True), real_step(now))[1]
a2.render_loop()
tu.confirm = real_confirm
assert a2.confirmed and seen == [ticker_pi.VERSION], "a version is proven by running, even while it waits in setup mode"
a2.nets = ["Smith Family ", "Other"]
a2.restart_soon = lambda **k: None
assert a2.save_wifi({"ssid": "Smith Family ", "pw": "", "pin": "1234"}) and a2.cfg["ssid"] == "Smith Family ", "a name from the list stays exact"
assert a2.save_wifi({"ssid": " Typed Name ", "pw": "", "pin": "1234"}) and a2.cfg["ssid"] == "Typed Name"
# 3.20: a PIN is theirs to choose ("give the option to put a pin in, not mandate a pin").  None typed: no PIN, and a PIN from
# an earlier owner (the card came from another house) goes with it
assert a2.cfg["pin"] == "1234"
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": ""}) and a2.cfg["pin"] == "", "left empty: no PIN"
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": "9876"}) and a2.cfg["pin"] == "9876"
assert a2.save_wifi({"ssid": "Typed Name", "pw": ""}) and a2.cfg["pin"] == "", "not sent at all: no PIN"
for bad in ("12", "12345", "abcd", "12 4", "1234 5"):
    assert not a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": bad}) and a2.cfg["pin"] == "", bad
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": " 4821 "}) and a2.cfg["pin"] == "4821"
# 3.20: "after new wifi, update as well".  A Wi-Fi typed into the setup page leaves a mark; the first time the ticker is online on
# it, it looks for an update there and then, once
assert ticker_pi.DEFAULT["wifi_new"] is False and ticker_pi.fresh()["wifi_new"] is False and a2.cfg["wifi_new"] is True
assert ticker_pi.clean_cfg(dict(a2.cfg, wifi_new="yes"))["wifi_new"] is False and ticker_pi.clean_cfg(dict(a2.cfg))["wifi_new"] is True
looks = []
def fake_check(data, version, say, _l=looks):
    _l.append(version)
    return _l.plan.pop(0) if _l.plan else ("up to date", False)
class Looks(list):
    plan = []
looks = Looks()
fake_check.__defaults__ = (looks,)
real_check, tu.check = tu.check, fake_check
def looked(n, secs=3):
    end = time.monotonic() + secs
    while time.monotonic() < end and (len(looks) < n or a2.upd_lock.locked()):
        time.sleep(.02)
    return len(looks)
a2.quit, a2.msg, a2.upd_now, a2.upd_day = False, None, False, a2.local()[:3]
a2.last_ok = time.monotonic()
a2.t0 = time.monotonic() - 30
a2.got_any, a2.proven, a2.confirmed = False, True, False
a2.look_after()
assert a2.cfg["wifi_new"] is True and looked(1, .3) == 0, "nothing downloaded yet: the internet is not known to work, so it waits"
a2.got_any, a2.proven = True, False
a2.look_after()
assert a2.cfg["wifi_new"] is True and looked(1, .3) == 0, "a new version still on trial: not yet (the night's rule)"
a2.confirmed = True
a2.look_after()
assert looked(1) == 1 and a2.cfg["wifi_new"] is False, "online on the new Wi-Fi: one look, and the mark is gone before it"
assert ticker_pi.load_cfg()["wifi_new"] is False, "the mark is gone on the card too: a version that will not start cannot make this loop"
assert a2.upd_state.startswith("Up to date (checked") and not a2.quit and a2.msg is None
a2.look_after(); a2.look_after()
assert looked(2, .4) == 1, "once"
# a newer version is there: installed, and the ticker starts over into it
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": ""}) and a2.cfg["wifi_new"] is True
a2.proven, a2.confirmed = True, False                        # a version that has run before does not wait its two minutes again
looks.plan = [("installed 9.9, restarting", True)]
real_sleep = time.sleep
a2.look_after()
assert looked(2) == 2
end = time.monotonic() + 4
while not a2.quit and time.monotonic() < end:
    time.sleep(.05)
assert a2.quit and a2.upd_state.startswith("Installed 9.9, restarting") and a2.cfg["wifi_new"] is False
a2.quit = False
# the router's internet is not quite there on the first look: twice more, a minute apart (quicker here), then the night has it
real_update = a2.update
a2.update = lambda asked, tries=1, gap=60: real_update(asked, tries, .05)
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": ""})
looks.plan = [("could not reach GitHub (timed out)", False), ("download stopped, will try again (x)", False), ("up to date", False)]
a2.look_after()
assert looked(5) == 5 and a2.upd_state.startswith("Up to date") and not a2.quit
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": ""})
looks.plan = [("could not reach GitHub (timed out)", False)] * 5
a2.look_after()
assert looked(8) == 8 and looked(9, .5) == 8 and a2.upd_state.startswith("Could not reach GitHub") and looks.plan, "three tries, no more"
looks.plan = []
# "REFUSED" and "up to date" are answers, not failures: no second try
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": ""})
looks.plan = [("REFUSED: the update is not signed by your key", False)]
a2.look_after()
assert looked(9) == 9 and looked(10, .4) == 9 and a2.upd_state.startswith("REFUSED")
# updates switched off by the owner: the mark goes, nothing is fetched
assert a2.save_wifi({"ssid": "Typed Name", "pw": "", "pin": ""})
a2.cfg["auto_update"] = False
a2.look_after()
assert a2.cfg["wifi_new"] is False and looked(10, .4) == 9, "automatic updates off: it does not look"
a2.cfg["auto_update"] = True
# two looks never run at once (a tap on "Check for an update now" during one)
a2.upd_lock.acquire()
a2.update(True)
assert len(looks) == 9
a2.upd_lock.release()
a2.update(True)
assert len(looks) == 10
a2.update = real_update
tu.check = real_check
print("after a new Wi-Fi it looks for an update once, tries again if the internet is not there yet, never loops: ok")
print("old settings, half-written files, junk, 30 teams, saves at once, a stuck restart, no internet, version proven: ok")

# ---------------------------------------------------------------- 6
stage("6. Wi-Fi profile and the setup page")
t = tp_net.profile("Caf\u00e9; it's: mine", " pass\\word ")
assert "ssid=67;97;102;195;169;59;32;" in t and "psk=\\spass\\\\word\\s" in t, t
assert "wifi-security" not in tp_net.profile("Open", "") and tp_net.split(r"70:My\:Net") == ["70", "My:Net"]
assert "\n[evil]" not in tp_net.profile("x", "abcdefgh\n[evil]")
tp_net.save_home(d, "Home", "secret-pw")
assert os.stat(os.path.join(d, "nm", "sbt-home.nmconnection")).st_mode & 0o777 == 0o600
import tp_web                                                # noqa: E402
s = screens.ready()
s.cfg["pin"] = ""
s.setup, s.nets, s.ip = True, ["HomeWiFi", "Neighbor"], "192.168.4.1"
s.restart_soon = lambda **k: setattr(s, "restarted", True)
web = tp_web.Web(s, 0)
assert json.loads(http(web.port, "/scan")[1]) == ["HomeWiFi", "Neighbor"]


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *x):
        return None


try:
    urllib.request.build_opener(Stay).open("http://127.0.0.1:%d/generate_204" % web.port)
    raise SystemExit("should redirect")
except urllib.error.HTTPError as e:
    assert e.code == 302 and e.headers["Location"] == "http://192.168.4.1/"
assert http(web.port, "/s")[0] != 200 or b"teams" not in http(web.port, "/s")[1], "settings are not on the setup network"
for bad in ({"ssid": "", "pin": "1234"}, {"ssid": "x", "pin": "12"}, {"ssid": "x", "pin": "1234", "pw": "short"}, {"ssid": "x", "pin": "\u0661\u0662\u0663\u0664"}):
    assert json.loads(http(web.port, "/wifi", bad)[1]) == {"ok": False}, bad
assert json.loads(http(web.port, "/wifi", {"ssid": "HomeWiFi", "pw": "secret-pw", "pin": "4821", "place": "49282", "tz": -18000, "zone": "America/Detroit"})[1]) == {"ok": True}
assert s.cfg["ssid"] == "HomeWiFi" and s.cfg["pin"] == "4821" and s.cfg["zone"] == "America/Detroit" and s.restarted
web.srv.shutdown()
print("odd names and passwords, pop-up redirect, bad entries, saving: ok")

# ---------------------------------------------------------------- 7
stage("7. phone page: PIN, settings, picker, copying an old ticker")
s = screens.ready()
s.cfg["pin"] = "4821"
s.ip = "10.9.9.9"
web = tp_web.Web(s, 0)
P = web.port
assert http(P, "/")[0] == 200 and http(P, "/icon.png")[0] == 200
for path in ("/s", "/teams?lg=NFL", "/frame.png"):
    assert http(P, path)[:2] == (403, b"PIN")
assert http(P, "/set", {"mode": "trivia"}, "0000")[1] == b"PIN" and s.cfg["mode"] == "mix"
st = json.loads(http(P, "/s", pin="4821")[1])
for k in ("v", "name", "mode", "bright", "tone", "amps", "logo", "logos", "alerts", "bot", "bot_all", "hold", "delay", "places", "welcomed", "setup_lock", "place", "town", "teams", "leagues", "all",
          "cats", "cats_off", "sleep", "order", "ip", "busy", "night", "note", "note_until", "upsets", "wxwarn", "auto_update", "status", "update",
          "stocks_on", "stocks", "quotes", "stocks_bad", "headlines", "topics", "all_topics"):
    assert k in st, "the small board's page data has " + k
assert "pw" not in st and "ssid" not in st and "pin" not in st
assert json.loads(http(P, "/set", {"mode": "trivia", "grid": False}, "4821")[1])["grid"] is False
nhl = os.path.join(d, "teams", "NHL.txt")
if os.path.exists(nhl):
    os.remove(nhl)
assert http(P, "/teams?lg=NHL", pin="4821")[1] == b"WAIT" and http(P, "/teams?lg=../../x", pin="4821")[1] == b"NO"
screens.settle(s)
assert b"DET|" in http(P, "/teams?lg=NHL", pin="4821")[1]
assert http(P, "/frame.png", pin="4821")[1][:4] == b"\x89PNG"
s.action("alert")
assert s.alerts
assert json.loads(http(P, "/do", {"a": "nonsense"}, "4821")[1]) == {"ok": False}
assert http(P, "/set", {"note": "x" * 70000}, "4821")[0] == 413
for ip, why in (("8.8.8.8", "not another"), ("127.0.0.1", "not another"), ("x; ls", "not an address"), ("10.9.9.9", "not another")):
    assert why in s.copy_from(ip, "")["why"]
real_open = urllib.request.OpenerDirector.open


class Old:
    def read(self, n):
        return json.dumps({"mode": "sports", "teams": [["NHL", "5", "DET", "Red Wings", "e30526", "ffffff"]], "places": [["49201", "Jackson"]], "bright": 55, "pin": "9", "order": "BGR"}).encode()


urllib.request.OpenerDirector.open = lambda self, r, timeout=None: Old()
try:
    assert s.copy_from("192.168.1.77", "1111") == {"ok": True, "teams": 1}
finally:
    urllib.request.OpenerDirector.open = real_open
assert s.cfg["mode"] == "sports" and s.cfg["places"][0][0] == "49201" and s.cfg["pin"] == "4821" and s.cfg["order"] == "RGB"
t0 = time.time()
th = [threading.Thread(target=http, args=(P, "/s", None, "0001")) for _ in range(9)]
[x.start() for x in th], [x.join() for x in th]
http(P, "/s", pin="0002")
assert http(P, "/s", pin="4821")[1] == b"LOCKED", "ten wrong PINs lock it for five minutes"
web.srv.shutdown()
print("PIN, lock, settings, team picker, live picture, copying: ok")

# ---------------------------------------------------------------- 8
stage("8. updates: signed only, and a bad one is undone")
try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError:
    rsa = None
    print("skipped (needs the cryptography package)")
if rsa:
    import release
    data = tempfile.mkdtemp()

    def key():
        k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        p = tempfile.mktemp(suffix=".pem")
        open(p, "wb").write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        return p, k.public_key().public_numbers().n
    good, n = key()
    other, _ = key()
    real_n, tp_update.N = tp_update.N, n                     # a throwaway key stands in for Andrew's
    src = tempfile.mkdtemp()
    shutil.copytree(PI, src + "/pi", ignore=shutil.ignore_patterns("test", "__pycache__", "release")), shutil.copytree(ROOT + "/board", src + "/board")
    code = open(src + "/pi/ticker_pi.py").read()
    open(src + "/pi/ticker_pi.py", "w").write(re.sub(r'^VERSION = .*', 'VERSION = "9.9"', code, flags=re.M))

    def publish(version="9.9", keyp=good, tamper=None, kind=None):
        m = release.manifest("c0ffee1", version, src)
        if kind:
            m = m.replace(b'"kind":"pi"', kind)
        W.release = {"main/pi/release/manifest.json": m, "main/pi/release/manifest.sig": release.sign(m, keyp).encode()}
        for x in release.names(src):
            W.release["c0ffee1/" + x] = open(os.path.join(src, x), "rb").read()
        if tamper:
            W.release["c0ffee1/" + tamper] += b"\nimport evil\n"
    chk = lambda: tp_update.check(data, ticker_pi.VERSION)
    assert chk()[0].startswith("no update has been published")
    publish(version="1.0")
    assert chk() == ("up to date", False)
    publish(keyp=other)
    assert "not signed" in chk()[0]
    publish(tamper="pi/ticker_pi.py")
    assert "did not match" in chk()[0] and not os.path.exists(data + "/app/9.9")
    publish(kind=b'"kind":"board"')
    assert "not for this kind" in chk()[0]
    m = open(ROOT + "/release/manifest.json", "rb").read()   # the small board's own, truly signed release
    W.release = {"main/pi/release/manifest.json": m, "main/pi/release/manifest.sig": open(ROOT + "/release/manifest.sig", "rb").read()}
    tp_update.N = real_n
    assert "not for this kind" in chk()[0], "Andrew's real signature is recognised, and that release is for the other ticker"
    tp_update.N = n
    publish()
    r = chk()
    assert r == ("installed 9.9, restarting", True), r

    def boot():
        out = subprocess.run([sys.executable, "-c", "import sys;sys.path.insert(0,%r);import boot;print('RUN',boot.pick())" % PI], env=dict(os.environ, SBT_DATA=data), capture_output=True, text=True).stdout
        return out.strip().split("RUN ")[-1]
    new = data + "/app/9.9/pi/ticker_pi.py"
    assert boot() == new and tp_update.current(data)["trial"] == 1
    out = subprocess.run([sys.executable, "-c", "import sys;sys.path.insert(0,%r);import ticker_pi;print(ticker_pi.VERSION)" % (data + "/app/9.9/pi")], capture_output=True, text=True)
    assert out.stdout.strip() == "9.9", "the installed copy is complete and runs: " + out.stderr
    assert boot() == new and boot() == new
    assert boot() == os.path.join(PI, "ticker_pi.py"), "three starts without proving itself: back to the one before"
    assert "skipped" in chk()[0]
    os.remove(data + "/app/skip")
    assert chk()[1] and boot() == new
    tp_update.confirm(data, "9.9")
    for _ in range(5):
        assert boot() == new
    open(data + "/app/current", "w").write("{half")
    assert boot() == os.path.join(PI, "ticker_pi.py")
    tp_update.N, W.release = real_n, None
    print("forged, tampered, wrong ticker, good, crashing, proven, damaged record: ok")

# ---------------------------------------------------------------- 9
stage("9. ESPN down, then back")
app = screens.ready(leagues=["NFL"])
W.down = True
app.data_step()
time.sleep(1)
app.data_step()
assert app.errors and app.step(time.monotonic())[0].size == (128, 64)
W.down = False
app.due.clear()
assert screens.settle(app) and app.boards["NFL"]
print("ok")

# ---------------------------------------------------------------- 10
stage("10. the whole program, as the Pi runs it (helper processes, web page), 25 seconds")
data = tempfile.mkdtemp()
json.dump(dict(old, welcomed=True, mode="mix", bot="scores", logo=48, teams=screens.TEAMS, last_ip="127.0.0.1", hw="pi", sleep=None, delay=0), open(data + "/config.json", "w"))
env = dict(os.environ, SBT_DATA=data)
port = 18080
log = open(os.path.join(screens.OUT, "program.log"), "w")
pr = subprocess.Popen([sys.executable, os.path.join(PI, "boot.py"), "--none", "--port", str(port), "--no-wifi"], env=env, stdout=log, stderr=subprocess.STDOUT)
try:
    end = time.time() + 15
    while time.time() < end:
        try:
            if http(port, "/s", pin="4821")[0] == 200:
                break
        except OSError:
            time.sleep(.3)
    frames = set()
    for i in range(50):
        frames.add(http(port, "/frame.png", pin="4821")[1])
        time.sleep(.35)
        assert pr.poll() is None, "it stopped"
    st = json.loads(http(port, "/s", pin="4821")[1])
    print(len(frames), "different pictures in 50 looks.", st["status"])
    assert len(frames) > 8 and "No download problems" in st["status"]
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("(phone-page pictures skipped: no playwright)")
    else:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 390, "height": 844})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto("http://127.0.0.1:%d/" % port)
            pg.fill("#pinin", "4821")
            pg.click("#pingo")
            pg.wait_for_selector("#modes .big")
            pg.wait_for_selector("#shot:not([hidden])")
            assert "SpartanHouse" not in pg.content()
            for tab in ("home", "teams", "screen", "set"):
                pg.evaluate("go('%s')" % tab)
                pg.wait_for_timeout(300)
                pg.screenshot(path=os.path.join(screens.OUT, "phone_%s.png" % tab), full_page=True)
                assert pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), tab + " is too wide for a phone"
            pg.evaluate("go('teams')")
            assert not pg.is_visible("#grid"), "extras are tucked away"
            pg.click("#more summary")
            pg.click("#grid")
            pg.wait_for_timeout(400)
            assert json.loads(http(port, "/s", pin="4821")[1])["grid"] is True
            pg.evaluate("go('screen')")
            pg.fill("#stock", "aapl")
            pg.locator("#stock").blur()
            pg.wait_for_selector("#stocks .row:has-text('AAPL') small:has-text('278.52')", timeout=20000)
            pg.fill("#stock", "appl")
            pg.locator("#stock").blur()
            pg.wait_for_selector("#stocks .row:has-text('No prices found for APPL')", timeout=20000)
            pg.click("#stocks .row:has-text('APPL') .x")
            pg.click("#spicks .chip:has-text('Bitcoin')")
            pg.click("#topics .chip:has-text('Sports')")
            pg.wait_for_timeout(400)
            st = json.loads(http(port, "/s", pin="4821")[1])
            assert st["stocks"] == ["^GSPC", "^DJI", "^IXIC", "AAPL", "BTC-USD"] and st["topics"] == ["top", "sports"], st["stocks"]
            pg.locator("#stocks").scroll_into_view_if_needed()
            pg.screenshot(path=os.path.join(screens.OUT, "phone_stocks.png"))
            pg.evaluate("go('home')")
            pg.click("#modes .big:has-text('News')")
            pg.wait_for_timeout(300)
            assert json.loads(http(port, "/s", pin="4821")[1])["mode"] == "news"
            pg.click("#modes .big:has-text('Mix')")
            pg.click("#pickgo")
            pg.fill("#gfind", "celtics")
            pg.click("#glist .row")
            pg.wait_for_selector("#pickrow:not([hidden])")
            assert json.loads(http(port, "/s", pin="4821")[1])["pick"][0] == "NBA"
            pg.screenshot(path=os.path.join(screens.OUT, "phone_picked.png"))
            pg.click("#pickauto")
            pg.wait_for_timeout(400)
            pg.click("#pickgo")
            pg.wait_for_selector("#glist .row")
            pg.screenshot(path=os.path.join(screens.OUT, "phone_pick.png"))
            pg.click("#gclose")
            pg.evaluate("go('teams')")
            pg.wait_for_timeout(200)
            pg.locator("#lives").scroll_into_view_if_needed()
            pg.screenshot(path=os.path.join(screens.OUT, "phone_live.png"))
            pg.click("#add")
            pg.click("#lgs .chip:nth-child(3)")
            pg.wait_for_selector("#tl .row", timeout=20000)
            pg.click("#tl .row:has-text('Bruins')")
            pg.wait_for_timeout(500)
            assert json.loads(http(port, "/s", pin="4821")[1])["teams"][-1][3] == "Bruins"
            assert not errs, errs
            b.close()
        print("phone page: every tab, a switch, adding a team: ok")
    http(port, "/do", {"a": "restart"}, "4821")
    assert pr.wait(15) == 0
    assert json.load(open(data + "/config.json"))["teams"][-1][3] == "Bruins", "saved"
    print("restart button: stops cleanly with everything saved")
finally:
    if pr.poll() is None:
        pr.kill()
assert "Traceback" not in open(os.path.join(screens.OUT, "program.log")).read(), "see out/program.log"

# ---------------------------------------------------------------- 11
stage("11. a gift's first evening, with a stand-in for the Pi's network program")
box = tempfile.mkdtemp()
json.dump({"up": "", "house": {"FriendWiFi": "friendly-pw"}, "log": [], "booting": 0}, open(box + "/net.json", "w"))
open(box + "/nmcli", "w").write("""#!%s
import json, sys, os, re
P = %r
s = json.load(open(P + "/net.json"))
a = sys.argv[1:]
s["log"].append(" ".join(a))
rc, out = 0, ""
if a[-1] == "device" and "-f" in a:
    out = ("wlan0:wifi:connected:%%s" %% s["up"]) if s["up"] else "wlan0:wifi:disconnected:"
    out += "\\nlo:loopback:connected (externally):lo\\n"
elif a[:2] == ["-g", "IP4.ADDRESS"]:
    out = "192.168.1.50/24\\n"
elif "list" in a and "wifi" in a:
    out = "80:FriendWiFi\\n40:Next\\\\:Door\\n70:FriendWiFi\\n:--\\n"
elif a[:2] == ["connection", "up"]:
    if a[2] == "sbt-setup":
        s["up"] = "sbt-setup"
    else:
        t = open(P + "/run/sbt-home.nmconnection").read()
        ssid = bytes(int(x) for x in re.search(r"ssid=([0-9;]+)", t)[1].strip(";").split(";")).decode()
        m = re.search(r"psk=(.*)", t)
        if s["booting"] > 0:
            s["booting"] -= 1
            rc = 4
        elif s["house"].get(ssid) == (m[1] if m else ""):
            s["up"] = "sbt-home"
        else:
            rc = 4
elif a[:2] == ["connection", "delete"]:
    s["up"] = ""
elif a[-1] == "show" and "UUID,TYPE,NAME" in a:
    out = "11-22:802-11-wireless:%%s\\n33-44:loopback:lo\\n" %% s["up"] if s["up"] else ""
elif a[-1] == "show" and "NAME" in a:
    out = ("sbt-home\\n" if os.path.exists(P + "/run/sbt-home.nmconnection") else "") + ("sbt-setup\\n" if s["up"] == "sbt-setup" else "")
elif a[-1] == "show":
    out = "sbt-setup\\n" if s["up"] == "sbt-setup" else ""
t = P + "/net.%%d" %% os.getpid()
with open(t, "w") as f:
    json.dump(s, f)
os.replace(t, P + "/net.json")
sys.stdout.write(out)
sys.exit(rc)
""" % (sys.executable, box))
os.chmod(box + "/nmcli", 0o755)
data = box + "/data"
os.makedirs(data)
env = dict(os.environ, SBT_DATA=data, SBT_NM_RUN=box + "/run", SBT_WAIT="0.1", PATH=box + ":" + os.environ["PATH"])
port = 18081
log = open(os.path.join(screens.OUT, "gift.log"), "w")


def start():
    return subprocess.Popen([sys.executable, os.path.join(PI, "boot.py"), "--none", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)


def wait(f, s=25):
    end = time.time() + s
    while time.time() < end:
        try:
            if f():
                return True
        except (OSError, ValueError):
            pass
        time.sleep(.2)
    return False


net = lambda: json.load(open(box + "/net.json"))
pr = start()
try:
    assert wait(lambda: http(port, "/scan")[0] == 200), "setup page"
    assert net()["up"] == "sbt-setup" and any("ssid ScoreBoxTicker-Setup" in x and "192.168.4.1/24" in x for x in net()["log"])
    assert json.loads(http(port, "/scan")[1]) == ["FriendWiFi", "Next:Door"]
    http(port, "/wifi", {"ssid": "FriendWiFi", "pw": "wrong-password", "pin": "1234", "zone": "America/Detroit", "tz": -18000})
    assert pr.wait(15) == 0
    print("no Wi-Fi -> setup network -> friend types a wrong password -> restarts")
    pr = start()
    assert wait(lambda: http(port, "/scan")[0] == 200) and net()["up"] == "sbt-setup", "a wrong password comes back to setup"
    http(port, "/wifi", {"ssid": "FriendWiFi", "pw": "friendly-pw", "pin": "1234", "place": "49282"})
    assert pr.wait(15) == 0
    pr = start()
    assert wait(lambda: json.loads(http(port, "/s", pin="1234")[1])["ip"] == "192.168.1.50"), "joined"
    st = json.loads(http(port, "/s", pin="1234")[1])
    assert st["welcomed"] is False and net()["up"] == "sbt-home"
    http(port, "/set", {"welcomed": True}, "1234")
    assert wait(lambda: json.loads(http(port, "/s", pin="1234")[1])["places"] == [["49282", "Somerset Center"]])
    print("right password -> joined, address shown until OK, town found")
    http(port, "/set", {"note": "Merry Christmas"}, "1234")
    pr.send_signal(9)                                          # the plug is pulled the moment the phone has its answer
    pr.wait()
    pr = start()
    assert wait(lambda: json.loads(http(port, "/s", pin="1234")[1])["welcomed"] is True), "settings survive the plug being pulled"
    assert json.loads(http(port, "/s", pin="1234")[1])["note"] == "Merry Christmas", "even the one made that very moment"
    http(port, "/do", {"a": "forget"}, "1234")
    assert pr.wait(15) == 0
    c = json.load(open(data + "/config.json"))
    assert c["ssid"] == "" and c["places"] and not os.path.exists(data + "/nm/sbt-home.nmconnection")
    pr = start()
    assert wait(lambda: http(port, "/scan")[0] == 200)
    assert not os.path.exists(box + "/run/sbt-home.nmconnection") and any(x.startswith("connection delete") for x in net()["log"])
    print("plug pulled -> back with everything; Move to a new Wi-Fi -> setup network again, teams and town kept, old Wi-Fi gone")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sync_playwright = None
    if sync_playwright:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 390, "height": 844})
            pg.goto("http://127.0.0.1:%d/" % port)
            pg.wait_for_function("document.querySelectorAll('#ssid option').length>=3")
            assert pg.evaluate("[...document.querySelectorAll('#ssid option')].map(o=>o.textContent)") == ["FriendWiFi", "Next:Door", "Other (type the name)"]
            pg.select_option("#ssid", "")
            assert pg.get_attribute("#other", "autocapitalize") == "off" and pg.get_attribute("#other", "autocorrect") == "off"
            n0 = net()["log"].count("-t -f SIGNAL,SSID device wifi list --rescan yes")
            pg.fill("#other", "netgear55")
            pg.screenshot(path=os.path.join(screens.OUT, "phone_setup.png"), full_page=True)
            b.close()
        print("setup page: list, Other, no capital letters added")
    http(port, "/wifi", {"ssid": "FriendWiFi", "pw": "friendly-pw", "pin": "1234"})
    assert pr.wait(15) == 0
    s = net()
    s["booting"], s["up"] = 2, ""
    json.dump(s, open(box + "/net.json", "w"))
    pr = start()                                               # the router is still starting: the first tries fail
    assert wait(lambda: json.loads(http(port, "/s", pin="1234")[1])["ip"] == "192.168.1.50", 40), "keeps asking until the router is ready"
    print("router still starting after a power cut: it keeps asking, and joins without going to setup")
finally:
    pr.kill()
assert "Traceback" not in open(os.path.join(screens.OUT, "gift.log")).read(), "see out/gift.log"
print("\nALL PI CHECKS PASSED")
