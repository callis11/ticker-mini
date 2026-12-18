# Ticker Mini - the bar ticker's trivia font (DejaVu Sans Bold with smooth edges), baked into f9.fnt and
# f14.fnt by tools/make_font.py.  Each dot of a letter has a strength 0-255; the letter's colour is scaled
# by it, which is what gives the soft edges.
import micropython


@micropython.viper
def _blit(fb: ptr8, src: ptr8, off: int, w: int, h: int, x: int, y: int, r: int, g: int, b: int, fw: int, fh: int):
    for j in range(h):
        yy = y + j
        if yy < 0 or yy >= fh:
            continue
        row = off + j * w
        for i in range(w):
            a = src[row + i]
            if a:
                xx = x + i
                if 0 <= xx < fw:
                    o = (yy * fw + xx) * 4               # frame buffer dots are B, G, R, unused
                    a1 = a + 1
                    fb[o] = (b * a1) >> 8
                    fb[o + 1] = (g * a1) >> 8
                    fb[o + 2] = (r * a1) >> 8


class Font:
    def __init__(self, path):
        with open(path, "rb") as f:
            d = f.read()
        if d[:4] != b"TKF1":
            raise ValueError("not a font file")
        self.d = d
        self.h = d[4]
        self.offs = []
        o = 5 + 95 * 3
        for i in range(95):
            self.offs.append(o)
            o += d[5 + i * 3 + 1] * self.h

    def _g(self, ch):
        c = ord(ch) - 32
        if c < 0 or c > 94:
            c = 31                                         # anything unusual shows as "?"
        k = 5 + c * 3
        l = self.d[k]
        return (l - 256 if l > 127 else l), self.d[k + 1], self.d[k + 2], self.offs[c]

    def width(self, s):
        n = 0
        for ch in s:
            n += self._g(ch)[2]
        return n

    def draw(self, fb, s, x, y, c, fw, fh):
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
