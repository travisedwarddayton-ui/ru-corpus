#!/usr/bin/env python
"""Tag every message and every turn with the local chat model.

Semantic search returns a top-k, which is the wrong shape for this job: a
question like "did she threaten to take the child" needs to have looked at all
828 messages, not the 12 nearest a query vector. So every row goes past the
model once, against a fixed taxonomy, and the tags land in a table that can be
counted and filtered.

Tags are DERIVED and are never evidence. Each row records the model and the
prompt version that produced it, and the verbatim Russian is untouched beside
it, so any tag can be checked against the screenshot it came from or thrown
away wholesale by bumping the version.
"""
import json, re, sys, time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
import pyarrow as pa

sys.path.insert(0, "/mnt/projects/Deathstar-Lakehouse")
from lakehouse import lance_db                      # noqa: E402

URL = "http://127.0.0.1:8000/v1/chat/completions"
MODEL = "qwen3-30b"
PROMPT_VERSION = "v1-2026-08-22"
BATCH = 10
WORKERS = 4

TAXONOMY = [
    "violence_physical_ref", "violence_justify", "degradation_insult",
    "contempt_public", "threat_child_removal", "child_access_leverage",
    "child_welfare_concern", "relocation_plan", "money_demand", "money_refusal",
    "debt_assets", "legal_threat", "police_medical", "medication_impairment",
    "health_fear", "self_harm_ref", "evidence_coaching", "surveillance_ref",
    "third_party_recruit", "marriage_end", "affection_reconcile",
    "logistics_mundane", "other",
]

SYSTEM = f"""You are labelling messages from a marital dispute for a legal case file.
You are NOT judging anyone. You label what the text says, nothing more.

For each numbered item return an object:
{{"id": <the id given>, "gloss_en": "<faithful English translation, or a close paraphrase if it is a fragment>", "tags": [<zero or more from the list>], "about": "Travis"|"Irene"|"Mila"|"other"|"general", "severity": 1|2|3}}

Allowed tags, use ONLY these: {", ".join(TAXONOMY)}

Rules:
- Translate faithfully. Keep profanity. Do not soften, do not editorialise.
- Tag only what the text actually says. An empty tag list is correct for small talk.
- severity 1 = ordinary, 2 = hostile or materially significant, 3 = an allegation of
  violence, a threat, an admission, or a statement about police, medication or the child
  being removed.
- "about" is who the content concerns, not who wrote it.
- Return ONLY a JSON array. No prose, no markdown fence."""


def ask(items, retries=3):
    lines = "\n".join(f'{i["id"]}. [{i["speaker"]}] {i["text"]}' for i in items)
    body = json.dumps({
        "model": MODEL, "temperature": 0, "max_tokens": 3000,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": lines}],
    }).encode()
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(URL, data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=240) as r:
                txt = json.loads(r.read())["choices"][0]["message"]["content"]
            txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()
            if txt.startswith("```"):
                txt = txt.split("```")[1]
                txt = txt[4:] if txt.lower().startswith("json") else txt
            a, b = txt.find("["), txt.rfind("]")
            if a < 0 or b < 0:
                raise ValueError("no array")
            return json.loads(txt[a:b + 1])
        except Exception as e:
            last = e
            time.sleep(3)
    print(f"  batch failed: {last}", flush=True)
    return []


TAGS_SCHEMA = pa.schema([
    ("tag_id", pa.string()), ("source_table", pa.string()), ("source_id", pa.string()),
    ("speaker", pa.string()), ("locator", pa.string()), ("text", pa.string()),
    ("gloss_en", pa.string()), ("tags", pa.string()), ("about", pa.string()),
    ("severity", pa.int64()), ("model", pa.string()), ("prompt_version", pa.string())])


def main():
    db = lance_db("IreneDivorce")
    if "derived_tags" not in set(db.list_tables().tables):
        db.create_table("derived_tags", schema=TAGS_SCHEMA)
    tt = db.open_table("derived_tags")
    done = set()
    if tt.count_rows():
        done = {r["source_id"] for r in tt.search()
                .where(f"prompt_version = '{PROMPT_VERSION}'")
                .select(["source_id"]).limit(1 << 20).to_list()}

    items = []
    for m in db.open_table("messages").search().limit(1 << 20).to_list():
        if m["kind"] != "message" or len(m["text"] or "") < 3:
            continue
        items.append(dict(id=m["msg_id"], source_table="messages", speaker=m["speaker"],
                          locator=f"{m['thread']} #{m['seq']} ({m['first_file']})",
                          text=m["text"]))
    for t in db.open_table("transcript_turns").search().limit(1 << 20).to_list():
        if (t["n_words"] or 0) < 3:
            continue
        items.append(dict(id=t["turn_id"], source_table="transcript_turns",
                          speaker=t["speaker"],
                          locator=f"recording {t['start_s']:.1f}s-{t['end_s']:.1f}s",
                          text=t["text"]))
    todo = [i for i in items if i["id"] not in done]
    print(f"{len(items)} rows, {len(done)} already tagged, {len(todo)} to do", flush=True)

    by_id = {i["id"]: i for i in items}
    batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    t0, written = time.time(), 0
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for n, res in enumerate(ex.map(ask, batches), 1):
            rows = []
            for r in res:
                src = by_id.get(str(r.get("id")))
                if not src:
                    continue
                tags = [t for t in (r.get("tags") or []) if t in TAXONOMY]
                rows.append(dict(
                    tag_id=f"{src['id']}:{PROMPT_VERSION}", source_table=src["source_table"],
                    source_id=src["id"], speaker=src["speaker"], locator=src["locator"],
                    text=src["text"], gloss_en=str(r.get("gloss_en") or "")[:1200],
                    tags=",".join(tags), about=str(r.get("about") or "")[:20],
                    severity=int(r.get("severity") or 1), model=MODEL,
                    prompt_version=PROMPT_VERSION))
            if rows:
                tbl = pa.Table.from_pylist(rows, schema=TAGS_SCHEMA)
                tt.merge_insert("tag_id").when_matched_update_all() \
                    .when_not_matched_insert_all().execute(tbl)
                written += len(rows)
            if n % 10 == 0:
                print(f"  batch {n}/{len(batches)}  rows {written}  "
                      f"{time.time()-t0:.0f}s", flush=True)
    print(f"tagged {written} rows in {time.time()-t0:.0f}s; "
          f"table now {tt.count_rows()} rows")


if __name__ == "__main__":
    main()
