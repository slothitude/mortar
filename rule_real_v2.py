"""MORTAR rule discovery v2 (M15) — the clause-level re-run of M14's null.

Re-runs rule_discovery.py's M13 machinery (recurrence-based rule_discover +
permutation scoring) on the clause-level records from clause_miner.py
(data/relationship_records_clause.jsonl, provenance "clause_mined"). There
is still NO hidden truth set — this is real English, not the synthetic
hidden world — so the held-out scoring of M13 (holdout_score against hidden
truth) is replaced by the permutation null rule_real.py used: shuffle the
object column WITHIN each operator, preserving both noun multisets, so the
shared-noun vocabulary is identical and only the pairings are random.

CRITERION, declared before any result was seen — thresholds are picked the
same way rule_discovery.py picks them, nothing tuned against the outcome:

  discovery  (rule_discovery.rule_discover, verbatim logic): for each
             ordered CROSS-operator pair (A,B), A != B — an endpoint (a,c)
             is a chain a -A-> m -B-> c through a shared mid-noun; its
             recurrence is the number of DISTINCT mid-nouns realizing it.
             recurring endpoints = recurrence >= 2.
  proposal   an operator pair is PROPOSED as a composition rule when it has
             >= 2 recurring endpoints (M13's `discovered` threshold).
  survival   PROPOSED and permutation p < 0.05, where p is the fraction of
             1000 shuffles whose recurring-endpoint count for that pair is
             >= the real count.

A null result is a legitimate finding. Reported honestly either way: the
number of clause records mined, the density (distinct edges / distinct
nouns) next to the sentence-level 150-record file, candidate rules with
recurrence counts and p-values, and the survival verdict.

Run:  python rule_real_v2.py
"""
import json
import random
import sys
from collections import defaultdict

CLAUSE_DATA = "data/relationship_records_clause.jsonl"
SENT_DATA = "data/relationship_records.jsonl"   # read-only M14 reference
N_SHUFFLES = 1000                # rule_discovery.py / rule_real.py protocol
SEED = 20261208                  # same seed family as rule_discovery.py
ALPHA = 0.05                     # declared survival line


def load(path):
    recs = [json.loads(l) for l in open(path, encoding="utf-8")]
    for r in recs:
        r["subject"] = r["subject"].strip().lower()
        r["object"] = r["object"].strip().lower()
    return recs


def structure(recs):
    """op -> (ordered distinct edge list with domains, distinct pair set)."""
    es = defaultdict(list)
    seen = set()
    for r in recs:
        s, o, op, d = r["subject"], r["object"], r["operator"], r["source_domain"]
        if s == o:
            continue                       # no self-loop edges (rule_real.py)
        key = (s, o, op)
        if key in seen:
            continue
        seen.add(key)
        es[op].append((s, o, d))
    return es


def density(recs):
    """(distinct directed edges, distinct nouns, edges/noun)."""
    es = structure(recs)
    edges = sum(len(v) for v in es.values())
    nouns = {r["subject"] for r in recs} | {r["object"] for r in recs}
    return edges, len(nouns), edges / len(nouns) if nouns else 0.0


def align(A_edges, B_edges):
    """(A,B) alignment: chains + endpoint -> distinct-mid count, via indexes.
    Mirrors rule_discovery.rule_discover's inner loop (set-based pairs, so a
    chain count == distinct mid count) with rule_real.py's a != c guard."""
    a_by_obj = defaultdict(list)
    for s, o, _ in A_edges:
        a_by_obj[o].append(s)
    b_by_subj = defaultdict(list)
    for s, o, _ in B_edges:
        b_by_subj[s].append(o)
    epm = defaultdict(int)               # (a,c) -> distinct mids
    n_chains = 0
    for m, subjects in a_by_obj.items():
        objs = b_by_subj.get(m)
        if not objs:
            continue
        for s in subjects:
            for c in objs:
                if s != c:               # no trivial a->m->a loop
                    epm[(s, c)] += 1
                    n_chains += 1
    rec2 = sum(1 for n in epm.values() if n >= 2)
    return n_chains, rec2, epm


def chains_all(es, cross_only=False):
    """Global structural stats (rule_real.py's stats_of, chain + rec2)."""
    chains = rec2 = 0
    ops = sorted(es)
    for A in ops:
        for B in ops:
            if cross_only and A == B:
                continue
            c, r, _ = align(es[A], es[B])
            chains += c
            rec2 += r
    return chains, rec2


def shuffled(es, rnd):
    """Object column shuffled WITHIN each operator (rule_real.py's null)."""
    sh = {}
    for op, e in es.items():
        objs = [o for _, o, _ in e]
        rnd.shuffle(objs)
        sh[op] = [(e[i][0], objs[i], e[i][2]) for i in range(len(e))]
    return sh


def permutation_null(es):
    """Per ordered cross pair: null distribution of the recurring-endpoint
    count under the object-column shuffle."""
    ops = sorted(es)
    pairs = [(A, B) for A in ops for B in ops if A != B]
    nulls = {p: [] for p in pairs}
    for i in range(N_SHUFFLES):
        sh = shuffled(es, random.Random(SEED + i))
        for A, B in pairs:
            _, r, _ = align(sh[A], sh[B])
            nulls[(A, B)].append(r)
    return pairs, nulls


# ---------------------------------------------------------------------------
def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass

    cl = load(CLAUSE_DATA)
    sent = load(SENT_DATA)
    es = structure(cl)

    n_edges, n_nouns, dens = density(cl)
    s_edges, s_nouns, s_dens = density(sent)
    print("=== M15 RULE DISCOVERY v2 — clause-level records, M13 machinery ===\n")
    print(f"[data] clause records={len(cl)} from {CLAUSE_DATA} "
          f"(provenance clause_mined, 17-seed corpus)")
    print(f"[data] distinct directed edges={n_edges} over {n_nouns} nouns "
          f"| density {dens:.2f} edges/noun")
    print(f"[cmp ] sentence-level M14 file: {len(sent)} records, "
          f"{s_edges} edges over {s_nouns} nouns | density {s_dens:.2f} "
          f"edges/noun -> granularity grew the graph "
          f"{n_edges / max(s_edges, 1):.0f}x on {n_nouns / max(s_nouns, 1):.1f}x "
          f"the noun vocabulary")
    print("edges per op: " + ", ".join(f"{o}={len(es[o])}" for o in sorted(es)))

    # global structural stats, same conventions as rule_real.py's M14 numbers
    ch_all, rec_all = chains_all(es)
    ch_cross, rec_cross = chains_all(es, cross_only=True)
    print(f"\n[structure] composed chains through shared mid-nouns: "
          f"{ch_all} (all ordered pairs incl. same-op) | {ch_cross} "
          f"(cross-op only, M13's rule_discover scope)")

    # permutation machinery: 1000 shuffles, per-pair nulls
    pairs, nulls = permutation_null(es)

    # discovery, M13 criterion: >= 2 recurring endpoints proposes the pair
    real_stats = {}
    proposals = []
    for A, B in pairs:
        n_ch, n_r2, epm = align(es[A], es[B])
        real_stats[(A, B)] = (n_ch, n_r2, epm)
        if n_r2 >= 2:
            p = sum(1 for x in nulls[(A, B)] if x >= n_r2) / N_SHUFFLES
            proposals.append((A, B, n_ch, n_r2, epm, p))

    proposals.sort(key=lambda t: (t[5], -t[3]))
    print(f"\n[discovery] {len(pairs)} ordered cross-operator pairs tested "
          f"(M13 rule_discover scope, A != B); proposal threshold "
          f"recurrence >= 2 (rule_discovery.py); survival = proposal AND "
          f"permutation p < {ALPHA} ({N_SHUFFLES} shuffles, seed {SEED})")
    print(f"[discovery] pairs PROPOSED by recurrence: {len(proposals)} "
          f"of {len(pairs)}")

    if not proposals:
        print("\n--- candidate rules ---")
        print("    NONE — no operator pair reaches 2 recurring endpoints")
    else:
        print("\n--- candidate rules (recurrence + permutation) ---")
        for A, B, n_ch, n_r2, epm, p in proposals:
            survivors = sorted(e for e, n in epm.items() if n >= 2)
            a_obj, b_objset = pair_indexes(es, A, B)
            print(f"  {A}*{B}: recurring endpoints={n_r2}  chains={n_ch}  "
                  f"permutation p={p:.3f}")
            for (a, c) in survivors[:6]:
                mids = sorted(_mids_of(a_obj, b_objset, a, c))
                print(f"    {a} ->{'/'.join(mids)}-> {c}")
            if len(survivors) > 6:
                print(f"    ... {len(survivors) - 6} more endpoints")

    # survival verdict
    survived = [t for t in proposals if t[5] < ALPHA]
    print(f"\n[verdict] rules surviving recurrence>=2 AND p<{ALPHA}: "
          f"{len(survived)} of {len(pairs)} tested pairs")
    for A, B, n_ch, n_r2, epm, p in survived:
        print(f"    SURVIVES {A}*{B}: endpoints={n_r2} chains={n_ch} p={p:.3f}")
    if not survived and proposals:
        best = min(proposals, key=lambda t: t[5])
        n_beaten = sum(1 for t in proposals if t[5] > 0.95)
        print(f"    null: best p among proposals is {best[5]:.3f} "
              f"({best[0]}*{best[1]}, {best[3]} recurring endpoints) — "
              f"{n_beaten}/{len(proposals)} proposed pairs sit at p>0.95, i.e. "
              f"the random pairing null matches or beats their recurrence; "
              f"recurrence here is what any noun pairing produces, not "
              f"operator-specific structure")
    if not survived and not proposals:
        mu_all = sum(sum(nulls[p]) for p in pairs) / (len(pairs) * N_SHUFFLES)
        print(f"    null: a random pairing yields {mu_all:.2f} recurring "
              f"endpoints per pair on average — the real record set sits at "
              f"coincidence level")

    print(f"\n[honest] no threshold was tuned: recurrence >= 2 and "
          f"{N_SHUFFLES} shuffles are rule_discovery.py's own protocol, "
          f"p < {ALPHA} was declared before the run. Multiple-testing "
          f"context: {len(pairs)} pairs tested, so ~{len(pairs) * ALPHA:.1f} "
          f"survivors are expected from chance at this alpha alone.")


def pair_indexes(es, A, B):
    """a -> set of mids (A-edges from a), mid -> set of c (B-edges from mid)."""
    a_obj = defaultdict(set)
    for s, o, _ in es[A]:
        a_obj[s].add(o)
    b_objset = defaultdict(set)
    for s, o, _ in es[B]:
        b_objset[s].add(o)
    return a_obj, b_objset


def _mids_of(a_obj, b_objset, a, c):
    """The distinct mid-nouns realizing one composed endpoint (for printing).
    Chain a -A-> m -B-> c: A-edge (a, m), B-edge (m, c)."""
    return {m for m in a_obj.get(a, ()) if c in b_objset.get(m, ())}


if __name__ == "__main__":
    main()
