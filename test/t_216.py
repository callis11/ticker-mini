# 2.16: what came over from the Pi version, and room kept on the board's storage.
#   settings brought up to date once (medium logos, so the bottom line runs under the games) | a PIN only if they want one |
#   an update check right after a new Wi-Fi | teams out of season left off My Teams | close-game alerts |
#   who won: an arrow by each score, the loser's logo dimmed | saved logos cleared away before the storage fills
import sys, os
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import json, time, asyncio
import interstate75, machine, tk_data, tk_gfx, tk_net, tk_screens as S, main
OUT = RIG + '/out/screens/'
last = [None]
def _of(fb): last[0] = bytes(fb)
interstate75.on_frame = _of
now = time.time()

def clean():
    for n in ("config.json", "upd_check"):
        try: os.remove(n)
        except OSError: pass
    try:
        for n in os.listdir("logos"): os.remove("logos/" + n)
    except OSError:
        os.mkdir("logos")

def mk(lg, a, asc, h, hsc, state, detail="", when=0, ar=99, hr=99, ac="0076b6", hc="c8102e"):
    gm = tk_data.Game(lg); gm.id = lg + a + h; gm.state = state; gm.detail = detail; gm.when = when
    for nm, sc, c, rk, home in ((a, asc, ac, ar, False), (h, hsc, hc, hr, True)):
        s = tk_data.Side(); s.abbr = nm; s.score = sc; s.color = c; s.alt = "bbbbbb"; s.rank = rk; s.id = nm; s.home = home
        if home: gm.h = s
        else: gm.a = s
    return gm

# ---------------------------------------------------------------- 1. settings from an older version, once
clean()
def saved(**kw):
    d = main.load_default(); d.pop("cfgv"); d["logo"] = 48; d.update(kw)        # what a 2.15 board has saved
    with open("config.json", "w") as f: json.dump(d, f)
    main.MOVED[0] = False
    return main.load_cfg()
assert main.DEFAULT["logo"] == 40 and main.DEFAULT["cfgv"] == 1 and main.DEFAULT["close"] is True
assert main.load_cfg()["logo"] == 40 and not main.MOVED[0], "a new board: medium logos, nothing to bring up to date"
c = saved(); assert c["logo"] == 40 and c["cfgv"] == 1 and main.MOVED[0], "big logos with a bottom line -> medium, so it runs under the games"
c = saved(bot="weather"); assert c["logo"] == 40
c = saved(bot="off"); assert c["logo"] == 48 and c["cfgv"] == 1, "no bottom line: big logos on a full screen stay"
c = saved(logo=0); assert c["logo"] == 0 and c["logos"] is True
c = saved(logo=40); assert c["logo"] == 40
c = saved(cfgv=1); assert c["logo"] == 48 and not main.MOVED[0], "someone who picked Big again keeps it: only once"
c = saved(teams=[["NHL", "5", "DET", "Red Wings", "ce1126", "ffffff"]], place="48864", pin="4821", bright=40)
assert c["teams"][0][3] == "Red Wings" and c["place"] == "48864" and c["pin"] == "4821" and c["bright"] == 40, "everything else is kept"
with open("config.json", "w") as f: f.write("[1, 2")                          # a damaged file: the usual settings
main.MOVED[0] = False
assert main.load_cfg()["logo"] == 40 and not main.MOVED[0]
saved()
app = main.App()
assert S.LOGO == 40 and app.dirty and not main.MOVED[0], "brought up to date: saved a few seconds after it starts"
main.save_cfg(app.cfg)
assert json.load(open("config.json"))["cfgv"] == 1 and json.load(open("config.json"))["logo"] == 40
app.apply({"logo": 48}); assert app.cfg["logo"] == 48 and S.LOGO == 48
main.save_cfg(app.cfg); assert main.load_cfg()["logo"] == 48, "and Big, picked afterwards, stays"
st = app.state(); assert st["logo"] == 48 and st["close"] is True
print("settings from 2.15: medium logos once where a bottom line is on, everything else kept: ok")

# ---------------------------------------------------------------- 2. a PIN only if they want one; 3. update check after a new Wi-Fi
clean()
app = main.App(); g = app.g; app.off = -5 * 3600
async def _no(): pass
app.restart_soon = _no
async def wifi(d):
    r = app.save_wifi(d)
    await asyncio.sleep_ms(0)
    return r
app.cfg["pin"] = "9999"; app.cfg["ssid"] = "Old House"
assert asyncio.run(wifi({"ssid": "Home", "pw": "", "pin": "12"})) is False and app.cfg["ssid"] == "Old House" and app.cfg["pin"] == "9999", "a bad PIN saves nothing"
for bad in ("12345", "abcd", "12 4"):
    assert asyncio.run(wifi({"ssid": "Home", "pin": bad})) is False
assert asyncio.run(wifi({"ssid": " Home ", "pw": "secret-pw", "pin": ""})) is True
assert app.cfg["ssid"] == "Home" and app.cfg["pin"] == "" and json.load(open("config.json"))["pin"] == "", "left empty: no PIN, and the earlier owner's is gone"
assert open("upd_check").read() == "wifi", "a new Wi-Fi: look for an update as soon as it has joined"
os.remove("upd_check")
assert asyncio.run(wifi({"ssid": "Home", "pw": "secret-pw"})) is True and app.cfg["pin"] == "", "not sent at all: no PIN"
assert asyncio.run(wifi({"ssid": "Home", "pw": "secret-pw", "pin": " 4821 "})) is True and app.cfg["pin"] == "4821"
os.remove("upd_check")
app.cfg["auto_update"] = False
assert asyncio.run(wifi({"ssid": "Home", "pw": "x", "pin": ""})) is True
try:
    open("upd_check"); raise AssertionError("automatic updates off: it does not look")
except OSError:
    pass
app.cfg["auto_update"] = True
# after the restart: the file is there, it looks once, says nothing on the panel unless it installs, and the file is gone
import tk_update
looks = []
async def fake_check(a, v):
    looks.append(v)
    return "up to date"
real_check, tk_update.check = tk_update.check, fake_check
with open("upd_check", "w") as f: f.write("wifi")
asyncio.run(app.update_at_start())
assert looks == [main.VERSION] and app.msg is None and app.upd_state.startswith("up to date")
asyncio.run(app.update_at_start())
assert len(looks) == 1, "once: the mark was cleared before it looked"
tk_update.check = real_check
print("no PIN unless they pick one; a new Wi-Fi is followed by one look for an update: ok")

# ---------------------------------------------------------------- 4. My Teams: only teams in season
T = [["CFB", "127", "MSU", "Michigan St", "18453b", "ffffff"], ["CBB", "127", "MSU", "Michigan St", "18453b", "ffffff"],
     ["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"], ["MLB", "6", "DET", "Tigers", "0c2340", "fa4616"],
     ["NBA", "8", "DET", "Pistons", "c8102e", "1d42ba"], ["NHL", "5", "DET", "Red Wings", "ce1126", "ffffff"]]
app.cfg["teams"] = T
app.tstats = {"CFB127": ("4-8", "15th in Big Ten"), "CBB127": ("10-1", "1st in Big Ten"), "NFL8": ("10-4", "5th in National Football Conference"),
              "MLB6": ("86-76", "2nd in AL Central"), "NBA8": ("21-5", "1st in Central Division"), "NHL5": ("14-17-3", "16th in Eastern Conference")}
def tg(lg, tid, state, when):
    gm = mk(lg, "OPP", "1", "ME", "2", state, "", when); gm.h.id = tid
    return gm
app.boards = {}; app.last = {}
app.team_games = {"CFB127": tg("CFB", "127", "post", now - 30 * 86400),       # football ended a month ago, no bowl
                  "CBB127": tg("CBB", "127", "pre", now + 2 * 86400),         # basketball plays in two days
                  "NFL8": tg("NFL", "8", "in", now - 3600),                   # playing now
                  "MLB6": tg("MLB", "6", "pre", now + 90 * 86400),            # next season's opener is on the schedule already
                  "NHL5": tg("NHL", "5", "post", now - 2 * 86400)}            # played two nights ago
app.last = {"NBA8": tg("NBA", "8", "post", now - 86400), "CFB127": tg("CFB", "127", "post", now - 30 * 86400)}
ins = [t[0] for t in T if app.in_season(t)]
assert ins == ["CBB", "NFL", "NBA", "NHL"], ins
assert [t[0] for t in app.teams_now()] == ins
app.team_games["CFB127"] = tg("CFB", "127", "pre", now + 20 * 86400)          # ... unless they are in a bowl
assert app.in_season(T[0])
app.team_games["CFB127"] = tg("CFB", "127", "pre", 0)                         # a game with its time still to be set
assert app.in_season(T[0])
app.team_games["CFB127"] = tg("CFB", "127", "post", now - 30 * 86400)
app.tstats.pop("NHL5"); assert [t[0] for t in app.teams_now()] == ["CBB", "NFL", "NBA"], "no record read yet: no line yet"
app.tstats["NHL5"] = ("14-17-3", "16th in Eastern Conference")
app.cfg["mode"] = "sports"; app.cfg["hold"] = False
assert ("teams", None, 8000) in app.build_plan()
def bars():
    """The colour bars at the left edge of the My Teams lines: how many lines were drawn."""
    return sum(1 for i in range(6) if any(g.fb[((11 + 9 * i) * 128) * 4 + k] for k in range(3)))
S.teams(g, app); assert bars() == 4, bars()
g.show(); open(OUT + '45_my_teams_in_season.raw', 'wb').write(last[0])
keep_tg, keep_last = app.team_games, app.last
app.team_games = {}; app.last = {}                                            # nobody in season (or nothing read yet)
assert app.teams_now() == [] and ("teams", None, 8000) not in app.build_plan(), "no My Teams screen with nobody on it"
app.team_games, app.last = keep_tg, keep_last
class Bare: pass
b = Bare(); b.cfg = app.cfg; b.tstats = app.tstats
S.teams(g, b); assert bars() == 6, "(the screen on its own, with no say on seasons, shows them all)"
print("My Teams: in season", ins, "| Michigan State football and the Tigers are left off until they play: ok")

# ---------------------------------------------------------------- 5. close games
LC = tk_data.late_close
for lg, d, m, want in (("NFL", "4:32 - 4th", 7, True), ("NFL", "5:01 - 4th", 7, False), ("NFL", "4:32 - 4th", 9, False), ("NFL", "4:32 - 3rd", 3, False),
                       ("NFL", "10:00 - OT", 0, True), ("NFL", "Halftime", 0, False), ("NFL", "End of 3rd", 0, False), ("NFL", "End of 4th", 0, False),
                       ("CFB", "0:45 - 4th", 8, True), ("NBA", "2:10 - 4th", 5, True), ("NBA", "45.3 - 4th", 2, True), ("NBA", "3:01 - 4th", 2, False),
                       ("NBA", "2:10 - 4th", 6, False), ("NBA", "4:00 - 2OT", 4, True), ("CBB", "3:00 - 2nd Half", 5, True), ("CBB", "3:00 - 1st Half", 1, False),
                       ("CBB", "12.0 - 2nd Half", 3, True), ("CBB", "4:59 - OT", 2, True), ("NHL", "4:55 - 3rd", 1, True), ("NHL", "4:55 - 3rd", 2, False),
                       ("NHL", "5:01 - 3rd", 0, False), ("NHL", "2:00 - OT", 0, True), ("NHL", "SO", 0, True), ("NHL", "End of 2nd", 0, False),
                       ("MLB", "Bot 9th", 1, True), ("MLB", "Top 8th", 0, True), ("MLB", "Mid 7th", 0, False), ("MLB", "Bot 9th", 2, False),
                       ("MLB", "Bot 11th", 0, True), ("NFL", "", 0, False), ("NBA", "Delayed", 0, False), ("XYZ", "1:00 - 4th", 0, False)):
    assert LC(lg, d, m) is want, (lg, d, m, LC(lg, d, m))
app.cfg["teams"] = [["NBA", "DET", "DET", "Pistons", "c8102e", "1d42ba"]]
app.cfg["leagues"] = ["NFL", "NBA", "NHL", "MLB", "CFB", "CBB"]; app.cfg["alerts"] = True; app.cfg["close"] = True
app.alerts = []; app.cseen = {}; app.useen = {}; app.seen = {}; app.team_games = {}; app.last = {}
ga = mk("NBA", "BOS", "88", "NYK", "80", "in", "8:00 - 4th")                  # will get close
gb = mk("NBA", "LAL", "99", "DEN", "98", "in", "1:00 - 4th")                  # already close when first seen
gc_ = mk("NBA", "DET", "97", "CHI", "96", "in", "6:00 - 4th")                 # my team's game: it has its own alerts
gd = mk("CBB", "ABC", "60", "XYZ", "59", "in", "9:00 - 2nd Half")             # college, nobody ranked
ge = mk("CBB", "DUKE", "60", "UNC", "58", "in", "9:00 - 2nd Half", ar=3)      # college, one ranked
app.boards = {"NBA": [ga, gb, gc_], "CBB": [gd, ge]}
app.check_close(); assert app.alerts == [], app.alerts
ga.a.score, ga.h.score, ga.detail = "101", "99", "2:10 - 4th"
gc_.detail = "1:00 - 4th"; gd.detail = "1:00 - 2nd Half"; ge.detail = "1:00 - 2nd Half"; ge.a.score, ge.h.score = "70", "69"
app.check_close()
assert [a[:3] for a in app.alerts] == [("CLOSE GAME", "2:10 4TH", "BOS 101  NYK 99"), ("CLOSE GAME", "1:00 2ND HALF", "DUKE 70  UNC 69")], app.alerts
assert app.alerts[0][3] == tk_gfx.GOLD
app.check_close(); app.check_close(); assert len(app.alerts) == 2, "once a game"
S.alert(g, app, app.alerts[0], 2000); g.show(); open(OUT + '46_close_game.raw', 'wb').write(last[0])
app.alerts = []; app.cseen = {}
ga.detail = "8:00 - 4th"; app.cfg["close"] = False; app.check_close(); ga.detail = "2:10 - 4th"; app.check_close()
assert app.alerts == [] and app.cseen == {}, "switched off"
app.cfg["close"] = True; app.cfg["alerts"] = False; app.check_close(); assert app.alerts == [] and app.cseen == {}, "all alerts off"
app.cfg["alerts"] = True
app.cfg["leagues"] = ["NFL"]; ga.detail = "8:00 - 4th"; app.check_close(); ga.detail = "2:10 - 4th"; app.check_close()
assert app.alerts == [], "a league that is switched off"
app.cfg["leagues"] = ["NFL", "NBA", "NHL", "MLB", "CFB", "CBB"]
ga.a.score = ""; app.check_close()                                            # a score that is not a number yet
app.apply({"close": False}); assert app.cfg["close"] is False and app.state()["close"] is False
app.apply({"close": True})
app.cseen = {}; ga.a.score = "88"; ga.detail = "8:00 - 4th"
app.check_alerts(); ga.a.score, ga.detail = "100", "0:30 - 4th"; app.check_alerts()
assert any(a[0] == "CLOSE GAME" for a in app.alerts), "(and it is part of the round of alert checks)"
print("close games: the last minutes within one score, once, not my own team's, colleges ranked only: ok")

# ---------------------------------------------------------------- 6. who won
def lg_file(name, rgb, size):
    with open("logos/" + name, "wb") as f:
        f.write(bytes([size, size, 0, 0]) + bytes(rgb) * (size * size))
def box(x0, y0, w, h):
    s = 0
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            o = (y * 128 + x) * 4
            s += g.fb[o] + g.fb[o + 1] + g.fb[o + 2]
    return s
def px(x, y):
    o = (y * 128 + x) * 4
    return (g.fb[o + 2], g.fb[o + 1], g.fb[o])
app.cfg["logos"] = True; app.cfg["teams"] = []
for size in (48, 40):
    lg_file("nfl_det_%d.lg" % size, (0, 118, 182), size); lg_file("nfl_chi_%d.lg" % size, (200, 56, 3), size)
    lg_file("nba_det_%d.lg" % size, (200, 16, 46), size); lg_file("nba_bos_%d.lg" % size, (0, 122, 51), size)
g.lgs = {}; g.no_logo = {}
S.LOGO = 48
fin = mk("NFL", "DET", "34", "CHI", "17", "post", "Final", now - 3600, ac="0076b6", hc="c83803")
assert S.lost(fin) == (False, True)
S.sports(g, app, fin)
win, lose = box(0, 10, 48, 48), box(80, 10, 48, 48)
full = 48 * 48 * (200 + 56 + 3)
assert win == 48 * 48 * (0 + 118 + 182) and 0.28 * full < lose < 0.34 * full, (win, lose, full)
ca, ch = tk_data.team_rgb("0076b6", "bbbbbb"), tk_data.team_rgb("c83803", "bbbbbb")
assert px(49, 17) == ca and px(52, 14) == ca and px(52, 20) == ca, "the away team's arrow, in its colour, pointing left at its logo"
assert px(78, 34) == ch and px(75, 31) == ch and px(75, 37) == ch, "the home team's arrow, pointing right at its logo"
assert px(48, 17) == (0, 0, 0) and px(79, 34) == (0, 0, 0), "one dot clear of each logo"
g.show(); open(OUT + '47_final_who_won.raw', 'wb').write(last[0])
fin2 = mk("NFL", "DET", "17", "CHI", "20", "post", "Final", now - 3600, ac="0076b6", hc="c83803")
S.sports(g, app, fin2); assert box(80, 10, 48, 48) == full and box(0, 10, 48, 48) < 0.34 * 48 * 48 * 300, "the other way round"
tie = mk("NFL", "DET", "20", "CHI", "20", "post", "Final/OT", now - 3600, ac="0076b6", hc="c83803")
S.sports(g, app, tie); assert box(0, 10, 48, 48) == 48 * 48 * 300 and box(80, 10, 48, 48) == full, "a tie: nobody dimmed"
live = mk("NBA", "DET", "102", "BOS", "99", "in", "4:12 - 4th", ac="c8102e", hc="007a33")
live.poss = "BOS"
S.sports(g, app, live)
assert box(0, 10, 48, 48) == 48 * 48 * (200 + 16 + 46) and box(80, 10, 48, 48) == 48 * 48 * (0 + 122 + 51), "still playing: both logos full"
assert px(49, 16) == tk_data.team_rgb("c8102e", "bbbbbb") and px(78, 33) == tk_data.team_rgb("007a33", "bbbbbb"), "the arrows say whose score is whose"
assert all(px(x, y) == (0, 0, 0) for x in range(48, 53) for y in (12, 22)), "three figures: the smaller digits, clear of the arrow"
assert px(57, 42) == tk_gfx.GOLD and px(65, 42) == tk_gfx.GOLD and px(56, 42) != tk_gfx.GOLD, "the bar under the score of the team with the ball moved with it"
g.show(); open(OUT + '48_live_whose_score.raw', 'wb').write(last[0])
pre = mk("NFL", "DET", "", "CHI", "", "pre", "", now + 7200, ac="0076b6", hc="c83803")
S.sports(g, app, pre); assert box(0, 10, 48, 48) == 48 * 48 * 300 and box(80, 10, 48, 48) == full and px(49, 17) == (0, 0, 0), "before the game: no arrows, nothing dimmed"
S.LOGO = 40
g.lgs = {}
S.sports(g, app, fin)
full40 = 40 * 40 * (200 + 56 + 3)
assert box(0, 10, 40, 40) == 40 * 40 * 300 and 0.28 * full40 < box(88, 10, 40, 40) < 0.34 * full40, "medium logos: the loser's is dimmed too"
S.build_strip(g, app); S.bottom(g, app)
g.show(); open(OUT + '49_final_who_won_medium.raw', 'wb').write(last[0])
g.fade(-5, -5, 10, 10); g.fade(120, 60, 50, 50); g.fade(200, 200, 5, 5); g.fade(10, 10, 0, 5)      # off the edges: no harm
print("who won: an arrow by each score in its team's colour, the loser's logo dimmed once it is over: ok")

# ---------------------------------------------------------------- 7. room kept on the board's storage
clean()
S.LOGO = 40
app.confirmed = True; app.logo_tried = set(); app.logo_fails = {}; app._have = None
def fill(n, size, pre="t"):
    for i in range(n):
        with open("logos/ncaa_%s%d_%d.lg" % (pre, i, size), "wb") as f: f.write(b"x")
    app._have = None
free = [300]
def fake_free(fresh=False):
    app.fs_kb = free[0]
    return free[0]
real_free = app.fs_free
app.fs_free = fake_free
today = mk("NFL", "DET", "", "CHI", "", "pre", "", now + 3600)
app.boards = {"NFL": [today]}; app.past = {}; app.team_games = {}; app.last = {}
fill(30, 48); fill(60, 40)
with open("logos/nfl_det_40.lg", "wb") as f: f.write(b"x")
with open("logos/nfl_chi_48.lg", "wb") as f: f.write(b"x")                    # the other size: nobody needs it now
app._have = None
n0 = app.logo_count(); assert n0 == 92
gone = app.tidy_logos()
have = app.logos_have()
assert gone == 28 and len(have) == 64, (gone, len(have))                      # 300 -> 520 KB at 8 KB each
assert sum(1 for p in have if p.endswith("_48.lg")) == 3, "the other logo size goes first"
assert "logos/nfl_det_40.lg" in have and sorted(os.listdir("logos")) == sorted(p[6:] for p in have), "the list in memory matches the board"
free[0] = 100
assert app.tidy_logos() == 53 and app.logo_count() == 11, "only as many as it takes"
free[0] = 0
gone = app.tidy_logos()
have = app.logos_have()
assert have == {"logos/nfl_det_40.lg"}, have                                  # nothing left to clear but a logo of today's game
free[0] = 600; assert app.tidy_logos() == 0
# when the free room cannot be told, the count is kept under 120
free[0] = None; fill(130, 40)
assert app.logo_count() == 131 and app.tidy_logos() == 11 and app.logo_count() == 120
assert app.tidy_logos() == 0
# and however much room the board says it has, never more than 170 saved logos
free[0] = 1500; fill(60, 40, "m")
assert app.logo_count() == 180 and app.tidy_logos() == 30 and app.logo_count() == 150, app.logo_count()
assert app.tidy_logos() == 0
for n in os.listdir("logos"):
    if n.startswith("ncaa_m") and app.logo_count() > 120:
        os.remove("logos/" + n); app.logos_have().discard("logos/" + n)
assert app.logo_count() == 120
# fetching: nothing is cleared while there is room; short of room, logos go first; with only today's left, no fetch at all
gets = []
async def fake_get(host, path, sink=None, tls=False, *a, **k):
    gets.append(path)
    return 404
real_get, tk_net.get = tk_net.get, fake_get
app.due = {}
free[0] = 900
assert asyncio.run(app.fetch_one_logo()) is True and app.logo_count() == 120 and len(gets) >= 1, "room: straight to ESPN, nothing cleared"
app.logo_tried = set(); gets.clear()
free[0] = 380
assert asyncio.run(app.fetch_one_logo()) is True and app.logo_count() < 120 and len(gets) >= 1, "short of room: some logos cleared first, then fetched"
clean(); fill(45, 40, "x"); app.logo_tried = set(); gets.clear()
many = [mk("CBB", "x%d" % i, "", "x%d" % (i + 1), "", "pre", "", now + 3600) for i in range(0, 44, 2)]
for gm in many:
    gm.a.id, gm.h.id = gm.a.abbr, gm.h.abbr
app.boards = {"CBB": many + [mk("CBB", "new1", "", "new2", "", "pre", "", now + 3600)]}
app.boards["CBB"][-1].a.id, app.boards["CBB"][-1].h.id = "new1", "new2"
free[0] = 250
r = asyncio.run(app.fetch_one_logo())
assert r is False and gets == [] and app.due["logo"] > time.time() + 500, "only today's logos left and still short: no more for now"
assert app.logo_count() >= 44, "today's logos were not touched"
app.confirmed = False; app.due = {}; app.logo_tried = set()
assert asyncio.run(app.fetch_one_logo()) is True and len(gets) >= 1, "a new version's first two minutes: the old files are still there, no clearing yet"
app.confirmed = True
tk_net.get = real_get
# the real measurement answers on this computer too, and the Status line carries it
app.fs_free = real_free
app.fs_kb = None; app.fs_t = 0
kb = app.fs_free(True)
assert kb is None or kb > 0
app.fs_kb = 1234
assert "Storage free 1234 KB. " in app.state()["status"]
app.fs_kb = None
assert "Storage" not in app.state()["status"]
# an update makes room for its own files
calls = []
class FakeApp:
    kb = 200
    def fs_free(self, fresh=False): return self.kb
    def tidy_logos(self, want=None): calls.append(want); return 5
files = {"main.py": [150000, "x"], "page.html": [50000, "x"], "tk_screens.py": [36000, "x"]}      # 230 KB to download
assert tk_update.make_room(FakeApp(), files) is True and calls == [230 + 120 + 60], calls
FakeApp.kb = 900; assert tk_update.make_room(FakeApp(), files) is False and len(calls) == 1, "room enough: nothing cleared"
FakeApp.kb = None; assert tk_update.make_room(FakeApp(), files) is False and len(calls) == 1, "room not known: left alone"
class NoStore: pass
assert tk_update.make_room(NoStore(), files) is False
print("storage: logos not needed today are cleared before it gets short, the other size first; never today's: ok")
clean()
print("2.16 checks passed")
