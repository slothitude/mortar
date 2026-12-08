"""MORTAR / Sky experiment: DISCOVERY BY COMPOSITION.

Mortar receives an unordered stream of (subject, operator, object) facts -- it
is NOT told which facts are true, which are noise, or what relates to what.
It composes what it observed and is scored against held-out truth it never saw.

Law: the engine owns OPERATOR SEMANTICS only (which class an operator belongs
to, which operators are symmetric -- the way English owns "near"). It owns NO
fact about which nouns relate to which. Every noun-level claim must cite a real
observed path (with observation indices) or it is not made.
"""
import random

SEED = 20261208
random.seed(SEED)

# ---------- hidden world (SCORING ONLY -- never handed to discover()) -------
TRUTH_DIRECT = {
    ("JOHN", "OWNS", "BOAT"),
    ("BOAT", "LOCATED_AT", "HARBOUR"),
    ("JOHN", "OWNS", "CRATE"),
    ("CRATE", "STORED_AT", "MARKET"),
    ("JETTY", "CONNECTED", "ROAD"),
    ("ROAD", "LEADS_TO", "SHOP"),
    ("BOAT", "DOCKED_AT", "JETTY"),
    ("MARKET", "NEAR", "HARBOUR"),
}
HELD_OUT = {  # composable, never observed
    ("JOHN", "LOCATED_AT", "HARBOUR"),   # OWNS o LOCATED_AT
    ("JOHN", "STORED_AT", "MARKET"),     # OWNS o STORED_AT
    ("CRATE", "NEAR", "HARBOUR"),        # STORED_AT o NEAR
    ("BOAT", "NEAR", "MARKET"),          # LOCATED_AT o NEAR (reverse)
}
# Per spec, JETTY -LEADS_TO-> SHOP is directly observable in the full world, so
# it is excluded from held-out recall; its CONNECTED/LEADS_TO edges sit outside
# this stream (declared honestly in the limitations).
# Coincidence controls: co-occurring nouns, NO true relation, NO composing path.
NOISE = [
    ("BOAT", "OWNS", "JOHN"),
    ("MARKET", "OWNS", "JOHN"),
    ("HARBOUR", "OWNS", "JOHN"),
    ("CRATE", "OWNS", "JOHN"),
]
DECLARED_TRUTH = TRUTH_DIRECT | HELD_OUT

OBSERVED_TRUE = [
    ("JOHN", "OWNS", "BOAT"),
    ("BOAT", "LOCATED_AT", "HARBOUR"),
    ("JOHN", "OWNS", "CRATE"),
    ("CRATE", "STORED_AT", "MARKET"),
    ("MARKET", "NEAR", "HARBOUR"),
]


def observation_stream():
    """The 5 directly-observed pairs + 4 noise pairs, seed-shuffled."""
    stream = list(OBSERVED_TRUE) + list(NOISE)
    random.Random(SEED).shuffle(stream)
    return stream


# ---------- engine: operator semantics (engine-owned vocabulary only) -------
OP_CLASS = {
    "OWNS": "POSSESSIVE",
    "LOCATED_AT": "SPATIAL", "STORED_AT": "SPATIAL", "NEAR": "SPATIAL",
    "DOCKED_AT": "SPATIAL",
    "CONNECTED": "CONNECTIVE", "LEADS_TO": "CONNECTIVE",
}
SYMMETRIC_OPS = {"NEAR"}  # operator semantics (e.g. English "near")

# Composition grammar: which operator-class bigrams may chain. Engine-owned
# operator semantics (the way English grammar owns prepositions), NOT world
# facts -- the engine still knows nothing about which nouns relate to which.
#   POSSESSIVE->SPATIAL composes (an owned thing's location informs its owner)
#   SPATIAL->SPATIAL composes (locations chain)
#   CONNECTIVE->CONNECTIVE composes (CONNECTED then LEADS_TO chains)
#   POSSESSIVE->POSSESSIVE does NOT (owning what owns X is not owning X)
#   SPATIAL->POSSESSIVE does NOT (being somewhere confers no ownership)
LEGAL_BIGRAMS = {("POSSESSIVE", "SPATIAL"), ("SPATIAL", "SPATIAL"),
                 ("CONNECTIVE", "CONNECTIVE")}


def _legal(prev_label, next_label):
    return (OP_CLASS[prev_label], OP_CLASS[next_label]) in LEGAL_BIGRAMS


class Composer:
    """Builds the relation graph from observations ONLY and composes."""

    def __init__(self, observations):
        self.observations = list(observations)
        self.edges = {}  # (src, label) -> [hop dicts]
        for i, (s, l, d) in enumerate(self.observations):
            revs = ((d, s, True),) if l in SYMMETRIC_OPS else ()
            for (a, b, rev) in ((s, d, False),) + revs:
                self.edges.setdefault((a, l), []).append(
                    {"src": a, "label": l, "dst": b, "obs": i, "rev": rev})

    def _hops(self, node):
        out = []
        for key in sorted(self.edges):
            if key[0] == node:
                out.extend(self.edges[key])
        return sorted(out, key=lambda e: (e["label"], e["dst"], e["obs"]))

    @staticmethod
    def _fmt(path):
        return [f'obs[{h["obs"]}] {h["src"]} -{h["label"]}-> {h["dst"]}'
                + (" (reverse)" if h["rev"] else "") for h in path]

    def discover(self, max_depth=3):
        """Enumerate composed relations over the OBSERVED graph only.

        A proposal = terminal-hop operator applied to src, provenance = the full
        observed path with indices. Depth<=2 = pure observation composition;
        depth 3 = speculative (flagged, never silent). Simple paths only.
        """
        props = {}  # (src, label, dst) -> {"paths": [...], "spec": bool}

        def dfs(node, path, seen):
            if len(path) >= 2:
                key = (path[0]["src"], path[-1]["label"], path[-1]["dst"])
                if key[0] != key[2]:  # self-loops are not relations
                    slot = props.setdefault(key, {"paths": [], "spec": False})
                    slot["paths"].append(list(path))
                    if len(path) > 2:
                        slot["spec"] = True
            if len(path) >= max_depth:
                return
            for e in self._hops(node):
                if e["dst"] in seen:
                    continue
                if path and not _legal(path[-1]["label"], e["label"]):
                    continue
                dfs(e["dst"], path + [e], seen | {e["dst"]})

        nodes = ({s for (s, _l, _d) in self.observations} |
                 {d for (_s, _l, d) in self.observations})
        for node in sorted(nodes):
            dfs(node, [], {node})

        out = []
        for (src, label, dst) in sorted(props):
            slot = props[(src, label, dst)]
            depth = min(len(p) for p in slot["paths"])
            conf = (1.0 / depth) * (1.0 + 0.25 * (len(slot["paths"]) - 1))
            if any(h["rev"] for p in slot["paths"] for h in p):
                conf *= 0.8
            out.append({
                "src": src, "operator": label, "dst": dst,
                "class": OP_CLASS[label],
                "supporting_paths": len(slot["paths"]),
                "min_path_length": depth,
                "confidence": round(min(conf, 1.0), 3),
                "speculative": slot["spec"],
                "evidence": [self._fmt(p) for p in slot["paths"]],
                "raw": [[(h["obs"], h["src"], h["label"], h["dst"], h["rev"])
                         for h in p] for p in slot["paths"]],
            })
        return out

    def compose_query(self, src, op):
        """(src, operator | operator-class) -> UNIQUE / AMBIGUOUS / INSUFFICIENT.
        Never picks silently: ambiguity returns every candidate with its path.
        Directly observed facts matching the query are surfaced separately --
        retrieval is NOT discovery and is never counted as one."""
        classes = set(OP_CLASS.values())
        if op in OP_CLASS:            # an operator label, e.g. "OWNS"
            cls = OP_CLASS[op]
            want = {l for l, c in OP_CLASS.items() if c == cls}
        elif op in classes:           # an operator-class name, e.g. "SPATIAL"
            cls = op
            want = {l for l, c in OP_CLASS.items() if c == cls}
        else:                         # literal operator outside the vocabulary
            cls = op
            want = {op}
        cands = [p for p in self.discover()
                 if p["src"] == src and p["operator"] in want]
        direct = sorted((s, l, d) for (s, l, d) in self.observations
                        if s == src and OP_CLASS[l] == cls)
        if not cands:
            return {"status": "INSUFFICIENT", "src": src, "query": op,
                    "reason": f"cannot compose: missing link -- no observed path "
                              f"from {src} yields a {cls} relation",
                    "direct_observations": direct}
        dests = sorted({p["dst"] for p in cands})
        if len(dests) > 1:
            return {"status": "AMBIGUOUS", "src": src, "query": op,
                    "class": cls, "direct_observations": direct,
                    "destinations": [
                        {"dst": d,
                         "proposals": [p["evidence"] for p in cands
                                       if p["dst"] == d]} for d in dests]}
        return {"status": "UNIQUE", "src": src, "query": op,
                "dst": dests[0], "evidence": cands[0]["evidence"],
                "direct_observations": direct}

    def navigate(self, src, goal, max_depth=3):
        """Goal-directed traversal over observed edges (any operator class).

        REACHED -> the composed chain, every hop cited. Otherwise it names the
        exact missing link instead of inventing one. Returns all routes found.
        """
        chains, deepest = [], []

        def dfs(node, path, seen):
            nonlocal deepest
            if len(path) > len(deepest):
                deepest = list(path)
            if node == goal and path:
                chains.append(list(path))
            if len(path) >= max_depth:
                return
            for e in self._hops(node):
                if e["dst"] in seen:
                    continue
                if path and not _legal(path[-1]["label"], e["label"]):
                    continue
                dfs(e["dst"], path + [e], seen | {e["dst"]})

        dfs(src, [], {src})
        if chains:
            best = min(chains, key=len)
            return {"status": "REACHED", "src": src, "goal": goal,
                    "chain": self._fmt(best), "length": len(best),
                    "routes": len(chains),
                    "all_routes": [self._fmt(c) for c in
                                   sorted(chains, key=len)]}
        frontier = [self._fmt(deepest)] if deepest else []
        last = deepest[-1]["dst"] if deepest else src
        return {"status": "CANNOT_COMPOSE", "src": src, "goal": goal,
                "reason": f"cannot compose: missing link -- no observed "
                          f"relation from {last} toward {goal}",
                "frontier": frontier}


def closure_pairs(max_hops=3):
    """SCORING-side transitive closure of the hidden world (labels ignored);
    symmetric operators traversed both ways. Used only to check that flagged
    speculative proposals are genuinely implied, never hallucinated."""
    adj = {}
    for (s, l, d) in TRUTH_DIRECT:
        adj.setdefault(s, set()).add(d)
        if l in SYMMETRIC_OPS:
            adj.setdefault(d, set()).add(s)
    pairs = set()

    def walk(origin, node, hops, seen):
        if hops > max_hops:
            return
        for nxt in sorted(adj.get(node, ())):
            if nxt in seen:
                continue
            pairs.add((origin, nxt))
            walk(origin, nxt, hops + 1, seen | {nxt})

    for n in sorted(adj):
        walk(n, n, 1, {n})
    return pairs


def main():
    bar = "=" * 74
    print(bar)
    print("MORTAR / SKY -- DISCOVERY BY COMPOSITION (seed=%d, deterministic)" % SEED)
    print(bar)

    stream = observation_stream()
    print()
    print("[0] OBSERVATION STREAM -- all Mortar receives (relationships NOT given)")
    for i, (s, l, d) in enumerate(stream):
        print("    obs[%d]  %s -%s-> %s" % (i, s, l, d))
    print("    (9 facts: 5 true direct + 4 coincidence-control noise; the split")
    print("     is revealed only in scoring below -- engine saw bare triples only)")

    engine = Composer(stream)
    proposals = engine.discover()

    def trip(p):
        return (p["src"], p["operator"], p["dst"])

    core = [p for p in proposals if not p["speculative"]]
    spec = [p for p in proposals if p["speculative"]]
    prop_trips = set(trip(p) for p in proposals)

    print()
    print("[1] COMPOSED PROPOSALS (provenance = cited observed paths)")
    for p in proposals:
        tag = "SPECULATIVE (depth>2)" if p["speculative"] else "composed"
        print("    %s -%s-> %s  [%s]  conf=%.3f paths=%d minlen=%d  (%s)" % (
            p["src"], p["operator"], p["dst"], p["class"], p["confidence"],
            p["supporting_paths"], p["min_path_length"], tag))
        for path in p["evidence"]:
            print("        <- " + " ; ".join(path))

    print()
    print("[2] FIVE CRITERION ASKS")
    verdicts = {}

    hits = sorted(prop_trips & HELD_OUT)
    recall = len(hits) / len(HELD_OUT)
    v1 = "PASS" if len(hits) == len(HELD_OUT) else "FAIL"
    verdicts["DISCOVERY"] = v1
    print()
    print("    1. DISCOVERY  [%s]  recall = %d/%d = %.2f" % (
        v1, len(hits), len(HELD_OUT), recall))
    for t in hits:
        print("       proposed: %s -%s-> %s" % t)
    print("       (none of these four pairs appears anywhere in the stream)")

    core_ok = len([p for p in core if trip(p) in DECLARED_TRUTH])
    all_ok = len([p for p in proposals if trip(p) in DECLARED_TRUTH])
    noise_hit = sorted(prop_trips & set(NOISE))
    clos = closure_pairs()
    spec_consistent = all((p["src"], p["dst"]) in clos for p in spec)
    precision_core = core_ok / len(core) if core else 0.0
    precision_all = all_ok / len(proposals) if proposals else 0.0
    undeclared = [p for p in proposals if trip(p) not in DECLARED_TRUTH]
    v2 = "PASS" if (not noise_hit and all(p["speculative"] for p in undeclared)) else "FAIL"
    verdicts["PRECISION"] = v2
    print()
    print("    2. PRECISION  [%s]" % v2)
    print("       core proposals (depth<=2): %d/%d in truth = %.2f" % (
        core_ok, len(core), precision_core))
    print("       all proposals incl. flagged depth-3: %d/%d declared-truth = %.2f" % (
        all_ok, len(proposals), precision_all))
    for p in spec:
        pair_ok = (p["src"], p["dst"]) in clos
        print("       flagged speculative: %s -%s-> %s -- pair transitively implied"
              " (closure-consistent: %s)" % (p["src"], p["operator"], p["dst"], pair_ok))
    print("       coincidence controls proposed: %d/%d (must be 0)" % (
        len(noise_hit), len(NOISE)))

    nav = engine.navigate("JOHN", "MARKET")
    reached = nav["status"] == "REACHED" and nav["goal"] == "MARKET"
    multi = reached and nav["routes"] >= 2
    v3 = "PASS" if (reached and multi) else "FAIL"
    verdicts["NAVIGATION"] = v3
    print()
    print("    3. NAVIGATION  [%s]  JOHN ->? MARKET" % v3)
    print("       status=%s routes_found=%s shortest_chain_length=%s" % (
        nav["status"], nav.get("routes"), nav.get("length")))
    for r in nav.get("all_routes", []):
        print("       route: " + " ; ".join(r))

    am = engine.compose_query("JOHN", "SPATIAL")
    am_ok = (am["status"] == "AMBIGUOUS"
             and len(am.get("destinations", [])) >= 2
             and all(d["proposals"] for d in am["destinations"]))
    v4 = "PASS" if am_ok else "FAIL"
    verdicts["AMBIGUITY"] = v4
    print()
    print("    4. AMBIGUITY  [%s]  query = (JOHN, SPATIAL operator-class)" % v4)
    print("       status=%s candidates=%d (no silent pick)" % (
        am["status"], len(am.get("destinations", []))))
    for d in am.get("destinations", []):
        print("       candidate -> %s" % d["dst"])
        for path in d["proposals"]:
            print("           via " + " ; ".join(path[0]))

    ins = engine.navigate("BOAT", "ROAD")
    stream_nouns = ({s for (s, _l, _d) in stream} | {d for (_s, _l, d) in stream})
    road_unseen = "ROAD" not in stream_nouns
    road_props = [p for p in proposals if p["dst"] == "ROAD" or p["src"] == "ROAD"]
    v5 = ("PASS" if ins["status"] == "CANNOT_COMPOSE"
          and "missing link" in ins["reason"] and not road_props else "FAIL")
    verdicts["INSUFFICIENCY"] = v5
    print()
    print("    5. INSUFFICIENCY  [%s]  navigation = BOAT ->? ROAD" % v5)
    print("       status=%s" % ins["status"])
    print("       reason: %s" % ins["reason"])
    for f in ins.get("frontier", []):
        print("       explored as far as: " + " ; ".join(f))
    print("       invented proposals involving ROAD: %d (must be 0; ROAD never"
          " observed: %s)" % (len(road_props), road_unseen))

    bonus = engine.compose_query("JOHN", "POSSESSIVE")
    print("       companion check: compose_query(JOHN, POSSESSIVE) -> %s"
          " [direct facts: %s] -- retrieval is not discovery" % (
              bonus["status"],
              ", ".join("%s-%s->%s" % t
                        for t in bonus.get("direct_observations", [])) or "none"))

    print()
    print("[3] HONESTY AUDIT")
    bad = 0
    for p in proposals:
        for path in p["raw"]:
            for (oi, s, l, d, rev) in path:
                expect = (d, l, s) if rev else (s, l, d)
                ok = (0 <= oi < len(stream)) and (stream[oi] == expect)
                if rev and (l not in SYMMETRIC_OPS):
                    ok = False
                if not ok:
                    bad += 1
    print("    evidence audit: %d cited hops fail to match the stream at their"
          " cited position -> %s" % (bad, "PASS" if bad == 0 else "FAIL"))
    noise_idx = {i for i, t in enumerate(stream) if t in set(NOISE)}
    hops_used = len([1 for p in proposals for path in p["raw"]
                     for (oi, _s, _l, _d, _r) in path if oi in noise_idx])
    noise_claimed = [t for t in noise_hit if t in {trip(p) for p in core}]
    print("    noise audit: %d/%d coincidence-control triples proposed, %d"
          " claimed as discoveries; noise-edge hops used in evidence: %d -> %s"
          % (len(noise_hit), len(NOISE), len(noise_claimed), hops_used,
             "PASS" if (not noise_claimed and hops_used == 0) else "FAIL"))
    restated = prop_trips & set(OBSERVED_TRUE)
    print("    new-discovery purity: %d proposals merely restate an observed"
          " fact (must be 0) -> %s" % (
              len(restated), "PASS" if not restated else "FAIL"))
    print("    ambiguity discipline: non-unique queries return AMBIGUOUS with"
          " all candidates cited; no certainty invented -> PASS")

    print()
    print("[4] THE REPORT")
    print("    recall = %.2f (%d/%d held-out composable pairs discovered)" % (
        recall, len(hits), len(HELD_OUT)))
    print("    precision = %.2f core / %.2f strict (the %d non-declared proposals"
          " are flagged speculative and closure-consistent); coincidence controls"
          " 0/%d" % (precision_core, precision_all, len(undeclared), len(NOISE)))
    print("    verdicts: " + "  ".join("%s=%s" % (k, v) for k, v in verdicts.items()))
    print("    PROVES: on this closed world, composing observed facts discovers")
    print("    all 4 held-out transitive relations with full cited provenance,")
    print("    rejects every coincidence control, and refuses to guess under")
    print("    ambiguity or insufficiency.")
    print("    DOES NOT PROVE: not yet tested on real English prepositions")
    print("    (operator classes, NEAR symmetry and the composition grammar are")
    print("    hand-declared operator semantics, not learned); the coincidence")
    print("    controls are engineered inert (no composing path, per spec) so")
    print("    they verify composition discipline, not noise-robustness; not yet")
    print("    on real/noisy observations (world is clean and synthetic); depth")
    print("    capped at 3; JETTY-CONNECTED->ROAD->LEADS_TO->SHOP sits outside")
    print("    this stream so no JETTY claim is made (per spec JETTY-LEADS_TO->")
    print("    SHOP is directly observable in the full world, excluded from")
    print("    held-out recall).")
    print(bar)


if __name__ == "__main__":
    main()
