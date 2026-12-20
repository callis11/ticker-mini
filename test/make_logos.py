# Stand-in team pictures shaped like ESPN's small logos: drawn big and downloaded at 96x96 (twice the size shown), so their edges fade
# out (see-through pixels), as ESPN's do. Also the answers t_logo.py checks the board's conversion against.
import json
from PIL import Image, ImageDraw
def logo(col, ring, mode):
    big = Image.new("RGBA", (200, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
    d.ellipse((12, 12, 188, 188), fill=ring); d.ellipse((34, 34, 166, 166), fill=col); d.rectangle((88, 50, 112, 150), fill=(255, 220, 60, 255))
    im = big.resize((96, 96), Image.LANCZOS)
    return im if mode == "RGBA" else im.convert("RGB") if mode == "RGB" else im.convert("P", palette=Image.ADAPTIVE, colors=32)
# The board's shrink, done again here on the desk computer with the same arithmetic (board/tk_logo.py).
import importlib.util, sys, types
sys.modules.setdefault("micropython", types.SimpleNamespace(viper=lambda f: f, native=lambda f: f))
def ref(px, w, h, size=48):
    import math
    al = [px[i][3] for i in range(w * h)]
    xs = [i % w for i in range(w * h) if al[i] > 8]; ys = [i // w for i in range(w * h) if al[i] > 8]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); bw, bh = x1 - x0 + 1, y1 - y0 + 1
    s = max(bw, bh) / size; s = max(s, 1.0)
    tw = max(1, min(size, int(bw / s + 0.5))); th = max(1, min(size, int(bh / s + 0.5)))
    def wts(n, tn):
        out = []
        for i in range(n):
            t0 = int(i / s); b = (t0 + 1) * s
            if i + 1 <= b or t0 + 1 >= tn: out.append(((min(t0, tn - 1), 256),))
            else:
                w0 = int((b - i) * 256); out.append(((t0, w0), (t0 + 1, 256 - w0)))
        return out
    xw, yw = wts(bw, tw), wts(bh, th)
    acc = [0] * (th * tw * 5)
    for j in range(bh):
        hrow = [0] * (tw * 5)
        for i in range(bw):
            r, g, b, a = px[(y0 + j) * w + x0 + i]
            r, g, b = r * a >> 8, g * a >> 8, b * a >> 8
            for t, wx in xw[i]:
                q = t * 5; hrow[q] += r * wx; hrow[q + 1] += g * wx; hrow[q + 2] += b * wx; hrow[q + 3] += a * wx; hrow[q + 4] += wx
        for t, wy in yw[j]:
            q = t * tw * 5
            for k in range(tw * 5): acc[q + k] += (hrow[k] * wy) >> 8


    out = [0] * (size * size * 3); ox, oy = (size - tw) // 2, (size - th) // 2
    for ty in range(th):
        for tx in range(tw):
            q = (ty * tw + tx) * 5; wt = acc[q + 4]
            if wt <= 0: continue
            a = acc[q + 3] // wt
            if a < 24: continue
            c = [min(255, acc[q + k] * 256 // (a * wt)) for k in range(3)]
            c = colour(*c, a)
            d = ((oy + ty) * size + ox + tx) * 3; out[d:d + 3] = c
    return out
def colour(r, g, b, a):
    if a < 24: return 0, 0, 0
    l = (r * 3 + g * 6 + b) // 10
    q = [max(0, min(255, l + (c - l) * 5 // 4)) for c in (r, g, b)]
    m = max(q)
    if m < 40: return 0, 0, 0
    if m < 230:
        m2 = m + (230 - m) * 35 // 100; q = [c * m2 // m for c in q]
    q = [c * a // 255 for c in q]
    return (0, 0, 0) if max(q) < 10 else tuple(q)
want = {}
for name, col, ring, mode in (("nfl_sf_48", (200, 30, 40, 255), (255, 255, 255, 255), "RGBA"),
                              ("nfl_lar_48", (30, 80, 200, 255), (255, 210, 0, 255), "RGBA"),
                              ("rgb_test", (0, 120, 60, 255), (255, 255, 255, 255), "RGB")):
    im = logo(col, ring, mode); im.save("logos/%s.png" % name)
    rgba = Image.open("logos/%s.png" % name).convert("RGBA")
    want[name] = ref(list(rgba.getdata()), rgba.width, rgba.height)
    faded = sum(1 for p in im.convert("RGBA").getdata() if 0 < p[3] < 255)
    print(name, mode, "pixels with faded edges:", faded)
json.dump(want, open("logos/want.json", "w"))
