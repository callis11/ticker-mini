"""Draws every screen with stand-in data into out/screens/, and a contact sheet (out/contact_sheet.png) made to look
like the panels.  Run by run_tests.py, or by itself."""
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
sys.path[:0] = [HERE, os.path.dirname(HERE)]
os.environ.setdefault("TZ", "America/Detroit")
import fake_espn                                            # noqa: E402
os.environ["SBT_FAKE"] = "127.0.0.1:%d" % fake_espn.start()
os.environ["SBT_DATA"] = tempfile.mkdtemp(prefix="sbt-")
os.environ["SBT_BOOT"] = tempfile.mkdtemp(prefix="sbt-boot-")
import tp_data                                              # noqa: E402
import tp_screens as S                                      # noqa: E402
import ticker_pi                                            # noqa: E402
from PIL import Image, ImageDraw                            # noqa: E402

TEAMS = [["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"], ["CFB", "127", "MSU", "Michigan St", "18453b", "ffffff"], ["CBB", "127", "MSU", "Michigan St", "18453b", "ffffff"],
         ["NBA", "8", "DET", "Pistons", "1d42ba", "c8102e"], ["NHL", "5", "DET", "Red Wings", "e30526", "ffffff"], ["MLB", "6", "DET", "Tigers", "0a2240", "ff4713"]]


def settle(app, seconds=40):
    """Run the download loop until everything has arrived."""
    end = time.monotonic() + seconds
    idle = 0
    while time.monotonic() < end and idle < 12:
        app.data_beat = time.monotonic()
        app.data_step()
        idle = 0 if app.busy else idle + 1
        time.sleep(.02)
    return not app.busy


def ready(extras=True, **cfg):
    for x in ("config.json", "config.json.bak"):                # every test starts from a fresh ticker
        if os.path.exists(os.path.join(ticker_pi.DATA, x)):
            os.remove(os.path.join(ticker_pi.DATA, x))
    app = ticker_pi.App("none", 0, processes=False, wifi=False)
    app.cfg["welcomed"] = True
    app.msg = None
    base = {"mode": "mix", "live": "turns", "teams": TEAMS, "places": ["49282"], "leagues": list(ticker_pi.LEAGUE_ORDER)}
    if extras:                                                    # the tests look at everything; a new ticker starts with these off
        base.update(grid=True, standings=True, rankings=True, news=True, detail=True)
    app.apply(dict(base, **cfg))
    return app


def leds(im, k=6):
    """The picture as round lights on black, like the panels."""
    big = im.resize((im.width * k, im.height * k), Image.NEAREST)
    m = Image.new("L", (k * 4, k * 4), 0)
    ImageDraw.Draw(m).ellipse((1, 1, k * 4 - 2, k * 4 - 2), fill=255)
    m = m.resize((k, k), Image.LANCZOS)
    mask = Image.new("L", big.size)
    for x in range(0, big.width, k):
        mask.paste(m, (x, 0))
    row = mask.crop((0, 0, big.width, k))
    for y in range(0, big.height, k):
        mask.paste(row, (0, y))
    return Image.composite(big, Image.new("RGB", big.size, (10, 10, 11)), mask)


def sheet(shots, path, cols=4, k=3):
    from tp_draw import _ttf
    w, h = 128 * k, 64 * k
    f = _ttf("b", 20)
    rows = (len(shots) + cols - 1) // cols
    im = Image.new("RGB", (cols * (w + 16) + 16, rows * (h + 40) + 16), (34, 35, 39))
    d = ImageDraw.Draw(im)
    for i, (name, p) in enumerate(shots):
        x, y = 16 + (i % cols) * (w + 16), 12 + (i // cols) * (h + 40)
        im.paste(leds(p, k), (x, y + 24))
        d.text((x, y), name, font=f, fill=(225, 225, 225))
    im.save(path)


def main():
    shutil.rmtree(os.path.join(OUT, "screens"), ignore_errors=True)
    os.makedirs(os.path.join(OUT, "screens"))
    app = ready()
    assert settle(app), "downloads did not finish"
    assert not app.errors, app.errors
    shots = []

    def snap(name, im):
        assert im.size == (128, 64) and im.mode == "RGB"
        assert im.getbbox(), name + " is empty"
        im.save(os.path.join(OUT, "screens", "%02d_%s.png" % (len(shots) + 1, name.lower().replace(" ", "_").replace("/", "-"))))
        shots.append((name, im.copy()))
    G = {g.id: g for v in app.boards.values() for g in v if hasattr(g, "a")}
    my, D = G["401"], app.details["401"]
    app.accent = app.game_day()
    app.strip = S.build_strip(app)
    app.strip.save(os.path.join(OUT, "bottom_line.png"))

    def low(im, x):
        S.bottom(app, im, app.strip, x)
        return im

    def low2(im, strip, x):
        S.bottom(app, im, strip, x)
        return im
    real = time.time
    snap("My team live", S.sports(app, my))
    time.time = lambda: real() // 5 * 5 + 2.6
    snap("My team and the other scores", low(S.sports(app, my, 40), 330))
    snap("Main basketball", low(S.sports(app, G["501"], 40), 330))
    snap("Main baseball", low(S.sports(app, G["701"], 40), 330))
    snap("Main final", low(S.sports(app, G["503"], 40), 330))
    snap("Down and distance", S.sports(app, G["402"]))
    time.time = real
    snap("Before the game", S.sports(app, G["405"]))
    snap("Final", S.sports(app, G["404"]))
    snap("Basketball live", S.sports(app, G["501"]))
    snap("Baseball live", S.sports(app, G["701"]))
    snap("Soccer live", S.sports(app, G["951"]))
    snap("Last week", S.sports(app, app.past["NFL"][1]))
    snap("Live now 4 games", S.grid(app, app.live()[:4]))
    snap("Live now more", S.grid(app, [G["701"], G["951"], G["501"], G["404"]]))
    snap("Last play", S.play(app, my, D, 0))
    snap("Baseball play", S.play(app, G["701"], None, 0))
    snap("Leaders", S.leaders(app, my, D))
    snap("Team stats", S.stats(app, my, D))
    snap("Scoring summary", S.scoring(app, my, D, 0))
    snap("Win chance", S.winprob(app, my, .64))
    snap("Team card live", S.team_card(app, TEAMS[0]))
    snap("Team card next", S.team_card(app, TEAMS[1]))
    snap("Next 3 games", S.team_sched(app, TEAMS[0], [g for g in app.nexts["NFL8"] if g.when > time.time()]))
    snap("My teams", S.teams(app, 0))
    lg, ti, rows = app.my_tables()[0]
    snap("Standings", app.draw("table", (lg, ti, rows), 0, 9, False))
    x = [t for t in app.my_tables() if t[0] == "CFB"][0]
    snap("Conference rolling", app.draw("table", x, 6, 12, False))
    snap("Top 25", app.draw("rank", "CFB", 0, 20, False))
    snap("Golf", app.draw("field", app.boards["PGA"][0], 0, 12, False))
    snap("NASCAR", app.draw("field", app.boards["NASCAR"][0], 0, 12, False))
    snap("Team news", S.news(app, TEAMS[0], app.heads["NFL8"][0]))
    A = lambda w, t, line, k, who=None: app.mk(w, t, line, k, who)
    td = A("TOUCHDOWN", TEAMS[0], "DET 24  GB 14", "td")
    snap("Touchdown 1", S.alert(app, td, .6))
    snap("Touchdown 2", S.alert(app, td, 2.6))
    snap("Touchdown 3", S.alert(app, td, 5))
    snap("Goal", S.alert(app, A("GOAL", TEAMS[4], "DET 4  CHI 2", "goal"), 2.5))
    hr = A("HOME RUN", TEAMS[5], "DET 6  CLE 4", "homer")
    snap("Home run 1", S.alert(app, hr, .9))
    snap("Home run 2", S.alert(app, hr, 3.1))
    snap("Buzzer beater", S.alert(app, A("BUZZER BEATER", TEAMS[3], "DET 104  BOS 102", "buzzer"), 2.4))
    win = A("FINAL", TEAMS[0], "DET 31  GB 17", "win", "LIONS WIN")
    snap("Win 1", S.alert(app, win, .8))
    snap("Win 2", S.alert(app, win, 6))
    up = S.Alert("UPSET ALERT", "#1 OSU TRAILS", "OSU 55  IU 58", (255, 50, 50), "upset", G["852"].a, "CBB")
    snap("Upset alert", S.alert(app, up, 5))
    t = [q for q in app.trivia.q if "Barry Sanders" in q[1]][0]
    snap("Trivia with scores", low(S.trivia(app, t, low=True), 150))
    snap("Trivia answer", S.trivia(app, t, True))
    long = max(app.trivia.q, key=lambda q: len(q[1]))
    snap("Longest question", S.trivia(app, long))
    snap("On this day", S.history(app, tp_data.history_today(os.path.join(ticker_pi.BOARD, "history.txt"), 1, 14)[0]))
    w = app.wx
    snap("Weather", S.weather(app, w, "Somerset Center"))
    snap("Weather with scores", low(S.weather(app, w, "Somerset Center", True), 420))
    snap("Weather rain", S.weather(app, dict(w, temp=71, feels=74, code=63, days=[("SAT", 63, 74, 60), ("SUN", 95, 80, 62), ("MON", 2, 77, 58), ("TUE", 0, 82, 61)]), "Ann Arbor"))
    snap("Weather warning", S.warn(app, ("WINTER STORM WARNING", "7:00 PM"), 3))
    snap("Stocks", S.stocks(app, ["^GSPC", "^DJI", "^IXIC"]))
    for sym, price, pct, op in (("AAPL", 278.52, .84, False), ("NVDA", 1023.4, -3.63, False), ("BRK.B", 512.07, 0, False)):
        app.quotes[sym] = {"sym": sym, "name": sym, "price": price, "pct": pct, "open": op}
    snap("Stocks after the close", S.stocks(app, ["AAPL", "NVDA", "BRK.B"]))
    items = app.news_items()
    snap("News", S.headline(app, items[0]))
    snap("News long headline", S.headline(app, ("Winter storm expected to bring a foot of snow to the Great Lakes, with travel warnings from Chicago to Buffalo", "The Stand-in Morning Gazette", "top")))
    snap("Business news", S.headline(app, ("Automaker announces a new battery plant in the Midwest", "The Example Street Journal", "business")))
    app.cfg["bot"] = "stocks"
    st = S.build_strip(app)
    snap("Stocks on the bottom line", low2(S.weather(app, w, "Somerset Center", True), st, 118))
    app.cfg["bot"] = "news"
    st = S.build_strip(app)
    snap("News on the bottom line", low2(S.clock(app, "", True), st, 150))
    app.cfg["bot"] = "scores"
    snap("Clock", low(S.clock(app, "", True), 700))
    snap("Message", S.note(app, "Merry Christmas Mike - from Andrew"))
    app.cfg["logo"] = 40
    snap("Medium logos live", low(S.sports(app, my), 260))
    snap("Medium logos before", low(S.sports(app, G["405"]), 560))
    app.cfg["logo"] = 0
    snap("No logos live", low(S.sports(app, my), 260))
    app.cfg["logo"] = 48
    app.logos.on = False
    snap("Logo still coming", S.sports(app, G["403"]))
    app.logos.on = True
    snap("Wi-Fi setup 1", S.setup(app, ticker_pi.AP_NAME, "192.168.4.1", "", False, 0))
    snap("Wi-Fi setup 2", S.setup(app, ticker_pi.AP_NAME, "192.168.4.1", "", False, 11))
    snap("Wi-Fi not found", S.setup(app, ticker_pi.AP_NAME, "192.168.4.1", "58205820", True, 0))
    snap("Phone page address", S.link(app, "192.168.1.50", "4821"))
    snap("Starting", S.message(app, [("SCOREBOXTICKER", S.GOLD), ("STARTING", S.GREY)]))
    sheet(shots, os.path.join(OUT, "contact_sheet.png"))
    print(len(shots), "screens drawn")
    return app


if __name__ == "__main__":
    main()
