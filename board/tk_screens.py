# Ticker Mini - what each screen looks like.  Every function draws one full picture.
import time
import tk_data
from tk_gfx import W, H, WHITE, GREY, DIM, RED, GREEN, GOLD, BLUE, ICE

MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


# Long channel names, shortened the way TV listings do instead of being cut off mid-word ("NBA LEAGU").
TV_SHORT = {"NBA LEAGUE PASS": ("LEAGUE PASS", "LG PASS", "NBA LP"), "NFL NETWORK": ("NFL NET", "NFLN"),
            "NHL NETWORK": ("NHL NET",), "MLB NETWORK": ("MLB NET",), "BIG TEN NETWORK": ("BTN",),
            "BIG TEN NET": ("BTN",), "ACC NETWORK": ("ACCN",), "SEC NETWORK": ("SECN",),
            "CBS SPORTS NETWORK": ("CBSSN",), "CBS SPORTS NET": ("CBSSN",), "PRIME VIDEO": ("PRIME",),
            "AMAZON PRIME VIDEO": ("PRIME",), "PARAMOUNT+": ("PARA+",), "ESPN UNLIMITED": ("ESPN",),
            "NBC SPORTS": ("NBCSN",), "FS1": ("FS1",), "TRUTV": ("TRUTV",)}


def tv_name(g, tv, room, k="h8"):
    """The channel in the room there is: whole if it fits, else its usual short name, else its first word."""
    t = tv.upper()
    if not t:
        return ""
    if g.fwidth(t, k) <= room:
        return t
    for c in TV_SHORT.get(t, ()):
        if g.fwidth(c, k) <= room:
            return c
    for p, c in (("FANDUEL SN", "FDSN"), ("NBC SPORTS", "NBCS"), ("BALLY SPORTS", "BALLY"), ("MONUMENTAL", "MSN")):
        if t.startswith(p) and g.fwidth(c, k) <= room:
            return c
    w = t.split(" ")
    if len(w) > 1 and w[0] not in ("NBA", "NFL", "NHL", "MLB") and g.fwidth(w[0], k) <= room:
        return w[0]                                            # "NBC SPORTS CHICAGO" -> "NBC"
    return ""                                                  # rather nothing than a word cut in half

def local(app):
    return time.gmtime(time.time() + app.off)


def logo_key(lg, s):
    d = tk_data.LOGO_DIR[lg]
    return d, (s.id if d == "ncaa" else s.abbr.lower())


def logo_path(lg, s):
    return "logos/%s_%s_%d.lg" % (logo_key(lg, s) + (LOGO,))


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


def day_word(when, off, now):
    """For a game still to come: '' if it is today, or the day it is on (SAT)."""
    if not when:
        return ""
    t = time.gmtime(when + off)
    if t[0:3] == time.gmtime(now + off)[0:3]:
        return ""
    return tk_data.DAYS[t[6]]


def fit(g, txt, room):
    while txt and g.width(txt) > room:
        txt = txt[:-1]
    return txt


# A game's state said in fewer letters where it has to fit between two logos, instead of being cut off mid-word.
SHORT = (("HALFTIME", "HALF"), (" HALF", ""), ("INTERMISSION", "INT"), ("SHOOTOUT", "SO"), ("RAIN DELAY", "DELAY"),
         ("DELAYED", "DELAY"), ("SUSPENDED", "SUSP"), ("POSTPONED", "PPD"), ("CANCELED", "CANC"), ("OVERTIME", "OT"),
         ("BOTTOM", "BOT"), ("MIDDLE", "MID"), (" & ", "&"), ("GOAL", "G"), ("INCHES", "IN"))


def tight(g, t, room, k="h8"):
    """The words as they are when they fit; otherwise shorter ones, a step at a time ("2ND HALF" becomes "2ND",
    "1ST & GOAL" becomes "1ST&G"), and cut off only when nothing else is left."""
    for a, b in SHORT:
        if g.fwidth(t, k) <= room:
            return t
        t = t.replace(a, b)
    return g.ffit(t, room, k)


LOGO = 48                  # team logo size, 48 or 40 dots, or 0 for none (setting "logo"; main.py sets this)
                           #   48: the game screens use the whole panel, no bottom line under them
                           #   40: a bit smaller, and the bottom line of other scores stays under the games


def badge(g, s, cx, cy, col, r=22):
    """In place of a logo: a round badge in the team's colour with its letters, like a team sticker."""
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        g.rect(cx - dx, cy + dy, 2 * dx + 1, 1, col)
    light = col[0] * 3 + col[1] * 6 + col[2] > 1400                 # dark letters on a light colour
    t = g.ffit(s.abbr[:4], 2 * r - 6, "h10")
    g.fctext(t, cy - 4, (0, 0, 0) if light else WHITE, "h10", cx - r, cx + r + 1)


def lost(game):
    """(the away team lost, the home team lost): both False until the game is over, and for a tie."""
    if game.state == "post":
        try:
            a, h = int(game.a.score), int(game.h.score)
            return a < h, h < a
        except ValueError:
            pass
    return False, False


def _side(g, app, game, s, x0):
    """One team's logo, from the second line down."""
    if not (app.cfg["logos"] and g.logo(logo_path(game.lg, s), x0, 10)):
        badge(g, s, x0 + LOGO // 2, 10 + LOGO // 2, tk_data.team_rgb(s.color, s.alt),
              LOGO // 2 - 2)                                  # logo still on its way


def sports(g, app, game, full=True):
    """One game on the whole panel: the two logos big (48 dots), and in the column between them the scores
    (or, before it starts, AT, the line, the over/under and the channel).  The top line has the league and the
    time of day; before a game, the day and time it starts instead."""
    g.clear()
    g.ftext(game.lg, 2, 0, GOLD)
    now = time.time()
    a = game.a
    h = game.h
    if game.state == "pre" and game.when:
        day = day_word(game.when, app.off, now)
        g.frtext(((day + " ") if day else "") + tk_data.clock_text(time.gmtime(game.when + app.off)), W - 2, 0, GOLD)
    else:
        g.frtext(tk_data.clock_text(local(app)), W - 2, 0, GREY)
    if LOGO == 40:
        return _sports40(g, app, game, now)
    if LOGO == 0:
        return _sports_text(g, app, game, now)
    MX0, MX1 = 48, W - 48      # the column between the two logos (each logo fully on the panel)
    _side(g, app, game, a, 0)
    _side(g, app, game, h, W - LOGO)
    la, lh = lost(game)
    if la or lh:               # 2.16: once it is over the loser's logo goes dim, so who won shows at a glance
        g.fade(0 if la else W - LOGO, 10, LOGO, LOGO)
    room = MX1 - MX0
    if game.state == "pre":
        rows = [("AT", GREY)]
        if game.odds:
            parts = game.odds.upper().split(" ")
            if len(parts) == 2 and g.fwidth(game.odds, "h8") > room:
                rows += [(parts[0], WHITE), (parts[1], WHITE)]       # "MIN -3.5" on two lines
            else:
                rows.append((game.odds.upper(), WHITE))
        if game.ou:
            rows += [("O/U", GREY), (game.ou, WHITE)]
        if tv_name(g, game.tv, room):
            rows.append((tv_name(g, game.tv, room), ICE))
        if not game.when:
            rows.append((game.detail.upper(), GOLD))
        rows = rows[:6]
        y = 12 + (6 - len(rows)) * 4
        for t, c in rows:
            g.fctext(g.ffit(t, room, "h8"), y, c, "h8", MX0, MX1)
            y += 8
        return
    # the away team's score on top (it is the logo on the left), the home team's under it.  Big logos leave room for
    # the scores only one above the other, and nothing said which was whose (Andrew: "you stack scores and hard to know
    # who won"): each has a small arrow in its team's colour pointing at its team, and sits a little that way
    k = "d18"
    if g.fwidth(a.score, k) > room - 5 or g.fwidth(h.score, k) > room - 5:
        k = "h14"
    ah = 13 if k == "d18" else 10                      # how tall those digits are
    g.fctext(a.score, 11, GREY if la else WHITE, k, MX0 + 5, MX1)
    g.fctext(h.score, 28, GREY if lh else WHITE, k, MX0, MX1 - 5)
    g.arrow(MX0 + 1, 11 + ah // 2 - 3, True, tk_data.team_rgb(a.color, a.alt))
    g.arrow(MX1 - 5, 28 + ah // 2 - 3, False, tk_data.team_rgb(h.color, h.alt))
    if game.state == "in" and game.poss:
        for s, y, cx in ((a, 25, W // 2 + 2), (h, 42, W // 2 - 3)):
            if game.poss == s.id:
                g.rect(cx - 4, y, 9, 1, GOLD)          # a gold bar under the score of the team with the ball
    if game.state == "in":
        d = game.detail.upper().replace(" - ", " ").replace("END OF ", "END ")
        clock, _, per = d.partition(" ")
        if game.down and (time.ticks_ms() // 2500) & 1:     # football: down and distance take turns with the period
            per = game.down.upper()                        # ("2ND&10" when "2ND & 10" is too wide)
            pc = RED if game.rz else GOLD
        else:
            pc = GREEN
        g.fctext(tight(g, clock, room), 46, GREEN, "h8", MX0, MX1)
        g.fctext(tight(g, per, room + 4), 55, pc, "h8", MX0 - 2, MX1 + 2)
        if (time.ticks_ms() // 600) & 1:
            g.rect(MX0 + 1, 47, 3, 3, RED)             # the blinking "live" dot
    else:
        g.fctext("FINAL", 46, GREY, "h8", MX0, MX1)
        if game.when and now - game.when > 20 * 3600:       # an older result: say which day it was
            g.fctext(tk_data.DAYS[time.gmtime(game.when + app.off)[6]], 55, GREY, "h8", MX0, MX1)
        elif game.detail and game.detail.upper() not in ("FINAL", ""):
            g.fctext(tight(g, game.detail.upper().replace("FINAL/", ""), room + 4), 55, GREY, "h8", MX0 - 2, MX1 + 2)


def _sports40(g, app, game, now):
    """The 40-dot layout: logos at the sides, the score across the middle, the bottom line still under it."""
    a = game.a
    h = game.h
    MX0, MX1 = 40, W - 40
    room = MX1 - MX0
    _side(g, app, game, a, 0)
    _side(g, app, game, h, W - 40)
    la, lh = lost(game)
    if la or lh:
        g.fade(0 if la else W - 40, 10, 40, 40)     # the loser's logo goes dim
    if game.state == "pre":
        rows = [("AT", GREY)]
        if game.odds:
            rows.append((game.odds.upper(), WHITE))
        if game.ou:
            rows.append(("O/U " + game.ou, WHITE))
        if tv_name(g, game.tv, room):
            rows.append((tv_name(g, game.tv, room), ICE))
        if not game.when:
            rows.append((game.detail.upper(), GOLD))
        y = 12 + (5 - len(rows)) * 4
        for t, c in rows[:5]:
            g.fctext(g.ffit(t, room, "h8"), y, c, "h8", MX0, MX1)
            y += 8
        return
    mid = W // 2
    k = "d18" if len(a.score) + len(h.score) <= 4 else "h14"     # 102-99 needs the smaller digits
    g.frtext(a.score, mid - 3, 14, GREY if la else WHITE, k)
    g.ftext(h.score, mid + 3, 14, GREY if lh else WHITE, k)
    g.rect(mid - 1, 20, 2, 2, GREY)
    if game.state == "in" and game.poss:
        for s, x0, x1 in ((a, mid - 3 - g.fwidth(a.score, k), mid - 3), (h, mid + 3, mid + 3 + g.fwidth(h.score, k))):
            if game.poss == s.id:
                g.rect(x0, 30, x1 - x0, 1, GOLD)
    if game.state == "in":
        txt = tight(g, game.detail.upper().replace(" - ", " ").replace("END OF ", "END "), room - 6)
        x = mid - (g.fwidth(txt, "h8") + 5) // 2
        g.ftext(txt, x + 5, 34, GREEN, "h8")
        if (time.ticks_ms() // 600) & 1:
            g.rect(x, 35, 3, 3, RED)
        if game.down:
            g.fctext(tight(g, game.down.upper(), room), 43, RED if game.rz else GOLD, "h8", MX0, MX1)
    else:
        g.fctext("FINAL", 34, GREY, "h8", MX0, MX1)
        if game.when and now - game.when > 20 * 3600:
            g.fctext(tk_data.DAYS[time.gmtime(game.when + app.off)[6]], 43, GREY, "h8", MX0, MX1)


def _sports_text(g, app, game, now):
    """No logos: each team's name big in its own colour, its score under it, the bottom line kept."""
    a = game.a
    h = game.h
    half = W // 2
    la, lh = lost(game)
    for s, x0, lose in ((a, 0, la), (h, half, lh)):
        col = tk_data.team_rgb(s.color, s.alt)
        nm = (("#%d " % s.rank) if s.rank <= 25 else "") + s.abbr
        g.fctext(g.ffit(nm, half - 4, "h14"), 11, col, "h14", x0, x0 + half)
        if game.state == "pre":
            if s.rec:
                g.fctext(s.rec, 28, GREY, "h8", x0, x0 + half)
        else:
            g.fctext(s.score, 26, GREY if lose else WHITE, "d24" if len(s.score) <= 2 else "d18", x0, x0 + half)
        if game.state == "in" and game.poss == s.id:
            g.rect(x0 + half // 2 - 6, 44, 13, 1, GOLD)
    if game.state == "pre":
        g.fctext("AT", 28, GREY, "h8")
        line = "  ".join(t for t in (game.odds.upper(), ("O/U " + game.ou) if game.ou else "") if t)
        if line:
            g.fctext(g.ffit(line, W - 4, "h8"), 37, WHITE, "h8")
        if tv_name(g, game.tv, W - 4):
            g.fctext(tv_name(g, game.tv, W - 4), 45, ICE, "h8")
        return
    g.rect(half - 2, 33, 4, 2, GREY)
    if game.state == "in":
        txt = game.detail.upper().replace(" - ", " ")
        if game.down:
            txt += "  " + game.down.upper()
        txt = g.ffit(txt, W - 10, "h8")
        x = half - (g.fwidth(txt, "h8") + 5) // 2
        g.ftext(txt, x + 5, 46, RED if game.rz else GREEN, "h8")
        if (time.ticks_ms() // 600) & 1:
            g.rect(x, 47, 3, 3, RED)
    else:
        txt = "FINAL"
        if game.when and now - game.when > 20 * 3600:
            txt += " " + tk_data.DAYS[time.gmtime(game.when + app.off)[6]]
        g.fctext(txt, 46, GREY, "h8")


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


def mini(g, kind, x, y):
    """A tiny weather picture, 9 dots wide and 8 tall: sun, part sun, cloud, rain, snow or storm."""
    if kind == "sun" or kind == "part":
        sx, sy = (x + 4, y + 4) if kind == "sun" else (x + 2, y + 2)
        g.rect(sx - 1, sy - 2, 3, 5, GOLD)
        g.rect(sx - 2, sy - 1, 5, 3, GOLD)
        if kind == "sun":
            for dx, dy in ((0, -4), (0, 4), (-4, 0), (4, 0)):
                g.rect(sx + dx, sy + dy, 1, 1, GOLD)
            return
    c = (210, 210, 210) if kind in ("part", "cloud") else GREY
    cy = y + (3 if kind == "part" else 2 if kind == "cloud" else 0)
    g.rect(x + 3, cy, 3, 1, c)
    g.rect(x + 2, cy + 1, 6, 1, c)
    g.rect(x + 1, cy + 2, 8, 2, c)
    if kind == "rain":
        for dx in (2, 5, 8):
            g.rect(x + dx, y + 5, 1, 2, BLUE)
    elif kind == "snow":
        for dx, dy in ((2, 5), (5, 6), (8, 5), (4, 7)):
            g.rect(x + dx, y + dy, 1, 1, WHITE)
    elif kind == "storm":
        for dx, dy in ((5, 4), (4, 5), (5, 6), (4, 7)):
            g.rect(x + dx, y + dy, 1, 1, GOLD)


def strip_parts(app, gm, now):
    """One game on the bottom line, as pieces of (text, colour, gap after): each team's name in its own colour."""
    ca = tk_data.team_rgb(gm.a.color, gm.a.alt)
    ch = tk_data.team_rgb(gm.h.color, gm.h.alt)
    if gm.state == "pre":
        return ((gm.a.abbr, ca, 4), ("AT", GREY, 4), (gm.h.abbr, ch, 5),
                (tk_data.when_text(gm.when, app.off, now), GREY, 14))
    c = WHITE if gm.state == "in" else (190, 190, 190)
    return ((gm.a.abbr, ca, 4), (gm.a.score, c, 8), (gm.h.abbr, ch, 4), (gm.h.score, c, 7),
            ("F", GREY, 14) if gm.state == "post" else (gm.detail.upper().replace(" - ", " "), GREEN, 14))


def strip_text(app):
    """The bottom line as plain words (for the desk tests)."""
    out = []
    for x, w, c in app.segs:
        if c == 1:
            out.extend(p[0] for p in strip_parts(app, x, time.time()))
        else:
            out.append(x)
    return out


def bottom(g, app):
    """The bottom line, in bold: other scores, the weather or the clock, whichever was picked on the phone page."""
    g.rect(0, 53, W, 11, (0, 0, 0))
    g.rect(0, 53, W, 1, getattr(app, "accent", None) or (40, 40, 40))       # in my team's colour on game days
    segs = app.segs
    if app.cfg["bot"] == "clock" or not segs:
        t = local(app)
        g.fctext("%s %s %d  %s" % (tk_data.DAYS[t[6]], MONTHS[t[1] - 1], t[2], tk_data.clock_text(t)), 55, GREY)
        return
    total = app.seg_w
    x = W - (app.scroll % (total + W))
    now = 0
    for txt, w, c in segs:
        if x + w > 0 and x < W:
            if c is None:
                mini(g, txt, x, 55)                 # a little weather picture
            elif c == 1:                            # a game: drawn from the game itself (see build_strip)
                now = now or time.time()
                px = x
                for t, col, gap in strip_parts(app, txt, now):
                    g.ftext(t, px, 55, col)
                    px += g.fwidth(t) + gap
            else:
                g.ftext(txt, x, 55, c)
        x += w
        if x >= W:
            break


def build_strip(g, app):
    """Work out the bottom line once, whenever new scores or weather arrive.
    Each piece is (what, width, colour). Colour None = a little weather picture of that kind. Colour 1 = a whole
    game: the piece holds the game itself, not copies of its words, because a busy night has 60 games and the
    board's memory is small."""
    segs = []
    total = 0
    now = time.time()
    what = app.cfg["bot"]

    def add(txt, c, gap):
        w = (9 if c is None else g.fwidth(txt)) + gap
        segs.append((txt, w, c))
        return w

    if what == "weather" and app.wx:
        wx = app.wx
        d = wx["days"]
        total += add(app.cfg.get("town", "").upper(), GOLD, 10)
        total += add(tk_data.wx_kind(wx["code"]), None, 3)
        total += add("NOW %d  FEELS %d" % (wx["temp"], wx["feels"]), WHITE, 10)
        cond = tk_data.WX.get(wx["code"], "")
        if cond:
            total += add(cond, WHITE, 10)
        if d:
            total += add("HI %d LO %d" % (d[0][2], d[0][3]), GREY, 10)
        if wx.get("snow"):
            total += add("SNOW NOW" if wx["snow"] == "NOW" else "SNOW AROUND " + wx["snow"], ICE, 10)
        if len(wx.get("sun") or ()) == 2 and wx["sun"][1]:
            total += add("SUNSET " + wx["sun"][1], GOLD, 10)
        for x in d[1:5]:
            total += add(tk_data.wx_kind(x[1]), None, 3)
            total += add("%s %d/%d" % (x[0], x[2], x[3]), WHITE, 12)
    mine = [(t[0], t[1]) for t in app.cfg["teams"]]
    for lg in tk_data.LEAGUE_ORDER if what == "scores" else ():
        games = app.boards.get(lg) if lg in app.cfg["leagues"] else None
        if not games:
            continue
        first = True
        for gm in games:
            if (lg, gm.a.id) in mine or (lg, gm.h.id) in mine:
                continue                 # my teams' games live on top; do not repeat them down here
            if gm.state == "pre" and gm.when and not (-3600 < gm.when - now < 86400):
                continue
            if first:
                total += add(lg, GOLD, 8)
                first = False
            w = 0
            for t, c, gap in strip_parts(app, gm, now):
                w += g.fwidth(t) + gap
            segs.append((gm, w, 1))
            total += w
            if len(segs) > 90:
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
    if compact:                                   # the bottom line is on: the next two days fit, each with its picture
        for i, d in enumerate(days[1:3]):
            txt = "%s %d/%d" % (d[0], d[2], d[3])
            x = i * 64 + (64 - 12 - g.width(txt)) // 2
            mini(g, tk_data.wx_kind(d[1]), x, 44)
            g.text(txt, x + 12, 45, WHITE)
        return
    g.rect(0, 45, W, 1, (40, 40, 40))
    n = min(4, len(days) - 1)
    for i in range(n):                             # four days: a little picture and the day, the high and low under them
        d = days[i + 1]
        k = tk_data.wx_kind(d[1])
        c = GOLD if k in ("sun", "part") else BLUE if k == "rain" else ICE if k == "snow" else GREY
        x0 = i * 32
        x = x0 + (32 - 11 - g.width(d[0])) // 2
        mini(g, k, x, 46)
        g.text(d[0], x + 11, 47, c)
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
QFONTS = ("h14", "h12", "h10", "h8")    # biggest first: a question gets the biggest one it fits in


def qfit(g, text, room):
    """(font, lines, line height) for the biggest bold font the text fits in, within room dots of height.
    Font None = even the smallest is too small: the plain font, 9 dots a line."""
    for k in QFONTS:
        f = g.font(k)
        if f is None:
            break
        ls = f.lines(text, 124)
        if len(ls) * f.h - 2 <= room:
            return k, ls, f.h
    return None, g.lines(text, 124), 9


def trivia_fits(g, q):
    """Does this question leave room for the bottom line?"""
    return qfit(g, q[1], 42)[0] is not None


def trivia(g, app, q, elapsed, ask_ms, show_answer, compact=False):
    """Trivia in crisp bold letters: big for short questions, smaller sizes for long ones."""
    g.clear()
    room = 42 if compact else 53
    if not show_answer:
        g.ftext(g.ffit("TRIVIA - " + q[0], W - 4), 2, 0, BLUE)
        k, ls, p = qfit(g, q[1], room)
        y = 11
        for ln in ls[:6]:
            if k:
                g.ftext(ln, 2, y, WHITE, k)
            else:
                g.text(ln, 2, y - 1, WHITE)
            y += p
    else:
        g.ftext("ANSWER", 2, 0, GREY)
        k, ls, p = qfit(g, q[2], room)
        y = 11 + max(0, room - len(ls) * p) // 2
        for ln in ls[:6]:
            if k:
                g.fctext(ln, y, GREEN, k)
            else:
                g.ctext(ln, y - 1, GREEN)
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
    season = getattr(app, "in_season", None)
    for t in app.cfg["teams"]:
        st = app.tstats.get(t[0] + t[1])
        if not st or (season and not season(t)):     # 2.16: a team whose season is over is left off until it plays again
            continue
        last = t[3].split()[-1] if t[3] else ""
        nm = (t[3] if len(t[3]) <= 8 else last if 4 <= len(last) <= 8 else t[2]).upper()
        # "Red Wings" -> WINGS, "Michigan St" -> MSU (its short name)
        if names.count(t[3]) > 1:                    # Michigan St twice: football and basketball
            nm += " " + {"CFB": "FB", "CBB": "BB"}.get(t[0], t[0])
        rows.append((nm[:11], st, tk_data.team_rgb(t[4], t[5])))
    if not rows:
        return
    # name on the left; the standing right-aligned to the edge, the record just before it. Both always show in
    # full; the records line up when there is room, otherwise each sits next to its own standing.
    stand = [short_stand(r[1][1]) for r in rows]
    ws = max(g.fwidth(t, "h8") for t in stand)
    wr = max(g.fwidth(r[1][0], "h8") for r in rows)
    wn = max(g.fwidth(r[0], "h8") for r in rows)
    lined = 5 + wn + 5 + wr + 5 + ws <= W
    y = 12
    for (nm, st, col), sd in zip(rows[:6], stand):
        g.rect(0, y - 1, 2, 8, col)
        xs = W - 1 - (ws if lined else g.fwidth(sd, "h8"))
        xr = xs - 5 - (wr if lined else g.fwidth(st[0], "h8"))
        g.ftext(g.ffit(nm, xr - 9, "h8"), 5, y, col, "h8")
        g.ftext(st[0], xr + (wr if lined else g.fwidth(st[0], "h8")) - g.fwidth(st[0], "h8"), y, WHITE, "h8")
        g.ftext(sd, W - 1 - g.fwidth(sd, "h8"), y, GREY, "h8")
        y += 9


STAND = (("NATIONAL FOOTBALL CONFERENCE", "NFC"), ("AMERICAN FOOTBALL CONFERENCE", "AFC"),
         ("NATIONAL LEAGUE", "NL"), ("AMERICAN LEAGUE", "AL"),
         (" DIVISION", ""), (" CONFERENCE", ""), (" LEAGUE", ""), ("BIG TEN", "BIG 10"), ("BIG TWELVE", "BIG 12"),
         ("ATLANTIC COAST", "ACC"), ("SOUTHEASTERN", "SEC"), ("METROPOLITAN", "METRO"), ("PACIFIC", "PAC"),
         ("CENTRAL", "CEN"), ("EASTERN", "EAST"), ("WESTERN", "WEST"), ("ATLANTIC", "ATL"),
         ("SOUTHWEST", "SW"), ("SOUTHEAST", "SE"), ("NORTHWEST", "NW"), ("NORTHEAST", "NE"))


def short_stand(s):
    """ESPN's standing, short enough for the My Teams screen:
    '5th in National Football Conference' -> '5TH NFC', '1st in Central Division' -> '1ST CEN',
    '16th in Eastern Conference' -> '16TH EAST', '1st in NFC North' -> '1ST NFC N', '15th in Big Ten' -> '15TH BIG 10'."""
    s = " " + s.upper().replace(" IN ", " ") + " "
    for a, b in STAND:
        s = s.replace(a, b)
    for a, b in ((" NORTH ", " N "), (" SOUTH ", " S "), (" EAST ", " E "), (" WEST ", " W ")):
        if s.count(" ") > 3:                       # 'NFC NORTH' -> 'NFC N', but a lone 'EAST' stays
            s = s.replace(a, b)
    return " ".join(s.split())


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
