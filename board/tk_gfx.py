# Ticker Mini - drawing on the LED panels (two 64x64 panels side by side = 128 x 64 dots).
import gc
import os
import time
import micropython
from array import array
from interstate75 import Interstate75, DISPLAY_INTERSTATE75_128X64

W = 128
H = 64
WHITE = (255, 255, 255)
GREY = (140, 140, 140)
DIM = (70, 70, 70)
RED = (255, 45, 45)
GREEN = (70, 225, 100)
GOLD = (255, 185, 40)
BLUE = (90, 165, 255)
ICE = (170, 225, 255)
ORDERS = ("RGB", "RBG", "GRB", "GBR", "BRG", "BGR")


# The panels' blue and green LEDs are stronger than the red ones, so untouched colours look cold: white leans
# blue, gold leans green.  Each tone turns green and blue down a little (red stays as it is).  0 = the panel's
# own colours, 1 = natural (the default), 2 = warm.  (green, blue) out of 256.
TONES = ((256, 256), (226, 205), (212, 184))


@micropython.viper
def _dim(buf: ptr8, n: int, lr: int, lg: int, lb: int):
    # Turn the whole picture down, and balance its colours, just before it goes to the panels (0-256 each).
    i = 0
    while i < n:
        buf[i] = (buf[i] * lb) >> 8
        buf[i + 1] = (buf[i + 1] * lg) >> 8
        buf[i + 2] = (buf[i + 2] * lr) >> 8
        i += 4


@micropython.viper
def _fade(buf: ptr8, fw: int, x0: int, y0: int, x1: int, y1: int, k: int):
    # That part of the picture, dimmed (k out of 256).
    y = y0
    while y < y1:
        i = (y * fw + x0) * 4
        e = (y * fw + x1) * 4
        while i < e:
            buf[i] = (buf[i] * k) >> 8
            buf[i + 1] = (buf[i + 1] * k) >> 8
            buf[i + 2] = (buf[i + 2] * k) >> 8
            i += 4
        y += 1


# Power limiter. Two 64x64 panels showing full white draw about 8 A; a USB-C charger gives 3 A or less, and when the
# panels ask for more the voltage sags and the picture flickers. So, just before each picture goes out, the light it
# will make is added up the way the panel driver turns colour values into on-time (its 2.2 gamma curve). If that is
# more than the charger can give, that picture alone is turned down just enough. Mostly-dark screens (scores, text,
# logos) are never touched; a big bright screen dims a little. It recovers gently, so nothing visibly pumps.
FULL_A = 8.0            # both panels, every LED fully on
BOARD_A = 0.3           # the Interstate 75 W itself (Wi-Fi included)
_LUT = array("H", [int(1024 * (x / 255) ** 2.2 + 0.5) for x in range(256)])
_FULL = W * 64 * 3 * 1024


@micropython.viper
def _load(buf: ptr8, n: int, lut: ptr16) -> int:
    s = 0
    i = 0
    while i < n:
        s += lut[buf[i]] + lut[buf[i + 1]] + lut[buf[i + 2]]
        i += 4
    return s


class Gfx:
    def __init__(self, panel="generic", order="RGB", stb=False):
        pt = Interstate75.PANEL_FM6126A if panel == "fm6126a" else Interstate75.PANEL_GENERIC
        co = getattr(Interstate75, "COLOR_ORDER_" + order, Interstate75.COLOR_ORDER_RGB)
        self.i75 = Interstate75(display=DISPLAY_INTERSTATE75_128X64, panel_type=pt, stb_invert=stb, color_order=co)
        self.d = self.i75.display
        try:
            self.fb = memoryview(self.d)
        except TypeError:
            self.fb = self.d._fb          # desk-computer test rig
        self.level = 150                  # brightness, 0-256
        self.tone = 1                     # colour balance: see TONES
        self.amps = 0                     # the charger's amps for the power limiter (0 = no limit)
        self.lim = 256                    # how far the limiter has the picture turned down right now (256 = not at all)
        self.pens = {}
        self.small = False
        self.d.set_font("bitmap8")
        self.lgs = {}              # logo path -> which of the four logo buffers holds it
        self.slots = [bytearray(4 + 48 * 48 * 3) for _ in range(4)]   # set aside now, while memory is in one piece
        self.used = [0, 0, 0, 0]
        self.tick = 0
        self.no_logo = {}          # logo that would not draw -> when that was (looked at again after 30 seconds)
        self.fonts = {}

    def pen(self, c):
        p = self.pens.get(c)
        if p is None:
            if len(self.pens) > 96:
                self.pens = {}
            p = self.pens[c] = self.d.create_pen(c[0], c[1], c[2])
        return p

    def clear(self):
        self.d.set_pen(self.pen((0, 0, 0)))
        self.d.clear()

    def _font(self, small):
        if small != self.small:
            self.small = small
            self.d.set_font("bitmap6" if small else "bitmap8")

    def width(self, s, scale=1, small=False):
        self._font(small)
        return self.d.measure_text(s, scale) - scale if s else 0

    def text(self, s, x, y, c, scale=1, small=False, wrap=-1):
        self._font(small)
        self.d.set_pen(self.pen(c))
        self.d.text(s, x, y, wrap, scale)

    def rtext(self, s, xr, y, c, scale=1, small=False):
        self.text(s, xr - self.width(s, scale, small), y, c, scale, small)

    def ctext(self, s, y, c, scale=1, small=False, x0=0, x1=W):
        self.text(s, x0 + (x1 - x0 - self.width(s, scale, small)) // 2, y, c, scale, small)

    def rect(self, x, y, w, h, c):
        self.d.set_pen(self.pen(c))
        self.d.rectangle(x, y, w, h)

    def fade(self, x, y, w, h, k=82):
        """Dim a box of what has been drawn so far (k out of 256: 82 leaves about a third)."""
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x0 < x1 and y0 < y1:
            _fade(self.fb, W, x0, y0, x1, y1, k)

    def arrow(self, x, y, left, c):
        """A small arrowhead, 4 dots wide and 7 tall, pointing left or right."""
        for i in range(4):
            self.rect(x + (3 - i if left else i), y + i, 1, 7 - 2 * i, c)

    def circle(self, x, y, r, c):
        self.d.set_pen(self.pen(c))
        self.d.circle(x, y, r)

    def line(self, x1, y1, x2, y2, c):
        self.d.set_pen(self.pen(c))
        self.d.line(x1, y1, x2, y2)

    def frame(self, c, t=2):
        self.rect(0, 0, W, t, c)
        self.rect(0, H - t, W, t, c)
        self.rect(0, 0, t, H, c)
        self.rect(W - t, 0, t, H, c)

    def lines(self, s, width, scale=1, small=False):
        """Split text into lines that fit a width (same rule the board's own wrapping uses)."""
        out = []
        cur = ""
        for word in s.split(" "):
            trial = (cur + " " + word) if cur else word
            if cur and self.width(trial, scale, small) > width:
                out.append(cur)
                cur = word
            else:
                cur = trial
        if cur:
            out.append(cur)
        return out

    def logo(self, path, x, y):
        """Draw a small team picture saved on the board (logos/xxx.lg). False if there isn't one.
        Logos are read into four buffers set aside when the program starts, so drawing one never needs new
        memory: a logo cannot flicker to its stand-in badge because memory happened to be busy that moment."""
        t = self.no_logo.get(path)
        if t is not None:
            if time.ticks_diff(time.ticks_ms(), t) < 30000:
                return False
            del self.no_logo[path]        # worth another look: nothing that goes wrong here should be for good
        try:
            i = self.lgs.get(path)
            if i is None:
                if self.slots is None:
                    self.slots = [bytearray(4 + 48 * 48 * 3) for _ in range(4)]
                    self.used = [0, 0, 0, 0]
                i = self.used.index(min(self.used))      # the buffer used longest ago
                for k in [k for k, v in self.lgs.items() if v == i]:
                    del self.lgs[k]
                buf = self.slots[i]
                with open(path, "rb") as f:
                    n = f.readinto(buf)
                w, h = buf[0], buf[1]
                if n < 4 or w > 48 or h > 48 or n != 4 + w * h * 3:
                    raise ValueError("bad logo")
                self.lgs[path] = i
            self.tick += 1
            self.used[i] = self.tick
            import tk_logo
            tk_logo.blit(self.fb, self.slots[i], x, y, W, H)
            return True
        except MemoryError:
            gc.collect()                  # only possible before the buffers exist: try again next picture
            return False
        except Exception:
            self.lgs.pop(path, None)
            self.no_logo[path] = time.ticks_ms()     # no such file yet, or not a logo: leave it for 30 seconds
            return False

    # ------------------------------------------------ the trivia fonts (same face as the bar ticker)
    def font(self, k):
        """f14 (big, smooth edges) or b12 / b11 / b10 (crisp and thick). None if the file is missing."""
        f = self.fonts.get(k, 0)
        if f == 0:
            try:
                import tk_font
                f = tk_font.Font(k + ".fnt")
            except Exception:
                f = None
            self.fonts[k] = f
        return f

    def ftext(self, s, x, y, c, k="h10"):
        """Bold letters. y = the row where the capital letters start."""
        f = self.font(k)
        if f is None:
            self.text(s, x, y, c)
        else:
            f.draw(self.fb, s, x, y, c, W, H)

    def fwidth(self, s, k="h10"):
        f = self.font(k)
        return self.width(s) if f is None else f.width(s)

    def fctext(self, s, y, c, k="h10", x0=0, x1=W):
        self.ftext(s, x0 + (x1 - x0 - self.fwidth(s, k)) // 2, y, c, k)

    def frtext(self, s, xr, y, c, k="h10"):
        self.ftext(s, xr - self.fwidth(s, k), y, c, k)

    def ffit(self, s, room, k="h10"):
        """The text, cut short if it is wider than room."""
        while s and self.fwidth(s, k) > room:
            s = s[:-1]
        return s

    def show(self):
        t = TONES[self.tone if 0 <= self.tone < len(TONES) else 0]
        if self.level < 256 or self.tone:
            _dim(self.fb, len(self.fb), self.level, (self.level * t[0]) >> 8, (self.level * t[1]) >> 8)
        if self.amps:
            n = len(self.fb)
            used = _load(self.fb, n, _LUT)
            cap = int(_FULL * (self.amps - BOARD_A) / FULL_A)
            want = 256 if used <= cap else int(256 * (cap / used) ** (1 / 2.2))
            if want < self.lim:
                self.lim = want                       # too much: down at once, in this very picture
            elif self.lim < 256:
                self.lim = min(want, self.lim + 3)    # back up slowly
            if self.lim < 256:
                _dim(self.fb, n, self.lim, self.lim, self.lim)
        self.i75.update()

    def button(self, n):
        try:
            return self.i75.switch_pressed(n)
        except Exception:
            return False


def exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False
