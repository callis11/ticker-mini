# Bakes the Mini's letter files (board/*.fnt) from the classic X11 "Helvetica Bold" dot fonts: letters that were
# drawn by hand for each size, dot by dot, so they stay crisp and bold on an LED panel (no soft edges, nothing
# thickened by a program).  Run once on a desk computer:  python3 tools/make_font.py
#
#   h8, h10, h12, h14    all the letters, 8 / 10 / 12 / 14 dots: labels, team names, the bottom line, trivia
#   d18, d24             just the digits, big, for the scores
#
# The fonts (tools/fonts/helvB*.pcf.gz) are Adobe's, given to the X Window System; tools/fonts/COPYRIGHT has their
# notice, which allows using, copying and distributing them as long as the notice comes along.
#
# File: b"TKF2", box height, rows from the top of the box down to the top of a capital letter, then for each
# character from space to ~: left, width, advance; then each character's dots, row by row, one BIT per dot
# (each row starts on a new byte, leftmost dot = highest bit).  A whole alphabet is about 1 KB in memory.
import os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
CH = [chr(c) for c in range(32, 127)]

for name, size, only in (("h8", 8, None), ("h10", 10, None), ("h12", 12, None), ("h14", 14, None),
                         ("d18", 18, "0123456789"), ("d24", 24, "0123456789")):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", "helvB%02d.pcf.gz" % size), size)
    ims = {}
    for ch in CH:
        im = Image.new("L", (size * 3, size * 3), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        if only is None or ch in only:
            d.text((size, size), ch, font=f, fill=255)
        ims[ch] = im
    boxes = {ch: im.getbbox() for ch, im in ims.items()}
    used = [b for b in boxes.values() if b]
    cap = boxes["H" if only is None else only[0]][1]
    top = min(b[1] for ch, b in boxes.items() if b and (ch.isalnum() or only))     # only letters and digits may
    bot = max(b[3] for b in used)                                                   # stick up above a capital
    H = bot - top
    head = bytearray(b"TKF2") + bytes([H, cap - top])
    data = bytearray()
    for ch in CH:
        b = boxes[ch]
        adv = round(f.getlength(ch)) if (only is None or ch in only) else 0
        if not b:
            head += bytes([0, 0, adv])
            continue
        l, r = b[0], b[2]
        crop = ims[ch].crop((l, top, r, bot))               # (anything above the box, like the tip of ` , is cut)
        w = r - l
        head += bytes([(l - size) & 255, w, adv])
        px = crop.load()
        for y in range(H):
            row = bytearray((w + 7) // 8)
            for x in range(w):
                if px[x, y]:
                    row[x >> 3] |= 0x80 >> (x & 7)
            data += row
    out = os.path.join(HERE, "..", "board", name + ".fnt")
    open(out, "wb").write(bytes(head) + bytes(data))
    print(name, "box", H, "capital starts at row", cap - top, "bytes", len(head) + len(data))
