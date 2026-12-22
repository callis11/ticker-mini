#!/usr/bin/env python3
"""ScoreBoxTicker: is this Pi healthy?  Best with nothing on its pins (no screen, no wires).  With the bonnet on it
still works, and it also says whether the bonnet's smooth-picture wire (hole 4 to hole 18) is soldered.

    curl -sSL https://raw.githubusercontent.com/callis11/ticker-mini/main/pi/check.py | sudo python3 -

Checks each pin the panels use, power, heat, Wi-Fi, the ticker program, and what ESPN really answers. Changes nothing.
"""
import os
import re
import shutil
import subprocess
import sys

PINS = {4: 7, 5: 29, 6: 31, 7: 26, 8: 24, 9: 21, 10: 19, 11: 23, 12: 32, 13: 33, 15: 10, 16: 36, 17: 11, 18: 12, 20: 38, 21: 40,
        22: 15, 23: 16, 24: 18, 25: 22, 26: 37, 27: 13}            # GPIO number: place on the 40-pin header
APP = os.environ.get("SBT_APP", "/opt/scoreboxticker")
bad = []


def sh(*a):
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def say(ok, what, more=""):
    print("%-5s %s%s" % ("ok" if ok else "BAD" if ok is False else "--", what, ": " + more if more else ""), flush=True)
    if ok is False:
        bad.append(what)


def pins():
    if not shutil.which("pinctrl"):
        return say(None, "pins", "not checked (no pinctrl on this system)")
    wrong = []
    for g, place in PINS.items():
        if g in (4, 18):                       # a bonnet's smooth-picture wire joins these two: the other one lets go first
            sh("pinctrl", "set", str(22 - g), "ip", "pn")
        for how, want in ((("ip", "pu"), "hi"), (("ip", "pd"), "lo"), (("op", "dh"), "hi"), (("op", "dl"), "lo")):
            sh("pinctrl", "set", str(g), *how)
            m = re.search(r"\|\s*(hi|lo)", sh("pinctrl", "get", str(g)))
            if not m or m[1] != want:
                wrong.append("header pin %d (GPIO%d) %s" % (place, g, "will not go " + ("high" if want == "hi" else "low")))
                break
        sh("pinctrl", "set", str(g), "ip", "pn" if g in (4, 18) else "pd")
    say(not wrong, "all %d pins the screens use" % len(PINS), "; ".join(wrong))
    seen = []                                  # GPIO18 pulled low, then high, while GPIO4 is driven high and low
    for pull in ("pd", "pu"):
        sh("pinctrl", "set", "18", "ip", pull)
        for drive in ("dh", "dl"):
            sh("pinctrl", "set", "4", "op", drive)
            m = re.search(r"\|\s*(hi|lo)", sh("pinctrl", "get", "18"))
            seen.append(m[1] if m else "?")
    sh("pinctrl", "set", "4", "ip", "pu")
    sh("pinctrl", "set", "18", "ip", "pn")
    say(None, "bonnet's smooth-picture wire (hole 4 to hole 18)", "soldered: the ticker will use the smooth signal" if seen == ["hi", "lo", "hi", "lo"]
        else "not there (fine without a bonnet; with one, the picture works and the wire only takes out a faint shimmer)" if seen == ["lo", "lo", "hi", "hi"]
        else "could not tell (%s)" % " ".join(seen))


def espn():
    sys.path.insert(0, APP + "/pi")
    try:
        import tp_data as t
    except ImportError:
        return say(None, "ESPN pages", "not checked (the ticker is not installed yet)")

    def one(name, f):
        try:
            r = f()
            say(bool(r) or None, name, str(r) if r else "nothing there")
            return r
        except Exception as e:
            say(False, name, repr(e)[:120])
    games = {}
    for lg in ("NFL", "NBA", "NHL", "CFB", "CBB", "PGA", "NASCAR"):
        def board(lg=lg):
            games[lg] = t.fetch_board(lg)
            return "%d found, %d live" % (len(games[lg]), sum(g.state == "in" for g in games[lg]))
        one(lg + " scores", board)
    for lg in ("NFL", "NBA", "NHL", "CFB", "CBB"):
        one(lg + " standings", lambda lg=lg: ", ".join("%s (%d)" % (a, len(b)) for a, b in t.fetch_standings(lg)[:3]))
    for lg in ("CFB", "CBB"):
        one(lg + " Top 25", lambda lg=lg: (lambda r: r and "%s, %d teams, first %s" % (r[0], len(r[1]), r[1][0][1]))(t.fetch_rankings(lg)))
    one("Lions news", lambda: "%d headlines" % len(t.fetch_news("NFL", "8")))
    one("Lions page", lambda: str({k: v for k, v in t.fetch_team("NFL", "8")[1].items() if k in ("rec", "stand")}))

    def sched():
        last, nxt, run = t.fetch_schedule("NFL", "8")
        return "last game %s, %d to come, streak %s" % ("found" if last else "missing", len(nxt), run or "none")
    one("Lions schedule", sched)

    if not hasattr(t, "fetch_stocks"):
        say(None, "stocks and news", "not checked (the ticker on this Pi is older than version 3.3: update it, then run this again)")
    else:
        def prices():
            r = t.fetch_stocks(["^GSPC", "^DJI", "AAPL"])
            return ", ".join("%s %s %s" % (q["name"], t.price_text(q["price"]), t.pct_text(q["pct"], True)) for q in r["quotes"]) + (
                "" if any(q["open"] for q in r["quotes"]) else " (market closed)")
        one("stock prices", prices)
        one("a wrong stock symbol", lambda: "told apart: " + ",".join(t.fetch_stocks(["AAPL", "ZZZZQ"])["bad"]))
        for topic, (label, _, feeds) in t.NEWS.items():                   # every feed in line, so we know which ones answer here
            for host, path, who in feeds:
                def feed(host=host, path=path, who=who):
                    rows = t.fetch_feed(host, path, who, ["NFL", "NBA"])
                    return "%d headlines, first: %s%s" % (len(rows), rows[0][0][:48], " (%s)" % rows[0][1] if rows[0][1] else "") if rows else ""
                one("news, %s, from %s" % (label.lower(), "ESPN's lists" if host == "espn" else host), feed)
    for lg in ("NFL", "NBA", "NHL"):
        g = next((g for s in ("in", "post") for g in games.get(lg, ()) if g.state == s), None)
        if g:
            def detail(lg=lg, g=g):
                d = t.fetch_detail(lg, g.id)
                return "%d leaders, %d stats, %d scores, win chance %s" % (len(d.leaders), len(d.stats), len(d.scoring), "yes" if d.wp is not None else "no")
            one(lg + " game details", detail)


def main():
    if os.geteuid():
        sys.exit("Start it with sudo.")
    print("ScoreBoxTicker check - copy everything below\n")
    try:
        with open("/proc/device-tree/model") as f:
            print("     ", f.read().strip("\0"))
    except OSError:
        pass
    m = re.search(r"0x([0-9a-f]+)", sh("vcgencmd", "get_throttled"))
    n = int(m[1], 16) if m else None
    say(None if n is None else not n & 0x10001, "power", "" if n is None else "low right now" if n & 1 else "has dipped since it started" if n & 0x10000 else "steady")
    m = re.search(r"([\d.]+)", sh("vcgencmd", "measure_temp"))
    if m:
        say(float(m[1]) < 75, "heat", "%d F" % (float(m[1]) * 9 / 5 + 32))
    say(None, "network", sh("hostname", "-I") or "no address")
    was = sh("systemctl", "is-active", "scoreboxticker") == "active"
    say(was or None, "ticker program", "running" if was else "not running")
    if was:
        subprocess.run(["systemctl", "stop", "scoreboxticker"])     # it uses the same pins
    try:
        pins()
    finally:
        if was:
            subprocess.run(["systemctl", "start", "scoreboxticker"])
    espn()
    print("\n" + ("PROBLEMS: " + ", ".join(bad) if bad else "ALL GOOD"))


if __name__ == "__main__":
    main()
