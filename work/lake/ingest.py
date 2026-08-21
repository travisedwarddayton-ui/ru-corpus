#!/usr/bin/env python
"""Load the corpus into the Deathstar-Lakehouse database `IreneDivorce`.

Follows the Brook tenant's shape, which solves the same problem: screenshots
carrying their own bytes and hash, the OCR beneath them, the reconciled
messages above that, and ONE 4096-d `embeddings` table fed from whichever
source tables are worth searching.

Idempotent. Every table is keyed and written with merge_insert, so a re-run
updates in place rather than duplicating. Screenshot bytes are stored so the
evidence travels with the index and a crop can be regenerated from the database
alone, without the original folder.
"""
import hashlib, json, os, subprocess, sys
import pyarrow as pa

sys.path.insert(0, "/mnt/projects/Deathstar-Lakehouse")
from lakehouse import lance_db                      # noqa: E402

ROOT = "/mnt/projects/dev/ru-corpus"
DB = "IreneDivorce"
DIM = 4096

SCHEMAS = {
    "screenshots": pa.schema([
        ("screenshot_id", pa.string()), ("thread", pa.string()),
        ("filename", pa.string()), ("seq", pa.int64()),
        ("clock_label", pa.string()), ("theme", pa.string()),
        ("width", pa.int64()), ("height", pa.int64()),
        ("size_bytes", pa.int64()), ("sha256_hex", pa.string()),
        ("content", pa.large_binary()), ("n_ocr_lines", pa.int64()),
        ("source", pa.string())]),
    "ocr_lines": pa.schema([
        ("line_id", pa.string()), ("screenshot_id", pa.string()),
        ("filename", pa.string()), ("text", pa.string()), ("conf", pa.float64()),
        ("x0", pa.int64()), ("y0", pa.int64()), ("x1", pa.int64()), ("y1", pa.int64()),
        ("side", pa.string()), ("side_frac", pa.float64()),
        ("engine", pa.string())]),
    "messages": pa.schema([
        ("msg_id", pa.string()), ("thread", pa.string()), ("seq", pa.int64()),
        ("kind", pa.string()), ("speaker", pa.string()), ("side", pa.string()),
        ("side_basis", pa.string()), ("side_conf", pa.float64()),
        ("text", pa.string()), ("text_en", pa.string()),
        ("n_chars", pa.int64()), ("n_screenshots", pa.int64()),
        ("first_file", pa.string()), ("first_bbox", pa.string())]),
    "message_sources": pa.schema([
        ("link_id", pa.string()), ("msg_id", pa.string()),
        ("filename", pa.string()), ("bbox", pa.string())]),
    "recording": pa.schema([
        ("recording_id", pa.string()), ("filename", pa.string()),
        ("duration_s", pa.float64()), ("width", pa.int64()), ("height", pa.int64()),
        ("size_bytes", pa.int64()), ("sha256_hex", pa.string()),
        ("origin", pa.string()), ("asr_model", pa.string()),
        ("diarization", pa.string())]),
    "transcript_segments": pa.schema([
        ("segment_id", pa.string()), ("i", pa.int64()),
        ("start_s", pa.float64()), ("end_s", pa.float64()), ("text", pa.string()),
        ("avg_logprob", pa.float64()), ("no_speech_prob", pa.float64())]),
    "transcript_turns": pa.schema([
        ("turn_id", pa.string()), ("i", pa.int64()),
        ("start_s", pa.float64()), ("end_s", pa.float64()),
        ("voice", pa.string()), ("speaker", pa.string()), ("text", pa.string()),
        ("n_words", pa.int64()), ("n_measured", pa.int64()), ("n_agree", pa.int64()),
        ("confidence", pa.float64()), ("median_f0", pa.float64())]),
    "embeddings": pa.schema([
        ("embedding_id", pa.string()), ("source_table", pa.string()),
        ("source_id", pa.string()), ("kind", pa.string()),
        ("speaker", pa.string()), ("locator", pa.string()),
        ("text", pa.string()), ("text_chars", pa.int64()),
        ("text_sha256", pa.string()),
        ("vector", pa.list_(pa.float32(), DIM)), ("model", pa.string())]),
}
KEYS = {"screenshots": "screenshot_id", "ocr_lines": "line_id", "messages": "msg_id",
        "message_sources": "link_id", "recording": "recording_id",
        "transcript_segments": "segment_id", "transcript_turns": "turn_id",
        "embeddings": "embedding_id"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def ensure(db):
    have = set(db.list_tables().tables)
    for name, schema in SCHEMAS.items():
        if name not in have:
            db.create_table(name, schema=schema)
    return db


def upsert(db, name, rows):
    if not rows:
        return 0
    t = db.open_table(name)
    tbl = pa.Table.from_pylist(rows, schema=SCHEMAS[name])
    t.merge_insert(KEYS[name]).when_matched_update_all() \
        .when_not_matched_insert_all().execute(tbl)
    return len(rows)


def main():
    db = ensure(lance_db(DB))

    survey = {d["file"]: d for d in json.load(open(f"{ROOT}/work/survey.json"))}
    ocr = {d["file"]: d for d in json.load(open(f"{ROOT}/work/ocr_lines.json"))}
    msgs = [json.loads(l) for l in open(f"{ROOT}/corpus/messenger_messages.jsonl")]
    thread_of = {}
    for m in msgs:
        for s in m["sources"]:
            thread_of.setdefault(s["file"], m["thread"])

    shots, lines = [], []
    for i, f in enumerate(sorted(survey), 1):
        p = f"{ROOT}/raw/{f}"
        b = open(p, "rb").read()
        sv, oc = survey[f], ocr.get(f, {})
        sid = f.replace(".PNG", "")
        shots.append(dict(
            screenshot_id=sid, thread=thread_of.get(f, "unassigned"), filename=f, seq=i,
            clock_label=(sv.get("clock_raw") or "").strip()[:12],
            theme=oc.get("theme", ""), width=sv["size"][0], height=sv["size"][1],
            size_bytes=len(b), sha256_hex=sha(b), content=b,
            n_ocr_lines=len(oc.get("lines", [])),
            source="Photos-1-001(1).zip"))
        for j, L in enumerate(oc.get("lines", [])):
            bb = L["bbox"]
            lines.append(dict(
                line_id=f"{sid}:{j:04d}", screenshot_id=sid, filename=f,
                text=L["text"], conf=float(L["conf"]),
                x0=bb[0], y0=bb[1], x1=bb[2], y1=bb[3],
                side=L["side"], side_frac=float(L.get("side_frac") or 0.0),
                engine="tesseract5 rus+ukr+eng over bubble-layer binarisation"))
    print("screenshots:", upsert(db, "screenshots", shots))
    print("ocr_lines:  ", upsert(db, "ocr_lines", lines))

    mrows, links = [], []
    for m in msgs:
        src = m["sources"][0] if m["sources"] else {}
        mrows.append(dict(
            msg_id=m["msg_id"], thread=m["thread"], seq=m["seq"], kind=m["kind"],
            speaker=m["speaker"], side=m["side"], side_basis=m["side_basis"],
            side_conf=float(m.get("side_confidence") or 0.0), text=m["text"],
            text_en=None, n_chars=len(m["text"]), n_screenshots=m["n_screenshots"],
            first_file=src.get("file"), first_bbox=json.dumps(src.get("bbox"))))
        seen = set()
        for s in m["sources"]:
            if s["file"] in seen:
                continue
            seen.add(s["file"])
            links.append(dict(link_id=f"{m['msg_id']}:{s['file']}", msg_id=m["msg_id"],
                              filename=s["file"], bbox=json.dumps(s.get("bbox"))))
    print("messages:   ", upsert(db, "messages", mrows))
    print("msg sources:", upsert(db, "message_sources", links))

    vid = f"{ROOT}/work/video/clip.mp4"
    vb = open(vid, "rb")
    h = hashlib.sha256()
    for chunk in iter(lambda: vb.read(1 << 20), b""):
        h.update(chunk)
    vb.close()
    tr = json.load(open(f"{ROOT}/work/video/transcript.json"))
    print("recording:  ", upsert(db, "recording", [dict(
        recording_id="clip-2026-08", filename="clip.mp4",
        duration_s=tr["duration_s"], width=1280, height=720,
        size_bytes=os.path.getsize(vid), sha256_hex=h.hexdigest(),
        origin="https://photos.app.goo.gl/AN6sYRxVGyfrCxpR7 (Shared album, Travis Dayton)",
        asr_model=tr["model"],
        diarization="median F0 of voiced frames, autocorrelation 70-340 Hz, "
                    "k-means on log F0, centres 126.7 / 225.8 Hz")]))

    segs = [dict(segment_id=f"seg-{s['i']:04d}", i=s["i"], start_s=s["start"],
                 end_s=s["end"], text=s["text"], avg_logprob=s["avg_logprob"],
                 no_speech_prob=s["no_speech_prob"]) for s in tr["segments"]]
    print("segments:   ", upsert(db, "transcript_segments", segs))

    NAME = {"LOW": "Travis", "HIGH": "Irene"}
    turns = json.load(open(f"{ROOT}/work/video/turns_merged.json"))
    trows = [dict(turn_id=f"turn-{i:04d}", i=i, start_s=t["start"], end_s=t["end"],
                  voice=t["voice"], speaker=NAME.get(t["voice"], "?"), text=t["text"],
                  n_words=t.get("n_words") or 0, n_measured=t.get("n_measured") or 0,
                  n_agree=t.get("n_agree") or 0,
                  confidence=float(t.get("confidence") or 0.0),
                  median_f0=float(t["median_f0"]) if t.get("median_f0") else 0.0)
             for i, t in enumerate(turns)]
    print("turns:      ", upsert(db, "transcript_turns", trows))

    for t in db.list_tables().tables:
        print(f"  {t:22s} {db.open_table(t).count_rows():>6} rows")


if __name__ == "__main__":
    main()
