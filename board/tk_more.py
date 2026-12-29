# Ticker Mini - what 2.16 added (the things that came over from the Pi version, and looking after the board's storage).
# They are here, not in main.py, on purpose: main.py is the biggest thing the board has to take in when it starts, and
# that moment is when memory is tightest.  Measured on the desk build (64-bit, so about twice the board's numbers):
# 2.15 starts in 370 KB; with all of this inside main.py it took 398 KB, kept apart 381 KB (372 against 368 in the order
# the board itself loads things).  Each function takes the App as `app`.
import os
import time

import tk_data
import tk_screens as scr
from tk_gfx import GOLD


def in_season(app, t, now=None):
    """Is this one of 'my' teams worth a line on the My Teams screen just now: playing, a game within five weeks, or
    one in the last four days.  A team whose season is over is left off until it has a game again (Andrew, of
    Michigan State football with no bowl: "we dont need to see it until august unless they are in a bowl").  Five
    weeks, not "any game": next season's opener can be on the schedule months ahead."""
    now = now or time.time()
    gm = app.my_game(t)
    if gm is not None:
        if gm.state == "in":
            return True
        if gm.state == "pre" and (not gm.when or now - 3 * 3600 < gm.when < now + 35 * 86400):
            return True
        if gm.state == "post" and 0 <= now - gm.when < 4 * 86400:
            return True
    la = app.last.get(t[0] + t[1])
    return bool(la) and 0 <= now - la.when < 4 * 86400


def teams_now(app):
    """'My' teams that have a record to show and are in season: the lines of the My Teams screen."""
    return [t for t in app.cfg["teams"] if app.tstats.get(t[0] + t[1]) and app.in_season(t)]


def check_close(app):
    """2.16: someone else's game in its last minutes and within one score flashes CLOSE GAME, once.  (My teams' games
    have their own alerts.)  College: games with a ranked team only.  Only games first seen before they got close, so
    switching on mid-evening floods nothing."""
    c = app.cfg
    if not (c.get("close", True) and c["alerts"]):
        return
    mine = set(t[0] + t[1] for t in c["teams"])
    for lg in c["leagues"]:
        for gm in app.boards.get(lg) or ():
            if gm.state != "in" or lg + gm.a.id in mine or lg + gm.h.id in mine:
                continue
            try:
                m = abs(int(gm.a.score) - int(gm.h.score))
            except ValueError:
                continue
            late = tk_data.late_close(lg, gm.detail, m)
            if late and lg in ("CFB", "CBB") and min(gm.a.rank, gm.h.rank) > 25:
                late = False
            step = app.cseen.get(gm.id)
            if step is None:
                app.cseen[gm.id] = 2 if late else 1          # already close when first seen: leave it
            elif step == 1 and late:
                app.cseen[gm.id] = 2
                app.alerts.append(("CLOSE GAME", gm.detail.upper().replace(" - ", " ")[:20],
                                    "%s %s  %s %s" % (gm.a.abbr, gm.a.score, gm.h.abbr, gm.h.score), GOLD))
    if len(app.cseen) > 60:
        app.cseen = {}


# The board's storage is 2 MB and a saved logo takes 8 KB of it.  Until 2.16 every logo ever fetched stayed for good:
# after some weeks of six leagues (college basketball above all) the storage would have filled, and a full board can
# neither save its settings nor take an update (the new files are downloaded next to the old ones first: about
# 260 KB).  So room is kept: when it gets short, logos nobody needs today are cleared away before another is fetched.
FS_LOW = 420            # KB: with less than this free, tidy up before fetching another logo
FS_ROOM = 520           # KB: tidy up until this much is free
FS_MANY = 170           # and never more saved logos than this, whatever the board says is free (belt and braces:
                        # 170 of them are 1.4 MB, which still leaves an update its room on a 2 MB board)


def fs_free(app, fresh=False):
    """Storage free on the board in KB, or None if it cannot be told.  Measuring means the board reads through its
    whole storage, so the answer is kept for 10 minutes unless a fresh one is asked for."""
    now = time.time()
    if fresh or app.fs_kb is None or not 0 <= now - app.fs_t < 600:
        try:
            st = os.statvfs("/")
            kb = st[0] * st[3] // 1024
            app.fs_kb = kb if st[0] > 0 and st[2] > 0 else None
        except Exception:
            app.fs_kb = None
        app.fs_t = now
    return app.fs_kb


def tidy_logos(app, want=None):
    """Clear saved logos away until `want` KB are free (FS_ROOM if not given): first the ones in the other logo size,
    then those of teams in none of the games held now.  Logos of today's games are never touched.  Returns how many
    went.  If the free room cannot be told, the count is kept under 120 logos instead; and past FS_MANY logos, 20 go
    whatever the room."""
    want = want or FS_ROOM
    free = app.fs_free(True)
    have = app.logos_have()
    if free is None:
        over = len(have) - 120
        if over <= 0:
            return 0
        free = want - over * 8                        # as if every logo over 120 were 8 KB too many
    elif len(have) > FS_MANY:
        free = min(free, want - (len(have) - FS_MANY + 20) * 8)
    if free >= want:
        return 0
    tail = "_%d.lg" % scr.LOGO
    need = set()
    for gm in app.logo_order():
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
            app.g.lgs.pop(p, None)
            app.g.no_logo.pop(p, None)
            app.logo_tried.discard(p)
            app.logo_tried.discard(p + "+")
            free += 8
            gone += 1
    if gone:
        print("storage: cleared", gone, "logos not needed today")
        app.fs_free(True)
    return gone


def room_for_logo(app):
    """Called just before a logo is fetched.  False = not now: the storage is short even after tidying up (a badge stands
    in for that logo meanwhile, and it is looked at again in 10 minutes), so the next update always has its room."""
    if not app.confirmed or len(app.logos_have()) < 40:
        # (with only a few logos saved there is nothing worth clearing.  And not in a new version's first two minutes:
        # the old version's files are still kept then, in case it will not start, and they go by themselves)
        return True
    free = app.fs_free()
    if free is None or free < FS_LOW or len(app.logos_have()) > FS_MANY:
        app.tidy_logos()
        free = app.fs_free()
        if free is not None and free < FS_LOW - 100:
            app.due["logo"] = time.time() + 600
            return False
    return True
