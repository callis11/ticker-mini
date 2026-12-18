# The board turns each downloaded logo into a .lg file with faded edges blended onto black; check it against
# the same blend done by a desk computer's picture library, then draw one and look for stray bright dots.
import sys, os, json
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import tk_logo
want = json.load(open("logos/want.json"))
for name in ("nfl_sf", "nfl_lar", "rgb_test"):
    ok = tk_logo.png_to_lg("logos/%s.png" % name, "logos/%s.lg" % name)
    d = open("logos/%s.lg" % name, "rb").read()
    got = list(d[4:])
    bad = sum(1 for a, b in zip(got, want[name]) if a != b)
    print(name, "converted:", ok, "| size", d[0], "x", d[1], "| colour values different from the desk computer's blend:", bad)
    assert ok and d[0] == 20 and d[1] == 20 and bad == 0
import tk_gfx
g = tk_gfx.Gfx(); g.level = 256; g.clear()
assert g.logo("logos/nfl_sf.lg", 2, 9)
fb = g.fb
# a stray dot = a lit pixel where the logo is not drawn at all (outside its 20x20 box): must be none
stray = sum(1 for y in range(64) for x in range(128) if not (2 <= x < 22 and 9 <= y < 29) and any(fb[(y * 128 + x) * 4 + i] for i in range(3)))
print("lit dots outside the logo:", stray); assert stray == 0
os.remove("logos/rgb_test.lg")
print("logo checks passed")
