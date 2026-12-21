# Pi holder (print list)

![preview](preview.png)

| Print | How many per ticker | Size | Time and plastic (about) |
| --- | --- | --- | --- |
| `hole-gauge.stl` | 1, first ticker only | 86 x 102 x 0.8 mm | minutes |
| `pi-bracket.stl` | 1 | 86 x 102 x 14 mm | 25 cm3 solid, about 20 g |
| `seam-clip.stl` | optional | 32 x 13 x 6 mm | tiny |

K1C, PLA or PETG, 0.20 mm, 4 walls, 30% infill, flat side down, **no supports**.

**The bracket replaces the center plate** that joins the two panels now: same four M3 screws, same holes. The Pi then sits on four 10 mm posts over
an open window, so the short ribbon between the panels and the power leads pass underneath. The seam clip is only for a ticker without the bracket
(or for another pair of posts); the bracket already does its job.

## Order
1. Hold `hole-gauge` against the backs of the panels. All four seam posts should line up, and the ribbon sockets should fall inside the window.
2. Plug in the short ribbon and the panel power leads.
3. Screw the bracket on with the four M3 screws from the old center plate, "USB END" up. (The two top screws end up under the Pi, so this comes first.)
4. Pi on the posts with four M2.5 x 6 or x 8 screws, USB sockets at the "USB END". They cut their own thread.
5. Bonnet onto the Pi. Zip-tie the leads to the slots in the side rails.

## Checked and not checked
- **Checked:** the four panel holes, from Andrew's own fit test on Dec 18 (0.57 in across the seam, 3.46 in up and down). Pi 3B+ holes: 58 x 49 mm.
- **Not checked:** where the ribbon sockets sit and how tall their plugs are. Waveshare's drawing could not be opened from here. The window is 72 x 47 mm, and there
  are 14 mm between the panel posts and the Pi. That is what the gauge is for.
- **Depth:** Pi, bonnet and ribbon plug stand about 43 mm (1.7 in) behind the panels' posts (estimate). A frame made from 1x2 is only 38 mm deep in all, so the
  Pi will stick out of the back. Either leave the back open, or add a deeper strip behind the frame. `standoff` in the .scad can go down to about 5 mm
  if the ribbon plugs leave room.

Change anything at the top of `pi-mount.scad` (OpenSCAD) and export again with the commands written there.
