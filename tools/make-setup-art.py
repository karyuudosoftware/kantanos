#!/usr/bin/python3
"""Draws Kan-chan's pictures for KDE's first-start wizard (plasma-setup), into
system_files/usr/share/kantanos/plasma-setup/:

  kanchan-hello.png      the "Before we get started" page (Kan-chan waving, no bubble: the
                         page's own text is the bubble, so it can be in the person's language)
  kanchan-finished.png   the last page, in place of KDE's mascots: Kan-chan waving with a
                         bubble "All set! Click Finish to sign in."

Run again after changing her everyday look. Needs Pillow and the Inter font.
"""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "system_files/usr/share/kantanos/helper/characters/kan-chan/looks/everyday/full/idle.png")
OUT = os.path.join(ROOT, "system_files/usr/share/kantanos/plasma-setup")
FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


def kan(frac=0.70):
    im = Image.open(SRC).convert("RGBA")
    return im.crop((0, 0, im.width, int(im.height * frac)))


def finished():
    k = kan()
    k = k.resize((k.width * 3 // 2, k.height * 3 // 2), Image.LANCZOS)     # 630 x 945
    font = ImageFont.truetype(FONT, 46)
    lines = ["All set!", "Click Finish", "to sign in."]
    pad, gap = 40, 12
    lh = font.getbbox("Ag")[3] + gap
    bw = max(font.getlength(t) for t in lines) + pad * 2
    bh = lh * len(lines) - gap + pad * 2
    W = int(k.width + bw + 30)
    H = k.height
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(k, (0, 0))
    d = ImageDraw.Draw(out)
    bx, by = k.width + 10, 120
    # a thin grey edge, so the white bubble shows on the wizard's light background too
    edge = "#b9c4d0"
    d.polygon([(bx + 2, by + 66), (bx - 48, by + 96), (bx + 2, by + 126)], fill=edge)
    d.rounded_rectangle((bx - 3, by - 3, bx + bw + 3, by + bh + 3), radius=39, fill=edge)
    d.rounded_rectangle((bx, by, bx + bw, by + bh), radius=36, fill="white")
    # tail pointing left, at her face
    d.polygon([(bx + 4, by + 70), (bx - 42, by + 96), (bx + 4, by + 122)], fill="white")
    for i, t in enumerate(lines):
        d.text((bx + pad, by + pad + i * lh), t, font=font, fill="#142033")
    out.save(os.path.join(OUT, "kanchan-finished.png"), optimize=True)


def hello():
    k = kan()
    k = k.resize((k.width * 3 // 2, k.height * 3 // 2), Image.LANCZOS)
    k.save(os.path.join(OUT, "kanchan-hello.png"), optimize=True)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    finished()
    hello()
    print("ok")
