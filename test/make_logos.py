# Stand-in team pictures shaped like ESPN's small logos: drawn big and shrunk to 32x32, so their edges fade
# out (see-through pixels), as ESPN's do. Also the answers t_logo.py checks the board's conversion against.
import json
from PIL import Image, ImageDraw
def logo(col, ring, mode):
    big = Image.new("RGBA", (200, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
    d.ellipse((12, 12, 188, 188), fill=ring); d.ellipse((34, 34, 166, 166), fill=col); d.rectangle((88, 50, 112, 150), fill=(255, 220, 60, 255))
    im = big.resize((32, 32), Image.LANCZOS)
    return im if mode == "RGBA" else im.convert("RGB") if mode == "RGB" else im.convert("P", palette=Image.ADAPTIVE, colors=32)
want = {}
for name, col, ring, mode in (("nfl_sf_32", (200, 30, 40, 255), (255, 255, 255, 255), "RGBA"),
                              ("nfl_lar_32", (30, 80, 200, 255), (255, 210, 0, 255), "RGBA"),
                              ("rgb_test", (0, 120, 60, 255), (255, 255, 255, 255), "RGB")):
    im = logo(col, ring, mode); im.save("logos/%s.png" % name)
    px = []
    for r, g, b, a in Image.open("logos/%s.png" % name).convert("RGBA").getdata():
        if a < 110 or max(r, g, b) < 56: px += [0, 0, 0]
        else:
            l = (r * 3 + g * 6 + b) // 10
            q = [max(0, min(255, l + (c - l) * 27 // 20)) for c in (r, g, b)]
            m = max(q)
            if 0 < m < 230: q = [c * 230 // m for c in q]
            px += q
    want[name] = px
    faded = sum(1 for p in im.convert("RGBA").getdata() if 0 < p[3] < 255)
    print(name, mode, "pixels with faded edges:", faded)
json.dump(want, open("logos/want.json", "w"))
