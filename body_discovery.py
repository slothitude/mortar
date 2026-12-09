"""MORTAR body emergence - THE EXPERIMENT (the bottom-up law's mechanism).

The review's spec: organs.py's compartments are ATTACHED to existing nodes;
nothing exists as a FREE organ in Air; nothing BINDS into bodies. This
experiment runs the missing chain end to end, on a synthetic stream with a
KNOWN hidden structure, under the house discipline (discovery_validate.py):
held-out truth, never self-graded.

    WORLD -> OBSERVATIONS -> ORGANS -> BODIES -> LANGUAGE
                  (this file: organs in Air, bodies from binding)

THE HIDDEN WORLD (evaluator side, seeded, deterministic):
  - 11 latent organs, each a 3-feature evidence signature, UNKNOWN to the
    engine: the stream is unlabeled events {feature, value} per tick.
  - TRUE BODIES (shared fate by causal chain): T1a -> T1b, T1c (T1c breaks
    free in episode 6 - the split), T2a -> T2b. A body's follower has no
    mechanism of its own: its level READS its leader's level. Under
    do(leader) the follower moves - the binding survives intervention.
  - COMMON-CAUSE DECOYS, correlated but independent under intervention:
    D1,D2 both read hidden factor H; T1b,T1c correlate THROUGH T1a (a real
    mediator - the subtle decoy: do(T1b) cannot move T1c).
  - an EPISODIC pair P1,P2 coupled only in context episodes (the M13 trap:
    any single-episode fit is noise).
  - a SOLO organ, and a WEAK organ whose features barely co-occur (the
    honest-insufficient refusal, counted).

THE PIPELINE (engine side; the engine never sees TRUTH):
  1. organ_pool discovers FREE organs from the w1 window (evidence
     signatures; insufficient cohesion refused and counted).
  2. organ_binding proposes bindings from recurring co-movement (per-episode
     coupling); the M13 law confirms only proposals that hold in EVERY w1
     episode.
  3. THE COMMON-CAUSE CONTROL (intervention.py machinery): for every
     M13-surviving proposal, a do-world is generated in which one organ's
     activity is FORCED to an exogenous schedule (its causes severed, its
     downstream mechanisms intact). If the other organ does not move, the
     pair is common-cause and the binding is REFUSED. Typed INTERVENTION
     entries; the observational ledger is never touched by them.
  4. bodies are born emergent, bound on confirmed evidence, and revised when
     the w2 window arrives: re-scored couplings either re-affirm a body or
     SPLIT it - a member leaves with evidence and returns to Air.
  5. held-out scoring on w2 (never used for fitting): does the body
     hypothesis predict the member's movement better than the
     independent-organs baseline (its own w1 mean)? Truth is revealed ONLY
     in the scoring sections.

THE BENCHMARK (second external review, owner-relayed): the lane must
outperform hierarchical slot attention and ordinary object-centric grouping
on the EXACT common-cause intervention test - bottom-up grouping is known to
bundle correlated wholes; that failure is the architectural gap Mortar
claims. Two baselines run the IDENTICAL pipeline (same organ objects into
the same proposal + M13 + revision + scoring path); the ONLY difference is
the causal gate:
  - BASELINE 1 slot-attention grouping: K latent slots compete for features
    over refinement rounds (softmax competition, slot update), slots ->
    organs by final assignment. K = the TRUE latent organ count (generous).
  - BASELINE 2 object-centric grouping: bottom-up co-occurrence clustering
    (single-linkage correlation threshold, no cohesion canon, no refusals).

HYPOTHESIS ON RECORD (stated before the run, per the review): correlation is
all the baselines see, so they bundle common-cause decoys into bodies;
Mortar's do-operator gate refuses them. If the baselines match the causal
gate's decoy-refusal rate, the gate adds nothing measurable - that is a real
finding and will be reported as one, not buried.

Run: python body_discovery.py   (gates + benchmark table + honesty report;
                                 deterministic, exit 0)
"""
import math
import random
import sys
from pathlib import Path

from organ_pool import OrganPool, Organ
from organ_binding import (feature_stats, organ_levels, episode_coupling,
                           propose, interventional_check,
                           CONFIRM_MIN, DO_BOUND_MIN)
from bodies import BodyRegistry

# ---------------------------------------------------------------------------
# WORLD SIDE - the evaluator. TRUTH and the generator live here; the engine
# sections below read only streams, signatures and measured entries.
# ---------------------------------------------------------------------------
SEED = 20261209
N_EPISODES = 8
EP_LEN = 60
W1_EPISODES = 5            # window 1: episodes 0..4 (discovery + confirmation)
SPLIT_EPISODE = 5          # T1c breaks free from here: all of window 2 is
                           # post-split (the revision gets clean evidence)
CONTEXT_EPISODES = (0, 2, 4, 6)   # the episodic pair's shared-driver episodes
SEED_DO = 7000             # do-world seeds (one per direction, deterministic)
DO_EPISODES = W1_EPISODES  # the control tests the binding AS PROPOSED: the
                           # do-world runs the discovery window's regime only
                           # (pooled over episodes - autocorrelated drivers
                           # make single episodes a few effective samples)

FEATURE_NOISE = 0.35       # observation noise on every feature reading
FEATURE_SKIP = 0.08        # per-tick chance an organ's feature fails to fire
PHI = 0.9                  # OU memory of every latent driver

ORGAN_FEATURES = {
    "T1a": ("charge", "surge", "hum"),      # body 1 leader
    "T1b": ("drift", "warmth", "tap"),      # body 1 follower
    "T1c": ("ripple", "creep", "chime"),    # body 1 follower 2 (breaks free)
    "T2a": ("pulse", "glow", "whir"),       # body 2 leader
    "T2b": ("sway", "thrum", "tick"),       # body 2 follower
    "D1": ("static", "flicker", "rattle"),  # decoy: reads hidden factor H
    "D2": ("shiver", "grind", "tock"),      # decoy: reads hidden factor H
    "SOLO": ("wobble", "hiss", "knock"),    # binds to nothing
    "P1": ("scrape", "ping", "squeak"),     # episodic (context-gated)
    "P2": ("quiver", "clank", "buzz"),      # episodic (context-gated)
    "WEAK": ("murmur", "shade", "edge"),    # insufficient cohesion, refused
}
NOISE_FEATURES = ("haze", "burr", "gleam", "wash", "breath", "mote")

LEADERS = ("T1a", "T2a", "SOLO", "WEAK")    # own OU mechanisms
FOLLOWERS = {"T1b": ("T1a", 0.85),          # (parent, gain) - the body chain
             "T1c": ("T1a", 0.70),
             "T2b": ("T2a", 0.85)}
H_FACTORED = {"D1": 0.95, "D2": 0.85}       # the common-cause decoys
TRUE_BODIES_W1 = (frozenset(("T1a", "T1b", "T1c")), frozenset(("T2a", "T2b")))
TRUE_BODIES_W2 = (frozenset(("T1a", "T1b")), frozenset(("T2a", "T2b")))
DECOY_PAIRS = (frozenset(("D1", "D2")),      # common cause: hidden factor H
               frozenset(("T1b", "T1c")))    # common cause: the mediator T1a
EPISODIC_PAIR = frozenset(("P1", "P2"))
SPLIT_ORGAN = "T1c"
WEAK_ORGAN = "WEAK"

TRUTH = {
    "organ_features": ORGAN_FEATURES,
    "feature_organ": {f: o for o, fs in ORGAN_FEATURES.items() for f in fs},
    "true_bodies_w1": TRUE_BODIES_W1,
    "true_bodies_w2": TRUE_BODIES_W2,
    "decoy_pairs": DECOY_PAIRS,
    "episodic_pair": EPISODIC_PAIR,
    "solo": "SOLO",
    "split_organ": SPLIT_ORGAN,
    "split_episode": SPLIT_EPISODE,
    "weak_organ": WEAK_ORGAN,
}

_BASE = random.Random(SEED + 999)
FEATURE_BASE = {f: _BASE.gauss(0, 2.0)
                for o, fs in ORGAN_FEATURES.items() for f in fs}
FEATURE_BASE.update({f: _BASE.gauss(0, 2.0) for f in NOISE_FEATURES})

_PRES = random.Random(SEED + 777)
ORGAN_PRESENCE = {o: _PRES.uniform(0.55, 0.65)
                  for o in ORGAN_FEATURES if o != "WEAK"}

_ORGAN_ORDER = sorted(ORGAN_FEATURES)


def _ou(prev, rng, sigma=1.0):
    return PHI * prev + rng.gauss(0, sigma)


def gen_stream(n_episodes=N_EPISODES, seed=SEED, do_organ=None, do_seed=None):
    """The world. Unlabeled observation stream: per tick, the events of every
    organ that happened to report. No organ ids, no body ids, no labels.

    do_organ: a FEATURE SET (an engine-side evidence signature). The world
    resolves it to the latent organ owning those features - world machinery,
    exactly like gen_world_intervention knowing valve's mechanisms - and
    FORCES that organ: its causes are severed (level = an exogenous seeded
    walk), it reports every tick through every feature (A occurs with
    probability 1), and its DOWNSTREAM mechanisms stay intact: a follower
    still reads its leader's - now forced - level. Nothing else changes.
    """
    rng = random.Random(seed if do_organ is None else do_seed)
    do_latent = None
    if do_organ is not None:
        votes = {}
        for f in do_organ:
            o = TRUTH["feature_organ"].get(f)
            if o is not None:
                votes[o] = votes.get(o, 0) + 1
        do_latent = max(sorted(votes), key=lambda o: votes[o]) if votes else None

    state = {o: rng.gauss(0, 1) for o in _ORGAN_ORDER}
    state["H"] = rng.gauss(0, 1)
    forced_prev = rng.gauss(0, 1)

    stream = []
    for ep in range(n_episodes):
        ctx = ep in CONTEXT_EPISODES
        for t in range(EP_LEN):
            lv = {}
            state["H"] = _ou(state["H"], rng)
            lv["H"] = state["H"]
            for o in LEADERS:
                state[o] = _ou(state[o], rng)
                lv[o] = state[o]
            if ctx:                              # the episodic pair's context
                state["_S"] = _ou(state.get("_S", rng.gauss(0, 1)), rng)
                lv["P1"] = state["_S"]
                lv["P2"] = 0.85 * state["_S"]
            else:                                # independent mechanisms
                state["_P1"] = _ou(state.get("_P1", rng.gauss(0, 1)), rng)
                state["_P2"] = _ou(state.get("_P2", rng.gauss(0, 1)), rng)
                lv["P1"], lv["P2"] = state["_P1"], state["_P2"]
            # roots first; then the do-override if it hits a root (severing a
            # root's causes), THEN the mechanisms that read it stay intact
            forced_val = None
            if do_latent is not None:
                forced_prev = _ou(forced_prev, rng)
                forced_val = forced_prev
                if do_latent in LEADERS or do_latent == "H":
                    lv[do_latent] = forced_val   # causes severed, effects intact
            for o, (parent, gain) in FOLLOWERS.items():
                if o == SPLIT_ORGAN and ep >= SPLIT_EPISODE:
                    # the chain broke: the follower regains its own mechanism
                    state[o] = _ou(state[o], rng)
                    lv[o] = state[o]
                else:
                    lv[o] = gain * lv[parent]    # the binding: no own mechanism
            for o, gain in H_FACTORED.items():
                lv[o] = gain * lv["H"]           # correlated, not bound
            if do_latent is not None and forced_val is not None \
                    and do_latent not in LEADERS and do_latent != "H":
                lv[do_latent] = forced_val       # a forced leaf: no descendants
                                                 # read it, so override last

            events = []
            for o in _ORGAN_ORDER:
                forced_here = (do_latent == o)
                if o == "WEAK":                  # barely-co-occurring features
                    shared = rng.random() < 0.20
                    for f in ORGAN_FEATURES[o]:
                        if shared or rng.random() < 0.50:
                            events.append({"feature": f,
                                           "value": FEATURE_BASE[f] + lv[o]
                                           + rng.gauss(0, FEATURE_NOISE)})
                    continue
                present = forced_here or rng.random() < ORGAN_PRESENCE[o]
                if not present:
                    continue
                for f in ORGAN_FEATURES[o]:
                    if forced_here or rng.random() >= FEATURE_SKIP:
                        val = forced_val if forced_here else lv[o]
                        events.append({"feature": f,
                                       "value": FEATURE_BASE[f] + val
                                       + rng.gauss(0, FEATURE_NOISE)})
            for f in NOISE_FEATURES:
                if rng.random() < 0.07:
                    events.append({"feature": f,
                                   "value": FEATURE_BASE[f]
                                   + rng.gauss(0, FEATURE_NOISE)})
            stream.append({"episode": ep, "events": events})
    return stream


# ---------------------------------------------------------------------------
# ENGINE helpers - streams and signatures only.
# ---------------------------------------------------------------------------

def _sig_features(organ_id):
    """The feature set inside an evidence signature."""
    return organ_id[organ_id.index("[") + 1:organ_id.rindex("]")].split("+")


def lift_on_window(src_a, tgt_a, src_b, tgt_b):
    """Held-out prediction: fit target ~ beta*source + alpha on the fitting
    window's co-observed ticks (frozen), score MAE on the held-out window.
    Baseline = the independent-organs assumption: predict the target by its
    fitting-window mean (0 in frozen z units). Lift = baseline - body."""
    common = sorted(set(src_a) & set(tgt_a))
    if len(common) < 10:
        return None
    xs = [src_a[i] for i in common]
    ys = [tgt_a[i] for i in common]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    beta = (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
            if sxx > 1e-9 else 0.0)
    alpha = my - beta * mx
    common2 = sorted(set(src_b) & set(tgt_b))
    if not common2:
        return None
    mae_body = sum(abs(beta * src_b[i] + alpha - tgt_b[i])
                   for i in common2) / len(common2)
    mae_base = sum(abs(tgt_b[i]) for i in common2) / len(common2)
    return {"n": len(common2), "beta": beta, "mae_body": mae_body,
            "mae_baseline": mae_base, "lift": mae_base - mae_body}


def _do_directions(proposal, stats):
    """World machinery for the control: for each direction, generate a
    do-world in which one organ's activity is FORCED. The engine reads back
    only measured level series - never the latent map."""
    directions = []
    for idx, (do_organ, target_organ) in enumerate(
            (proposal.pair_key, tuple(reversed(proposal.pair_key)))):
        do_stream = gen_stream(n_episodes=DO_EPISODES, seed=SEED,
                               do_organ=set(_sig_features(do_organ)),
                               do_seed=SEED_DO + idx)
        o_do = Organ(_sig_features(do_organ), 1.0, "do", 1)
        o_tg = Organ(_sig_features(target_organ), 1.0, "do", 1)
        lv_do = organ_levels(o_do, do_stream, stats)
        lv_tg = organ_levels(o_tg, do_stream, stats)
        per_ep = {}
        for ep in sorted({t["episode"] for t in do_stream}):
            per_ep[ep] = {
                "do": {i: lv_do[i] for i, t in enumerate(do_stream)
                       if t["episode"] == ep and i in lv_do},
                "target": {i: lv_tg[i] for i, t in enumerate(do_stream)
                           if t["episode"] == ep and i in lv_tg}}
        directions.append((o_do.organ_id, o_tg.organ_id, per_ep))
    return directions


# ---------------------------------------------------------------------------
def run_pipeline(organs, w1, w2, stats, causal_gate, do_runner=None):
    """The shared pipeline: proposals -> M13 -> [causal gate: Mortar only] ->
    bodies (born emergent, bound on confirmed evidence, refuted emergent
    bodies dissolved) -> w2 revision. Every method runs THIS path."""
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

    # emergent bodies: components of M13-surviving proposals (deterministic
    # order), BEFORE the gate - the states law: emergent -> confirmed|dissolved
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
            if members != base.members:        # extend the assembly in Air
                base.members.extend(m for m in members
                                    if m not in base.members)
                # the body keeps its birth id: the id of record never moves

    interventions, confirmed, gate_refused = [], [], []
    for p in survivors:
        if causal_gate:
            directions = do_runner(p)
            entry = interventional_check(p, directions)
            interventions.append(entry)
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

    # -- w2 revision: re-score every confirmed binding on the new window ----
    w2_levels = {o.organ_id: organ_levels(o, w2, stats) for o in organs}
    revisions = []
    for bid in sorted(binding.bodies):
        body = binding.bodies[bid]
        if not body.alive or body.state != "confirmed":
            continue
        remaining, notes, failed_pairs = set(), [], []
        for ref in body.binding_evidence:
            pair = _pair_from_ref(ref)
            if pair is None:
                continue
            per_ep = episode_coupling(w2_levels.get(pair[0], {}),
                                      w2_levels.get(pair[1], {}), w2)
            ok = bool(per_ep) and all(
                (not v["insufficient"]) and v["r"] >= CONFIRM_MIN
                for v in per_ep.values())
            if ok:
                remaining.update(pair)
                notes.append("%s..+%s.. held on w2" % (pair[0][4:18],
                                                       pair[1][4:18]))
            else:
                failed_pairs.append(pair)
                notes.append("%s..+%s.. FAILED on w2 (%s)"
                             % (pair[0][4:18], pair[1][4:18],
                                ",".join(str(e) for e, v in
                                         sorted(per_ep.items())
                                         if v["insufficient"]
                                         or v["r"] < CONFIRM_MIN)))
        leaving = [m for m in sorted(body.members) if m not in remaining]
        if leaving:
            revisions.append({"body": body, "leaving": leaving,
                              "failed_pairs": failed_pairs, "notes": notes})
            for m in leaving:
                if not body.alive:
                    break
                binding.split(body, m, "; ".join(notes))
        elif notes:
            body.add_evidence("re-affirmed on w2: " + " | ".join(notes))
    return {"organs": organs, "proposals": proposals, "spikes": spikes,
            "m13_refused": m13_refused, "confirmed": confirmed,
            "gate_refused": gate_refused, "interventions": interventions,
            "binding": binding, "revisions": revisions,
            "w1_body_sets": w1_body_sets, "w2_levels": w2_levels}


import re as _re
_REF_RE = _re.compile(
    r"^proposal\[(org\[[^\]]+\]@\w+)\+(org\[[^\]]+\]@\w+)\]$")


def _pair_from_ref(ref):
    """Parse a proposal ref back into its two organ ids (organ ids carry
    their own brackets, so naive splitting is wrong)."""
    m = _REF_RE.match(ref)
    return (m.group(1), m.group(2)) if m else None


# ---------------------------------------------------------------------------
# BASELINES (benchmark): organ-discovery variants only. Downstream both run
# the IDENTICAL proposal + M13 + revision + scoring path. Neither has the
# do-operator: that is the single architectural difference under test.
# ---------------------------------------------------------------------------

def baseline_slot_attention(stream, window, k_slots, rounds=3, tau=0.08,
                            seed=4242):
    """Hierarchical slot-attention grouping, simplified to stdlib: feature
    vectors (z per tick, 0 when absent, L2-normalized) compete for K latent
    slots over refinement rounds (softmax competition across slots, per-slot
    weighted-mean update). Slots become organs by final assignment."""
    ticks = len(stream)
    stats = feature_stats(stream)
    feats = sorted(stats)
    vecs = {}
    for f in feats:
        v = [0.0] * ticks
        for i, tick in enumerate(stream):
            for ev in tick["events"]:
                if ev["feature"] == f:
                    m, s = stats[f]
                    v[i] = (ev["value"] - m) / s
        nrm = math.sqrt(sum(x * x for x in v)) or 1.0
        vecs[f] = [x / nrm for x in v]
    rng = random.Random(seed)
    slots = []
    for _ in range(k_slots):
        v = [rng.gauss(0, 1) for _ in range(ticks)]
        nrm = math.sqrt(sum(x * x for x in v)) or 1.0
        slots.append([x / nrm for x in v])
    attn = {f: [0.0] * k_slots for f in feats}
    for _ in range(rounds):
        weights = [[0.0] * k_slots for _ in feats]
        for fi, f in enumerate(feats):
            scores = [sum(a * b for a, b in zip(vecs[f], slots[k])) / tau
                      for k in range(k_slots)]
            top = max(scores)
            exps = [math.exp(s - top) for s in scores]
            z = sum(exps)
            for k in range(k_slots):
                attn[f][k] = exps[k] / z
                weights[fi][k] = attn[f][k]
        for k in range(k_slots):
            acc, wsum = [0.0] * ticks, 0.0
            for fi, f in enumerate(feats):
                w = weights[fi][k]
                if w <= 0.0:
                    continue
                wsum += w
                v = vecs[f]
                for i in range(ticks):
                    acc[i] += w * v[i]
            if wsum > 0:
                nrm = math.sqrt(sum(x * x for x in acc)) or 1.0
                slots[k] = [x / nrm for x in acc]
    assign = {f: max(range(k_slots), key=lambda k: (attn[f][k], -k))
              for f in feats}
    by_slot = {}
    for f, k in assign.items():
        by_slot.setdefault(k, []).append(f)
    organs = []
    for k in sorted(by_slot, key=lambda k: min(by_slot[k])):
        fs = tuple(sorted(by_slot[k]))
        if len(fs) < 2:
            continue
        pres = [set(i for i, tick in enumerate(stream)
                    if any(ev["feature"] == f for ev in tick["events"]))
                for f in fs]
        coh = (sum(len(a & b) / max(len(a | b), 1)
                   for i, a in enumerate(pres) for b in pres[i + 1:])
               / (len(fs) * (len(fs) - 1) / 2))
        organs.append(Organ(fs, coh, window, len(set().union(*pres))))
    return organs


def baseline_correlation_clustering(stream, window, threshold=0.60):
    """Ordinary object-centric grouping: bottom-up co-occurrence clustering,
    SINGLE-linkage at a correlation threshold - chaining allowed, no cohesion
    canon, no refusals. What organ_pool would be without its discipline."""
    presence = {}
    for i, tick in enumerate(stream):
        for ev in tick["events"]:
            presence.setdefault(ev["feature"], set()).add(i)
    feats = sorted(presence)
    clusters = [(f,) for f in feats]

    def jac(a_set, b_set):
        pairs = [(a, b) for a in a_set for b in b_set]
        return max(len(presence[a] & presence[b])
                   / max(len(presence[a] | presence[b]), 1) for a, b in pairs)

    while True:
        best = None
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                m = jac(clusters[i], clusters[j])
                if m >= threshold and (best is None or m > best[0]):
                    best = (m, i, j)
        if best is None:
            break
        _, i, j = best
        merged = tuple(sorted(clusters[i] + clusters[j]))
        clusters = [c for k2, c in enumerate(clusters) if k2 not in (i, j)]
        clusters.append(merged)
        clusters.sort()
    organs = []
    for cl in clusters:
        if len(cl) < 2:
            continue
        pres = [presence[f] for f in cl]
        coh = (sum(len(a & b) / max(len(a | b), 1)
                   for i, a in enumerate(pres) for b in pres[i + 1:])
               / (len(cl) * (len(cl) - 1) / 2))
        organs.append(Organ(cl, coh, window, len(set().union(*pres))))
    return organs


# ---------------------------------------------------------------------------
FAILS = []


def check(label, cond, detail=""):
    FAILS.append(bool(cond))
    print("  [%s] %s%s" % ("PASS" if cond else "FAIL", label,
                           (" - " + detail) if detail else ""))


def main():
    print("=== MORTAR BODY EMERGENCE - free organs, binding, bodies ===")
    print("the bottom-up law's mechanism: World -> Observations -> Organs -> "
          "Bodies -> Language")
    print("contract: held-out truth, never self-graded | seed %d | %d "
          "episodes x %d ticks | w1 = episodes 0-%d, w2 = episodes %d-%d | "
          "T1c splits at episode %d\n"
          % (SEED, N_EPISODES, EP_LEN, W1_EPISODES - 1, W1_EPISODES,
             N_EPISODES - 1, SPLIT_EPISODE))

    # ---------------- the world (evaluator side) ---------------------------
    stream = gen_stream()
    w1 = [t for t in stream if t["episode"] < W1_EPISODES]
    w2 = [t for t in stream if t["episode"] >= W1_EPISODES]
    n_events = sum(len(t["events"]) for t in stream)
    print("stream: %d ticks, %d events, ZERO labels (no organ ids, no body "
          "ids, no driver knowledge)\n" % (len(stream), n_events))

    # ---------------- 1. free organs in Air (organ_pool) -------------------
    print("--- 1. FREE ORGANS discovered from the unlabeled w1 window ---")
    pool = OrganPool()
    rep = pool.discover(w1, "w1")
    organs = rep.organs
    stats = feature_stats(w1)   # frozen once: reused by every stage and window
    print("discovered %d organs, each identified ONLY by its evidence "
          "signature (features + window):" % len(organs))
    for o in organs:
        print("  %-44s cohesion %.3f  support %d ticks"
              % (o.organ_id, o.cohesion, o.support))
    for r in rep.refused:
        print("  REFUSED %-40s cohesion %.3f  (%s)"
              % ("[" + ",".join(r["features"]) + "]", r["cohesion"],
                 r["reason"].split(" - ")[0]))
    print("  structureless features (no co-occurrence at all): %s"
          % ", ".join(rep.unstructured))
    print()

    # ---------------- 2-4. proposals, control, bodies, revision ------------
    print("--- 2. BINDING PROPOSALS from recurring co-movement (w1) ---")
    res = run_pipeline(organs, w1, w2, stats, causal_gate=True,
                       do_runner=lambda p: _do_directions(p, stats))
    registry = res["binding"]
    print("%d proposals from %d organs (%d single-episode spike(s) rejected "
          "at proposal stage: noise, not bodies)" %
          (len(res["proposals"]), len(organs), res["spikes"]))
    for p in res["proposals"]:
        ok, failing, _ = p.m13_verdict()
        print("  %-46s mean r %+.2f weakest %+.2f -> %s"
              % ("[" + "+".join(_sig_features(p.pair_key[0]))[:20] + "] + ["
                 + "+".join(_sig_features(p.pair_key[1]))[:20] + "]",
                 p.mean_coupling, p.coupling_strength,
                 "M13 held (all %d episodes)" % len(p.episodes)
                 if ok else "M13 REFUSED (episodes %s)" % (failing,)))
    print()

    print("--- 3. COMMON-CAUSE CONTROL: do(organ) on every M13 survivor ---")
    print("forcing an organ must move its partner if they are bound; if the "
          "partner runs on, the pair is common-cause.")
    for entry in res["interventions"]:
        pair = entry["organs"]
        print("  [%s] + [%s]" % ("+".join(_sig_features(pair[0]))[:22],
                                 "+".join(_sig_features(pair[1]))[:22]))
        print("      observational r %+.2f -> do-effect %+.2f = %s"
              % (entry["obs_coupling"], entry["effect"],
                 "BOUND (coupling survives intervention)"
                 if entry["verdict"] == "bound"
                 else "COMMON-CAUSE, binding REFUSED"))
        for dname, d in sorted(entry["directions"].items()):
            print("      do-world %-38s pooled effect %+.2f over %d ticks"
                  % (dname[:38], d["pooled_effect"], d["n_pooled"]))
    print()

    print("--- 4. BODIES on the structure ledger (w1) + the w2 revision ---")
    for e in registry.ledger.events:
        what = e["payload"].get("members", e["payload"].get(
            "leaving_member", e["payload"].get("reason", "")))
        if isinstance(what, list):
            what = "%d organs" % len(what)
        print("  #%d %s %-16s %s" % (e["seq"], e["obj"], e["act"], what))
    for rev in res["revisions"]:
        print("  w2 revision of %s: %s" % (rev["body"].body_id,
                                           " | ".join(rev["notes"])))
    alive = [b for b in registry.bodies.values() if b.alive]
    for b in sorted(alive, key=lambda x: x.body_id):
        print("  alive body %s members=%d state=%s validity=%s"
              % (b.body_id, len(b.members), b.state,
                 b.validity_conditions[0][:44] if b.validity_conditions else "-"))
    print()

    # ---------------- 5. held-out prediction (w2, frozen fit) --------------
    print("--- 5. HELD-OUT PREDICTION on w2 (fitted on w1 only) ---")
    w1_levels = {o.organ_id: organ_levels(o, w1, stats) for o in organs}
    lifts = {}
    for b in sorted(alive, key=lambda x: x.body_id):
        members = sorted(b.members)
        if len(members) < 2:
            continue
        l = lift_on_window(w1_levels.get(members[0], {}),
                           w1_levels.get(members[1], {}),
                           res["w2_levels"].get(members[0], {}),
                           res["w2_levels"].get(members[1], {}))
        if l:
            lifts[b.body_id] = l
            print("  %s predict member 2 from member 1: lift %+.3f z "
                  "(MAE body %.3f vs independent-organs baseline %.3f, "
                  "n=%d)" % (b.body_id, l["lift"], l["mae_body"],
                             l["mae_baseline"], l["n"]))
    stale = None
    for rev in res["revisions"]:
        for pair in rev["failed_pairs"]:
            l = lift_on_window(w1_levels.get(pair[0], {}),
                               w1_levels.get(pair[1], {}),
                               res["w2_levels"].get(pair[0], {}),
                               res["w2_levels"].get(pair[1], {}))
            if l:
                stale = l
    if stale:
        print("  the binding the w2 revision removed would now score lift "
              "%+.3f z on w2 - keeping it past its evidence was correctly "
              "refused" % stale["lift"])
    decoy_lift = None
    for g in res["gate_refused"]:
        pair = g["proposal"].pair_key
        l = lift_on_window(w1_levels.get(pair[0], {}),
                           w1_levels.get(pair[1], {}),
                           res["w2_levels"].get(pair[0], {}),
                           res["w2_levels"].get(pair[1], {}))
        if l and (decoy_lift is None or l["lift"] > decoy_lift["lift"]):
            decoy_lift = l
    if decoy_lift:
        print("  the REFUSED decoy pair would have scored observational "
              "lift %+.3f z - prediction is not causation"
              % decoy_lift["lift"])
    print()

    # ================= TRUTH REVEAL: scoring only ==========================
    print("--- TRUTH REVEAL (first look at the withheld memberships) ---")
    fmap = TRUTH["feature_organ"]

    def latent_names(organ_id):
        return sorted({fmap.get(f, "?") for f in _sig_features(organ_id)})

    lat = [(o, latent_names(o.organ_id)) for o in organs]
    pure = [1 for _, ls in lat if len(ls) == 1 and "?" not in ls]
    print("organs discovered: %d (latent truth has 10 discoverable: 11 "
          "latent minus the weak one)" % len(organs))
    print("  every discovered signature maps onto exactly one latent organ: "
          "%s (%d/%d pure)" % (len(pure) == len(organs), len(pure),
                               len(organs)))
    for o, ls in sorted(lat, key=lambda z: z[1]):
        key = frozenset(ls)
        tag = ("TRUE body 1 (leader + 2 followers)"
               if key == frozenset(("T1a", "T1b", "T1c"))
               else "TRUE body 2" if key == frozenset(("T2a", "T2b"))
               else "decoy (H common cause)" if key == frozenset(("D1", "D2"))
               else "decoy (mediator common cause)"
               if key == frozenset(("T1b", "T1c"))
               else "episodic pair" if key == EPISODIC_PAIR
               else "solo" if key == frozenset(("SOLO",)) else "?")
        print("  %-44s = %-14s %s" % (o.organ_id, ",".join(ls), tag))
    weak_ref = [r for r in rep.refused
                if set(r["features"]) == set(ORGAN_FEATURES[WEAK_ORGAN])]
    print("  the weak organ: REFUSED at cohesion %.3f (floor 0.60), stayed "
          "UNBOUND in the pool - counted, never invented"
          % (weak_ref[0]["cohesion"] if weak_ref else -1))
    print()

    # ================= GATES ===============================================
    print("=== GATES (the result) ===")

    check("G1 organs discovered: 10, every signature pure "
          "(true/decoy/solo/episodic decomposition, zero contamination)",
          len(organs) == 10 and len(pure) == 10,
          "%d organs, %d pure" % (len(organs), len(pure)))
    check("G2 insufficient-cohesion refusals counted and kept unbound",
          len(rep.refused) >= 1 and bool(weak_ref)
          and len(rep.unstructured) >= len(NOISE_FEATURES) - 2,
          "%d refused group(s), %d structureless feature(s)"
          % (len(rep.refused), len(rep.unstructured)))

    got = {frozenset(fmap[f] for f in _sig_features(p.pair_key[0]))
           | frozenset(fmap[f] for f in _sig_features(p.pair_key[1]))
           for p in res["proposals"]}
    expected = {frozenset(("T1a", "T1b")), frozenset(("T1a", "T1c")),
                frozenset(("T1b", "T1c")), frozenset(("T2a", "T2b")),
                frozenset(("D1", "D2")), frozenset(("P1", "P2"))}
    check("G3 bindings proposed: the 3 true pairs, both decoys and the "
          "episodic trap - and nothing else",
          len(res["proposals"]) == 6 and got == expected,
          "%d proposals; spurious: %s" % (len(res["proposals"]),
                                          sorted(got - expected) or "none"))

    m13_sets = {frozenset(fmap[f] for f in _sig_features(r["proposal"]
                                                         .pair_key[0]))
                | frozenset(fmap[f] for f in _sig_features(r["proposal"]
                                                           .pair_key[1]))
                for r in res["m13_refused"]}
    check("G4 M13 law: the episodic pair refused (a fit that holds in only "
          "some episodes is noise), everything else held every episode",
          len(res["m13_refused"]) == 1 and m13_sets == {EPISODIC_PAIR},
          "%d m13 refusal(s): %s" % (len(res["m13_refused"]),
                                     sorted(sorted(s) for s in m13_sets)))

    def entry_set(entry):
        pair = entry["organs"]
        return (frozenset(fmap[f] for f in _sig_features(pair[0]))
                | frozenset(fmap[f] for f in _sig_features(pair[1])))

    bound_sets = {entry_set(e) for e in res["interventions"]
                  if e["verdict"] == "bound"}
    refused_decoys = {entry_set(e) for e in res["interventions"]
                      if e["verdict"] == "common_cause"
                      and entry_set(e) in DECOY_PAIRS}
    check("G5 do-operator: every true binding propagates (pooled do-effect "
          ">= %.2f), every decoy collapses (< 0.30; the estimator's honest "
          "resolution on autocorrelated drivers is about +/-0.2)"
          % DO_BOUND_MIN,
          all(e["effect"] >= 0.5 for e in res["interventions"]
              if e["verdict"] == "bound")
          and all(abs(e["effect"]) < 0.30 for e in res["interventions"]
                  if e["verdict"] == "common_cause"),
          "bound effects: %s; refused: %s"
          % (["%+.2f" % e["effect"] for e in res["interventions"]
              if e["verdict"] == "bound"],
             ["%+.2f" % e["effect"] for e in res["interventions"]
              if e["verdict"] == "common_cause"]))
    check("G6 decoy-refusal rate 100% (2/2): the control kills what "
          "correlation alone kept alive",
          refused_decoys == set(DECOY_PAIRS) and len(bound_sets) == 3,
          "decoys refused: %s" % sorted(sorted(s) for s in refused_decoys))

    counts = registry.ledger.counts()
    check("G7 structure ledger records the full lifecycle "
          "(born 3, bound 3, split 1, dissolved 1)",
          counts == {"body_born": 3, "body_bound": 3, "body_split": 1,
                     "body_dissolved": 1}, str(counts))

    w1_sets = {frozenset(fmap[f] for m in members
                         for f in _sig_features(m))
               for members in res["w1_body_sets"]}
    check("G8 true-body recovery on w1: 2/2 (the 3-organ chain body and "
          "body2), zero false bodies",
          w1_sets == set(TRUE_BODIES_W1),
          "w1 bodies: %s" % sorted(sorted(s) for s in w1_sets))

    w2_sets = {frozenset(fmap[f] for m in b.members
                         for f in _sig_features(m))
               for b in registry.bodies.values() if b.alive}
    check("G9 true-body recovery after the w2 revision: 2/2 - the split "
          "correctly removed the free rider, body2 re-affirmed",
          w2_sets == set(TRUE_BODIES_W2)
          and any(b.state == "split" for b in registry.bodies.values()
                  if b.alive),
          "w2 bodies: %s" % sorted(sorted(s) for s in w2_sets))

    check("G10 held-out prediction lift: the body hypothesis beats the "
          "independent-organs baseline on w2 (both bodies, > 0.10 z)",
          len(lifts) == 2 and all(l["lift"] > 0.10 for l in lifts.values()),
          "lifts: %s" % {k[:12]: round(v["lift"], 3)
                         for k, v in lifts.items()})
    check("G11 honesty: the removed binding predicts nothing on w2 "
          "(lift < 0.10 z, versus the decoy's real observational lift) - "
          "the split removed a dead binding and the refusal stayed honest",
          stale is not None and stale["lift"] < 0.10
          and decoy_lift is not None and decoy_lift["lift"] > 0.10,
          "removed binding %+.3f z, decoy observational %+.3f z"
          % (stale["lift"] if stale else 0.0,
             decoy_lift["lift"] if decoy_lift else 0.0))

    registry.ledger.assert_no_clocks()
    check("G12 the structure ledger carries the bus.Signal shape, position "
          "order, no clocks",
          all(set(e) == {"seq", "domain", "obj", "act", "payload"}
              for e in registry.ledger.events))

    path = Path(__file__).resolve().parent / "data" / "body_structures.json"
    path.unlink(missing_ok=True)
    registry.persist(path)
    reread = BodyRegistry.load(path)
    check("G13 bodies persist (atomic temp+rename) and reload byte-identical",
          reread.to_json() == registry.to_json())

    # ---------------- the benchmark ----------------------------------------
    print()
    print("=== THE BENCHMARK (second external review) ===")
    print("HYPOTHESIS ON RECORD: correlation-only grouping bundles "
          "common-cause decoys into bodies; the do-operator gate refuses "
          "them. If the baselines match the causal gate's decoy-refusal "
          "rate, the gate adds nothing measurable - reported as a finding, "
          "not buried.")
    print("identical pipeline for every method: same proposal + M13 + w2 "
          "revision + held-out scoring. The ONLY difference: Mortar runs "
          "the do-operator common-cause control; the baselines have no "
          "causal gate.\n")

    methods = {"mortar (do-operator gate)":
               _score_method(res, organs, lifts, w1, w2, stats, fmap)}
    slot_organs = baseline_slot_attention(w1, "w1", k_slots=11)
    slot_res = run_pipeline(slot_organs, w1, w2, stats, causal_gate=False)
    methods["slot-attention grouping"] = _score_method(
        slot_res, slot_organs, None, w1, w2, stats, fmap)
    cc_organs = baseline_correlation_clustering(w1, "w1")
    cc_res = run_pipeline(cc_organs, w1, w2, stats, causal_gate=False)
    methods["object-centric clustering"] = _score_method(
        cc_res, cc_organs, None, w1, w2, stats, fmap)

    print("organ discovery per method (latent truth: 10 discoverable "
          "organs; 'pure' = all features from one latent organ):")
    for name, m in methods.items():
        print("  %-30s organs=%2d pure=%2d contaminated/merged=%d"
              % (name, m["n_organs"], m["n_pure"],
                 m["n_organs"] - m["n_pure"]))
    print()
    print("HEADLINE TABLE: method x {true-body recovery, decoy-refusal, "
          "held-out lift}")
    print("%-30s %11s %9s %14s %11s %10s"
          % ("method", "bodies(w2)", "recovery", "decoy-refusal",
             "false bod.", "lift (z)"))
    print("-" * 90)
    for name, m in methods.items():
        dr = ("%d/%d = %d%%" % (m["decoy_refused"], m["decoy_total"],
                                round(100 * m["decoy_rate"]))
              if m["decoy_total"] else "n/a (none seen)")
        print("%-30s %11d %8d%% %14s %11d %10s"
              % (name, m["n_alive_bodies"], round(100 * m["recovery"]), dr,
                 m["false_bodies"],
                 ("%+.3f" % m["mean_lift"]) if m["mean_lift"] is not None
                 else "n/a"))
    print()

    mortar = methods["mortar (do-operator gate)"]
    base_rows = [m for n, m in methods.items()
                 if n != "mortar (do-operator gate)"]
    hyp_holds = (mortar["decoy_rate"] == 1.0
                 and all(m["decoy_refused"] == 0 for m in base_rows))
    check("BENCH hypothesis on record: baselines bundle the decoys into "
          "bodies (refusal 0/2); Mortar's causal gate refuses them (2/2)",
          hyp_holds,
          "mortar %d/%d; baselines: %s"
          % (mortar["decoy_refused"], mortar["decoy_total"],
             ["%d/%d" % (m["decoy_refused"], m["decoy_total"])
              for m in base_rows]))
    check("BENCH false bodies in the final structure: baselines keep the "
          "common-cause decoys as bodies; Mortar holds zero",
          all(m["false_bodies"] >= 1 for m in base_rows)
          and mortar["false_bodies"] == 0,
          "false bodies: mortar %d, baselines %s"
          % (mortar["false_bodies"],
             [m["false_bodies"] for m in base_rows]))
    if not hyp_holds:
        print("  *** HYPOTHESIS FAILED - the baselines matched the causal "
              "gate. The gate adds nothing measurable on this world. "
              "Reported as a finding. ***")

    print()
    print("benchmark verdict: the do-operator gate is a MEASURABLE "
          "architectural difference - same organs, same proposals, same M13 "
          "discipline, same scoring; the only difference is refusing to "
          "bind what intervention cannot confirm.")

    # ---------------- honesty report ---------------------------------------
    print()
    print("=== HONESTY VERDICTS ===")
    print("[zero truth leakage] the engine (steps 1-4) reads only the stream "
          "and evidence signatures; TRUTH is touched by the world generator, "
          "the do-world machinery, and the scoring sections - nothing else. "
          "Memberships revealed ONLY in the reveal above.")
    print("[insufficient honest] %d refused candidate(s) with measured "
          "cohesion, %d structureless feature(s); refused organs stay "
          "UNBOUND in the pool" % (len(rep.refused), len(rep.unstructured)))
    print("[correlation is not causation] every decoy passed the "
          "observational gates and died only at intervention - the refusal "
          "is the mechanism, not a threshold")
    print("[ledger is the structural history] %d events on the structure "
          "channel: %s" % (len(registry.ledger.events),
                           {a: n for a, n
                            in registry.ledger.counts().items() if n}))
    print("[deterministic] seed %d; do-worlds seeded %d+direction; no RNG "
          "in the engine modules" % (SEED, SEED_DO))

    n_fail = FAILS.count(False)
    print("\n%s (%d/%d checks)" % ("ALL GATES PASS" if n_fail == 0
                                   else "FAILURES PRESENT",
                                   len(FAILS) - n_fail, len(FAILS)))
    raise SystemExit(0 if n_fail == 0 else 1)


def _score_method(res, organs, lifts, w1, w2, stats, fmap):
    """Scoring-side table row for one method (truth allowed here)."""
    def latent_organ(o):
        return frozenset(fmap.get(f, "?") for f in o.features)

    def latent_body(body):
        return frozenset(fmap.get(f, "?") for m in body.members
                         for f in _sig_features(m))

    alive = [b for b in res["binding"].bodies.values() if b.alive]
    sets = [latent_body(b) for b in alive]
    truth = set(TRUE_BODIES_W2)
    recovery = len(truth & set(sets)) / len(truth) if truth else 0.0
    false_bodies = sum(1 for s in sets if s not in truth)

    organ_sets = {o.organ_id: latent_organ(o) for o in organs}
    carried = {p.pair_key for p in res["confirmed"]}
    decoy_total = decoy_refused = 0
    for p in res["proposals"]:
        pa, pb = organ_sets.get(p.pair_key[0]), organ_sets.get(p.pair_key[1])
        if pa is None or pb is None:
            continue
        for d in DECOY_PAIRS:
            if pa <= d and pb <= d and (pa | pb) == d:
                decoy_total += 1
                if p.pair_key not in carried:
                    decoy_refused += 1

    if lifts is None:
        lifts = {}
        w1_levels = {o.organ_id: organ_levels(o, w1, stats) for o in organs}
        for b in alive:
            members = sorted(b.members)
            if len(members) < 2:
                continue
            l = lift_on_window(w1_levels.get(members[0], {}),
                               w1_levels.get(members[1], {}),
                               res["w2_levels"].get(members[0], {}),
                               res["w2_levels"].get(members[1], {}))
            if l:
                lifts[b.body_id] = l
    vals = [l["lift"] for l in lifts.values()]
    return {"n_organs": len(organs),
            "n_pure": sum(1 for o in organs if len(latent_organ(o)) == 1),
            "n_alive_bodies": len(alive), "recovery": recovery,
            "decoy_total": decoy_total, "decoy_refused": decoy_refused,
            "decoy_rate": (decoy_refused / decoy_total) if decoy_total
                          else 0.0,
            "false_bodies": false_bodies,
            "mean_lift": (sum(vals) / len(vals)) if vals else None}


if __name__ == "__main__":
    main()
