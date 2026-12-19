"""Cut each dadi-ji out of the two pictures: white background removed, head to waist, small WebP."""
import sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

def cut(rgb):
    a = np.asarray(rgb).astype(int)
    white = (a.min(axis=2) > 232) & (np.ptp(a, axis=2) < 18)
    lab, _ = ndimage.label(white)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    sizes = np.bincount(lab.ravel())
    ink_rows = np.nonzero((~white).any(axis=1))[0]
    hairline = ink_rows.min() + 0.18 * (ink_rows.max() - ink_rows.min())
    rows = ndimage.center_of_mass(white, lab, range(len(sizes)))
    big = {k for k in range(1, len(sizes)) if sizes[k] > 1500 and rows[k][0] > hairline}   # arm-spoon gaps, not hair shine
    bg = np.isin(lab, list(edge | big))
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    img = rgb.convert("RGBA"); img.putalpha(alpha)
    ys, xs = np.nonzero(~bg)
    top, bottom = ys.min(), ys.max()
    waist = top + int((bottom - top) * 0.56)
    rows = ~bg[top:waist]
    cols = np.nonzero(rows.any(axis=0))[0]
    return img.crop((cols.min(), top, cols.max() + 1, waist))

def figures(path):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(int)
    ink = ~((a.min(axis=2) > 232) & (np.ptp(a, axis=2) < 18))
    used = ink.sum(axis=0) > 3
    runs, start = [], None
    for x, u in enumerate(list(used) + [False]):
        if u and start is None: start = x
        if not u and start is not None:
            if x - start > 80: runs.append((start, x))
            start = None
    return [im.crop((max(0, s - 10), 0, min(im.width, e + 10), im.height)) for s, e in runs]

out, n = sys.argv[1], 0
for path in sys.argv[2:]:
    for fig in figures(path):
        n += 1
        c = cut(fig)
        c = c.resize((round(c.width * 300 / c.height), 300), Image.LANCZOS)
        c.save(f"{out}/dadi{n}.webp", quality=82, method=6)
        print(f"dadi{n}.webp", c.size)
