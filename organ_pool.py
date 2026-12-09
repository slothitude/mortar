"""MORTAR body emergence - FREE ORGANS (the Air layer of the bottom-up law).

World -> Observations -> Organs -> Bodies -> Language (WORLD_MODEL.md). The
existing organ tier (organs.py) attaches compartments to nodes that ALREADY
exist ("battery.charging"); nothing so far exists as a FREE organ. This module
is the missing layer: an organ discovered straight out of an UNLABELED
observation stream, bound to no node, attached to nothing - existing in Air.

An organ = a cluster of features that CO-OCCUR across observations above a
cohesion threshold. Its identity is its EVIDENCE SIGNATURE - the feature set
plus the stream window it was discovered in - never a node id, never a label,
never a position in someone else's ontology. Two runs over the same window
produce the same signature, so organs are reproducible without a registry.

Observation schema (the stream every module in this tier speaks):
    stream = [tick, ...]                     ticks in order
    tick   = {"episode": int, "events": [event, ...]}
    event  = {"feature": str, "value": float}

"episode" is a recording-session boundary - sensor-side metadata the observer
legitimately has. No organ id, no body id, no label of any kind is in the
stream. The engine is told nothing about how many organs exist.

LAWS (inherited from the house disciplines):
- honest insufficiency is FIRST-CLASS (organs.py): a feature group whose
  co-occurrence is below the cohesion threshold is REFUSED, with its measured
  cohesion in the refusal - never promoted, never invented.
- discovery is DETERMINISTIC: no RNG anywhere in this module.
- cohesion is MEASURED, not assumed: mean pairwise Jaccard of presence across
  the window's ticks; complete-linkage agglomeration means a cluster is only
  formed when EVERY internal pair clears the threshold (internal cohesion is
  structural, not an average that hides a weak pair).
- every organ carries its evidence (the evidence-signature law).

Run: python organ_pool.py   (self-check: discovery, honest refusal, the
                             evidence-signature law - exit 0)
"""
import json
import os
from pathlib import Path

# -- canon constants ---------------------------------------------------------
ORGANS_DOMAIN = "air"          # ledger signal domain for free organs
MODEL_VERSION = "organ-pool-v0"

COHESION_MIN = 0.60            # mean pairwise Jaccard floor for an organ
MIN_FEATURES = 2               # a lone feature is not an organ
MIN_SUPPORT = 8                # ticks an organ must be observed in
REFUSE_GROUP_MIN = 0.40        # refused candidates are grouped for the report
                               # (deliberately looser than COHESION_MIN: these
                               # are REFUSALS, being shown their own numbers)


def _jaccard(a, b):
    inter = len(a & b)
    union = len(a | b)
    return (inter / union) if union else 0.0


# ---------------------------------------------------------------------------
class Organ:
    """A FREE organ: exists in Air, identified only by its evidence signature.

    organ_id   derived from the signature: "org[f1+f2+f3]@<window>"
    features   sorted tuple of feature names (the co-occurring set)
    cohesion   measured mean pairwise Jaccard of presence, in [0,1]
    window     the stream window it was discovered in
    support    number of ticks in the window the organ was observed in
    evidence   ordered evidence refs (the evidence-signature law)
    """

    def __init__(self, features, cohesion, window, support, evidence=None):
        self.features = tuple(sorted(features))
        if len(self.features) < MIN_FEATURES:
            raise ValueError("an organ needs at least %d features" % MIN_FEATURES)
        self.cohesion = float(cohesion)
        self.window = window
        self.support = int(support)
        self.evidence = list(evidence or [])

    @property
    def organ_id(self):
        """The evidence signature IS the identity - no node id anywhere."""
        return "org[%s]@%s" % ("+".join(self.features), self.window)

    def add_evidence(self, ref):
        if not isinstance(ref, str) or not ref.strip():
            raise ValueError("evidence refs must be non-empty strings")
        self.evidence.append(ref)

    def to_dict(self):
        return {"organ_id": self.organ_id, "features": list(self.features),
                "cohesion": round(self.cohesion, 6), "window": self.window,
                "support": self.support, "evidence": list(self.evidence),
                "model_version": MODEL_VERSION}

    @classmethod
    def from_dict(cls, d):
        return cls(d["features"], d["cohesion"], d["window"], d["support"],
                   evidence=d.get("evidence", []))


# ---------------------------------------------------------------------------
class DiscoveryReport:
    """What the pool honestly found - and what it refused, with numbers."""

    def __init__(self, window, organs, refused, unstructured, n_ticks):
        self.window = window
        self.organs = list(organs)             # [Organ]
        self.refused = list(refused)           # [{features, cohesion, reason}]
        self.unstructured = list(unstructured)  # features with no partner
        self.n_ticks = int(n_ticks)

    @property
    def organ_ids(self):
        return [o.organ_id for o in self.organs]

    def summary(self):
        return {"window": self.window, "ticks": self.n_ticks,
                "organs_discovered": len(self.organs),
                "candidates_refused": len(self.refused),
                "features_without_structure": len(self.unstructured)}

    def to_dict(self):
        return {"window": self.window, "n_ticks": self.n_ticks,
                "organs": [o.to_dict() for o in self.organs],
                "refused": [dict(r) for r in self.refused],
                "unstructured": list(self.unstructured)}


# ---------------------------------------------------------------------------
class OrganPool:
    """Discovers FREE organs from unlabeled observation streams.

    Complete-linkage agglomeration over feature co-occurrence: two feature
    groups merge only when EVERY cross pair's Jaccard clears COHESION_MIN, so
    a retained organ's internal cohesion is structural. Everything that fails
    the canon is refused with its measured cohesion attached.
    """

    def discover(self, stream, window):
        presence = {}
        for i, tick in enumerate(stream):
            for ev in tick["events"]:
                presence.setdefault(ev["feature"], set()).add(i)
        features = sorted(presence)
        n_ticks = len(stream)

        jac = {}
        for i, f in enumerate(features):
            for g in features[i + 1:]:
                jac[(f, g)] = _jaccard(presence[f], presence[g])

        def pair(f, g):
            return jac[(f, g)] if f < g else jac[(g, f)]

        # -- complete-linkage agglomeration (deterministic: highest link wins,
        #    first-found kept on ties, clusters kept sorted) -------------------
        clusters = [(f,) for f in features]
        while True:
            best = None
            for i in range(len(clusters)):
                for j in range(i + 1, len(clusters)):
                    m = min(pair(f, g)
                            for f in clusters[i] for g in clusters[j])
                    if m >= COHESION_MIN and (best is None or m > best[0]):
                        best = (m, i, j)
            if best is None:
                break
            _, i, j = best
            merged = tuple(sorted(clusters[i] + clusters[j]))
            clusters = [c for k, c in enumerate(clusters) if k not in (i, j)]
            clusters.append(merged)
            clusters.sort()

        # -- canon: clusters become organs, everything else is refused --------
        organs, singles = [], []
        for cl in clusters:
            if len(cl) < MIN_FEATURES:
                singles.append(cl[0])
                continue
            cohesion = sum(pair(f, g) for i, f in enumerate(cl)
                           for g in cl[i + 1:]) / (len(cl) * (len(cl) - 1) / 2)
            support = len(set().union(*(presence[f] for f in cl)))
            if support < MIN_SUPPORT:
                singles.extend(cl)   # falls through to the refusal report
                continue
            organ = Organ(cl, cohesion, window, support)
            organ.add_evidence("window %s: %d ticks" % (window, n_ticks))
            organ.add_evidence("support %d ticks" % support)
            organ.add_evidence(
                "cohesion %.3f (mean pairwise Jaccard, floor %.2f)"
                % (cohesion, COHESION_MIN))
            organs.append(organ)

        # refused candidates: singletons that DID have some structure, grouped
        # loosely so the refusal shows the group its own measured cohesion.
        refused, lone = [], []
        grouped = {}
        for f in singles:
            partners = [g for g in singles
                        if g != f and pair(f, g) >= REFUSE_GROUP_MIN]
            if partners:
                grouped[f] = set([f] + partners)
        seen = set()
        for f in sorted(grouped):
            if f in seen:
                continue
            comp, stack = set(), [f]
            while stack:                      # single-linkage components
                x = stack.pop()
                if x in comp:
                    continue
                comp.add(x)
                stack.extend(grouped[x] - comp)
            seen |= comp
            cl = sorted(comp)
            cohesion = sum(pair(a, b) for i, a in enumerate(cl)
                           for b in cl[i + 1:]) / (len(cl) * (len(cl) - 1) / 2)
            refused.append({"features": cl, "cohesion": round(cohesion, 6),
                            "reason": "cohesion %.3f < %.2f floor - refused,"
                                      " kept unbound in the pool"
                                      % (cohesion, COHESION_MIN)})
        for f in sorted(singles):
            if f not in seen and f not in grouped:
                lone.append(f)

        rep = DiscoveryReport(window, organs, refused, lone, n_ticks)
        rep.presence = presence               # engine-side, for downstream use
        rep.pair_jaccard = pair
        return rep


# ---------------------------------------------------------------------------
def main():
    """Self-check: discovery, honest refusal, evidence-signature identity."""
    checks = []

    def check(label, cond, detail=""):
        checks.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", label,
                               (" - " + detail) if detail else ""))

    print("=== MORTAR organ_pool - free organs in Air (self-check) ===")

    # A tiny deterministic stream: {a,b,c} co-fire, {d,e} co-fire weakly,
    # f is noise. 40 ticks; the weak pair sits below the cohesion floor.
    stream = []
    for t in range(40):
        events = []
        if t % 2 == 0:
            events += [{"feature": "a", "value": 1.0},
                       {"feature": "b", "value": 1.0},
                       {"feature": "c", "value": 1.0}]
        if t % 5 == 0:
            events.append({"feature": "d", "value": 1.0})
        if t % 5 in (0, 2):     # overlaps d but co-fires only half the time
            events.append({"feature": "e", "value": 1.0})
        if t % 7 == 3:
            events.append({"feature": "f", "value": 1.0})
        stream.append({"episode": t // 10, "events": events})

    pool = OrganPool()
    rep = pool.discover(stream, "selfcheck")
    check("one organ discovered from co-occurring features",
          len(rep.organs) == 1
          and set(rep.organs[0].features) == {"a", "b", "c"},
          str(rep.organ_ids))
    check("cohesion measured, not assumed",
          rep.organs and abs(rep.organs[0].cohesion - 1.0) < 1e-9,
          "cohesion=%.3f" % (rep.organs[0].cohesion if rep.organs else -1))
    check("weak pair refused, never promoted, refusal carries its cohesion",
          len(rep.refused) == 1
          and set(rep.refused[0]["features"]) == {"d", "e"}
          and rep.refused[0]["cohesion"] < COHESION_MIN,
          str(rep.refused))
    check("noise feature reported as structureless",
          rep.unstructured == ["f"], str(rep.unstructured))
    check("honest summary counts", rep.summary()["organs_discovered"] == 1
          and rep.summary()["candidates_refused"] == 1)

    org = rep.organs[0]
    check("organ id is the evidence signature (features + window, no node id)",
          org.organ_id == "org[a+b+c]@selfcheck"
          and "node" not in org.organ_id)
    org2 = Organ.from_dict(json.loads(json.dumps(org.to_dict())))
    check("JSON round-trip keeps the signature",
          org2.to_dict() == org.to_dict())

    # determinism: same window, same organs, byte-identical report
    rep2 = pool.discover(stream, "selfcheck")
    check("deterministic: identical re-discovery",
          rep2.to_dict() == rep.to_dict())

    # a window matters: the same features in a window where they never
    # co-occur must NOT produce the same organ (signature includes window)
    stream_b = [{"episode": 0, "events": [{"feature": "a", "value": 1.0}]},
                {"episode": 0, "events": [{"feature": "b", "value": 1.0}]}]
    rep3 = pool.discover(stream_b, "other")
    check("window is part of the signature: no co-occurrence, no organ",
          not rep3.organs)

    print("\n%s (%d/%d)" % ("ALL CHECKS PASS" if all(checks) else
                            "FAILURES PRESENT", sum(checks), len(checks)))
    raise SystemExit(0 if all(checks) else 1)


if __name__ == "__main__":
    main()
