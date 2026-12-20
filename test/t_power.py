# The power limiter: a mostly-dark screen goes out untouched; a full white screen on a 3 A charger is turned down
# until its light fits in 3 A; with "no limit" nothing changes.
import sys, os
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import tk_gfx
g = tk_gfx.Gfx(); g.tone = 0; g.level = 256
def amps(g):
    return tk_gfx._load(g.fb, len(g.fb), tk_gfx._LUT) / tk_gfx._FULL * tk_gfx.FULL_A + tk_gfx.BOARD_A
# a score screen: two logo-sized coloured blocks and some white text
g.amps = 3; g.clear(); g.rect(0, 10, 48, 48, (200, 30, 40)); g.rect(80, 10, 48, 48, (30, 80, 200)); g.ftext("118", 50, 12, (255, 255, 255), "d18")
before = bytes(g.fb); g.show()
print("score screen: %.2f A, touched: %s" % (amps(g), bytes(g.fb) != before)); assert bytes(g.fb) == before and g.lim == 256
# full white
g.clear(); g.rect(0, 0, 128, 64, (255, 255, 255)); g.show()
a = amps(g); print("full white on 3 A: %.2f A after the limiter (limit %d/256)" % (a, g.lim)); assert a <= 3.0 and g.lim < 256
# back to dark: comes back up gently, not in one jump
g.clear(); g.show(); l1 = g.lim; g.clear(); g.show(); print("recovering:", l1, "->", g.lim); assert l1 < g.lim <= l1 + 3
g.amps = 0; g.lim = 256; g.clear(); g.rect(0, 0, 128, 64, (255, 255, 255)); g.show()
assert g.fb[0] == 255; print("no limit: full white untouched")
print("power checks passed")
