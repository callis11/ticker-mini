# What shows on top and what shows on the bottom line, for each choice on the phone page.
import sys, os, time
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import main, tk_data
app = main.App()
def mk(lg, gid, a, aid, h, hid, state, asc="7", hsc="3"):
    gm = tk_data.Game(lg); gm.id = gid; gm.state = state; gm.detail = "5:00 - 2nd"; gm.when = time.time()
    for nm, tid, sc, home in ((a, aid, asc, False), (h, hid, hsc, True)):
        s = tk_data.Side(); s.abbr = nm; s.id = tid; s.score = sc; s.home = home
        if home: gm.h = s
        else: gm.a = s
    return gm
app.boards = {"NFL": [mk("NFL", "g1", "GB", "9", "DET", "8", "in"), mk("NFL", "g2", "CHI", "3", "MIN", "16", "in"), mk("NFL", "g3", "DAL", "6", "PHI", "21", "post")],
              "NBA": [mk("NBA", "g4", "DET", "8", "BOS", "2", "in")]}
WX = {"temp": 28, "feels": 19, "code": 73, "days": [("MON", 73, 31, 22), ("TUE", 3, 35, 25)], "off": 0}
kinds = lambda plan: [(k, d.id if k in ("sports", "game") else None) for k, d, ms in plan]
app.apply({"teams": [["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"]], "place": "49282", "mode": "mix"})
app.cfg["town"] = "Somerset"; app.wx = WX        # (changing the place clears the old weather, so put it back)
p = kinds(app.build_plan()); print("mix, taking turns:", p)
assert p[0] == ("sports", "g1") and ("weather", None) in p and ("trivia", None) in p
segs = main.scr.strip_text(app); print("bottom, scores:", segs)
line = " ".join(segs); assert "GB 7 DET" not in line and "CHI 7" in line and "DET 7 BOS" in line
app.apply({"hold": True}); p = kinds(app.build_plan()); print("mix, my team live on the whole screen:", p); assert p == [("game", "g1")]
app.boards["NFL"][0].state = "post"; p = kinds(app.build_plan()); print("...after their game ends:", p[:2], "..."); assert len(p) > 1
app.boards["NFL"][0].state = "in"; app.apply({"mode": "weather"}); assert kinds(app.build_plan()) == [("weather", None)], "weather-only mode is left alone"
app.apply({"mode": "mix", "hold": False, "bot": "weather", "bot_all": True}); p = kinds(app.build_plan())
print("weather on the bottom of every screen:", main.scr.strip_text(app)[:3], "| top:", sorted(set(k for k, _ in p)))
assert app.segs and app.segs[0][0] == "SOMERSET" and app.segs[1][2] is None and app.segs[2][0] == "NOW 28  FEELS 19"
assert not any(k == "weather" for k, _ in p)
app.apply({"bot_all": False}); assert any(k == "weather" for k, _ in kinds(app.build_plan()))
app.apply({"bot": "clock"}); assert app.segs == []
app.apply({"bot": "bogus", "bot_all": 1, "hold": "yes"}); assert app.cfg["bot"] == "clock" and app.cfg["bot_all"] is True and app.cfg["hold"] is True
st = app.state(); assert st["bot"] == "clock" and st["bot_all"] is True and st["hold"] is True
app.apply({"bot": "scores", "leagues": ["NBA"]}); segs = main.scr.strip_text(app); assert segs and segs[0] == "NBA" and not any(x.startswith("CHI") for x in segs)
print("top and bottom choices: all checks passed")

# football's last game day: shown only when nothing is on, labelled with its day
import tk_data as TD
app.apply({"mode": "mix", "leagues": ["NFL", "NBA"], "logos": False})
old = mk("NFL", "w1", "TEN", "10", "DET", "8", "post", "24", "31"); old.when = time.time() - 6 * 86400
app.past = {"NFL": [old]}
assert "w1" in [g.id for g in app.featured()[1]] or any(g.state == "in" for g in app.featured()[1]), "last week only when nothing is on"
saved = app.boards; app.boards = {}
ids = [g.id for g in app.featured()[1]]; assert "w1" in ids, ids
print("nothing on: last week's NFL final takes a turn:", ids)
app.boards = saved
assert "w1" not in [g.id for g in app.featured()[1]], "live games first: last week waits"
print("with games on, last week waits")
