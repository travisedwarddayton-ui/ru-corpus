"""Bubble inventory per screenshot: every bubble region with its measured side.

Used as the fallback side signal for messages tesseract could not read at all
(white text over the busy wallpaper). Bubbles are located from colour alone, so
even an unreadable bubble still has a side and a y-range.
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from binarize import accent_mask, neutral_mask, CONTENT_TOP, CONTENT_BOT


def split_rows(mask, gap=14, min_h=40):
    """Cut a merged colour blob back into bubbles on the blank rows between them."""
    rows = mask.any(1)
    spans, start = [], None
    blank = 0
    for y, on in enumerate(rows):
        if on:
            if start is None:
                start = y
            blank = 0
        elif start is not None:
            blank += 1
            if blank >= gap:
                if y - blank - start >= min_h:
                    spans.append((start, y - blank))
                start = None
    if start is not None and len(rows) - start >= min_h:
        spans.append((start, len(rows)))
    return spans


def inventory(path, theme):
    a = np.array(Image.open(path).convert("RGB"))
    band = np.zeros(a.shape[:2], bool)
    band[CONTENT_TOP:CONTENT_BOT] = True
    out = []
    for side, m in (("outgoing", accent_mask(a, theme)), ("incoming", neutral_mask(a, theme))):
        m = ndimage.binary_closing(m & band, np.ones((13, 13)))
        m = ndimage.binary_opening(m, np.ones((7, 7)))
        for y0, y1 in split_rows(m):
            sub = m[y0:y1]
            if sub.sum() < 6000:
                continue
            xs = np.where(sub.any(0))[0]
            out.append(dict(side=side, y0=int(y0), y1=int(y1),
                            x0=int(xs.min()), x1=int(xs.max()), px=int(sub.sum())))
    return sorted(out, key=lambda d: d["y0"])


if __name__ == "__main__":
    srv = {d["file"]: d for d in json.load(open("work/survey.json"))}
    ocr = {d["file"]: d["theme"] for d in json.load(open("work/ocr_lines.json"))}
    res = {}
    files = sorted(x for x in os.listdir("raw") if x.endswith(".PNG"))
    for i, f in enumerate(files, 1):
        res[f] = inventory(os.path.join("raw", f), ocr.get(f, "orange"))
        if i % 25 == 0:
            print(f"  {i}/{len(files)}", flush=True)
    json.dump(res, open("work/bubbles.json", "w"), indent=1)
    print("bubbles:", sum(len(v) for v in res.values()), "over", len(res), "screenshots")
