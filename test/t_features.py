# The v1.13 additions: message, countdown, my-teams standings, game-day colour, upset alerts,
# weather-service warnings, sunrise/sunset and snow timing.
import sys, os
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import json, time
import interstate75, tk_data, tk_gfx, tk_screens as S, main
from tk_json import Walker
OUT = RIG + '/out/screens/'
last = [None]
def _of(fb): last[0] = bytes(fb)
interstate75.on_frame = _of
app = main.App()
g = app.g
def snap(name):
    g.show(); open(OUT + name + '.raw', 'wb').write(last[0])
now = time.time()
app.off = -5 * 3600

# message: saved, shown first each round, gone when its time is up
app.apply({"note": "  Merry Christmas Mike -   from Andrew ", "note_days": 1})
c = app.cfg
assert c["note"] == "Merry Christmas Mike - from Andrew" and c["note_until"] > now, c
p = app.build_plan(); assert p[0][0] == "note", p[0]
S.note(g, app, c["note"]); snap('35_message')
c["note_until"] = int(now) - 1
p = app.build_plan(); assert p[0][0] != "note" and c["note"] == "", "expired message cleared"
app.apply({"note": "Go Green", "note_days": 0}); assert c["note_until"] == 0 and app.build_plan()[0][0] == "note"
app.apply({"note": ""}); assert not app.note_on()
print("message checks passed")

# countdown words
def cd(hours):
    return S.countdown(app, now + hours * 3600, now)
assert cd(1) == "", "a game an hour away just shows its time"
print("countdown:", [cd(h) for h in (5, 30, 60, 100)])
assert cd(100).startswith("IN ") and cd(30) in ("TOMORROW", "IN 2 DAYS")

# standings screen
app.cfg["teams"] = [["CFB", "127", "MSU", "Michigan St", "18453b", "ffffff"], ["CBB", "127", "MSU", "Michigan St", "18453b", "ffffff"],
                    ["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"], ["MLB", "6", "DET", "Tigers", "0c2340", "fa4616"],
                    ["NBA", "8", "DET", "Pistons", "c8102e", "1d42ba"], ["NHL", "5", "DET", "Red Wings", "ce1126", "ffffff"]]
app.tstats = {"CFB127": ("4-8", "15th in Big Ten"), "CBB127": ("10-1", "1st in Big Ten"),
              "NFL8": ("10-4", "5th in National Football Conference"),
              "MLB6": ("86-76", "2nd in AL Central"), "NBA8": ("21-5", "1st in Central Division"),
              "NHL5": ("14-17-3", "16th in Eastern Conference")}      # what ESPN sent Andrew's board, Dec 2026
app.in_season = lambda t: True                    # (which teams are in season has its own checks: t_216.py)
S.teams(g, app); snap('36_my_teams')
del app.in_season

# team page facts reach tstats (record and standing are read from ESPN's team page)
raw = json.dumps({"team": {"id": "8", "abbreviation": "DET", "standingSummary": "1st in NFC North",
                           "record": {"items": [{"summary": "11-3"}]}, "nextEvent": []}}).encode()
sink = tk_data._Sink("NFL", [], 1); Walker(tk_data._T[0], tk_data._T[1], tk_data._T[2], sink).feed(raw)
assert sink.me.get("mstand") == "1st in NFC North" and sink.me.get("mrec") == "11-3", sink.me

# game-day colour: one of my teams plays later today
gm = tk_data.Game("NFL"); gm.id = "x"; gm.state = "pre"; gm.when = now + 3600
for nm, tid, home in (("CHI", "3", False), ("DET", "8", True)):
    sd = tk_data.Side(); sd.abbr = nm; sd.id = tid; sd.home = home
    setattr(gm, "h" if home else "a", sd)
app.boards = {"NFL": [gm]}
lt = time.gmtime(now + app.off)
if lt[3] < 22:                                    # the test game must still be "today" where the ticker is
    app.build_plan(); assert app.accent == tk_data.team_rgb("0076b6", "bbbbbb"), app.accent
print("game-day colour:", app.accent)

# upset alerts: only for games seen while being played, once late, once at the end
def cg(state, detail, ra, sa, rh, sh):
    gm = tk_data.Game("CBB"); gm.id = "u1"; gm.state = state; gm.detail = detail
    for nm, r, sc, home in (("MSU", ra, sa, False), ("NEB", rh, sh, True)):
        sd = tk_data.Side(); sd.abbr = nm; sd.id = nm; sd.rank = r; sd.score = str(sc); sd.home = home
        setattr(gm, "h" if home else "a", sd)
    return gm
app.alerts = []; app.useen = {}
app.boards = {"CBB": [cg("post", "Final", 7, 60, 99, 66)]}; app.check_upsets()
assert not app.alerts, "a game first seen already over fires nothing"
app.useen = {}
for st, dt, sc in (("in", "10:00 - 1st Half", 30), ("in", "6:12 - 2nd Half", 55), ("in", "2:01 - 2nd Half", 58), ("post", "Final", 60)):
    app.boards = {"CBB": [cg(st, dt, 7, sc, 99, sc + 6)]}; app.check_upsets()
print("upset alerts:", [a[:3] for a in app.alerts])
assert [a[0] for a in app.alerts] == ["UPSET ALERT", "UPSET"]
S.alert(g, app, app.alerts[0], 2000); snap('37_upset_alert')
app.alerts = []; app.useen = {}
app.boards = {"CBB": [cg("in", "6:12 - 2nd Half", 7, 40, 3, 50)]}; app.check_upsets()
assert not app.alerts, "losing to a higher-ranked team is no upset"

# weather-service warnings: read from a page shaped like api.weather.gov's
nws = {"type": "FeatureCollection", "features": [
    {"id": "a", "type": "Feature", "properties": {"event": "Winter Storm Warning", "severity": "Severe", "ends": "2026-12-19T19:00:00-05:00",
     "expires": "2026-12-18T16:00:00-05:00", "description": 'HEAVY SNOW "EXPECTED". ' * 80}},
    {"id": "b", "type": "Feature", "properties": {"event": "Special Weather Statement", "severity": "Moderate", "ends": None}},
    {"id": "c", "type": "Feature", "properties": {"event": "Tornado Warning", "severity": "Extreme", "ends": None, "expires": "2026-12-18T07:45:00-05:00"}}]}
out = []
w = Walker({"", "/features", "/features/properties"},
           {"/features/properties": {"event": "ev", "severity": "sev", "ends": "end", "expires": "exp"}},
           {"/features/properties": "P"}, tk_data._WarnSink(out))
raw = json.dumps(nws).encode()
for i in range(0, len(raw), 700): w.feed(raw[i:i + 700])
print("warnings read:", out)
assert out == [("WINTER STORM WARNING", "7:00 PM"), ("TORNADO WARNING", "7:45 AM")], out
S.warn(g, app, out[0], 3000); snap('38_weather_warning')

# sunrise / sunset / snow in the weather (Open-Meteo's answer)
app.wx = {"temp": 27, "feels": 18, "code": 3, "days": [("FRI", 73, 31, 22), ("SAT", 3, 35, 25), ("SUN", 61, 41, 33), ("MON", 0, 38, 20), ("TUE", 71, 29, 15)],
          "off": -18000, "sun": ["7:58 AM", "5:06 PM"], "snow": "3 PM"}
print("weather line takes turns:", "SNOW AROUND 3 PM", "/ SUNRISE or SUNSET")
S.weather(g, app); snap('39_weather_sun_snow')
print("hour words:", tk_data._hm("17:05"), tk_data._hm("07:58"), tk_data._hm("15:00", False), tk_data._hm("00:30"))
assert tk_data._hm("17:05") == "5:05 PM" and tk_data._hm("15:00", False) == "3 PM" and tk_data._hm("00:30") == "12:30 AM"
# this day in Detroit sports history
h = tk_data.history_today(10, 14); print("Oct 14:", h); assert h and h[0][0] == "1984"
assert len(tk_data.history_today(1, 1)) == 2 and tk_data.history_today(2, 30) == []
bad = 0
for line in open("history.txt"):
    if line.startswith("#") or not line.strip(): continue
    p = line.strip().split("|")
    if len(p) != 3 or S.qfit(g, p[2], 52)[0] is None: bad += 1; print("does not fit:", line)
assert bad == 0
S.history(g, app, h[0]); snap('40_this_day_in_history')
print("feature checks passed")
