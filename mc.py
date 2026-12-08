"""MORTAR Monte Carlo projector — M8 v0. The Ledger dreams.

The world graph's edges carry validity conditions Mortar cannot verify.
This tier SAMPLES them: each condition gets a probability (evidence-boosted
when the question anchors the edge, honest PRIOR otherwise), the causal
graph is walked N times, and every walk is a counterfactual ledger. The
outcome reports as a distribution with its failure attribution — which
condition killed which worlds.

LAW: simulated worlds are labeled SIMULATED and never blend with the
observed ledger (observation != projection).

Run:  python mc.py                       # the solar-appliance projection
      python mc.py "question" [n]        # project any question
"""
import random
from collections import Counter

import mortar
from relationships import WorldGraph, wall_evidence, nodes_of, _n

EVIDENCE_P = 0.85   # condition anchored by the question's own nouns
PRIOR_P = 0.50      # unanchored condition — honest prior, labeled
SEED = 42

# Neurion-earned strengths, when the time domain has learned them. Lazy
# singleton; unlearned pairs fall through to the hand-prior logic, labeled
# honestly. The projector never invents learning that hasn't happened.
_NEURION = None


def get_neurion():
    global _NEURION
    if _NEURION is None:
        from neurion import Neurion
        _NEURION = Neurion()
    return _NEURION


# ---------------------------------------------------------------------------
class Projection:
    def __init__(self, question, graph, n=10000, seed=SEED):
        self.question, self.graph, self.n = question, graph, n
        self.rng = random.Random(seed)
        ex = graph.explain(question)
        self.ex = ex
        self.paths = [p for p in ([ex["path"]] if ex["path"] else [])
                      + ([ex["runner_up"]] if ex.get("runner_up") else [])]
        self.note = ex.get("note", "")

    def _p_of(self, edge, nouns):
        """Neurion-earned first, then evidence-anchored, then honest PRIOR."""
        neu = get_neurion()
        src, dst = edge.src
        st = neu.strength(src, dst)
        if neu.occ.get(src, 0) >= 3 and st > 0:
            return (st, "neurion-earned")
        vocab = self.graph._words(edge.src) | self.graph._words(edge.dst)
        hits = sum(1 for w in nouns
                   if any(w.rstrip("s") == x.rstrip("s") for x in vocab))
        return (EVIDENCE_P, "evidence-anchored") if hits else (PRIOR_P, "PRIOR")

    def run(self):
        nouns = self.ex.get("nouns", [])
        if not self.paths:
            return {"verdict": "silence", "note": self.note, "n": 0,
                    "p_outcome": 0.0, "trials": []}
        trials = []
        cond_fail = Counter()
        for t in range(self.n):
            fired, first_fail = False, None
            for pi, path in enumerate(self.paths):
                all_hold = True
                for e in path:
                    p, kind = self._p_of(e, nouns)
                    if self.rng.random() >= p:
                        all_hold = False
                        first_fail = (pi, repr(e), p, kind)
                        cond_fail[(repr(e), kind)] += 1
                        break
                if all_hold:
                    fired = True
                    break
            trials.append({"fired": fired, "first_fail": first_fail})
        fired_n = sum(1 for t in trials if t["fired"])
        return {
            "verdict": "simulated", "n": self.n,
            "p_outcome": fired_n / self.n,
            "fired": fired_n, "trials": trials,
            "cond_fail": cond_fail,
            "paths": self.paths,
            "nouns": nouns,
        }

    # -- report --------------------------------------------------------------
    def report(self, fleet):
        r = self.run()
        print(f"[SIMULATED] {self.n} counterfactual ledgers | seed {SEED} "
              f"| observed history untouched")
        if r["verdict"] == "silence":
            print(f"[silence] {r['note']}")
            return r
        print(f"\nquestion: {self.question}")
        print(f"outcome fired in {r['fired']}/{r['n']} simulated worlds "
              f"-> P = {r['p_outcome']:.1%}")
        for pi, path in enumerate(r["paths"]):
            chain = _n(path[0].src) + "".join(
                f" -{e.rel}-> {_n(e.dst)}" for e in path)
            print(f"  path{pi}: {chain}")
        if r["cond_fail"]:
            print("\nfailure attribution (condition that killed the world, "
                  "with its probability class):")
            for (edge, kind), c in r["cond_fail"].most_common(5):
                print(f"  {c:>6}x  [{kind}] {edge}")
        print("\nevidence per traversed box (from the walls, not simulated):")
        for path in r["paths"][:1]:
            for nd in nodes_of(path):
                print(f"  [{_n(nd)}] {_strip(wall_evidence(fleet, nd))[:100]}")
        print("\n[SIMULATED] these are counterfactual worlds, not observations. "
              "Priors: evidence-anchored 0.85, unanchored 0.50.")
        return r


def _strip(reply):
    import re
    return re.sub(r"^\[[^\]]*\]\s*", "", reply)


# ---------------------------------------------------------------------------
def main():
    fleet = mortar.Fleet()
    g = WorldGraph()

    print("=== MORTAR Monte Carlo projector — M8 v0 ===\n")
    q1 = ("why does my solar battery stop charging when I connect "
          "another appliance?")
    Projection(q1, g, n=10000).report(fleet)

    print("\n--- sensitivity: raise all priors to 0.90 ---")
    global PRIOR_P
    old = PRIOR_P
    PRIOR_P = 0.90
    Projection(q1, g, n=10000, seed=SEED + 1).report(fleet)
    PRIOR_P = old

    print("\n--- control: a question the graph cannot reach ---")
    Projection("why is the moon cheese?", g, n=2000).report(fleet)


if __name__ == "__main__":
    main()
