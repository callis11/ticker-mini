# Ticker Mini - team logos.
#
# Drawn the way the big bar ticker draws them (it looks far cleaner than hard-edged dots):
#   - ESPN sends the logo at twice the size it will show (96 dots for a 48-dot logo),
#   - the empty see-through border is trimmed off, so the logo fills its box,
#   - it is shrunk smoothly here (each dot is the average of the dots it covers), so curves and details
#     stay and the edge fades into the black screen instead of stepping,
#   - colours are made 25% stronger, and only dark colours (navy, forest green, wine) get a small lift so
#     they do not vanish once the panel is dimmed; near-black stays dark (it cannot show on a black screen).
# The work is spread out (it pauses every couple of rows) so the bottom line keeps scrolling while it runs.
#
# .lg file: width, height, then width*height*3 bytes of red, green, blue. Black means "leave the background".
import gc
import struct
import micropython
import asyncio
from array import array

try:
    import deflate
except ImportError:              # very old firmware: no logos
    deflate = None
import io

MAX = 96                # biggest download it will take (96 x 96 dots, shrunk to 48)


def _weights(n, s, tn):
    """For each of n source dots, the one or two target dots it falls in and how much (out of 256)."""
    out = []
    for i in range(n):
        t0 = int(i / s)
        b = (t0 + 1) * s
        if i + 1 <= b or t0 + 1 >= tn:
            out.append(((min(t0, tn - 1), 256),))
        else:
            w0 = int((b - i) * 256)
            out.append(((t0, w0), (t0 + 1, 256 - w0)))
    return out


def colour(r, g, b, a):
    """One finished dot: straight colour r, g, b at coverage a (0-255) -> what the panel shows."""
    if a < 24:
        return 0, 0, 0
    l = (r * 3 + g * 6 + b) // 10
    r = l + (r - l) * 5 // 4                      # colour 25% stronger, like the big ticker
    g = l + (g - l) * 5 // 4
    b = l + (b - l) * 5 // 4
    r = 0 if r < 0 else 255 if r > 255 else r
    g = 0 if g < 0 else 255 if g > 255 else g
    b = 0 if b < 0 else 255 if b > 255 else b
    m = r if r > g else g
    m = m if m > b else b
    if m < 40:
        return 0, 0, 0                            # near-black: leave the screen dark
    if m < 230:                                   # dark colours a third of the way up to full strength, same hue
        m2 = m + (230 - m) * 35 // 100
        r = r * m2 // m
        g = g * m2 // m
        b = b * m2 // m
    r = r * a // 255                              # the faded edge, blended onto black
    g = g * a // 255
    b = b * a // 255
    if (r if r > g else g if g > b else b) < 10:
        return 0, 0, 0
    return r, g, b


async def png_to_lg(src, dst, size=48):
    """Convert a downloaded PNG into a size x size .lg file. True when it worked."""
    if deflate is None:
        return False
    with open(src, "rb") as f:
        raw = f.read()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    pos = 8
    idat = []
    pal = b""
    trns = b""
    w = h = ctype = depth = 0
    while pos + 8 <= len(raw):
        ln = struct.unpack(">I", raw[pos:pos + 4])[0]
        kind = raw[pos + 4:pos + 8]
        body = raw[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
            if depth != 8 or inter or ctype not in (2, 3, 6) or w > MAX or h > MAX:
                return False
        elif kind == b"PLTE":
            pal = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    raw = None
    bpp = {2: 3, 3: 1, 6: 4}[ctype]
    z = b"".join(idat)
    idat = None
    gc.collect()
    # 1. unpack to red, green, blue, see-through per dot (row by row, so the whole unpacked file is never held)
    px = bytearray(w * h * 4)
    stride = w * bpp
    zs = deflate.DeflateIO(io.BytesIO(z[2:]), deflate.RAW, 15)
    prev = bytearray(stride)
    for y in range(h):
        f = zs.read(1)[0]
        line = bytearray(zs.read(stride))
        _unfilter(line, prev, f, bpp, stride)
        o = y * w * 4
        for x in range(w):
            if ctype == 3:
                i = line[x]
                px[o] = pal[i * 3]
                px[o + 1] = pal[i * 3 + 1]
                px[o + 2] = pal[i * 3 + 2]
                px[o + 3] = trns[i] if i < len(trns) else 255
            else:
                p = x * bpp
                px[o] = line[p]
                px[o + 1] = line[p + 1]
                px[o + 2] = line[p + 2]
                px[o + 3] = line[p + 3] if bpp == 4 else 255
            o += 4
        prev = line
        if y & 1:
            await asyncio.sleep_ms(0)
    zs = z = prev = line = None
    gc.collect()
    # 2. trim the empty border
    x0, y0, x1, y1 = w, h, -1, -1
    for y in range(h):
        o = y * w * 4 + 3
        for x in range(w):
            if px[o] > 8:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                y1 = y
            o += 4
    if x1 < 0:
        return False
    bw = x1 - x0 + 1
    bh = y1 - y0 + 1
    s = max(bw, bh) / size
    if s < 1:
        s = 1.0                                   # never blown up, only shrunk (like the big ticker)
    tw = max(1, min(size, int(bw / s + 0.5)))
    th = max(1, min(size, int(bh / s + 0.5)))
    xw = _weights(bw, s, tw)
    yw = _weights(bh, s, th)
    await asyncio.sleep_ms(0)
    # 3. shrink: each target dot is the coverage-weighted average of the source dots it covers
    acc = array("i", bytes(th * tw * 5 * 4))      # per target dot: red, green, blue (pre-blended), see-through, weight
    hrow = array("i", bytes(tw * 5 * 4))
    for j in range(bh):
        for k in range(tw * 5):
            hrow[k] = 0
        o = ((y0 + j) * w + x0) * 4
        for i in range(bw):
            a = px[o + 3]
            r = px[o] * a >> 8
            g = px[o + 1] * a >> 8
            b = px[o + 2] * a >> 8
            for t, wx in xw[i]:
                q = t * 5
                hrow[q] += r * wx
                hrow[q + 1] += g * wx
                hrow[q + 2] += b * wx
                hrow[q + 3] += a * wx
                hrow[q + 4] += wx
            o += 4
        for t, wy in yw[j]:
            q = t * tw * 5
            for k in range(tw * 5):
                acc[q + k] += (hrow[k] * wy) >> 8
        if j & 1:
            await asyncio.sleep_ms(0)
    px = hrow = None
    gc.collect()
    # 4. finish each dot and centre the logo in its size x size box
    out = bytearray(4 + size * size * 3)
    out[0] = size
    out[1] = size
    ox = (size - tw) // 2
    oy = (size - th) // 2
    for ty in range(th):
        for tx in range(tw):
            q = (ty * tw + tx) * 5
            wt = acc[q + 4]
            if wt <= 0:
                continue
            a = acc[q + 3] // wt
            if a < 24:
                continue
            # straight colour = pre-blended average / coverage
            r = min(255, acc[q] * 256 // (a * wt))
            g = min(255, acc[q + 1] * 256 // (a * wt))
            b = min(255, acc[q + 2] * 256 // (a * wt))
            r, g, b = colour(r, g, b, a)
            d = 4 + ((oy + ty) * size + ox + tx) * 3
            out[d] = r
            out[d + 1] = g
            out[d + 2] = b
        if ty & 3 == 3:
            await asyncio.sleep_ms(0)
    with open(dst, "wb") as f:
        f.write(out)
    return True


def _unfilter(line, prev, f, bpp, n):
    if f == 0:
        return
    for i in range(n):
        a = line[i - bpp] if i >= bpp else 0
        b = prev[i]
        if f == 1:
            line[i] = (line[i] + a) & 255
        elif f == 2:
            line[i] = (line[i] + b) & 255
        elif f == 3:
            line[i] = (line[i] + ((a + b) >> 1)) & 255
        elif f == 4:
            c = prev[i - bpp] if i >= bpp else 0
            p = a + b - c
            pa = abs(p - a)
            pb = abs(p - b)
            pc = abs(p - c)
            line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255


@micropython.viper
def _blit(fb: ptr8, lg: ptr8, x0: int, y0: int, sw: int, sh: int):
    w = int(lg[0])
    h = int(lg[1])
    yy = 0
    while yy < h:
        y = y0 + yy
        if 0 <= y < sh:
            xx = 0
            while xx < w:
                x = x0 + xx
                s = 4 + (yy * w + xx) * 3
                r = int(lg[s])
                g = int(lg[s + 1])
                b = int(lg[s + 2])
                if (r | g | b) and 0 <= x < sw:
                    d = (y * sw + x) * 4             # the screen picture is blue, green, red, spare per dot
                    fb[d] = b
                    fb[d + 1] = g
                    fb[d + 2] = r
                xx += 1
        yy += 1


def blit(fb, lg, x, y, sw, sh):
    _blit(fb, lg, x, y, sw, sh)
