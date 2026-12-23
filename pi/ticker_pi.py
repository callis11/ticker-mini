#!/usr/bin/env python3
"""ScoreBoxTicker, Raspberry Pi version - sports, weather and trivia on two 64x64 LED panels (128 x 64 dots).

The gift ticker's bigger brother: same phone page, same settings, the bar ticker's look, and room for every game.
    sudo python3 ticker_pi.py                 on the Pi (normally started by boot.py)
    python3 ticker_pi.py --emulator           on a computer, with RGBMatrixEmulator
    python3 ticker_pi.py --none --port 8080   no panels: the picture is at /frame.png
"""
import argparse
import concurrent.futures as cf
import json
import multiprocessing
import os
import queue
import random
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tp_data                                                                                # noqa: E402
from tp_data import TEAM_LEAGUES, LEAGUE_ORDER, FIELD, team_rgb                              # noqa: E402

VERSION = "3.20"
BOARD = os.path.join(os.path.dirname(HERE), "board")
DATA = os.environ.get("SBT_DATA", "/var/lib/scoreboxticker")
BOOT = os.environ.get("SBT_BOOT", "/boot/firmware")
AP_NAME = "ScoreBoxTicker-Setup"
LIVES = ("line", "full", "turns")        # while my team plays: their game + the bottom line, their game alone, or take turns
MODES = ("mix", "sports", "weather", "trivia", "news", "stocks")
BOTS = ("scores", "live", "weather", "stocks", "news", "clock", "off")
LINE_PARTS = ("live", "scores", "weather", "news", "stocks", "clock")   # what the bottom line can carry, in this order
MAPPINGS = ("auto", "adafruit-hat-pwm", "adafruit-hat", "regular")   # how the panel is connected ("auto": a bonnet, wire or not)
REFRESH = (100, 120, 150, 0)             # the panel held steady at so many redraws a second, or (0) as fast as the Pi can
SHOW = ("mine", "live", "close", "next", "done")          # which games take turns on the big screen
SPEEDS = {1: 25, 2: 33, 3: 50}           # how fast the bottom line goes by, in dots a second: slow, normal, fast
LAYOUTS = ("line", "full")              # with a bottom line where a screen has room for it, or every screen full
# The same settings as the small board (board/main.py), so a friend's settings carry straight over ...
DEFAULT = {"ssid": "", "pw": "", "name": "ticker", "place": "", "town": "", "lat": None, "lon": None, "off": 0,
           "mode": "mix", "bright": 75, "amps": 4, "tone": 1, "logo": 40, "logos": True, "alerts": True,
           "teams": [["CFB", "127", "MSU", "Michigan St", "18453b", "ffffff"], ["CBB", "127", "MSU", "Michigan St", "18453b", "ffffff"],
                     ["NFL", "8", "DET", "Lions", "0076b6", "bbbbbb"], ["MLB", "6", "DET", "Tigers", "0c2340", "fa4616"],
                     ["NBA", "8", "DET", "Pistons", "c8102e", "1d42ba"]],
           "bot": "scores", "bot_all": False, "hold": False, "delay": 0,
           "leagues": ["NFL", "NBA", "NHL", "MLB", "CFB", "CBB"], "cats_off": [], "sleep": None,
           "order": "RGB", "panel": "generic", "pin": "", "ap_key": "", "places": [], "welcomed": False,
           "setup_lock": False, "night": "off", "note": "", "note_until": 0, "upsets": True, "wxwarn": True, "close": True, "bigplays": True,
           "auto_update": True, "wifi_new": False,
           # ... and the new ones, for what only the Pi can do
           # (the extras start off: a friend's ticker is about their teams, last night's games, weather and trivia)
           "grid": False, "college_all": False, "detail": False, "cards": True, "standings": False, "rankings": False,
           "news": False, "anim": True, "cfgv": 8,
           # stocks and news headlines (3.3): both take a turn in Mix, and either can run along the bottom line
           "stocks_on": True, "stocks": ["^GSPC", "^DJI", "^IXIC"], "headlines": True, "topics": ["top"], "outlets": ["fox", "espn"], "zone": "", "hw": "", "last_ip": "",
           "live": "line", "pick": None,
           # 3.4: the bottom line carries several things in turn (default: other scores, weather, news), and
           # "full" keeps it off every screen but my team's game
           "bots": ["scores", "weather", "news"], "layout": "line",
           # 3.9: which games take turns: my teams', live, close, coming up, finished
           "show": ["mine", "live", "next", "done"],
           "speed": 2,                  # 3.12: the bottom line's speed (SPEEDS)
           "quiet": True,               # a Pi 3's USB and network-cable sockets switched off while it runs (see hush).
                                        # 3.14 had it off; on from 3.16: on the first real Pi 3B+ it was the whole cure
           "mapping": "auto", "slowdown": 2, "pwm_bits": 8, "pwm_lsb": 260, "refresh": 100}
SWITCHES = ("stocks_on", "headlines", "logos", "alerts", "bot_all", "hold", "upsets", "close", "bigplays", "wxwarn", "auto_update", "setup_lock", "welcomed",
            "grid", "college_all", "detail", "cards", "standings", "rankings", "news", "anim")
KEEP = ("order", "panel", "ap_key", "mapping", "slowdown", "pwm_bits", "pwm_lsb", "refresh", "amps", "hw")   # belong to the parts, not the owner
MAX_TEAMS = 40


def clean_bots(v):
    """The bottom line's parts, known ones only, in their set order.  Date and time only ever goes on its own."""
    v = [x for x in LINE_PARTS if x in (v if isinstance(v, list) else [])]
    return [x for x in v if x != "clock"] if len(v) > 1 else v


def fresh():
    return json.loads(json.dumps(DEFAULT))


def set_aside(cmdline, core=3):
    """Does the kernel's start-up line keep this core for the LED library?  install.sh writes isolcpus=3; the LED
    library's own guides write longer forms of the same thing (isolcpus=domain,managed_irq,3 or ...,2,3 or 2-3), and
    until 3.15 those made Status say the core was NOT set aside."""
    for w in cmdline.split():
        if w.startswith("isolcpus="):
            for part in w[9:].split(","):
                a, _, b = part.partition("-")
                if a.isdigit() and (int(a) <= core <= int(b) if b.isdigit() else int(a) == core):
                    return True
    return False


def clean_cfg(d):
    """Settings read from a file: anything missing or the wrong kind gets its usual value."""
    c = fresh()
    if isinstance(d, dict):
        for k, v in d.items():
            if k not in c:
                continue
            w = c[k]
            if k in ("lat", "lon"):
                ok = v is None or isinstance(v, (int, float))
            elif k == "sleep":
                ok = v is None or (isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) and 0 <= x < 24 for x in v))
            elif k == "pick":
                ok = v is None or (isinstance(v, list) and len(v) == 2 and v[0] in TEAM_LEAGUES and isinstance(v[1], str))
            elif isinstance(w, bool):
                ok = isinstance(v, bool)
            elif isinstance(w, (int, float)):
                ok = isinstance(v, (int, float)) and not isinstance(v, bool)
            else:
                ok = isinstance(v, type(w))
            if ok:
                c[k] = v
        if not isinstance(d.get("cfgv"), int) or d["cfgv"] < 2:      # before 3.2 the extras started on: start them off
            for k in ("grid", "college_all", "detail", "standings", "rankings", "news"):
                c[k] = False
        if not isinstance(d.get("cfgv"), int) or d["cfgv"] < 3:      # before 3.8 the bonnet's wire had to be picked by hand, and a
            if c["mapping"] != "adafruit-hat":                       # ticker tried on loose jumper wires stayed set for them
                c["mapping"] = "auto"
        if "live" not in d:                 # settings from before 3.1, or from a small board
            c["live"] = "full" if c["hold"] else "line"
        if not isinstance(d.get("cfgv"), int) or d["cfgv"] < 4:      # 3.10: seen on the first real panel, 9 and 11 shades flicker
            c["pwm_bits"] = min(c["pwm_bits"], 8)                    # on a Pi 3; 8 is what the bar ticker runs (steady)
        if not isinstance(d.get("cfgv"), int) or d["cfgv"] < 5:      # 3.13: a Pi 3 cannot keep its interrupts off the core that
            if c["refresh"] in (0, 200) and c["pwm_lsb"] == 130:     # drives the LEDs, and each one showed as a flicker: the panel
                c["refresh"], c["pwm_lsb"] = 100, 260                # is held at 100 redraws a second, with pulses twice as long
                                                                     # so the picture stays as bright as it was
        if not isinstance(d.get("cfgv"), int) or d["cfgv"] < 6:      # 3.16: Dec 23, on a real Pi 3B+, switching the USB side off
            c["quiet"] = True                                        # took 2,036 interrupts a second off the LED core and the
                                                                     # flicker went ("that did it"): on for everyone, once
        if not isinstance(d.get("cfgv"), int) or d["cfgv"] < 7:      # 3.19: "With a bottom line" now puts it under the games too,
            if c["layout"] == "line" and c["logo"] == 48:            # which big logos leave no room for (before, big logos
                c["logo"] = 40                                       # quietly kept games full screen and the switch looked
                                                                     # broken): the setting says what the panel shows
        if not isinstance(d.get("cfgv"), int) or d["cfgv"] < 8:      # 3.20: "news default Fox and ESPN".  Choosing outlets is hours
            if c.get("outlets") == ["fox"]:                          # old (3.17) and Fox alone was only its starting value: those
                c["outlets"] = ["fox", "espn"]                       # move on, once.  Any other choice, and ESPN turned off after
        c["cfgv"] = 8                                                # this, is theirs and stays
    if c["live"] not in LIVES:
        c["live"] = "line"
    if isinstance(d, dict) and d and not isinstance(d.get("bots"), list):   # from before 3.4, or a small board: one thing
        b = c.get("bot", "scores")
        c["bots"] = list(DEFAULT["bots"]) if b == "scores" else [] if b == "off" else [b]
    c["bots"] = clean_bots(c["bots"])
    c["show"] = [x for x in SHOW if x in c["show"]] or list(DEFAULT["show"])
    if c["speed"] not in SPEEDS:
        c["speed"] = 2
    if c["refresh"] not in REFRESH:
        c["refresh"] = 100
    c["quiet"] = c["quiet"] is True
    if c["layout"] not in LAYOUTS:
        c["layout"] = "line"
    if c["mapping"] not in MAPPINGS:
        c["mapping"] = "auto"
    c["teams"] = clean_teams(c["teams"])
    c["places"] = [[str(p[0]), str(p[1]), p[2], p[3]] for p in c["places"] if isinstance(p, list) and len(p) == 4][:3]
    if not c["places"] and c["place"]:
        c["places"] = [[c["place"], c["town"], c["lat"], c["lon"]]]
    c["leagues"] = [x for x in LEAGUE_ORDER if x in c["leagues"]]
    c["stocks"] = tp_data.clean_symbols(c["stocks"])
    c["topics"] = [x for x in tp_data.NEWS if x in c["topics"]]
    c["outlets"] = [x for x in tp_data.OUTLETS if x in c["outlets"]] or list(DEFAULT["outlets"])
    if c["hw"] != "pi":                     # settings that came from a small board: its power plug was a different one
        c["hw"], c["amps"] = "pi", 4
    return c


def clean_teams(v):
    out = []
    for t in v if isinstance(v, list) else []:
        if isinstance(t, list) and len(t) >= 6 and t[0] in TEAM_LEAGUES and str(t[1]).isdigit():
            hexs = [x if re.fullmatch(r"[0-9a-fA-F]{6}", str(x)) else "" for x in t[4:6]]
            x = [t[0], str(t[1]), str(t[2])[:6], str(t[3])[:24], hexs[0], hexs[1]]
            if x[:2] not in [y[:2] for y in out]:
                out.append(x)
    return out[:MAX_TEAMS]


def cfg_path():
    return os.path.join(DATA, "config.json")


def load_cfg():
    for p in (cfg_path(), cfg_path() + ".bak"):
        try:
            with open(p) as f:
                return clean_cfg(json.load(f))
        except (OSError, ValueError):
            continue
    return clean_cfg({"hw": "pi"})


_saving = threading.Lock()


def save_cfg(c):
    """Never leaves half a file: written beside the old one, flushed to the card, then swapped in."""
    with _saving:                           # (two saves at once would trip over each other's half-written file)
        _save(c)


def _save(c):
    p = cfg_path()
    text = json.dumps(c)
    for q in (p, p + ".bak"):
        with open(q + ".new", "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(q + ".new", q)
    try:
        fd = os.open(DATA, os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    except OSError:                         # (Windows cannot do this to a folder)
        pass


def notify(msg):
    """Tells systemd the ticker is alive (its watchdog restarts a stuck one)."""
    a = os.environ.get("NOTIFY_SOCKET")
    if a:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
                s.connect("\0" + a[1:] if a[0] == "@" else a)
                s.send(msg.encode())
        except OSError:
            pass


def _worker():
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        os.nice(10)                         # the picture always comes first
    except (OSError, AttributeError):       # (Windows has no nice)
        pass


class App:
    def __init__(self, panel="auto", port=80, processes=True, wifi=True):
        import tp_draw
        import tp_screens
        self.d, self.scr = tp_draw, tp_screens
        self.cfg = self.first_settings()
        self.panel = tp_draw.Panel(self.cfg, panel)
        self.logos = tp_draw.Logos(os.path.join(DATA, "logos"))
        self.trivia = tp_data.Trivia(os.path.join(BOARD, "trivia.txt"))
        self.lock = threading.RLock()
        self.processes = processes
        self.wifi = wifi
        self.port = port
        self.web = None
        # what the downloads bring in
        self.boards, self.past, self.team_games = {}, {}, {}
        self.last, self.nexts, self.streaks, self.tstats = {}, {}, {}, {}
        self.details, self.tables, self.ranks, self.heads = {}, {}, {}, {}
        self.quotes, self.quotes_at, self.stocks_bad = {}, 0, []      # stock prices by symbol, when they came, symbols Yahoo does not know
        self.no_place = set()                                         # towns typed in that the map service does not know
        self.stories = {}                                             # kind of news -> [(headline, whose)]
        self.stocki = 0
        self.wx, self.wxs, self.warns, self.warn_seen = None, {}, [], set()
        self.lists = set()
        # download bookkeeping
        self.due, self.busy, self.pend, self.errors = {}, set(), [], []
        self.done_q = queue.Queue()
        self.pool = None
        self.last_ok = time.monotonic()
        self.got_any = False                     # anything downloaded since this start?
        self.data_beat = time.monotonic()
        # what is on the screen
        self.alerts, self.seen, self.useen = [], {}, {}
        self.cseen, self.bseen = {}, {}
        self.plan, self.replan = [], False
        self.cur = None
        self.gen = 0
        self.strip, self.strip_dirty, self.scroll = None, True, 0.0
        self.hz_due, self.draw_t = time.monotonic() + 20, 0.0
        self.beat = 1                                                 # this picture goes up on every so-many-th redraw of the panel
        self.hop, self.hop_dt, self.creep_t = 1, 1 / 42, 0.0          # the bottom line: dots a picture, time a picture takes, the last one
        self.accent = None
        self.rot = self.laps = self.gridi = self.cardi = self.tabi = self.newsi = self.deti = self.hist_i = self.fieldi = 0
        self.link_until, self.link_start = 0, False
        self.msg = [("SCOREBOXTICKER", tp_draw.GOLD), ("STARTING", tp_draw.GREY)]
        self.ip, self.setup, self.lost, self.ap_pw, self.nets = None, False, False, "", []
        self.setup_t0 = 0
        self.dirty = 0
        self.t0 = time.monotonic()
        self.confirmed = False
        self.upd_now, self.upd_day, self.upd_state = False, None, ""
        self.upd_lock = threading.Lock()                     # one look for an update at a time
        self.quit = False
        # 3.14: what interrupts the LED core, and the switch for a Pi 3's USB side (see hush)
        self.sysroot = "/"
        self.leds = self.panel.m is not None and panel != "emulator"
        self.irq = self.irq_seen = self.irq_was = None                # (a second, the busiest); the reading before; a second before the sockets went off
        self.usb_off, self.usb_t, self.usb_note, self.usb_wait, self.usb_marked = False, 0.0, "", False, False
        self.hush_due = self.irq_due = self.usb_hold = 0.0
        now_runs = self.updater_says()
        self.proven = not now_runs or now_runs.get("trial", -1) < 0      # not a new version still on trial (boot.py counts its starts)
        if os.path.exists(self.usb_mark()):
            # the sockets were switched off and the ticker did not get through the two minutes after it (it hung, or
            # the plug was pulled just then): leave them alone from now on, until someone asks again
            self.cfg["quiet"] = False
            save_cfg(self.cfg)
            self.mark(False)
            self.usb_note = "The switch for the Pi's USB sockets turned itself off: the ticker stopped just after using it. "
            print("USB sockets: left on, the ticker stopped just after switching them off last time", flush=True)
        self.synced = False
        self.test_until = 0
        self.jobs_t = 0

    def first_settings(self):
        """Settings saved here; or a small board's config.json left on the card's boot partition from a laptop."""
        os.makedirs(os.path.join(DATA, "teams"), exist_ok=True)
        for n in ("scoreboxticker-config.json", "config.json"):
            p = os.path.join(BOOT, n)
            try:
                with open(p) as f:
                    c = clean_cfg(json.load(f))
                save_cfg(c)
                os.remove(p)                        # it may hold a Wi-Fi password
                print("settings taken from", p)
                return c
            except FileNotFoundError:
                continue
            except (OSError, ValueError) as e:
                print("could not use", p, repr(e))
        return load_cfg()

    # ------------------------------------------------------------ time
    def local(self, t=None):
        t = time.time() if t is None else t
        z = self.cfg.get("zone")
        if z:
            try:
                from zoneinfo import ZoneInfo
                return datetime.fromtimestamp(t, ZoneInfo(z)).timetuple()
            except Exception:
                pass
        return time.gmtime(t + self.cfg.get("off", 0))

    def up(self):
        return time.monotonic() - self.t0

    # ------------------------------------------------------------ settings (the phone page)
    def state(self):
        c = self.cfg
        out = {k: c[k] for k in ("name", "mode", "bright", "tone", "amps", "logo", "hold", "delay", "bot", "place", "town", "teams",
                                 "leagues", "cats_off", "sleep", "order", "night", "note", "note_until", "mapping", "slowdown", "pwm_bits", "live", "pick", "bots", "layout", "show", "speed", "refresh") + SWITCHES}
        out.update(v=VERSION, pi=True, max_teams=MAX_TEAMS, places=[[p[0], p[1]] for p in c["places"]], all=list(TEAM_LEAGUES),
                   all_lg=[[k, tp_data.LEAGUES[k][2]] for k in LEAGUE_ORDER], cats=self.trivia.cats, stocks=c["stocks"], stocks_bad=[x for x in self.stocks_bad if x in c["stocks"]],
                   quotes={q["sym"]: [q["name"], tp_data.price_text(q["price"]), tp_data.pct_text(q["pct"], True)] for q in self.stock_list()},
                   stock_picks=[list(x) for x in tp_data.STOCK_PICKS], max_stocks=tp_data.MAX_STOCKS, stock_names={x: tp_data.stock_name(x) for x in c["stocks"]}, topics=c["topics"],
                   all_topics=[[k, v[0]] for k, v in tp_data.NEWS.items()], outlets=c["outlets"], all_outlets=[[k, v[0]] for k, v in tp_data.OUTLETS.items()], pick_name=self.pick_name(), ip=self.ip, busy=list(self.lists),
                   status=self.status(), wifi=c["ssid"], update="Version " + VERSION + (". " + self.upd_state if self.upd_state else ""),
                   quiet=c["quiet"], usb_off=self.usb_off, usb_note=self.usb_note.strip(), irq=self.irq, irq_was=self.irq_was,
                   mapping_now=self.panel.mapping, hz=self.panel.hz, draw_ms=round(self.draw_t * 1000), places_bad=[p[0] for p in c["places"] if p[2] is None and p[0] in self.no_place])
        return out

    def status(self):
        s = "On for %s. " % (("%d days" % (self.up() // 86400)) if self.up() > 2 * 86400 else ("%d hours" % (self.up() // 3600)) if self.up() > 7200
                             else "%d minutes" % (self.up() // 60))
        mine = {t[0] + t[1] for t in self.cfg["teams"]}
        s += "%d games held, %d live. %d of %d teams' records loaded. %s " % (
            sum(len(v) for v in self.boards.values()), len(self.live()), sum(1 for k in self.tstats if k in mine), len(mine), self.logo_words())
        try:
            with open("/sys/class/thermal/thermal_zone0/temp") as f:
                s += "Temperature %d°F. " % (int(f.read()) / 1000 * 9 / 5 + 32)
        except (OSError, ValueError):
            pass
        v = self.volts()
        if v:
            s += v
        if self.panel.hz:                                     # how steadily the panel is redrawn: what flicker comes down to
            s += "Panel redrawn %d times a second (slowest %d); a picture takes %d ms to draw. " % (self.panel.hz + (round(self.draw_t * 1000),))
            if not self.core_free():
                s += "The Pi's fourth core is NOT set aside for the panel (run the installer again). "
        if self.irq:                                          # what still reaches the core that drives the panel
            s += "The panel's core is interrupted %d times a second%s. " % (
                self.irq[0], " (%s)" % ", ".join("%s %d" % x for x in self.irq[1]) if self.irq[1] else "")
        if self.leds:                                         # which kernel: the LED library's patched one cures a Pi 3's flicker
            s += "The Pi's kernel is %s. " % os.uname().release
        if self.usb_off:
            s += "The Pi's USB and network-cable sockets are off%s. " % (" (%d a second before)" % self.irq_was if self.irq_was is not None else "")
        elif self.usb_note:
            s += self.usb_note
        return s + ("Recent download problems: " + "; ".join(self.errors[-3:]) if self.errors else "No download problems.")

    def logo_words(self):
        want = {self.logos.name(lg, s) for lg, s in self.every_team()}
        left = sum(1 for n in want if n not in self.logos.have and n not in self.logos.none)
        if not want or self.lists:
            return "%d logos saved, getting the lists of teams." % len(self.logos.have)
        return "%d logos saved, %d still to get." % (len(self.logos.have), left) if left else "Every team's logo is saved (%d)." % len(self.logos.have)

    def volts(self):
        """The Pi keeps note of its own power dips: worth showing, they are the usual cause of odd behaviour."""
        if time.monotonic() - getattr(self, "volt_t", -99) > 60:
            self.volt_t = time.monotonic()
            self.volt = ""
            try:
                n = int(subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=3).stdout.split("=")[1], 16)
                if n & 1:
                    self.volt = "Power is LOW right now: turn the brightness down or use a bigger plug. "
                elif n & 0x10000:
                    self.volt = "The power has dipped since it was plugged in. "
            except Exception:
                pass
        return getattr(self, "volt", "")

    def apply(self, d):
        """Take changes sent from the phone page.  Anything odd is ignored."""
        with self.lock:
            c = self.cfg
            for k in list(d):
                try:
                    self._one(c, k, d[k], d)
                except (ValueError, TypeError, IndexError, KeyError, AttributeError) as e:
                    print("bad setting", k, repr(e))
            self.dirty = time.monotonic() + 1.5
            self.strip_dirty = True

    def save_now(self):
        with self.lock:
            self.dirty = 0
            save_cfg(self.cfg)

    def _one(self, c, k, v, d):
        if k in SWITCHES:
            c[k] = bool(v)
            if k == "college_all":
                self.due.pop("b:CFB", None), self.due.pop("b:CBB", None)
            if k not in ("setup_lock", "auto_update"):
                self.replan = True
            if k == "hold" and "live" not in d:                      # copied from a small board
                c["live"] = "full" if v else "line"
        elif k == "live" and v in LIVES:
            c["live"], c["hold"] = v, v == "full"
            self.replan = True
        elif k == "pick":
            g = self.board_game(v) if isinstance(v, list) and len(v) == 2 else None
            c["pick"] = [g.lg, g.id] if g else None
            self.replan = True
        elif k == "mode" and v in MODES:
            c[k] = v
            self.replan = True
        elif k == "bright":
            c[k] = max(5, min(100, int(v)))
        elif k == "logo" and v in (0, 40, 48):
            c[k] = v
            c["logos"] = v != 0
            if v == 48:
                c["layout"] = "full"                          # big logos fill the screen: no room under them for a bottom line
            self.replan = True
        elif k == "tone" and v in (0, 1, 2) or k == "amps" and v in (0, 2, 3, 4, 5, 10) or k == "bot" and v in BOTS or \
                k == "night" and v in ("off", "dim") or k == "order" and v in self.d.ORDERS or \
                k == "mapping" and v in MAPPINGS or k == "slowdown" and v in (0, 1, 2, 3, 4) or \
                k == "pwm_bits" and v in range(5, 12):
            c[k] = v
            if k == "bot":                                             # an older phone page, or a small board's settings
                c["bots"] = [] if v == "off" else list(DEFAULT["bots"]) if v == "scores" else [v]
                self.replan = self.strip_dirty = True
        elif k == "bots" and isinstance(v, list):
            c["bots"] = clean_bots([str(x) for x in v])
            c["bot"] = c["bots"][0] if c["bots"] else "off"
            self.replan = self.strip_dirty = True
        elif k == "show" and isinstance(v, list):
            v = [x for x in SHOW if x in v]
            if v:                                                      # the last one cannot be switched off
                c["show"] = v
                self.replan = True
        elif k == "speed" and v in SPEEDS or k == "refresh" and v in REFRESH:
            c[k] = v
        elif k == "quiet":
            c[k] = v is True
            self.usb_wait, self.usb_note, self.hush_due = False, "", 0.0      # asked (again): look at it afresh, now
        elif k == "layout" and v in LAYOUTS:
            c[k] = v
            if v == "line" and c["logo"] == 48:
                c["logo"] = 40                                # the bottom line goes under the games too: the logos make room
            self.replan = True
        elif k == "delay":
            c[k] = max(0, min(120, int(v)))
        elif k == "place" and "places" not in d:
            self.set_places([v] + [p[0] for p in c["places"][1:]])
        elif k == "places" and isinstance(v, list):
            self.set_places(v)
        elif k == "tz" and isinstance(v, int) and -14 * 3600 <= v <= 14 * 3600 and not self.wx:
            c["off"] = v
        elif k == "zone" and not self.wx and re.fullmatch(r"[A-Za-z0-9_+/-]{1,40}", str(v)):
            from zoneinfo import ZoneInfo
            ZoneInfo(v)                                     # an unknown name stops here
            c["zone"] = v
        elif k == "note":
            c["note"] = " ".join(str(v).split())[:120]
            days = int(d.get("note_days", 0))
            if not c["note"] or days <= 0:
                c["note_until"] = 0
            else:
                t = self.local()
                c["note_until"] = int(time.time()) + 86400 - (t[3] * 3600 + t[4] * 60 + t[5]) + (min(days, 60) - 1) * 86400
            self.replan = True
        elif k == "teams" and isinstance(v, list):
            c["teams"] = clean_teams(v)
            self.replan = True
        elif k == "stocks" and isinstance(v, list):
            c["stocks"] = tp_data.clean_symbols(v)
            self.replan = True
        elif k == "topics" and isinstance(v, list):
            c["topics"] = [x for x in tp_data.NEWS if x in v]
            self.replan = True
        elif k == "outlets" and isinstance(v, list):
            new = [x for x in tp_data.OUTLETS if x in v] or list(DEFAULT["outlets"])
            if new != c["outlets"]:                           # the old outlets' headlines go at once; the new ones are fetched now
                c["outlets"] = new
                self.stories.clear()
                for x in [x for x in self.due if x.startswith("hl:")]:
                    self.due.pop(x, None)                     # (also when going back to outlets asked a few minutes ago)
                self.strip_dirty = self.replan = True
        elif k == "leagues" and isinstance(v, list):
            c["leagues"] = [x for x in LEAGUE_ORDER if x in v]
            self.replan = True
        elif k == "cats_off" and isinstance(v, list):
            c["cats_off"] = [str(x)[:24] for x in v[:40]]
            self.trivia.bag = []
        elif k == "sleep":
            c["sleep"] = [int(v[0]) % 24, int(v[1]) % 24] if isinstance(v, list) and len(v) == 2 else None
        elif k == "name":
            c["name"] = "".join(x for x in str(v).lower() if x.isascii() and (x.isalnum() or x == "-"))[:20] or "ticker"

    def set_places(self, v):
        c = self.cfg
        old = {p[0].lower(): p for p in c["places"]}
        new = []
        for p in v:
            p = str(p[0] if isinstance(p, list) and p else p).strip()[:40]
            if p and p.lower() not in [x[0].lower() for x in new] and len(new) < 3:
                new.append(old.get(p.lower()) or [p, "", None, None])
        c["places"] = new
        self.sync_first()
        self.replan = True

    def sync_first(self):
        """The first town is also kept in the old single-town settings (the bottom line and the clock use it)."""
        c = self.cfg
        f = c["places"][0] if c["places"] else ["", "", None, None]
        c["place"], c["town"], c["lat"], c["lon"] = f
        self.wx = self.wxs.get(f[0])
        self.strip_dirty = True

    def action(self, a):
        c = self.cfg
        if a == "alert":
            self.test_alert()
        elif a == "link":
            self.link_until = time.monotonic() + 15
            self.link_start = False
        elif a == "panels":
            self.test_until = time.monotonic() + 24
        elif a == "update":
            self.upd_now = True
            self.upd_state = "checking..."
        elif a == "restart":
            self.restart_soon()
        elif a == "reboot":
            self.restart_soon(reboot=True)
        elif a in ("forget", "reset"):
            with self.lock:
                if a == "reset":
                    keep = {k: c[k] for k in KEEP}
                    self.cfg = c = fresh()
                    c.update(keep)
                c["ssid"] = c["pw"] = ""
                c["welcomed"] = False
                save_cfg(c)
            self.restart_soon(forget=True)
        else:
            return False
        return True

    def test_alert(self):
        """Goes round the big moments, one per tap."""
        self.ti = getattr(self, "ti", -1) + 1
        ts = self.cfg["teams"] or [["NFL", "0", "TEAM", "YOUR TEAM", "ffb81c", "ffffff"]]
        t = ts[self.ti % len(ts)]
        w, k = {"NFL": ("TOUCHDOWN", "td"), "CFB": ("TOUCHDOWN", "td"), "NHL": ("GOAL", "goal"), "MLB": ("HOME RUN", "homer"),
                "NBA": ("BUZZER BEATER", "buzzer"), "CBB": ("BUZZER BEATER", "buzzer")}.get(t[0], ("GOAL", "goal"))
        self.alerts.append(self.mk(w, t, "TEST ALERT", k))

    def mk(self, word, t, line, kind, who=None):
        s = tp_data.Side(id=t[1], abbr=t[2], color=t[4], alt=t[5])
        return self.scr.Alert(word, who or t[3].upper(), line, team_rgb(t[4], t[5]), kind, s, t[0], team_rgb(t[5], "ffffff"))

    def restart_soon(self, forget=False, reboot=False):
        def go():
            try:
                time.sleep(1.5)
                if self.dirty:
                    self.dirty = 0
                    save_cfg(self.cfg)
                if forget and self.wifi:
                    import tp_net
                    tp_net.forget(DATA)
                if reboot:
                    subprocess.run(["systemctl", "reboot"], timeout=20)
            finally:
                self.quit = True                  # whatever went wrong above, it still starts over
        self.msg = [("ONE MOMENT", self.d.GOLD), ("RESTARTING", self.d.GREY)]
        threading.Thread(target=go, daemon=True).start()

    def copy_from(self, ip, pin):
        """Bring over the settings of the small ticker this one replaces, straight from its phone page."""
        import ipaddress
        import urllib.request
        import urllib.error
        try:
            a = ipaddress.ip_address(ip.strip())
        except ValueError:
            return {"ok": False, "why": "That is not an address like 192.168.1.50."}
        if a.version != 4 or not a.is_private or a.is_loopback or a.is_link_local or str(a) == self.ip:
            return {"ok": False, "why": "That address is not another ticker on this Wi-Fi."}

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *x):
                return None
        try:
            r = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect).open(
                urllib.request.Request("http://%s/s" % a, headers={"X-Pin": pin.strip()[:8]}), timeout=8)
            s = json.loads(r.read(65536))
            if not (isinstance(s, dict) and "teams" in s and "mode" in s):
                raise ValueError
        except urllib.error.HTTPError as e:
            return {"ok": False, "why": "The old ticker's PIN is not right." if e.code == 403 else "The old ticker did not answer properly."}
        except Exception:
            return {"ok": False, "why": "Could not reach the old ticker. Is it on, and on this Wi-Fi?"}
        got = {k: s[k] for k in ("teams", "places", "mode", "bright", "tone", "logo", "alerts", "bot", "hold", "delay", "leagues", "cats_off",
                                 "sleep", "night", "note", "upsets", "close", "bigplays", "wxwarn", "auto_update", "name") if k in s}
        self.apply(got)
        return {"ok": True, "teams": len(self.cfg["teams"])}

    def page_opened(self):
        if self.link_start:                              # the phone found the page: the start-up address can go
            self.link_start = False
            self.link_until = 0

    def save_wifi(self, d):
        raw = str(d.get("ssid", ""))[:32]
        ssid = raw if raw in self.nets else raw.strip()      # a name picked from the list stays exactly as it is
        pin = str(d.get("pin", "")).strip()
        pw = str(d.get("pw", ""))[:64]
        if not ssid or not re.fullmatch(r"([0-9]{4})?", pin) or (pw and len(pw) < 8):
            return False                 # (3.20: a PIN is theirs to choose.  None given: no PIN, and an earlier owner's PIN goes)
        with self.lock:
            self.cfg.update(ssid=ssid, pw=pw, pin=pin, wifi_new=True)      # (wifi_new: look for an update once it has joined)
            if str(d.get("place", "")).strip():
                self.apply({"place": d["place"]})
            self.apply({k: d[k] for k in ("tz", "zone") if k in d})
            save_cfg(self.cfg)
        self.restart_soon()
        return True

    def team_list(self, lg):
        """The picker's list; "" while it is being fetched, None for a league that has none."""
        if lg not in TEAM_LEAGUES:
            return None
        p = os.path.join(DATA, "teams", lg + ".txt")
        try:
            if time.time() - os.path.getmtime(p) > 60 * 86400:
                self.lists.add(lg)                       # an old list still works while a new one is fetched
            with open(p) as f:
                return f.read()
        except OSError:
            self.lists.add(lg)
            return ""

    # ------------------------------------------------------------ which games matter
    def board_game(self, pick):
        """The game picked on the phone, wherever it is held."""
        lg, gid = str(pick[0]), str(pick[1])
        if lg not in TEAM_LEAGUES:
            return None
        for g in (self.boards.get(lg) or []) + (self.past.get(lg) or []):
            if g.id == gid:
                return g
        for g in self.team_games.values():
            if g is not None and g.lg == lg and g.id == gid:
                return g
        return None

    def picked(self):
        """The game picked on the phone.  Half an hour after it ends the ticker goes back to choosing by itself."""
        p = self.cfg["pick"]
        if not p:
            return None
        g = self.board_game(p)
        now = time.monotonic()
        if g is not None and g.state != "post":
            self.pick_seen, self.pick_end = now, None
            return g
        if g is not None:
            live = getattr(self, "pick_seen", None) is not None          # it ended while we watched (else: an old result, shown as asked)
            if getattr(self, "pick_end", None) is None:
                self.pick_end = now
            if now - self.pick_end < (1800 if live else 3600):
                return g
        elif not self.boards.get(p[0]) and self.up() < 600:              # just switched on: its scores are on their way
            return None
        self.cfg["pick"] = None
        self.pick_seen = self.pick_end = None
        self.dirty = time.monotonic()
        return None

    def pick_name(self):
        p = self.cfg["pick"]
        g = self.board_game(p) if p else None
        return "%s at %s" % (g.a.name or g.a.abbr, g.h.name or g.h.abbr) if g else ""

    def games(self):
        """The phone page's list to pick from: live, still to come, then finished."""
        now, out = time.time(), []
        mine = {(t[0], t[1]) for t in self.cfg["teams"]}
        for lg in LEAGUE_ORDER:
            if lg in FIELD or not (lg in self.cfg["leagues"] or any(t[0] == lg for t in self.cfg["teams"])):
                continue
            gs = [g for g in self.two_team(lg) if g.state == "in" or (g.state == "pre" and -7200 < g.when - now < 7 * 86400) or
                  (g.state == "post" and now - g.when < 7 * 86400)]
            gs.sort(key=lambda g: ({"in": 0, "pre": 1, "post": 2}[g.state], g.when if g.state != "post" else -g.when))
            for g in gs[:150]:
                live = g.state == "in"
                out.append({"lg": lg, "id": g.id, "state": g.state, "a": g.a.name or g.a.abbr, "h": g.h.name or g.h.abbr,
                            "as": g.a.score if g.state != "pre" else "", "hs": g.h.score if g.state != "pre" else "",
                            "t": " ".join(x for x in self.scr.status(g) if x) if live else self.scr.when_text(self, g, now) if g.state == "pre" else "FINAL",
                            "mine": (lg, g.a.id) in mine or (lg, g.h.id) in mine})
        return out

    def my_game(self, t):
        for g in self.boards.get(t[0]) or ():
            if g.side(t[1]) is not None and self.relevant(g, time.time(), True):
                return g
        return self.team_games.get(t[0] + t[1])

    def next_game(self, t):
        """The live game, or the next one still to come."""
        g = self.my_game(t)
        if g is not None and g.state != "post" and not g.off:
            return g
        now = time.time()
        for g in self.nexts.get(t[0] + t[1]) or ():
            if g.when > now - 3 * 3600:
                return g
        return None

    def in_season(self, t, now=None):
        """Is this team worth a screen of its own just now: playing, a game within five weeks, or one in the last four days.
        A team whose season is over is not shown again until it has a game (Andrew, Dec 23, of Michigan State football with
        no bowl: "we dont need to see it until august unless they are in a bowl").  Five weeks, not "any game": next season's
        opener is on the schedule months ahead."""
        key, now = t[0] + t[1], now or time.time()
        g = self.my_game(t)
        if g is not None and g.state != "post" and not g.off:
            return True
        if any(now - 3 * 3600 < g.when < now + 35 * 86400 for g in self.nexts.get(key) or ()):
            return True
        la = self.last.get(key)
        return la is not None and 0 <= now - la.when < 4 * 86400

    def relevant(self, g, now, mine):
        if g.state == "in" or not g.when:
            return True
        if g.state == "pre":
            return -7200 < g.when - now < (7 * 86400 if mine else 18 * 3600)
        return now - g.when < 20 * 3600

    def find(self, g):
        for x in self.boards.get(g.lg) or ():
            if x.id == g.id:
                return x
        for x in self.team_games.values():
            if x is not None and x.id == g.id:
                return x
        return g

    def two_team(self, lg):
        return [g for g in self.boards.get(lg) or () if lg not in FIELD]

    def live(self):
        """Every live game in the followed leagues, ranked college games first within their league."""
        out = []
        for lg in LEAGUE_ORDER:
            if lg in self.cfg["leagues"] and lg not in FIELD:
                gs = [g for g in self.two_team(lg) if g.state == "in"]
                out += sorted(gs, key=lambda g: min(g.a.rank, g.h.rank))
        return out

    def notable(self, g):
        """College has 100 games a day: only the ranked ones get a big-screen turn or a spot on the line."""
        return g.lg not in ("CFB", "CBB") or min(g.a.rank, g.h.rank) <= 25

    def has_logos(self, g):
        return not self.cfg["logos"] or (self.logos.got(g.lg, g.a) and self.logos.got(g.lg, g.h)) or \
            any(self.logos.none.get(self.logos.name(g.lg, s), 0) for s in (g.a, g.h))

    def tight(self, g):
        """A live game within one score, from about the second half on."""
        half, by = {"NFL": (3, 8), "CFB": (3, 8), "NBA": (3, 6), "CBB": (2, 6), "NHL": (2, 1), "MLB": (6, 1)}.get(g.lg, (2, 1))
        return g.state == "in" and (g.period or 0) >= half and abs(g.a.n - g.h.n) <= by

    def wanted(self, g):
        """Is this one of the kinds of game picked on the phone page?  (My teams' games are a kind of their own.)"""
        show = self.cfg["show"]
        if g.state == "in":
            return "live" in show or "close" in show and self.tight(g)
        return ("next" if g.state == "pre" else "done") in show

    def featured(self):
        """(my teams' games, everyone else's for the big screen), of the kinds picked under "Which games" """
        now, mine, ids = time.time(), [], set()
        for t in self.cfg["teams"] if "mine" in self.cfg["show"] else ():
            g = self.my_game(t)
            if g is not None and g.id not in ids and self.relevant(g, now, True):
                mine.append(g)
                ids.add(g.id)
        live = [g for g in self.live() if g.id not in ids and self.wanted(g)]
        rest = []
        have = {(g.lg, g.id) for g in mine}
        for lg in LEAGUE_ORDER:
            if lg in self.cfg["leagues"]:
                # one sport: live, then results (last week's football, the last day played for the rest), then what is coming
                row = [g for g in live if g.lg == lg]
                old = [g for g in self.two_team(lg) if g.state == "post" and self.relevant(g, now, False)] + list(self.past.get(lg) or ())
                new = [g for g in self.two_team(lg) if g.state == "pre" and self.relevant(g, now, False)]
                old.sort(key=lambda g: -g.when)
                new.sort(key=lambda g: g.when)
                for g in old + new:
                    if self.wanted(g) and (g.lg, g.id) not in have and self.notable(g) and self.has_logos(g):
                        have.add((g.lg, g.id))
                        row.append(g)
                rest.append(row)
        # one from each sport in turn, so no sport has to wait for another to finish
        out = [r[i] for i in range(max((len(r) for r in rest), default=0)) for r in rest if i < len(r)]
        return mine, out

    def lasts(self):
        now, out = time.time(), []
        if "mine" not in self.cfg["show"]:
            return out
        ids = {g.id for g in self.featured()[0]}
        for t in self.cfg["teams"]:
            g = self.last.get(t[0] + t[1])
            if g is not None and g.id not in ids and now - g.when < 8 * 86400:
                ids.add(g.id)
                out.append(g)
        return out

    def strip_games(self, what, now):
        """The bottom line's games: [(league, games)], live ones first.  "live" = every live game and my teams'."""
        mine = {(t[0], t[1]) for t in self.cfg["teams"]}
        top = (self.cfg["pick"] or ["", ""])[1]                          # the picked game is already on top
        out = []
        for lg in LEAGUE_ORDER:
            if lg in FIELD:
                continue
            follow = lg in self.cfg["leagues"]
            gs = []
            for g in self.two_team(lg):
                me = (lg, g.a.id) in mine or (lg, g.h.id) in mine
                if what == "live":
                    ok = (me and self.relevant(g, now, True)) or (follow and g.state == "in")
                else:
                    ok = follow and not me and (g.state == "in" or (self.notable(g) and (
                        -3600 < g.when - now < 86400 if g.state == "pre" else now - g.when < 30 * 3600)))
                if ok and g.id != top:
                    gs.append(g)
            if gs:
                gs.sort(key=lambda g: ({"in": 0, "pre": 1, "post": 2}[g.state], g.when))
                out.append((lg, gs))
        return out

    def stock_list(self):
        """The prices to show, in the phone page's order.  Ones that have gone stale are left out, not shown old."""
        if not self.quotes_at or time.monotonic() - self.quotes_at > 3600:
            return []
        return [self.quotes[s] for s in self.cfg["stocks"] if s in self.quotes]

    def stock_pages(self):
        syms = [q["sym"] for q in self.stock_list()]
        return [syms[i:i + 3] for i in range(0, len(syms), 3)]

    def news_items(self):
        """Headlines of the kinds picked, taking turns: [(headline, whose, kind)]"""
        rows = [[(h, who, tp) for h, who in self.stories.get(tp) or ()] for tp in self.cfg["topics"]]
        return [r[i] for i in range(max((len(r) for r in rows), default=0)) for r in rows if i < len(r)]

    def news_pages(self):
        """The headlines for the full screen: ones short enough to read whole, unless every one is long."""
        items = self.news_items()
        return [x for x in items if self.scr.headline_fits(x[0])] or items

    def headlines(self):
        """One headline per team, a different one each half hour."""
        k = int(time.time() // 1800)
        return [(t, h[k % len(h)]) for t in self.cfg["teams"] for h in [self.heads.get(t[0] + t[1])] if h]

    # ------------------------------------------------------------ big moments
    def check_alerts(self):
        for t in self.cfg["teams"]:
            g = self.my_game(t)
            s = g.side(t[1]) if g is not None else None
            if s is None:
                continue
            o = g.other(s)
            key = g.id + ":" + t[1]
            if g.state == "post":
                la = self.last.get(t[0] + t[1])
                if la is None or la.when <= g.when:
                    self.last[t[0] + t[1]] = g
            old = self.seen.get(key)
            self.seen[key] = {"n": max(s.n, old["n"]) if old else s.n, "o": o.n, "state": g.state, "secs": g.secs, "period": g.period,
                              "lead": s.n > o.n}
            if old is None or not self.cfg["alerts"]:
                continue
            line = "%s %s  %s %s" % (s.abbr, s.score, o.abbr, o.score)
            if g.state == "in" and s.n > old["n"]:
                d, lg, w, k = s.n - old["n"], t[0], None, "td"
                if lg in ("NFL", "CFB"):
                    w, k = ("TOUCHDOWN", "td") if d >= 6 else ("FIELD GOAL", "fg") if d == 3 else ("2 POINTS", "plain") if d == 2 else (None, "")
                elif lg == "NHL" or lg in tp_data.SOCCER:
                    w, k = "GOAL", "goal"
                elif lg == "MLB":
                    hr = re.search(r"\b(homer|homers|homered|home run|grand slam)\b", g.play, re.I)
                    w, k = ("GRAND SLAM" if d == 4 else "HOME RUN", "homer") if hr else ("RUN SCORES" if d == 1 else "%d RUNS" % d, "plain")
                if w:
                    self.alerts.append(self.mk(w, t, line, k))
            elif old["state"] == "in" and g.state == "post":
                won = s.n > o.n
                late = t[0] in ("NBA", "CBB") and won and s.n - o.n <= 3 and not old["lead"] and old["secs"] is not None and old["secs"] <= 24 \
                    and old["period"] >= (4 if t[0] == "NBA" else 2)
                if late:
                    self.alerts.append(self.mk("BUZZER BEATER", t, line, "buzzer"))
                if won:
                    self.alerts.append(self.mk("FINAL", t, line, "win", t[3].upper() + " WIN"))
                else:
                    a = self.mk("FINAL", t, line, "plain")
                    a.color = self.d.GREY
                    self.alerts.append(a)
        self.check_upsets()
        self.check_close()
        self.check_big()
        if len(self.seen) > 400:
            self.seen = dict(list(self.seen.items())[-200:])
        del self.alerts[:-5]

    def check_upsets(self):
        """A ranked college team losing late to a lower one, and again if it loses.  Only games seen while being
        played, so switching on in the evening floods nothing."""
        if not (self.cfg["upsets"] and self.cfg["alerts"]):
            return
        for lg in ("CFB", "CBB"):
            if lg not in self.cfg["leagues"]:
                continue
            for g in self.boards.get(lg) or ():
                if g.a.n == g.h.n:
                    continue
                lose, win = (g.a, g.h) if g.a.n < g.h.n else (g.h, g.a)
                if lose.rank > 25 or win.rank <= lose.rank:
                    continue
                step, d = self.useen.get(g.id, 0), g.detail.upper()
                late = ("2ND" in d if lg == "CBB" else "4TH" in d) or "OT" in d
                if late and lg == "CBB" and "OT" not in d and g.secs is not None and g.secs > 480:
                    late = False                                  # the last 8 minutes, not all of the second half
                line = "%s %s  %s %s" % (lose.abbr, lose.score, win.abbr, win.score)
                mk = lambda w, who: self.scr.Alert(w, who, line, self.d.RED, "upset", lose, lg)
                if g.state == "in":
                    if step == 0:
                        self.useen[g.id] = step = 1
                    if late and step == 1:
                        self.useen[g.id] = 2
                        self.alerts.append(mk("UPSET ALERT", "#%d %s TRAILS" % (lose.rank, lose.abbr)))
                elif g.state == "post" and step in (1, 2):
                    self.useen[g.id] = 3
                    self.alerts.append(mk("UPSET", "#%d %s FALLS" % (lose.rank, lose.abbr)))
        if len(self.useen) > 400:
            self.useen = {}

    def others_live(self):
        """Live games in the leagues followed that aren't my teams' (theirs get their own alerts): [(league, game)]"""
        mine = {(t[0], t[1]) for t in self.cfg["teams"]}
        for lg in self.cfg["leagues"]:
            if lg in FIELD:                                       # golf and racing: a leaderboard, not two teams
                continue
            for g in self.boards.get(lg) or ():
                if g.state == "in" and (lg, g.a.id) not in mine and (lg, g.h.id) not in mine:
                    yield lg, g

    def check_close(self):
        """A game in the last minutes and within one score: once per game.  Only games first seen before they
        got close, so switching on mid-evening doesn't flood."""
        if not (self.cfg["close"] and self.cfg["alerts"]):
            return
        for lg, g in self.others_live():
            m, p, secs = abs(g.a.n - g.h.n), g.period or 0, g.secs
            late = {"NFL": p >= 4 and (p > 4 or secs is not None and secs <= 300) and m <= 8,
                    "CFB": p >= 4 and (p > 4 or secs is not None and secs <= 300) and m <= 8,
                    "NBA": p >= 4 and (p > 4 or secs is not None and secs <= 180) and m <= 5,
                    "CBB": p >= 2 and (p > 2 or secs is not None and secs <= 180) and m <= 5,
                    "NHL": p >= 3 and (p > 3 or secs is not None and secs <= 300) and m <= 1,
                    "MLB": p >= 8 and m <= 1}.get(lg, False)
            if lg == "CFB" and min(g.a.rank, g.h.rank) > 25:
                late = False                                      # college: games with a ranked team only
            if lg == "CBB" and min(g.a.rank, g.h.rank) > 25:
                late = False
            step = self.cseen.get(g.id)
            if step is None:
                self.cseen[g.id] = 2 if late else 1              # already close when first seen: leave it
            elif step == 1 and late:
                self.cseen[g.id] = 2
                lead, trail = (g.a, g.h) if g.a.n >= g.h.n else (g.h, g.a)
                line = "%s %s  %s %s" % (g.a.abbr, g.a.score, g.h.abbr, g.h.score)
                self.alerts.append(self.scr.Alert("CLOSE GAME", g.detail.upper()[:22], line, self.d.GOLD, "plain", lead, lg))
        if len(self.cseen) > 400:
            self.cseen = {}

    def check_big(self):
        """Football plays of 40 yards or more in other games (college: ranked teams only).  Each play once."""
        if not (self.cfg["bigplays"] and self.cfg["alerts"]):
            return
        for lg, g in self.others_live():
            if lg not in ("NFL", "CFB") or not g.play or (lg == "CFB" and min(g.a.rank, g.h.rank) > 25):
                continue
            key = g.id
            if self.bseen.get(key) == g.play:
                continue
            first = key not in self.bseen
            self.bseen[key] = g.play
            yd = re.search(r"\b(?:for|of)?\s*(\d{2,3})[- ](?:yd|yds|yard|yards)\b", g.play, re.I)
            if first or not yd or int(yd.group(1)) < 40 or re.search(r"\b(punt|punts|kickoff|kicks)\b", g.play, re.I) \
                    and not re.search(r"\breturn", g.play, re.I):
                continue
            n = int(yd.group(1))
            what = "TD" if re.search(r"touchdown|\bTD\b", g.play, re.I) else "RUN" if re.search(r"\brun\b|rush|left end|right end|up the middle|\b(left|right) (tackle|guard)\b", g.play, re.I) \
                else "RETURN" if re.search(r"return", g.play, re.I) else "PASS" if re.search(r"pass", g.play, re.I) else "PLAY"
            line = "%s %s  %s %s" % (g.a.abbr, g.a.score, g.h.abbr, g.h.score)
            self.alerts.append(self.scr.Alert("BIG PLAY", "%d-YARD %s" % (n, what), line, self.d.GOLD, "plain", None, lg))
        if len(self.bseen) > 400:
            self.bseen = {}

    # ------------------------------------------------------------ TV delay
    # Fresh scores wait here until they are as old as the TV delay, so the ticker is never ahead of the TV.
    def later(self, where, key, val):
        self.pend.append((time.monotonic(), where, key, val))
        self.release()

    def release(self):
        done = False
        while self.pend and time.monotonic() - self.pend[0][0] >= self.cfg["delay"]:
            _, where, key, val = self.pend.pop(0)
            where[key] = val
            done = True
        if done:
            self.gen += 1
            self.strip_dirty = True
            self.check_alerts()
            if not self.plan:
                self.replan = True

    # ------------------------------------------------------------ downloads
    def jobs(self, now):
        """Everything worth having, most urgent first: (key, function, arguments, what to do with the answer).
        The last one gives back how many seconds until it is wanted again."""
        c, out = self.cfg, []
        mine = {}
        for t in c["teams"]:
            mine.setdefault(t[0], []).append(t)

        def board(lg):
            def done(games):
                self.later(self.boards, lg, games)
                live = any(g.state == "in" for g in games)
                my = live and lg not in FIELD and any(g.state == "in" and g.side(t[1]) for g in games for t in mine.get(lg, ()))
                soon = any(g.state == "pre" and -1800 < g.when - now < 3 * 3600 for g in games)
                return 10 if my else 20 if live else 90 if soon else 600 if games else 1800
            return done

        def team(t):
            def done(r):
                g, me = r
                if me["rec"] or me["stand"]:
                    self.tstats[t[0] + t[1]] = me
                self.later(self.team_games, t[0] + t[1], g)
                on = any(x.side(t[1]) for x in self.two_team(t[0]))
                return 600 if on or g is None else 15 if g.state == "in" else 60 if g.state == "pre" and -1800 < g.when - now < 7200 else 600
            return done

        def sched(t):
            def done(r):
                k = t[0] + t[1]
                la, nx, sk = r
                if la is not None:
                    me = la.side(t[1])
                    if not me.color:
                        me.color, me.alt = t[4], t[5]
                    if k not in self.last or self.last[k].when <= la.when:
                        self.last[k] = la
                self.nexts[k], self.streaks[k] = nx, sk
                return 3 * 3600
            return done

        def keep(where, key, gap):
            def done(v):
                where[key] = v
                return gap
            return done
        wanted = [lg for lg in LEAGUE_ORDER if lg in c["leagues"] or lg in mine]
        for lg in wanted:
            out.append(("b:" + lg, tp_data.fetch_board, (lg, "", c["college_all"]), board(lg)))
        for i, p in enumerate(c["places"]):
            if p[2] is None:
                def found(r, p=p):
                    if r and p in self.cfg["places"]:
                        p[1], p[2], p[3] = r
                        self.sync_first()
                        self.dirty = time.monotonic()
                        self.replan = True
                    (self.no_place.discard if r else self.no_place.add)(p[0])
                    return 120
                out.append(("loc:" + p[0], tp_data.locate, (p[0],), found))
            else:
                def wx(r, p=p):
                    self.wxs[p[0]] = r
                    if self.cfg["places"] and p[0] == self.cfg["places"][0][0]:
                        self.wx = r
                        self.strip_dirty = True
                        if (r["off"], r["tz"]) != (self.cfg["off"], self.cfg["zone"]):
                            self.cfg["off"], self.cfg["zone"] = r["off"], r["tz"]
                            self.dirty = time.monotonic()
                    return 900
                out.append(("wx:" + p[0], tp_data.fetch_weather, (p[2], p[3]), wx))
        if c["stocks"] and (c["stocks_on"] or c["mode"] == "stocks" or "stocks" in c["bots"]):
            def prices(r):
                for q in r["quotes"]:
                    self.quotes[q["sym"]] = q
                self.stocks_bad, self.quotes_at, self.strip_dirty = r["bad"], time.monotonic(), True
                if not self.plan:
                    self.replan = True
                live = [q["sym"] for q in r["quotes"] if q["hours"]]
                # every 2 minutes while the market is open; coins (which never close) every 5 on their own; else every 15
                return 900 if not live else 300 if all(x.endswith("-USD") for x in live) else 120
            out.append(("stk:" + ",".join(c["stocks"]), tp_data.fetch_stocks, (list(c["stocks"]),), prices))
        if c["topics"] and (c["headlines"] or c["mode"] == "news" or "news" in c["bots"]):
            for tp in c["topics"]:
                def stories(r, tp=tp):
                    self.stories[tp], self.strip_dirty = r, True
                    if not self.plan:
                        self.replan = True
                    return 1200                                                  # every 20 minutes is plenty, and polite
                out.append(("hl:%s:%s" % (tp, ",".join(c["outlets"])), tp_data.fetch_headlines,
                            (tp, [lg for lg in c["leagues"] if lg not in FIELD], tuple(c["outlets"])), stories))
        if c["wxwarn"] and c["places"] and c["places"][0][2] is not None:
            out.append(("nws", tp_data.fetch_warnings, (c["places"][0][2], c["places"][0][3]), self.got_warnings))
        for t in c["teams"]:
            out.append(("t:%s%s" % (t[0], t[1]), tp_data.fetch_team, (t[0], t[1]), team(t)))
        if c["detail"]:
            p = self.picked()
            for g in self.featured()[0] + ([p] if p else []):
                if g.state == "in":
                    out.append(("d:" + g.id, tp_data.fetch_detail, (g.lg, g.id), lambda r, g=g: (self.later(self.details, g.id, r), 20)[1]))
        if c["logos"]:                                # the lists of teams, so that every logo is saved ahead of time
            for lg in c["leagues"]:
                if lg not in FIELD and lg not in self.lists and not os.path.exists(os.path.join(DATA, "teams", lg + ".txt")):
                    self.lists.add(lg)
        for lg in list(self.lists):
            def save(r, lg=lg):
                if r:
                    p = os.path.join(DATA, "teams", lg + ".txt")
                    with open(p + ".new", "w") as f:
                        f.write(r)
                    os.replace(p + ".new", p)
                self.lists.discard(lg)
                return 30
            out.append(("l:" + lg, tp_data.fetch_team_list, (lg,), save))
        for t in c["teams"]:
            out.append(("s:%s%s" % (t[0], t[1]), tp_data.fetch_schedule, (t[0], t[1]), sched(t)))
        t = self.local()
        for lg in wanted:
            if lg in FIELD:
                continue
            week = lg in ("NFL", "CFB")              # football: the whole last week; the rest: the last day they played
            noon = now + (12 - t[3]) * 3600           # (counted from midday, so a clock change never skips a day)
            days = ["%04d%02d%02d" % self.local(noon - i * 86400)[:3] for i in range(1, 8 if week else 6)]
            out.append(("p:" + lg + days[0], tp_data.fetch_past, (lg, days, week), keep(self.past, lg, 6 * 3600)))
        for lg in c["leagues"]:
            if c["standings"] and lg not in FIELD:
                out.append(("st:" + lg, tp_data.fetch_standings, (lg,), keep(self.tables, lg, 3 * 3600)))
            if c["rankings"] and lg in ("CFB", "CBB"):
                out.append(("r:" + lg, tp_data.fetch_rankings, (lg,), keep(self.ranks, lg, 6 * 3600)))
        if c["news"]:
            for t in c["teams"]:
                out.append(("n:%s%s" % (t[0], t[1]), tp_data.fetch_news, (t[0], t[1]), keep(self.heads, t[0] + t[1], 2400)))
        if c["logos"]:
            n = 0
            for lg, s in self.logo_order():
                name = self.logos.name(lg, s)
                if name in self.logos.have or self.logos.none.get(name, 0) > now:
                    continue

                def got(ok, name=name):
                    if ok:
                        self.logos.have.add(name)
                        self.logos.none.pop(name, None)
                    else:
                        self.logos.none[name] = time.time() + 86400      # ESPN has no picture: the badge stays today
                    return 5
                out.append(("logo:" + name, tp_data.fetch_logo, (lg, s.id, s.abbr, s.logo, self.logos.path(name)), got))
                n += 1
                if n >= 6:
                    break
        return out

    def logo_order(self):
        """Every team that could be shown, soonest first."""
        seen = set()

        def go():
            for t in self.cfg["teams"]:
                yield t[0], tp_data.Side(id=t[1], abbr=t[2])
            fe = self.featured()
            gs = fe[0] + self.live() + self.lasts()
            later = [g for lg in self.cfg["leagues"] for g in self.two_team(lg) if self.notable(g)] + \
                    [g for v in self.nexts.values() for g in v[:3]] + [g for lg in self.cfg["leagues"] for g in self.past.get(lg) or () if self.notable(g)]
            later.sort(key=lambda g: abs(g.when - time.time()))
            for g in gs + later:
                yield g.lg, g.a
                yield g.lg, g.h
            for lg, r in self.ranks.items():
                for x in (r or ("", ()))[1]:
                    yield lg, tp_data.Side(id=x[2], abbr=x[1])
            for lg, title, rows in self.my_tables():
                for x in rows:
                    yield lg, tp_data.Side(id=x[0], abbr=x[1])
        for lg, s in go():
            n = self.logos.name(lg, s)
            if n not in seen and (s.id or s.abbr):
                seen.add(n)
                yield lg, s
        for lg, s in self.every_team():                       # then every other team there is, a few at a time
            n = self.logos.name(lg, s)
            if n not in seen:
                seen.add(n)
                yield lg, s

    def every_team(self):
        """Every team in the followed leagues, from the saved lists: [(league, side)]"""
        key = tuple((lg, os.path.getmtime(p)) for lg in self.cfg["leagues"] for p in [os.path.join(DATA, "teams", lg + ".txt")] if os.path.exists(p))
        if key != getattr(self, "every_key", None):
            out = []
            for lg, _ in key:
                try:
                    with open(os.path.join(DATA, "teams", lg + ".txt")) as f:
                        for x in f:
                            p = x.rstrip("\n").split("|")
                            if len(p) >= 4:
                                out.append((lg, tp_data.Side(id=p[0], abbr=p[1], color=p[2], alt=p[3])))
                except OSError:
                    pass
            self.every_key, self.every = key, out
        return self.every

    def got_warnings(self, w):
        for x in w:
            if x not in self.warn_seen:                       # a new warning: straight onto the screen
                self.warn_seen.add(x)
                self.alerts.append(("WARN", x))
        self.warns = w
        if not w:
            self.warn_seen = set()
        return 300

    def submit(self, key, fn, args, done):
        self.busy.add(key)
        t0 = time.monotonic()

        def cb(f):
            self.done_q.put((key, f, done, t0))
        try:
            if self.pool is None:
                self.pool = cf.ProcessPoolExecutor(2, multiprocessing.get_context("spawn"), _worker) if self.processes else cf.ThreadPoolExecutor(3)
            self.pool.submit(fn, *args).add_done_callback(cb)
        except Exception as e:                                # the helper died (memory?): a new one next time
            print("helper", repr(e))
            self.busy.discard(key)
            self.pool = None

    def finish(self):
        """Hand out the downloads that have come back."""
        while True:
            try:
                key, f, done, t0 = self.done_q.get_nowait()
            except queue.Empty:
                return
            self.busy.discard(key)
            gap = 60
            try:
                with self.lock:
                    gap = done(f.result())
                self.last_ok = time.monotonic()
                self.got_any = True
                self.fails = 0
            except cf.BrokenExecutor:
                self.pool = None
                gap = 5
            except tp_data.NetError as e:
                gap = 30 if key[:2] in ("b:", "t:", "d:") else 120 if key.startswith(("logo", "loc", "wx", "l:")) else 300 if key.startswith("stk") else 900
                if not key.startswith("p:"):
                    self.problem(key, str(e))
            except cf.CancelledError:
                gap = 5
            except Exception as e:
                gap = 300
                self.problem(key, repr(e)[:60])
            self.due[key] = time.monotonic() + gap

    def problem(self, key, why):
        print("download", key, why)
        t = "%s %s" % (self.scr.clock_text(self.local()), why)
        if not self.errors or self.errors[-1] != t:
            self.errors.append(t)
            del self.errors[:-6]

    def data_step(self):
        self.finish()
        with self.lock:
            self.release()
            if self.dirty and time.monotonic() >= self.dirty:
                self.dirty = 0
                save_cfg(self.cfg)
            m = time.monotonic()
            if len(self.busy) < 4 and m - self.jobs_t > (.7 if self.processes else 0):     # (looking through it all takes a moment)
                self.jobs_t = m
                for key, fn, args, done in self.jobs(time.time()):
                    if key in self.busy or m < self.due.get(key, 0):
                        continue
                    self.submit(key, fn, args, done)
                    if len(self.busy) >= 4:
                        break
        if len(self.due) > 3000:
            m = time.monotonic()
            self.due = {k: v for k, v in self.due.items() if v > m}
        if len(self.details) > 20:
            for k in list(self.details)[:10]:
                del self.details[k]

    def make_strip(self):
        """Redrawn off to the side when scores change, then swapped in, so the scrolling never waits for it."""
        self.strip_dirty = False
        self.strip = self.scr.build_strip(self)

    def data_loop(self):
        while not self.quit:
            self.data_beat = time.monotonic()
            try:
                self.data_step()
                if self.strip_dirty:
                    self.make_strip()
                self.look_after()
                self.hush(time.monotonic())
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.problem("loop", repr(e)[:60])
                time.sleep(2)
            time.sleep(.2)

    # ------------------------------------------------------------ looking after itself
    def look_after(self):
        now, up = time.monotonic(), self.up()
        if now - getattr(self, "net_t", 0) > 20:
            self.net_t = now
            self.check_clock()
            if self.wifi:
                import tp_net
                ip = tp_net.ip()
                off = now - getattr(self, "net_ok", now)
                if ip:
                    self.ip, self.net_ok = ip, now
                elif off > 600:                      # ten minutes with no Wi-Fi: start over, which ends in the setup
                    print("no Wi-Fi for 10 minutes")  # network if it is really gone
                    self.quit = True
                elif off > 60 and now - getattr(self, "join_t", 0) > 120:
                    # NetworkManager gives up on a network after one failed try (a router still starting after a power
                    # cut, say): ask it again every 2 minutes
                    self.join_t = now
                    threading.Thread(target=tp_net.join, args=(DATA,), daemon=True).start()
        if self.got_any and now - self.last_ok > 2700 and up > 2700:
            # downloads worked earlier but nothing for 45 minutes: a restart usually cures that.  (With the internet
            # simply down there is nothing to cure, and it does not restart over and over.)
            print("nothing downloaded for 45 minutes: starting over")
            self.quit = True
        t = self.local()
        if self.cfg["wifi_new"] and self.got_any and (self.proven or self.confirmed) and time.time() > 1.7e9:
            # 3.20: "after new wifi, update as well".  The first time it is online on a Wi-Fi typed into the setup page (out of
            # the box at a friend's house, or moved to another one), it looks for an update now and not at 3 in the morning: a
            # card that sat in a drawer is current within minutes.  ONCE: the mark goes before the look, so a version that will
            # not start can never make this go round; a look that cannot get through tries twice more, then the night has it.
            # Not while a new version is still on trial (the night's rule), and only with something already downloaded, which
            # says the internet and the clock are right
            with self.lock:
                self.cfg["wifi_new"] = False
                save_cfg(self.cfg)
            if self.cfg["auto_update"]:
                print("joined a Wi-Fi from the setup page: looking for an update")
                threading.Thread(target=self.update, args=(True, 3), daemon=True).start()
        if self.upd_now or (self.cfg["auto_update"] and self.confirmed and 3 <= t[3] < 5 and self.upd_day != t[:3] and time.time() > 1.7e9):
            asked, self.upd_now, self.upd_day = self.upd_now, False, t[:3]
            threading.Thread(target=self.update, args=(asked,), daemon=True).start()

    def update(self, asked, tries=1, gap=60):
        import tp_update
        if not asked:
            time.sleep(random.random() * 1800)              # not every ticker at the same minute
        if not self.upd_lock.acquire(False):
            return                                           # a look is under way: it says how it went

        def say(s):
            self.upd_state = s
            self.msg = [("UPDATING TO", self.d.GOLD), (s.replace("installing v", "V").upper(), self.d.WHITE)]
        try:
            for n in range(tries):
                try:
                    note_, new = tp_update.check(DATA, VERSION, say)
                except Exception as e:
                    note_, new = "check failed: " + repr(e)[:60], False
                if new or n + 1 >= tries or not note_.startswith(("could not reach", "check failed", "download stopped")):
                    break
                print("update:", note_, "(trying again)")
                end = time.monotonic() + gap
                while time.monotonic() < end and not self.quit:
                    time.sleep(.2)
                if self.quit:
                    return
            self.upd_state = "%s (checked %s)" % (note_[:1].upper() + note_[1:], self.scr.clock_text(self.local()))
            print("update:", note_)
            if new:
                time.sleep(2)
                self.quit = True
            else:
                self.msg = None
        finally:
            self.upd_lock.release()

    def check_clock(self):
        """The Pi has no clock battery.  It sets itself over the internet; if a network blocks that, ESPN's own
        idea of the time is close enough for a scoreboard."""
        if self.synced or self.panel.kind != "led":
            return
        try:
            if subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], capture_output=True, text=True, timeout=10).stdout.strip() == "yes":
                self.synced = True
                return
            if self.up() > 45:
                t = tp_data.server_date()
                if t > 1.7e9 and abs(t - time.time()) > 20:
                    time.clock_settime(time.CLOCK_REALTIME, t)
                    print("clock set from ESPN's web server")
        except Exception as e:
            print("clock", repr(e))

    # ------------------------------------------------------------ what goes on the screen next
    def note_on(self):
        c = self.cfg
        if c["note"] and c["note_until"] and time.time() > c["note_until"]:
            c["note"], c["note_until"] = "", 0
            self.dirty = time.monotonic()
        return c["note"]

    def game_day(self):
        """The colour of the first of my teams playing today, for the line above the scores."""
        today = self.local()[:3]
        for t in self.cfg["teams"]:
            g = self.my_game(t)
            if g is not None and g.when and g.state != "post" and self.local(g.when)[:3] == today:
                return team_rgb(t[4], t[5])
        return None

    def my_tables(self):
        """Standings to show: my teams' own divisions or conferences first, then every other one the pro leagues have."""
        first, rest = [], []
        for lg in LEAGUE_ORDER:
            if lg not in self.cfg["leagues"]:
                continue
            mine = {t[1] for t in self.cfg["teams"] if t[0] == lg}
            for title, rows in self.tables.get(lg) or ():
                if mine & {r[0] for r in rows}:
                    first.append((lg, title, rows))
                elif lg not in ("CFB", "CBB"):               # dozens of college conferences: only my teams' own
                    rest.append((lg, title, rows))
        return first + rest

    def detail_pages(self, g):
        """The extra pages for one of my teams' live games: [(kind, data, seconds)]"""
        d = self.details.get(g.id)
        out = []
        if not self.cfg["detail"]:
            return out
        if d is not None:
            if d.leaders:
                out.append(("leaders", g, 7))
            if len(d.stats) >= 2:
                out.append(("stats", g, 7))
            if d.scoring:
                out.append(("scoring", g, 8))
        if g.wp is not None or (d is not None and d.wp is not None):
            out.append(("winprob", g, 6))
        return out

    def build_plan(self):
        c, m, plan = self.cfg, self.cfg["mode"], []
        self.accent = self.game_day()
        if self.note_on():
            plan.append(("note", c["note"], 7))
        plan += [("warn", w, 6) for w in self.warns]
        sporty = m in ("sports", "mix")
        mine, rest = self.featured()
        one = self.picked()
        if one is not None or (c["live"] != "turns" and sporty):
            # a game picked on the phone, or my team's while they play: it has the screen until it ends
            live = [one] if one is not None else [g for g in mine if g.state == "in"]
            if live:
                line = c["live"] != "full"                   # with the other scores along the bottom
                for g in live:
                    p = self.detail_pages(g) if g.state == "in" else []
                    plan.append(("main" if line else "sports", g, (24 if len(live) == 1 else 15) if line else 8))
                    if g.state == "in" and (c["detail"] or not line):
                        plan.append(("play", g, 8))
                    if p:
                        plan.append(p[self.deti % len(p)])
                self.deti += 1
                return plan
        if sporty:
            full = m == "sports"
            self.laps += 1
            on = [g for g in mine if g.state == "in"]
            for g in mine:
                plan.append(("sports", g, 7 if full else 6))
                if g.state == "in":
                    if g.play or g.down or self.details.get(g.id):
                        plan.append(("play", g, 7))
                    p = self.detail_pages(g)
                    if p and (len(on) < 3 or g is on[self.deti % len(on)]):      # a busy night: one of them a round
                        plan.append(p[self.deti % len(p)])
            self.deti += 1
            live = self.live()
            if c["grid"] and "live" in c["show"] and len(live) > 1:                  # four at a time, carrying on next time round where it stopped
                n = (len(live) + 3) // 4
                for i in range(min(n, 5 if full else 3)):
                    plan.append(("grid", (self.gridi + i) % n, 7))
                self.gridi = (self.gridi + min(n, 5 if full else 3)) % n
            if full or self.laps % 2 == 0:
                plan += [("sports", g, 5) for g in self.lasts()]
            n = min(12 if full else 6, len(rest))               # full screen, through every sport
            for i in range(n):
                plan.append(("sports", rest[(self.rot + i) % len(rest)], 5))
            self.rot += n
            extra = self.extras()
            k = min(len(extra), 4 if full else 2)
            for i in range(k):
                plan += extra[(self.tabi + i) % len(extra)]
            self.tabi += k
        both = c["bot"] == "weather" and c["bot_all"]
        if m == "weather" or (m == "mix" and c["places"] and not both):
            plan += [("weather", i, 8) for i in range(max(1, len(c["places"])))]
        if m == "stocks" or (m == "mix" and c["stocks_on"]):
            pages = self.stock_pages()
            n = len(pages) if m == "stocks" else min(1, len(pages))          # in Mix: one page a round, a different one each time
            plan += [("stocks", pages[(self.stocki + i) % len(pages)], 8) for i in range(n)]
            self.stocki += n
            if m == "stocks" and not pages:
                plan.append(("clock", "GETTING PRICES" if c["stocks"] else "ADD STOCKS ON THE PHONE PAGE", 6))
        if m == "news" or (m == "mix" and c["headlines"]):
            items = self.news_pages()
            n = min(len(items), 8 if m == "news" else 2)                     # in Mix: two headlines a round
            plan += [("headline", items[(self.newsi + i) % len(items)], 9) for i in range(n)]
            self.newsi += n
            if m == "news" and not items:
                plan.append(("clock", "GETTING THE NEWS" if c["topics"] else "PICK NEWS ON THE PHONE PAGE", 6))
        if m in ("trivia", "mix"):
            t = self.local()
            h = tp_data.history_today(os.path.join(BOARD, "history.txt"), t[1], t[2])
            if h:
                self.hist_i += 1
                plan.append(("history", h[self.hist_i % len(h)], 9))
            q = self.trivia.pick(c["cats_off"])
            if q:
                plan += [("trivia", q, 9), ("answer", q, 4)]
        return plan or [("clock", "" if m != "sports" else "NO LIVE GAMES NOW" if c["show"] in (["live"], ["live", "close"]) else
                          "NO CLOSE GAMES NOW" if c["show"] == ["close"] else "NO GAMES RIGHT NOW", 6)]

    def extras(self):
        """The slower pages that take turns, one or a few per round: team cards, standings, rankings, news, golf, racing.
        They are dealt out in turn (a card, a table, a headline ...) so no kind waits long."""
        c = self.cfg
        cards, tables, heads, fields = [], [], [], []
        if c["cards"] and "mine" in c["show"]:
            on = [t for t in c["teams"] if t[0] + t[1] in self.tstats and self.in_season(t)]
            for t in on:
                one = [("card", t, 8)]
                if len([g for g in self.nexts.get(t[0] + t[1]) or () if g.when > time.time()]) >= 2:
                    one.append(("sched", t, 6))
                cards.append(one)
            if len(on) > 1:
                cards.insert(0, [("teams", i, 7) for i in range(self.scr.teams_pages(self))])
        if c["rankings"]:
            tables += [[("rank", lg, 22)] for lg in ("CFB", "CBB") if lg in c["leagues"] and self.ranks.get(lg)]
        if c["standings"]:
            tables += [[("table", x, min(24, 5 + len(x[2])))] for x in self.my_tables()]
        if c["news"]:
            heads = [[("news", x, 8)] for x in self.headlines()]
        for lg in FIELD:
            if lg in c["leagues"]:
                fields += [[("field", f, 14)] for f in self.boards.get(lg) or () if f.rows and (
                    f.state == "in" or f.state == "post" and time.time() - f.when < 6 * 86400)][:1]
        out = []
        piles = [p for p in (fields, cards, tables, heads) if p]
        n = max((len(p) for p in piles), default=0)
        for i in range(n):
            out += [p[i] for p in piles if i < len(p)]
        return out

    def asleep(self):
        s = self.cfg["sleep"]
        if not s or s[0] == s[1]:
            return False
        h = self.local()[3]
        return (s[0] <= h < s[1]) if s[0] < s[1] else (h >= s[0] or h < s[1])

    def draw(self, kind, data, el, dur, low):
        s = self.scr
        if kind in ("sports", "main"):
            return s.sports(self, self.find(data), 40 if kind == "main" or low else None)
        if kind in ("play", "leaders", "stats", "scoring", "winprob"):
            g = self.find(data)
            d = self.details.get(g.id)
            if kind == "play":
                return s.play(self, g, d, el)
            if kind == "winprob":
                return s.winprob(self, g, g.wp if g.wp is not None else d.wp)
            return {"leaders": s.leaders, "stats": s.stats}[kind](self, g, d) if kind != "scoring" else s.scoring(self, g, d, el)
        if kind == "grid":
            live = self.live()
            n = (len(live) + 3) // 4
            return s.grid(self, live[data * 4:data * 4 + 4]) if data < n else None
        if kind == "teams":
            return s.teams(self, data)
        if kind == "card":
            return s.team_card(self, data)
        if kind == "sched":
            return s.team_sched(self, data, [g for g in self.nexts.get(data[0] + data[1]) or () if g.when > time.time()])
        if kind == "news":
            return s.news(self, *data)
        if kind == "table":
            lg, title, rows = data
            t = title.upper().replace("DIVISION", "").strip()
            return s.rolling(self, t if lg in t or t[:3] in ("NFC", "AFC") else lg + " " + t, s.standings_rows(self, lg, rows), el, dur)
        if kind == "rank":
            n, rows = self.ranks[data]
            return s.rolling(self, n, s.rank_rows(self, data, rows), el, dur)
        if kind == "field":
            return s.rolling(self, data.name.upper(), s.field_rows(self, data), el, dur, 12)
        if kind == "stocks":
            return s.stocks(self, data)
        if kind == "headline":
            return s.headline(self, data)
        if kind == "weather":
            p = self.cfg["places"]
            if data < len(p):
                return s.weather(self, self.wxs.get(p[data][0]), p[data][1] or p[data][0], low)
            return s.weather(self, None, "", low)
        if kind in ("trivia", "answer"):
            return s.trivia(self, data, kind == "answer", low)
        if kind == "history":
            return s.history(self, data)
        if kind == "note":
            return s.note(self, data)
        if kind == "warn":
            return s.warn(self, data, el)
        if kind == "alert":
            return s.warn(self, data[1], el) if isinstance(data, tuple) else s.alert(self, data, el)
        return s.clock(self, data or "", low)

    def step(self, now):
        """The picture for this moment, and how long it may stay up (seconds)."""
        s, c = self.scr, self.cfg
        self.logos.on = c["logos"]
        self.beat = 1
        if now < self.test_until:
            return s.panel_test(self, 24 - (self.test_until - now)), .05
        if self.setup:
            return s.setup(self, AP_NAME, self.ip or "192.168.4.1", self.ap_pw, self.lost, now - self.setup_t0), .2
        if self.msg:
            return s.message(self, self.msg), .2
        if self.ip and (not c["welcomed"] or now < self.link_until):
            return s.link(self, self.ip, c.get("pin", ""), self.port), .2
        if self.asleep() and c["night"] != "dim":
            self.cur = None
            return self.d.blank(), .5
        if self.alerts and (self.cur is None or self.cur[0] != "alert"):
            al = self.alerts.pop(0)
            self.cur = ("alert", al, 6.5 if not isinstance(al, tuple) else 7, now)
        if self.cur is None or now - self.cur[3] >= self.cur[2] or (self.replan and self.cur[0] != "alert"):
            with self.lock:
                if self.replan or not self.plan:
                    self.replan = False
                    self.plan = self.build_plan()
                self.cur = self.plan.pop(0) + (now,)
        kind, data, dur, t0 = self.cur
        el = now - t0
        low = kind == "main" or c["layout"] == "line" and bool(c["bots"]) and (
            kind in ("weather", "clock", "trivia", "answer", "sports"))
        if kind in ("trivia", "answer"):
            low = low and s.trivia_fits(data)
        self.logos.on = c["logos"]
        im = self.draw(kind, data, el, dur, low)
        if im is None:                                        # nothing left to show there (the games ended)
            self.cur = None
            return self.step(now) if self.plan else (self.d.blank(), .1)
        wait = .1
        if low:
            if self.strip_dirty and (self.strip is None or not self.processes):
                self.make_strip()
            wait = self.creep(now)
            s.bottom(self, im, self.strip, self.scroll)
        elif kind in ("alert", "table", "rank", "field"):
            wait = .024
        self.scroll_t = now
        return im, wait

    def updater_says(self):
        """What boot.py and the updater keep about the version that is running (None: the installer's own copy)."""
        try:
            import tp_update
            return tp_update.current(DATA)
        except Exception:
            return None

    def usb_mark(self):
        return os.path.join(DATA, "usb-off.trying")

    def mark(self, on):
        """A note on the card, written before the USB sockets go off and taken away two minutes later.  Found at the
        next start, it means the ticker did not get through those two minutes.  True when the note is as asked."""
        p = self.usb_mark()
        try:
            if on:
                with open(p, "w") as f:
                    f.write(VERSION)
                    f.flush()
                    os.fsync(f.fileno())
            elif os.path.exists(p):
                os.remove(p)
        except OSError:
            return False
        self.usb_marked = on
        return True

    def on_wifi(self, now):
        return bool(self.ip) and not self.setup and now - getattr(self, "net_ok", now) < 90

    def hush(self, now):
        """Nothing in here may ever stop the ticker: at the first thing that goes wrong it is left alone until the next start."""
        try:
            self._hush(now)
        except Exception as e:
            self.leds = False
            print("LED core counting stopped:", repr(e), flush=True)

    def _hush(self, now):
        """Every few seconds, off to the side of the drawing.  Counts what interrupts the core that drives the panel
        (a Pi 3 hands every interrupt from its USB, Wi-Fi and card chips to each core in turn, that one included, and
        only a rebuilt kernel stops it).  And when asked to (Advanced; off unless someone turns it on) switches off
        the Pi 3's USB sockets and network-cable socket: their chip interrupts thousands of times a second with
        nothing plugged in, and the ticker does not use it.  NOT YET SEEN ON A REAL PI 3B+, so it is careful: only on
        Wi-Fi with no cable in, only once this start has proved itself, back on if the Wi-Fi goes, gone at the next
        restart of the Pi, and if the ticker stops within two minutes of doing it the switch turns itself off."""
        if now < self.hush_due or not self.leds:
            return
        self.hush_due = now + 5
        d = self.d
        if now >= self.irq_due:
            got = d.irqs(self.sysroot)
            if self.irq_seen and got:
                self.irq = d.irq_rate(self.irq_seen[1], got, now - self.irq_seen[0]) or self.irq
            self.irq_seen, self.irq_due = (now, got), now + 30
        off = d.usb_off(self.sysroot)
        want = self.cfg["quiet"] and not self.usb_wait
        lost = self.cfg["quiet"] and self.up() > 120 and not self.on_wifi(now)   # (a start is given time to find its Wi-Fi)
        if off and (not self.cfg["quiet"] or lost):
            d.usb(True, self.sysroot)
            self.mark(False)
            self.usb_off, self.irq, self.irq_was, self.irq_seen, self.irq_due = False, None, None, None, now
            if lost:                                          # for a cable, if someone has one; off again when the Wi-Fi is back
                self.usb_hold = now + 120                     # (not straight away: a Wi-Fi that comes and goes)
                self.usb_note = "The Pi's USB sockets are back on while the Wi-Fi is away. "
            print("USB sockets: back on" + (" (the Wi-Fi was lost)" if lost else ""), flush=True)
        elif off and want and not self.usb_off:
            self.usb_off, self.usb_note = True, ""            # off since before this start: nothing more to do
        elif self.usb_off and self.usb_marked and now - self.usb_t > 120:
            self.mark(False)                                  # two minutes on, still running and still on Wi-Fi: a keeper
        elif want and off is not True:
            if now < self.usb_hold:
                return
            if self.proven:                                   # a version that has run before: as soon as the Wi-Fi is there,
                if self.up() < 25:                            # so a ticker that is plugged in does not flicker for long
                    return
            elif self.up() < 150 or not self.confirmed or self.irq is None:
                return                                        # a new version: not until this start has proved itself (boot.py
            #                                                   goes back a version after three bad starts; this must not count)
            why = d.usb_why(self.sysroot)
            if why and "cable" not in why:
                self.usb_wait = True                          # not a Pi 3, or no such switch: nothing to do, nothing to say
                return
            why = why or ("" if self.on_wifi(now) else "the ticker is not on Wi-Fi")
            if why:
                self.usb_note = "The Pi's USB sockets were left on: %s. " % why
            elif not self.mark(True):
                self.usb_wait, self.usb_note = True, "The Pi's USB sockets were left on: nothing can be saved on the card. "
            elif d.usb(False, self.sysroot):
                self.usb_off, self.usb_t, self.irq_was, self.usb_note = True, now, self.irq[0] if self.irq else None, ""
                self.irq, self.irq_seen, self.irq_due = None, None, now       # count afresh, to see what it did
                print("USB sockets: off" + (" (the panel's core was interrupted %d times a second)" % self.irq_was if self.irq_was is not None else ""), flush=True)
            else:
                self.mark(False)
                d.usb(True, self.sysroot)
                self.usb_wait, self.usb_note = True, "The Pi's USB sockets could not be switched off. "
                print("USB sockets: could not be switched off", flush=True)

    def core_free(self):
        """install.sh sets one of the Pi's four cores aside for the LED library (isolcpus=3); without it the panel flickers."""
        if not hasattr(self, "_core"):
            try:
                with open("/proc/cmdline") as f:
                    self._core = set_aside(f.read())
            except OSError:
                self._core = True
        return self._core

    def creep(self, now):
        """Moves the bottom line on for this picture and gives back how long until the next one.
        It moves a whole number of dots, the same number every picture: letters that jump one dot, then two, then
        one shimmer and are hard to read.  A Pi that cannot draw as fast as the speed asks takes two dots a picture."""
        rate = SPEEDS.get(self.cfg["speed"], SPEEDS[2])
        if self.cfg["refresh"] and self.panel.m is not None:  # the panel is held at a steady rate: move in step with it,
            self.beat = max(1, round(self.cfg["refresh"] / rate))     # on every 2nd, 3rd or 4th redraw, so each step
            rate = self.cfg["refresh"] / self.beat                    # lasts exactly as long as the one before
        dt, self.creep_t = now - self.creep_t, now
        if not 0 < dt < .3:                                   # the line was not on the last picture: start evenly again
            self.hop, self.hop_dt = 1, 1 / rate
            return 1 / rate
        self.hop_dt += (dt - self.hop_dt) * .1
        if self.hop_dt * rate > self.hop + .6:                # drawing takes longer than a one-dot step allows
            self.hop += 1
        elif self.hop > 1 and self.hop_dt * rate < self.hop - .6:
            self.hop -= 1
        self.scroll = int(self.scroll) + self.hop
        return self.hop / rate

    def show(self, im):
        c = self.cfg
        self.panel.show(im, 8 if self.asleep() and c["night"] == "dim" else c["bright"], c["tone"], c["amps"], self.beat)

    def gauge(self, now):
        """Keeps note of how long a picture takes to draw and, now and then, how fast the panel is really redrawn."""
        self.draw_t += (time.monotonic() - now - self.draw_t) * .05
        if time.monotonic() > self.hz_due:
            self.hz_due = time.monotonic() + (20 if self.panel.hz is None else 600)
            self.panel.measure(15)
            self.creep_t = 0.0                                # the bottom line starts evenly again after the pause

    def render_loop(self):
        beat = bad = 0
        notify("READY=1")
        while not self.quit:
            now = time.monotonic()
            if not self.confirmed and self.up() > 120:
                # running for two minutes: a new version is a keeper (here, not in the download loop, so that a
                # ticker waiting in setup mode never counts its own restarts as a version that would not start)
                self.confirmed = True
                try:
                    import tp_update
                    tp_update.confirm(DATA, VERSION)
                except Exception as e:
                    print("confirm", repr(e))
            try:
                im, wait = self.step(now)
                self.show(im)
                self.gauge(now)
                bad = 0
            except Exception:                                  # one screen that will not draw is skipped, never the end
                import traceback
                traceback.print_exc()
                self.cur, wait, bad = None, .2, bad + 1
                if bad > 50:
                    raise
            if now - beat > 5 and now - self.data_beat < 300:  # both halves alive: tell systemd's watchdog
                beat = now
                notify("WATCHDOG=1")
            time.sleep(max(.002, wait - (time.monotonic() - now)))

    # ------------------------------------------------------------ getting online
    def go_online(self):
        """Join the home Wi-Fi, or open the setup network."""
        import tp_net
        import tp_web
        try:
            c = self.cfg
            if self.wifi and not tp_net.SIM:
                if c["ssid"]:
                    self.msg = [("JOINING WI-FI", self.d.GOLD), (c["ssid"], self.d.WHITE)]
                    tp_net.save_home(DATA, c["ssid"], c["pw"])
                tp_net.stop_hotspot()
                self.ip = tp_net.ip()
                if not c["ssid"]:
                    tp_net.forget_home(DATA)         # after "Move to a new Wi-Fi": the old network is really gone
                if not self.ip and c["ssid"]:
                    tp_net.join(DATA)
                wait = float(os.environ.get("SBT_WAIT", 1))                      # (the tests wait less)
                end = time.monotonic() + (75 if c["ssid"] else 25) * wait
                asked = time.monotonic()
                while not self.ip and time.monotonic() < end and not self.quit:
                    self.data_beat = time.monotonic()
                    time.sleep(1)
                    self.ip = tp_net.ip()
                    if not self.ip and c["ssid"] and time.monotonic() - asked > 20 * wait:
                        asked = time.monotonic()     # its first try can fail on a router that is still starting: ask again
                        tp_net.join(DATA)
                if not self.ip:
                    return self.setup_mode(bool(c["ssid"]))
            else:
                self.ip = tp_net.ip()
            self.net_ok = time.monotonic()
            self.web = tp_web.Web(self, self.port)
            self.port = self.web.port
            moved = self.ip != c.get("last_ip")
            self.link_until, self.link_start = time.monotonic() + (120 if moved and c["welcomed"] else 30), True
            if moved:
                c["last_ip"] = self.ip
                self.dirty = time.monotonic()
            self.msg = None
            self.data_loop()
        except Exception:
            import traceback
            traceback.print_exc()
            time.sleep(5)
            self.quit = True

    def setup_mode(self, lost):
        import tp_net
        import tp_web
        c = self.cfg
        self.msg = [("LOOKING FOR", self.d.GOLD), ("WI-FI NETWORKS", self.d.GREY)]
        self.nets = tp_net.scan()
        k = c.get("ap_key") or ""
        if len(k) != 8 or k[:4] != k[4:]:
            code = "%04d" % random.SystemRandom().randrange(10000)
            c["ap_key"] = code + code                       # Wi-Fi refuses passwords under 8 letters: the code typed twice
            save_cfg(c)
        self.ap_pw = c["ap_key"] if c.get("setup_lock") else ""
        self.ip = tp_net.AP_IP
        for _ in range(5):
            if tp_net.hotspot(AP_NAME, self.ap_pw):
                break
            time.sleep(3)
        else:
            print("could not start the setup network")
            self.quit = True
            return
        self.lost, self.setup, self.setup_t0, self.msg = lost, True, time.monotonic(), None
        self.web = tp_web.Web(self, self.port)
        t0 = time.monotonic()
        while not self.quit:
            time.sleep(1)
            self.data_beat = now = time.monotonic()
            # Maybe the router was just slow after a power cut: try the saved Wi-Fi again every 5 minutes,
            # but never while someone is using the setup page.
            if lost and now - t0 > 300 and now - self.web.last > 180:
                self.quit = True

    def run(self):
        threading.Thread(target=self.go_online, daemon=True, name="online").start()
        try:
            self.render_loop()
        finally:
            self.mark(False)                     # an ordinary stop is not the ticker failing with its USB sockets off
            if self.dirty:
                save_cfg(self.cfg)
            if self.pool:
                self.pool.shutdown(wait=False, cancel_futures=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--emulator", action="store_true", help="draw with RGBMatrixEmulator")
    a.add_argument("--none", action="store_true", help="no panels")
    a.add_argument("--port", type=int, default=80)
    a.add_argument("--no-wifi", action="store_true", help="leave the network alone")
    a.add_argument("--test", action="store_true", help="only the panel test picture, until Ctrl-C")
    a.add_argument("--demo", action="store_true", help="on a computer: straight to the scores, no welcome screen")
    o = a.parse_args()
    os.makedirs(DATA, exist_ok=True)
    app = App("emulator" if o.emulator else "none" if o.none else "auto", o.port, wifi=not o.no_wifi)
    if o.demo:
        app.cfg["welcomed"] = True
        app.cfg["last_ip"] = "demo"
    signal.signal(signal.SIGTERM, lambda *_: setattr(app, "quit", True))
    if o.test:
        t0 = time.monotonic()
        try:
            while not app.quit:
                app.show(app.scr.panel_test(app, time.monotonic() - t0))
                time.sleep(.03)
        except KeyboardInterrupt:
            pass
    else:
        app.run()
    app.panel.close()
    sys.stdout.flush()
    os._exit(0)                                               # systemd starts it again


if __name__ == "__main__":
    main()
