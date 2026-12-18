# Bakes the bar ticker's trivia font (DejaVu Sans Bold, smooth edges) into small files the Mini can draw:
# board/f9.fnt (questions) and board/f14.fnt (short answers).  Run once on a desk computer:  python3 tools/make_font.py
# File: b"TKF1", box height, then for each character from space to ~: left, width, advance; then each
# character's dots, row by row, one byte each = how strongly that dot is lit (0-255, in 16 steps).
# DejaVu fonts are free to use and share (Bitstream Vera / DejaVu licence), so these files can be in the repository.
import os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
FACE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
for size in (9, 14):
    f = ImageFont.truetype(FACE, size)
    asc, desc = f.getmetrics()
    H = asc + desc
    head = bytearray(b"TKF1") + bytes([H])
    data = bytearray()
    for c in range(32, 127):
        ch = chr(c)
        adv = round(f.getlength(ch))
        l, t, r, b = f.getbbox(ch, anchor="la") if ch != " " else (0, 0, 0, 0)
        w = max(0, r - l)
        im = Image.new("L", (max(w, 1), H), 0)
        if w:
            ImageDraw.Draw(im).text((-l, 0), ch, font=f, fill=255, anchor="la")
        px = list(im.getdata()) if w else []
        head += bytes([l & 255, w, adv])
        data += bytes(min(255, round(p / 17) * 17) for p in px)
    out = os.path.join(HERE, "..", "board", "f%d.fnt" % size)
    open(out, "wb").write(bytes(head) + bytes(data))
    print(out, "box", H, "bytes", len(head) + len(data))
