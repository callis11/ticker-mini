# Ticker Mini - a small sports / weather / trivia ticker for a gift.
# Board: Pimoroni Interstate 75 W (RP2350).  Screen: two 64x64 panels side by side (128 x 64).
# No music, no games.  Everything is set from a phone on the same Wi-Fi.
import asyncio
import gc
import json
import os
import time

import tk_net
import tk_data
import tk_gfx
import tk_screens as scr
import tk_web
import tk_logo
from tk_gfx import WHITE, GREY, GOLD, RED, exists

VERSION = "2.16"
CFG = "config.json"
AP_NAME = "ScoreBoxTicker-Setup"
MODES = ("mix", "sports", "weather", "trivia")
BOTS = ("scores", "weather", "clock", "off")       # what the bottom line can show
DEFAULT = {"ssid": "", "pw": "", "name": "ticker", "place": "", "town": "", "lat": None, "lon": None, "off": 0,
           "mode": "mix", "bright": 75, "amps": 3, "tone": 1, "logo": 40, "logos": True, "alerts": True,
           "teams": [["CFB","127","MSU","Michigan St","18453b","ffffff"],["CBB","127","MSU","Michigan St","18453b","ffffff"],["NFL","8","DET","Lions","0076b6","bbbbbb"],["MLB","6","DET","Tigers","0c2340","fa4616"],["NBA","8","DET","Pistons","c8102e","1d42ba"]],  # Spartans (football and basketball), Lions, Tigers, Pistons; changeable on the phone page
           "bot": "scores", "bot_all": False, "hold": False, "delay": 0,
           "leagues": ["NFL", "NBA", "NHL", "MLB", "CFB", "CBB"], "cats_off": [], "sleep": None,
           "order": "RGB", "panel": "generic", "pin": "", "ap_key": "", "places": [], "welcomed": False,
           "setup_lock": False, "night": "off", "note": "", "note_until": 0, "upsets": True, "wxwarn": True,
           "auto_update": True, "close": True, "cfgv": 1}
KEEP = ("order", "panel", "ap_key")     # belong to the panels and the board, not the owner: Erase everything keeps them


def load_default():
    return json.loads(json.dumps(DEFAULT))       # a deep copy, so lists in DEFAULT are never shared


MOVED = [False]         # settings from an older version were brought up to date on this start: save them


def load_cfg():
    c = load_default()
    old = None
    try:
        with open(CFG) as f:
            old = json.load(f)
        c.update(old)
    except (OSError, ValueError, TypeError):
        old = None
    if old is not None and not old.get("cfgv"):
        # 2.16, once: medium logos, so the bottom line runs under the games too (Andrew wants that as the usual look, as on
        # the Pi tickers).  Only where a bottom line is on; with none, big logos on a full screen are right.  Whoever picks
        # Big again afterwards keeps it
        if c.get("logo") == 48 and c.get("bot") != "off":
            c["logo"] = 40
        c["cfgv"] = 1
        MOVED[0] = True
    if not c.get("places") and c.get("place"):            # settings saved before there could be 3 towns
        c["places"] = [[c["place"], c["town"], c["lat"], c["lon"]]]
    return c


def save_cfg(c):
    with open(CFG + ".new", "w") as f:
        json.dump(c, f)
    try:
        os.remove(CFG)
    except OSError:
        pass
    os.rename(CFG + ".new", CFG)


def reset():
    import machine
    machine.reset()


class App:
    def __init__(self):
        self.cfg = c = load_cfg()
        self.g = tk_gfx.Gfx(c["panel"], c["order"])
        self.set_bright()
        self.boards = {}            # league -> list of games from its score page
        self.past = {}              # NFL / CFB -> last game day's finals (football is once a week)
        self.team_games = {}        # "NFL8" -> that team's current/next game from its own page
        self.last = {}              # "NFL8" -> that team's last finished game (last night's or last week's)
        self.tstats = {}            # "NFL8" -> (record, standing) from the team's own page
        self.useen = {}             # college game id -> how far its upset alerts have gone
        self.cseen = {}             # game id -> how far its close-game alert has gone
        self.fs_kb = None           # storage free on the board, in KB (measured now and then: see fs_free)
        self.fs_t = 0
        self.warns = []             # weather service warnings for the first town: (event, until)
        self.warn_seen = set()
        self.accent = None          # a team colour on days one of "my" teams plays
        self.skip = False           # button A was tapped: move on to the next screen
        self.upd_now = False        # "Check for an update now" was tapped on the phone page
        self.upd_day = None         # the day the overnight check last ran
        self.upd_state = ""
        self.started = time.time()
        self.up = 0                 # how long it has been running, in ms (the clock itself jumps when it is first set)
        self.up_t = time.ticks_ms()
        self.confirmed = False
        self.wx = None              # the first town's weather (also used for the time zone)
        self.wxs = {}               # every town's weather, by what was typed for it
        self.off = c.get("off", 0)  # hours from UTC, in seconds (comes with the weather)
        self.segs = []
        self.seg_w = 0
        self.scroll = 0
        self.alerts = []
        self.seen = {}
        self.trivia = tk_data.Trivia()
        self.ip = None
        self.setup = False
        self.ap_pw = ""
        self.lost = False
        self.nets = []
        self.msg = [("SCOREBOXTICKER", GOLD, False), ("STARTING", GREY, False)]
        self.link_until = 0
        self.link_start = False     # the address is showing because the ticker just started
        self.plan = []
        self.replan = False
        self.rot = 0
        self.laps = 0
        self.due = {}
        self.lists = set()
        self.fails = 0
        self.gen = 0                # goes up each time fresh scores arrive
        self.pend = []              # fresh scores waiting out the TV delay
        self.heal = self.heal_info()    # (how many times it has restarted itself, when, why): see watchdog
        self.low = 0                    # passes in a row with little memory left
        self.low_t = 0                  # how long it had been running when memory was last fine
        self.nws_oom = 0                # weather-warning checks in a row that had no room for a secure connection
        self.mem = gc.mem_free()        # memory free, measured just after a tidy-up (what the Status line shows)
        self.logo_tried = set()
        self.logo_fails = {}        # team picture -> times the download itself failed (Wi-Fi or memory), retried
        self.dirty = time.time() + 5 if MOVED[0] else 0
        MOVED[0] = False
        self.port = 80
        self.web = tk_web.Web(self)
        tk_net.before = self.free_pictures
        tk_net.after = tk_logo.reserve
        gc.collect()
        gc.threshold(gc.mem_free() // 4 + gc.mem_alloc())     # tidy memory early and often
        for d in ("logos", "teams"):
            try:
                os.mkdir(d)
            except OSError:
                pass

    def free_pictures(self):
        """A secure connection needs a big piece of memory in one go: lend it the block set aside for unpacking
        logos. (The logo buffers themselves stay: they are small and fixed.)"""
        tk_logo._release()

    # ------------------------------------------------------------ settings
    def set_bright(self):
        scr.LOGO = self.cfg.get("logo") if self.cfg.get("logo") in (0, 40) else 48
        self.g.level = max(12, min(256, int(self.cfg["bright"] * 2.56)))
        self.g.tone = self.cfg.get("tone", 1)
        self.g.amps = self.cfg.get("amps", 3)

    def league_names(self):
        return tk_data.LEAGUE_ORDER

    def state(self):
        c = self.cfg
        return {"v": VERSION, "name": c["name"], "mode": c["mode"], "bright": c["bright"], "tone": c.get("tone", 1), "amps": c.get("amps", 3), "logo": c.get("logo", 40), "logos": c["logos"],
                "alerts": c["alerts"], "bot": c["bot"], "bot_all": c["bot_all"], "hold": c["hold"], "delay": c["delay"], "places": [[p[0], p[1]] for p in c["places"]],
                "welcomed": c["welcomed"], "setup_lock": c["setup_lock"], "place": c["place"], "town": c["town"], "teams": c["teams"],
                "leagues": c["leagues"], "all": list(tk_data.LEAGUE_ORDER), "cats": self.trivia.cats,
                "cats_off": c["cats_off"], "sleep": c["sleep"], "order": c["order"], "ip": self.ip,
                "busy": list(self.lists), "night": c["night"], "note": c["note"], "note_until": c["note_until"],
                "upsets": c["upsets"], "wxwarn": c["wxwarn"], "auto_update": c["auto_update"], "close": c.get("close", True),
                "status": "Memory free %d KB. %s%d of %d teams' records loaded. %d logos saved, %s. %s%s" % (
                    self.mem // 1024, ("Storage free %d KB. " % self.fs_kb) if self.fs_kb is not None else "",
                    min(len(self.tstats), len(c["teams"])), len(c["teams"]), self.logo_count(),
                    "every game today and tomorrow has its logos" if not self.logos_missing()
                    else "%d still to get for today and tomorrow" % self.logos_missing(),
                    ("Recent download problems: " + "; ".join(tk_net.errors)) if tk_net.errors else "No download problems.",
                    self.heal_text()),
                "update": "Version " + VERSION + (". " + self.upd_state if self.upd_state else "")}

    def apply(self, d):
        """Take changes sent from the phone page. Anything odd is ignored."""
        c = self.cfg
        try:
            if d.get("mode") in MODES:
                c["mode"] = d["mode"]
                self.replan = True
            if "bright" in d:
                c["bright"] = max(5, min(100, int(d["bright"])))
                self.set_bright()
            if d.get("logo") in (0, 40, 48) and d["logo"] != c.get("logo", 40):
                c["logo"] = d["logo"]
                c["logos"] = d["logo"] != 0           # "no logos" also stops fetching them
                self.set_bright()
                self.logo_tried = set()               # the other size is fetched for every team
                self.g.no_logo = {}
                self.g.lgs = {}
                self.replan = True
            if d.get("tone") in (0, 1, 2):
                c["tone"] = d["tone"]
            if d.get("amps") in (0, 2, 3, 4):
                c["amps"] = d["amps"]
                self.set_bright()
            for k in ("logos", "alerts", "bot_all", "hold", "upsets", "wxwarn", "auto_update", "close"):
                if k in d:
                    c[k] = bool(d[k])
                    self.replan = True
            if "delay" in d:
                c["delay"] = max(0, min(120, int(d["delay"])))      # seconds to hold scores back for the TV
            if d.get("bot") in BOTS:
                c["bot"] = d["bot"]
                scr.build_strip(self.g, self)
                self.replan = True
            if "place" in d and "places" not in d:            # older pages, and the setup page: the first town
                d["places"] = [d["place"]] + [p[0] for p in c["places"][1:]]
            if isinstance(d.get("places"), list):
                old = {p[0].lower(): p for p in c["places"]}
                new = []
                for p in d["places"]:
                    p = str(p).strip()[:40]
                    if p and p.lower() not in [x[0].lower() for x in new] and len(new) < 3:
                        new.append(old.get(p.lower()) or [p, "", None, None])
                c["places"] = new
                for k in list(self.wxs):
                    if k.lower() not in [x[0].lower() for x in new]:
                        del self.wxs[k]
                self.sync_first()
                self.replan = True
            if isinstance(d.get("tz"), int) and -14 * 3600 <= d["tz"] <= 14 * 3600 and not self.wx:
                # the phone's own time zone: keeps the clock right until (or without) a weather town,
                # whose time zone takes over once its weather arrives
                if c["off"] != d["tz"]:
                    c["off"] = self.off = d["tz"]
            if d.get("night") in ("off", "dim"):
                c["night"] = d["night"]
            if "note" in d:
                # a message from whoever set it up ("Merry Christmas Mike - from Andrew"), shown every round
                c["note"] = " ".join(str(d["note"]).split())[:120]
                days = int(d.get("note_days", 0))
                if not c["note"] or days <= 0:
                    c["note_until"] = 0                       # until it is cleared
                else:
                    t = time.gmtime(time.time() + self.off)   # to midnight tonight, plus whole days after
                    left = 86400 - (t[3] * 3600 + t[4] * 60 + t[5])
                    c["note_until"] = int(time.time()) + left + (days - 1) * 86400
                self.replan = True
            if "setup_lock" in d:
                c["setup_lock"] = bool(d["setup_lock"])
            if "welcomed" in d:
                c["welcomed"] = bool(d["welcomed"])
                self.replan = True
            if "teams" in d and isinstance(d["teams"], list):
                teams = []
                for t in d["teams"][:6]:
                    if isinstance(t, list) and len(t) >= 6 and t[0] in tk_data.LEAGUES and str(t[1]).isdigit():
                        teams.append([t[0], str(t[1]), str(t[2])[:6], str(t[3])[:16], str(t[4])[:6], str(t[5])[:6]])
                c["teams"] = teams
                scr.build_strip(self.g, self)
                self.replan = True
            if "leagues" in d and isinstance(d["leagues"], list):
                c["leagues"] = [x for x in tk_data.LEAGUE_ORDER if x in d["leagues"]]
                scr.build_strip(self.g, self)
            if "cats_off" in d and isinstance(d["cats_off"], list):
                c["cats_off"] = [str(x)[:24] for x in d["cats_off"][:40]]
                self.trivia.bag = []
            if "sleep" in d:
                s = d["sleep"]
                c["sleep"] = [int(s[0]) % 24, int(s[1]) % 24] if isinstance(s, list) and len(s) == 2 else None
            if d.get("order") in tk_gfx.ORDERS:
                c["order"] = d["order"]
            if "name" in d:
                nm = "".join(ch for ch in str(d["name"]).lower() if ch.isalpha() or ch.isdigit() or ch == "-")[:20]
                c["name"] = nm or "ticker"
        except (ValueError, TypeError, IndexError) as e:
            print("bad setting", repr(e))
        self.dirty = time.time() + 2

    def action(self, a):
        if a == "alert":
            t = self.cfg["teams"][0] if self.cfg["teams"] else ["NFL", "0", "TEAM", "YOUR TEAM", "ffb81c", ""]
            self.alerts.append(("TOUCHDOWN" if t[0] in ("NFL", "CFB") else "SCORE", t[3].upper(), "TEST ALERT",
                                tk_data.team_rgb(t[4], t[5])))
        elif a == "link":
            self.link_until = time.ticks_add(time.ticks_ms(), 15000)
        elif a == "update":
            self.upd_now = True
            self.upd_state = "restarting to check..."
        elif a == "restart":
            save_cfg(self.cfg)
            asyncio.create_task(self.restart_soon())
        elif a == "forget":                    # Move to a new Wi-Fi: keeps teams, towns and settings
            self.cfg["ssid"] = self.cfg["pw"] = ""
            self.cfg["welcomed"] = False
            save_cfg(self.cfg)
            asyncio.create_task(self.restart_soon())
        elif a == "reset":                     # Erase everything: back the way it came, for a new owner
            keep = {k: self.cfg.get(k) for k in KEEP}
            self.cfg = load_default()
            self.cfg.update(keep)
            save_cfg(self.cfg)
            asyncio.create_task(self.restart_soon())
        else:
            return False
        return True

    async def restart_soon(self):
        await asyncio.sleep(2)
        reset()

    def show_link_at_start(self, ip):
        """Every time it starts, the address and QR code show for 30 seconds, in case the phone lost the page.
        If the router gave it a new address (an old bookmark no longer works) they stay up for 2 minutes.
        Either way they go away as soon as the phone page is opened."""
        moved = ip != self.cfg.get("last_ip")
        if moved:
            self.cfg["last_ip"] = ip
            self.dirty = time.time() + 2
        self.link_until = time.ticks_add(time.ticks_ms(), 120000 if moved else 30000)
        self.link_start = True

    def sync_first(self):
        """The first town is also kept in the old single-town settings (screens and the time zone use it)."""
        c = self.cfg
        f = c["places"][0] if c["places"] else ["", "", None, None]
        c["place"], c["town"], c["lat"], c["lon"] = f[0], f[1], f[2], f[3]
        self.wx = self.wxs.get(f[0])
        scr.build_strip(self.g, self)

    def save_wifi(self, d):
        ssid = str(d.get("ssid", "")).strip()[:32]
        if not ssid:
            return False
        pin = str(d.get("pin", "")).strip()
        if pin and (len(pin) != 4 or not pin.isdigit()):
            return False                 # 2.16: a PIN is theirs to choose.  None typed: no PIN, and an earlier owner's goes
        self.cfg["ssid"] = ssid
        self.cfg["pw"] = str(d.get("pw", ""))[:64]
        self.cfg["pin"] = pin
        place = str(d.get("place", "")).strip()[:40]
        if place:
            self.apply({"place": place})
        self.apply({"tz": d.get("tz")})
        save_cfg(self.cfg)
        if self.cfg["auto_update"]:
            # 2.16: a ticker that has just been given a Wi-Fi looks for an update as soon as it has joined (see
            # update_at_start), not at 3 in the morning: one that sat in a drawer is current within minutes
            try:
                with open("upd_check", "w") as f:
                    f.write("wifi")
            except OSError:
                pass
        asyncio.create_task(self.restart_soon())
        return True

    def want_list(self, lg):
        if lg not in self.lists:
            self.lists.add(lg)
            asyncio.create_task(self.get_list(lg))

    async def get_list(self, lg):
        try:
            n = await tk_data.fetch_team_list(lg, "teams/%s.txt" % lg)
            print("team list", lg, n)
        except Exception as e:
            print("team list failed", repr(e))
        self.lists.discard(lg)
        gc.collect()

    # ------------------------------------------------------------ which games matter
    def my_game(self, t):
        """The game to show for one of 'my' teams: from the league page when it is there, else the team's own page."""
        for gm in self.boards.get(t[0]) or ():
            if gm.side(t[1]) is not None:
                return gm
        return self.team_games.get(t[0] + t[1])

    def in_season(self, t, now=None):
        """Is this one of 'my' teams worth a line on the My Teams screen just now: playing, a game within five weeks, or
        one in the last four days.  A team whose season is over is left off until it has a game again (Andrew, of
        Michigan State football with no bowl: "we dont need to see it until august unless they are in a bowl").  Five
        weeks, not "any game": next season's opener can be on the schedule months ahead."""
        now = now or time.time()
        gm = self.my_game(t)
        if gm is not None:
            if gm.state == "in":
                return True
            if gm.state == "pre" and (not gm.when or now - 3 * 3600 < gm.when < now + 35 * 86400):
                return True
            if gm.state == "post" and 0 <= now - gm.when < 4 * 86400:
                return True
        la = self.last.get(t[0] + t[1])
        return bool(la) and 0 <= now - la.when < 4 * 86400

    def teams_now(self):
        """'My' teams that have a record to show and are in season: the lines of the My Teams screen."""
        return [t for t in self.cfg["teams"] if self.tstats.get(t[0] + t[1]) and self.in_season(t)]

    def relevant(self, gm, now, mine):
        if gm.state == "in" or not gm.when:
            return True
        if gm.state == "pre":
            return -7200 < gm.when - now < (7 * 86400 if mine else 18 * 3600)
        return now - gm.when < 20 * 3600

    def find(self, gid):
        for games in self.boards.values():
            for gm in games:
                if gm.id == gid:
                    return gm
        for gm in self.team_games.values():
            if gm is not None and gm.id == gid:
                return gm
        return None

    def featured(self):
        now = time.time()
        mine = []
        rest = []
        ids = set()
        for t in self.cfg["teams"]:
            gm = self.my_game(t)
            if gm is not None and gm.id not in ids and self.relevant(gm, now, True):
                mine.append(gm)
                ids.add(gm.id)
        late = []
        for lg in tk_data.LEAGUE_ORDER:
            if lg in self.cfg["leagues"]:
                for gm in self.boards.get(lg) or ():
                    if gm.id in ids:
                        continue
                    if gm.state == "in":
                        rest.append(gm)
                    elif self.relevant(gm, now, False):
                        late.append(gm)
        if not rest and not any(gm.state == "in" for gm in mine):
            # nothing on right now: last week's football finals take turns too
            for lg in ("NFL", "CFB"):
                if lg in self.cfg["leagues"]:
                    for gm in self.past.get(lg) or ():
                        if gm.id not in ids and not any(x.id == gm.id for x in late):
                            late.append(gm)
        # live games always get their turn (a badge stands in for a logo still downloading, and live games'
        # logos are fetched first); games still to come or already over wait until both logos are saved
        rest = [gm for gm in rest + late if gm.state == "in" or self.has_logos(gm)]
        return mine, rest[:20]

    def logo_order(self):
        """Every game held, soonest first: my teams' games, then live ones, then the rest of today and tomorrow.
        Their logos are fetched ahead of time, so a game never has to show without them."""
        mine = self.featured()[0] + self.lasts()
        live = []
        later = []
        for lg in tk_data.LEAGUE_ORDER:
            if lg in self.cfg["leagues"]:
                for gm in self.boards.get(lg) or ():
                    (live if gm.state == "in" else later).append(gm)
                later.extend(self.past.get(lg) or ())
        later.sort(key=lambda gm: abs(gm.when - time.time()) if gm.when else 1 << 30)
        return mine + live + later

    def has_logos(self, gm):
        if not self.cfg["logos"]:
            return True
        return self.have_logo(scr.logo_path(gm.lg, gm.a)) and self.have_logo(scr.logo_path(gm.lg, gm.h))

    def logos_missing(self):
        """How many teams in today's and tomorrow's games are still without a logo (kept for the data loop)."""
        n = 0
        seen = set()
        for gm in self.logo_order():
            for s in (gm.a, gm.h):
                p = scr.logo_path(gm.lg, s)
                if p not in seen:
                    seen.add(p)
                    if not self.have_logo(p):
                        n += 1
        return n

    def lasts(self):
        """Last results for 'my' teams from the past 8 days that are not already on the screen."""
        now = time.time()
        ids = set(gm.id for gm in self.featured()[0])
        out = []
        for t in self.cfg["teams"]:
            gm = self.last.get(t[0] + t[1])
            if gm is not None and gm.id not in ids and now - gm.when < 8 * 86400:
                ids.add(gm.id)
                out.append(gm)
        return out

    def check_alerts(self):
        """Pop a big alert when one of 'my' teams scores, and when their game ends."""
        for t in self.cfg["teams"]:
            gm = self.my_game(t)
            if gm is None:
                continue
            s = gm.side(t[1])
            if s is None:
                continue
            o = gm.h if s is gm.a else gm.a
            try:
                sc = int(s.score)
            except ValueError:
                sc = 0
            if gm.state == "post":
                lst = self.last.get(t[0] + t[1])
                if not lst or lst.when <= gm.when:
                    self.last[t[0] + t[1]] = gm
            key = gm.id + ":" + t[1]
            old = self.seen.get(key)
            self.seen[key] = (max(sc, old[0]) if old else sc, gm.state)
            if old is None or not self.cfg["alerts"]:
                continue
            col = tk_data.team_rgb(t[4], t[5])
            name = t[3].upper()
            line = "%s %s  %s %s" % (s.abbr, s.score, o.abbr, o.score)
            if gm.state == "in" and sc > old[0]:
                d = sc - old[0]
                lg = t[0]
                word = None
                if lg in ("NFL", "CFB"):
                    word = "TOUCHDOWN" if d >= 6 else "FIELD GOAL" if d == 3 else "2 POINTS" if d == 2 else None
                elif lg == "NHL":
                    word = "GOAL"
                elif lg == "MLB":
                    word = "RUN SCORES" if d == 1 else "%d RUNS" % d
                if word:
                    self.alerts.append((word, name, line, col))
            elif old[1] == "in" and gm.state == "post":
                try:
                    won = sc > int(o.score)
                except ValueError:
                    won = False
                self.alerts.append(("FINAL", name + " WIN" if won else name, line, col if won else GREY))
        self.check_upsets()
        self.check_close()
        if len(self.seen) > 40:
            self.seen = {}
        if len(self.alerts) > 4:
            self.alerts = self.alerts[-4:]

    def check_upsets(self):
        """College only: flash when a ranked team is losing late to a lower-ranked or unranked team, and again
        if it loses. Only games seen while still being played, so switching on mid-evening floods nothing."""
        if not (self.cfg["upsets"] and self.cfg["alerts"]):
            return
        for lg in ("CFB", "CBB"):
            for gm in self.boards.get(lg) or ():
                a, h = gm.a, gm.h
                try:
                    sa, sh = int(a.score), int(h.score)
                except ValueError:
                    continue
                if sa == sh:
                    continue
                lose, win = (a, h) if sa < sh else (h, a)
                if lose.rank > 25 or win.rank <= lose.rank:
                    continue                                   # not an upset
                step = self.useen.get(gm.id, 0)
                d = gm.detail.upper()
                late = ("2ND" in d if lg == "CBB" else "4TH" in d) or "OT" in d
                line = "%s %s  %s %s" % (lose.abbr, lose.score, win.abbr, win.score)
                if gm.state == "in":
                    if step == 0:
                        self.useen[gm.id] = step = 1
                    if late and step == 1:
                        self.useen[gm.id] = 2
                        self.alerts.append(("UPSET ALERT", "#%d %s IN TROUBLE" % (lose.rank, lose.abbr), line, RED))
                elif gm.state == "post" and step in (1, 2):
                    self.useen[gm.id] = 3
                    self.alerts.append(("UPSET", "#%d %s FALLS" % (lose.rank, lose.abbr), line, RED))
        if len(self.useen) > 60:
            self.useen = {}

    def check_close(self):
        """2.16: someone else's game in its last minutes and within one score flashes CLOSE GAME, once.  (My teams' games
        have their own alerts.)  College: games with a ranked team only.  Only games first seen before they got close, so
        switching on mid-evening floods nothing."""
        c = self.cfg
        if not (c.get("close", True) and c["alerts"]):
            return
        mine = set(t[0] + t[1] for t in c["teams"])
        for lg in c["leagues"]:
            for gm in self.boards.get(lg) or ():
                if gm.state != "in" or lg + gm.a.id in mine or lg + gm.h.id in mine:
                    continue
                try:
                    m = abs(int(gm.a.score) - int(gm.h.score))
                except ValueError:
                    continue
                late = tk_data.late_close(lg, gm.detail, m)
                if late and lg in ("CFB", "CBB") and min(gm.a.rank, gm.h.rank) > 25:
                    late = False
                step = self.cseen.get(gm.id)
                if step is None:
                    self.cseen[gm.id] = 2 if late else 1          # already close when first seen: leave it
                elif step == 1 and late:
                    self.cseen[gm.id] = 2
                    self.alerts.append(("CLOSE GAME", gm.detail.upper().replace(" - ", " ")[:20],
                                        "%s %s  %s %s" % (gm.a.abbr, gm.a.score, gm.h.abbr, gm.h.score), GOLD))
        if len(self.cseen) > 60:
            self.cseen = {}

    # ------------------------------------------------------------ what goes on the screen next
    def note_on(self):
        c = self.cfg
        if c["note"] and c["note_until"] and time.time() > c["note_until"]:
            c["note"] = ""                          # its time is up
            c["note_until"] = 0
            self.dirty = time.time() + 2
        return c["note"]

    def game_day(self):
        """The colour of the first of 'my' teams playing today (local date), or None."""
        today = scr.local(self)[0:3]
        for t in self.cfg["teams"]:
            gm = self.my_game(t)
            if gm is not None and gm.when and gm.state in ("pre", "in") and \
                    time.gmtime(gm.when + self.off)[0:3] == today:
                return tk_data.team_rgb(t[4], t[5])
        return None

    def build_plan(self):
        m = self.cfg["mode"]
        plan = []
        self.accent = self.game_day()
        if self.note_on():
            plan.append(("note", self.cfg["note"], 7000))
        for w in self.warns:                        # a weather warning gets a turn every round while it lasts
            plan.append(("warn", w, 6000))
        if self.cfg["hold"] and m in ("sports", "mix"):
            # "stay on my team's game while they play": nothing else takes a turn on top until it ends
            live = [gm for gm in self.featured()[0] if gm.state == "in"]
            if live:
                return [("game", gm, 7000) for gm in live]
        if m in ("sports", "mix"):
            mine, rest = self.featured()
            if m == "sports":
                for gm in mine + self.lasts() + rest:
                    plan.append(("sports", gm, 7000))
                if self.teams_now():
                    plan.append(("teams", None, 8000))
                if not plan:
                    plan.append(("clock", "NO GAMES RIGHT NOW", 8000))
            else:
                for gm in mine:
                    plan.append(("sports", gm, 6000))
                self.laps += 1
                if self.laps & 1 == 0:              # every other time round: how my teams did last time
                    for gm in self.lasts():
                        plan.append(("sports", gm, 5000))
                    if self.teams_now():
                        plan.append(("teams", None, 8000))
                n = min(2, len(rest))
                for i in range(n):
                    plan.append(("sports", rest[(self.rot + i) % len(rest)], 5000))
                self.rot += n
        both = self.cfg["bot"] == "weather" and self.cfg["bot_all"]     # weather is already on every screen
        if m == "weather" or (m == "mix" and self.cfg["places"] and not both):
            if self.cfg["places"]:
                for i in range(len(self.cfg["places"])):      # one turn for each weather town
                    plan.append(("weather", i, 8000))
            else:
                plan.append(("weather", None, 8000))
        if m in ("trivia", "mix"):
            t = scr.local(self)
            hist = tk_data.history_today(t[1], t[2])     # this day in Detroit sports history
            if hist:
                self.hist_i = (getattr(self, "hist_i", -1) + 1) % len(hist)
                plan.append(("history", hist[self.hist_i], 9000))
            q = self.trivia.pick(self.cfg["cats_off"])
            if q:
                plan.append(("trivia", q, 9000))
                plan.append(("answer", q, 4000))
        if not plan:
            plan.append(("clock", "", 6000))
        return plan

    def asleep(self):
        s = self.cfg["sleep"]
        if not s or s[0] == s[1]:
            return False
        h = scr.local(self)[3]
        return (s[0] <= h < s[1]) if s[0] < s[1] else (h >= s[0] or h < s[1])

    async def render(self):
        g = self.g
        kind = None
        data = None
        dur = 0
        t0 = 0
        btn = [False, False]
        held = None
        gen = 0
        self.msg_until = 0
        cyc = []                    # the games shown since the last weather / trivia screen
        ci = 0
        blk_t0 = 0                  # when this run of games began
        self.lap_done = True        # have the scores at the bottom gone all the way by since then?
        while True:
            now = time.ticks_ms()
            a = g.button(0)
            b = g.button(1) or g.button(2)
            if a and not btn[0]:
                held = now
            if a and btn[0] and held is not None and time.ticks_diff(now, held) > 1500:
                # button A held down: next mode ("what to show"), named on the screen for a moment
                held = None
                self.apply({"mode": MODES[(MODES.index(self.cfg["mode"]) + 1) % len(MODES)]})
                self.msg = [("SHOWING", GREY, False), (self.cfg["mode"].upper(), GOLD, False)]
                self.msg_until = time.ticks_add(now, 1500)
            if not a and btn[0] and held is not None:   # button A tapped: next screen (trivia: the answer)
                self.skip = True
                held = None
            if b and not btn[1]:                       # the other buttons: show the phone address and PIN
                self.link_until = time.ticks_add(now, 15000)
                self.link_start = False
            btn[0] = a
            btn[1] = b
            if self.msg and self.msg_until and time.ticks_diff(now, self.msg_until) > 0:
                self.msg = None
                self.msg_until = 0
            wait = 30
            if self.setup:
                scr.setup(g, AP_NAME, self.ip or "192.168.4.1", self.ap_pw, self.lost)
                wait = 250
            elif self.msg:
                scr.message(g, self.msg)
                wait = 250
            elif self.ip and (not self.cfg["welcomed"] or time.ticks_diff(self.link_until, now) > 0):
                # after joining Wi-Fi the address (and QR code) stays up until OK is tapped on the phone page
                scr.link(g, self.ip, self.cfg.get("pin", ""))
                wait = 250
            elif self.asleep() and self.cfg["night"] != "dim":
                g.clear()
                wait = 1000
                kind = None
            else:
                g.level = 20 if self.asleep() else max(12, min(256, int(self.cfg["bright"] * 2.56)))
                if self.alerts and kind != "alert":
                    kind, data, dur, t0 = "alert", self.alerts.pop(0), 5000, now
                el = time.ticks_diff(now, t0)
                forced = self.skip
                if self.skip:
                    self.skip = False
                    el = dur
                if kind is None or el >= dur or (self.replan and kind != "alert"):
                    if self.replan or not self.plan:
                        self.plan = self.build_plan()
                        self.replan = False
                    was = kind
                    scrolling = False          # (the game screens no longer have a bottom line to wait for)
                    if (was == "sports" and self.plan[0][0] not in ("sports", "game") and not forced and cyc
                            and scrolling and not self.lap_done and time.ticks_diff(now, blk_t0) < 90000):
                        # weather and trivia wait until the scores at the bottom have all gone by:
                        # until then the games keep taking turns on top
                        kind, data, dur = cyc[ci % len(cyc)]
                        ci += 1
                    else:
                        kind, data, dur = self.plan.pop(0)
                        if kind == "sports":
                            if was != "sports":              # a new run of games: the bottom line starts over
                                cyc = []
                                ci = 0
                                blk_t0 = now
                                self.scroll = 0
                                self.lap_done = not scrolling
                            if len(cyc) < 12:
                                cyc.append((kind, data, dur))
                    t0 = now
                    el = 0
                # is the bottom line showing under this screen?
                # with 48-dot logos the game screens use the whole panel and the bottom line runs under the
                # weather, trivia and clock screens instead; with 40-dot logos it stays under the games too
                low = self.cfg["bot"] != "off" and (kind != "sports" or scr.LOGO != 48)
                if kind == "game":
                    low = False
                    if gen != self.gen:
                        gen = self.gen
                        data = self.find(data.id) or data
                    scr.game(g, self, data, el)
                elif kind == "sports":
                    if gen != self.gen:                # fresh scores came in: show the newest numbers
                        gen = self.gen
                        data = self.find(data.id) or data
                    scr.sports(g, self, data, not low)
                elif kind == "weather":
                    pl = self.cfg["places"]
                    if data and data < len(pl):
                        scr.weather(g, self, low, self.wxs.get(pl[data][0]), pl[data][1])
                    else:
                        scr.weather(g, self, low)
                elif kind == "trivia" or kind == "answer":
                    low = low and scr.trivia_fits(g, data)       # a long question takes the whole screen
                    scr.trivia(g, self, data, el, dur, kind == "answer", low)
                elif kind == "alert":
                    low = False
                    if data[0] == "WARN":
                        scr.warn(g, self, data[1:], el)
                    else:
                        scr.alert(g, self, data, el)
                elif kind == "history":
                    low = False
                    scr.history(g, self, data)
                elif kind == "note":
                    low = False
                    scr.note(g, self, data)
                elif kind == "teams":
                    low = False
                    scr.teams(g, self)
                elif kind == "warn":
                    low = False
                    scr.warn(g, self, data, el)
                else:
                    scr.clock(g, self, data or "", low)
                    if not (low and self.segs):
                        wait = 250
                if low:
                    scr.bottom(g, self)
                    self.scroll += 1
                    if self.segs and self.scroll % (self.seg_w + scr.W) == 0:
                        self.lap_done = True                 # the last score has left the screen:
                        if kind == "sports" and self.plan and self.plan[0][0] not in ("sports", "game"):
                            t0 = time.ticks_add(now, -dur)   # move on to the weather / trivia now
            g.show()
            await asyncio.sleep_ms(wait)

    # ------------------------------------------------------------ getting online
    async def setup_mode(self, retry):
        """No Wi-Fi yet (or it would not join): the ticker makes its own network with a setup page."""
        self.nets = tk_net.wifi_scan()
        k = self.cfg.get("ap_key") or ""
        if len(k) != 8 or k[:4] != k[4:]:
            # The setup Wi-Fi's password: a 4-digit code typed twice, made once per ticker and shown only on its
            # own screen. (Wi-Fi itself will not take a password shorter than 8 characters.)
            import random
            code = "".join(str(random.randint(0, 9)) for _ in range(4))
            self.cfg["ap_key"] = code + code
            save_cfg(self.cfg)
        self.ap_pw = self.cfg["ap_key"] if self.cfg.get("setup_lock") else ""
        self.ip = tk_net.ap_start(AP_NAME, self.ap_pw)
        self.setup = True
        self.lost = retry           # there was a saved Wi-Fi, it just isn't here
        self.msg = None
        await asyncio.start_server(self.web.handle, "0.0.0.0", self.port)
        asyncio.create_task(tk_net.captive_dns(self.ip))
        t = 0
        while True:
            await asyncio.sleep(5)
            t += 5
            # The saved Wi-Fi would not join. Maybe its router was just slow to start after a power cut,
            # so every 5 minutes try it again, but never while someone is using the setup page.
            if retry and t >= 300 and time.time() - self.web.last > 180:
                reset()

    async def data(self):
        c = self.cfg
        if not c["ssid"]:
            await self.setup_mode(False)
        ip = None
        for i in range(3):
            self.msg = [("JOINING WI-FI", GOLD, False), (c["ssid"][:22], WHITE, False)]
            ip = await tk_net.wifi_connect(c["ssid"], c["pw"], c["name"])
            if ip:
                break
        if not ip:
            await self.setup_mode(True)
        self.ip = ip
        tk_net.set_clock()
        self.msg = None
        await self.update_at_start()          # before anything else uses memory
        tk_logo.reserve()                     # then set aside the block that unpacking logos needs
        self.new_logo_style()
        await asyncio.start_server(self.web.handle, "0.0.0.0", self.port)
        self.show_link_at_start(ip)
        while True:
            if time.time() - getattr(self, "memt", 0) > 60:    # memory report in Thonny's shell once a minute
                self.memt = time.time()
                print("memory free", gc.mem_free(), "largest piece", getattr(gc, "mem_maxfree", lambda: -1)())
            try:
                await self.tick()
            except Exception as e:
                print("data", repr(e)); import sys; sys.print_exception(e)
            gc.collect()
            await self.watchdog()
            await asyncio.sleep_ms(1000)

    # ------------------------------------------------------------ looking after itself
    # These are gifts: nobody should ever have to unplug one to fix it. If the board gets into a state a restart
    # would cure (memory nearly gone, or downloads failing for want of memory, or nothing downloaded for a long
    # time) it restarts itself: about 30 seconds, and it comes back on the same Wi-Fi with every setting kept.
    # Limits so it can never restart over and over: not in its first 10 minutes, not until a new version has
    # proved itself, and (except for memory nearly gone, 30 minutes) not within 2 hours of the last time.
    def uptime(self):
        """Seconds since it started. (Not taken from the clock: that jumps years forward when it is first set.)"""
        t = time.ticks_ms()
        self.up += time.ticks_diff(t, self.up_t)
        self.up_t = t
        return self.up // 1000

    def heal_info(self):
        try:
            with open("heal.txt") as f:
                n, t, why = f.read().split("|")
            return int(n), int(t), why
        except (OSError, ValueError):
            return 0, 0, ""

    def heal_text(self):
        n, t, why = self.heal
        if not n:
            return ""
        when = ""
        if t > 1700000000:
            lt = time.gmtime(t + self.off)
            when = " %s %s %d %s" % (tk_data.DAYS[lt[6]], scr.MONTHS[lt[1] - 1], lt[2], tk_data.clock_text(lt))
        return " Restarted itself %d time%s; last:%s, %s." % (n, "" if n == 1 else "s", when, why)

    async def self_heal(self, why):
        print("restarting itself:", why)
        try:
            with open("heal.txt", "w") as f:
                f.write("%d|%d|%s" % (self.heal[0] + 1, time.time(), why))
        except OSError:
            pass
        save_cfg(self.cfg)
        self.msg = [("ONE MOMENT", GOLD, False), ("RESTARTING", GREY, False)]
        self.msg_until = 0
        await asyncio.sleep(2)
        reset()

    async def watchdog(self):
        now = time.time()
        up = self.uptime()
        self.mem = free = gc.mem_free()             # called straight after a tidy-up, so this is what is really free
        if free >= 40000:
            self.low = 0
            self.low_t = up
        else:
            self.low += 1
        if up < 600 or not self.confirmed:
            return
        last = self.heal[1]
        since = now - last if (last and now > last) else 1 << 30
        if self.low >= 5 and up - self.low_t > 180 and since > 1800:
            await self.self_heal("memory nearly full")
        elif since > 7200:
            if tk_net.oom >= 6:
                await self.self_heal("no room left for downloads")
            elif self.nws_oom >= 4:
                await self.self_heal("no room for the weather-warning check")
            elif tk_net.last_ok and now - tk_net.last_ok > 2700:
                await self.self_heal("nothing downloaded for 45 minutes")

    def _due(self, key, now):
        return now >= self.due.get(key, 0)

    async def tick(self):
        c = self.cfg
        now = time.time()
        if self.dirty and now >= self.dirty:
            self.dirty = 0
            save_cfg(c)
        # a new version that has run for two minutes is a keeper: drop the old files kept in case it failed
        if not self.confirmed and self.uptime() > 120:
            self.confirmed = True
            import tk_boot
            tk_boot.confirm()
            for n in ("f9.fnt", "f14.fnt", "b10.fnt", "b11.fnt", "b12.fnt"):     # letter files older versions used
                try:
                    os.remove(n)
                except OSError:
                    pass
        # updates: overnight (3 to 5 AM) once a day if switched on, or when asked on the phone page.  The check
        # itself runs right after a restart (see update_at_start), when nearly all the memory is free.
        t = scr.local(self)
        if self.confirmed and (self.upd_now or (c["auto_update"] and 3 <= t[3] < 5 and self.upd_day != t[0:3]
                                                and self.uptime() > 600)):
            asked = self.upd_now
            self.upd_now = False
            self.upd_day = t[0:3]
            with open("upd_check", "w") as f:
                f.write("ask" if asked else "auto")
            save_cfg(c)
            self.msg = [("CHECKING", GOLD, False), ("FOR AN UPDATE", GREY, False)]
            self.msg_until = 0
            await asyncio.sleep(2)
            reset()
        # team pictures take turns with everything else, so a busy night of scores cannot hold them up
        self.turn = not getattr(self, "turn", False)
        if self.turn and c["logos"] and self._due("logo", now):
            self.due["logo"] = now + 2
            if await self.fetch_one_logo():
                return
        for i, p in enumerate(c["places"]):                    # up to 3 weather towns
            if p[2] is None and self._due("loc" + p[0], now):
                loc = await tk_data.locate(p[0])
                if loc and p in c["places"]:
                    p[1], p[2], p[3] = loc["title"], loc["lat"], loc["lon"]
                    self.sync_first()
                    self.dirty = now
                else:
                    self.due["loc" + p[0]] = now + 120
                return
            if p[2] is not None and self._due("wx" + p[0], now):
                wx = await tk_data.fetch_weather(p[2], p[3])
                self.due["wx" + p[0]] = now + (900 if wx else 90)
                if wx and p in c["places"]:
                    self.wxs[p[0]] = wx
                    if i == 0:
                        self.wx = wx
                        self.off = wx["off"]
                        if c["bot"] == "weather":
                            scr.build_strip(self.g, self)
                        if c["off"] != wx["off"]:
                            c["off"] = wx["off"]
                            self.dirty = now
                return
        if self._due("clock", now):
            self.due["clock"] = now + 86400
            tk_net.set_clock()
        if self.confirmed and self._due("fs", now):            # how much storage is free: for the Status line
            self.due["fs"] = now + 3600
            self.fs_free(True)
        # each of "my" teams has its own small page (works for any team, ranked or not)
        for t in c["teams"]:
            key = t[0] + t[1]
            if not self._due(key, now):
                continue
            on_board = False
            for gm in self.boards.get(t[0]) or ():
                if gm.side(t[1]) is not None:
                    on_board = True
            r = await tk_data.fetch_team(t[0], t[1])
            gap = 90
            if r:
                gm = r[0]
                me = r[1]
                if me.get("mrec") or me.get("mstand"):
                    self.tstats[key] = (me.get("mrec", ""), me.get("mstand", ""))
                self.later("t", key, gm)
                gap = 600
                if gm is not None and not on_board:
                    if gm.state == "in":
                        gap = 20
                    elif gm.state == "pre" and -600 < gm.when - now < 7200:
                        gap = 60
            self.due[key] = now + gap
            return
        # each team's last finished game, read from its season schedule now and then
        for t in c["teams"]:
            key = "L" + t[0] + t[1]
            if not self._due(key, now):
                continue
            gm = await tk_data.fetch_last(t[0], t[1])
            if gm:
                me = gm.side(t[1])
                if me is not None and not me.color:
                    me.color, me.alt = t[4], t[5]
                old = self.last.get(t[0] + t[1])
                if not old or old.when <= gm.when:
                    self.last[t[0] + t[1]] = gm
            self.due[key] = now + (300 if gm is None else 6 * 3600)
            gc.collect()
            return
        # football is played once a week: keep the last game day's finals (Sunday for the NFL, Saturday for college)
        # to show when nothing is on.  Read every 6 hours.  (Basketball plays most nights: last night is enough.)
        for lg, wd in (("NFL", 6), ("CFB", 5)):
            if lg in c["leagues"] and self._due("p" + lg, now):
                t = scr.local(self)
                back = (t[6] - wd) % 7 or 7                 # the last such day before today
                d = time.gmtime(time.time() + self.off - back * 86400)
                games = await tk_data.fetch_board(lg, [x[1] for x in c["teams"] if x[0] == lg],
                                                  "%04d%02d%02d" % (d[0], d[1], d[2]))
                if games is not None:
                    self.past[lg] = games
                self.due["p" + lg] = now + (6 * 3600 if games is not None else 1800)
                gc.collect()
                return
        # then one league's full score page per pass
        wanted = [lg for lg in tk_data.LEAGUE_ORDER if lg in c["leagues"] or any(t[0] == lg for t in c["teams"])]
        best = None
        for lg in wanted:
            d = self.due.get("b" + lg, 0)
            if now >= d and (best is None or d < self.due.get("b" + best, 0)):
                best = lg
        if best:
            games = await tk_data.fetch_board(best, [t[1] for t in c["teams"] if t[0] == best])
            gap = 60
            if games is not None:
                self.fails = 0
                self.later("b", best, games)
                live = any(gm.state == "in" for gm in games)
                soon = any(gm.state == "pre" and -600 < gm.when - now < 3 * 3600 for gm in games)
                gap = 30 if live else 120 if soon else 600 if games else 1800
            else:
                self.fails += 1
                if self.fails >= 3:             # maybe the secure connection is the problem: try the other way
                    tk_data.TLS = not tk_data.TLS
                    self.fails = 0
            self.due["b" + best] = now + gap
            return
        # weather service warnings for the first town (US only; elsewhere the service just says no)
        p0 = c["places"][0] if c["places"] else None
        if c["wxwarn"] and p0 and p0[2] is not None and self._due("nws", now):
            w = await tk_data.fetch_warnings(p0[2], p0[3])
            self.due["nws"] = now + (600 if w is not None else 900)
            if w is None and tk_net.errors and tk_net.errors[-1].startswith("weather") and "(12" in tk_net.errors[-1]:
                self.nws_oom += 1               # no room for the secure connection this service needs
            else:
                self.nws_oom = 0
            if w is not None:
                for x in w:
                    if x not in self.warn_seen:             # a new warning: straight onto the screen
                        self.warn_seen.add(x)
                        self.alerts.append(("WARN", x[0], x[1], None))
                if w != self.warns:
                    self.warns = w
                    self.replan_if_idle()
                if not w:
                    self.warn_seen = set()
            return
        # nothing else was due this pass: use it for a team picture still to get
        if c["logos"] and self._due("logo", now):
            await self.fetch_one_logo()

    async def update_at_start(self):
        """Look for a new version now, straight after joining Wi-Fi: GitHub only answers on a secure connection,
        which needs one big piece of memory, and this is the moment nearly all of it is free.  Only runs when
        asked for by the file upd_check, left just before the restart (phone page, or the overnight check)."""
        try:
            with open("upd_check") as f:
                why = f.read()
            os.remove("upd_check")
        except OSError:
            return
        self.upd_day = scr.local(self)[0:3]
        self.msg = [("CHECKING", GOLD, False), ("FOR AN UPDATE", GREY, False)]
        self.msg_until = 0
        import tk_update
        try:
            note = await tk_update.check(self, VERSION)
        except Exception as e:
            note = "check failed: " + repr(e)[:40]
        self.upd_state = "%s (checked %s)" % (note, tk_data.clock_text(scr.local(self)))
        print("update:", self.upd_state)
        if why == "ask":
            self.msg = [("UP TO DATE", GOLD, False), ("VERSION " + VERSION, GREY, False)] if note == "up to date" \
                else [("NO UPDATE", RED, False), (note.split(" (")[0][:22].upper(), GREY, False)]
            self.msg_until = time.ticks_add(time.ticks_ms(), 6000)
        else:
            self.msg = None
        gc.collect()

    def logos_have(self):
        """The logos saved on the board, as a list in memory: looking each one up on the board's storage takes
        a few thousandths of a second, and doing that for every game, every pass, made the bottom line stutter."""
        h = getattr(self, "_have", None)
        if h is None:
            try:
                h = set("logos/" + n for n in os.listdir("logos") if n.endswith(".lg"))
            except OSError:
                h = set()
            self._have = h
        return h

    def have_logo(self, path):
        return path in self.logos_have()

    def logo_count(self):
        return len(self.logos_have())

    # The board's storage is 2 MB and a saved logo takes 8 KB of it.  Until 2.16 every logo ever fetched stayed for good:
    # after some weeks of six leagues (college basketball above all) the storage would have filled, and a full board can
    # neither save its settings nor take an update (the new files are downloaded next to the old ones first: about
    # 260 KB).  So room is kept: when it gets short, logos nobody needs today are cleared away before another is fetched.
    FS_LOW = 420            # KB: with less than this free, tidy up before fetching another logo
    FS_ROOM = 520           # KB: tidy up until this much is free
    FS_MANY = 170           # and never more saved logos than this, whatever the board says is free (belt and braces:
                            # 170 of them are 1.4 MB, which still leaves an update its room on a 2 MB board)

    def fs_free(self, fresh=False):
        """Storage free on the board in KB, or None if it cannot be told.  Measuring means the board reads through its
        whole storage, so the answer is kept for 10 minutes unless a fresh one is asked for."""
        now = time.time()
        if fresh or self.fs_kb is None or not 0 <= now - self.fs_t < 600:
            try:
                st = os.statvfs("/")
                kb = st[0] * st[3] // 1024
                self.fs_kb = kb if st[0] > 0 and st[2] > 0 else None
            except Exception:
                self.fs_kb = None
            self.fs_t = now
        return self.fs_kb

    def tidy_logos(self, want=None):
        """Clear saved logos away until `want` KB are free (FS_ROOM if not given): first the ones in the other logo size,
        then those of teams in none of the games held now.  Logos of today's games are never touched.  Returns how many
        went.  If the free room cannot be told, the count is kept under 120 logos instead; and past FS_MANY logos, 20 go
        whatever the room."""
        want = want or self.FS_ROOM
        free = self.fs_free(True)
        have = self.logos_have()
        if free is None:
            over = len(have) - 120
            if over <= 0:
                return 0
            free = want - over * 8                        # as if every logo over 120 were 8 KB too many
        elif len(have) > self.FS_MANY:
            free = min(free, want - (len(have) - self.FS_MANY + 20) * 8)
        if free >= want:
            return 0
        tail = "_%d.lg" % scr.LOGO
        need = set()
        for gm in self.logo_order():
            need.add(scr.logo_path(gm.lg, gm.a))
            need.add(scr.logo_path(gm.lg, gm.h))
        gone = 0
        for other in (True, False):
            for p in [p for p in have if p not in need and p.endswith(tail) != other]:
                if free >= want:
                    break
                try:
                    os.remove(p)
                except OSError:
                    pass
                have.discard(p)
                self.g.lgs.pop(p, None)
                self.g.no_logo.pop(p, None)
                self.logo_tried.discard(p)
                self.logo_tried.discard(p + "+")
                free += 8
                gone += 1
        if gone:
            print("storage: cleared", gone, "logos not needed today")
            self.fs_free(True)
        return gone

    def new_logo_style(self):
        """Logos saved by an older version were drawn a different way (soft edges, then hard edges with lifted colours): clear them
        out once, so they are fetched again and redrawn the new way."""
        try:
            os.stat("logos/v5")
            return
        except OSError:
            pass
        try:
            for n in os.listdir("logos"):
                os.remove("logos/" + n)
            self._have = None
            with open("logos/v5", "w") as f:
                f.write("1")
        except OSError:
            pass

    # ------------------------------------------------------------ TV delay
    # Fresh scores wait here until they are as old as the TV delay, so the ticker never shows a score
    # (or flashes TOUCHDOWN) before the TV does. With no delay they go straight through.
    def later(self, kind, key, data):
        self.pend.append((time.ticks_ms(), kind, key, data))
        if len(self.pend) > 10:                 # never hold more than 10 pages (memory): show the oldest now
            self.release(True)
        self.release()

    def release(self, one=False):
        hold = self.cfg["delay"] * 1000
        done = False
        while self.pend and (one or time.ticks_diff(time.ticks_ms(), self.pend[0][0]) >= hold):
            t, kind, key, data = self.pend.pop(0)
            if kind == "b":
                self.boards[key] = data
            else:
                self.team_games[key] = data
            done = True
            if one:
                break
        if done:
            self.gen += 1
            self.check_alerts()
            scr.build_strip(self.g, self)
            self.replan_if_idle()

    async def releaser(self):
        while True:
            await asyncio.sleep_ms(500)
            try:
                self.release()
            except Exception as e:
                print("release", repr(e))

    def replan_if_idle(self):
        # when the screen was only showing the clock for lack of anything else, move on right away
        if not self.plan:
            self.replan = True

    async def fetch_one_logo(self):
        """Team pictures come from ESPN the first time a team shows up, then stay on the board.
        True if it went to ESPN for one (so the caller knows this turn is used up)."""
        for gm in self.logo_order():
            for s in (gm.a, gm.h):
                path = scr.logo_path(gm.lg, s)
                mark = path + ("+" if s.logo else "")       # tried again once ESPN's page names the picture itself
                if mark in self.logo_tried or self.have_logo(path):
                    continue
                if self.confirmed and len(self.logos_have()) >= 40:
                    # (not with only a few logos saved: nothing worth clearing.  Not in a new version's first two minutes:
                    # the old version's files are still kept then, in case it will not start, and they go by themselves)
                    free = self.fs_free()
                    if free is None or free < self.FS_LOW or len(self.logos_have()) > self.FS_MANY:
                        self.tidy_logos()
                        free = self.fs_free()
                        if free is not None and free < self.FS_LOW - 100:
                            # still short with only today's logos left: no more for now (a badge stands in), so the next
                            # update always has room.  Looked at again in 10 minutes
                            self.due["logo"] = time.time() + 600
                            return False
                self.logo_tried.add(mark)
                d, key = scr.logo_key(gm.lg, s)
                tries = ["%s/500-dark/%s.png" % (d, key)]
                if d != "ncaa":                       # ESPN has scoreboard logos for the pro leagues only
                    tries.insert(0, "%s/500/scoreboard/%s.png" % (d, key))
                if s.logo:
                    tries.append(s.logo)
                tries.append("%s/500/%s.png" % (d, key))
                net_fail = False
                print("logo: getting", path)
                for src in tries:
                    with open("logo.part", "wb") as f:
                        st = await tk_net.get("a.espncdn.com", "/combiner/i?img=/i/teamlogos/%s&h=%d&w=%d" % (src, 2 * scr.LOGO, 2 * scr.LOGO),
                                              f.write, tk_data.TLS, timeout=20)
                    if st == -1:
                        net_fail = True             # never reached ESPN (busy memory or Wi-Fi), not "no such picture"
                        break
                    ok = False
                    if st == 200:
                        with open("logo.part", "rb") as f:
                            ok = f.read(8) == b"\x89PNG\r\n\x1a\n"
                    if ok:
                        try:
                            done = await tk_logo.png_to_lg("logo.part", path, scr.LOGO)   # redraw it for the panel once, keep that
                        except MemoryError:
                            # memory too broken up right now: leave the download and try again in a minute
                            self.logo_tried.discard(mark)
                            self.due["logo"] = time.time() + 60
                            gc.collect()
                            return True
                        except Exception as e:                            # a picture it cannot read: next source
                            print("logo: could not read", src, repr(e))
                            done = False
                        if done:
                            self.g.no_logo.pop(path, None)
                            self.logos_have().add(path)
                            if self.fs_kb is not None:
                                self.fs_kb = max(0, self.fs_kb - 8)   # (kept in step between measurements)
                            os.remove("logo.part")
                            return True
                try:
                    os.remove("logo.part")
                except OSError:
                    pass
                if net_fail:
                    # a download that never got through is not the team's fault: try it again in 2 minutes, up to 6 times
                    n = self.logo_fails.get(path, 0) + 1
                    self.logo_fails[path] = n
                    if n < 6:
                        self.logo_tried.discard(mark)
                        self.due["logo"] = time.time() + 120
                print("logo: none for", path, "(could not reach ESPN)" if net_fail else "(ESPN has no picture)")
                return True
        return False

    async def run(self):
        asyncio.create_task(self.render())
        asyncio.create_task(self.releaser())
        try:
            await self.data()
        except Exception as e:
            print("stopped", repr(e))
            self.msg = [("RESTARTING", GOLD, False), (repr(e)[:24], GREY, False)]
            await asyncio.sleep(8)
            reset()


if __name__ == "__main__":
    asyncio.run(App().run())
