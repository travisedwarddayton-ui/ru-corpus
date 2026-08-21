#!/usr/bin/env python
"""Embed the messages and the transcript turns into IreneDivorce.embeddings.

Local Qwen3-Embedding-8B on :8002, 4096-d, nothing leaves the box. Documents go
in bare; queries carry Qwen's instruct prefix, which is what the model was
trained to expect and is worth several points of recall.

Fails closed. If the embedder is not resident on the card this writes nothing
rather than storing a zero vector that would silently poison every later search.
Resumable: rows already embedded under the same model are skipped, so the GPU
window can be interrupted and picked up.
"""
import hashlib, json, sys, time
import urllib.request
import pyarrow as pa

sys.path.insert(0, "/mnt/projects/Deathstar-Lakehouse")
from lakehouse import lance_db                      # noqa: E402
sys.path.insert(0, "/mnt/projects/dev/ru-corpus/work/lake")
from ingest import SCHEMAS, DB, DIM                 # noqa: E402

URL = "http://127.0.0.1:8002/v1/embeddings"
MODEL = "qwen3-embedding-8b"
BATCH = 16
MIN_CHARS = 8


class EmbedderDown(RuntimeError):
    """The embedder is not on the card. Never fabricate vectors."""


def ready():
    try:
        with urllib.request.urlopen(URL.rsplit("/embeddings", 1)[0] + "/models",
                                    timeout=4) as r:
            return r.status == 200
    except Exception:
        return False


def embed(texts, retries=3):
    body = json.dumps({"model": MODEL, "input": texts}).encode()
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(URL, data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read())
            out = [None] * len(texts)
            for item in d["data"]:
                out[item["index"]] = item["embedding"]
            if any(v is None or len(v) != DIM for v in out):
                raise RuntimeError("bad vector shape from embedder")
            return out
        except Exception as e:
            last = e
            time.sleep(3)
    raise EmbedderDown(f"embedder failed: {last}")


def main():
    if not ready():
        raise EmbedderDown("nothing serving on :8002 — run: "
                           "bash /mnt/projects/dev/framework-graph/model.sh embed")
    db = lance_db(DB)
    emb = db.open_table("embeddings")
    done = set()
    if emb.count_rows():
        done = {r["source_id"] for r in emb.search().where(f"model = '{MODEL}'")
                .select(["source_id"]).limit(1 << 20).to_list()}
    print(f"{len(done)} already embedded under {MODEL}")

    items = []
    for m in db.open_table("messages").search().limit(1 << 20).to_list():
        if m["kind"] != "message" or len(m["text"] or "") < MIN_CHARS:
            continue
        items.append(dict(source_table="messages", source_id=m["msg_id"],
                          kind="messenger_message", speaker=m["speaker"],
                          locator=f"{m['thread']} #{m['seq']} ({m['first_file']})",
                          text=m["text"]))
    for t in db.open_table("transcript_turns").search().limit(1 << 20).to_list():
        if (t["n_words"] or 0) < 4 or len(t["text"] or "") < MIN_CHARS:
            continue
        items.append(dict(source_table="transcript_turns", source_id=t["turn_id"],
                          kind="recording_turn", speaker=t["speaker"],
                          locator=f"recording {t['start_s']:.1f}s-{t['end_s']:.1f}s",
                          text=t["text"]))
    todo = [i for i in items if i["source_id"] not in done]
    print(f"{len(items)} embeddable rows, {len(todo)} to do")

    t0, written = time.time(), 0
    for i in range(0, len(todo), BATCH):
        chunk = todo[i:i + BATCH]
        vecs = embed([c["text"] for c in chunk])
        rows = []
        for c, v in zip(chunk, vecs):
            rows.append(dict(
                embedding_id=f"{c['source_table']}:{c['source_id']}:{MODEL}",
                source_table=c["source_table"], source_id=c["source_id"],
                kind=c["kind"], speaker=c["speaker"], locator=c["locator"],
                text=c["text"], text_chars=len(c["text"]),
                text_sha256=hashlib.sha256(c["text"].encode()).hexdigest(),
                vector=v, model=MODEL))
        tbl = pa.Table.from_pylist(rows, schema=SCHEMAS["embeddings"])
        emb.merge_insert("embedding_id").when_matched_update_all() \
            .when_not_matched_insert_all().execute(tbl)
        written += len(rows)
        if (i // BATCH) % 5 == 0:
            el = time.time() - t0
            print(f"  {written}/{len(todo)}  {el:6.1f}s  {written/max(el,1e-9):.1f} rows/s",
                  flush=True)
    print(f"embedded {written} rows in {time.time()-t0:.0f}s; "
          f"table now {emb.count_rows()} rows")


if __name__ == "__main__":
    main()
