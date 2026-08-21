"""Stage 3 - primary transcription with the local Qwen2.5-VL-7B on :8001.

Runs on the AS-BUILT vlmocr profile (model.sh vlmocr). Each screenshot's
message area is cut into two overlapping tiles so the model sees the text near
native resolution instead of a 1 MP downscale of the whole 1320x2868 frame.
The model is told Messenger's colour convention explicitly and returns strict
JSON, so speaker side stays checkable against the deterministic side map from
stage 2 rather than being taken on trust.
"""
import base64, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import urllib.request
from PIL import Image

URL = "http://127.0.0.1:8001/v1/chat/completions"
MODEL = "qwen2.5-vl-7b"
RAW = "raw"
OUT = "work/vlm_lines.json"
TOP, BOT = 345, 2600
TILE_H, OVERLAP = 1200, 145

PROMPT = """This is a crop of a Facebook Messenger chat on an iPhone. The conversation is in Russian.

Colour convention in this chat:
- Messages from the OTHER person are on the LEFT in a light/neutral bubble (cream or white).
- Messages from the PHONE OWNER are on the RIGHT in a coloured bubble (orange or blue) with white text.
- Grey centred text with no bubble is a date/time separator (e.g. "SAT 19:29", "00:19").

Transcribe EVERY visible text element from top to bottom. Copy the Russian EXACTLY as written, including misspellings, slang, profanity and missing punctuation. Do not correct, translate or summarise anything.

Return ONLY a JSON array. Each element:
{"kind":"message"|"separator"|"system", "side":"left"|"right"|"center", "text":"...", "truncated":true|false}

Set "truncated": true if the bubble is cut off by the edge of the crop. If there is no text, return [].
"""


def b64(im):
    b = io.BytesIO()
    im.save(b, format="PNG")
    return base64.b64encode(b.getvalue()).decode()


def ask(im, retries=3):
    body = json.dumps({
        "model": MODEL, "temperature": 0, "max_tokens": 2048,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64(im)}},
            {"type": "text", "text": PROMPT}]}],
    }).encode()
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(URL, data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read())["choices"][0]["message"]["content"]
        except Exception as e:
            last = e
            time.sleep(4)
    raise RuntimeError(f"vlm failed: {last}")


def parse(s):
    s = s.strip()
    if s.startswith("```"):
        s = s.split("```")[1]
        s = s[4:] if s.lower().startswith("json") else s
    a, b = s.find("["), s.rfind("]")
    if a < 0 or b < 0:
        return None
    try:
        return json.loads(s[a:b + 1])
    except json.JSONDecodeError:
        return None


def tiles(path):
    """Cover the message area with tiles, never leaving a stub tile at the end.

    A short trailing tile (a few hundred px, almost entirely overlap) reliably
    sent the 7B into a repetition loop - it invented an incrementing series of
    fake "SAT 19:29, SAT 19:30, ..." separators. Tiles are laid out from the
    bottom up instead, so every tile is full height.
    """
    im = Image.open(path).convert("RGB").crop((0, TOP, 1320, BOT))
    h, step = im.height, TILE_H - OVERLAP
    if h <= TILE_H:
        return [(TOP, im)]
    n = 1 + -(-(h - TILE_H) // step)                 # tiles needed to cover h
    ys = [round(i * (h - TILE_H) / (n - 1)) for i in range(n)]
    return [(y + TOP, im.crop((0, y, im.width, y + TILE_H))) for y in ys]


def plausible(items, tile_h):
    """A tile only holds so many bubbles; more than that means a decode loop."""
    cap = max(5, tile_h // 85)
    return items if items is not None and len(items) <= cap else None


def one(f):
    res = []
    for y_abs, tile in tiles(os.path.join(RAW, f)):
        raw = ask(tile)
        items = plausible(parse(raw), tile.height)
        res.append(dict(tile_y=y_abs, tile_h=tile.height, ok=items is not None,
                        items=items or [], raw=None if items is not None else raw[:600]))
    return dict(file=f, tiles=res)


if __name__ == "__main__":
    files = sorted(x for x in os.listdir(RAW) if x.lower().endswith(".png"))
    if len(sys.argv) > 1:
        files = [x for x in files if x in sys.argv[1:]]
    done = {}
    if os.path.exists(OUT):
        done = {d["file"]: d for d in json.load(open(OUT))}
    todo = [f for f in files if f not in done]
    print(f"{len(done)} cached, {len(todo)} to do", flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, r in enumerate(ex.map(one, todo), 1):
            done[r["file"]] = r
            n = sum(len(t["items"]) for t in r["tiles"])
            print(f"[{i}/{len(todo)}] {r['file']} items={n} "
                  f"({time.time()-t0:.0f}s)", flush=True)
            if i % 10 == 0:
                json.dump([done[f] for f in sorted(done)], open(OUT, "w"),
                          ensure_ascii=False, indent=1)
    json.dump([done[f] for f in sorted(done)], open(OUT, "w"), ensure_ascii=False, indent=1)
    print("wrote", OUT, flush=True)
