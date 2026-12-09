"""MORTAR body emergence - BINDING PROPOSALS from recurring interaction.

Two free organs INTERACT when ledger-quality evidence shows temporal coupling:
A's features move when B's features move, within a window, measured across
MULTIPLE episodes. A proposal = {organs, coupling_strength, episodes}. A
proposal is not a body - confirmation is downstream (bodies.py via the
do-operator control in the experiment).

THE LAW (the review's spec, verbatim discipline): correlation alone NEVER
binds. The observational coupling is necessary, never sufficient - the
do-operator common-cause control (intervention.py machinery) is what separates
a bound pair from a pair driven by a hidden third factor. This module carries
the observational half and the INTERVENTION measurement; the experiment
(body_discovery.py) supplies the interventional world.

THE M13 LAW (rule_discovery.py): a binding survives only if it holds across
EVERY observed episode. Any single-episode fit is noise, not a body - so
proposals are made only from RECURRING coupling (>= MIN_PROPOSE_EPISODES
coupled episodes), and confirmation requires EVERY episode to clear the
confirm floor. An episode that fails the confirm floor fails the binding, and
the failing episodes are named in the verdict.

MEASUREMENT DISCIPLINE:
- organ activity is estimated from the stream alone: z-score each feature
  (stats frozen from the discovery window), organ level = mean z of its
  present features. No labels, no truth.
- coupling = Pearson r over the episode's CO-OBSERVED ticks (ticks where both
  organs emitted). Episodes with too few co-observations are marked
  insufficient and can neither propose nor confirm - honest gaps.
- INTERVENTION entries are typed (intervention.py) and live in their own
  structure: they are never merged into observational history, and the
  observational measurements are never touched by them.

Run: python organ_binding.py   (self-check: proposals, M13 refusal,
                                interventional verdicts - exit 0)
"""
import math

# -- canon constants ---------------------------------------------------------
BINDING_DOMAIN = "air.binding"
MODEL_VERSION = "organ-binding-v0"

COUPLE_EPISODE_MIN = 0.55   # an episode counts as "coupled" at r >= this
COUPLE_MEAN_MIN = 0.45      # a proposal needs mean coupling above this
MIN_PROPOSE_EPISODES = 2    # recurring interaction, never a single episode
MIN_CO_TICKS = 12           # co-observation floor per episode
CONFIRM_MIN = 0.50          # M13: EVERY episode must clear this to confirm
DO_BOUND_MIN = 0.50         # do-effect at/above this => bound; below => the
                            # pair is common-cause and the binding is refused


def pearson(xs, ys):
    n = len(xs)
    if n != len(ys) or n < 2:
        raise ValueError("pearson needs >= 2 paired values")
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sx = math.sqrt(sum((a - mx) ** 2 for a in xs))
    sy = math.sqrt(sum((b - my) ** 2 for b in ys))
    if sx <= 0.0 or sy <= 0.0:
        return 0.0
    return sxy / (sx * sy)


# ---------------------------------------------------------------------------
def feature_stats(stream):
    """Per-feature mean/std frozen from a window (the transform the engine
    reuses everywhere - fitted once, never refitted on later data)."""
    vals = {}
    for tick in stream:
        for ev in tick["events"]:
            vals.setdefault(ev["feature"], []).append(ev["value"])
    stats = {}
    for f, vs in vals.items():
        m = sum(vs) / len(vs)
        var = sum((v - m) ** 2 for v in vs) / len(vs)
        stats[f] = (m, math.sqrt(var) if var > 0 else 1.0)
    return stats


def organ_levels(organ, stream, stats):
    """Organ activity per tick, from observations only: mean z of the
    organ's present features. Missing ticks are simply absent. Features
    never seen in the stats window contribute nothing (no invention)."""
    feats = set(organ.features)
    levels = {}
    for i, tick in enumerate(stream):
        zs = []
        for ev in tick["events"]:
            f = ev["feature"]
            if f in feats and f in stats:
                m, s = stats[f]
                zs.append((ev["value"] - m) / s)
        if zs:
            levels[i] = sum(zs) / len(zs)
    return levels


def episode_coupling(levels_a, levels_b, stream):
    """Per-episode coupling: {episode: {"r": r, "n": co_ticks}} over
    co-observed ticks. Episodes below MIN_CO_TICKS are insufficient."""
    by_ep = {}
    for i, tick in enumerate(stream):
        if i in levels_a and i in levels_b:
            by_ep.setdefault(tick["episode"], ([], []))
            by_ep[tick["episode"]][0].append(levels_a[i])
            by_ep[tick["episode"]][1].append(levels_b[i])
    out = {}
    for ep in sorted(by_ep):
        xs, ys = by_ep[ep]
        if len(xs) < MIN_CO_TICKS:
            out[ep] = {"r": None, "n": len(xs), "insufficient": True}
        else:
            out[ep] = {"r": pearson(xs, ys), "n": len(xs),
                       "insufficient": False}
    return out


# ---------------------------------------------------------------------------
class BindingProposal:
    """A proposal, never a body: {organs, coupling_strength, episodes}.

    coupling_strength is the WEAKEST episode's coupling - the honest
    aggregate. per_episode carries every measured episode, including the
    failures (a proposal shows its own worst evidence).
    """

    def __init__(self, organ_a, organ_b, per_episode):
        self.organ_a = organ_a
        self.organ_b = organ_b
        self.per_episode = per_episode          # {episode: {"r","n","insufficient"}}
        rs = [v["r"] for v in per_episode.values() if not v["insufficient"]]
        self.coupling_strength = min(rs) if rs else 0.0
        self.mean_coupling = (sum(rs) / len(rs)) if rs else 0.0
        coupled = sorted(ep for ep, v in per_episode.items()
                         if not v["insufficient"]
                         and v["r"] >= COUPLE_EPISODE_MIN)
        self.episodes = coupled                 # the recurring interaction
        self.status = "proposed"
        self.evidence = []

    @property
    def organs(self):
        return [self.organ_a, self.organ_b]

    @property
    def pair_key(self):
        return tuple(sorted([self.organ_a, self.organ_b]))

    def ref(self):
        return "proposal[%s+%s]" % tuple(self.pair_key)

    def m13_verdict(self, confirm_min=CONFIRM_MIN):
        """THE M13 LAW: every observed episode must clear the confirm floor.
        Returns (ok, failing_episodes, reason)."""
        failing = []
        for ep in sorted(self.per_episode):
            v = self.per_episode[ep]
            if v["insufficient"] or v["r"] < confirm_min:
                failing.append(ep)
        if failing:
            return False, failing, (
                "m13: coupling failed in episode(s) %s - a binding must hold "
                "in EVERY observed episode; any single-episode fit is noise"
                % failing)
        return True, [], "m13: coupling held in every observed episode"

    def to_dict(self):
        return {"ref": self.ref(), "organs": self.organs,
                "pair_key": list(self.pair_key),
                "coupling_strength": round(self.coupling_strength, 6),
                "mean_coupling": round(self.mean_coupling, 6),
                "episodes": list(self.episodes),
                "per_episode": {str(k): {"r": (None if v["r"] is None
                                                   else round(v["r"], 6)),
                                         "n": v["n"],
                                         "insufficient": v["insufficient"]}
                                for k, v in sorted(self.per_episode.items(),
                                                   key=lambda z: str(z[0]))},
                "status": self.status}


# ---------------------------------------------------------------------------
def propose(organs, stream, stats=None):
    """Generate binding proposals from recurring co-movement across episodes.

    Reads only the stream and organ signatures. A pair proposes when it shows
    coupling in >= MIN_PROPOSE_EPISODES episodes AND mean coupling above
    COUPLE_MEAN_MIN. Single-episode spikes are counted and rejected here.
    """
    if stats is None:
        stats = feature_stats(stream)
    levels = {o.organ_id: organ_levels(o, stream, stats) for o in organs}
    proposals, spikes = [], 0
    for i in range(len(organs)):
        for j in range(i + 1, len(organs)):
            a, b = organs[i], organs[j]
            per_ep = episode_coupling(levels[a.organ_id], levels[b.organ_id],
                                      stream)
            valid = [v for v in per_ep.values() if not v["insufficient"]]
            strong_eps = sum(1 for v in valid if v["r"] >= COUPLE_EPISODE_MIN)
            mean_r = (sum(v["r"] for v in valid) / len(valid)) if valid else 0.0
            if strong_eps >= MIN_PROPOSE_EPISODES and mean_r >= COUPLE_MEAN_MIN:
                p = BindingProposal(a.organ_id, b.organ_id, per_ep)
                p.mean_coupling = mean_r
                p.evidence.append(
                    "coupled episodes %s (floor %.2f)" % (p.episodes,
                                                          COUPLE_EPISODE_MIN))
                p.evidence.append("mean r %.3f, weakest episode r %.3f"
                                  % (mean_r, p.coupling_strength))
                proposals.append(p)
            elif strong_eps == 1:
                spikes += 1    # a single-episode alignment: noise, not a body
    proposals.sort(key=lambda p: p.pair_key)
    return proposals, spikes


# ---------------------------------------------------------------------------
def interventional_check(proposal, directions, obs_mean_coupling=None,
                         do_bound_min=DO_BOUND_MIN):
    """The do-operator measurement (intervention.py machinery, typed entry).

    directions: list of (do_organ, target_organ, {episode: {"do": levels,
                "target": levels}}) - the do-worlds the experiment ran.
    For each direction the POOLED correlation between the forced schedule and
    the target's observed movement is the effect (pooled over every
    co-observed tick across the do-episodes: the latent drivers are
    autocorrelated, so a single episode is a handful of effective samples and
    per-episode correlations swing wide - pooling is the honest estimator,
    per-episode values are kept for transparency). The pair's effect is the
    BEST direction: a bound pair propagates from its leader; a common-cause
    pair propagates from neither.

    Returns a typed INTERVENTION entry. Verdict "bound" only at/above
    DO_BOUND_MIN; otherwise the pair is common-cause and the binding is
    refused. Observational coupling is carried alongside so the lie is
    visible: a decoy lifts observationally and collapses interventionally.
    """
    if not directions:
        raise ValueError("interventional_check needs at least one do-world")
    per_dir = {}
    for do_organ, target_organ, episodes in directions:
        if not episodes:
            raise ValueError("direction %s->%s has no do-episodes"
                             % (do_organ, target_organ))
        per_ep, all_d, all_t = {}, [], []
        for ep in sorted(episodes):
            d, t = episodes[ep]["do"], episodes[ep]["target"]
            common = sorted(set(d) & set(t))
            if len(common) < MIN_CO_TICKS:
                per_ep[ep] = {"r": None, "n": len(common),
                              "insufficient": True}
            else:
                per_ep[ep] = {"r": pearson([d[i] for i in common],
                                           [t[i] for i in common]),
                              "n": len(common), "insufficient": False}
            all_d.extend(d[i] for i in common)
            all_t.extend(t[i] for i in common)
        if len(all_d) >= MIN_CO_TICKS:
            pooled = pearson(all_d, all_t)
        else:
            pooled, per_ep["_pooled"] = 0.0, {"r": None, "n": len(all_d),
                                              "insufficient": True}
        per_dir["%s -> %s" % (do_organ, target_organ)] = {
            "per_episode": per_ep, "n_pooled": len(all_d),
            "pooled_effect": pooled}
    effect = max(d["pooled_effect"] for d in per_dir.values())
    entry = {"type": "INTERVENTION",
             "proposal": proposal.ref(),
             "organs": list(proposal.pair_key),
             "directions": per_dir,
             "effect": round(effect, 6),
             "obs_coupling": (round(proposal.mean_coupling, 6)
                              if obs_mean_coupling is None
                              else round(obs_mean_coupling, 6)),
             "threshold": do_bound_min,
             "verdict": "bound" if effect >= do_bound_min else "common_cause"}
    if entry["verdict"] == "common_cause":
        entry["reason"] = (
            "forcing either organ moves the other at only %.3f pooled "
            "(floor %.2f): the pair is common-cause, not bound - binding "
            "REFUSED" % (effect, do_bound_min))
    else:
        entry["reason"] = (
            "forcing an organ moves the other at %.3f pooled (floor %.2f): "
            "the coupling survives intervention - the binding is real"
            % (effect, do_bound_min))
    return entry


# ---------------------------------------------------------------------------
def main():
    checks = []

    def check(label, cond, detail=""):
        checks.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", label,
                               (" - " + detail) if detail else ""))

    print("=== MORTAR organ_binding - interaction-driven proposals (self-check) ===")

    # Deterministic streams: organ OA (features x,y) and OB (p,q) co-move in
    # every episode; OC (m,n) moves independently; OD (u,v) co-moves with OA
    # in ONE episode only (the single-episode trap).
    from organ_pool import Organ

    def mk_stream():
        stream = []
        for ep in range(3):
            for t in range(30):
                base = 2.0 * math.sin(t / 5.0 + ep)   # the shared driver
                other = 2.0 * math.sin(t / 4.0 + ep + 2)   # independent
                events = []
                if t % 2 == 0:
                    events += [{"feature": "x", "value": base},
                               {"feature": "y", "value": base * 0.9},
                               {"feature": "p", "value": base},
                               {"feature": "q", "value": base * 0.9},
                               {"feature": "m", "value": other},
                               {"feature": "n", "value": other * 0.9}]
                if ep == 1:
                    events += [{"feature": "u", "value": base},
                               {"feature": "v", "value": base * 0.9}]
                else:                          # independent everywhere else
                    events += [{"feature": "u", "value": other},
                               {"feature": "v", "value": other * 0.9}]
                stream.append({"episode": ep, "events": events})
        return stream

    stream = mk_stream()
    stats = feature_stats(stream)
    oa = Organ(("x", "y"), 1.0, "w", 45)
    ob = Organ(("p", "q"), 1.0, "w", 45)
    oc = Organ(("m", "n"), 1.0, "w", 45)
    od = Organ(("u", "v"), 1.0, "w", 45)

    proposals, spikes = propose([oa, ob, oc, od], stream, stats)
    keys = [p.pair_key for p in proposals]
    check("coupled pair proposes", tuple(sorted([oa.organ_id, ob.organ_id]))
          in keys, str(keys))
    check("independent organ proposes to nobody",
          all(oc.organ_id not in k for k in keys))
    check("single-episode alignment rejected, counted as a spike",
          tuple(sorted([oa.organ_id, od.organ_id])) not in keys and spikes >= 1,
          "spikes=%d" % spikes)

    p_ab = next(p for p in proposals if set(p.pair_key)
                == {oa.organ_id, ob.organ_id})
    ok, failing, reason = p_ab.m13_verdict()
    check("M13 passes a binding that holds in every episode",
          ok and not failing, reason)
    check("proposal carries its evidence and its weakest episode",
          p_ab.evidence and p_ab.coupling_strength >= CONFIRM_MIN,
          "strength=%.3f" % p_ab.coupling_strength)

    # an episodic proposal must FAIL the M13 law with the failing episodes
    # named: co-moves in episode 1 only.
    p_od = BindingProposal(oa.organ_id, od.organ_id,
                           episode_coupling(
                               organ_levels(oa, stream, stats),
                               organ_levels(od, stream, stats), stream))
    ok2, failing2, reason2 = p_od.m13_verdict()
    check("M13 refuses a partial fit and names the failing episodes",
          not ok2 and len(failing2) >= 2, reason2)

    # interventional verdicts on synthetic do-worlds (no world machinery here:
    # the measurements only)
    import random
    walk_rng = random.Random(7)
    forced = {i: math.sin(i / 3.0) for i in range(30)}
    follows = {i: 0.8 * forced[i] for i in range(30)}     # real coupling
    prev = 0.0
    drifts = {}                                           # unaffected walk
    for i in range(30):
        prev = 0.7 * prev + walk_rng.gauss(0, 1)
        drifts[i] = prev
    e_bound = interventional_check(
        p_ab, [(oa.organ_id, ob.organ_id, {0: {"do": forced, "target": follows}})],
        obs_mean_coupling=p_ab.mean_coupling)
    e_decoy = interventional_check(
        p_ab, [(oa.organ_id, ob.organ_id, {0: {"do": forced, "target": drifts}})],
        obs_mean_coupling=p_ab.mean_coupling)
    check("do-effect high when the target follows the forced schedule",
          e_bound["verdict"] == "bound" and e_bound["effect"] > 0.9,
          "effect=%.3f" % e_bound["effect"])
    check("do-effect ~0 when the target ignores the forced schedule",
          e_decoy["verdict"] == "common_cause"
          and abs(e_decoy["effect"]) < 0.15,
          "effect=%.3f" % e_decoy["effect"])
    check("INTERVENTION entries are typed and carry the observational "
          "coupling alongside",
          e_bound["type"] == "INTERVENTION"
          and e_bound["obs_coupling"] > 0.9 and e_decoy["obs_coupling"] > 0.9,
          "obs coupling %.3f (both entries - the lie is visible)"
          % e_bound["obs_coupling"])
    check("typed entries never claim a verdict the threshold does not support",
          (e_bound["effect"] >= DO_BOUND_MIN)
          == (e_bound["verdict"] == "bound")
          and (e_decoy["effect"] < DO_BOUND_MIN)
          == (e_decoy["verdict"] == "common_cause"))

    print("\n%s (%d/%d)" % ("ALL CHECKS PASS" if all(checks) else
                            "FAILURES PRESENT", sum(checks), len(checks)))
    raise SystemExit(0 if all(checks) else 1)


if __name__ == "__main__":
    main()
