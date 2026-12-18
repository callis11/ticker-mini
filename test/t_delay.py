# TV delay: fresh scores (and the alert they cause) wait until they are as old as the delay.
import sys, os, time, asyncio
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import main, tk_data
app = main.App()
app.apply({"teams": [["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"]], "delay": 2})
def board(det):
    gm = tk_data.Game("NFL"); gm.id = "g1"; gm.state = "in"; gm.detail = "5:00 - 2nd"
    for nm, tid, sc, home in (("GB", "9", "7", False), ("DET", "8", str(det), True)):
        s = tk_data.Side(); s.abbr = nm; s.id = tid; s.score = sc; s.home = home
        if home: gm.h = s
        else: gm.a = s
    return [gm]
app.later("b", "NFL", board(3)); time.sleep(2.1); app.release()      # first look at the game
print("first score shown after the delay:", app.boards["NFL"][0].h.score)
app.later("b", "NFL", board(10))                                       # DET scores a touchdown
print("right after the touchdown: shows", app.boards["NFL"][0].h.score, "| alerts:", len(app.alerts))
assert app.boards["NFL"][0].h.score == "3" and not app.alerts
time.sleep(1.0); app.release()
print("1 s later: shows", app.boards["NFL"][0].h.score, "| alerts:", len(app.alerts)); assert app.boards["NFL"][0].h.score == "3"
time.sleep(1.2); app.release()
print("2 s later: shows", app.boards["NFL"][0].h.score, "| alert:", app.alerts[0][:3] if app.alerts else None)
assert app.boards["NFL"][0].h.score == "10" and app.alerts and app.alerts[0][0] == "TOUCHDOWN"
app.apply({"delay": 0}); app.later("b", "NFL", board(13)); print("delay off: shows at once", app.boards["NFL"][0].h.score); assert app.boards["NFL"][0].h.score == "13"
app.apply({"delay": 120})
for i in range(12):
    app.later("b", "NFL", board(20 + i))
print("held pages never pass 10:", len(app.pend)); assert len(app.pend) <= 10
app.apply({"delay": 999}); assert app.cfg["delay"] == 120
print("TV delay checks passed")
