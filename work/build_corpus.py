"""Stage 4 - reconcile the two extractions into one ordered, deduplicated corpus.

Two independent reads exist per screenshot: the VLM transcription (primary) and
the tesseract-over-bubble-layers read (cross-check, and the only source of a
speaker side that no model guessed). They are joined per message by fuzzy text
match, which also yields an agreement score.

Ordering is the hard part: 129 screenshots of a scrolling thread overlap
heavily and the capture order is not the message order. So no global sort is
invented. Each screenshot only asserts the RELATIVE order of the messages
visible in it; those become edges in a DAG over unique messages and the corpus
is its topological order. Anything that cannot be ordered that way is reported
rather than guessed.
"""
import json, os, re, unicodedata
from binarize import CONTENT_TOP, CONTENT_BOT
from collections import defaultdict
from difflib import SequenceMatcher

WORK = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, WORK)


def norm(s):
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def sim(a, b):
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()



def tokens(n):
    return {t for t in n.split() if len(t) >= 4}


def vote_side(n, ocr_lines):
    """Which bubble does this VLM message sit in - decided by pixels, not by the model.

    Every OCR line that shares enough tokens with the message is taken to belong
    to the same bubble; each votes its own measured side, weighted by the share
    of the line we could match. The union of their boxes becomes the evidence
    box used later to crop the message out of the screenshot.
    """
    want = tokens(n)
    hits = []
    if want:
        for L in ocr_lines:
            lt = tokens(norm(L["text"]))
            if not lt:
                continue
            inter = sum(1 for t in lt if t in want or any(sim(t, w) > 0.86 for w in want))
            share = inter / len(lt)
            if inter >= 1 and share >= 0.6:
                hits.append((share, inter, L))
    if not hits:
        return dict(side="unknown", score=0.0, matched_text=None, bbox=None, n_lines=0), []
    w = defaultdict(float)
    for share, inter, L in hits:
        if L["side"] in ("incoming", "outgoing"):
            w[L["side"]] += share * inter
    boxes = [L["bbox"] for _, _, L in hits]
    bbox = [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]
    if not w:
        return dict(side="unknown", score=0.0, matched_text=None, bbox=bbox,
                    n_lines=len(hits)), boxes
    side = max(w, key=w.get)
    score = round(w[side] / sum(w.values()), 3)
    txt = " ".join(L["text"] for _, _, L in sorted(hits, key=lambda h: h[2]["bbox"][1]))
    return dict(side=side, score=score, matched_text=txt[:400], bbox=bbox,
                n_lines=len(hits)), boxes


SEP_RE = re.compile(r"^(пн|вт|ср|чт|пт|сб|вс|mon|tue|wed|thu|fri|sat|sun)?\s*\d{1,2}[:.]\d{2}$",
                    re.I)


BUBBLES = json.load(open(f"{WORK}/bubbles.json")) if os.path.exists(f"{WORK}/bubbles.json") else {}


def fill_from_bubbles(f, out):
    """Second pass: give a side to messages tesseract never read.

    Their position is bracketed by the neighbours that DID match, and the bubble
    inventory says which side owns that stretch of the screenshot. This is still
    a pixel measurement, just an indirect one, so it is recorded as its own
    basis rather than being passed off as a direct match.
    """
    bubs = BUBBLES.get(f) or []
    if not bubs:
        return
    known = [(i, m["ocr_bbox"]) for i, m in enumerate(out) if m.get("ocr_bbox")]
    if not known:
        return
    for i, m in enumerate(out):
        if m.get("ocr_bbox") or m["kind"] == "separator":
            continue
        prev = max((k for k in known if k[0] < i), key=lambda k: k[0], default=None)
        nxt = min((k for k in known if k[0] > i), key=lambda k: k[0], default=None)
        lo = prev[1][3] if prev else CONTENT_TOP
        hi = nxt[1][1] if nxt else CONTENT_BOT
        if hi - lo < 20:
            continue
        cand = [b for b in bubs if b["y1"] > lo and b["y0"] < hi]
        if not cand:
            continue
        sides = {s_ for s_ in (b["side"] for b in cand)}
        if len(sides) != 1:
            continue                       # ambiguous stretch - leave it to the VLM
        b = cand[0]
        m["side_ocr"] = cand[0]["side"]
        m["ocr_match"] = 0.0
        m["side_basis_hint"] = "bubble-span"
        m["ocr_bbox"] = [min(c["x0"] for c in cand), min(c["y0"] for c in cand),
                         max(c["x1"] for c in cand), max(c["y1"] for c in cand)]


def load():
    vlm = {d["file"]: d for d in json.load(open(f"{WORK}/vlm_lines.json"))}
    ocr = {d["file"]: d for d in json.load(open(f"{WORK}/ocr_lines.json"))}
    srv = {d["file"]: d for d in json.load(open(f"{WORK}/survey.json"))}
    return vlm, ocr, srv


def thread_of(header_raw):
    """Clean the OCR'd header into a thread key."""
    s = re.sub(r"[^A-Za-zА-Яа-яЁё ]", " ", header_raw or "")
    s = re.sub(r"\s+", " ", s).strip()
    for known in ("Katerina Verguelis", "Olena Kryuchenko"):
        if sim(norm(s), norm(known)) > 0.6 or norm(known).split()[0] in norm(s):
            return known
    return s or "UNKNOWN"


def image_messages(f, vlm, ocr):
    """Ordered messages for one screenshot, VLM text + OCR-derived side."""
    ocr_lines = ocr.get(f, {}).get("lines", [])
    seen, out = [], []
    for tile in vlm.get(f, {}).get("tiles", []):
        for it in tile.get("items", []):
            text = str(it.get("text") or "").strip()
            if not text:
                continue
            n = norm(text)
            if not n:
                continue
            kind = it.get("kind") or "message"
            if kind != "separator" and SEP_RE.match(text.strip()):
                kind = "separator"
            # collapse repeats across the tile overlap
            dup = next((o for o in out if sim(o["n"], n) > 0.90), None)
            if dup:
                dup["tiles"].append(tile["tile_y"])
                continue
            # Side from the deterministic map. A VLM item is a WHOLE bubble
            # while tesseract emits one line at a time, so comparing the two as
            # strings scores badly on exactly the long messages that matter.
            # Match on shared tokens instead and let every line that belongs to
            # this bubble vote, weighted by how much of it we recognised.
            side_v, bbs = vote_side(n, ocr_lines)
            out.append(dict(text=text, n=n, kind=kind,
                            side_vlm={"left": "incoming", "right": "outgoing",
                                      "center": "center"}.get(it.get("side"), "unknown"),
                            side_ocr=side_v["side"], ocr_text=side_v["matched_text"],
                            ocr_match=side_v["score"], ocr_bbox=side_v["bbox"],
                            ocr_lines_matched=side_v["n_lines"],
                            tiles=[tile["tile_y"]]))
    fill_from_bubbles(f, out)
    return out


def main():
    vlm, ocr, srv = load()
    files = sorted(vlm)
    threads = defaultdict(list)
    for f in files:
        threads[thread_of(srv.get(f, {}).get("header_raw"))].append(f)

    corpus = {}
    for th, fs in threads.items():
        nodes, order_edges = [], defaultdict(set)
        for f in sorted(fs):
            msgs = image_messages(f, vlm, ocr)
            ids = []
            for m in msgs:
                hit = next((i for i, nd in enumerate(nodes) if sim(nd["n"], m["n"]) > 0.88), None)
                if hit is None:
                    nodes.append(dict(n=m["n"], text=m["text"], kind=m["kind"],
                                      sides_vlm=[m["side_vlm"]], sides_ocr=[m["side_ocr"]],
                                      sources=[dict(file=f, bbox=m["ocr_bbox"],
                                                    ocr_match=m["ocr_match"],
                                                    ocr_text=m["ocr_text"])]))
                    hit = len(nodes) - 1
                else:
                    nd = nodes[hit]
                    nd["sides_vlm"].append(m["side_vlm"])
                    nd["sides_ocr"].append(m["side_ocr"])
                    nd["sources"].append(dict(file=f, bbox=m["ocr_bbox"],
                                              ocr_match=m["ocr_match"], ocr_text=m["ocr_text"]))
                    if len(m["text"]) > len(nd["text"]):
                        nd["text"] = m["text"]
                ids.append(hit)
            for a, b in zip(ids, ids[1:]):
                if a != b:
                    order_edges[a].add(b)
        corpus[th] = dict(nodes=nodes, edges={k: sorted(v) for k, v in order_edges.items()},
                          files=sorted(fs))
    json.dump(corpus, open(f"{WORK}/corpus_raw.json", "w"), ensure_ascii=False, indent=1)
    for th, d in corpus.items():
        print(f"{th}: {len(d['files'])} screenshots -> {len(d['nodes'])} unique messages, "
              f"{sum(len(v) for v in d['edges'].values())} order edges")


if __name__ == "__main__":
    main()
