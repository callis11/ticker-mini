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

# Unpacking a 96-dot picture needs a 32 KB window in one piece. A board that has run for a while seldom has a
# free piece that big, so one is set aside at start-up (reserve) and handed over just before unpacking.
_res = None


def reserve():
    """Set the unpacking block aside (again). Harmless if it is already held or memory is short."""
    global _res
    if _res is None:
        gc.collect()
        try:
            _res = bytearray(34 * 1024)           # 32 KB window plus a little room for the unpacker itself
        except MemoryError:
            _res = None


def _release():
    global _res
    _res = None
    gc.collect()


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
    try:
        return await _convert(src, dst, size)
    finally:
        reserve()                                 # take the unpacking block back, whatever happened


async def _convert(src, dst, size):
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
    z = b"".join(idat)[2:]                     # the picture data without its 2-byte zlib header
    idat = None
    gc.collect()
    # 1. find the logo inside its see-through border (a first read of the picture, nothing kept)
    try:
        x0, y0, x1, y1 = await _box(z, w, h, ctype, bpp, pal, trns)
    finally:
        reserve()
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
    out = bytearray(4 + size * size * 3)
    out[0] = size
    out[1] = size
    ox = (size - tw) // 2
    oy = (size - th) // 2
    # 2. read it again and shrink as the rows go by: each target dot is the coverage-weighted average of the
    #    source dots it covers. Only two target rows are added up at a time, so very little memory is needed.
    n = tw * 5                                    # per target dot: red, green, blue (pre-blended), see-through, weight
    hrow = array("i", bytes(n * 4))
    ra = array("i", bytes(n * 4))                 # target row "cur"
    rb = array("i", bytes(n * 4))                 # target row "cur + 1"
    cur = 0
    y = 0
    for line in _rows(z, w, h, ctype, bpp, pal, trns):
        if y < y0 or y > y1:
            y += 1
            continue
        j = y - y0
        y += 1
        while yw[j][0][0] > cur:                  # this source row is past target row "cur": that row is done
            _finish(ra, tw, out, size, ox, oy + cur)
            ra, rb = rb, ra
            for k in range(n):
                rb[k] = 0
            cur += 1
        for k in range(n):
            hrow[k] = 0
        o = x0 * 4
        for i in range(bw):
            a = line[o + 3]
            r = line[o] * a >> 8
            g = line[o + 1] * a >> 8
            b = line[o + 2] * a >> 8
            for t, wx in xw[i]:
                q = t * 5
                hrow[q] += r * wx
                hrow[q + 1] += g * wx
                hrow[q + 2] += b * wx
                hrow[q + 3] += a * wx
                hrow[q + 4] += wx
            o += 4
        for t, wy in yw[j]:
            acc = ra if t == cur else rb
            for k in range(n):
                acc[k] += (hrow[k] * wy) >> 8
        if j & 1:
            await asyncio.sleep_ms(0)
    _finish(ra, tw, out, size, ox, oy + cur)
    if cur + 1 < th:
        _finish(rb, tw, out, size, ox, oy + cur + 1)
    z = None
    reserve()
    with open(dst, "wb") as f:
        f.write(out)
    return True


async def _box(z, w, h, ctype, bpp, pal, trns):
    """Where the logo sits inside its see-through border: x0, y0, x1, y1 (x1 is -1 for an empty picture)."""
    x0, y0, x1, y1 = w, h, -1, -1
    y = 0
    for line in _rows(z, w, h, ctype, bpp, pal, trns):
        o = 3
        for x in range(w):
            if line[o] > 8:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                y1 = y
            o += 4
        y += 1
        if y & 1:
            await asyncio.sleep_ms(0)
    gc.collect()
    return x0, y0, x1, y1


def _rows(z, w, h, ctype, bpp, pal, trns):
    """The picture's rows one at a time, each as red, green, blue, see-through per dot."""
    stride = w * bpp
    src = io.BytesIO(z)
    _release()                                    # hand the set-aside block to the unpacker...
    zs = deflate.DeflateIO(src, deflate.RAW, 15)  # ...whose 32 KB window lands in it
    prev = bytearray(stride)
    line = bytearray(stride)
    px = bytearray(w * 4)
    for y in range(h):
        f = zs.read(1)[0]
        got = zs.readinto(line)
        if got != stride:
            raise ValueError("short picture")
        _unfilter(line, prev, f, bpp, stride)
        o = 0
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
        yield px
        prev, line = line, prev
    zs.close()


def _finish(acc, tw, out, size, ox, ty):
    """Turn one added-up target row into finished dots in the .lg picture."""
    if ty >= size:
        return
    for tx in range(tw):
        q = tx * 5
        wt = acc[q + 4]
        if wt <= 0:
            continue
        a = acc[q + 3] // wt
        if a < 24:
            continue
        r = min(255, acc[q] * 256 // (a * wt))     # straight colour = pre-blended average / coverage
        g = min(255, acc[q + 1] * 256 // (a * wt))
        b = min(255, acc[q + 2] * 256 // (a * wt))
        r, g, b = colour(r, g, b, a)
        d = 4 + (ty * size + ox + tx) * 3
        out[d] = r
        out[d + 1] = g
        out[d + 2] = b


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
