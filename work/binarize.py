"""Turn a Messenger screenshot into black-on-white text + a per-pixel side map.

Messenger paints outgoing text WHITE on the theme accent and incoming text DARK
on a neutral surface, so a single threshold can never read both. We build the
two text layers separately from their own backgrounds and composite them, which
also yields a side map: any OCR box can then be attributed to a speaker from
geometry alone rather than from a model's guess.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

CONTENT_TOP, CONTENT_BOT = 345, 2600


def accent_mask(a, theme):
    r, g, b = (a[..., i].astype(np.int16) for i in range(3))
    if theme == "orange":
        return (r > 140) & (r - g > 55) & (r - b > 80)
    return (b > 180) & (b - r > 130) & (b - g > 60)          # messenger blue


def neutral_mask(a, theme):
    mx, mn = a.max(2).astype(np.int16), a.min(2).astype(np.int16)
    if theme == "orange":
        return (mn > 200) & (mx - mn < 30) & (mx < 252)       # cream surface
    return (mn > 215) & (mx - mn < 40) & (mx > 245)           # blue-theme surface


def bubble_fill(mask, close=25, min_px=4000):
    """Grow a colour mask into solid bubble regions and drop specks."""
    m = ndimage.binary_closing(mask, np.ones((close, close)))
    m = ndimage.binary_fill_holes(m)
    lab, n = ndimage.label(m)
    if n:
        sizes = ndimage.sum(m, lab, range(1, n + 1))
        keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= min_px])
        m = keep
    return m


def render(path, theme):
    a = np.array(Image.open(path).convert("RGB"))
    lum = a.astype(np.float32) @ np.array([0.299, 0.587, 0.114])
    band = np.zeros(a.shape[:2], bool)
    band[CONTENT_TOP:CONTENT_BOT] = True

    out_bub = bubble_fill(accent_mask(a, theme)) & band
    in_bub = bubble_fill(neutral_mask(a, theme)) & band

    text = np.ones(a.shape[:2], np.uint8) * 255
    text[out_bub & (lum > 175)] = 0            # white glyphs on the accent
    text[in_bub & (lum < 125)] = 0             # dark glyphs on the neutral surface

    side = np.zeros(a.shape[:2], np.uint8)     # 0 none, 1 incoming, 2 outgoing
    side[in_bub] = 1
    side[out_bub] = 2
    return text, side, out_bub, in_bub


if __name__ == "__main__":
    for f, th in [("IMG_8100", "orange"), ("IMG_8038", "blue"), ("IMG_8178", "orange")]:
        t, s, ob, ib = render(f"raw/{f}.PNG", th)
        Image.fromarray(t).save(f"work/{f}_bin.png")
        print(f, "text px", int((t == 0).sum()), "out bubble px", int(ob.sum()),
              "in bubble px", int(ib.sum()))
