"""Re-run only the tiles whose JSON did not parse, then salvage what is there.

3.9% of tiles came back as truncated JSON (max_tokens) or a repetition loop.
Rather than drop that text, retry the tile with a larger budget and, failing
that, salvage every COMPLETE object from the partial array - a cut-off reply
still carries whole messages before the cut.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vlm_pass as V

OBJ = re.compile(r'\{[^{}]*"text"\s*:\s*"(?:[^"\\]|\\.)*"[^{}]*\}')


def salvage(raw):
    if not raw:
        return []
    out = []
    for m in OBJ.finditer(raw):
        try:
            out.append(json.loads(m.group(0)))
        except json.JSONDecodeError:
            pass
    clean, seen = [], set()
    for o in out:
        t = str(o.get("text") or "").strip()
        if not t or t in seen:
            continue
        seen.add(t)
        clean.append(o)
    # the 7B's failure mode is an invented incrementing clock ("SAT 19:29",
    # "SAT 19:30", ...) - unique strings, so the dedupe above cannot see it.
    clocky = sum(1 for o in clean if re.search(r"\d{1,2}[:.]\d{2}\s*$", str(o.get("text") or "")))
    if len(clean) > 18 and clocky > 0.6 * len(clean):
        return []
    return clean


data = {d["file"]: d for d in json.load(open("work/vlm_lines.json"))}
bad = [(f, i) for f, d in data.items() for i, t in enumerate(d["tiles"]) if not t["ok"]]
print(f"repairing {len(bad)} tiles", flush=True)

for f, i in bad:
    tiles = V.tiles(os.path.join("raw", f))
    y_abs, img = tiles[i]
    got = None
    for mt in (3500, 3500):
        body_max = mt
        old = V.ask.__defaults__
        try:
            raw = V.ask(img)
        except Exception as e:
            print(f"  {f} y={y_abs} request error {e}", flush=True)
            raw = ""
        got = V.parse(raw)
        if got is not None:
            break
    src = "retry"
    if got is None:
        got = salvage(raw) or salvage(data[f]["tiles"][i].get("raw"))
        src = "salvaged"
    data[f]["tiles"][i].update(ok=bool(got), items=got or [], repaired=src,
                               raw=None if got else (raw or "")[:600])
    print(f"  {f} y={y_abs} -> {len(got or [])} items ({src})", flush=True)

json.dump([data[f] for f in sorted(data)], open("work/vlm_lines.json", "w"),
          ensure_ascii=False, indent=1)
still = sum(1 for d in data.values() for t in d["tiles"] if not t["ok"])
print(f"done; tiles still failing: {still}")
