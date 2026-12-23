"""ScoreBoxTicker (Raspberry Pi) - drawing: letters, team logos, weather pictures, and the LED panels themselves.

Same look as the big bar ticker: Barlow Condensed Bold and Oswald SemiBold, ESPN's big logos trimmed and shrunk with
LANCZOS with colours x1.25, brightness done by the LED library (not by dimming the picture).  Everything up to 18 dots
is written in the hand-drawn dot letters (board/h8, h10, h12, h14.fnt), where every dot is fully on or fully off: seen on
the first real panel (Dec 22), the half-lit edge dots of smooth letters glow and fill the small letters in.
"""
import functools
import glob
import math
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont

import tp_data

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(os.path.dirname(HERE), "board")
W, H = 128, 64
WHITE, GREY, DIM = (255, 255, 255), (150, 150, 150), (70, 70, 70)
RED, GREEN, GOLD = (255, 50, 50), (70, 225, 100), (255, 185, 40)
BLUE, ICE, ORANGE = (90, 165, 255), (170, 225, 255), (255, 170, 60)
LINE = (45, 45, 45)
_scratch = ImageDraw.Draw(Image.new("L", (4, 4)))


# ---------------------------------------------------------------- letters
@functools.lru_cache(maxsize=64)
def _ttf(face, size):
    return ImageFont.truetype(os.path.join(HERE, "fonts", {"b": "BarlowCondensed-Bold.ttf", "s": "BarlowCondensed-Bold.ttf", "o": "Oswald-SemiBold.ttf"}[face]), size)


class _Dots:
    """The dot fonts made for the small board (format TKF2: one bit per dot)."""
    def __init__(self, path):
        with open(path, "rb") as f:
            d = f.read()
        self.h, self.cap = d[4], d[5]
        self.g = {}
        o = 6 + 95 * 3
        for i in range(95):
            l, w, adv = d[6 + i * 3], d[7 + i * 3], d[8 + i * 3]
            bw = (w + 7) >> 3
            im = Image.frombytes("1", (w, self.h), d[o:o + bw * self.h]).convert("L") if w else None
            self.g[chr(32 + i)] = (l - 256 if l > 127 else l, w, adv, im)
            o += bw * self.h


@functools.lru_cache(maxsize=8)
def _dots(k):
    try:
        d = _Dots(os.path.join(BOARD, k + ".fnt"))
    except OSError as e:                                               # a file left out of an update: smaller letters, not a dark screen
        if k == "h8":
            raise
        print("letters", k, repr(e))
        return _dots({"h14": "h12", "h12": "h10"}.get(k, "h8"))
    ring = Image.new("L", (3, d.h), 0)                                 # the degree sign, which these fonts do not have
    ring.paste(255, (0, d.cap, 3, d.cap + 3))
    ring.putpixel((1, d.cap + 1), 0)
    d.g["\u00b0"] = (0, 3, 5, ring)
    for c, rows in REDRAWN.items() if k == "h8" else ():
        g = Image.new("L", (len(rows[0]), d.h), 0)
        g.putdata([0] * len(rows[0]) * d.cap + [255 if x == "#" else 0 for r in rows for x in r] + [0] * len(rows[0]) * (d.h - d.cap - len(rows)))
        d.g[c] = (0, g.width, g.width + 1, g)
    return d


# In the smallest letters Y looked like a V, and 8 and 6 like each other.
REDRAWN = {"Y": ("##..##", ".####.", "..##..", "..##..", "..##..", "..##.."),
           "8": (".###.", "##.##", ".###.", "##.##", "##.##", ".###."),
           "6": (".###.", "##...", "####.", "##.##", "##.##", ".###.")}
# The small sizes the screens ask for, and the dot letters of about the same width that are drawn instead.
CRISP = {"b10": "h8", "b11": "h8", "b12": "h10", "b13": "h10", "b14": "h10", "b15": "h12", "b16": "h12", "b18": "h14"}


def _letter(d, c):
    """A dot letter; accented ones lose their accent."""
    return d.g.get(c) or d.g.get(unicodedata.normalize("NFKD", c)[:1]) or d.g["?"]


def _edge(v):
    """Big smooth letters: thin out the half-lit dots at the edges, which look brighter on a panel than on paper."""
    return max(0, min(255, int((v - 80) * 1.9)))


def _plain(s):
    """Letters the fonts have (feeds use curly quotes, long dashes and the like)."""
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"),
                 ("\u2026", "..."), ("\u00a0", " ")):
        s = s.replace(a, b)
    return s


@functools.lru_cache(maxsize=1500)
def mask(s, f):
    """(picture of the words, width, cap height).  The picture's top row is the top of a capital letter minus 4.
    f = "b14" (Barlow 14; up to 18 drawn in dot letters, see CRISP), "s10" (Barlow 10, always the narrow smooth one: only
    where nothing else fits), "o20" (Oswald 20), "h8" / "h10" (dot letters)."""
    s = _plain(s)
    f = CRISP.get(f, f)
    if f[0] == "h":
        d = _dots(f)
        gl = [_letter(d, c) for c in s]
        w = max(1, sum(g[2] for g in gl))
        im = Image.new("L", (w + 4, d.h + 8), 0)
        x = 0
        for l, gw, adv, g in gl:
            if g is not None:
                im.paste(255, (x + l, 4 - d.cap), g)
            x += adv
        return im, max(0, w - 1), _capdots(f)
    # Letter by letter with an even gap between them, counted in dots: the font's own spacing is made for paper, and
    # rounded to this few dots it leaves some letters touching and others far apart.
    cap0, cap1 = _caps(f)
    size = int(f[1:])
    gap = 1 if size < 17 else 2
    space = max(3, round(size * .24))
    x, put = 0, []
    for c in s:
        if c == " ":
            x += space
            continue
        g, l, r = _glyph(c, f)
        if g is None:
            continue
        put.append((g, x - l))
        x += r - l + gap
    w = max(1, x - gap) if put else x
    im = Image.new("L", (w + 4, int(size * 1.6) + 8), 0)
    for g, gx in put:
        im.paste(ImageChops.lighter(im.crop((gx, 0, gx + g.width, im.height)), g), (gx, 0))
    return im, w, cap1 - cap0


@functools.lru_cache(maxsize=4000)
def _glyph(c, f):
    """(picture, first inked column, column after the last) of one letter; its faintest edges do not count."""
    size = int(f[1:])
    ft = _ttf(f[0], size)
    im = Image.new("L", (int(ft.getlength(c)) + 8, int(size * 1.6) + 8), 0)
    ImageDraw.Draw(im).text((3, 4 - _caps(f)[0]), c, font=ft, fill=255)
    im = im.point(_edge)
    b = im.point(lambda v: 255 if v > 95 else 0).getbbox()
    return (im, b[0], b[2]) if b else (None, 0, 0)


@functools.lru_cache(maxsize=8)
def _capdots(f):
    d = _dots(f)
    b = d.g["H"][3].getbbox()
    return b[3] - d.cap


@functools.lru_cache(maxsize=64)
def _caps(f):
    b = _ttf(f[0], int(f[1:])).getbbox("H")
    return b[1], b[3]


def width(s, f):
    return mask(s, f)[1] if s else 0


def cap(f):
    return mask("H", f)[2]


def ink(im, x, y, s, f, c, glow=None):
    """Write s with the top of its capitals at y."""
    if s:
        m, w, _ = mask(s, f)
        im.paste(c, (int(x), int(y) - 4), m)
        return w
    return 0


def right(im, xr, y, s, f, c):
    ink(im, xr - width(s, f), y, s, f, c)


def center(im, y, s, f, c, x0=0, x1=W):
    ink(im, x0 + (x1 - x0 - width(s, f)) // 2, y, s, f, c)


def cut(s, room, f):
    """The words, shortened if they are too wide."""
    if width(s, f) <= room:
        return s
    while s and width(s.rstrip() + ".", f) > room:
        s = s[:-1]
    return s.rstrip(" .,-") + "." if s else ""


def biggest(s, room, sizes):
    for f in sizes:
        if width(s, f) <= room:
            return f
    return sizes[-1]


def wrap(s, room, f):
    out, cur = [], ""
    for word in s.split():
        t = (cur + " " + word) if cur else word
        if cur and width(t, f) > room:
            out.append(cur)
            cur = word
        else:
            cur = t
    return out + [cur] if cur else out


# the biggest first; the number after each is the distance from one line to the next
TEXT_SIZES = (("b22", 19), ("h14", 14), ("h12", 12), ("h10", 10), ("h8", 9))


def fit_lines(s, room_w, room_h, sizes=TEXT_SIZES):
    """(font, lines, line height): the biggest letters these words fit in."""
    for f, p in sizes:
        ls = wrap(s, room_w, f)
        if (len(ls) - 1) * p + cap(f) + 2 <= room_h and all(width(x, f) <= room_w for x in ls):
            return f, ls, p
    f, p = sizes[-1]
    n = max(1, (room_h - cap(f) - 2) // p + 1)
    ls = wrap(s, room_w, f)
    if len(ls) > n:
        ls = ls[:n]
        ls[-1] = cut(ls[-1] + "...", room_w, f)
    return f, [cut(x, room_w, f) for x in ls], p


def block(im, s, c, x0, y0, x1, y1, middle=True, sizes=TEXT_SIZES, left=False):
    """Words filling a box, in the biggest letters that fit."""
    f, ls, p = fit_lines(s, x1 - x0, y1 - y0, sizes)
    y = y0 + (max(0, (y1 - y0 - ((len(ls) - 1) * p + cap(f))) // 2) if middle else 0)
    for x in ls:
        if left:
            ink(im, x0, y, x, f, c)
        else:
            center(im, y, x, f, c, x0, x1)
        y += p


def rect(im, x, y, w, h, c):
    im.paste(c, (int(x), int(y), int(x + w), int(y + h)))


def frame(im, c, t=2):
    for b in ((0, 0, W, t), (0, H - t, W, H), (0, 0, t, H), (W - t, 0, W, H)):
        im.paste(c, b)


def blank():
    return Image.new("RGB", (W, H))


def scale(c, k):
    return tuple(max(0, min(255, int(x * k))) for x in c)


# ---------------------------------------------------------------- team logos
class Logos:
    """Pictures saved on the device (never in the repository), sized once and kept in memory."""
    def __init__(self, folder):
        self.dir = folder
        os.makedirs(folder, exist_ok=True)
        self.have = {n for n in os.listdir(folder) if n.endswith(".png")}
        self.sized = {}
        self.none = {}                  # file name -> when to ask again
        self.lock = threading.Lock()

    @staticmethod
    def name(lg, s):
        d = tp_data.LEAGUES[lg][1]
        k = s.abbr.lower() if d in ("nfl", "nba", "nhl", "mlb") else s.id
        return "%s_%s.png" % (d, "".join(c for c in k if c.isalnum() or c in "-_"))

    def path(self, n):
        return os.path.join(self.dir, n)

    def got(self, lg, s):
        return self.name(lg, s) in self.have

    def get(self, lg, s, size, h=None):
        n = self.name(lg, s)
        if n not in self.have:
            return None
        key = (n, size, h)
        im = self.sized.get(key)
        if im is None:
            try:
                src = Image.open(self.path(n)).convert("RGBA")
                src.thumbnail((size, h or size), Image.LANCZOS)
                im = ImageEnhance.Color(src).enhance(1.25)          # a bit punchier on LEDs
            except Exception as e:                                  # a damaged file: get it again
                print("logo", n, repr(e))
                self.have.discard(n)
                try:
                    os.remove(self.path(n))
                except OSError:
                    pass
                return None
            with self.lock:
                if len(self.sized) > 500:
                    self.sized.clear()
                self.sized[key] = im
        return im

    def draw(self, im, lg, s, x, cy, size, h=None):
        """The logo centred in a size-wide slot at x, centred on height cy; a round badge until it has arrived."""
        lo = self.get(lg, s, size, h) if self.on else None
        if lo is None:
            badge(im, s, x + size / 2, cy, min(size, h or size))
        else:
            im.paste(lo, (int(x + (size - lo.width) / 2), int(cy - lo.height / 2)), lo)
    on = True


def badge(im, s, cx, cy, size):
    c = tp_data.team_rgb(s.color, s.alt)
    k = 4
    m = Image.new("L", (size * k, size * k), 0)
    ImageDraw.Draw(m).ellipse((k, k, size * k - k, size * k - k), fill=255)
    m = m.resize((size, size), Image.LANCZOS)
    x0, y0 = int(cx - size / 2), int(cy - size / 2)
    im.paste(scale(c, .8), (x0, y0), m)
    if size >= 14:
        t = s.abbr[:4]
        f = biggest(t, size - 4, ["b%d" % n for n in range(max(9, int(size * .5)), 7, -1)])
        lum = c[0] * 3 + c[1] * 6 + c[2]
        center(im, int(cy - cap(f) / 2), t, f, (0, 0, 0) if lum > 1500 else WHITE, x0, x0 + size)


# ---------------------------------------------------------------- weather pictures (drawn 6x too big, then shrunk)
@functools.lru_cache(maxsize=64)
def wx_icon(kind, size):
    k = 6
    n = size * k
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = n / 24.0

    def sun(cx, cy, r):
        for i in range(8):
            a = i * math.pi / 4
            d.line((u * (cx + math.cos(a) * (r + 1.6)), u * (cy + math.sin(a) * (r + 1.6)), u * (cx + math.cos(a) * (r + 4.6)),
                    u * (cy + math.sin(a) * (r + 4.6))), fill=(255, 185, 40, 255), width=int(u * 1.9))
        d.ellipse((u * (cx - r), u * (cy - r), u * (cx + r), u * (cy + r)), fill=(255, 200, 50, 255))

    def cloud(y, c):
        for cx, cy, r in ((7, 9, 4.6), (13, 6.5, 6), (18.5, 9.5, 4)):
            d.ellipse((u * (cx - r), u * (y + cy - r), u * (cx + r), u * (y + cy + r)), fill=c)
        d.rectangle((u * 6, u * (y + 8), u * 19, u * (y + 13.5)), fill=c)
    if kind == "sun":
        sun(12, 12, 6.2)
    elif kind == "part":
        sun(8.5, 8, 4.8)
        cloud(8.5, (215, 220, 228, 255))
    else:
        cloud(5 if kind == "cloud" else 1, (215, 220, 228, 255) if kind in ("cloud", "snow") else (150, 158, 172, 255))
        if kind == "rain":
            for x in (7, 12.5, 18):
                d.line((u * (x + .8), u * 16.5, u * (x - 1.4), u * 22.5), fill=(80, 165, 255, 255), width=int(u * 2.2))
        elif kind == "snow":
            for x, y in ((6.5, 18), (12.5, 20.5), (18.5, 18)):
                d.ellipse((u * (x - 1.7), u * (y - 1.7), u * (x + 1.7), u * (y + 1.7)), fill=(255, 255, 255, 255))
        elif kind == "storm":
            d.polygon([(u * 13.5, u * 12), (u * 7.5, u * 18.5), (u * 11.5, u * 18.5), (u * 9.5, u * 24), (u * 17, u * 16.5), (u * 12.8, u * 16.5)],
                      fill=(255, 200, 40, 255))
    return im.resize((size, size), Image.LANCZOS)


def paste_icon(im, kind, x, y, size):
    ic = wx_icon(kind, size)
    im.paste(ic, (int(x), int(y)), ic)


# ---------------------------------------------------------------- the LED panels
# The panels' blue and green lights are stronger than the red ones, so white leans blue.  Cool = the panels as they
# are, Natural (the usual setting), Warm.  Same numbers as the small board.
TONES = ((256, 256), (226, 205), (212, 184))
FULL_A = 8.0          # both panels with every light fully on (an estimate, from the small board's tests)
PI_A = 1.0            # the Pi itself, Wi-Fi included


def _light(v):
    """How much light the LED library makes for a value 0-1 (its CIE 1931 curve)."""
    L = v * 100
    return L / 902.3 if L <= 8 else ((L + 16) / 116) ** 3


MAPPINGS = ("auto", "adafruit-hat-pwm", "adafruit-hat", "regular")
REFRESH = (100, 120, 150, 0)                      # the panel held at so many redraws a second; 0: as fast as the Pi can


def calm(root="/"):
    """Keeps the Pi's other work off the core that drives the LEDs, as far as a running system lets it (from the LED
    library's own guide against flicker): the processor at one steady speed, and the kernel's work queues and every
    interrupt that can be moved kept to the first three cores.  A Pi 3 still sends some interrupts to the LED core
    (only a rebuilt kernel stops that), which is why the panel is also held at a steady rate.  Each step is tried on
    its own and none can stop the ticker.  Gives back what was done, for the log."""
    if (os.cpu_count() or 1) < 4:
        return []
    done = []

    def put(path, text):
        try:
            with open(path, "w") as f:
                f.write(text)
            return True
        except OSError:
            return False
    for p in glob.glob(os.path.join(root, "sys/devices/system/cpu/cpufreq/policy*/scaling_governor")):
        if put(p, "performance"):
            done.append("steady processor speed")
    if put(os.path.join(root, "sys/devices/virtual/workqueue/cpumask"), "7"):
        done.append("work queues on cores 0-2")
    put(os.path.join(root, "proc/irq/default_smp_affinity"), "7")
    n = sum(put(p, "7") for p in glob.glob(os.path.join(root, "proc/irq/[0-9]*/smp_affinity")))
    if n:
        done.append("%d interrupts moved to cores 0-2" % n)
    return done


USB_HUB = "1-1"          # a Pi 3's own hub: its USB sockets and its network-cable socket both hang off it


def irqs(root="/"):
    """How many times each thing has interrupted the LAST core since the Pi started: {name: count}.  That core is the
    one set aside for the LED library, and every interruption there is a moment the panel waits.  ({} if the Pi
    cannot say.)"""
    try:
        with open(os.path.join(root, "proc/interrupts")) as f:
            rows = f.read().splitlines()
    except OSError:
        return {}
    n = len(rows[0].split()) if rows else 0
    out = {}
    for r in rows[1:]:
        key, _, rest = r.partition(":")
        key, p = key.strip(), rest.split()
        if n < 1 or len(p) < n or not all(x.isdigit() for x in p[:n]):
            continue
        words = p[n:]
        if key.isdigit():                 # "ARMCTRL-level  56 Edge  dwc_otg, dwc_otg_pcd, ...": the end says whose it is
            name = " ".join(words[3:] if len(words) > 3 else words[-1:]).split(",")[0].strip()
        else:                             # "IPI0: ... Rescheduling interrupts": one core asking another
            name = words[0] if words else key
        name = "USB" if "dwc" in name or "usb" in name.lower() else "timer" if name == "arch_timer" else name[:14] or key
        out[name] = out.get(name, 0) + int(p[n - 1])
    return out


def irq_rate(a, b, dt):
    """From two readings of irqs(), dt seconds apart: (all of them a second, [(name, a second), ...] the busiest three).
    None when there is nothing to go on."""
    if not a or not b or dt <= 0:
        return None
    per = sorted(((round((b[k] - a.get(k, 0)) / dt), k) for k in b if b[k] >= a.get(k, 0)), reverse=True)
    return sum(n for n, _ in per), [(k, n) for n, k in per[:3] if n > 0]


def usb_off(root="/"):
    """Are a Pi 3's USB sockets and network-cable socket switched off right now?  None when this system has no such
    switch."""
    d = os.path.join(root, "sys/bus/usb/drivers/usb")
    if not os.path.exists(os.path.join(d, "unbind")):
        return None
    return not os.path.exists(os.path.join(d, USB_HUB))


def usb_why(root="/"):
    """Why the USB side has to stay on ("" when it can go off): only a Pi 3 has the hub this is about, and never
    while a network cable is doing the work."""
    try:
        with open(os.path.join(root, "proc/device-tree/model")) as f:
            model = f.read()
    except OSError:
        model = ""
    if "Raspberry Pi 3" not in model:
        return "this is not a Raspberry Pi 3"
    if usb_off(root) is None:
        return "this system has no switch for them"
    for p in glob.glob(os.path.join(root, "sys/class/net/e*/carrier")):
        try:
            with open(p) as f:
                if f.read().strip() == "1":
                    return "a network cable is plugged in"
        except OSError:                   # a socket that is not in use cannot be read: no cable
            pass
    return ""


def usb(on, root="/"):
    """Switches a Pi 3's USB sockets and network-cable socket off, or back on.  Off lasts until the Pi restarts, when
    they are on again.  True when they are now the way that was asked."""
    want_off = not on
    if usb_off(root) is None:
        return False
    if usb_off(root) != want_off:
        try:
            with open(os.path.join(root, "sys/bus/usb/drivers/usb", "unbind" if want_off else "bind"), "w") as f:
                f.write(USB_HUB)
        except OSError:
            return False
        for _ in range(20):               # the kernel takes a moment over it
            if usb_off(root) == want_off:
                break
            time.sleep(.1)
    return usb_off(root) == want_off


def _pinctrl(*a):
    return subprocess.run(("pinctrl",) + a, capture_output=True, text=True, timeout=5).stdout


def bonnet_wire(run=None):
    """Is the bonnet's smooth-picture wire (the hole marked 4 joined to the hole marked 18) soldered?
    True or False, or None when it cannot be told.  GPIO18 is read with a weak pull down and then a weak pull up while
    GPIO4 is driven high and low: joined, it follows GPIO4 every time; alone, it only ever follows its own pull.
    Both pins are left as inputs: with the wire in, the LED library drives GPIO18, and GPIO4 must not push against it."""
    if run is None:
        if not shutil.which("pinctrl"):
            return None
        run = _pinctrl
    seen = []
    try:
        for _ in range(2):
            for pull in ("pd", "pu"):
                run("set", "18", "ip", pull)
                for drive in ("dh", "dl"):
                    run("set", "4", "op", drive)
                    m = re.search(r"\|\s*(hi|lo)", run("get", "18") or "")
                    seen.append(m[1] if m else "?")
    except Exception as e:
        print("bonnet check:", repr(e))
        seen = []
    finally:
        for a in (("set", "4", "ip", "pu"), ("set", "18", "ip", "pn")):
            try:
                run(*a)
            except Exception:
                pass
    if seen == ["hi", "lo", "hi", "lo"] * 2:
        return True
    if seen == ["lo", "lo", "hi", "hi"] * 2:
        return False
    return None


def pick_mapping(want, wire):
    """The LED library's name for how the panel is connected.  "auto" is a bonnet: with the wire found, the smooth
    way; without it (or when it could not be told) the way that lights up on every bonnet."""
    if want in MAPPINGS[1:]:
        return want
    return "adafruit-hat-pwm" if wire() is True else "adafruit-hat"


class Panel:
    """Shows 128x64 pictures: on the real panels, in RGBMatrixEmulator, or nowhere (tests and the phone preview)."""
    def __init__(self, cfg, kind="auto"):
        self.last = blank()
        self.mapping = ""               # how the panel is connected, once the real panels are running
        self.hz = None                  # (usual, slowest) times a second the LED library redraws the panel, once measured
        self.sent = None                # the last picture handed to the panels
        self.m = self.canvas = None
        self.kind = "none"
        self.level = -1
        self.lim = 1.0
        self.fast = True
        self.lut = None
        self.tone = None
        self.order = None
        if kind == "none":
            return
        try:
            if kind == "emulator":
                from RGBMatrixEmulator import RGBMatrix, RGBMatrixOptions
            else:
                from rgbmatrix import RGBMatrix, RGBMatrixOptions
        except ImportError as e:
            print("LED library not found (%s): running without the panels" % e)
            return
        o = RGBMatrixOptions()
        o.rows, o.cols, o.chain_length, o.parallel = 64, 64, 2, 1

        def put(k, v):
            try:
                setattr(o, k, v)
            except Exception as e:                # an older library, or the emulator, without this setting
                print("LED setting", k, "skipped:", e)
        self.mapping = pick_mapping(cfg.get("mapping"), bonnet_wire) if kind != "emulator" else "regular"
        print("panel connection:", cfg.get("mapping"), "->", self.mapping, flush=True)
        put("hardware_mapping", self.mapping)
        put("gpio_slowdown", max(0, min(5, int(cfg.get("slowdown", 2)))))
        put("pwm_bits", max(5, min(11, int(cfg.get("pwm_bits", 8)))))
        put("pwm_lsb_nanoseconds", max(50, min(300, int(cfg.get("pwm_lsb", 260)))))
        put("pwm_dither_bits", 1)
        if cfg.get("refresh") in REFRESH[:-1]:       # held at one steady rate, with slack in every redraw: a stall
            put("limit_refresh_rate_hz", cfg["refresh"])              # by an interrupt then no longer changes the brightness
        if kind != "emulator":
            print("LED core:", ", ".join(calm()) or "left as it is", flush=True)
        put("brightness", max(5, min(100, int(cfg.get("bright", 75)))))
        put("led_rgb_sequence", cfg.get("order") if cfg.get("order") in ORDERS else "RGB")
        put("panel_type", "FM6126A" if cfg.get("panel") == "fm6126a" else "")
        put("drop_privileges", False)
        self.m = RGBMatrix(options=o)
        self.canvas = self.m.CreateFrameCanvas()
        self.kind = kind if kind != "auto" else "led"

    def show(self, im, bright, tone=1, amps=4, every=1):
        """bright 1-100.  The power limiter turns a very bright picture down just enough for the plug.
        every: put the picture up on every so-many-th redraw of the panel (moving lines keep an exact, even beat)."""
        self.last = im
        b = max(1, min(100, bright)) / 100
        if amps:
            if self.lut is None or self.level != b:
                self.lut = [_light(v / 255 * b) for v in range(256)]
                self.level = b
            hist = im.histogram()
            used = sum(n * self.lut[i % 256] for i, n in enumerate(hist) if n) / (W * H * 3) * FULL_A
            room = max(.3, amps - PI_A)
            want = 1.0 if used <= room else (room / used) ** (1 / 2.6)
            self.lim = want if want < self.lim else min(want, self.lim + .012)
        else:
            self.lim = 1.0
        if self.m is None:
            return
        g, bl = TONES[tone if tone in (0, 1, 2) else 1]
        if g < 256:
            if self.tone != tone:
                self.tone = tone
                self.tonelut = list(range(256)) + [v * g >> 8 for v in range(256)] + [v * bl >> 8 for v in range(256)]
            im = im.point(self.tonelut)
        lv = max(1, int(b * self.lim * 100 + .5))
        if self.m.brightness != lv:
            self.m.brightness = lv
        if self.fast:
            try:
                self.canvas.SetImage(im)
            except Exception as e:               # some Pillow and library versions do not get along on the fast way
                print("LED library: using the slower way to send pictures:", repr(e)[:80])
                self.fast = False
        if not self.fast:
            self.canvas.SetImage(im, 0, 0, False)
        try:
            self.canvas = self.m.SwapOnVSync(self.canvas, every) if every > 1 else self.m.SwapOnVSync(self.canvas)
        except TypeError:                                  # an older LED library: no beat to keep, every redraw will do
            self.canvas = self.m.SwapOnVSync(self.canvas)
        self.sent = im

    def measure(self, n=30):
        """Times the LED library's own redraws (a swap waits for the end of one): self.hz = (usual, slowest) a second.
        Both buffers get the picture that is showing, so nothing changes on the panel; it takes about n redraws."""
        if self.m is None or self.sent is None:
            return None
        try:
            ts = []
            for i in range(n + 3):
                if i < 2:
                    self.canvas.SetImage(self.sent) if self.fast else self.canvas.SetImage(self.sent, 0, 0, False)
                self.canvas = self.m.SwapOnVSync(self.canvas)
                ts.append(time.monotonic())
            d = sorted(b - a for a, b in zip(ts[2:], ts[3:]) if b > a)
            if d:
                self.hz = (round(1 / d[len(d) // 2]), round(1 / d[-1]))
        except Exception as e:
            print("refresh not measured:", repr(e)[:80])
        return self.hz

    def close(self):
        """Panels dark before the program stops, so no row is left lit."""
        m, self.m, self.canvas = self.m, None, None
        if m is not None:
            m.Clear()
        del m


ORDERS = ("RGB", "RBG", "GRB", "GBR", "BRG", "BGR")


# ---------------------------------------------------------------- the picture to scan
@functools.lru_cache(maxsize=4)
def qr(text):
    import sys
    whl = os.path.join(HERE, "segno-1.6.6-py3-none-any.whl")
    if whl not in sys.path:
        sys.path.append(whl)
    import segno
    q = segno.make(text, error="l", micro=False)
    rows = [list(r) for r in q.matrix]
    n = len(rows)
    px = 2 if n * 2 + 4 <= 64 else 1
    im = Image.new("RGB", (n * px + 4, n * px + 4), WHITE)
    for y, r in enumerate(rows):
        for x, v in enumerate(r):
            if v:
                im.paste((0, 0, 0), (2 + x * px, 2 + y * px, 2 + x * px + px, 2 + y * px + px))
    return im
