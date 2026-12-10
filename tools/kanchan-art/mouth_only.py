"""Kan-chan art: the talking faces change her mouth and nothing else.

The talk1/talk2 face pictures in looks/<look>/full/ are rectangles cut from separately drawn
frames, so besides the mouth they carry strands of hair, the rim of her glasses and the
headset's microphone, drawn a little differently from full/idle.png. Pasted on and off while
she speaks, those flicker. This keeps only a soft oval around the mouth in each of them: where
the mouth differs from idle (thin differences such as hair strands are ignored), the same oval
for talk1 and talk2, faded at the edge. Run it once, right after make_full.py (on pictures it
has already trimmed it finds a slightly smaller oval each time).

  python mouth_only.py <pack dir> [look ...]
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TALK = ("talk1", "talk2")
THRESHOLD = 40        # how different a pixel must be from idle to count
THIN = 5              # differences thinner than this many pixels (hair lines) don't count
REACH_X, REACH_Y = 10, 5   # how far from the mouth's middle its thin parts can be
PAD = 5               # room around the mouth
FEATHER = 3           # soft edge
# looks where finding the mouth goes wrong, oval set by eye (patch pixels; may reach past an
# edge): blazer-black's wide smile pulls the found box into her hair; spring's face picture
# sits a little low, so the top of its mouth is cut off and nothing is found
BY_HAND = {"blazer-black": (13, 10, 57, 38), "spring": (19, -6, 53, 21)}


def mouth_box(idle, patch, x, y):
    """Where this picture's mouth differs from idle, in patch pixels (or None)."""
    under = np.asarray(idle.crop((x, y, x + patch.width, y + patch.height)), dtype=np.int16)
    over = np.asarray(patch, dtype=np.int16)
    diff = np.abs(over[..., :3] - under[..., :3]).max(axis=2)
    seen = (diff > THRESHOLD) & (over[..., 3] > 128)
    m = Image.fromarray((seen * 255).astype(np.uint8))
    thick = m.filter(ImageFilter.MinFilter(THIN)).filter(ImageFilter.MaxFilter(THIN))
    core = thick.getbbox()
    if not core:
        return None
    # then the mouth's thin parts too (a smile's corners, the line of the teeth), as long as
    # they're close to it: hair strands are further out
    x0, y0, x1, y1 = core
    near = np.zeros_like(seen)
    near[max(0, y0 - REACH_Y):y1 + REACH_Y, max(0, x0 - REACH_X):x1 + REACH_X] = True
    return Image.fromarray(((seen & near) * 255).astype(np.uint8)).getbbox()


def fix(pack, look):
    full = os.path.join(pack, "looks", look, "full")
    try:
        faces = json.load(open(os.path.join(full, "faces.json"), encoding="utf-8"))
    except OSError:
        return
    idle = Image.open(os.path.join(full, "idle.png")).convert("RGBA")
    patches = {t: Image.open(os.path.join(full, t + ".png")).convert("RGBA") for t in TALK if t in faces}
    if not patches:
        return
    first = next(iter(patches.values()))
    if look in BY_HAND:
        x0, y0, x1, y1 = BY_HAND[look]
    else:
        boxes = [b for t, p in patches.items() if (b := mouth_box(idle, p, *faces[t]))]
        if not boxes:
            print(f"{look}: no mouth found, left as it was (add it to BY_HAND)")
            return
        x0 = max(0, min(b[0] for b in boxes) - PAD)
        y0 = max(0, min(b[1] for b in boxes) - PAD)
        x1 = min(first.width, max(b[2] for b in boxes) + PAD)
        y1 = min(first.height, max(b[3] for b in boxes) + PAD)
    share = (x1 - x0) * (y1 - y0) / (first.width * first.height)
    oval = Image.new("L", first.size, 0)
    ImageDraw.Draw(oval).ellipse((x0, y0, x1, y1), fill=255)
    oval = oval.filter(ImageFilter.GaussianBlur(FEATHER))
    for t, p in patches.items():
        a = np.minimum(np.asarray(oval), np.asarray(p.getchannel("A")))
        p.putalpha(Image.fromarray(a.astype(np.uint8)))
        p.save(os.path.join(full, t + ".png"), optimize=True)
    note = "  CHECK: the oval covers most of the picture" if share > 0.6 else ""
    print(f"{look}: mouth oval {x1 - x0}x{y1 - y0} at {x0},{y0} ({share:.0%} of the picture){note}")


def main():
    pack = sys.argv[1]
    looks = sys.argv[2:] or sorted(os.listdir(os.path.join(pack, "looks")))
    for look in looks:
        fix(pack, look)


if __name__ == "__main__":
    main()
