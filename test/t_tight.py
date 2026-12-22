# A game's state between the logos is said in whole words ("2ND", "HALF", "1ST&G"), never chopped mid-word ("2ND HAL").
import sys, os
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import time
import interstate75, tk_data, tk_gfx, tk_screens as S
g = tk_gfx.Gfx()
for t, room, want in (("2ND HALF", 36, "2ND"), ("1ST HALF", 36, "1ST"), ("HALFTIME", 32, "HALF"), ("INTERMISSION", 36, "INT"), ("SHOOTOUT", 32, "SO"),
                      ("1ST & GOAL", 36, "1ST&G"), ("4TH & INCHES", 36, "4TH&IN"), ("2ND & 10", 36, "2ND & 10"), ("3RD & 7", 36, "3RD & 7"),
                      ("BOTTOM", 32, "BOT"), ("DELAYED", 32, "DELAY"), ("POSTPONED", 36, "PPD"), ("3RD", 36, "3RD"), ("9:12", 32, "9:12"),
                      ("4:31 2ND HALF", 42, "4:31 2ND"), ("END 1ST HALF", 42, "END 1ST"), ("1ST INTERMISSION", 42, "1ST INT"),
                      ("BOTTOM 10TH", 42, "BOT 10TH"), ("RAIN DELAY", 42, "DELAY"), ("HALFTIME", 42, "HALFTIME")):
    got = S.tight(g, t, room)
    assert got == want and g.fwidth(got, "h8") <= room, (t, room, got)
for n in ("1ST", "2ND", "3RD", "4TH"):                      # every down and distance fits the big-logo gap without losing a letter
    for d in [str(i) for i in range(1, 40)] + ["GOAL", "INCHES"]:
        t = n + " & " + d
        got = S.tight(g, t, 36)
        assert got in (t, t.replace(" & ", "&"), t.replace(" & ", "&").replace("GOAL", "G").replace("INCHES", "IN")), (t, got)
said = []
real = g.fctext
g.fctext = lambda t, *a: (said.append(t), real(t, *a))[1]
real2 = g.ftext
g.ftext = lambda t, *a: (said.append(t), real2(t, *a))[1]
class App: pass
app = App(); app.cfg = {'logos': True, 'teams': []}; app.off = -5 * 3600
OK = {"61", "70", "2", "3", "14", "17", "5", "4", "GB", "DET", "CBB", "NHL", "NFL", "MLB", "4:31", "2ND", "4:31 2ND", "HALF", "HALFTIME", "1ST", "INT", "1ST INT", "SO",
      "9:12", "3RD", "9:12 3RD", "1ST&G", "1ST&GOAL", "1ST & GOAL", "4TH&IN", "BOT", "10TH", "BOT 10TH", "END", "END 1ST", "DELAY", "DELAYED", ""}
for lg, a, b, d, down in (("CBB", "61", "70", "4:31 - 2nd Half", ""), ("CBB", "61", "70", "Halftime", ""), ("CBB", "61", "70", "End of 1st Half", ""), ("NHL", "2", "3", "1st Intermission", ""),
                          ("NHL", "2", "3", "Shootout", ""), ("NFL", "14", "17", "9:12 - 3rd", "1st & Goal"), ("NFL", "14", "17", "9:12 - 3rd", "4th & Inches"),
                          ("NFL", "14", "17", "Delayed", ""), ("MLB", "5", "4", "Bottom 10th", "")):
    for turn in (0, 1):
        for logo in (48, 40):
            S.LOGO = logo
            gm = tk_data.Game(lg); gm.id = "x"; gm.state = "in"; gm.detail = d; gm.when = time.time() - 3000; gm.down = down
            for nm, sc, home in (("GB", a, False), ("DET", b, True)):
                s = tk_data.Side(); s.abbr = nm; s.score = sc; s.color = '0076b6'; s.alt = 'bbbbbb'; s.rec = ''; s.rank = 99; s.id = nm; s.home = home
                if home: gm.h = s
                else: gm.a = s
            del said[:]
            S.sports(g, app, gm)
            odd = [t for t in said if t not in OK and "PM" not in t and "AM" not in t]
            assert not odd, (lg, d, down, logo, odd)
        if down and turn == 0:
            time.sleep(2.6)                      # the down and the period take turns every 2.5 seconds
S.LOGO = 48
print("game states: whole words between the logos, nothing chopped")
