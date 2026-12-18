# Ticker Mini - the bold letters (h8, h10, h12, h14) and big score digits (d18, d24), baked into .fnt files by
# tools/make_font.py from the hand-drawn X11 Helvetica Bold dot fonts.  One bit per dot, so every dot is either
# fully lit or off: crisp on an LED panel, and a whole alphabet takes about 1 KB of memory.
import micropython


@micropython.viper
def _blit(fb: ptr8, src: ptr8, off: int, w: int, h: int, x: int, y: int, r: int, g: int, b: int, fw: int, fh: int):
    bw = (w + 7) >> 3
    for j in range(h):
        yy = y + j
        if yy < 0 or yy >= fh:
            continue
        row = off + j * bw
        for i in range(w):
            if src[row + (i >> 3)] & (0x80 >> (i & 7)):
                xx = x + i
                if 0 <= xx < fw:
                    o = (yy * fw + xx) * 4               # frame buffer dots are B, G, R, unused
                    fb[o] = b
                    fb[o + 1] = g
                    fb[o + 2] = r


class Font:
    def __init__(self, path):
        with open(path, "rb") as f:
            d = f.read()
        if d[:4] != b"TKF2":
            raise ValueError("not a font file")
        self.d = d
        self.h = d[4]               # rows from one line of text to the next
        self.cap = d[5]             # rows from the top of the box down to the top of a capital letter
        self.offs = []
        o = 6 + 95 * 3
        for i in range(95):
            self.offs.append(o)
            o += ((d[6 + i * 3 + 1] + 7) >> 3) * self.h

    def _g(self, ch):
        c = ord(ch) - 32
        if c < 0 or c > 94:
            c = 31                                         # anything unusual shows as "?"
        k = 6 + c * 3
        l = self.d[k]
        return (l - 256 if l > 127 else l), self.d[k + 1], self.d[k + 2], self.offs[c]

    def width(self, s):
        n = 0
        for ch in s:
            n += self._g(ch)[2]
        return n - 1 if n else 0                           # without the gap after the last letter

    def draw(self, fb, s, x, y, c, fw, fh):
        """y = the row where capital letters start."""
        y -= self.cap
        for ch in s:
            l, w, adv, off = self._g(ch)
            if w:
                _blit(fb, self.d, off, w, self.h, x + l, y, c[0], c[1], c[2], fw, fh)
            x += adv

    def lines(self, s, width):
        """Split text into lines that fit a width."""
        out = []
        cur = ""
        for word in s.split(" "):
            trial = (cur + " " + word) if cur else word
            if cur and self.width(trial) > width:
                out.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            out.append(cur)
        return out
