"""Cut the evidence image for every fact, from the source material itself.

Messenger facts crop the bubble out of the original PNG at full resolution,
with the whole screenshot width kept so the bubble's SIDE (and therefore the
speaker) is visible in the crop rather than asserted in the caption.

Recording facts crop the frame where the on-screen caption for that quote is
displayed. The screen recording renders its own running transcript, so the
quote can be shown as pixels instead of only as text we produced: for each
quote the frames after it was spoken are OCR'd and the best-matching one wins.
"""
import json, os, re, subprocess, unicodedata
from difflib import SequenceMatcher
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VID = f"{ROOT}/work/video/clip.mp4"
OUTD = f"{ROOT}/out/evidence"
os.makedirs(OUTD, exist_ok=True)

rows = [json.loads(l) for l in open(f"{ROOT}/corpus/messenger_messages.jsonl")]
bubbles = json.load(open(f"{ROOT}/work/bubbles.json"))


def norm(s):
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    return re.sub(r"[^a-z0-9а-яё ]", " ", s)


def msg(seq, thread):
    return next(r for r in rows if r["seq"] == seq and r["thread"] == thread)


def crop_msg(r, fid, n):
    """Crop the bubble; fall back to the matched OCR box if no bubble covers it.

    A message seen in several screenshots has several candidate boxes, and the
    token vote can occasionally return a box that spans most of a screen. Take
    the tightest plausible one so the crop shows the quoted bubble and not the
    whole thread around it.
    """
    cands = [s for s in r["sources"] if s.get("bbox")
             and 30 <= s["bbox"][3] - s["bbox"][1] <= 900]
    src = min(cands, key=lambda s: s["bbox"][3] - s["bbox"][1]) if cands else r["sources"][0]
    f, bb = src["file"], src.get("bbox")
    im = Image.open(f"{ROOT}/raw/{f}").convert("RGB")
    y0, y1 = (bb[1], bb[3]) if bb else (345, 2600)
    cand = [b for b in bubbles.get(f, []) if b["side"] == r["side"]
            and b["y1"] > y0 - 10 and b["y0"] < y1 + 10]
    if cand:
        y0 = min(min(b["y0"] for b in cand), y0)
        y1 = max(max(b["y1"] for b in cand), y1)
    if y1 - y0 > 1100:                       # a runaway match: keep it readable
        y1 = y0 + 1100
    box = (0, max(345, y0 - 26), im.width, min(2600, y1 + 26))
    p = f"{OUTD}/{fid}_{n}_{f.replace('.PNG','')}.png"
    im.crop(box).save(p)
    return p, f, box


def frame(t):
    p = "/tmp/_fr.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", VID,
                    "-frames:v", "1", p], check=True)
    return p


def ocr_frame(p):
    r = subprocess.run(["tesseract", p, "-", "-l", "eng", "--psm", "6"],
                       capture_output=True, text=True)
    return norm(r.stdout)


def trim_caption(im):
    """Drop the empty half of the frame so the caption is readable on the page.

    The capture is a dark screen with the running caption at the top; keeping the
    black area below it only shrinks the text when the frame is scaled to fit.
    """
    import numpy as np
    a = np.array(im.convert("L"))
    rows = np.where((a > 90).sum(1) > 4)[0]
    if len(rows) == 0:
        return im
    y0, y1 = max(0, rows.min() - 12), min(im.height, rows.max() + 14)
    if y1 - y0 < 60:
        return im
    return im.crop((0, y0, im.width, y1))


def crop_video(quote, t, fid, n):
    """Find the frame whose on-screen caption shows this quote."""
    q = norm(quote)
    key = " ".join(q.split()[:9])
    best = (0.0, None, None)
    for dt in range(2, 40, 3):
        p = frame(t + dt)
        txt = ocr_frame(p)
        s = max((SequenceMatcher(None, key, txt[i:i + len(key)]).ratio()
                 for i in range(0, max(1, len(txt) - len(key)), 12)), default=0.0)
        if s > best[0]:
            im = Image.open(p).convert("RGB")
            best = (s, im.copy(), t + dt)
        if s > 0.92:
            break
    if best[1] is None:
        return None, None, 0.0
    out = f"{OUTD}/{fid}_{n}_t{int(best[2])}.png"
    trim_caption(best[1]).save(out)
    return out, best[2], round(best[0], 2)


if __name__ == "__main__":
    facts = json.load(open(f"{ROOT}/work/facts.json"))
    for fact in facts["facts"]:
        for n, ev in enumerate(fact["evidence"]):
            if ev["type"] == "msg":
                r = msg(ev["seq"], ev["thread"])
                p, f, box = crop_msg(r, fact["id"], n)
                ev.update(image=os.path.relpath(p, ROOT), source_file=f,
                          crop_box=list(box), text=r["text"], side=r["side"],
                          side_basis=r["side_basis"], speaker=r["speaker"])
                print(f"{fact['id']}.{n} msg  {f} y{box[1]}-{box[3]}  {r['text'][:60]}")
            elif ev["type"] == "msg_olena":
                r = msg(ev["seq"], "Olena Kryuchenko")
                p, f, box = crop_msg(r, fact["id"], n)
                ev.update(image=os.path.relpath(p, ROOT), source_file=f,
                          crop_box=list(box), text=r["text"], side=r["side"],
                          side_basis=r["side_basis"], speaker=r["speaker"])
                print(f"{fact['id']}.{n} msg  {f} y{box[1]}-{box[3]}  {r['text'][:60]}")
            elif ev["type"] == "pitch":
                ev.update(image="out/evidence/F04_pitch.png")
                print(f"{fact['id']}.{n} pitch plot")
            else:
                p, tt, score = crop_video(ev["quote"], ev["t"], fact["id"], n)
                ev.update(image=None if not p else os.path.relpath(p, ROOT),
                          caption_frame_t=tt, caption_match=score)
                print(f"{fact['id']}.{n} vid  t={ev['t']} caption@{tt} match={score}  "
                      f"{ev['quote'][:60]}")
    json.dump(facts, open(f"{ROOT}/work/facts_evidenced.json", "w"),
              ensure_ascii=False, indent=1)
    print("wrote work/facts_evidenced.json")
