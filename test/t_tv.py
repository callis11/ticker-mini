# Channel names are shortened the way TV listings do, never chopped mid-word.
import sys, os
RIG = os.getenv("RIG"); MINI = os.getenv("MINI")
sys.path.insert(0, MINI); sys.path.insert(0, RIG + "/shim")
import tk_gfx, tk_screens as scr
g = tk_gfx.Gfx()
for room in (32, 48):
  print("room", room)
  for tv in ("NBA League Pass", "FOX", "ESPN", "NFL Network", "Big Ten Network", "Prime Video", "NBC Sports Chicago", "FanDuel SN Detroit", "Peacock"):
    t = scr.tv_name(g, tv, room)
    print("  %-20s -> %-12s %d dots" % (tv, t, g.fwidth(t, "h8")))
    assert g.fwidth(t, "h8") <= room and (t == "" or " " in tv.upper() or t == tv.upper() or len(t) <= 5)
  assert scr.tv_name(g, "NBA League Pass", room) in ("LEAGUE PASS", "LG PASS", "NBA LP")
  assert scr.tv_name(g, "FOX", room) == "FOX"
print("channel name checks passed")
