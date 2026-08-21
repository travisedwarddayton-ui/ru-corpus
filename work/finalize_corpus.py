"""Stage 4b - resolve speaker per message, topologically order, export the corpus.

Side resolution: the deterministic bubble map (stage 2) outranks the VLM's own
"left/right" claim whenever it actually matched the line, because it is measured
from pixels rather than asserted by a model. Disagreements are kept in the row.

Ordering: each screenshot contributes only the relative order of the messages it
shows. Those edges form a DAG over unique messages; the corpus order is its
topological order (Kahn, ties broken by first-seen screenshot then y position).
Edges that would close a cycle are dropped and reported instead of silently
reordering the thread.
"""
import json, os, re
from collections import defaultdict, Counter

WORK = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(WORK), "corpus")
os.makedirs(OUT, exist_ok=True)

# who owns each side, established from the threads themselves (see dossier):
# the phone owner writes the accent-coloured bubbles on the right.
OWNER = "Ira (phone owner)"


def resolve_side(nd):
    vlm = Counter(s for s in nd["sides_vlm"] if s in ("incoming", "outgoing", "center"))
    ocr = Counter(s for src, s in zip(nd["sources"], nd["sides_ocr"])
                  if s in ("incoming", "outgoing") and src.get("ocr_match", 0) >= 0.55)
    span = Counter(s for src, s in zip(nd["sources"], nd["sides_ocr"])
                   if s in ("incoming", "outgoing") and src.get("ocr_match", 1) == 0.0)
    if ocr:
        side, n = ocr.most_common(1)[0]
        basis, conf = "bubble-colour map", round(n / sum(ocr.values()), 2)
    elif span:
        side, n = span.most_common(1)[0]
        basis, conf = "bubble-span", round(n / sum(span.values()), 2)
    elif vlm:
        side, n = vlm.most_common(1)[0]
        basis, conf = "VLM only", round(n / sum(vlm.values()), 2)
    else:
        return "unknown", "none", 0.0, False
    agree = bool(vlm) and vlm.most_common(1)[0][0] == side
    return side, basis, conf, agree


def toposort(n, edges, first_seen):
    indeg = [0] * n
    adj = defaultdict(set)
    dropped = []
    for a, bs in edges.items():
        for b in bs:
            if b not in adj[a]:
                adj[a].add(b)
    # drop back-edges that would create a cycle, cheapest-first by DFS colouring
    colour = [0] * n
    order_edges = defaultdict(set)

    def dfs(u, stack):
        colour[u] = 1
        for v in sorted(adj[u]):
            if colour[v] == 1:
                dropped.append((u, v))
                continue
            order_edges[u].add(v)
            if colour[v] == 0:
                dfs(v, stack)
        colour[u] = 2

    for u in range(n):
        if colour[u] == 0:
            dfs(u, [])
    for a, bs in order_edges.items():
        for b in bs:
            indeg[b] += 1
    ready = sorted([i for i in range(n) if indeg[i] == 0], key=lambda i: first_seen[i])
    out = []
    while ready:
        u = ready.pop(0)
        out.append(u)
        for v in sorted(order_edges.get(u, ())):
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
        ready.sort(key=lambda i: first_seen[i])
    return out, dropped


corpus = json.load(open(f"{WORK}/corpus_raw.json"))
rows, report = [], {}
for th, d in corpus.items():
    nodes = d["nodes"]
    if not nodes:
        continue
    first_seen = []
    for nd in nodes:
        s = nd["sources"][0]
        y = (s.get("bbox") or [0, 10 ** 9])[1]
        first_seen.append((s["file"], y))
    order, dropped = toposort(len(nodes), {int(k): v for k, v in d["edges"].items()},
                              first_seen)
    missing = [i for i in range(len(nodes)) if i not in set(order)]
    order += sorted(missing, key=lambda i: first_seen[i])
    for pos, i in enumerate(order):
        nd = nodes[i]
        side, basis, conf, agree = resolve_side(nd)
        speaker = {"outgoing": OWNER, "incoming": th, "center": "(separator)"}.get(side, "UNRESOLVED")
        rows.append(dict(thread=th, seq=pos, msg_id=f"{th[:3].lower()}-{i:04d}",
                         kind=nd["kind"], speaker=speaker, side=side,
                         side_basis=basis, side_confidence=conf, side_agreement=agree,
                         text=nd["text"], n_screenshots=len(nd["sources"]),
                         sources=nd["sources"]))
    report[th] = dict(unique_messages=len(nodes), screenshots=len(d["files"]),
                      dropped_order_edges=len(dropped), unordered_appended=len(missing))

with open(f"{OUT}/messenger_messages.jsonl", "w") as fh:
    for r in rows:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")

sides = Counter(r["side"] for r in rows)
basis = Counter(r["side_basis"] for r in rows)
disagree = [r for r in rows if r["side_basis"] == "bubble-colour map" and not r["side_agreement"]]
print(json.dumps(report, indent=1, ensure_ascii=False))
print("rows:", len(rows), "| sides:", dict(sides), "| basis:", dict(basis))
print("VLM/pixel side disagreements:", len(disagree))
json.dump([dict(text=r["text"][:120], side=r["side"], src=r["sources"][0]["file"])
           for r in disagree[:40]], open(f"{WORK}/side_disagreements.json", "w"),
          ensure_ascii=False, indent=1)
