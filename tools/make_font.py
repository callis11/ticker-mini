# Bakes the bar ticker's trivia font (DejaVu Sans Bold) into small files the Mini can draw.  Run once on a desk
# computer:  python3 tools/make_font.py
#   f14.fnt          14 px with smooth edges: answers, and questions short enough for it (Andrew liked this one)
#   b12, b11, b10    12/11/10 px drawn crisp (no soft edges) and thickened by one dot, so small text stays solid
#                    and bold on the LEDs; questions step down through these until they fit
# File: b"TKF1", box height, then for each character from space to ~: left, width, advance; then each
# character's dots, row by row, one byte each = how strongly that dot is lit (0-255).  The box starts at the
# highest dot any character uses, so a line drawn at y has its tallest letters starting right at y.
# DejaVu fonts are free to use and share (Bitstream Vera / DejaVu licence), so these files can be in the repository.
import os
from PIL import Image, ImageChops, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
FACE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
CH = [chr(c) for c in range(32, 127)]


def glyph(f, ch, bold):
    im = Image.new("L", (f.size * 3, f.size * 3), 0)
    d = ImageDraw.Draw(im)
    if bold:
        d.fontmode = "1"                                   # FreeType's own crisp (hinted) letters
    d.text((f.size, f.size), ch, font=f, fill=255)
    if bold:
        im = ImageChops.lighter(im, ImageChops.offset(im, 1, 0))   # one dot thicker
    return im


for name, size, bold in (("f14", 14, False), ("b12", 12, True), ("b11", 11, True), ("b10", 10, True)):
    f = ImageFont.truetype(FACE, size)
    ims = {ch: glyph(f, ch, bold) for ch in CH}
    boxes = {ch: im.getbbox() for ch, im in ims.items()}
    top = min(b[1] for b in boxes.values() if b)
    bot = max(b[3] for b in boxes.values() if b)
    H = bot - top
    head = bytearray(b"TKF1") + bytes([H])
    data = bytearray()
    for ch in CH:
        b = boxes[ch]
        adv = round(f.getlength(ch)) + (1 if bold else 0)
        if not b:
            head += bytes([0, 0, adv])
            continue
        l, r = b[0], b[2]
        crop = ims[ch].crop((l, top, r, bot))
        px = crop.tobytes()
        head += bytes([(l - f.size) & 255, r - l, adv])
        data += bytes(255 if (bold and p) else min(255, round(p / 17) * 17) for p in px)
    out = os.path.join(HERE, "..", "board", name + ".fnt")
    open(out, "wb").write(bytes(head) + bytes(data))
    print(name, "box", H, "bytes", len(head) + len(data))
