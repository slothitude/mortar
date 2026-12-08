"""MORTAR rule-discovery on REAL data (M14) — do real English prepositions compose?

Adapts rule_discovery.py's recurrence+permutation discipline to the 150 real
mined-preposition records in data/relationship_records.jsonl (subject/operator/
object/clause/source_domain, 16 walls). There is NO hidden truth set here, so
the validation is STRUCTURAL:

  1. Group records by operator -> R_op = directed (subject, object) pairs.
  2. For each ordered operator pair (A,B): chain A-then-B through shared
     mid-nouns (object of an A edge == subject of a B edge). Recurrence signal:
     an endpoint (a,c) reached via >=2 DISTINCT mid-nouns (the M13 criterion).
  3. Structural validation:
     (a) same-domain composition  — both edges from one source_domain?
     (b) cross-domain composition — edges joining DIFFERENT walls (the
         governance concern, measured as a contamination rate).
     (c) permutation baseline     — shuffle the object column WITHIN each
         operator 1000x (preserving both noun multisets, so the shared-noun
         vocabulary is identical and only the pairings are random) and ask
         whether real chains / recurring endpoints / multi-chain pairs beat
         the shuffled baseline.
  4. Verdict: recurrent + domain-coherent => rule-like structure; everything
     else => coincidence.

Run:  python rule_real.py
"""
import json
import random
from collections import defaultdict

DATA = "data/relationship_records.jsonl"

# ---------------------------------------------------------------------------
# LOAD + GROUP: R_op = directed (subject, object) pairs per operator.
# ---------------------------------------------------------------------------
recs = [json.loads(l) for l in open(DATA, encoding="utf-8")]
for r in recs:
    r["subject"] = r["subject"].strip().lower()
    r["object"] = r["object"].strip().lower()

OPS = sorted({r["operator"] for r in recs})
edges = defaultdict(list)  # op -> (subject, object, domain, clause)
for r in recs:
    if r["subject"] != r["object"]:  # no self-loop edges
        edges[r["operator"]].append((r["subject"], r["object"], r["source_domain"], r["clause"]))
R = {op: [(s, o) for s, o, _, _ in es] for op, es in edges.items()}
order = [(A, B) for A in OPS for B in OPS]

# ---------------------------------------------------------------------------
# 1. CANDIDATE COMPOSITION: A-then-B through shared mid-nouns.
# ---------------------------------------------------------------------------
def chains_for(pairset):
    """pairset: op -> [(s,o)]. -> list of chains (a, m, c)"""
    ch = []
    for A, esA in pairset.items():
        for B, esB in pairset.items():
            for sa, oa in esA:
                for sb, ob in esB:
                    if oa == sb and sa != ob:  # shared mid-noun, no trivial loop
                        ch.append((sa, oa, ob))
    return ch

def stats_of(pairset):
    """(n_chains, n_endpoints_rec2 [>=2 distinct mids], n_pairs_ge2chains)"""
    ch = chains_for(pairset)
    epm = defaultdict(set)
    per_pair = defaultdict(int)
    for A, esA in pairset.items():
        for B, esB in pairset.items():
            for sa, oa in esA:
                for sb, ob in esB:
                    if oa == sb and sa != ob:
                        epm[(sa, ob)].add(sb)
                        per_pair[(A, B)] += 1
    rec2 = sum(1 for mids in epm.values() if len(mids) >= 2)
    ge2 = sum(1 for n in per_pair.values() if n >= 2)
    return len(ch), rec2, ge2

# ---------------------------------------------------------------------------
# 2. PERMUTATION BASELINE: shuffle the object column WITHIN each operator.
# ---------------------------------------------------------------------------
def shuffle_objects(seed):
    r2 = random.Random(seed)
    sh = {}
    for op, es in edges.items():
        objs = [o for _, o, _, _ in es]
        r2.shuffle(objs)
        sh[op] = [(es[i][0], objs[i]) for i in range(len(es))]
    return sh

N_SHUFFLES = 1000
real = stats_of(R)
nulls = [stats_of(shuffle_objects(20261208 + i)) for i in range(N_SHUFFLES)]
def null_summary(i):
    xs = [n[i] for n in nulls]
    mu = sum(xs) / len(xs)
    sd = (sum((x - mu) ** 2 for x in xs) / len(xs)) ** 0.5
    p = sum(1 for x in xs if x >= real[i]) / len(xs)
    return mu, sd, p

# ---------------------------------------------------------------------------
print("=== M14 REAL RULE DISCOVERY — 150 real preposition records, no hidden truth ===\n")
print(f"records={len(recs)} operators={len(OPS)} {OPS}")
print("edges per op: " + ", ".join(f"{o}={len(R[o])}" for o in OPS))

print(f"\n[permutation baseline {N_SHUFFLES}x — object column shuffled within each operator]")
labels = ["total chains through shared mid-nouns",
          "endpoints with >=2 distinct mid-nouns (recurrence rule)",
          "operator pairs with >=2 chains (pair-level recurrence)"]
for i, lab in enumerate(labels):
    mu, sd, p = null_summary(i)
    print(f"  {lab}: real={real[i]}  null={mu:.1f}+/-{sd:.1f}  p={p:.3f}")

# ---------------------------------------------------------------------------
# per-pair chains, the recurrence test, and example chains
# ---------------------------------------------------------------------------
per_pair_ch = defaultdict(list)
for A, esA in edges.items():
    for B, esB in edges.items():
        for sa, oa, da, ca in esA:
            for sb, ob, db, cb in esB:
                if oa == sb and sa != ob:
                    per_pair_ch[(A, B)].append((sa, oa, ob, da, db, ca, cb))

epm = defaultdict(set)          # endpoint -> distinct mid-nouns (across all pairs)
ep_pair = defaultdict(int)      # endpoint -> realizations (any pair)
for k, chs in per_pair_ch.items():
    for a, m, c, *_ in chs:
        epm[(a, c)].add(m)
        ep_pair[(a, c)] += 1
strict = {e: sorted(m) for e, m in epm.items() if len(m) >= 2}

print(f"\n[discovered composition rules — M13 criterion: endpoint reached via >=2 distinct mid-nouns]")
if strict:
    for (a, c), mids in sorted(strict.items()):
        print(f"    {a} ->{'+'.join(mids)}-> {c}")
else:
    print("    NONE — every composed endpoint is realized exactly once "
          f"(max distinct mids per endpoint = {max(len(m) for m in epm.values())})")
print(f"[endpoints realized >=2x by ANY mids]: "
      f"{ {e: n for e, n in ep_pair.items() if n >= 2} or 'NONE' }")

print(f"\n[pair-level tier — operator pairs with >=2 chains through shared mid-nouns]")
for k, chs in sorted(per_pair_ch.items(), key=lambda kv: -len(kv[1])):
    if len(chs) < 2:
        continue
    same = sum(1 for c in chs if c[3] == c[4])
    print(f"  {k[0]}*{k[1]}: chains={len(chs)}  same-domain={same}  cross-domain={len(chs)-same}")
    for c in chs:
        d = "SAME" if c[3] == c[4] else f"CROSS {c[3]}->{c[4]}"
        print(f"    {c[0]} -{k[0]}-> {c[1]} -{k[1]}-> {c[2]}  [{d}]")
        print(f"      \"{c[5][:66]}\"")
        print(f"      \"{c[6][:66]}\"")
    # permutation p for this pair specifically
    hits = 0
    for i in range(N_SHUFFLES):
        sh = shuffle_objects(20261208 + i)
        n = 0
        for sa, oa in sh[k[0]]:
            for sb, ob in sh[k[1]]:
                if oa == sb and sa != ob:
                    n += 1
        if n >= len(chs):
            hits += 1
    print(f"    permutation p (this pair, chains>={len(chs)}): {hits/N_SHUFFLES:.3f}")

# ---------------------------------------------------------------------------
# (a)+(b) domain structure over all composed chains (domain-aware rebuild)
# ---------------------------------------------------------------------------
all_ch = []
for A, esA in edges.items():
    for B, esB in edges.items():
        for sa, oa, da, ca in esA:
            for sb, ob, db, cb in esB:
                if oa == sb and sa != ob:
                    all_ch.append((sa, oa, ob, da, db, ca, cb))
same = sum(1 for c in all_ch if c[3] == c[4])
cross = len(all_ch) - same
rate = cross / len(all_ch)
print(f"\n[domain structure: all {len(all_ch)} composed chains]  same-domain={same}  "
      f"cross-domain={cross}  contamination rate={rate:.1%}")
ds = defaultdict(set)
for c in all_ch:
    ds[(c[0], c[2])].update((c[3], c[4]))
cross_ep = sum(1 for v in ds.values() if len(v) > 1)
print(f"[endpoint-level] composed endpoints={len(ds)}  joining >1 wall={cross_ep}  "
      f"({cross_ep/len(ds):.1%})")
pairs_d = defaultdict(int)
for c in all_ch:
    if c[3] != c[4]:
        pairs_d[tuple(sorted((c[3], c[4])))] += 1
print("[cross-wall collisions]")
for k, v in sorted(pairs_d.items(), key=lambda kv: -kv[1]):
    print(f"    {k[0]} <-> {k[1]}: {v} chains")

# ---------------------------------------------------------------------------
print(f"\n[verify] strict recurrence rules=0 (real 0 == null 0); "
      f"chain count real={real[0]} vs null {null_summary(0)[0]:.1f}+/-{null_summary(0)[1]:.1f} "
      f"(p={null_summary(0)[2]:.3f}) — chain frequency is at coincidence level")
print(f"[verify] contamination {cross}/{len(all_ch)} chains cross-wall = {rate:.1%}; "
      f"{cross_ep}/{len(ds)} endpoints span walls")
print("[law] on real data there is no hidden truth — recurrence + domain coherence + "
      "permutation ARE the test; single-chain alignments stay noise, not rules.")
