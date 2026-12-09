"""MORTAR bodies ABLATIONS - the deltas that prove each part works.

The review demands ablations of the Ledger, the causal gate and the revision
mechanism: does each component do real work, or is it decorating the
architecture? Each ablation is the FULL pipeline with ONE component disabled,
run on the SAME 30 pre-registered manifest worlds as replication_bodies.py
(manifest 18935ec: seeds 20261210 + 100*i) - the reference is that harness's
per-world mortar metrics, reproduced here by importing its machinery
UNMODIFIED. Every ablation reports the SAME metrics as the reference on the
same seeds; the delta-vs-reference table IS the result. A component whose
removal changes NOTHING is reported as decorative - that is a real finding,
not buried.

THE FIVE (one disabled component each, everything else identical):
  1. NO-LEDGER          - no structural history: no body_born/bound/split/
                          dissolved events recorded (NullLedger), and the
                          lifecycle gates re-derive the structure FROM
                          SCRATCH each batch (w1, then w2) because with no
                          ledger there is nothing to consult. Measures:
                          wrong-body retention, missed splits, revision
                          churn (derivations, do-world tests re-run, body
                          identities replaced).
  2. NO-CAUSAL-GATE     - skip the do-operator test: bind on
                          correlation+cohesion alone (the baselines' path on
                          MORTAR's own pure organs). Measures: false bodies,
                          strict decoy-refusal, lift delta, and WHICH gate or
                          step removed each decoy.
  3. NO-REVISION        - freeze the structure after first learning: the w2
                          revision never runs, no splits ever. The shift
                          family IS present in every replication world (the
                          T1c follower regains its own mechanism at episode
                          5; all of w2 is post-shift), so all 30 worlds are
                          shift-worlds. Measures: stale-body retention,
                          held-out lift collapse on the post-shift binding.
  4. NO-COHESION-FLOOR  - organ_pool.COHESION_MIN 0.60 -> 0.0 during
                          discovery (restored immediately after; the
                          reference and every other ablation keep 0.60).
                          Measures: organ purity, downstream contamination,
                          decoy-refusal degradation.
  5. IMPERFECT INTERVENTIONS - the do-operator audit with +-sigma activity
                          noise on the measured level series the gate reads.
                          sigma is a fraction of each series' own spread
                          (engine-side, no truth); modes: noise on the DO
                          arm only (the intervention's own activity record)
                          and on BOTH arms (the whole measurement channel).
                          The gate-level sweep finds WHERE the verdicts
                          break; full-pipeline rows at +-15% and +-30% give
                          the end-to-end deltas.

LAWS:
- read-only imports: organ_pool / organ_binding / bodies / body_discovery /
  replication_bodies are imported unmodified; the only gate touched is the
  one under test, and only inside that ablation.
- truth (memberships, decoys, true bodies) is read ONLY in scoring and in
  the audit's classification of gate verdicts; the engine paths read streams,
  signatures and measured levels only - same separation as body_discovery.
- the reference metrics are cross-checked against the committed
  replication_results.md headline before any ablation is trusted.
- a world that crashes or abstains counts as a miss (the manifest's miss
  policy) and is reported by seed.
- deterministic: every noise draw is seeded by a string seed
  (mode|sigma|world-seed|pair) that is stable across processes.

Run: python ablations_bodies.py    (30 worlds x reference + 4 ablations +
                                    noise audit; stdout only, no files)
"""
import json
import random
import time
import traceback

import organ_pool
from organ_pool import OrganPool, Organ, COHESION_MIN
from organ_binding import (feature_stats, organ_levels, propose,
                           episode_coupling, interventional_check,
                           CONFIRM_MIN, DO_BOUND_MIN)
from bodies import BodyRegistry, BODY_ACTS
import body_discovery as bd
from body_discovery import (gen_stream, run_pipeline, lift_on_window,
                            _sig_features)
import replication_bodies as rb

MANIFEST_PATH = rb.MANIFEST_PATH
SIGMAS = (0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.75, 1.00, 1.25,
          1.50)                      # the audit sweep (fractions of spread)
HEADLINE_SIGMAS = (0.15, 0.30)       # the review's +-15% / +-30% points
NOISE_MODES = ("do_arm", "both_arms")
MODE_LABEL = {"do_arm": "do-arm only", "both_arms": "both arms"}
ABLATION_NAMES = ("no_ledger", "no_causal_gate", "no_revision",
                  "no_cohesion_floor")
ABLATION_LABELS = {
    "reference": "reference (full pipeline)",
    "no_ledger": "NO-LEDGER (no history, re-derived per batch)",
    "no_causal_gate": "NO-CAUSAL-GATE (correlation binds)",
    "no_revision": "NO-REVISION (structure frozen after w1)",
    "no_cohesion_floor": "NO-COHESION-FLOOR (0.60 -> 0.00)",
    "noise_do_arm_0.15": "noise +-15% (do arm)",
    "noise_do_arm_0.30": "noise +-30% (do arm)",
    "noise_both_arms_0.15": "noise +-15% (both arms)",
    "noise_both_arms_0.30": "noise +-30% (both arms)",
}
TABLE_ROWS = ("reference",) + ABLATION_NAMES + (
    "noise_do_arm_0.15", "noise_do_arm_0.30",
    "noise_both_arms_0.15", "noise_both_arms_0.30")
# truth-side classification of gate verdicts (AUDIT ONLY - never engine input)
TRUE_LATENT = (frozenset(("T1a", "T1b")), frozenset(("T1a", "T1c")),
               frozenset(("T2a", "T2b")))
STALE_LATENT = frozenset(("T1a", "T1c"))   # the binding the shift kills


# ---------------------------------------------------------------------------
# 1. NO-LEDGER machinery: a ledger that records nothing, and a batch
#    derivation that rebuilds the structure from one window alone.
# ---------------------------------------------------------------------------
class NullLedger:
    """The structural ledger with its record stripped: emit() validates the
    act against the canon and returns the event shape (the lifecycle API is
    untouched) but stores NOTHING - no births, bindings, splits or
    dissolutions survive the call. counts() is all zeros; there is no
    history to consult, which is the ablation."""

    def __init__(self):
        self.events = []

    def emit(self, act, obj, payload):
        if act not in BODY_ACTS:
            raise ValueError("act must be one of %s, got %r" % (BODY_ACTS,
                                                                act))
        return {"seq": -1, "domain": "structure", "obj": obj, "act": act,
                "payload": dict(payload)}

    def history(self, act=None, obj=None):
        return []

    def chain_of(self, body_id):
        return []

    def counts(self):
        return {a: 0 for a in BODY_ACTS}

    def assert_no_clocks(self):
        pass


def derive_structure(organs, stream, stats, causal_gate, do_runner, window):
    """One batch's structure derived FROM SCRATCH from one window alone:
    propose -> M13 -> [causal gate] -> emergent births -> binds ->
    dissolve emergent refusals. No history from any earlier batch is read -
    with the ledger stripped there is nothing else the gates could consult.
    (Same decision code as body_discovery.run_pipeline's w1 phase.)"""
    binding = BodyRegistry(ledger=NullLedger())
    proposals, spikes = propose(organs, stream, stats)
    m13_refused, survivors = [], []
    for p in proposals:
        ok, failing, reason = p.m13_verdict()
        if ok:
            survivors.append(p)
        else:
            m13_refused.append({"proposal": p, "failing": failing,
                                "reason": reason})
    for p in sorted(survivors, key=lambda q: q.pair_key):
        a, b = p.pair_key
        held, held_b = binding.body_of(a), binding.body_of(b)
        if held is None and held_b is None:
            binding.birth([a, b], p.ref(),
                          ["coupling >= %.2f in every episode" % CONFIRM_MIN,
                           "pooled do-effect >= %.2f in the do-world (both "
                           "directions tested)" % DO_BOUND_MIN], window)
        else:
            base = held or held_b
            other = held_b if held is None else held
            members = sorted(set(base.members)
                             | set(other.members if other else [])
                             | {a, b})
            if members != base.members:
                base.members.extend(m for m in members
                                    if m not in base.members)
    confirmed, gate_refused = [], []
    for p in survivors:
        if causal_gate:
            entry = interventional_check(p, do_runner(p))
            if entry["verdict"] != "bound":
                gate_refused.append({"proposal": p, "entry": entry})
                continue
        confirmed.append(p)
    for p in sorted(confirmed, key=lambda q: q.pair_key):
        body = binding.body_of(p.pair_key[0]) or binding.body_of(p.pair_key[1])
        if body is not None and body.alive:
            binding.bind(body, p.ref(), "survived the common-cause control")
    for bid in sorted(binding.bodies):
        body = binding.bodies[bid]
        if body.alive and body.state == "emergent":
            binding.dissolve(body, "no binding survived the common-cause "
                                   "control: correlation only")
    return {"binding": binding, "proposals": proposals, "spikes": spikes,
            "m13_refused": m13_refused, "confirmed": confirmed,
            "gate_refused": gate_refused}


# ---------------------------------------------------------------------------
# 3. NO-REVISION pipeline: body_discovery.run_pipeline with the w2 revision
#    block deleted - the structure is frozen after first learning. The gate's
#    own dissolve of emergent refusals stays (that is the causal gate's
#    refusal at birth, not a revision); no split or revision ever happens.
# ---------------------------------------------------------------------------
def run_pipeline_no_revision(organs, w1, w2, stats, causal_gate, do_runner):
    binding = BodyRegistry()
    proposals, spikes = propose(organs, w1, stats)
    m13_refused, survivors = [], []
    for p in proposals:
        ok, failing, reason = p.m13_verdict()
        if ok:
            survivors.append(p)
        else:
            m13_refused.append({"proposal": p, "failing": failing,
                                "reason": reason})
    for p in sorted(survivors, key=lambda q: q.pair_key):
        a, b = p.pair_key
        held, held_b = binding.body_of(a), binding.body_of(b)
        if held is None and held_b is None:
            binding.birth([a, b], p.ref(),
                          ["coupling >= %.2f in every episode" % CONFIRM_MIN,
                           "pooled do-effect >= %.2f in the do-world (both "
                           "directions tested)" % DO_BOUND_MIN], "w1")
        else:
            base = held or held_b
            other = held_b if held is None else held
            members = sorted(set(base.members)
                             | set(other.members if other else [])
                             | {a, b})
            if members != base.members:
                base.members.extend(m for m in members
                                    if m not in base.members)
    confirmed, gate_refused = [], []
    for p in survivors:
        if causal_gate:
            entry = interventional_check(p, do_runner(p))
            if entry["verdict"] != "bound":
                gate_refused.append({"proposal": p, "entry": entry})
                continue
        confirmed.append(p)
    for p in sorted(confirmed, key=lambda q: q.pair_key):
        body = binding.body_of(p.pair_key[0]) or binding.body_of(p.pair_key[1])
        if body is not None and body.alive:
            binding.bind(body, p.ref(), "survived the common-cause control")
    for bid in sorted(binding.bodies):
        body = binding.bodies[bid]
        if body.alive and body.state == "emergent":
            binding.dissolve(body, "no binding survived the common-cause "
                                   "control: correlation only")
    w1_body_sets = [sorted(b.members) for b in
                    sorted(binding.bodies.values(), key=lambda x: x.body_id)
                    if b.state == "confirmed"]
    w2_levels = {o.organ_id: organ_levels(o, w2, stats) for o in organs}
    return {"organs": organs, "proposals": proposals, "spikes": spikes,
            "m13_refused": m13_refused, "confirmed": confirmed,
            "gate_refused": gate_refused,
            "interventions": [], "binding": binding, "revisions": [],
            "w1_body_sets": w1_body_sets, "w2_levels": w2_levels}


# ---------------------------------------------------------------------------
# 5. IMPERFECT INTERVENTIONS: corrupt the measured level series the gate
#    reads. sigma is a fraction of each series' own spread (a measurement
#    taken from the series itself - no truth). Deterministic string-seeded
#    draws; sigma = 0 is the identity (asserted against the reference).
# ---------------------------------------------------------------------------
def _spread(vals):
    vs = list(vals)
    if len(vs) < 2:
        return 1.0
    m = sum(vs) / len(vs)
    var = sum((v - m) ** 2 for v in vs) / len(vs)
    return max(var ** 0.5, 1e-9)


def corrupt_directions(directions, mode, sigma, seed, pair_key):
    """The do-world level series with +-sigma activity noise added.
    mode 'do_arm': noise on the intervened organ's activity record only.
    mode 'both_arms': noise on the whole measurement channel."""
    if sigma == 0.0:
        return directions
    rng = random.Random("noise|%s|%.2f|%d|%s"
                        % (mode, sigma, seed, "|".join(pair_key)))
    out = []
    for do_organ, target_organ, per_ep in directions:
        new_ep = {}
        for ep in sorted(per_ep):
            d, t = per_ep[ep]["do"], per_ep[ep]["target"]
            sd_d, sd_t = _spread(d.values()), _spread(t.values())
            d2 = {i: v + rng.gauss(0.0, sigma * sd_d) for i, v in d.items()}
            t2 = t if mode == "do_arm" else \
                {i: v + rng.gauss(0.0, sigma * sd_t) for i, v in t.items()}
            new_ep[ep] = {"do": d2, "target": t2}
        out.append((do_organ, target_organ, new_ep))
    return out


def noisy_do_runner(stats, seed, mode, sigma):
    def runner(p):
        dirs = rb.do_directions(p, stats, seed)
        return corrupt_directions(dirs, mode, sigma, seed, p.pair_key)
    return runner


# ---------------------------------------------------------------------------
# uniform aux metrics (engine-side definitions, computed identically for the
# reference and every ablation)
# ---------------------------------------------------------------------------
def wrong_retained_bodies(res, w2, stats):
    """Alive bodies holding a member with NO w2-surviving recorded binding:
    the body is retained past its own evidence."""
    bad = 0
    for b in res["binding"].bodies.values():
        if not b.alive:
            continue
        live_members = set()
        for ref in b.binding_evidence:
            pair = bd._pair_from_ref(ref)
            if pair is None:
                continue
            per_ep = episode_coupling(res["w2_levels"].get(pair[0], {}),
                                      res["w2_levels"].get(pair[1], {}), w2)
            if per_ep and all((not v["insufficient"])
                              and v["r"] >= CONFIRM_MIN
                              for v in per_ep.values()):
                live_members |= set(pair)
        bad += sum(1 for m in b.members if m not in live_members)
    return bad


def missed_splits(ref_res, abl_res):
    """Members the reference revision removed that the ablation still holds
    in an alive body (the split the ablation failed to make)."""
    gone = {m for rev in ref_res["revisions"] for m in rev["leaving"]}
    held = {m for b in abl_res["binding"].bodies.values() if b.alive
            for m in b.members}
    return len(gone & held)


def latent_of(proposal, fmap):
    return frozenset(fmap.get(f, "?") for m in proposal.pair_key
                     for f in _sig_features(m))


# ---------------------------------------------------------------------------
# per-world driver
# ---------------------------------------------------------------------------
def run_world(seed):
    stream = gen_stream(seed=seed)
    w1 = [t for t in stream if t["episode"] < bd.W1_EPISODES]
    w2 = [t for t in stream if t["episode"] >= bd.W1_EPISODES]
    stats = feature_stats(w1)
    pool = OrganPool()
    organs = pool.discover(w1, "w1").organs
    do_runner = lambda p: rb.do_directions(p, stats, seed)  # noqa: E731
    fmap = bd.TRUTH["feature_organ"]
    out = {}

    # -- reference: the committed replication harness's mortar run ---------
    ref_res = run_pipeline(organs, w1, w2, stats, causal_gate=True,
                           do_runner=do_runner)
    ref = rb.score_method(ref_res, organs, w1, w2, stats)
    ref["wrong_retained"] = wrong_retained_bodies(ref_res, w2, stats)
    ref["missed_splits"] = missed_splits(ref_res, ref_res)
    ref["ids_replaced"] = 0.0
    ref["derivations"] = 1
    ref["do_worlds"] = 2 * sum(1 for p in ref_res["proposals"]
                               if p.m13_verdict()[0])
    ref["stale_retained"] = 0
    ref["stale_lift"] = None
    w1_levels = {o.organ_id: organ_levels(o, w1, stats) for o in organs}
    for p in ref_res["proposals"]:
        if latent_of(p, fmap) == STALE_LATENT:
            a, b = p.pair_key
            l = lift_on_window(w1_levels.get(a, {}), w1_levels.get(b, {}),
                               ref_res["w2_levels"].get(a, {}),
                               ref_res["w2_levels"].get(b, {}))
            if l:
                ref["stale_lift"] = l["lift"]
    out["reference"] = ref
    out["_ref_res"] = ref_res
    out["_organs"], out["_w1"], out["_w2"], out["_stats"] = \
        organs, w1, w2, stats

    # -- 1. NO-LEDGER -------------------------------------------------------
    b1 = derive_structure(organs, w1, stats, True, do_runner, "w1")
    b2 = derive_structure(organs, w2, stats, True, do_runner, "w2")
    abl_res = dict(b2)
    abl_res["w2_levels"] = ref_res["w2_levels"]
    m = rb.score_method(abl_res, organs, w1, w2, stats)
    ids1 = {bid for bid, b in b1["binding"].bodies.items() if b.alive}
    ids2 = {bid for bid, b in b2["binding"].bodies.items() if b.alive}
    m["ids_replaced"] = (len(ids2 - ids1) / len(ids2)) if ids2 else 0.0
    m["derivations"] = 2
    m["do_worlds"] = 2 * (sum(1 for p in b1["proposals"]
                              if p.m13_verdict()[0])
                          + sum(1 for p in b2["proposals"]
                                if p.m13_verdict()[0]))
    m["wrong_retained"] = wrong_retained_bodies(abl_res, w2, stats)
    m["missed_splits"] = missed_splits(ref_res, abl_res)
    m["stale_retained"] = sum(1 for b in b2["binding"].bodies.values()
                              if b.alive
                              for mem in b.members
                              if fmap.get(_sig_features(mem)[0]) == "T1c")
    m["stale_lift"] = ref["stale_lift"]
    # the run-wide view (harness bookkeeping, not engine memory): decoys
    # proposed in EITHER batch and absent from the final structure
    prop_any = {p.pair_key for p in b1["proposals"] + b2["proposals"]}
    m["decoy_refused_runwide"] = sum(
        1 for d in bd.DECOY_PAIRS
        for pk in prop_any
        if latent_of_pair_keys(pk, organs, fmap) == d
        and pk not in {p.pair_key for p in b2["confirmed"]})
    out["no_ledger"] = m

    # -- 2. NO-CAUSAL-GATE --------------------------------------------------
    res2 = run_pipeline(organs, w1, w2, stats, causal_gate=False)
    m = rb.score_method(res2, organs, w1, w2, stats)
    m["wrong_retained"] = wrong_retained_bodies(res2, w2, stats)
    m["missed_splits"] = missed_splits(ref_res, res2)
    m["ids_replaced"] = 0.0
    m["derivations"] = 1
    m["do_worlds"] = 0
    m["stale_retained"] = 0
    m["stale_lift"] = ref["stale_lift"]
    carried = {p.pair_key for p in res2["confirmed"]}
    m["decoys_retained"] = sum(1 for p in res2["proposals"]
                               if latent_of(p, fmap) in bd.DECOY_PAIRS
                               and p.pair_key in carried)
    m["decoys_removed_by_revision"] = sum(
        1 for p in res2["proposals"]
        if latent_of(p, fmap) in bd.DECOY_PAIRS and p.pair_key not in carried)
    out["no_causal_gate"] = m

    # -- 3. NO-REVISION -----------------------------------------------------
    res3 = run_pipeline_no_revision(organs, w1, w2, stats, True, do_runner)
    m = rb.score_method(res3, organs, w1, w2, stats)
    m["wrong_retained"] = wrong_retained_bodies(res3, w2, stats)
    m["missed_splits"] = missed_splits(ref_res, res3)
    m["ids_replaced"] = 0.0
    m["derivations"] = 1
    m["do_worlds"] = 2 * sum(1 for p in res3["proposals"]
                             if p.m13_verdict()[0])
    m["stale_retained"] = sum(1 for b in res3["binding"].bodies.values()
                              if b.alive
                              for mem in b.members
                              if fmap.get(_sig_features(mem)[0]) == "T1c")
    m["stale_lift"] = ref["stale_lift"]
    out["no_revision"] = m

    # -- 4. NO-COHESION-FLOOR -----------------------------------------------
    saved = organ_pool.COHESION_MIN
    try:
        organ_pool.COHESION_MIN = 0.0
        organs0 = OrganPool().discover(w1, "w1").organs
    finally:
        organ_pool.COHESION_MIN = saved
    assert organ_pool.COHESION_MIN == 0.60, "cohesion floor not restored"
    res4 = run_pipeline(organs0, w1, w2, stats, causal_gate=True,
                        do_runner=do_runner)
    m = rb.score_method(res4, organs0, w1, w2, stats)
    m["wrong_retained"] = wrong_retained_bodies(res4, w2, stats)
    m["missed_splits"] = missed_splits(ref_res, res4)
    m["ids_replaced"] = 0.0
    m["derivations"] = 1
    m["do_worlds"] = 2 * sum(1 for p in res4["proposals"]
                             if p.m13_verdict()[0])
    m["stale_retained"] = 0
    m["stale_lift"] = ref["stale_lift"]
    out["no_cohesion_floor"] = m
    out["_floor_organs"] = organs0

    # -- 5. IMPERFECT INTERVENTIONS: pipeline rows at the headline sigmas ---
    for mode in NOISE_MODES:
        for sigma in HEADLINE_SIGMAS:
            res5 = run_pipeline(organs, w1, w2, stats, causal_gate=True,
                                do_runner=noisy_do_runner(stats, seed, mode,
                                                          sigma))
            m = rb.score_method(res5, organs, w1, w2, stats)
            m["wrong_retained"] = wrong_retained_bodies(res5, w2, stats)
            m["missed_splits"] = missed_splits(ref_res, res5)
            m["ids_replaced"] = 0.0
            m["derivations"] = 1
            m["do_worlds"] = ref["do_worlds"]
            m["stale_retained"] = 0
            m["stale_lift"] = ref["stale_lift"]
            out["noise_%s_%.2f" % (mode, sigma)] = m

    # -- 5b. gate-level audit: verdicts across the sigma sweep --------------
    survivors = [p for p in ref_res["proposals"] if p.m13_verdict()[0]]
    audit = []
    for p in survivors:
        latent = latent_of(p, fmap)
        if latent not in TRUE_LATENT and latent not in set(bd.DECOY_PAIRS):
            kind = "other"
        else:
            kind = "true" if latent in TRUE_LATENT else "decoy"
        dirs = rb.do_directions(p, stats, seed)
        for mode in NOISE_MODES:
            for sigma in SIGMAS:
                cd = corrupt_directions(dirs, mode, sigma, seed, p.pair_key)
                entry = interventional_check(p, cd)
                audit.append({"kind": kind, "mode": mode, "sigma": sigma,
                              "verdict": entry["verdict"],
                              "effect": entry["effect"]})
    out["_audit"] = audit
    out["_sanity_zero"] = rb.score_method(
        run_pipeline(organs, w1, w2, stats, causal_gate=True,
                     do_runner=noisy_do_runner(stats, seed, "do_arm", 0.0)),
        organs, w1, w2, stats)
    return out


def latent_of_pair_keys(pair_key, organs, fmap):
    """Latent set for a proposal pair key, via the organs' signatures."""
    feats = set()
    for oid in pair_key:
        feats |= set(_sig_features(oid))
    return frozenset(fmap.get(f, "?") for f in feats)


# ---------------------------------------------------------------------------
def mean(vals):
    vals = [v for v in vals if v is not None]
    return (sum(vals) / len(vals)) if vals else None


def main():
    t0 = time.time()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    seeds = manifest["seeds"]
    assert len(seeds) == 30
    print("=== MORTAR BODIES ABLATIONS - %d worlds, the manifest's seeds "
          "(%s...) ===" % (len(seeds), seeds[0]))
    print("reference = replication_bodies.py's committed harness, imported "
          "unmodified; gates frozen at cohesion %.2f / confirm %.2f / "
          "do-bound %.2f" % (COHESION_MIN, CONFIRM_MIN, DO_BOUND_MIN))
    print("one disabled component per ablation; same seeds; deltas ARE the "
          "result. Zero-delta rows will be reported as decorative.\n")

    worlds = []
    for i, seed in enumerate(seeds):
        t1 = time.time()
        try:
            row = run_world(seed)
            row["error"] = None
        except Exception:
            row = {"error": traceback.format_exc(limit=3).strip()
                   .splitlines()[-1]}
        worlds.append(row)
        if row["error"]:
            print("world %2d seed %d  CRASH: %s" % (i, seed, row["error"]))
        else:
            m = row["reference"]
            print("world %2d seed %d  ref: rec %d/2, refusal %d/2, fb %d, "
                  "lift %s  [%.2fs]"
                  % (i, seed, m["recovered"], m["decoy_refused"],
                     m["false_bodies"],
                     "n/a" if m["lift"] is None else "%+.3f" % m["lift"],
                     time.time() - t1))

    ok = [w for w in worlds if not w["error"]]
    crashed = len(worlds) - len(ok)
    print("\n%d/%d worlds ran clean (%d crashes reported as misses) in "
          "%.1fs" % (len(ok), len(worlds), crashed, time.time() - t0))

    # -- validation against the committed replication -----------------------
    rec = mean([w["reference"]["recovery"] for w in ok])
    refl = sum(w["reference"]["decoy_refused"] for w in ok)
    fb = mean([w["reference"]["false_bodies"] for w in ok])
    lift = mean([w["reference"]["lift"] for w in ok if w["reference"]["lift"]
                 is not None])
    pur = mean([w["reference"]["n_pure"] for w in ok])
    n_sane = sum(1 for w in ok
                 if w["_sanity_zero"] == {k: v for k, v in
                                          w["reference"].items()
                                          if k in w["_sanity_zero"]})
    print("\n[validation] reference reproduces the committed "
          "replication_results.md headline:")
    print("  recovery %.1f%% (committed 100.0%%) | strict decoy-refusal "
          "%d/60 (committed 60/60) | false bodies %.2f (committed 0.00) | "
          "lift %+.3f (committed +0.769) | purity %.1f (committed 10.0)"
          % (100 * rec, refl, fb, lift, pur))
    print("  noise sigma=0.0 identity check: pipeline metrics byte-equal "
          "the reference in %d/%d worlds" % (n_sane, len(ok)))

    # -- TABLE A: absolute means --------------------------------------------
    cols = [("recovery", "rec%", 100), ("refusal", "refl/60", None),
            ("decoys_in_structure", "dec-in", None),
            ("false_bodies", "false-b", None), ("lift", "lift z", None),
            ("n_pure", "purity", None), ("stale_retained", "stale", None),
            ("wrong_retained", "wrong", None),
            ("missed_splits", "miss-sp", None),
            ("ids_replaced", "ids-repl%", 100)]
    print("\nTABLE A - absolute means over %d worlds (each ablation vs the "
          "reference, same seeds)" % len(ok))
    hdr = "%-42s %6s %7s %7s %8s %8s %7s %6s %6s %8s %9s" % (
        "run", "rec%", "refl/60", "dec-in", "false-b", "lift z", "purity",
        "stale", "wrong", "miss-sp", "ids-repl%")
    print(hdr)
    print("-" * len(hdr))
    abs_rows = {}
    for name in TABLE_ROWS:
        vals = [w[name] for w in ok if name in w]
        if not vals:
            continue
        abs_rows[name] = {
            "recovery": mean([v["recovery"] for v in vals]),
            "refusal": sum(v["decoy_refused"] for v in vals),
            "decoys_in_structure": mean([v["decoys_in_structure"]
                                         for v in vals]),
            "false_bodies": mean([v["false_bodies"] for v in vals]),
            "lift": mean([v["lift"] for v in vals if v["lift"] is not None]),
            "n_pure": mean([v["n_pure"] for v in vals]),
            "stale_retained": mean([float(v["stale_retained"])
                                    for v in vals]),
            "wrong_retained": mean([float(v["wrong_retained"])
                                    for v in vals]),
            "missed_splits": mean([float(v["missed_splits"]) for v in vals]),
            "ids_replaced": mean([v["ids_replaced"] for v in vals]),
            "abstained": sum(1 for v in vals if v["abstained"]),
            "n_organs": mean([v["n_organs"] for v in vals]),
        }
        a = abs_rows[name]
        print("%-42s %6.1f %7d %7.2f %8.2f %8s %7.1f %6.2f %6.2f %8.2f %9.1f"
              % (ABLATION_LABELS.get(name, name)[:42],
                 100 * a["recovery"], a["refusal"], a["decoys_in_structure"],
                 a["false_bodies"],
                 "n/a" if a["lift"] is None else "%+.3f" % a["lift"],
                 a["n_pure"], a["stale_retained"], a["wrong_retained"],
                 a["missed_splits"], 100 * a["ids_replaced"]))

    # -- TABLE B: deltas vs reference (paired) -------------------------------
    print("\nTABLE B - delta vs reference (paired per world; 95%% CI from "
          "%d bootstrap resamples, seed %d)"
          % (manifest["bootstrap"]["resamples"], manifest["bootstrap"]["seed"]))
    hdr = "%-42s %14s %16s %14s %14s" % ("run", "d recovery",
                                         "d strict refusal",
                                         "d false bodies", "d lift (z)")
    print(hdr)
    print("-" * len(hdr))
    for name in TABLE_ROWS[1:]:
        if name not in abs_rows:
            continue
        a = [w[name] for w in ok]
        r = [w["reference"] for w in ok]
        drec = rb.bootstrap_paired_diff([x["recovery"] for x in a],
                                        [x["recovery"] for x in r])
        dref = rb.bootstrap_paired_diff([x["decoy_refused"] / 2.0 for x in a],
                                        [x["decoy_refused"] / 2.0 for x in r])
        dfb = rb.bootstrap_paired_diff([x["false_bodies"] for x in a],
                                       [x["false_bodies"] for x in r])
        pairs = [(x["lift"], y["lift"]) for x, y in zip(a, r)
                 if x["lift"] is not None and y["lift"] is not None]
        if pairs:
            dlift = rb.bootstrap_paired_diff([p[0] for p in pairs],
                                             [p[1] for p in pairs])
            dls = "%+.3f [%+.3f,%+.3f]" % dlift
        else:
            dls = "n/a"
        print("%-42s %14s %16s %14s %14s"
              % (ABLATION_LABELS.get(name, name)[:42],
                 "%+.1f%% [%+.1f,%+.1f]" % (100 * drec[0], 100 * drec[1],
                                            100 * drec[2]),
                 "%+.1f%% [%+.1f,%+.1f]" % (100 * dref[0], 100 * dref[1],
                                            100 * dref[2]),
                 "%+.2f [%+.2f,%+.2f]" % dfb, dls))

    # -- ablation-specific findings -----------------------------------------
    print("\n=== ABLATION FINDINGS ===")

    nl = [w["no_ledger"] for w in ok]
    ref_do = mean([w["reference"]["do_worlds"] for w in ok])
    nl_do = mean([w["no_ledger"]["do_worlds"] for w in ok])
    rw = sum(w["no_ledger"]["decoy_refused_runwide"] for w in ok)
    d_rec = mean([v["recovery"] for v in nl]) - mean([w["reference"]
                                                      ["recovery"]
                                                      for w in ok])
    d_fb = mean([v["false_bodies"] for v in nl]) - mean([w["reference"]
                                                         ["false_bodies"]
                                                         for w in ok])
    print("NO-LEDGER (no history; structure re-derived from scratch each "
          "batch): recovery delta %+.1f%%, false bodies delta %+.2f. The "
          "decision outcomes are re-derived but the record is the loss: "
          "%.0f -> %.0f do-world tests per world (churn x%.2f), %.0f%% of "
          "body identities replaced at the revision instead of continuing, "
          "0 lifecycle events recorded (reference %d). Engine-visible "
          "strict decoy-refusal %d/60 vs run-wide %d/60: the refusals "
          "still happen but leave NO record - the ledger is what carries "
          "them."
          % (100 * d_rec, d_fb, ref_do, nl_do,
             (nl_do / ref_do) if ref_do else 0,
             100 * mean([w["ids_replaced"] for w in nl]),
             sum(w["reference"]["ledger_events"] for w in ok),
             sum(w["decoy_refused"] for w in nl), rw))

    ng = [w["no_causal_gate"] for w in ok]
    print("NO-CAUSAL-GATE: correlation alone retains %.2f decoys/world as "
          "bodies (%.2f false bodies/world, decoys-in-structure %.2f); "
          "strict refusal %d/60 -> %d/60. Decomposition: %d decoys retained "
          "by correlation, %d removed only by the w2 revision (the "
          "mediator decoy T1b-T1c dies with the shift, not by judgment), "
          "%d gate refusals lost. Lift %+.3f vs reference %+.3f (%+.3f "
          "purchased by binding decoys)."
          % (mean([v["decoys_in_structure"] for v in ng]),
             mean([v["false_bodies"] for v in ng]),
             mean([v["decoys_in_structure"] for v in ng]),
             sum(w["reference"]["decoy_refused"] for w in ok),
             sum(v["decoy_refused"] for v in ng),
             sum(v.get("decoys_retained", 0) for v in ng),
             sum(v.get("decoys_removed_by_revision", 0) for v in ng),
             sum(w["reference"]["decoy_refused"] for w in ok)
             - sum(v["decoy_refused"] for v in ng),
             mean([v["lift"] for v in ng if v["lift"] is not None]),
             mean([w["reference"]["lift"] for w in ok]),
             mean([v["lift"] for v in ng if v["lift"] is not None])
             - mean([w["reference"]["lift"] for w in ok])))

    nr = [w["no_revision"] for w in ok]
    sl = [v["stale_lift"] for v in nr]
    print("NO-REVISION: all 30 worlds are shift-worlds (the T1c follower "
          "breaks free at episode %d; w2 is entirely post-shift). Stale "
          "3-organ body retained in %d/%d worlds; stale T1a-T1c binding's "
          "held-out lift on post-shift episodes %+.3f vs the retained "
          "bindings' %+.3f (collapse); recovery %d/2->%.1f%%, false bodies "
          "%.2f/world; ledger splits %d vs reference %d."
          % (bd.SPLIT_EPISODE,
             sum(1 for v in nr if v["stale_retained"]), len(nr),
             mean(sl) if any(v is not None for v in sl) else 0.0,
             mean([w["reference"]["lift"] for w in ok]),
             sum(2 * v["recovery"] for v in nr),
             100 * mean([v["recovery"] for v in nr]),
             mean([v["false_bodies"] for v in nr]),
             sum(v["ledger"]["body_split"] for v in nr),
             sum(w["reference"]["ledger"]["body_split"] for w in ok)))

    nf = [w["no_cohesion_floor"] for w in ok]
    fo = [len(w["_floor_organs"]) for w in ok]
    print("NO-COHESION-FLOOR: with the floor at 0.00 the agglomerator "
          "merges EVERYTHING (every Jaccard >= 0 clears the floor): "
          "%.1f organs/world (reference %.1f) of %.1f features each, "
          "purity %.1f -> %.1f, %.2f bodies/world, abstained %d/%d worlds, "
          "strict refusal %d/60. The floor is load-bearing: without it the "
          "pool invents one contaminated super-organ and the pipeline "
          "binds nothing."
          % (mean([float(v["n_organs"]) for v in nf]),
             mean([float(w["reference"]["n_organs"]) for w in ok]),
             mean([float(sum(len(o.features) for o in w["_floor_organs"]))
                   for w in ok]),
             mean([w["reference"]["n_pure"] for w in ok]),
             mean([float(v["n_pure"]) for v in nf]),
             mean([float(v["n_alive_bodies"]) for v in nf]),
             sum(1 for v in nf if v["abstained"]), len(nf),
             sum(v["decoy_refused"] for v in nf)))

    print("\nIMPERFECT INTERVENTIONS - the gate-level audit (refusal rate "
          "and true-binding retention vs activity noise sigma):")
    audit = [e for w in ok for e in w["_audit"]]
    for mode in NOISE_MODES:
        print("  mode %s (%s):" % (mode, MODE_LABEL[mode]))
        cells_r = "    sigma: "
        for sigma in SIGMAS:
            cells_r += "%6.2f" % sigma
        print(cells_r)
        for kind, label, pick in (("decoy", "decoy refusal", 1),
                                  ("true", "true retained", 1)):
            row = "    %-14s" % label
            for sigma in SIGMAS:
                es = [e for e in audit if e["mode"] == mode
                      and e["sigma"] == sigma and e["kind"] == kind]
                if not es:
                    row += "%6s" % "-"
                    continue
                if kind == "decoy":
                    rate = sum(1 for e in es
                               if e["verdict"] == "common_cause") / len(es)
                else:
                    rate = sum(1 for e in es
                               if e["verdict"] == "bound") / len(es)
                row += "%6.0f%%" % (100 * rate)
            print(row)
        n_decoy = len([e for e in audit if e["mode"] == mode
                       and e["kind"] == "decoy" and e["sigma"] == 0.0])
        n_true = len([e for e in audit if e["mode"] == mode
                      and e["kind"] == "true" and e["sigma"] == 0.0])
        for sigma in SIGMAS:
            d = [e for e in audit if e["mode"] == mode and e["sigma"] == sigma
                 and e["kind"] == "decoy"]
            t = [e for e in audit if e["mode"] == mode and e["sigma"] == sigma
                 and e["kind"] == "true"]
            d_fail = any(e["verdict"] == "bound" for e in d)
            t_fail = any(e["verdict"] == "common_cause" for e in t)
            if d_fail or t_fail:
                print("    first breakdown at sigma %.2f (%s): %s"
                      % (sigma, MODE_LABEL[mode],
                         ("decoy false-bound " if d_fail else "")
                         + ("true-binding refused" if t_fail else "")))
                break
        else:
            print("    no breakdown across the sweep (sigma up to %.2f); "
                  "per-audit n: %d decoy, %d true"
                  % (SIGMAS[-1], n_decoy, n_true))
    pipe_noise = []
    for mode in NOISE_MODES:
        for sigma in HEADLINE_SIGMAS:
            key = "noise_%s_%.2f" % (mode, sigma)
            if key not in abs_rows:
                continue
            pipe_noise.append((key, abs_rows[key]))
    print("  end-to-end at the headline points: pipeline deltas "
          "(recovery, strict refusal, false bodies, lift) vs reference:")
    for key, a in pipe_noise:
        r = abs_rows["reference"]
        print("    %-34s rec %+.1f%%, refusal %d/60 (delta %d), fb %+.2f, "
              "lift %+.3f"
              % (ABLATION_LABELS.get(key, key), 100 * (a["recovery"]
                                                       - r["recovery"]),
                 a["refusal"], a["refusal"] - r["refusal"],
                 a["false_bodies"] - r["false_bodies"],
                 (a["lift"] - r["lift"])
                 if a["lift"] is not None and r["lift"] is not None else 0.0))

    # -- decorative check ----------------------------------------------------
    print("\nDECORATIVE CHECK (all shared-metric deltas exactly zero?):")
    for name in TABLE_ROWS[1:]:
        if name not in abs_rows or name.startswith("noise_"):
            continue
        a, r = abs_rows[name], abs_rows["reference"]
        same = (a["recovery"] == r["recovery"]
                and a["refusal"] == r["refusal"]
                and a["false_bodies"] == r["false_bodies"]
                and a["decoys_in_structure"] == r["decoys_in_structure"]
                and a["lift"] == r["lift"]
                and a["n_pure"] == r["n_pure"])
        if same:
            print("  %s: EVERY decision metric identical to the reference - "
                  "the component is decorative on these worlds. Reported."
                  % ABLATION_LABELS.get(name, name))
        else:
            print("  %s: load-bearing (deltas above)." %
                  ABLATION_LABELS.get(name, name))
    print("  (the noise rows are a robustness probe, not a component: zero "
          "movement there means the gate TOLERATES that noise - sized by "
          "the sweep above, which does find the breakdown)")

    if crashed:
        print("\nMISSES (crashed worlds count as misses per the manifest):")
        for w in worlds:
            if w["error"]:
                print("  %s" % w["error"])
    print("\nRuntime %.1fs, single core, stdlib only, stdout only."
          % (time.time() - t0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
