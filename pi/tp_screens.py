"""ScoreBoxTicker (Raspberry Pi) - what each screen looks like.  Every function gives back one finished 128x64 picture."""
import functools
import math
import random
import re
import time
import calendar

import tp_data
from tp_data import team_rgb, DAYS
from tp_draw import (W, H, WHITE, GREY, DIM, RED, GREEN, GOLD, BLUE, ICE, ORANGE, LINE, blank, ink, right, center, cut,
                     biggest, width, cap, block, rect, frame, scale, paste_icon, qr, mask, fit_lines, wrap)
from PIL import Image, ImageDraw

MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
SCORES = ["o%d" % n for n in range(24, 11, -1)]
TOP = "b12"                                   # the top line of every screen
BOT_Y = 52                                    # where the bottom line starts

# Long channel names, shortened the way TV listings do instead of being cut off mid-word.
TV_SHORT = {"NBA LEAGUE PASS": ("LEAGUE PASS", "LG PASS", "NBA LP"), "NFL NETWORK": ("NFL NET", "NFLN"),
            "NHL NETWORK": ("NHL NET",), "MLB NETWORK": ("MLB NET",), "BIG TEN NETWORK": ("BTN",), "BIG TEN NET": ("BTN",),
            "ACC NETWORK": ("ACCN",), "SEC NETWORK": ("SECN",), "CBS SPORTS NETWORK": ("CBSSN",), "CBS SPORTS NET": ("CBSSN",),
            "PRIME VIDEO": ("PRIME",), "AMAZON PRIME VIDEO": ("PRIME",), "PARAMOUNT+": ("PARA+",), "ESPN UNLIMITED": ("ESPN",),
            "NBC SPORTS": ("NBCSN",)}


def tv_name(tv, room, f):
    t = tv.upper()
    if not t or width(t, f) <= room:
        return t
    for c in TV_SHORT.get(t, ()):
        if width(c, f) <= room:
            return c
    for p, c in (("FANDUEL SN", "FDSN"), ("NBC SPORTS", "NBCS"), ("BALLY SPORTS", "BALLY"), ("MONUMENTAL", "MSN")):
        if t.startswith(p) and width(c, f) <= room:
            return c
    w = t.split(" ")[0]
    return w if " " in t and w not in ("NBA", "NFL", "NHL", "MLB") and width(w, f) <= room else ""


def clock_text(t):
    return "%d:%02d %s" % (t[3] % 12 or 12, t[4], "AM" if t[3] < 12 else "PM")


def days_off(app, when, now):
    a, b = app.local(when), app.local(now)
    return (calendar.timegm((a[0], a[1], a[2], 0, 0, 0)) - calendar.timegm((b[0], b[1], b[2], 0, 0, 0))) // 86400


def when_text(app, g, now=None):
    """'7:15 PM' today, 'SUN 1:00 PM' this week, 'JAN 9' further off."""
    now = now or time.time()
    if g.off:
        return g.off
    if not g.when:
        return "TBD"
    t, n = app.local(g.when), days_off(app, g.when, now)
    if abs(n) > 6:
        return "%s %d" % (MONTHS[t[1] - 1], t[2])
    ck = "TBD" if g.tbd else clock_text(t)
    return ck if n == 0 else DAYS[t[6]] + " " + ck


def countdown(app, g, now=None):
    now = now or time.time()
    s = g.when - now
    if s <= 0:
        return "ANY MINUTE"
    n = days_off(app, g.when, now)
    if n >= 2:
        return "IN %d DAYS" % n
    if s >= 6 * 3600:
        return "TOMORROW" if n else ("TONIGHT" if app.local(g.when)[3] >= 17 else "TODAY")
    return "IN %d:%02d" % (s // 3600, s % 3600 // 60) if s >= 3600 else "IN %d MIN" % max(1, s // 60)


def status(g):
    """The two halves of a live game's status: ("4:12", "3RD")."""
    d = g.detail.upper()
    if g.off:
        return g.off[:9], ""
    if " - " in d:
        a, b = d.split(" - ", 1)
        return a.strip(), b.strip()
    if g.lg == "MLB":
        p = d.split(" ")
        if len(p) == 2:
            return {"BOTTOM": "BOT", "MIDDLE": "MID"}.get(p[0], p[0]), p[1]
    if d.startswith("END OF "):
        return "END", d[7:]
    if d.endswith(" INTERMISSION"):
        return d[:-13], "INT"
    return {"HALFTIME": "HALF", "HT": "HALF"}.get(d, d), ""


# A game's state said in fewer letters, for the narrow gap between two logos.
SHORT = (("INTERMISSION", "INT"), ("SHOOTOUT", "SO"), ("RAIN DELAY", "DELAY"), ("DELAYED", "DELAY"), ("SUSPENDED", "SUSP"),
         ("POSTPONED", "PPD"), ("CANCELED", "CANC"), ("CANCELLED", "CANC"), ("HALFTIME", "HALF"), ("OVERTIME", "OT"), (" HALF", ""),
         ("END OF ", "END "), ("BOTTOM", "BOT"), ("MIDDLE", "MID"))
INNING = re.compile(r"^(TOP|BOT|MID|END) (\d+)(ST|ND|RD|TH)$")


def shorter(t):
    """The same thing in fewer letters, a step at a time: "0:45.3 2ND HALF", "0:45.3 2ND", "0:45 2ND"; "BOT 11TH", "BOT 11", "B11"."""
    out = [t]
    for a, b in SHORT:
        t = t.replace(a, b)
    out.append(t)
    m = INNING.match(t)
    if m:
        out += [m[1] + " " + m[2], m[1][0] + m[2]]
    else:
        out.append(re.sub(r"(\d)\.\d(?!\d)", r"\1", t))               # without the tenths of a second
    return out


def fit(t, room, fonts):
    """(words, font) that fit in the room: the biggest font, and shorter words before any would run over what is beside them."""
    for kind in ([f for f in fonts if f[0] != "s"], [f for f in fonts if f[0] == "s"]):      # the dot letters first
        for f in kind:                    # and the same size from game to game: shorter words before smaller letters
            for s in shorter(t):
                if width(s, f) <= room:
                    return s, f
    return cut(s, room, fonts[-1]), fonts[-1]


def fitted(im, y, t, room, fonts, c, x0, x1):
    t, f = fit(t, room, fonts)
    center(im, y, t, f, c, x0, x1)


def pre_rows(g, room, f="b12"):
    """What a game still to come says between the logos, every row in the same letters whatever the league: AT, the
    line, the over/under, the channel.  A line too long for the room goes on two rows (MICH / -21.5), not into
    smaller letters, and AT gives way when there are more than four."""
    rows = []
    odds = g.odds.upper()
    if odds and width(odds, f) > room and " " in odds:
        rows += [(x, WHITE) for x in odds.rsplit(" ", 1)]
    elif odds:
        rows.append((odds, WHITE))
    if g.ou:
        rows.append(("O/U " + g.ou, WHITE))
    if tv_name(g.tv, room, f):
        rows.append((tv_name(g.tv, room, f), ICE))
    if len(rows) < 4:
        rows.insert(0, ("AT" if g.lg not in tp_data.SOCCER else "VS", GREY))
    return [(cut(t, room, f), c) for t, c in rows[:4]]


def short_down(t, room, f="b10"):
    """"2ND & 10", or "2ND&10" / "1ST&G" / "4TH&IN" where there is less room."""
    t = t.upper()
    for x in (t, t.replace(" & ", "&"), t.replace(" & ", "&").replace("GOAL", "G").replace("INCHES", "IN")):
        if width(x, f) <= room:
            return x
    return x if width(x, "s10") <= room else cut(x, room, f)


def lost(g):
    """(away lost, home lost) once it is over."""
    if g.state != "post":
        return False, False
    if g.a.won is not None and g.h.won is not None and g.a.won != g.h.won:
        return not g.a.won, not g.h.won
    return g.a.n < g.h.n, g.h.n < g.a.n


def arrow(im, x, y, left, c):
    """A small arrowhead, 4 dots wide and 7 tall, pointing left or right."""
    for i in range(4):
        rect(im, x + (3 - i if left else i), y + i, 1, 7 - 2 * i, c)


def fade(im, box, k=.32):
    """That part of the picture, dimmed."""
    box = (max(0, int(box[0])), max(0, int(box[1])), min(W, int(box[2])), min(H, int(box[3])))
    im.paste(im.crop(box).point(lambda v: int(v * k)), box)


def dot(im, x, y, r=1):
    """The blinking "live" dot."""
    if int(time.time() * 1.6) & 1:
        rect(im, x, y, 2 * r + 1, 2 * r + 1, RED)


def header(im, app, left, c=GOLD, clock=True):
    room = W - 4
    if clock:
        t = clock_text(app.local())
        right(im, W - 1, 1, t, TOP, GREY)
        room -= width(t, TOP) + 6
    f = biggest(left, room, (TOP, "b11", "b10", "s10"))
    ink(im, 2, 1, cut(left, room, f), f, c)


def bases(im, x, y, b, outs):
    """The little baseball diamond, and dots for the outs."""
    for on, dx, dy in ((b[1], 5, 0), (b[2], 0, 5), (b[0], 10, 5)):
        c = GOLD if on else (75, 75, 75)
        for i, w in enumerate((1, 3, 5, 3, 1)):
            rect(im, x + dx + 2 - w // 2, y + dy + i, w, 1, c)
    for i in range(3):
        rect(im, x + 3 + i * 4, y + 12, 3, 2, RED if outs is not None and i < outs else (75, 75, 75))


# ---------------------------------------------------------------- one game
def sports(app, g, size=None):
    """One game.  size 40 = room left for the bottom line."""
    im = blank()
    now = time.time()
    lg = app.cfg.get("logo", 48)
    if size and lg:
        lg = size
    if g.state == "pre":
        header(im, app, g.lg, clock=False)
        right(im, W - 1, 1, when_text(app, g, now), TOP, GOLD)
    else:
        header(im, app, g.lg if width(g.lg, TOP) < 60 else g.lg[:6])
    if not lg:
        return _names(im, app, g)
    size = 48 if lg == 48 else 38
    cy = 38 if lg == 48 else 31
    if lg == 48 and g.state == "pre" and (g.odds or g.ou):
        size = 38                  # the line and over/under need more middle than big logos leave: the logos a little smaller,
                                   # so that every game's line is in the same letters (not small ones for the long lines)
    app.logos.draw(im, g.lg, g.a, 0, cy, size)
    app.logos.draw(im, g.lg, g.h, W - size, cy, size)
    la, lh = lost(g)                                           # 3.17: once it is over the loser's logo goes dim, so who won shows
    if la or lh:                                               # at a glance (Andrew: the winning score was lit "but not the team")
        fade(im, (0 if la else W - size, cy - size / 2, size if la else W, cy + size / 2 + 1))
    x0, x1 = size, W - size
    room = x1 - x0 - 1
    if lg != 48:
        return _wide(im, app, g, x0, x1, room, now)
    if g.state == "pre":
        rows = pre_rows(g, room)
        y = 14 + (4 - len(rows)) * 6
        for t, c in rows:
            center(im, y, t, "b12", c, x0, x1)
            y += 12
        return im
    # big logos leave room for the scores only one above the other, and nothing said which was whose ("you stack scores and
    # hard to know who won"): each has a small arrow in its team's colour pointing at its team, and sits a little that way
    f = biggest(max(g.a.score, g.h.score, key=lambda s: width(s, "o20")), room - 6, SCORES[6:])
    y1, y2 = (11, 29) if cap(f) >= 13 else (13, 30)
    k = cap(f)
    center(im, y1, g.a.score, f, GREY if la else WHITE, x0 + 5, x1)
    center(im, y2, g.h.score, f, GREY if lh else WHITE, x0, x1 - 5)
    arrow(im, x0 + 1, y1 + k // 2 - 3, True, team_rgb(g.a.color, g.a.alt))
    arrow(im, x1 - 5, y2 + k // 2 - 3, False, team_rgb(g.h.color, g.h.alt))
    if g.state == "in":
        for s, y, cx in ((g.a, y1 + k + 1, (x0 + 5 + x1) // 2), (g.h, y2 + k + 1, (x0 + x1 - 5) // 2)):
            if g.poss and g.poss == s.id:
                rect(im, cx - 5, y, 11, 1, GOLD)
        a, b = status(g)
        if g.bases:
            fitted(im, 49, (a + " " + b).strip(), room, ("b11", "b10", "s10"), GREEN, x0, x1)
            for i in range(3):
                rect(im, W // 2 - 6 + i * 5, 60, 3, 3, RED if g.outs is not None and i < g.outs else DIM)
            return im
        if g.down and int(now / 2.5) & 1:                       # football: down and distance take turns
            b, c = short_down(g.down, room, "b10"), RED if g.rz else GOLD
        else:
            c = GREEN
        if b:
            fitted(im, 47, a, room, ("b12", "b11", "b10", "s10"), GREEN, x0, x1)
            fitted(im, 56, b, room, ("b10", "s10"), c, x0, x1)
        else:
            fitted(im, 52, a, room, ("b13", "b12", "b11", "b10", "s10"), GREEN, x0, x1)
        dot(im, x0 + 1, 13)
    else:
        x = _final_word(app, g, now)
        fitted(im, 47 if x else 51, g.off or "FINAL", room, ("b12", "b11", "b10", "s10"), GREY, x0, x1)
        if x:
            fitted(im, 56, x, room, ("b10", "s10"), GREY, x0, x1)
    return im


def _final_word(app, g, now):
    d = g.detail.upper()
    if g.when and now - g.when > 20 * 3600:
        return DAYS[app.local(g.when)[6]]
    return d.split("/", 1)[1] if "/" in d and d.startswith("F") and len(d) < 12 else ""


def _wide(im, app, g, x0, x1, room, now):
    """The smaller-logo layout: the score across the middle, room for the bottom line underneath."""
    if g.state == "pre":
        rows = pre_rows(g, room)
        y = 13 + (4 - len(rows)) * 5
        for t, c in rows:
            center(im, y, t, "b12", c, x0, x1)
            y += 10
        return im
    la, lh = lost(g)
    for f in SCORES[5:] + ["b16", "b14", "b13", "b12"]:
        wa, wd, wh = width(g.a.score, f), width("-", f), width(g.h.score, f)
        if wa + wd + wh + 6 <= room:
            break
    x = x0 + (x1 - x0 - (wa + wd + wh + 6)) // 2
    y = 14 + max(0, (15 - cap(f)) // 2)
    ink(im, x, y, g.a.score, f, GREY if la else WHITE)
    ink(im, x + wa + 3, y, "-", f, GREY)
    xh = x + wa + wd + 6
    ink(im, xh, y, g.h.score, f, GREY if lh else WHITE)
    if g.state == "in":
        if g.poss:
            rect(im, x if g.poss == g.a.id else xh, 30, wa if g.poss == g.a.id else wh, 1, GOLD)
        a, b = status(g)
        t = (a + " " + b).strip()
        two = bool(g.down) or g.bases is not None
        fitted(im, 33 if two else 36, t, room, ("b12", "b11", "b10", "s10"), GREEN, x0, x1)
        if g.down:
            t = short_down(g.down, room - 2, "b11")
            fitted(im, 42, t, room - 2, ("b11", "s10"), RED if g.rz else GOLD, x0, x1)
        elif g.bases is not None:
            for i, on in enumerate((g.bases[2], g.bases[1], g.bases[0])):      # third, second, first, then the outs
                rect(im, x0 + 9 + i * 6, 45 - (3 if i == 1 else 0), 4, 4, GOLD if on else (75, 75, 75))
            for i in range(3):
                rect(im, x0 + 31 + i * 5, 45, 3, 3, RED if g.outs is not None and i < g.outs else (75, 75, 75))
        dot(im, x0 + 1, 12)
    else:
        x = _final_word(app, g, now)
        t = ((g.off or "FINAL") + " " + x).strip()
        if x and width(t, "b12") > room:                     # FINAL / SAT on two rows, in the same letters as a plain FINAL
            fitted(im, 31, g.off or "FINAL", room, ("b12", "b11", "s10"), GREY, x0, x1)
            fitted(im, 41, x, room, ("b12", "b11", "s10"), GREY, x0, x1)
        else:
            fitted(im, 35, t, room, ("b12", "b11", "b10", "s10"), GREY, x0, x1)
    return im


def _names(im, app, g):
    """No logos: each team's name big in its own colour, its score under it."""
    la, lh = lost(g)
    for s, x0, lo in ((g.a, 0, la), (g.h, 64, lh)):
        nm = ("#%d " % s.rank if s.rank <= 25 else "") + s.abbr
        center(im, 12, nm, biggest(nm, 60, ("b16", "b14", "b12")), team_rgb(s.color, s.alt), x0, x0 + 64)
        if g.state == "pre":
            center(im, 29, s.rec, "b12", GREY, x0, x0 + 64)
        else:
            center(im, 25, s.score, "o18", GREY if lo else WHITE, x0, x0 + 64)
            if g.poss == s.id and g.state == "in":
                rect(im, x0 + 26, 41, 13, 1, GOLD)
    if g.state == "pre":
        t = "  ".join(x for x in (g.odds.upper(), "O/U " + g.ou if g.ou else "", tv_name(g.tv, 40, "b12")) if x)
        center(im, 41, cut(t, 124, "b12"), "b12", ICE)
    elif g.state == "in":
        a, b = status(g)
        t = " ".join(x for x in (a, b, g.down.upper()) if x)
        w = width(t, "b10")
        center(im, 43, t, "b10", RED if g.rz else GREEN)
        dot(im, 59 - w // 2, 45)
    else:
        center(im, 42, ("FINAL " + _final_word(app, g, time.time())).strip(), "b11", GREY)
    return im


def _scorebar(im, app, g):
    """Both teams across the top of the detail pages: small logo, score, the clock between them."""
    la, lh = lost(g)
    app.logos.draw(im, g.lg, g.a, 0, 8, 17, 15)
    app.logos.draw(im, g.lg, g.h, W - 17, 8, 17, 15)
    ink(im, 20, 2, g.a.score, "o15", GREY if la else WHITE)
    right(im, W - 20, 2, g.h.score, "o15", GREY if lh else WHITE)
    if g.poss and g.state == "in":
        w = width(g.a.score if g.poss == g.a.id else g.h.score, "o15")
        rect(im, 20 if g.poss == g.a.id else W - 20 - w, 15, w, 1, GOLD)
    if g.state == "in":
        a, b = status(g)
        t = (a + " " + b).strip()
        center(im, 4, t, biggest(t, 46, ("b13", "b12", "b11", "b10", "s10")), GREEN)
    else:
        center(im, 4, "FINAL", "b13", GREY)


def winbar(im, g, y, p):
    """Who is winning, as a bar in the two teams' colours.  p = the home team's chance, 0 to 1."""
    p = max(0.0, min(1.0, p))
    ca, ch = team_rgb(g.a.color, g.a.alt), team_rgb(g.h.color, g.h.alt)
    if sum(abs(x - y_) for x, y_ in zip(ca, ch)) < 110:
        ch = WHITE if min(ca) < 180 else GREY
    split = int(2 + (1 - p) * (W - 5))
    rect(im, 1, y, split - 1, 3, ca)
    rect(im, split + 1, y, W - 2 - split, 3, ch)


def play(app, g, d, el):
    """My team's live game: score, down and distance or the bases, the last play, the win chance bar."""
    im = blank()
    _scorebar(im, app, g)
    wp = g.wp if g.wp is not None else (d.wp if d else None)
    y, bottom = 20, 64 if wp is None else 59
    if g.bases:
        bases(im, 2, 20, g.bases, g.outs)
        t = "   ".join(x for x in (g.count and "COUNT " + g.count, "%d OUT" % g.outs if g.outs is not None else "") if x)
        ink(im, 24, 22, t, "b12", GOLD)
        y = 36
    elif g.down or g.spot:
        t = g.down.upper() + (("  AT " + g.spot.upper()) if g.spot else "")
        center(im, 20, t, biggest(t, 124, ("b13", "b12", "b11")), RED if g.rz else GOLD)
        y = 32
    txt = g.play or (d.play if d else "")
    if txt:
        pages = [txt]
        f, ls, p = fit_lines(txt, 124, bottom - y - 1, (("h12", 12), ("h10", 10)))
        n = max(1, (bottom - y - 1 - cap(f) - 1) // p + 1)
        full = wrap(txt, 124, f)
        if len(full) > n:                                       # a long play turns its page every 3.5 s
            pages = [full[i:i + n] for i in range(0, len(full), n)]
            ls = pages[int(el / 3.5) % len(pages)]
        yy = y + max(0, (bottom - y - ((len(ls) - 1) * p + cap(f))) // 2) if len(full) <= n else y + 1
        for x in ls:
            center(im, yy, x, f, WHITE)
            yy += p
    if wp is not None:
        winbar(im, g, 61, wp)
    return im


def winprob(app, g, p):
    im = blank()
    _scorebar(im, app, g)
    center(im, 20, "CHANCE TO WIN", "b12", GREY)
    ca, ch = team_rgb(g.a.color, g.a.alt), team_rgb(g.h.color, g.h.alt)
    pa = int(round((1 - p) * 100))
    pa = min(99, max(1, pa)) if g.state == "in" else pa
    ink(im, 3, 34, "%d%%" % pa, "o20", ca)
    right(im, W - 3, 34, "%d%%" % (100 - pa), "o20", ch)
    winbar(im, g, 57, p)
    rect(im, 0, 60, W, 1, (0, 0, 0))
    winbar(im, g, 59, p)
    return im


def leaders(app, g, d):
    """Top players: one line each, in the team's colour."""
    im = blank()
    _scorebar(im, app, g)
    rows, per = [], {}
    for r in d.leaders:
        s = g.side(r[0])
        if s is not None and per.get(r[0], 0) < 2:
            per[r[0]] = per.get(r[0], 0) + 1
            rows.append((s, r))
    y = 20
    for s, (tid, w, who, line) in rows[:4]:
        c = team_rgb(s.color, s.alt)
        nm = who.upper()
        val = line.upper().replace(" YDS", "Y").replace(" CAR", "C").replace(" REC", "R").replace(" TD", "TD").replace(", ", " ")
        rect(im, 0, y, 2, 9, c)
        if width(val, "b11") > 74:
            val = cut(val, 74, "b11")
        right(im, W - 1, y, val, "b11", WHITE)
        ink(im, 5, y, cut(nm, W - 10 - width(val, "b11"), "b11"), "b11", c)
        y += 11
    return im


def stats(app, g, d):
    im = blank()
    _scorebar(im, app, g)
    ca, ch = team_rgb(g.a.color, g.a.alt), team_rgb(g.h.color, g.h.alt)
    y = 20
    for w, a, h in d.stats[:4]:
        ink(im, 3, y, a, "b12", ca)
        center(im, y, w, "b11", GREY)
        right(im, W - 3, y, h, "b12", ch)
        y += 11
    return im


def scoring(app, g, d, el):
    """How the points were scored, newest first, two at a time."""
    im = blank()
    _scorebar(im, app, g)
    rows = d.scoring[::-1]
    n = max(1, (len(rows) + 1) // 2)
    p = int(el / 4) % min(n, 3)
    y = 20
    for tid, when, text, a, h in rows[p * 2:p * 2 + 2]:
        s = g.side(tid)
        c = team_rgb(s.color, s.alt) if s else WHITE
        sc = ("%s-%s" % (a, h)) if a and h else ""
        rect(im, 0, y, 2, 20, c)
        ink(im, 5, y, ((s.abbr + "  ") if s else "") + when, "b11", c)
        right(im, W - 1, y, sc, "b12", WHITE)
        ink(im, 5, y + 11, cut(text.upper(), 122, "b11"), "b11", (210, 210, 210))
        y += 23
    return im


# ---------------------------------------------------------------- four live games at once
def grid(app, games):
    im = blank()
    rect(im, 63, 0, 1, H, LINE)
    rect(im, 0, 31, W, 1, LINE)
    for i, g in enumerate(games[:4]):
        _cell(im, app, g, (i & 1) * 65, (i >> 1) * 33)
    return im


def _cell(im, app, g, x, y):
    la, lh = lost(g)
    ca, ch = g.a, g.h
    lead = 0 if ca.n == ch.n else 1 if ca.n > ch.n else 2
    f = biggest(max(ca.score, ch.score, key=lambda t: width(t, "o15")), 20, ("o15", "o14", "o13", "o12"))
    for k, s in enumerate((ca, ch)):
        yy = y + k * 16
        app.logos.draw(im, g.lg, s, x, yy + 7, 18, 14)
        c = WHITE if lead in (0, k + 1) else (165, 165, 165)
        right(im, x + 39, yy + 2, s.score, f, c)
        if g.poss and g.poss == s.id and g.state == "in":
            rect(im, x + 39 - width(s.score, f), yy + 14, width(s.score, f), 1, GOLD)
    a, b = status(g) if g.state == "in" else (fit(g.off or "FINAL", 22, ("b12", "b11", "s10"))[0], "")
    cx0, cx1 = x + 40, x + 63
    if g.bases and g.state == "in":
        t = (a + " " + b).strip()
        fitted(im, y + 2, INNING.sub(r"\1 \2", t), 22, ("b11", "s10"), GREEN, cx0, cx1)             # "BOT 7"
        bases(im, x + 44, y + 13, g.bases, g.outs)
        return
    col = GREEN if g.state == "in" else GREY
    if b:
        fitted(im, y + 5, a, 22, ("b12", "b11", "s10"), col, cx0, cx1)
        fitted(im, y + 17, b, 22, ("b12", "b11", "s10"), RED if g.rz else col, cx0, cx1)
    else:
        fitted(im, y + 11, a, 22, ("b12", "b11", "s10"), col, cx0, cx1)


# ---------------------------------------------------------------- my teams
def teams(app, page=0):
    im = blank()
    rows = []
    names = [t[3] for t in app.cfg["teams"]]
    for t in app.cfg["teams"]:
        st = app.tstats.get(t[0] + t[1])
        if st and app.in_season(t):                         # a team whose season is over is left off until it has a game
            nm = t[3].upper()
            if names.count(t[3]) > 1:
                nm += {"CFB": " FB", "CBB": " BB"}.get(t[0], " " + t[0])
            sd = short_stand(st["stand"])
            if sd.count(" ") > 1:                          # "1ST NFC NORTH" -> "1ST NFC N"
                for a in ("NORTH", "SOUTH", "EAST", "WEST"):
                    sd = sd.replace(" " + a, " " + a[0]) if sd.endswith(" " + a) else sd
            rows.append((t, nm, st["rec"], sd))
    n = max(1, (len(rows) + 3) // 4)
    header(im, app, "MY TEAMS", clock=n == 1)
    if n > 1:
        right(im, W - 1, 1, "%d/%d" % (page % n + 1, n), TOP, GREY)
    y = 15
    for t, nm, rec, sd in rows[page % n * 4:page % n * 4 + 4]:
        c = team_rgb(t[4], t[5])
        s = tp_data.Side(id=t[1], abbr=t[2], color=t[4], alt=t[5])
        app.logos.draw(im, t[0], s, 0, y + 4, 14, 11)
        right(im, W - 1, y, sd, "b11", GREY)
        xr = W - 5 - width(sd, "b11")
        right(im, xr, y, rec, "b11", WHITE)
        room = xr - width(rec, "b11") - 5 - 17
        ink(im, 17, y, nm if width(nm, "b11") <= room else t[2] + nm[len(t[3]):], "b11", c)
        y += 12
    return im


def teams_pages(app):
    return max(1, (sum(1 for t in app.cfg["teams"] if app.tstats.get(t[0] + t[1]) and app.in_season(t)) + 3) // 4)


def short_name(t):
    return (t[3] if width(t[3].upper(), "b14") <= 76 else t[2]).upper()


def result(app, t, g):
    """'W 34-20 CHI SUN' for one of my teams' finished games."""
    s = g.side(t[1])
    o = g.other(s)
    k = "W" if s.n > o.n else "L" if s.n < o.n else "T"
    n = days_off(app, g.when, time.time())
    d = "TODAY" if n == 0 else DAYS[app.local(g.when)[6]] if n > -7 else "%s %d" % (MONTHS[app.local(g.when)[1] - 1], app.local(g.when)[2])
    return k, "%s %d-%d" % (k, max(s.n, o.n), min(s.n, o.n)), ("VS " if s.home else "AT ") + o.abbr, d


def team_card(app, t):
    """One favourite: logo, record, standing, streak, last result and the next game with a countdown."""
    im = blank()
    key = t[0] + t[1]
    st = app.tstats.get(key) or {}
    c = team_rgb(t[4], t[5])
    s = tp_data.Side(id=t[1], abbr=t[2], color=t[4], alt=t[5])
    app.logos.draw(im, t[0], s, 0, 21, 42, 42)
    x = 47
    ink(im, x, 1, cut(short_name(t), W - x, "b14"), "b14", c)
    rec = st.get("rec", "")
    w = ink(im, x, 14, rec, "b14", WHITE) if rec else 0
    sk = app.streaks.get(key, "")
    if sk:
        right(im, W - 1, 14, {"W": "WON ", "L": "LOST ", "T": "TIED "}[sk[0]] + sk[1:], "b12", GREEN if sk[0] == "W" else RED if sk[0] == "L" else GREY)
    place = short_stand(st.get("stand", ""))
    f = biggest(place, W - x, ("b12", "s12", "b11", "s11"))
    ink(im, x, 25, cut(place, W - x, f), f, GREY)
    la = app.last.get(key)
    if la is not None:
        k, a, b, d = result(app, t, la)
        x2 = x + ink(im, x, 35, a, "b12", GREEN if k == "W" else RED if k == "L" else WHITE) + 4
        words = b[3:] + " " + d
        ink(im, x2, 35, words if width(words, "b12") <= W - x2 else b[3:], "b12", GREY)
    rect(im, 0, 45, W, 1, scale(c, .5))
    g = app.next_game(t)
    if g is not None and g.state == "in":
        center(im, 51, "PLAYING NOW", "b14", GREEN)
    elif g is not None:
        s = g.side(t[1])
        o = g.other(s)
        app.logos.draw(im, g.lg, o, 0, 55, 18, 16)
        ink(im, 21, 47, ("VS " if s.home else "AT ") + o.abbr, "b11", WHITE)
        w = max(ink(im, 21, 56, when_text(app, g), "b10", GREY), width("VS " + o.abbr, "b11"))
        cd = countdown(app, g)
        right(im, W - 1, 50, cd, biggest(cd, W - 25 - w, ("b16", "b14", "b13", "b12", "b11", "b10", "s10")), GOLD)
    else:
        fitted(im, 51, "NO GAME SCHEDULED", W - 4, ("b12", "b11", "b10", "s10"), GREY, 0, W)   # (with "YET" it ran off both ends)
    return im


def brief(w, more=False):
    """A time in less room: 'TUE 8:00 PM' -> 'TUE 8PM', '8:30 PM' -> '8:30PM' (and, with more, '8:30P').  Anything
    else as it is."""
    return re.sub(r"(\d{1,2})(:00)? ([AP])M$", lambda m: m.group(1) + m.group(3) + ("" if more and not m.group(2) else "M"), w)


def sched_fit(rows, room, fonts=("b13", "b11", "s10")):
    """[(who, when)] -> (letters, [(who, when)]) for a list with who on the left and when on the right: the biggest
    letters in which EVERY row has room (one size for the whole list), the time said more briefly on a row that needs
    it; in the smallest letters, who is cut short if nothing else helps.  (Until 3.18 the two were simply both drawn,
    and a game this week, 'TUE 8:00 PM', ran into the team: Andrew's 'VS PENNUE 8:00 PM'.)"""
    for f in fonts:
        out = []
        for who, when in rows:
            w = next((x for x in (when, brief(when), brief(when, True)) if width(who, f) + 5 + width(x, f) <= room), None)
            if w is None:
                break
            out.append((who, w))
        else:
            return f, out
    f = fonts[-1]
    return f, [(cut(who, room - 5 - width(brief(when, True), f), f), brief(when, True)) for who, when in rows]


def team_sched(app, t, games):
    """The next three games."""
    im = blank()
    c = team_rgb(t[4], t[5])
    nm = short_name(t) + {"CFB": " FB", "CBB": " BB"}.get(t[0], "")
    header(im, app, nm + " NEXT UP", c, clock=False)
    rows = []
    for g in games[:3]:
        s = g.side(t[1])
        o = g.other(s)
        rows.append((g, o, ("VS " if s.home else "AT ") + ("#%d " % o.rank if o.rank <= 25 else "") + o.abbr, when_text(app, g)))
    f, words = sched_fit([r[2:] for r in rows], W - 1 - 23)
    y = 13
    for (g, o, _, _), (who, when) in zip(rows, words):
        app.logos.draw(im, g.lg, o, 0, y + 8, 20, 16)
        ink(im, 23, y + (4 if f == "b13" else 5), who, f, WHITE)
        right(im, W - 1, y + (4 if f == "b13" else 5), when, f, GREY)
        y += 17
    return im


def news(app, t, text):
    im = blank()
    s = tp_data.Side(id=t[1], abbr=t[2], color=t[4], alt=t[5])
    app.logos.draw(im, t[0], s, 0, 38, 36, 40)
    header(im, app, short_name(t) + " NEWS", team_rgb(t[4], t[5]))
    block(im, text, WHITE, 40, 13, W, 63, left=True, sizes=(("h12", 12), ("h10", 10)))
    return im


STAND = (("NATIONAL FOOTBALL CONFERENCE", "NFC"), ("AMERICAN FOOTBALL CONFERENCE", "AFC"),
         ("NATIONAL LEAGUE", "NL"), ("AMERICAN LEAGUE", "AL"), (" DIVISION", ""), (" CONFERENCE", ""), (" LEAGUE", ""),
         ("BIG TWELVE", "BIG 12"), ("ATLANTIC COAST", "ACC"), ("SOUTHEASTERN", "SEC"), ("METROPOLITAN", "METRO"))


def short_stand(s):
    s = " " + s.upper().replace(" IN ", " ") + " "
    for a, b in STAND:
        s = s.replace(a, b)
    return " ".join(s.split())


# ---------------------------------------------------------------- standings, rankings, golf and racing: a list that rolls
def rolling(app, title, rows, el, dur, rowh=13):
    """rows = [draw(im, y)].  Holds still, rolls up smoothly to the end, holds again."""
    im = blank()
    view = H - 14
    tall = len(rows) * rowh
    off = 0
    if tall > view:
        k = max(0.0, min(1.0, (el - 2) / max(1, dur - 4)))
        off = int(k * (tall - view + 2))
    body = Image.new("RGB", (W, view))
    for i, r in enumerate(rows):
        y = i * rowh - off
        if -rowh < y < view:
            r(body, y)
    im.paste(body, (0, 14))
    header(im, app, title)
    return im


def standings_rows(app, lg, rows):
    mine = {t[1] for t in app.cfg["teams"] if t[0] == lg}
    out = []
    for i, (tid, ab, rec, sk, c1, c2) in enumerate(rows):
        s = tp_data.Side(id=tid, abbr=ab, color=c1, alt=c2)
        me = tid in mine

        def draw(im, y, i=i, s=s, rec=rec, sk=sk, me=me):
            if me:
                rect(im, 0, y, W, 12, (38, 32, 12))
            right(im, 12, y + 2, str(i + 1), "b12", GREY)
            app.logos.draw(im, lg, s, 15, y + 6, 17, 12)
            ink(im, 36, y + 2, s.abbr, "b13", GOLD if me else WHITE)
            right(im, 103, y + 2, rec, "b13", WHITE)
            if sk:
                right(im, W - 2, y + 2, sk, "b12", GREEN if sk[0] == "W" else RED if sk[0] == "L" else GREY)
        out.append(draw)
    return out


def rank_rows(app, lg, rows):
    mine = {t[1] for t in app.cfg["teams"] if t[0] == lg}
    out = []
    for cur, ab, tid, rec, mv, c1, c2 in rows:
        s = tp_data.Side(id=tid, abbr=ab, color=c1, alt=c2)
        me = tid in mine

        def draw(im, y, s=s, cur=cur, rec=rec, mv=mv, me=me):
            if me:
                rect(im, 0, y, W, 12, (38, 32, 12))
            right(im, 13, y + 2, str(cur), "b13", GOLD)
            app.logos.draw(im, lg, s, 16, y + 6, 17, 12)
            ink(im, 37, y + 2, s.abbr, "b13", GOLD if me else WHITE)
            right(im, 103, y + 2, rec, "b13", GREY)
            if mv:
                c = GREEN if mv > 0 else RED
                for k in range(3):                      # a little arrow, up or down
                    rect(im, 109 + 2 - k, y + 5 + (k if mv > 0 else 2 - k), 1 + 2 * k, 1, c)
                right(im, W - 2, y + 2, str(abs(mv)), "b12", c)
        out.append(draw)
    return out


def field_rows(app, f):
    out = []
    for pos, who, score, thru in f.rows[:15]:
        def draw(im, y, pos=pos, who=who, score=score, thru=thru):
            ink(im, 2, y + 2, pos, "b12", GOLD)
            t = thru if len(thru) <= 5 else ""
            right(im, W - 2, y + 2, t, "b11", GREY)
            xr = W - 24 if f.lg == "PGA" else W - 2
            right(im, xr, y + 2, score, "b13", RED if score.startswith("-") else WHITE)
            ink(im, 22, y + 2, cut(who.upper(), xr - 26 - width(score, "b13"), "b13"), "b13", WHITE)
        out.append(draw)
    return out


# ---------------------------------------------------------------- the bottom line
def strip_game(app, im, x, g, now):
    """Draws one game at x (im None = only measure).  Gives back the width."""
    f, y, x0 = "b13", 2, x

    def w(t, c, gap):
        nonlocal x
        if im is not None:
            ink(im, x, y, t, f, c)
        x += width(t, f) + gap
    ca, ch = team_rgb(g.a.color, g.a.alt), team_rgb(g.h.color, g.h.alt)
    if g.state == "in":
        if im is not None:
            rect(im, x, y + 3, 3, 3, RED)                      # the live marker
        x += 6
    ra = "#%d " % g.a.rank if g.a.rank <= 25 else ""
    rh = "#%d " % g.h.rank if g.h.rank <= 25 else ""
    if g.state == "pre":
        w(ra + g.a.abbr, ca, 4)
        w("AT", GREY, 4)
        w(rh + g.h.abbr, ch, 5)
        w(when_text(app, g, now), GREY, 16)
    else:
        la, lh = lost(g)
        w(ra + g.a.abbr, ca, 4)
        w(g.a.score, GREY if la else WHITE, 8)
        w(rh + g.h.abbr, ch, 4)
        w(g.h.score, GREY if lh else WHITE, 7)
        if g.state == "post":
            w(g.off or "FINAL", GREY, 16)
        else:
            w(" ".join(t for t in status(g) if t), GREEN, 16)
    return x - x0


def _strip_part(app, what, now, segs, text):
    """One part of the bottom line: its pieces, added to segs."""
    if what == "weather" and app.wx:
        wx = app.wx
        d = wx["days"]

        def pic(code):
            segs.append((14, lambda im, x: paste_icon(im, tp_data.wx_kind(code), x, 0, 12)))
        text(app.cfg.get("town", "").upper(), GOLD)
        pic(wx["code"])
        text("%d°  FEELS %d°" % (wx["temp"], wx["feels"]), WHITE)
        text(tp_data.WX.get(wx["code"], ""), WHITE)
        if d:
            text("HIGH %d  LOW %d" % (d[0][2], d[0][3]), GREY)
        if wx.get("snow"):
            text("SNOW NOW" if wx["snow"] == "NOW" else "SNOW AROUND " + wx["snow"], ICE)
        if len(wx.get("sun") or ()) == 2 and wx["sun"][1]:
            text("SUNSET " + wx["sun"][1], GOLD, 14)
        for x in d[1:5]:
            pic(x[1])
            text("%s %d/%d" % (x[0], x[2], x[3]), WHITE, 14)
    elif what == "stocks":
        qs = app.stock_list()
        if qs:
            text("STOCKS" if any(q["open"] for q in qs) else "STOCKS AT THE CLOSE", GOLD, 9)
        for q in qs:
            p, c = _change(q["pct"])
            text(q["name"], WHITE, 5)
            text(tp_data.price_text(q["price"]), (225, 225, 225), 5)
            if p:
                segs.append((9, lambda im, x, p=p, c=c: _arrow(im, x, 5, p > 0, c)))
            text(tp_data.pct_text(p), c, 16)
    elif what == "news":
        for h, who, kind in app.news_items()[:10]:
            if who:
                text(paper(who), GOLD, 6)
            text(h.upper(), (215, 215, 215), 20)
    elif what in ("scores", "live"):
        for lg, games in app.strip_games(what, now):
            text(lg, GOLD, 8)
            for g in games:
                segs.append((strip_game(app, None, 0, g, now), lambda im, x, g=g: strip_game(app, im, x, g, now)))
        if app.cfg.get("news"):
            for t, h in app.headlines()[:3]:
                text(short_name(t), team_rgb(t[4], t[5]), 5)
                text(h.upper(), (205, 205, 205), 18)


def build_strip(app):
    """The whole bottom line as one long picture, so scrolling it is just sliding a window along."""
    now, segs = time.time(), []
    parts = [p for p in app.cfg.get("bots") or [] if p != "clock"] or ["scores"]   # (still needed under my team's game)

    def text(t, c, gap=10):
        segs.append((width(t, "b13") + gap, lambda im, x: ink(im, x, 2, t, "b13", c)))
    for n, what in enumerate(parts):
        if n and segs:
            segs.append((14, lambda im, x: rect(im, x + 4, 5, 4, 4, app.accent or LINE)))   # a small square between parts
        _strip_part(app, what, now, segs, text)
    total = sum(s[0] for s in segs)
    if not total:
        return None
    im = Image.new("RGB", (total, 13))
    x = 0
    for w, draw in segs:
        draw(im, x)
        x += w
    return im


def bottom(app, im, strip, scroll):
    rect(im, 0, BOT_Y - 1, W, H - BOT_Y + 1, (0, 0, 0))
    rect(im, 0, BOT_Y - 1, W, 1, app.accent or LINE)
    if strip is None or app.cfg.get("bots") == ["clock"]:
        t = app.local()
        center(im, 54, "%s %s %d   %s" % (DAYS[t[6]], MONTHS[t[1] - 1], t[2], clock_text(t)), "b13", GREY)
        return
    im.paste(strip, (W - int(scroll) % (strip.width + W), 52))


# ---------------------------------------------------------------- clock, weather
def clock(app, note="", low=False):
    im = blank()
    t = app.local()
    ck = "%d:%02d" % (t[3] % 12 or 12, t[4])
    ap = "AM" if t[3] < 12 else "PM"
    f = "o24" if low else "o32"
    w = width(ck, f) + 4 + width(ap, "b14")
    y = 6 if low else 9
    x = (W - w) // 2
    x += ink(im, x, y, ck, f, WHITE) + 4
    ink(im, x, y + cap(f) - cap("b14"), ap, "b14", GREY)
    center(im, 36 if low else 42, "%s %s %d" % (DAYS[t[6]], MONTHS[t[1] - 1], t[2]), "b14" if low else "b16", GOLD)
    if note and not low:
        center(im, 55, note, "b11", GREY)
    return im


def _mins(hm):
    try:
        h, rest = hm.split(":")
        return (int(h) % 12 + (12 if hm.endswith("PM") else 0)) * 60 + int(rest[:2])
    except ValueError:
        return 0


def weather(app, wx, town, low=False):
    im = blank()
    header(im, app, town.upper() or "WEATHER")
    if not wx:
        a, b = ("GETTING THE WEATHER", "") if app.cfg["places"] else ("SET YOUR TOWN", "ON THE PHONE PAGE")
        center(im, 24, a, "b15", GREY)
        center(im, 38, b, "b13", GREY)
        return im
    paste_icon(im, tp_data.wx_kind(wx["code"]), 1, 11, 25)
    tc = ICE if wx["temp"] <= 32 else WHITE if wx["temp"] < 85 else ORANGE
    w = ink(im, 30, 13, str(wx["temp"]), "o24", tc)
    d = ImageDraw.Draw(im)
    d.ellipse((31 + w, 12, 35 + w, 16), outline=tc)
    days = wx["days"]
    if days:
        right(im, W - 1, 13, "HIGH %d" % days[0][2], "b12", ORANGE)
        right(im, W - 1, 23, "LOW %d" % days[0][3], "b12", BLUE)
    lines = [(tp_data.WX.get(wx["code"], ""), WHITE), ("FEELS LIKE %d" % wx["feels"], GREY)]
    if wx.get("snow"):
        lines.append(("SNOW NOW" if wx["snow"] == "NOW" else "SNOW AROUND " + wx["snow"], ICE))
    sun = wx.get("sun") or ()
    if len(sun) == 2 and sun[0]:
        t = app.local()
        n = t[3] * 60 + t[4]
        lines.append(("SUNRISE " + sun[0], GOLD) if n < _mins(sun[0]) or n > _mins(sun[1]) else ("SUNSET " + sun[1], GOLD))
    a = lines[int(time.time() / 3) % len(lines)]
    if low:
        center(im, 39, a[0], "b13", a[1])
        return im
    center(im, 36, a[0], "b12", a[1])
    rect(im, 0, 46, W, 1, LINE)
    for i, x in enumerate(days[1:4]):                    # the next three days
        x0 = i * 43
        paste_icon(im, tp_data.wx_kind(x[1]), x0, 49, 14)
        ink(im, x0 + 16, 48, x[0], "b10", GOLD)
        ink(im, x0 + 16, 57, "%d/%d" % (x[2], x[3]), "b10", WHITE)
    return im


# ---------------------------------------------------------------- stocks and news
def _arrow(im, x, y, up, c):
    """A little triangle, 7 dots wide: up for a gain, down for a loss."""
    for k in range(4):
        rect(im, x + 3 - k, y + (k if up else 3 - k), 1 + 2 * k, 1, c)


def _change(pct):
    p = round(pct, 2)
    return p, GREEN if p > 0 else RED if p < 0 else GREY


def stocks(app, syms):
    """Up to three prices: name, price, and today's change in green or red."""
    im = blank()
    qs = [app.quotes[s] for s in syms if s in app.quotes][:3]
    opened = any(q["open"] for q in qs)
    header(im, app, "STOCKS", clock=opened or not qs)
    if not qs:
        center(im, 28, "GETTING PRICES", "b15", GREY)
        return im
    if not opened:
        right(im, W - 1, 1, "CLOSED", TOP, GREY)
    y = 15 + (3 - len(qs)) * 8
    for q in qs:
        p, c = _change(q["pct"])
        t = tp_data.pct_text(p)
        right(im, W - 1, y, t, "b14", c)
        x = W - 1 - width(t, "b14") - 10
        if p:
            _arrow(im, x, y + 3, p > 0, c)
        price = tp_data.price_text(q["price"])
        right(im, x - 4, y, price, "b14", (225, 225, 225))
        room = x - 4 - width(price, "b14") - 5
        f = biggest(q["name"], room, ("b14", "b13", "b12", "b11", "b10", "s10"))
        ink(im, 1, y + cap("b14") - cap(f), cut(q["name"], room, f), f, WHITE)
        y += 17
    return im


# The smallest dot letters are hard to read in lower case, so they are not used here.
HEAD_SIZES = (("h14", 14), ("h12", 12), ("h10", 10))


def headline_fits(text):
    """True when the whole headline can be read on the screen at once."""
    f, ls, p = fit_lines(text, 124, 50, HEAD_SIZES)
    return (len(ls) - 1) * p + cap(f) + 2 <= 50 and " ".join(ls) == " ".join(text.split())


@functools.lru_cache(maxsize=64)
def _headline_words(text):
    """A headline too long for the screen: as many whole words as fit, then three dots."""
    if headline_fits(text):
        return text
    words = text.split()
    while len(words) > 1 and not headline_fits(" ".join(words).rstrip(" ,;:-") + "..."):
        words.pop()
    return " ".join(words).rstrip(" ,;:-") + "..."


def paper(who):
    """Whose headline it is, as short as it can be said: THE WALL STREET JOURNAL -> WALL STREET JOURNAL"""
    who = " ".join(who.upper().split())
    return who[4:] if who.startswith("THE ") and len(who) > 12 else who


def headline(app, item):
    """One news headline in the biggest letters that fit, with whose it is in the corner."""
    text, who, kind = item
    im = blank()
    label = tp_data.NEWS.get(kind, ("", "NEWS"))[1]
    who = paper(who)
    if who and label != "NEWS" and width(who, "b10") > W - 8 - width(label, TOP):
        label = label.replace(" NEWS", "")                # BUSINESS NEWS -> BUSINESS, to leave the paper's name whole
    header(im, app, label, (255, 95, 95), clock=False)
    room = W - 8 - width(label, TOP)
    if who:
        f = biggest(who, room, (TOP, "b11", "b10", "s10"))
        right(im, W - 1, 1 + cap(TOP) - cap(f), cut(who, room, f), f, GREY)
    rect(im, 0, 11, W, 1, (70, 28, 28))
    block(im, _headline_words(text), WHITE, 2, 14, 126, 64, sizes=HEAD_SIZES)
    return im


# ---------------------------------------------------------------- words
def trivia(app, q, answer=False, low=False):
    im = blank()
    bottom_y = 50 if low else 63
    if answer:
        header(im, app, "ANSWER", GREY, clock=False)
        block(im, q[2], GREEN, 3, 13, 125, bottom_y)
    else:
        header(im, app, "TRIVIA - " + q[0].upper(), BLUE, clock=False)
        block(im, q[1], WHITE, 2, 13, 126, bottom_y)
    return im


def trivia_fits(q):
    f, ls, p = fit_lines(q[1], 124, 37)
    return f != "h8" and not ls[-1].endswith("...")


def history(app, h):
    im = blank()
    header(im, app, "ON THIS DAY", BLUE, clock=False)
    right(im, W - 2, 1, h[0], "b12", GOLD)
    block(im, h[1], WHITE, 2, 13, 126, 63)
    return im


def note(app, text):
    im = blank()
    block(im, text.upper() if len(text) < 60 else text, GOLD, 3, 3, 125, 62)
    return im


def warn(app, w, el):
    im = blank()
    if el > 2 or int(el * 4) & 1 == 0:
        frame(im, RED, 2)
    center(im, 5, "WEATHER WARNING", "b13", GOLD)
    block(im, w[0], WHITE, 5, 16, 123, 50 if w[1] else 60)
    if w[1]:
        center(im, 52, "UNTIL " + w[1], "b12", GREY)
    return im


def message(app, lines):
    """[(words, colour), ...]"""
    im = blank()
    y = (H - len(lines) * 16) // 2 + 2
    for t, c in lines:
        f = biggest(t, 124, ("b18", "b16", "b14", "b12", "b11", "h8"))
        center(im, y + (12 - cap(f)) // 2, cut(t, 126, f), f, c)
        y += 16
    return im


def _qr_right(im, text):
    q = qr(text)
    im.paste(q, (W - q.width - 1, (H - q.height) // 2))
    return W - q.width - 4


def link(app, ip, pin="", port=80):
    """The phone page's address, PIN, and a code to scan."""
    im = blank()
    x = _qr_right(im, "http://" + ip + ("" if port == 80 else ":%d" % port))
    ink(im, 2, 2, "PHONE PAGE", "b13", GOLD)
    ink(im, 2, 15, "SCAN OR OPEN", "b11", GREY)
    k = ip.find(".", ip.find(".") + 1) + 1
    if width(ip, "b13") <= x - 2:
        ink(im, 2, 28, ip, "b13", WHITE)
    else:
        ink(im, 2, 26, ip[:k], "b14", WHITE)
        ink(im, 2, 38, ip[k:], "b14", WHITE)
    if pin:
        ink(im, 2, 52, "PIN " + pin, "b14", GOLD)
    return im


def setup(app, name, ip, pw="", lost_wifi=False, el=0):
    """Two pages that take turns: join the ticker's own Wi-Fi (with a code to scan), then open its page."""
    im = blank()
    second = el % 16 >= 10
    if second:
        x = _qr_right(im, "http://" + ip)
        ink(im, 2, 2, "STEP 2", "b14", GOLD)
        ink(im, 2, 16, "THEN SCAN", "b12", WHITE)
        ink(im, 2, 27, "OR OPEN", "b12", WHITE)
        k = ip.find(".", ip.find(".") + 1) + 1
        ink(im, 2, 40, ip[:k], "b13", ICE)
        ink(im, 2, 51, ip[k:], "b13", ICE)
        return im
    x = _qr_right(im, "WIFI:T:%s;S:%s;%s;" % ("WPA" if pw else "nopass", name, "P:%s;" % pw if pw else ""))
    if lost_wifi and el % 5 < 2.5:
        ink(im, 2, 2, "NO WI-FI", "b14", RED)
        ink(im, 2, 14, "FOUND HERE", biggest("FOUND HERE", x - 2, ("b13", "s13", "s12", "s11")), RED)
    else:
        ink(im, 2, 2, "WI-FI SETUP", biggest("WI-FI SETUP", x - 2, ("b13", "s13", "s12", "s11")), GOLD)
        ink(im, 2, 14, "SCAN, OR JOIN", biggest("SCAN, OR JOIN", x - 2, ("b11", "s12", "s11", "s10")), GREY)
    a, _, b = name.partition("-")
    ink(im, 2, 27, a, biggest(a, x - 2, ("b13", "s13", "s12", "s11", "s10")), WHITE)
    ink(im, 2, 37, "-" + b if b else "", "b13", WHITE)
    if pw:
        t = pw[:4] + " TWICE" if pw[:4] == pw[4:] else pw
        ink(im, 2, 51, t, biggest(t, x - 2, ("b12", "b11", "s12", "s11", "s10")), GOLD)
    else:
        ink(im, 2, 51, "ON YOUR PHONE", biggest("ON YOUR PHONE", x - 2, ("b12", "b11", "s12", "s11", "s10")), GREY)
    return im


# ---------------------------------------------------------------- big moments
class Alert:
    """word "TOUCHDOWN", who "LIONS", line "DET 21  GB 14", kind: td fg goal homer buzzer win upset plain"""
    def __init__(self, word, who, line, color, kind="plain", side=None, lg="NFL", color2=None):
        self.word, self.who, self.line, self.color, self.kind = word, who, line, color, kind
        self.side, self.lg, self.color2 = side, lg, color2 or WHITE
        self.seed = random.random()


def alert_card(app, al, el):
    """The still picture an alert ends on: logo, what happened, the score."""
    im = blank()
    on = el > 1.5 or int(el * 4) & 1 == 0
    if al.side is not None and app.cfg.get("logos", True):
        app.logos.draw(im, al.lg, al.side, 3, 32, 44, 48)
        x0, x1 = 49, 124
    else:
        x0, x1 = 4, 124
    if on:
        frame(im, al.color, 2)
        w = al.word.split(" ")
        if width(al.word, "b16") > x1 - x0 and len(w) > 1:
            center(im, 6, w[0], biggest(w[0], x1 - x0, ("b20", "b18", "b16", "b14")), WHITE, x0, x1)
            t = " ".join(w[1:])
            center(im, 21, t, biggest(t, x1 - x0, ("b20", "b18", "b16", "b14")), WHITE, x0, x1)
            y = 37
        else:
            f = biggest(al.word, x1 - x0, ("b24", "b22", "b20", "b18", "b16", "b14", "b12"))
            center(im, 9, al.word, f, WHITE, x0, x1)
            y = 31
    else:
        y = 37 if width(al.word, "b16") > x1 - x0 else 31
    center(im, y, al.who, biggest(al.who, x1 - x0, ("b18", "b16", "b14", "b12", "b11", "b10", "s10")), al.color, x0, x1)
    center(im, 50, al.line, biggest(al.line, x1 - x0, ("b14", "b13", "b12", "b11", "b10", "s10")), WHITE, x0, x1)
    return im


def _word(im, text, k, c=WHITE, y=32):
    """The big word, growing from nothing (k 0..1) and overshooting a little."""
    f = biggest(text, 122, ["b%d" % n for n in range(40, 12, -2)])
    m, w, cp = mask(text, f)
    m = m.crop((0, 0, w + 1, cp + 9))
    s = .3 + .7 * k + .18 * math.sin(math.pi * min(1, k))
    if s < .98 or s > 1.02:
        m = m.resize((max(1, int(m.width * s)), max(1, int(m.height * s))), Image.BILINEAR)
    x, yy = (W - m.width) // 2, int(y - m.height / 2)
    for dx, dy in ((1, 1), (-1, -1), (1, -1), (-1, 1), (0, 1), (0, -1), (1, 0), (-1, 0)):
        im.paste((0, 0, 0), (x + dx, yy + dy), m)
    im.paste(c, (x, yy), m)


def _stripes(im, t, c1, c2):
    d = ImageDraw.Draw(im)
    o = int(t * 60) % 32
    for x in range(-64 - 32 + o, W + 32, 32):
        d.polygon([(x + 64, 0), (x + 80, 0), (x + 16, 64), (x, 64)], fill=c1)
        d.polygon([(x + 80, 0), (x + 96, 0), (x + 32, 64), (x + 16, 64)], fill=c2)


def _rays(im, t, c1, c2):
    d = ImageDraw.Draw(im)
    for i in range(16):
        a, b = i * math.pi / 8 + t * .7, (i + 1) * math.pi / 8 + t * .7
        d.polygon([(64, 32), (64 + 90 * math.cos(a), 32 + 90 * math.sin(a)), (64 + 90 * math.cos(b), 32 + 90 * math.sin(b))],
                  fill=c1 if i & 1 else c2)


def _confetti(im, t, cols, seed, n=70):
    r = random.Random(seed)
    for _ in range(n):
        x, sp, ph, c = r.random() * W, 18 + r.random() * 34, r.random() * 80, cols[int(r.random() * len(cols))]
        y = (ph + t * sp) % 76 - 6
        xx = x + 4 * math.sin(t * 3 + ph)
        rect(im, xx, y, 2, 1 + int(t * 6 + ph) % 2, c)


ANIM = 3.4            # seconds of movement before the still picture


def alert(app, al, el):
    """Big moments: movement first (team colours, the logo flying in, the word), then the score."""
    if al.kind == "plain" or not app.cfg.get("anim", True) or el > ANIM:
        return alert_card(app, al, el - ANIM if al.kind != "plain" and app.cfg.get("anim", True) else el)
    im = blank()
    c1, c2 = scale(al.color, .62), scale(al.color2, .32)
    lo = app.logos.get(al.lg, al.side, 60, 60) if al.side is not None and app.cfg.get("logos", True) else None

    def logo(k, cx=64, cy=32):                               # k = size, 1 = the whole height of the panel
        if lo is None or k <= .05:
            return
        z = lo.resize((max(1, int(lo.width * k)), max(1, int(lo.height * k))), Image.BILINEAR)
        im.paste(z, (int(cx - z.width / 2), int(cy - z.height / 2)), z)
    t = el
    if al.kind in ("goal", "homer") and al.kind == "goal":     # the goal lamp: red beams going round
        _rays(im, t * 3.2, (150, 0, 0), (25, 0, 0))
    elif al.kind == "homer":                                   # the ball leaves the park, then fireworks
        d = ImageDraw.Draw(im)
        if t < 1.3:
            k = t / 1.3
            for j in range(9):
                kk = k - j * .025
                if kk > 0:
                    x, y = 4 + kk * 118, 56 - 130 * kk * (1 - kk) - kk * 22
                    r = 3 if j == 0 else 1
                    d.ellipse((x - r, y - r, x + r, y + r), fill=WHITE if j == 0 else (150 - j * 14,) * 3)
            rect(im, 0, 61, W, 3, (20, 110, 40))
            return im
        r = random.Random(al.seed)
        for i in range(7):
            cx, cy, t0 = r.random() * W, r.random() * 44, 1.2 + i * .28
            a = t - t0
            if 0 < a < 1:
                for j in range(14):
                    an = j * math.pi / 7
                    x, y = cx + math.cos(an) * a * 26, cy + math.sin(an) * a * 26 + a * a * 8
                    rect(im, x, y, 2, 2, scale(al.color if j & 1 else GOLD, 1 - a * .8))
        t -= 1.0
    elif al.kind == "buzzer":                                  # the backboard lights up
        k = int(t * 8) & 1
        frame(im, RED if k else (90, 0, 0), 3)
        rect(im, 40, 8, 48, 1, WHITE), rect(im, 40, 40, 49, 1, WHITE), rect(im, 40, 8, 1, 33, WHITE), rect(im, 88, 8, 1, 33, WHITE)
    elif al.kind == "win":
        _rays(im, t * .8, scale(al.color, .42), scale(al.color2, .12))
    elif al.kind == "upset":
        _stripes(im, t, (150, 0, 0), (35, 0, 0))
    else:
        _stripes(im, t, c1, c2)
    if t < 1.5 and lo is not None and al.kind != "upset":
        logo(1.9 - .9 * min(1, t / .35) if t < .35 else 1 + .05 * math.sin(t * 9))
    else:
        if lo is not None and al.kind != "upset":
            m = Image.new("L", (W, H), 140)
            logo(1)
            im.paste((0, 0, 0), (0, 0), m)
        k = min(1, (t - 1.5) / .3) if lo is not None and al.kind != "upset" else min(1, t / .3)
        flash = WHITE if int(t * 7) & 1 or t < 1.8 else GOLD
        _word(im, al.word, k, flash)
    if al.kind == "win":
        _confetti(im, t, [al.color, al.color2, WHITE, GOLD], al.seed)
    return im


# ---------------------------------------------------------------- are the panels wired right?
def panel_test(app, el):
    """A frame round both panels, LEFT and RIGHT, the three colours by name, a moving bar, and corner marks."""
    im = blank()
    if int(el) % 12 >= 8:                                # whole panels in one colour: dead dots and wrong colours show up
        c = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (110, 110, 110))[int(el) % 4]
        rect(im, 0, 0, W, H, c)
        return im
    for x0, t in ((0, "LEFT"), (64, "RIGHT")):
        d = ImageDraw.Draw(im)
        d.rectangle((x0, 0, x0 + 63, 63), outline=(90, 90, 90))
        d.polygon([(x0 + 2, 2), (x0 + 12, 2), (x0 + 2, 12)], fill=GOLD)
        center(im, 6, t, "b16", WHITE, x0, x0 + 64)
        for i, (n, c) in enumerate((("RED", (255, 0, 0)), ("GREEN", (0, 255, 0)), ("BLUE", (0, 0, 255)))):
            center(im, 22 + i * 12, n, "b13", c, x0, x0 + 64)
    rect(im, int(el * 30) % W, 58, 2, 4, WHITE)
    return im
