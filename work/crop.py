"""Crop a message's region out of its source screenshot for eyeball verification."""
import json, sys, os
from PIL import Image

rows = [json.loads(l) for l in open("corpus/messenger_messages.jsonl")]


def find(sub):
    return [r for r in rows if sub.lower() in r["text"].lower()]


def crop(r, pad=70, out=None, idx=0):
    s = r["sources"][idx]
    bb = s.get("bbox")
    im = Image.open(os.path.join("raw", s["file"])).convert("RGB")
    if bb:
        box = (0, max(0, bb[1] - pad), im.width, min(im.height, bb[3] + pad))
    else:
        box = (0, 345, im.width, 2600)
    c = im.crop(box)
    out = out or f"work/preview/crop_{s['file'].replace('.PNG','')}_{bb[1] if bb else 0}.png"
    c.save(out)
    return out, s["file"], box


if __name__ == "__main__":
    for sub in sys.argv[1:]:
        hits = find(sub)
        print(f"--- {sub!r}: {len(hits)} hits")
        for r in hits[:1]:
            p, f, box = crop(r)
            print(f"    {r['side']:9s} basis={r['side_basis']:18s} conf={r['side_confidence']} "
                  f"srcs={r['n_screenshots']} -> {p}  ({f} y{box[1]}-{box[3]})")
            print(f"    text: {r['text'][:110]}")
