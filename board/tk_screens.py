# Ticker Mini - what each screen looks like.  Every function draws one full picture.
import time
import tk_data
from tk_gfx import W, H, WHITE, GREY, DIM, RED, GREEN, GOLD, BLUE, ICE

MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def local(app):
    return time.gmtime(time.time() + app.off)


def logo_key(lg, s):
    d = tk_data.LOGO_DIR[lg]
    return d, (s.id if d == "ncaa" else s.abbr.lower())


def logo_path(lg, s):
    return "logos/%s_%s_32.lg" % logo_key(lg, s)


# ---------------------------------------------------------------- sports
LX = 34                 # the middle column, between the two logos
RX = W - 34


def countdown(app, when, now):
    """'TONIGHT', 'TOMORROW', 'IN 3 DAYS' for a game more than 3 hours off; '' otherwise."""
    if not when or when - now < 3 * 3600:
        return ""
    t = time.gmtime(when + app.off)
    n = time.gmtime(now + app.off)
    days = (time.mktime((t[0], t[1], t[2], 12, 0, 0, 0, 0)) - time.mktime((n[0], n[1], n[2], 12, 0, 0, 0, 0))) // 86400
    if days <= 0:
        return "TONIGHT" if t[3] >= 17 else "TODAY"
    return "TOMORROW" if days == 1 else "IN %d DAYS" % days


def fit(g, txt, room):
    while txt and g.width(txt) > room:
        txt = txt[:-1]
    return txt


def _side(g, app, game, s, x0, lose, full):
    """One team: its logo (32 x 32) with its name under it."""
    col = tk_data.team_rgb(s.color, s.alt)
    if not (app.cfg["logos"] and g.logo(logo_path(game.lg, s), x0, 9)):
        g.rect(x0 + 4, 13, 24, 24, col)
    g.ctext(s.abbr[:4], 43, GREY if lose else WHITE, 1, False, x0 - 1, x0 + 33)
    if full:
        small = ("#%d " % s.rank if s.rank <= 25 else "") + s.rec
        if small:
            g.ctext(small, 54, col, 1, True, x0 - 3, x0 + 35)


def sports(g, app, game, full=False):
    """One game: both logos big, scores (or the line and channel) in between.
    full = there is no bottom line, so the records fit under the names."""
    g.clear()
    g.text(game.lg, 2, 0, GOLD)
    now = time.time()
    if game.state == "in":
        txt = game.detail.upper().replace(" - ", " ")
        g.rtext(txt, W - 2, 0, GREEN)
        if (time.ticks_ms() // 600) & 1:
            g.rect(W - 8 - g.width(txt), 2, 3, 3, RED)
    elif game.state == "post":
        txt = game.detail.upper() or "FINAL"
        if game.when and now - game.when > 20 * 3600:       # an older result: say which day it was
            txt = "FINAL " + tk_data.DAYS[time.gmtime(game.when + app.off)[6]]
        g.rtext(txt, W - 2, 0, GREY)
    else:
        txt = tk_data.when_text(game.when, app.off, now) or game.detail.upper()
        cd = countdown(app, game.when, now)
        if cd and (time.ticks_ms() // 2500) & 1:          # takes turns with the start time
            txt = cd
        g.rtext(txt, W - 2, 0, GOLD)
    a = game.a
    h = game.h
    la = lh = False
    if game.state == "post":
        try:
            la = int(a.score) < int(h.score)
            lh = int(h.score) < int(a.score)
        except ValueError:
            pass
    _side(g, app, game, a, 1, la, full)
    _side(g, app, game, h, W - 33, lh, full)
    if game.state == "pre":
        room = RX - LX
        if game.odds:
            g.ctext(fit(g, game.odds.upper(), room), 12, GOLD, 1, False, LX, RX)
            if game.ou:
                g.ctext("O/U " + game.ou, 22, WHITE, 1, False, LX, RX)
        else:
            g.ctext("AT", 17, GREY, 1, False, LX, RX)
        if game.tv:
            g.ctext(fit(g, game.tv.upper(), room), 33, ICE, 1, False, LX, RX)
        return
    mid = W // 2                       # each score centred in its half of the middle, a dash between them
    g.ctext(a.score, 13, GREY if la else WHITE, 2, False, LX, mid - 2)
    g.ctext(h.score, 13, GREY if lh else WHITE, 2, False, mid + 2, RX)
    g.rect(mid - 2, 20, 4, 2, GREY)
    if game.state == "in":
        if game.poss:
            for s, x in ((a, (LX + mid - 2) // 2), (h, (mid + 2 + RX) // 2)):
                if game.poss == s.id:
                    g.circle(x, 31, 1, GOLD)
        if game.down:
            g.ctext(game.down.upper(), 35, RED if game.rz else GOLD, 1, True, LX, RX)
        if game.spot:
            g.ctext(game.spot.upper(), 42, GREY, 1, True, LX, RX)


def game(g, app, gm, elapsed):
    """One live game on the whole screen: score, down and distance, and the last play."""
    g.clear()
    g.text(gm.lg, 2, 0, GOLD)
    txt = gm.detail.upper().replace(" - ", " ") if gm.state != "post" else (gm.detail.upper() or "FINAL")
    g.rtext(txt, W - 2, 0, GREEN if gm.state == "in" else GREY)
    half = W // 2
    for s, x0 in ((gm.a, 0), (gm.h, half)):
        col = tk_data.team_rgb(s.color, s.alt)
        g.rect(x0 + 2, 10, 3, 14, col)
        g.text(s.abbr[:4], x0 + 7, 10, WHITE)
        sc = s.score if gm.state != "pre" else ""
        g.rtext(sc, x0 + half - 3, 10, WHITE, 2)
        if gm.poss and gm.poss == s.id:                    # who has the ball
            g.circle(x0 + 10, 21, 1, GOLD)
    y = 27
    if gm.down or gm.spot:
        line = gm.down.upper() + ("  " + gm.spot.upper() if gm.spot else "")
        g.ctext(line, y, RED if gm.rz else GOLD)
        y += 10
    g.rect(0, y - 2, W, 1, (40, 40, 40))
    lines = g.lines((gm.play or "").upper(), 124)
    room = (H - y) // 9
    if lines:
        pages = (len(lines) + room - 1) // room
        p = (elapsed // 3500) % pages if pages > 1 else 0   # a long play turns its page every 3.5 s
        for ln in lines[p * room:(p + 1) * room]:
            g.text(ln, 2, y, WHITE)
            y += 9


def bottom(g, app):
    """The bottom line: other scores, the weather or the clock, whichever was picked on the phone page."""
    g.rect(0, 53, W, 11, (0, 0, 0))
    g.rect(0, 53, W, 1, getattr(app, "accent", None) or (40, 40, 40))       # in my team's colour on game days
    segs = app.segs
    if app.cfg["bot"] == "clock" or not segs:
        t = local(app)
        g.ctext("%s %s %d  %s" % (tk_data.DAYS[t[6]], MONTHS[t[1] - 1], t[2], tk_data.clock_text(t)), 56, GREY)
        return
    total = app.seg_w
    x = W - (app.scroll % (total + W))
    for txt, w, c in segs:
        if x + w > 0 and x < W:
            g.text(txt, x, 56, c)
        x += w
        if x >= W:
            break


def build_strip(g, app):
    """Work out the bottom line once, whenever new scores or weather arrive."""
    segs = []
    total = 0
    now = time.time()
    what = app.cfg["bot"]
    if what == "weather" and app.wx:
        wx = app.wx
        d = wx["days"]
        parts = [(app.cfg.get("town", "").upper(), GOLD), ("NOW %d  FEELS %d" % (wx["temp"], wx["feels"]), WHITE),
                 (tk_data.WX.get(wx["code"], ""), WHITE)]
        if d:
            parts.append(("HI %d LO %d" % (d[0][2], d[0][3]), GREY))
        if wx.get("snow"):
            parts.append(("SNOW NOW" if wx["snow"] == "NOW" else "SNOW AROUND " + wx["snow"], ICE))
        if len(wx.get("sun") or ()) == 2 and wx["sun"][1]:
            parts.append(("SUNSET " + wx["sun"][1], GOLD))
        for x in d[1:5]:
            parts.append(("%s %d/%d" % (x[0], x[2], x[3]), GREY))
        for txt, c in parts:
            if txt:
                w = g.width(txt) + 12
                segs.append((txt, w, c))
                total += w
    mine = [(t[0], t[1]) for t in app.cfg["teams"]]
    for lg in tk_data.LEAGUE_ORDER if what == "scores" else ():
        games = app.boards.get(lg) if lg in app.cfg["leagues"] else None
        if not games:
            continue
        first = True
        for gm in games:
            if (lg, gm.a.id) in mine or (lg, gm.h.id) in mine:
                continue                 # my teams' games live on top; do not repeat them down here
            if gm.state == "pre":
                if gm.when and not (-3600 < gm.when - now < 86400):
                    continue
                txt = "%s @ %s %s" % (gm.a.abbr, gm.h.abbr, tk_data.when_text(gm.when, app.off, now))
                c = GREY
            else:
                tail = "F" if gm.state == "post" else gm.detail.upper().replace(" - ", " ")
                txt = "%s %s  %s %s  %s" % (gm.a.abbr, gm.a.score, gm.h.abbr, gm.h.score, tail)
                c = WHITE if gm.state == "in" else GREY
            if first:
                w = g.width(lg) + 6
                segs.append((lg, w, GOLD))
                total += w
                first = False
            w = g.width(txt) + 12
            segs.append((txt, w, c))
            total += w
            if len(segs) > 60:
                break
    app.segs = segs
    app.seg_w = total


# ---------------------------------------------------------------- clock (shown when there is nothing else)
def clock(g, app, note="", compact=False):
    """compact = the bottom line is showing, so stay above it."""
    g.clear()
    t = local(app)
    g.ctext(tk_data.clock_text(t), 4 if compact else 12, WHITE, 3)
    g.ctext("%s %s %d" % (tk_data.DAYS[t[6]], MONTHS[t[1] - 1], t[2]), 31 if compact else 42, GOLD)
    if note:
        g.ctext(note, 42 if compact else 55, GREY)


# ---------------------------------------------------------------- weather
def _cloud(g, x, y, c):
    g.circle(x + 6, y + 6, 4, c)
    g.circle(x + 12, y + 4, 5, c)
    g.circle(x + 17, y + 7, 3, c)
    g.rect(x + 4, y + 6, 15, 5, c)


def icon(g, kind, x, y, tick=0):
    if kind == "sun" or kind == "part":
        sx, sy = (x + 11, y + 11) if kind == "sun" else (x + 7, y + 7)
        r = 6 if kind == "sun" else 4
        g.circle(sx, sy, r, GOLD)
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            g.line(sx + dx * (r + 2), sy + dy * (r + 2), sx + dx * (r + 4), sy + dy * (r + 4), GOLD)
        for dx, dy in ((1, -1), (1, 1), (-1, 1), (-1, -1)):
            g.rect(sx + dx * (r + 1), sy + dy * (r + 1), 1, 1, GOLD)
            g.rect(sx + dx * (r + 2), sy + dy * (r + 2), 1, 1, GOLD)
    if kind == "part":
        _cloud(g, x + 1, y + 8, (210, 210, 210))
    elif kind != "sun":
        _cloud(g, x, y + 2, (210, 210, 210) if kind == "cloud" else GREY)
        if kind == "rain":
            for i in range(3):
                g.line(x + 6 + i * 5, y + 15, x + 4 + i * 5, y + 20, BLUE)
        elif kind == "snow":
            for i in range(3):
                g.rect(x + 5 + i * 5, y + 15 + (i & 1) * 2, 2, 2, WHITE)
                g.rect(x + 3 + i * 5, y + 19 - (i & 1) * 2, 1, 1, ICE)
        elif kind == "storm":
            g.line(x + 12, y + 13, x + 8, y + 18, GOLD)
            g.line(x + 8, y + 18, x + 13, y + 18, GOLD)
            g.line(x + 13, y + 18, x + 9, y + 23, GOLD)


def weather(g, app, compact=False, wx=0, town=None):
    """compact = the bottom line is showing: the four-day row gives way to the next two days on one line.
    wx and town: one of the other weather towns (the first town's weather is app.wx)."""
    g.clear()
    if wx == 0:
        wx = app.wx
    now = tk_data.clock_text(local(app))
    g.rtext(now, W - 2, 0, GREY)
    town = (app.cfg.get("town", "") if town is None else town).upper()
    room = W - 10 - g.width(now)
    while town and g.width(town) > room:
        town = town[:-1]
    g.text(town, 2, 0, GOLD)
    if not wx:
        g.ctext("GETTING WEATHER" if app.cfg.get("place") else "SET YOUR TOWN", 24, GREY)
        if not app.cfg.get("place"):
            g.ctext("ON THE PHONE PAGE", 35, GREY)
        return
    kind = tk_data.wx_kind(wx["code"])
    icon(g, kind, 3, 11)
    temp = str(wx["temp"])
    tc = ICE if wx["temp"] <= 32 else WHITE if wx["temp"] < 85 else (255, 170, 60)
    g.text(temp, 31, 10, tc, 3)
    dx = 31 + g.width(temp, 3) + 3
    g.circle(dx + 2, 12, 2, tc)
    g.circle(dx + 2, 12, 1, (0, 0, 0))
    days = wx["days"]
    if days:
        g.rtext("HI %d" % days[0][2], W - 2, 9, (255, 170, 60))
        g.rtext("LO %d" % days[0][3], W - 2, 18, BLUE)
    g.rtext("FEELS %d" % wx["feels"], W - 2, 27, GREY)
    lines = [(tk_data.WX.get(wx["code"], ""), WHITE)]
    if wx.get("snow"):
        lines.append(("SNOW NOW" if wx["snow"] == "NOW" else "SNOW AROUND " + wx["snow"], ICE))
    sun = wx.get("sun") or ()
    if len(sun) == 2 and sun[0]:
        t = local(app)
        after = t[3] * 60 + t[4] > _mins(sun[0])         # sunset once the sun is up, sunrise before that
        lines.append(("SUNSET " + sun[1], GOLD) if after else ("SUNRISE " + sun[0], GOLD))
    ln = lines[(time.ticks_ms() // 3000) % len(lines)]
    g.text(ln[0], 3, 36, ln[1])
    if compact:
        g.ctext("   ".join("%s %d/%d" % (d[0], d[2], d[3]) for d in days[1:3]), 45, GREY)
        return
    g.rect(0, 45, W, 1, (40, 40, 40))
    n = min(4, len(days) - 1)
    for i in range(n):
        d = days[i + 1]
        k = tk_data.wx_kind(d[1])
        c = GOLD if k in ("sun", "part") else BLUE if k == "rain" else ICE if k == "snow" else GREY
        x0 = i * 32
        g.ctext(d[0], 47, c, 1, False, x0, x0 + 32)
        g.ctext("%d/%d" % (d[2], d[3]), 56, WHITE, 1, False, x0, x0 + 32)


def _mins(hm):
    """'7:58 AM' -> minutes after midnight."""
    try:
        h, rest = hm.split(":")
        m = int(rest[:2])
        h = int(h) % 12 + (12 if hm.endswith("PM") else 0)
        return h * 60 + m
    except ValueError:
        return 0


# ---------------------------------------------------------------- trivia
QFONTS = ("f14", "b12", "b11", "b10")    # biggest first: a question gets the biggest one it fits in


def qfit(g, text, room):
    """(font, lines, line height) for the biggest trivia font the text fits in, within room dots of height.
    Font None = even the smallest is too small: the plain font, 9 dots a line."""
    for k in QFONTS:
        f = g.font(k)
        if f is None:
            break
        ls = f.lines(text, 124)
        if len(ls) * f.h - 1 <= room:
            return k, ls, f.h
    return None, g.lines(text, 124), 9


def trivia_fits(g, q):
    """Does this question leave room for the bottom line?"""
    return qfit(g, q[1], 41)[0] is not None


def trivia(g, app, q, elapsed, ask_ms, show_answer, compact=False):
    """Trivia in the bar ticker's font (DejaVu Sans Bold): big for short questions, smaller crisp sizes for long ones."""
    g.clear()
    if not show_answer:
        g.ftext(q[0][:24], 2, 0, BLUE)
        k, ls, p = qfit(g, q[1], 41 if compact else 52)
        y = 11
        for ln in ls[:6]:
            if k:
                g.ftext(ln, 2, y, WHITE, k)
            else:
                g.text(ln, 2, y, WHITE)
            y += p
        left = max(0, ask_ms - elapsed)
        g.rect(0, 52 if compact else 63, W * left // ask_ms, 1, getattr(app, "accent", None) or GOLD)
    else:
        g.ftext("ANSWER", 2, 0, GREY)                     # like the bar ticker: "ANSWER" where the category was
        room = 41 if compact else 52
        k, ls, p = qfit(g, q[2], room)
        y = 11 + (room - len(ls) * p) // 2
        for ln in ls[:6]:
            if k:
                g.fctext(ln, y, GREEN, k)
            else:
                g.ctext(ln, y, GREEN)
            y += p


# ---------------------------------------------------------------- this day in Detroit sports history
def history(g, app, h):
    """h = (year, what happened)"""
    g.clear()
    g.ftext("ON THIS DAY", 2, 0, BLUE)
    g.rtext(h[0], W - 2, 1, GOLD)
    k, ls, p = qfit(g, h[1], 52)
    y = 11 + (52 - len(ls) * p) // 2
    for ln in ls[:6]:
        if k:
            g.ftext(ln, 2, y, WHITE, k)
        else:
            g.text(ln, 2, y, WHITE)
        y += p


# ---------------------------------------------------------------- a message from whoever set it up
def note(g, app, text):
    g.clear()
    k, ls, p = qfit(g, text, 60)
    y = 2 + (60 - len(ls) * p) // 2
    for ln in ls[:7]:
        if k:
            g.fctext(ln, y, GOLD, k)
        else:
            g.ctext(ln, y, GOLD)
        y += p


# ---------------------------------------------------------------- my teams: records and standings
def teams(g, app):
    g.clear()
    g.ftext("MY TEAMS", 2, 0, GOLD)
    names = [t[3] for t in app.cfg["teams"]]
    rows = []
    for t in app.cfg["teams"]:
        st = app.tstats.get(t[0] + t[1])
        if not st:
            continue
        nm = (t[3] if len(t[3]) <= 8 else t[2]).upper()    # "Michigan St" is too long: MSU
        if names.count(t[3]) > 1:                    # Michigan St twice: football and basketball
            nm += " " + {"CFB": "FB", "CBB": "BB"}.get(t[0], t[0])
        rows.append((nm[:11], st, tk_data.team_rgb(t[4], t[5])))
    if not rows:
        return
    xr = 4 + max(g.width(r[0], 1, True) for r in rows) + 4      # records line up after the longest name
    xs = xr + max(g.width(r[1][0], 1, True) for r in rows) + 4  # and standings after the longest record
    y = 11
    for nm, st, col in rows[:6]:
        g.rect(0, y, 2, 7, col)
        g.text(nm, 4, y, col, 1, True)
        g.text(st[0], xr, y, WHITE, 1, True)
        g.text(fit_small(g, short_stand(st[1]), W - xs), xs, y, GREY, 1, True)
        y += 9


def short_stand(s):
    """'1st in NFC North' -> '1ST NFC N', '1st in Central Division' -> '1ST CENTRAL'."""
    s = s.upper().replace(" IN ", " ").replace(" DIVISION", "").replace(" CONFERENCE", "").replace("BIG TEN", "BIG 10")
    for a, b in (("NORTH", "N"), ("SOUTH", "S"), ("EAST", "E"), ("WEST", "W"), ("CENTRAL", "CEN")):
        if s.endswith(" " + a) and len(s) > 10:
            s = s[:-len(a)] + b
    return s


def fit_small(g, txt, room):
    while txt and g.width(txt, 1, True) > room:
        txt = txt[:-1]
    return txt


# ---------------------------------------------------------------- weather service warning
def warn(g, app, w, elapsed):
    """w = (event, until). Red frame that pulses for the first moments, like a score alert."""
    g.clear()
    on = elapsed > 2000 or (elapsed // 250) & 1 == 0
    if on:
        g.frame(RED, 2)
    g.ctext("WEATHER WARNING", 4, GOLD)
    k, ls, p = qfit(g, w[0], 36)
    y = 15 + (36 - len(ls) * p) // 2
    for ln in ls[:3]:
        if k:
            g.fctext(ln, y, WHITE, k)
        else:
            g.ctext(ln, y, WHITE)
        y += p
    if w[1]:
        g.ctext("UNTIL " + w[1], 53, GREY)


# ---------------------------------------------------------------- score alert
def alert(g, app, al, elapsed):
    """al = (big word, team name, score line, colour)"""
    g.clear()
    on = elapsed > 1500 or (elapsed // 250) & 1 == 0
    col = al[3]
    if on:
        g.frame(col, 2)
        sc = 2 if g.width(al[0], 2) <= 118 else 1
        g.ctext(al[0], 7 if sc == 2 else 11, WHITE, sc)
    sc = 2 if g.width(al[1], 2) <= 118 else 1
    g.ctext(al[1], 27 if sc == 2 else 31, col, sc)
    g.ctext(al[2], 49, WHITE)


# ---------------------------------------------------------------- setup and messages
def message(g, lines):
    """lines = [(text, colour, small)] drawn top to bottom."""
    g.clear()
    y = 3
    for txt, c, small in lines:
        g.ctext(txt, y, c, 1, small)
        y += 9 if small else 11


def setup(g, name, ip, pw="", lost=False):
    """First-time setup, or lost=True when the saved Wi-Fi can't be found (the ticker moved house)."""
    if pw and len(pw) == 8 and pw[:4] == pw[4:]:
        g.clear()                                         # the password is a 4-digit code typed twice
        g.ctext("NO WI-FI FOUND" if lost else "WI-FI SETUP", 2, RED if lost else GOLD)
        g.ctext("PHONE: JOIN THIS WI-FI", 13, GREY)
        g.ctext(name, 23, WHITE)
        g.ctext("CODE " + pw[:4] + " TYPE IT TWICE", 34, GOLD)
        g.ctext("(" + pw + ")", 44, GREY)
        g.ctext(ip, 55, WHITE)
        return
    message(g, [("NO WI-FI FOUND" if lost else "WI-FI SETUP", RED if lost else GOLD, False),
                ("PHONE: JOIN THIS WI-FI", GREY, False), (name, WHITE, False),
                ("PASSWORD " + pw if pw else "THEN OPEN", GREY, False), (ip, WHITE, False)])


def link(g, ip, pin=""):
    """How to reach the control page: the address and PIN, plus a code to scan when the board can draw one."""
    g.clear()
    url = "http://" + ip
    drew = False
    try:
        import qrcode
        code = qrcode.QRCode()
        code.set_text(url)
        n = code.get_size()[0]
        px = 2 if n * 2 <= 58 else 1
        x0 = W - n * px - 4
        y0 = (H - n * px) // 2
        g.rect(x0 - 2, y0 - 2, n * px + 4, n * px + 4, WHITE)
        for yy in range(n):
            for xx in range(n):
                if code.get_module(xx, yy):
                    g.rect(x0 + xx * px, y0 + yy * px, px, px, (0, 0, 0))
        drew = True
    except Exception:
        pass
    if drew:
        g.text("PHONE", 3, 2, GOLD)
        g.text("CONTROL", 3, 11, GOLD)
        g.text("SCAN OR OPEN", 3, 23, GREY)
        cut = ip.find(".", ip.find(".") + 1) + 1
        g.text(ip[:cut], 3, 33, WHITE)
        g.text(ip[cut:], 3, 42, WHITE)
        if pin:
            g.text("PIN " + pin, 3, 54, GOLD)
    else:
        message(g, [("PHONE CONTROL", GOLD, False), ("ON YOUR PHONE OPEN", GREY, False), (ip, WHITE, False),
                    ("PIN " + pin if pin else "(SAME WI-FI AS TICKER)", GOLD if pin else GREY, False)])
