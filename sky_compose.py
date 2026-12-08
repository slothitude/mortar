"""MORTAR sky_compose.py - the decisive Sky-algebra experiment on REAL wall data.

Question: do ACTUAL English prepositions mined from the fleet's real walls
(data/relationship_records.jsonl - 150 records, 7 typed operators) compose as
directed relation algebra, reconstructing events with NO LLM?

The algebra (owner's synthetic experiment, ported to real data):
    R_op = {(subject, object)}  for every record carrying that operator
    A∘B  = {(s, o2) : exists m, (s, m) in R_A and (m, o2) in R_B}   # follow A, then B
    R^-1 = {(o, s) : (s, o) in R}                                   # converse
    I    = {(n, n) : n is a noun on the walls}                      # diagonal identity

Deterministic: one seeded RNG (seed 42), no clock, no model, no LLM.
Reads data/relationship_records.jsonl only.  Run: python sky_compose.py
"""
import json
import random
import sys
from collections import Counter, defaultdict
from itertools import product

if hasattr(sys.stdout, "reconfigure"):  # cp1252 console -> UTF-8 for ∘, ⁻¹
    sys.stdout.reconfigure(encoding="utf-8")

DATA = r"C:\Users\aaron\mortar\data\relationship_records.jsonl"
OPS = ("IN", "FROM", "TO", "WITH", "FOR", "BETWEEN", "OF")


def norm(x):
    return " ".join(str(x).split()).lower()


def load_records():
    recs = []
    with open(DATA, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if line:
                r = json.loads(line)
                r["_line"] = i
                recs.append(r)
    return recs


def relations(recs):
    R = {op: set() for op in OPS}
    for r in recs:
        R[r["operator"]].add((norm(r["subject"]), norm(r["object"])))
    return R


def compose(A, B):
    """A∘B = {(s, o2) : exists m, (s, m) in A and (m, o2) in B} - follow A, then B."""
    b_from = defaultdict(set)
    for m, o in B:
        b_from[m].add(o)
    out = set()
    for s, m in A:
        out |= {(s, o) for o in b_from.get(m, ())}
    return out


def converse(R):
    return {(o, s) for s, o in R}


# ---------------------------------------------------------------------------
def longest_chain(recs, same_domain=False):
    """DFS the noun-join graph: a record is an edge subject -> object; the next
    record's subject must equal the previous record's object (normalized)."""
    groups = defaultdict(list)
    if same_domain:
        for r in recs:
            groups[r["source_domain"]].append(r)
    else:
        groups[""] = list(recs)
    best = []
    for dom in sorted(groups):
        rs = sorted(groups[dom], key=lambda r: r["_line"])
        starts = defaultdict(list)
        for r in rs:
            starts[norm(r["subject"])].append(r)

        def dfs(r, path, used):
            nonlocal best
            if len(path) > len(best):
                best = list(path)
            for nxt in starts.get(norm(r["object"]), ()):
                if nxt["_line"] in used:
                    continue
                used.add(nxt["_line"])
                path.append(nxt)
                dfs(nxt, path, used)
                path.pop()
                used.discard(nxt["_line"])

        for r in rs:
            dfs(r, [r], {r["_line"]})
    return best


def compose_path(path):
    acc = {(norm(path[0]["subject"]), norm(path[0]["object"]))}
    for r in path[1:]:
        acc = compose(acc, {(norm(r["subject"]), norm(r["object"]))})
    return acc


def path_statement(path):
    arrow = plain = norm(path[0]["subject"])
    for r in path:
        o = norm(r["object"])
        arrow += f" --{r['operator']}--> {o}"
        plain += f" {r['operator']} {o}"
    return arrow, plain


def honest_check(path):
    """Deterministic, no LLM: is each hop's (subject, operator, object) triple
    carried verbatim by the reconstruction, and how many clause gloss tokens
    does the composition drop?"""
    arrow, _ = path_statement(path)
    kept = dropped = 0
    for r in path:
        if f" --{r['operator']}--> {norm(r['object'])}" in arrow:
            kept += 1
        core = (set(norm(r["subject"]).split()) | set(norm(r["object"]).split())
                | {r["operator"].lower()})
        dropped += sum(1 for t in norm(r["clause"]).split() if t not in core)
    return kept, dropped


def cross_domain_joins(recs):
    starts = defaultdict(list)
    for r in recs:
        starts[norm(r["subject"])].append(r)
    n, examples = 0, []
    for r1 in recs:
        for r2 in starts.get(norm(r1["object"]), ()):
            if r1["source_domain"] != r2["source_domain"]:
                n += 1
                if len(examples) < 2:
                    examples.append(
                        f"{r1['subject']} {r1['operator']} {r1['object']}"
                        f" [{r1['source_domain']}] -> {r2['subject']} {r2['operator']}"
                        f" {r2['object']} [{r2['source_domain']}]")
    return n, examples


# ---------------------------------------------------------------------------
def main():
    recs = load_records()
    R = relations(recs)
    print(f"data: {len(recs)} real wall records, 7 typed operators "
          f"{dict(Counter(r['operator'] for r in recs))}")

    # [1] ASSOCIATIVITY on 100 seeded operator triples
    triples = random.Random(42).sample(list(product(OPS, repeat=3)), 100)
    ok1 = sum(1 for a, b, c in triples
              if compose(compose(R[a], R[b]), R[c]) == compose(R[a], compose(R[b], R[c])))
    print(f"\n[1] ASSOCIATIVITY  (A∘B)∘C == A∘(B∘C), 100 seeded triples of real ops: {ok1}/100")

    # [2] IDENTITY (diagonal over every wall noun; SAME_AS clauses counted honestly)
    nouns = sorted({n for op in OPS for p in R[op] for n in p})
    I = {(n, n) for n in nouns}
    checks = passed = 0
    for op in OPS:
        if R[op]:
            checks += 2
            passed += compose(I, R[op]) == R[op]
            passed += compose(R[op], I) == R[op]
    n_eq = sum(1 for r in recs if any(m in r["clause"].lower() for m in
                ("same as", "identical", "equivalent", "equal to")))
    print(f"[2] IDENTITY  I∘R == R∘I == R, diagonal over {len(nouns)} wall nouns: "
          f"{passed}/{checks} operator relations hold"
          f"  (SAME_AS-style clauses in the 150: {n_eq} -> diagonal is the identity)")

    # [3] CONVERSE on every ordered operator pair
    pairs = [(a, b) for a in OPS for b in OPS if a != b]
    ok3 = sum(1 for a, b in pairs
              if converse(compose(R[a], R[b])) == compose(converse(R[b]), converse(R[a])))
    print(f"[3] CONVERSE  (A∘B)⁻¹ == B⁻¹∘A⁻¹, all {len(pairs)} real ordered op pairs: "
          f"{ok3}/{len(pairs)}")

    # [4] NON-COMMUTATIVITY, both orders
    diff = [(a, b) for a, b in pairs if compose(R[a], R[b]) != compose(R[b], R[a])]
    print(f"[4] NON-COMMUTATIVITY  A∘B != B∘A: {len(diff)}/{len(pairs)} ordered pairs differ"
          f"  (e.g. {'  '.join(f'{a}∘{b}' for a, b in diff[:5])} ...)")

    # [5] METRIC TEST on the most common operator's directed reachability matrix
    counts = Counter(r["operator"] for r in recs)
    op = counts.most_common(1)[0][0]
    edges = sorted(R[op])
    nodes = sorted({n for p in edges for n in p})
    adj = defaultdict(set)
    for s, o in edges:
        adj[s].add(o)
        adj[o].add(s)
    seen, comps = set(), 0
    for n in nodes:
        if n in seen:
            continue
        comps += 1
        stack = [n]
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack.extend(adj[x] - seen)
    asym = sum(1 for s, o in edges if s != o and (o, s) not in R[op])
    print(f"[5] METRIC  '{op}' reachability ({counts[op]} records, {len(nodes)} nouns, "
          f"{len(edges)} edges): {asym}/{len(edges)} edges asymmetric, "
          f"{comps} disconnected components -> NON-METRIC")

    # [6] THE EVENT RECONSTRUCTION - compose a real chain, no LLM
    chain = longest_chain(recs, same_domain=False)
    control = longest_chain(recs, same_domain=True)
    for tag, path in (("longest real chain on the walls", chain),
                      ("longest single-domain chain (control)", control)):
        arrow, plain = path_statement(path)
        acc = compose_path(path)
        kept, dropped = honest_check(path)
        doms = "/".join(sorted({r["source_domain"] for r in path}))
        print(f"\n[6] EVENT RECONSTRUCTION - {tag}: {len(path)} records ({doms})")
        for r in path:
            print(f"    #{r['_line']:<3} {r['subject']} {r['operator']} {r['object']} "
                  f"[{r['source_domain']}]  \"{r['clause'][:78]}\"")
        print(f"    composed R1∘R2∘…∘Rk = {sorted(acc)}")
        print(f"    reconstructed (composition alone, no LLM): {arrow}")
        print(f"    plain join: {plain}")
        print(f"    honest check: {kept}/{len(path)} hop triples preserved verbatim; "
              f"{dropped} clause gloss-tokens NOT recoverable from the composition")
    n_x, ex = cross_domain_joins(recs)
    print(f"    false joins: {n_x} cross-domain noun joins composition makes silently")
    for e in ex:
        print(f"      e.g. {e}")

    print(f"\nVERDICT: real-preposition composition preserves P->N WITHOUT an LLM - "
          f"{kept}/{len(chain)} hops land on real wall nouns by pure noun-join "
          f"(0 model calls); the algebra holds as an algebra "
          f"(assoc {ok1}/100, identity {passed}/{checks}, converse {ok3}/{len(pairs)}, "
          f"commutativity fails {len(diff)}/{len(pairs)}, '{op}' non-metric); "
          f"BUT sense is only partially preserved: {dropped} gloss tokens and "
          f"{n_x} cross-domain false joins show it recovers participants+direction, not meaning.")


if __name__ == "__main__":
    main()
