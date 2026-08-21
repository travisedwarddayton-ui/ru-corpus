"""Fold partial reads into the full message they came from.

A bubble at the top or bottom edge of a screenshot is captured half-visible, and
a VLM tile boundary can cut a long bubble in two, so the same message arrives
both whole and in fragments. Exact-similarity dedupe misses these because a
fragment is genuinely a different string. Containment does not: if one message's
tokens are a subset of a longer one's AND they are adjacent in the derived
order, the fragment is that message and its sources merge into it.
"""
import json, os, re, unicodedata

SRC = "corpus/messenger_messages.jsonl"


def norm(s):
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


rows = [json.loads(l) for l in open(SRC)]
by_thread = {}
for r in rows:
    by_thread.setdefault(r["thread"], []).append(r)

kept_all, folded = [], 0
for th, rs in by_thread.items():
    rs.sort(key=lambda r: r["seq"])
    toks = [set(norm(r["text"]).split()) for r in rs]
    dead = set()
    for i, r in enumerate(rs):
        if i in dead or r["kind"] != "message" or len(toks[i]) < 2:
            continue
        for j in range(max(0, i - 6), min(len(rs), i + 7)):
            if j == i or j in dead or rs[j]["kind"] != "message":
                continue
            a, b = toks[i], toks[j]
            if len(b) >= len(a):
                continue
            if len(b & a) / len(b) >= 0.9:          # j is contained in i
                r["sources"].extend(rs[j]["sources"])
                r["n_screenshots"] = len({s["file"] for s in r["sources"]})
                dead.add(j)
                folded += 1
    kept = [r for k, r in enumerate(rs) if k not in dead]
    for pos, r in enumerate(kept):
        r["seq"] = pos
    kept_all.extend(kept)

with open(SRC, "w") as fh:
    for r in kept_all:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
print(f"folded {folded} fragment rows; corpus now {len(kept_all)} rows "
      f"({sum(1 for r in kept_all if r['kind']=='message')} messages)")
