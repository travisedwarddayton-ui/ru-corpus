"""Stage 2 - deterministic OCR cross-check over every screenshot (CPU).

This is the INDEPENDENT signal against the VLM read: tesseract rus+ukr+eng over
the bubble-layer binarisation, with each text line attributed to a speaker from
the side map rather than from any model output. Lines land in ocr_lines.json
with their bbox so a disputed word can be cropped straight out of the source.
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from binarize import accent_mask, neutral_mask, bubble_fill, CONTENT_TOP, CONTENT_BOT

RAW = "raw"
LUMW = np.array([0.299, 0.587, 0.114])


def detect_theme(a):
    """Which Messenger theme is this thread painted in - decides the accent."""
    o = int(accent_mask(a, "orange").sum())
    b = int(accent_mask(a, "blue").sum())
    return ("orange", o, b) if o >= b else ("blue", o, b)


def layers(a, theme):
    lum = a.astype(np.float32) @ LUMW
    band = np.zeros(a.shape[:2], bool)
    band[CONTENT_TOP:CONTENT_BOT] = True
    ob = bubble_fill(accent_mask(a, theme)) & band
    ib = bubble_fill(neutral_mask(a, theme)) & band
    text = (ob & (lum > 175)) | (ib & (lum < 125))
    side = np.zeros(a.shape[:2], np.uint8)
    side[ib] = 1
    side[ob] = 2
    return text, side


def tsv(img_path):
    r = subprocess.run(["tesseract", img_path, "-", "-l", "rus+ukr+eng",
                        "--psm", "6", "tsv"], capture_output=True, text=True)
    rows = []
    for ln in r.stdout.split("\n")[1:]:
        p = ln.split("\t")
        if len(p) < 12 or p[11].strip() == "":
            continue
        try:
            conf = float(p[10])
        except ValueError:
            continue
        if conf < 0:
            continue
        rows.append(dict(block=int(p[2]), par=int(p[3]), line=int(p[4]),
                         x=int(p[6]), y=int(p[7]), w=int(p[8]), h=int(p[9]),
                         conf=conf, word=p[11]))
    return rows


def side_of(side_map, x, y, w, h):
    patch = side_map[y:y + h, x:x + w]
    if patch.size == 0:
        return "unknown", 0.0
    vals, counts = np.unique(patch[patch > 0], return_counts=True)
    if len(vals) == 0:
        return "unknown", 0.0
    v = int(vals[counts.argmax()])
    frac = float(counts.max() / patch.size)
    return {1: "incoming", 2: "outgoing"}[v], round(frac, 3)


def run(files):
    out = []
    for n, f in enumerate(files, 1):
        path = os.path.join(RAW, f)
        a = np.array(Image.open(path).convert("RGB"))
        theme, o, b = detect_theme(a)
        text, side = layers(a, theme)
        tmp = "/tmp/_bin_%d.png" % os.getpid()
        Image.fromarray(np.where(text, 0, 255).astype(np.uint8)).save(tmp)
        words = tsv(tmp)
        # group words into lines, carry the majority side of the line
        lines = {}
        for w in words:
            k = (w["block"], w["par"], w["line"])
            lines.setdefault(k, []).append(w)
        recs = []
        for k, ws in sorted(lines.items(), key=lambda kv: min(w["y"] for w in kv[1])):
            ws.sort(key=lambda w: w["x"])
            x0 = min(w["x"] for w in ws); y0 = min(w["y"] for w in ws)
            x1 = max(w["x"] + w["w"] for w in ws); y1 = max(w["y"] + w["h"] for w in ws)
            sd, frac = side_of(side, x0, y0, x1 - x0, y1 - y0)
            recs.append(dict(text=" ".join(w["word"] for w in ws),
                             conf=round(sum(w["conf"] for w in ws) / len(ws), 1),
                             bbox=[x0, y0, x1, y1], side=sd, side_frac=frac))
        out.append(dict(file=f, theme=theme, accent_px=dict(orange=o, blue=b), lines=recs))
        print(f"[{n}/{len(files)}] {f} theme={theme} lines={len(recs)}", flush=True)
    return out


if __name__ == "__main__":
    files = sorted(x for x in os.listdir(RAW) if x.lower().endswith(".png"))
    res = run(files)
    json.dump(res, open("work/ocr_lines.json", "w"), ensure_ascii=False, indent=1)
    print("wrote work/ocr_lines.json", sum(len(r["lines"]) for r in res), "lines")
