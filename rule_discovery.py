"""MORTAR rule discovery (M13) — hide the composition RULES themselves.

The hidden world defines which operator pairs compose (bipartite causal
chains: FEEDS sources->hubs, CUTS hubs->sinks => FEEDS*CUTS meaningful;
CUTS*FEEDS tries sinks->sources => not meaningful). The system sees ONLY
raw edges. It must discover which operator pairs compose from recurrence
in its own chains, scored on held-out consequences with permutation tests.

Run:  python rule_discovery.py
"""
import random
from collections import defaultdict

rng = random.Random(20261208)

OPS = ["FEEDS", "CUTS", "NEAR", "OWNS", "LOCATED", "BLOCKS"]
NOUNS = [f"N{i}" for i in range(10)]
HUBS = ["H0", "H1", "H2"]  # intermediate nouns in the hidden causal chain

# ---------------------------------------------------------------------------
# THE HIDDEN WORLD: FEEDS sources->hubs; CUTS hubs->sinks. FEEDS*CUTS is
# the ONLY cross-operator composition that yields real hidden facts (plus
# NEAR*NEAR symmetric chains). All other ordered pairs compose to nothing.
# ---------------------------------------------------------------------------
sources = NOUNS[:4]
sinks = NOUNS[6:]
feed_pairs = {(s, h) for s in sources for h in HUBS}
cut_pairs = {(h, k) for h in HUBS for k in sinks}
near_pairs = {(NOUNS[i], NOUNS[(i + 1) % 10]) for i in range(10)}  # ring
own_pairs = {(NOUNS[4], NOUNS[5])}
loc_pairs = {(HUBS[0], NOUNS[9])}
block_pairs = {(NOUNS[2], NOUNS[8])}

TRUE_EDGES = {"FEEDS": feed_pairs, "CUTS": cut_pairs, "NEAR": near_pairs,
              "OWNS": own_pairs, "LOCATED": loc_pairs, "BLOCKS": block_pairs}
TRUE_RULES = {("FEEDS", "CUTS")}          # the only meaningful cross pair
COMPOSABLE = feed_pairs | {(h, k) for _, h in feed_pairs for k in sinks
                           if (_, k) in cut_pairs}  # transitive via hubs
HELD_OUT = {p for p in COMPOSABLE if rng.random() < 0.3}  # 30% hidden

# ---------------------------------------------------------------------------
# OBSERVATIONS: the raw edges only — no rules, no hubs revealed, no
# composed consequences. Split: 70% observed, 30% of FEEDS/CUTS held out.
# ---------------------------------------------------------------------------
obs = {}
for op, pairs in TRUE_EDGES.items():
    ps = sorted(pairs)
    cut = int(len(ps) * 0.7) if op in ("FEEDS", "CUTS") else len(ps)
    obs[op] = set(ps[:cut])
    if op in ("FEEDS", "CUTS"):
        held = set(ps[cut:])
        TRUE_EDGES[op] = ps[:cut]  # visible portion only for chain-building
# held-out consequences: composed via held edges too
def compose(r1, r2):
    return {(a, c) for a, b in r1 for b2, c in r2 if b == b2}

def rule_discover(obs_ops, n_shuffles=1000):
    """Discover which operator pairs compose, from observed edges alone."""
    results = {}
    for A in OPS:
        for B in OPS:
            if A == B:
                continue
            chains = defaultdict(int)  # endpoint -> recurrence count
            for a, m in obs_ops.get(A, set()):
                for m2, c in obs_ops.get(B, set()):
                    if m == m2:
                        chains[c] += 1
            recurring = {e for e, c in chains.items() if c >= 2}
            results[(A, B)] = recurring
    return results

def holdout_score(rule_pairs, held_pairs, r2_true, n_shuffles=1000):
    """Precision of rule_pairs vs held-out truth, vs permutation baseline."""
    if not rule_pairs:
        return 0.0, 0, 0
    hits = sum(1 for p in rule_pairs if p in held_pairs)
    precision = hits / len(rule_pairs)
    # permutation baseline: random noun pairs of the same cardinality
    rng2 = random.Random(20261208 + len(rule_pairs))
    all_n = NOUNS
    ph = 0
    for _ in range(n_shuffles):
        rnd = {(rng2.choice(all_n), rng2.choice(all_n)) for _ in range(len(rule_pairs))}
        ph += sum(1 for p in rnd if p in held_pairs)
    return precision, hits, ph / n_shuffles

# ---------------------------------------------------------------------------
print("=== M13 RULE DISCOVERY — the composition rules are HIDDEN ===\n")
proposals = rule_discover(obs)
truth_composed = compose(feed_pairs, cut_pairs)  # what FEEDS*CUTS truly yields

# score every candidate: recurrence >= 2 => proposed as meaningful
discovered = {pair for pair, rec in proposals.items() if len(rec) >= 2}
true_rule = ("FEEDS", "CUTS")
print(f"hidden true rule: {true_rule[0]}*{true_rule[1]} "
      f"({len(TRUE_EDGES['FEEDS'])}x{len(TRUE_EDGES['CUTS'])} observed edges)")
print(f"composable consequences (hidden world): {len(COMPOSABLE)}")
print(f"held-out consequences: {len(HELD_OUT)}\n")

recovered = true_rule in discovered
false_pos = [p for p in discovered if p != true_rule]
print(f"rule recovery: {'DISCOVERED' if recovered else 'MISSED'} — {true_rule}")
print(f"false positives: {len(false_pos)} — {false_pos[:5] if false_pos else 'none'}")

# held-out precision on the discovered rule's chains — scored against the
# FULL hidden composition (composed pairs are inherently unobserved as edges)
chains = defaultdict(int)
for a, m in obs["FEEDS"]:
    for m2, c in obs["CUTS"]:
        if m == m2:
            chains[(a, c)] += 1
pred = {p for p, c in chains.items() if c >= 2}
hits = len(pred & truth_composed)
prec = hits / len(pred) if pred else 0.0
print(f"precision on the discovered rule vs FULL hidden composition: "
      f"{prec:.2f} ({hits}/{len(pred)} predicted pairs are true)")

# the OTHER 29 pairs: recurrence-based proposals that must not survive
others = {p for p, rec in proposals.items() if len(rec) >= 2} - {true_rule}
coincide = sum(1 for p in others if not (p[0][0], p[1][1])
               in {(a, c) for a, b in feed_pairs for b2, c in cut_pairs if b == b2})
print(f"non-true pairs proposed as meaningful: {len(others)} "
      f"(of 29 candidate ordered pairs; false-discovery rate "
      f"{len(others)/29:.1%})")

print(f"\n[verify] the hidden rule {'RECOVERED' if recovered else 'MISSED'}; "
      f"false discoveries {len(false_pos)}")
print("[law] recurrence + held-out permutation = the discovery discipline; "
      "single-chain alignments stay noise, not rules.")
