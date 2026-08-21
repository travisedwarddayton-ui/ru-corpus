#!/usr/bin/env python
"""Run the full question battery over the corpus and persist the hits.

Written down as a file rather than typed ad hoc so the same battery can be
re-run after any change to the corpus, and so the questions asked are auditable
alongside the answers they produced.
"""
import json, sys
sys.path.insert(0, "/mnt/projects/dev/ru-corpus/work/lake")
from search import search

QUESTIONS = {
 "assault_admission":   "she admits hitting, slapping or striking him; bruises on him",
 "assault_justify":     "he deserved it, minimising or justifying violence against him",
 "child_removal":       "taking the daughter away, not letting the father see her, removing her from him",
 "child_leverage_money":"linking child support or money to access to the child",
 "relocation":          "leaving the country with the child, moving to America, Oregon, Turkey",
 "degradation":         "calling him worthless, stupid, an idiot, a failure, disgusting",
 "paternity_attack":    "insulting him as a father, saying he does not deserve the child",
 "threat_legal":        "threatening court, lawyers, police, freezing accounts, suing",
 "police_hospital":     "police at the house, doctors, ambulance, hospital, psychiatric hold",
 "medication":          "pills, medication, sedatives, not remembering, blackout, unable to think",
 "self_harm":           "fear for her life or health, not wanting to live, suicidal thoughts",
 "money_demand":        "demanding money, a specific sum, credit card, a ticket",
 "assets_hiding":       "bankruptcy, hiding assets, selling the houses, the mortgage",
 "evidence_coaching":   "advice to stop writing, delete messages, he is recording everything",
 "recruit_allies":      "telling family and friends about him, turning people against him",
 "surveillance":        "cameras, recording, being filmed, being watched",
 "alcohol":             "drinking, alcohol, drunk",
 "he_is_dangerous":     "she says she is afraid of him or that he is dangerous",
 "she_is_dangerous":    "she is out of control, not answerable for herself, insane, unhinged",
 "marriage_over":       "the marriage is finished, divorce, separation, leaving him",
}

if __name__ == "__main__":
    out = {}
    for key, q in QUESTIONS.items():
        hits = search(q, k=12)
        out[key] = [dict(score=round(1 - h["_distance"], 3), speaker=h["speaker"],
                         locator=h["locator"], source_id=h["source_id"],
                         source_table=h["source_table"], text=h["text"])
                    for h in hits]
        print(f"=== {key}")
        for h in out[key][:6]:
            print(f"  [{h['score']:.3f}] {h['speaker'][:18]:18s} {h['locator'][:42]:42s} "
                  f"{h['text'][:120]}")
    json.dump(dict(questions=QUESTIONS, results=out),
              open("/mnt/projects/dev/ru-corpus/work/lake/mining.json", "w"),
              ensure_ascii=False, indent=1)
    print("\nwrote work/lake/mining.json")
