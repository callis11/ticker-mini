# Ticker Mini - team logos.
#
# ESPN sends a small PNG whose edges fade out (see-through pixels) and whose colours are a little washed where
# two colours meet (shrinking a red-and-white logo to 32 dots makes pink).  On an LED panel that looks soft and
# pale, so each logo is turned, once, into a tiny file made for the panel:
#   - a dot is either part of the logo or not (a clean edge, no dim halo of half-lit dots),
#   - near-black dots are left dark (black outlines cannot show on a black screen; dim grey ones look like dirt),
#   - colours are pushed a third further from grey, so reds stay red, and dark ones are lifted to full
#     strength (navy and forest green nearly vanish once the panel is dimmed).
# The file is then drawn straight into the screen picture.
#
# .lg file: width, height, then width*height*3 bytes of red, green, blue. Black means "leave the background".
import gc
import struct
import micropython

try:
    import deflate
except ImportError:              # very old firmware: fall back to the board's PNG drawer
    deflate = None
import io

MAX = 48                # biggest logo it will take (48 x 48 dots)


def png_to_lg(src, dst):
    """Convert a downloaded PNG into a .lg file. True when it worked."""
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
    bpp = {2: 3, 3: 1, 6: 4}[ctype]
    # skip the 2-byte zlib header and unpack it raw with a 16 KB window: a 48 x 48 logo is at most 9.3 KB
    # unpacked, so nothing can reach further back, and the 32 KB window the header asks for may not fit
    z = b"".join(idat)
    gc.collect()
    data = deflate.DeflateIO(io.BytesIO(z[2:]), deflate.RAW, 14).read()
    stride = w * bpp
    out = bytearray(4 + w * h * 3)
    out[0] = w
    out[1] = h
    prev = bytearray(stride)
    o = 4
    for y in range(h):
        f = data[y * (stride + 1)]
        line = bytearray(data[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        _unfilter(line, prev, f, bpp, stride)
        for x in range(w):
            if ctype == 3:
                i = line[x]
                r, g, b = pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2]
                a = trns[i] if i < len(trns) else 255
            else:
                p = x * bpp
                r, g, b = line[p], line[p + 1], line[p + 2]
                a = line[p + 3] if bpp == 4 else 255
            if a < 110 or (r < 56 and g < 56 and b < 56):
                r = g = b = 0                # mostly see-through, or near-black: not lit
            else:
                l = (r * 3 + g * 6 + b) // 10                 # how bright the dot is
                r = l + (r - l) * 27 // 20                    # its colour, 35% stronger
                g = l + (g - l) * 27 // 20
                b = l + (b - l) * 27 // 20
                r = 0 if r < 0 else 255 if r > 255 else r
                g = 0 if g < 0 else 255 if g > 255 else g
                b = 0 if b < 0 else 255 if b > 255 else b
                m = r if r > g else g
                m = m if m > b else b
                if 0 < m < 230:              # lift dark colours (navy, forest green) to full strength, same hue:
                    r = r * 230 // m         # dimmed for the room they almost vanish on LEDs while the white
                    g = g * 230 // m         # letters beside them stay bright
                    b = b * 230 // m
            out[o] = r
            out[o + 1] = g
            out[o + 2] = b
            o += 3
        prev = line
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
