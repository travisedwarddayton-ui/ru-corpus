"""Build the queryable corpus database.

Grepping the JSONL with hand written patterns was the wrong tool. Russian is
inflected, so a search for one form of a verb misses five others, and there was
no way to ask a question that was not already anticipated by a regex.

Two tables of verbatim rows, messages and turns, with FTS5 over both using the
trigram tokenizer so a substring finds every inflection. A third table holds
DERIVED tags, kept deliberately separate: a tag is a search aid and never
evidence, and every tag records which model produced it and under which prompt
version so it can be re-derived or thrown away without touching the verbatim text.
"""
import json, os, sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = f"{ROOT}/corpus/corpus.db"

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS messages (
  msg_id        TEXT PRIMARY KEY,
  thread        TEXT NOT NULL,
  seq           INTEGER NOT NULL,
  kind          TEXT NOT NULL,
  speaker       TEXT NOT NULL,
  side          TEXT NOT NULL,
  side_basis    TEXT NOT NULL,
  side_conf     REAL,
  text          TEXT NOT NULL,
  n_chars       INTEGER NOT NULL,
  n_screenshots INTEGER NOT NULL,
  first_file    TEXT,
  first_bbox    TEXT
);
CREATE INDEX IF NOT EXISTS ix_msg_thread_seq ON messages(thread, seq);
CREATE INDEX IF NOT EXISTS ix_msg_speaker    ON messages(speaker);

CREATE TABLE IF NOT EXISTS sources (
  msg_id TEXT NOT NULL REFERENCES messages(msg_id),
  file   TEXT NOT NULL,
  bbox   TEXT,
  PRIMARY KEY (msg_id, file)
);

CREATE TABLE IF NOT EXISTS turns (
  turn_id    INTEGER PRIMARY KEY,
  start_s    REAL NOT NULL,
  end_s      REAL NOT NULL,
  voice      TEXT NOT NULL,
  speaker    TEXT NOT NULL,
  text       TEXT NOT NULL,
  n_words    INTEGER,
  n_measured INTEGER,
  n_agree    INTEGER,
  confidence REAL,
  median_f0  REAL
);
CREATE INDEX IF NOT EXISTS ix_turn_speaker ON turns(speaker);

-- DERIVED. Never evidence. Always attributable to a model and a prompt version.
CREATE TABLE IF NOT EXISTS tags (
  item_type      TEXT NOT NULL,          -- 'msg' | 'turn'
  item_id        TEXT NOT NULL,
  tag            TEXT NOT NULL,
  target         TEXT,                   -- who the content is about
  severity       INTEGER,                -- 1 low, 2 medium, 3 high
  gloss_en       TEXT,
  model          TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  PRIMARY KEY (item_type, item_id, tag, prompt_version)
);
CREATE INDEX IF NOT EXISTS ix_tag_tag ON tags(tag);

CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
  text, msg_id UNINDEXED, tokenize='trigram');
CREATE VIRTUAL TABLE IF NOT EXISTS turns_fts USING fts5(
  text, turn_id UNINDEXED, tokenize='trigram');
"""


def build():
    if os.path.exists(DB):
        os.remove(DB)
        for ext in ("-wal", "-shm"):
            if os.path.exists(DB + ext):
                os.remove(DB + ext)
    c = sqlite3.connect(DB)
    c.executescript(SCHEMA)

    rows = [json.loads(l) for l in open(f"{ROOT}/corpus/messenger_messages.jsonl")]
    for r in rows:
        src = r["sources"][0] if r["sources"] else {}
        c.execute("""INSERT INTO messages VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            r["msg_id"], r["thread"], r["seq"], r["kind"], r["speaker"], r["side"],
            r["side_basis"], r.get("side_confidence"), r["text"], len(r["text"]),
            r["n_screenshots"], src.get("file"), json.dumps(src.get("bbox"))))
        seen = set()
        for s in r["sources"]:
            if s["file"] in seen:
                continue
            seen.add(s["file"])
            c.execute("INSERT OR IGNORE INTO sources VALUES (?,?,?)",
                      (r["msg_id"], s["file"], json.dumps(s.get("bbox"))))
        c.execute("INSERT INTO messages_fts (text, msg_id) VALUES (?,?)",
                  (r["text"], r["msg_id"]))

    NAME = {"LOW": "Travis", "HIGH": "Irene"}
    turns = json.load(open(f"{ROOT}/work/video/turns_merged.json"))
    for i, t in enumerate(turns):
        c.execute("INSERT INTO turns VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
            i, t["start"], t["end"], t["voice"], NAME.get(t["voice"], "?"), t["text"],
            t.get("n_words"), t.get("n_measured"), t.get("n_agree"),
            t.get("confidence"), t.get("median_f0")))
        c.execute("INSERT INTO turns_fts (text, turn_id) VALUES (?,?)", (t["text"], i))

    c.commit()
    for q, label in [("SELECT COUNT(*) FROM messages", "messages"),
                     ("SELECT COUNT(*) FROM sources", "source links"),
                     ("SELECT COUNT(*) FROM turns", "turns")]:
        print(f"  {label:14s} {c.execute(q).fetchone()[0]}")
    print("  speakers:", dict(c.execute(
        "SELECT speaker, COUNT(*) FROM messages GROUP BY speaker").fetchall()))
    c.close()
    print("wrote", DB)


if __name__ == "__main__":
    build()
