#!/usr/bin/env python
"""Semantic search over IreneDivorce.embeddings.

Queries carry Qwen's instruct prefix; documents were embedded bare. Results come
back with their locator so anything found can be traced to a screenshot and bbox
or to a second offset in the recording, which is the only reason the search is
worth anything for this purpose.
"""
import json, sys
import urllib.request

sys.path.insert(0, "/mnt/projects/Deathstar-Lakehouse")
from lakehouse import lance_db                      # noqa: E402

URL = "http://127.0.0.1:8002/v1/embeddings"
MODEL = "qwen3-embedding-8b"
INSTRUCT = ("Instruct: Given a question, retrieve passages that answer it\nQuery: ")


def qvec(q):
    body = json.dumps({"model": MODEL, "input": [INSTRUCT + q]}).encode()
    req = urllib.request.Request(URL, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())["data"][0]["embedding"]


def search(q, k=8, where=None):
    t = lance_db("IreneDivorce").open_table("embeddings")
    s = t.search(qvec(q)).metric("cosine").limit(k)
    if where:
        s = s.where(where, prefilter=True)
    return s.to_list()


if __name__ == "__main__":
    k = 8
    args = sys.argv[1:]
    if args and args[0].isdigit():
        k, args = int(args[0]), args[1:]
    for q in args:
        print(f"\n===== {q}")
        for r in search(q, k):
            print(f"  [{1 - r['_distance']:.3f}] {r['speaker'][:20]:20s} "
                  f"{r['locator'][:44]:44s} {r['text'][:150]}")
