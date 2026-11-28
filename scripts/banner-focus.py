"""Finds where each banner's rate-up character (or weapon) sits in the banner's art: banners/focus.json.

The site morphs a rate-up tile of the 6-star history into that spot when a banner's card opens, so it needs
the spot as data (no detection at run time).

    python scripts/banner-focus.py [--check <folder>]

- Headhunting banners with game-screen art (banners/game/<pool>.webp, 1024x576): the main figure's face, found with
  nagadomi's lbpcascade_animeface (OpenCV's CascadeClassifier; MIT, https://github.com/nagadomi/lbpcascade_animeface,
  save lbpcascade_animeface.xml next to this script or set ANIMEFACE_CASCADE). Candidates must sit on the operator
  layer (banners/game/layers/<pool>-op.webp: the motif's small second figure doesn't count) and be at least 100px;
  the largest wins. A banner the cascade misses or gets wrong is in MANUAL (it wins).
- Arsenal Issues (banners/layers/<pool>.webp, the weapon on transparency, same 1024x576 frame): the weapon layer's
  box (pixels with alpha over 40).

focus.json: { "<pool id>": { "x", "y", "w", "h" } }, the box's centre and size as fractions of the art's width and
height (so the same for any size of the picture). Pool ids are the canonical ones the site uses (weponbox_...).
--check <folder> writes every box drawn on its art to <folder>/focus-check.png for a look.

Needs Pillow, NumPy and OpenCV (opencv-python-headless 4.x; 5.x has no CascadeClassifier).
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1024, 576
CASCADE = os.environ.get('ANIMEFACE_CASCADE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lbpcascade_animeface.xml'))
# Faces the cascade misses or gets wrong: pool id -> x, y, size of a square box in art pixels (found by eye on a grid).
MANUAL = {
    'special_1_2_1': (440, 170, 125),
}


def alpha_box(path, threshold=40):
    a = np.array(Image.open(path).convert('RGBA'))[:, :, 3]
    ys, xs = np.where(a > threshold)
    return (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1) if len(xs) else None, a


def faces():
    import cv2
    casc = cv2.CascadeClassifier(CASCADE)
    if casc.empty():
        sys.exit(f'No cascade at {CASCADE}')
    db = json.load(open(os.path.join(ROOT, 'banners.json'), encoding='utf-8'))
    out = {}
    for pool, v in db.items():
        art = os.path.join(ROOT, 'banners', 'game', pool + '.webp')
        op = os.path.join(ROOT, 'banners', 'game', 'layers', pool + '-op.webp')
        if not (v.get('gameArt') and v.get('rateUpIds') and os.path.exists(art) and os.path.exists(op)):
            continue
        gray = cv2.equalizeHist(cv2.cvtColor(np.array(Image.open(art).convert('RGB')), cv2.COLOR_RGB2GRAY))
        _, alpha = alpha_box(op)
        found = [(x, y, w, h) for (x, y, w, h) in casc.detectMultiScale(gray, scaleFactor=1.05, minNeighbors=2, minSize=(36, 36))
                 if w >= 100 and alpha[min(H - 1, y + h // 2), min(W - 1, x + w // 2)] > 40]
        if pool in MANUAL:
            x, y, w = MANUAL[pool]
            h = w
        elif found:
            x, y, w, h = max(found, key=lambda f: f[2])
        else:
            print('no face:', pool)
            continue
        out[pool] = (x, y, w, h)
    return out


def weapons():
    out = {}
    folder = os.path.join(ROOT, 'banners', 'layers')
    for f in sorted(os.listdir(folder)):
        pool = f[:-5]
        if not f.endswith('.webp') or not pool.startswith(('weponbox_', 'weaponbox_', 'rerun_wpn_')) or 'constant' in pool:
            continue
        box, _ = alpha_box(os.path.join(folder, f))
        if box:
            out[pool] = (box[0], box[1], box[2] - box[0], box[3] - box[1])
    return out


def main():
    boxes = {**faces(), **weapons()}
    table = {p: {'x': round((x + w / 2) / W, 4), 'y': round((y + h / 2) / H, 4), 'w': round(w / W, 4), 'h': round(h / H, 4)} for p, (x, y, w, h) in sorted(boxes.items())}
    with open(os.path.join(ROOT, 'banners', 'focus.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(table, f, indent=1)
        f.write('\n')
    print(len(table), 'boxes written to banners/focus.json')
    if '--check' in sys.argv:
        out = sys.argv[sys.argv.index('--check') + 1]
        os.makedirs(out, exist_ok=True)
        pools = sorted(boxes)
        cols = 4
        sheet = Image.new('RGB', (cols * 384, 216 * ((len(pools) + cols - 1) // cols)), (30, 30, 30))
        for n, p in enumerate(pools):
            flat = os.path.join(ROOT, 'banners', 'game', p + '.webp')
            if not os.path.exists(flat):
                flat = os.path.join(ROOT, 'banners', p + '.webp')
            if not os.path.exists(flat):
                flat = os.path.join(ROOT, 'banners', 'layers', p + '.webp')
            im = Image.open(flat).convert('RGB').resize((W, H))
            x, y, w, h = boxes[p]
            d = ImageDraw.Draw(im)
            d.rectangle([x, y, x + w, y + h], outline=(255, 40, 40), width=4)
            d.text((8, 8), p, fill=(255, 255, 0))
            sheet.paste(im.resize((384, 216)), ((n % cols) * 384, (n // cols) * 216))
        sheet.save(os.path.join(out, 'focus-check.png'))


main()
