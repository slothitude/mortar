"""MORTAR clause miner (M15) — granularity fix for the M14 real-records null.

rule_real.py ran M13's composition-rule discovery on the 150 real
mined-preposition records in data/relationship_records.jsonl and found
NOTHING (p=0.819 — chain frequency at coincidence level). Diagnosis:
GRANULARITY. The corpus sentences are conjoined — "do X before Y when Z" —
and a preposition pattern mined from the WHOLE sentence dilutes the clause
the pattern actually belongs to, so the same subject/object rarely lines up
twice and recurrence never fires.

This miner walks the SAME corpus the existing miners walked —
agents/*.seed.json (miner.py's pylib-docstring walls plus the hand walls;
the 17 seeds that predate the original records file — the swe-*/tierc-*/
astroid seeds were added later and were never in that corpus) — but splits
every signpost into CLAUSES first:

  "; ", " so that ", " and then ", " before ", " after ", " when ",
  " if ", " unless ", " until "

and then runs operator_miner's exact per-clause extraction (same
subject_of / y_span / anchor machinery, imported read-only; the wall's own
object stays the patch's object, so each clause still knows its wall).
Output records share the shape of data/relationship_records.jsonl with
provenance "clause_mined".

No cap, no threshold tuning: the corpus is the bound, and rule_real_v2.py
picks discovery thresholds the same way rule_discovery.py does.

Run:  python clause_miner.py   # -> data/relationship_records_clause.jsonl
"""
import json
import os
import re
import sys
from collections import Counter

from edge_miner import _canon, _stem, STOP          # read-only morphology
from operator_miner import (                        # read-only: M14 extraction
    Vocab, OPERATORS, COORD, OTHER_PREPS, clean_span, toks, verbish,
    y_span, subject_of,
)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "relationship_records_clause.jsonl")
PROVENANCE = "clause_mined"

# the corpus operator_miner.py walked when it wrote relationship_records
# (17 seeds; everything added to agents/ afterwards — swe-fn, swe-mortar,
# astroid-swe, tierc-* — postdates that run and is NOT this corpus)
CORPUS = [
    "battery", "campsite", "circuits", "cooking", "drone-battery-pack-wont",
    "electronics", "firstaid", "garage", "git", "kitchen", "laundry",
    "music", "pets", "photo", "pylib", "solar", "workshop",
]

# the clause boundaries (owner-specified, fixed before any result was seen)
CLAUSE_SPLIT = re.compile(
    r"; | so that | and then | before | after | when | if | unless | until ")


def split_clauses(signpost):
    """One signpost -> its clauses, in order; empties dropped."""
    return [c.strip() for c in CLAUSE_SPLIT.split(signpost) if c.strip()]


def mine_clauses(vocab):
    """operator_miner.mine() on clause text instead of whole signposts.

    The per-preposition body is operator_miner's, unchanged: same subject
    priority (wall object -> pronoun -> anchored tail), same y_span, same
    BETWEEN special case, same verb guards, same anchoring. Only the text
    unit differs."""
    cands = []
    n_signposts = 0
    n_clauses = 0
    for name in CORPUS:
        path = os.path.join(HERE, "agents", f"{name}.seed.json")
        with open(path, encoding="utf-8") as f:
            seed = json.load(f)
        seed_name = os.path.splitext(os.path.basename(path))[0].replace(
            ".seed", "")
        domain = seed.get("domain", seed_name)
        for p in seed.get("patches", []):
            obj = p["object"].lower()
            obj_stems = {_canon(_stem(t)) for t in toks(obj)
                         if t not in STOP and len(t) > 1}
            for sp in p.get("signposts", []):
                n_signposts += 1
                for clause in split_clauses(sp):
                    n_clauses += 1
                    ts = toks(clause)
                    preps = [i for i, t in enumerate(ts) if t in OPERATORS]
                    for k, i in enumerate(preps):
                        operator = OPERATORS[ts[i]]
                        subj = subject_of(ts, i, preps, k, obj, obj_stems,
                                          vocab, domain)
                        if operator == "BETWEEN":
                            ands = [j for j in range(i + 1, len(ts))
                                    if ts[j] == "and"]
                            if not ands:
                                continue
                            a = vocab.anchor(clean_span(ts[i + 1:ands[0]]),
                                             domain)
                            if a:
                                subj = a              # "between X and Y"
                            j = next((q for q in range(ands[0] + 1, len(ts))
                                      if ts[q] in OPERATORS
                                      or ts[q] in COORD), len(ts))
                            obj_span = clean_span(ts[ands[0] + 1:j])
                        else:
                            raw = ts[i + 1:next(
                                (q for q in range(i + 1, len(ts))
                                 if ts[q] in OPERATORS
                                 or ts[q] in OTHER_PREPS
                                 or ts[q] in COORD), len(ts))]
                            if raw and verbish(raw[0]):
                                continue              # "to match", ...
                            obj_span = y_span(ts, i)
                        if subj is None or not obj_span or verbish(
                                obj_span[-1]):
                            continue
                        a = vocab.anchor(obj_span, domain)
                        if a:
                            objval, tier = a
                            if objval == subj[0]:
                                continue              # degenerate self-loop
                        else:
                            objval, tier = " ".join(obj_span), "phrase"
                        cands.append({
                            "subject": subj[0], "operator": operator,
                            "object": objval, "clause": clause,
                            "provenance": PROVENANCE, "source_domain": domain,
                            "_seed": seed_name, "_tier": tier,
                            "_subj_how": subj[1],
                        })
    return cands, n_signposts, n_clauses


def select(cands):
    """Dedupe exact repeats (the same triple mined from the same clause twice
    is one record). No cap: the corpus is the bound, not a quota."""
    seen = set()
    out = []
    for e in cands:
        key = (e["subject"], e["operator"], e["object"], e["clause"])
        if key in seen:
            continue
        seen.add(key)
        out.append(e)
    return out


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    vocab = Vocab().load()
    cands, n_signposts, n_clauses = mine_clauses(vocab)
    records = select(cands)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(
                {k: r[k] for k in ("subject", "operator", "object", "clause",
                                   "provenance", "source_domain")},
                ensure_ascii=False) + "\n")

    hist = Counter(r["operator"] for r in records)
    domains = Counter(r["source_domain"] for r in records)
    anchored = sum(1 for r in records if isinstance(r["_tier"], int))

    print("=== MORTAR clause miner — signposts split, prepositions re-mined ===")
    print(f"[load] {len(CORPUS)} corpus seeds (the operator_miner corpus)")
    print(f"[split] {n_signposts} signposts -> {n_clauses} clauses "
          f"({n_clauses / max(n_signposts, 1):.2f} clauses/signpost) on "
          f"{len(CLAUSE_SPLIT.pattern.split('|'))} boundary markers")
    print(f"[mine] {len(cands)} candidate patterns -> {len(records)} "
          f"clause records written ({anchored} both-endpoint-anchored)")
    print(f"[out]  {os.path.relpath(OUT, HERE)}")

    print("\n--- operator histogram (clause records) ---")
    for op, n in hist.most_common():
        print(f"  {op:<8} {n}")

    print("\n--- per-domain yield ---")
    print("  " + ", ".join(f"{d}={n}" for d, n in domains.most_common()))

    print("\n--- 5 sample clause records ---")
    shown, seen_ops = [], set()
    for r in records:
        if r["operator"] in seen_ops:
            continue
        seen_ops.add(r["operator"])
        shown.append(r)
        if len(shown) == 5:
            break
    for r in shown:
        c = r["clause"] if len(r["clause"]) <= 78 else r["clause"][:75] + "..."
        print(f"  {r['subject']} -{r['operator']}-> {r['object']}")
        print(f"      \"{c}\"")

    print(f"\n[honest] granularity changed, nothing else: same corpus, same "
          f"extraction (operator_miner's own machinery), same record shape — "
          f"only the text unit shrank from signpost to clause. The original "
          f"150 records stay untouched; rule_real_v2.py judges whether "
          f"recurrence now fires on the finer unit.")


if __name__ == "__main__":
    main()
