"""MORTAR body emergence - THE CONTRARIAN LANE (error-driven restructuring).

The owner's real test, verbatim: "learn something, encounter contradictory
evidence, and restructure itself without you telling it what to change."
Every lane so far demonstrated evidence-CHANGE-driven revision (the
experimenter changed the world and the w2 revision noticed - BODIES_PAPER.md
section 3, obligation 4). This lane closes that gap: the SAME frozen pipeline,
fed ONLY new observations, must take its own structure apart and re-bind it.

    ACT 1 LEARN         the frozen pipeline (body_discovery.run_pipeline,
                        unmodified) runs on the freeze window (episodes 0-4):
                        organs in Air, proposals, the M13 law, the do-operator
                        common-cause control, bodies on the ledger. FROZEN.
    ACT 2 CONTRADICT    the stream continues (episodes 5-7). The world flips
                        exactly one confirmed body's coupling: T2a..T2b stops
                        co-moving, and a pair the engine has NEVER seen bound
                        (T1c..T2b) begins genuine coupling. No code change, no
                        gate change, no hint naming the stale body or the new
                        pair; every other mechanism stays constant.
    ACT 3 RESTRUCTURE   the SAME frozen code re-enters its own pipeline on the
                        combined history: the revision stage re-checks every
                        frozen binding against the M13 floor in EVERY episode
                        ever observed, and the discovery stage re-runs
                        proposals on the new-evidence window through the same
                        M13 + do-operator gates. The stale body must
                        split/dissolve; the new pair must be bound fresh.
                        Zero human input beyond the new observations.
    ACT 4 CONTROL       the identical protocol with NO flip: the stale body
                        must stand and no new binding may appear. If the
                        pipeline restructures when nothing changed, the
                        restructure is noise, not learning.

WORLD: body_discovery.py's generator family with ONE mechanism changed. The
family's hard-coded T1c split (episode 5) is disabled here so the ONLY
cross-window change is the flipped coupling - every ledger event is then
attributable to the contradiction alone. The generator is draw-neutral across
variants: control and treatment share one RNG stream, are byte-identical
through the freeze window, and afterwards differ ONLY in T2b's parent.

TRUTH DISCIPLINE (unchanged): the engine sections read only streams,
signatures and measured entries. Latent names appear in the generator (world
machinery, like gen_stream's own FOLLOWERS map) and in the scoring gates -
never in the restructure stages; a source scan below enforces it.

Run: python bodies_contrarian.py   (act verdicts + gates; deterministic,
                                    exit 0; creates no files)
"""
import inspect
import random
import sys

from organ_pool import OrganPool, Organ
from organ_binding import (feature_stats, organ_levels, episode_coupling,
                           propose, interventional_check, CONFIRM_MIN,
                           DO_BOUND_MIN, COUPLE_EPISODE_MIN)
from bodies import BodyRegistry
import body_discovery as bd

# -- canon constants ----------------------------------------------------------
SEED = bd.SEED              # the world family's seed
N_FREEZE = bd.W1_EPISODES   # episodes 0-4: the freeze window (5)
N_NEW = 3                   # episodes 5-7: the new evidence
N_EPISODES = N_FREEZE + N_NEW
FLIP_EPISODE = N_FREEZE     # the contradiction arrives with episode 5
FLIP_CHILD = "T2b"          # world side: the organ the world re-parents
FLIP_NEW_PARENT = "T1c"     # world side: its NEW leader (never bound before)
NEW_GAIN = 0.8              # the new chain's gain
SEED_DO = bd.SEED_DO        # do-world seeds (one per direction)

FAILS = []


def check(label, cond, detail=""):
    FAILS.append(bool(cond))
    print("  [%s] %s%s" % ("PASS" if cond else "FAIL", label,
                           (" - " + detail) if detail else ""))


# ---------------------------------------------------------------------------
# WORLD SIDE - body_discovery's generator family, one mechanism changed.
# The engine never sees any of this except through do-worlds (world machinery,
# exactly like bd._do_directions resolving a feature set to a latent organ).
# ---------------------------------------------------------------------------
def gen_world(n_episodes, flip, flip_from=None, do_organ=None, do_seed=None):
    """bd.gen_stream's machinery with the family's T1c split disabled and an
    optional re-parenting of FLIP_CHILD from episode flip_from on (default:
    FLIP_EPISODE). A do-world passes flip_from=0 so the ENTIRE do-world runs
    in the proposal window's regime - the control tests the binding AS
    PROPOSED (body_discovery's own rule).

    Draw-neutral: every follower's own OU walk advances every tick in BOTH
    variants, so control and treatment consume one identical RNG stream and
    the observable level of every organ except FLIP_CHILD is bit-identical
    across variants in every episode."""
    if flip_from is None:
        flip_from = FLIP_EPISODE
    rng = random.Random(SEED if do_organ is None else do_seed)
    do_latent = None
    if do_organ is not None:
        votes = {}
        for f in do_organ:
            o = bd.TRUTH["feature_organ"].get(f)
            if o is not None:
                votes[o] = votes.get(o, 0) + 1
        do_latent = max(sorted(votes), key=lambda o: votes[o]) if votes else None

    state = {o: rng.gauss(0, 1) for o in bd._ORGAN_ORDER}
    state["H"] = rng.gauss(0, 1)
    forced_prev = rng.gauss(0, 1)

    stream = []
    for ep in range(n_episodes):
        post = bool(flip) and ep >= flip_from
        ctx = ep in bd.CONTEXT_EPISODES
        for _t in range(bd.EP_LEN):
            lv = {}
            state["H"] = bd._ou(state["H"], rng)
            lv["H"] = state["H"]
            for o in bd.LEADERS:
                state[o] = bd._ou(state[o], rng)
                lv[o] = state[o]
            if ctx:
                state["_S"] = bd._ou(state.get("_S", rng.gauss(0, 1)), rng)
                lv["P1"] = state["_S"]
                lv["P2"] = 0.85 * state["_S"]
            else:
                state["_P1"] = bd._ou(state.get("_P1", rng.gauss(0, 1)), rng)
                state["_P2"] = bd._ou(state.get("_P2", rng.gauss(0, 1)), rng)
                lv["P1"], lv["P2"] = state["_P1"], state["_P2"]
            forced_val = None
            if do_latent is not None:
                forced_prev = bd._ou(forced_prev, rng)
                forced_val = forced_prev
                if do_latent in bd.LEADERS or do_latent == "H":
                    lv[do_latent] = forced_val   # causes severed, effects kept
            for o, (parent, gain) in bd.FOLLOWERS.items():
                state[o] = bd._ou(state[o], rng)   # the walk runs regardless
                if do_latent == o:
                    lv[o] = forced_val   # forced at its own point: a chained
                                         # descendant reads the forced value
                elif o == FLIP_CHILD and post:
                    lv[o] = NEW_GAIN * lv[FLIP_NEW_PARENT]  # THE CONTRADICTION
                else:
                    lv[o] = gain * lv[parent]   # the binding, unchanged
            for o, g in bd.H_FACTORED.items():
                lv[o] = g * lv["H"]            # correlated, not bound

            events = []
            for o in bd._ORGAN_ORDER:
                forced_here = (do_latent == o)
                if o == "WEAK":
                    shared = rng.random() < 0.20
                    for f in bd.ORGAN_FEATURES[o]:
                        if shared or rng.random() < 0.50:
                            events.append({"feature": f,
                                           "value": bd.FEATURE_BASE[f] + lv[o]
                                           + rng.gauss(0, bd.FEATURE_NOISE)})
                    continue
                present = forced_here or rng.random() < bd.ORGAN_PRESENCE[o]
                if not present:
                    continue
                for f in bd.ORGAN_FEATURES[o]:
                    if forced_here or rng.random() >= bd.FEATURE_SKIP:
                        val = forced_val if forced_here else lv[o]
                        events.append({"feature": f,
                                       "value": bd.FEATURE_BASE[f] + val
                                       + rng.gauss(0, bd.FEATURE_NOISE)})
            for f in bd.NOISE_FEATURES:
                if rng.random() < 0.07:
                    events.append({"feature": f,
                                   "value": bd.FEATURE_BASE[f]
                                   + rng.gauss(0, bd.FEATURE_NOISE)})
            stream.append({"episode": ep, "events": events})
    return stream


def do_directions(proposal, stats, flip, n_episodes, seed_base, flip_from=0):
    """bd._do_directions on the regime the proposal window came from: a
    do-world per direction, the forced organ's causes severed, downstream
    mechanisms intact (chained followers included)."""
    directions = []
    for idx, (do_organ, target_organ) in enumerate(
            (proposal.pair_key, tuple(reversed(proposal.pair_key)))):
        do_stream = gen_world(n_episodes, flip, flip_from=flip_from,
                              do_organ=set(bd._sig_features(do_organ)),
                              do_seed=seed_base + idx)
        o_do = Organ(bd._sig_features(do_organ), 1.0, "do", 1)
        o_tg = Organ(bd._sig_features(target_organ), 1.0, "do", 1)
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
# ENGINE SIDE - the frozen pipeline's own stages, run on the frozen registry.
# These two functions ARE bd.run_pipeline's revision stage and its proposal /
# M13 / birth / do-gate / bind / dissolve stages, verbatim logic, parameterized
# only by the registry they act on (bd.run_pipeline builds a fresh one). No new
# thresholds, no target names, no hints: decisions come from the frozen gates.
# ---------------------------------------------------------------------------
def revise_frozen(binding, organs, window_stream, stats):
    """The revision stage over the COMBINED history: every confirmed body's
    own binding evidence is re-checked against the M13 floor in every episode
    ever observed; failing members leave with the evidence that removed them."""
    levels = {o.organ_id: organ_levels(o, window_stream, stats) for o in organs}
    revisions, break_record = [], {}
    for bid in sorted(binding.bodies):
        body = binding.bodies[bid]
        if not body.alive or body.state != "confirmed":
            continue
        remaining, notes, failed_pairs = set(), [], []
        for ref in body.binding_evidence:
            pair = bd._pair_from_ref(ref)
            if pair is None:
                continue
            per_ep = episode_coupling(levels.get(pair[0], {}),
                                      levels.get(pair[1], {}), window_stream)
            break_record[ref] = per_ep
            ok = bool(per_ep) and all(
                (not v["insufficient"]) and v["r"] >= CONFIRM_MIN
                for v in per_ep.values())
            if ok:
                remaining.update(pair)
                notes.append("%s..+%s.. held (combined history)"
                             % (pair[0][4:18], pair[1][4:18]))
            else:
                failed_pairs.append(pair)
                notes.append("%s..+%s.. FAILED (combined history, episodes %s)"
                             % (pair[0][4:18], pair[1][4:18],
                                ",".join(str(e) for e, v
                                         in sorted(per_ep.items())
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
            body.add_evidence("re-affirmed on the combined history: "
                              + " | ".join(notes))
    return {"revisions": revisions, "break_record": break_record}


def propose_bind(binding, organs, stream, stats, do_runner, window_label):
    """The proposal -> M13 -> emergent-birth -> do-gate -> bind -> dissolve
    stages on the frozen registry, with the new-evidence window as the
    discovery window."""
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
                           "directions tested)" % DO_BOUND_MIN], window_label)
        else:
            base = held or held_b
            other = held_b if held is None else held
            members = sorted(set(base.members)
                             | set(other.members if other else [])
                             | {a, b})
            if members != base.members:
                base.members.extend(m for m in members
                                    if m not in base.members)
    interventions, confirmed, gate_refused = [], [], []
    for p in survivors:
        if do_runner is not None:
            entry = interventional_check(p, do_runner(p))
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
    return {"proposals": proposals, "spikes": spikes,
            "m13_refused": m13_refused, "confirmed": confirmed,
            "gate_refused": gate_refused, "interventions": interventions}


# RESTRUCTURE-ENTRY SOURCE SCAN: these are the ONLY functions the restructure
# act runs beyond bd.run_pipeline itself; none may name a latent organ.
RESTRUCTURE_SOURCE = inspect.getsource(revise_frozen) + \
    inspect.getsource(propose_bind) + inspect.getsource(do_directions)


# ---------------------------------------------------------------------------
def run_protocol():
    """Acts 1-4, deterministic, returns everything the gates score."""
    out = {}

    # ---- ACT 1 LEARN: the unmodified pipeline on the freeze window ---------
    freeze = gen_world(N_FREEZE, flip=False)
    pool = OrganPool()
    rep = pool.discover(freeze, "w1")
    organs = rep.organs
    stats = feature_stats(freeze)
    res1 = bd.run_pipeline(
        organs, freeze, freeze, stats, causal_gate=True,
        do_runner=lambda p: do_directions(p, stats, False, N_FREEZE, SEED_DO))
    frozen = res1["binding"]
    frozen.sets = [sorted(b.members) for b in frozen.bodies.values()
                   if b.alive and b.state == "confirmed"]
    frozen.events_at_freeze = len(frozen.ledger.events)
    out["act1"] = {"res": res1, "rep": rep, "organs": organs, "stats": stats,
                   "freeze": freeze, "frozen": frozen,
                   "ledger_counts_at_freeze": dict(frozen.ledger.counts())}
    out["act1"]["decoy_refused"] = [
        bd._sig_features(g["proposal"].pair_key[0]) for g in res1["gate_refused"]]

    # ---- ACT 2 CONTRADICT: new episodes, flip vs no-flip -------------------
    treat_all = gen_world(N_EPISODES, flip=True)
    ctrl_all = gen_world(N_EPISODES, flip=False)
    cut = N_FREEZE * bd.EP_LEN
    treat_new, ctrl_new = treat_all[cut:], ctrl_all[cut:]
    out["act2"] = {
        "treat_all": treat_all, "ctrl_all": ctrl_all,
        "treat_new": treat_new, "ctrl_new": ctrl_new,
        "freeze_identical": [t["events"] for t in treat_all[:cut]]
        == [t["events"] for t in ctrl_all[:cut]],
        "new_changed": [t["events"] for t in treat_new]
        != [t["events"] for t in ctrl_new]}
    # engine-side measurement of the new episodes (no truth): the stale pair's
    # and the new pair's per-episode coupling, for the record and the gates
    lv = {o.organ_id: organ_levels(o, treat_new, stats) for o in organs}
    pairs = {}
    for b in frozen.bodies.values():
        if b.alive and b.state == "confirmed":
            for ref in b.binding_evidence:
                pair = bd._pair_from_ref(ref)
                if pair and pair[0] in lv and pair[1] in lv:
                    pairs[ref] = episode_coupling(lv[pair[0]], lv[pair[1]],
                                                  treat_new)
    out["act2"]["frozen_pair_new_window"] = pairs
    # every organ pair that is NOT already a frozen binding (the engine's
    # discovery problem, stated plainly): best new-window coupling
    frozen_refs = {ref for b in frozen.bodies.values()
                   if b.alive for ref in b.binding_evidence}
    best_new = {}
    for i in range(len(organs)):
        for j in range(i + 1, len(organs)):
            a, b = organs[i], organs[j]
            key = "proposal[%s+%s]" % tuple(sorted([a.organ_id,
                                                    b.organ_id]))
            if key in frozen_refs:
                continue
            per_ep = episode_coupling(lv[a.organ_id], lv[b.organ_id], treat_new)
            valid = [v["r"] for v in per_ep.values() if not v["insufficient"]]
            if valid:
                best_new[key] = {"ids": sorted([a.organ_id, b.organ_id]),
                                 "min": min(valid),
                                 "mean": sum(valid) / len(valid)}
    out["act2"]["unbound_best_new"] = best_new
    out["act2"]["others_identical"] = _surgery_check(
        organs, stats, treat_all, ctrl_all)

    # ---- ACT 3 RESTRUCTURE: the frozen pipeline re-enters ------------------
    combined_t = freeze + treat_new
    rev = revise_frozen(frozen, organs, combined_t, stats)
    pb = propose_bind(frozen, organs, treat_new, stats,
                      lambda p: do_directions(p, stats, True, N_NEW, SEED_DO),
                      "w2")
    out["act3"] = {"rev": rev, "pb": pb, "registry": frozen,
                   "combined": combined_t,
                   "ledger_events": list(frozen.ledger.events)}
    # the automatic M13 demonstration: propose over the FULL combined history
    prop_c, _ = propose(organs, combined_t, stats)
    out["act3"]["combined_m13"] = [
        {"ref": p.ref(), "failing": p.m13_verdict()[1],
         "per_ep": {e: (None if v["insufficient"] else round(v["r"], 3))
                    for e, v in sorted(p.per_episode.items())}}
        for p in prop_c]

    # ---- ACT 4 CONTROL: identical protocol, no flip ------------------------
    frozen_c = bd.run_pipeline(
        organs, freeze, freeze, stats, causal_gate=True,
        do_runner=lambda p: do_directions(p, stats, False, N_FREEZE, SEED_DO)
    )["binding"]
    combined_c = freeze + ctrl_new
    rev_c = revise_frozen(frozen_c, organs, combined_c, stats)
    pb_c = propose_bind(frozen_c, organs, ctrl_new, stats,
                        lambda p: do_directions(p, stats, False, N_NEW,
                                                SEED_DO), "w2")
    out["act4"] = {"rev": rev_c, "pb": pb_c, "registry": frozen_c,
                   "ledger_events": list(frozen_c.ledger.events)}

    # ---- held-out honesty: the removed binding predicts nothing ------------
    w1_levels = {o.organ_id: organ_levels(o, freeze, stats) for o in organs}
    out["stale_lift"] = None
    for rev_i in rev["revisions"]:
        for pair in rev_i["failed_pairs"]:
            out["stale_lift"] = bd.lift_on_window(
                w1_levels.get(pair[0], {}), w1_levels.get(pair[1], {}),
                lv.get(pair[0], {}), lv.get(pair[1], {}))
    return out


# ---------------------------------------------------------------------------
def _latent(feature_ids, fmap):
    return sorted({fmap.get(f, "?") for f in feature_ids})


def main():
    print("=== MORTAR CONTRARIAN - learn, contradict, self-restructure ===")
    print("the owner's test: restructure WITHOUT being told what to change")
    print("world: body_discovery's generator family, T1c split disabled, one "
          "coupling flip at episode %d | freeze = episodes 0-%d, new evidence "
          "= episodes %d-%d | gates frozen at organ_binding values\n"
          % (FLIP_EPISODE, N_FREEZE - 1, N_FREEZE, N_EPISODES - 1))

    o = run_protocol()
    fmap = bd.TRUTH["feature_organ"]
    a1, a2, a3, a4 = o["act1"], o["act2"], o["act3"], o["act4"]
    frozen = a1["frozen"]
    frozen_sets = [frozenset(fmap[f] for m in ms for f in bd._sig_features(m))
                   for ms in frozen.sets]

    # ---------------- act narratives ----------------------------------------
    print("--- ACT 1 LEARN (frozen pipeline, unmodified, on episodes 0-%d) ---"
          % (N_FREEZE - 1))
    print("  organs discovered: %d | proposals: %d | M13 refusals: %d | "
          "gate refusals: %d"
          % (len(a1["organs"]), len(a1["res"]["proposals"]),
             len(a1["res"]["m13_refused"]), len(a1["res"]["gate_refused"])))
    print("  confirmed alive bodies at FREEZE: %s"
          % sorted(sorted(s) for s in frozen_sets))
    print("  ledger at freeze: %s"
          % {k: v for k, v in a1["ledger_counts_at_freeze"].items() if v})
    print()

    print("--- ACT 2 CONTRADICT (the world speaks; nobody tells the engine) ---")
    print("  freeze window identical across variants: %s | new episodes "
          "differ: %s" % (a2["freeze_identical"], a2["new_changed"]))
    for ref, per_ep in sorted(a2["frozen_pair_new_window"].items()):
        rs = {e: (None if v["insufficient"] else round(v["r"], 3))
              for e, v in sorted(per_ep.items())}
        print("  frozen binding %s on the NEW episodes: %s"
              % (ref[9:53], rs))
    top = sorted(a2["unbound_best_new"].items(),
                 key=lambda kv: -kv[1]["mean"])[:3]
    for k, v in top:
        print("  never-bound pair %s best new-window coupling: min %.2f mean "
              "%.2f" % (k[9:53], v["min"], v["mean"]))
    print()

    print("--- ACT 3 RESTRUCTURE (same frozen gates, combined history) ---")
    for rev_i in a3["rev"]["revisions"]:
        print("  revision of %s: %s" % (rev_i["body"].body_id,
                                        " | ".join(rev_i["notes"])))
    for ref, per_ep in sorted(a3["rev"]["break_record"].items()):
        fails = [e for e, v in sorted(per_ep.items())
                 if v["insufficient"] or v["r"] < CONFIRM_MIN]
        print("  M13 re-check %s over ALL episodes: %s" % (
            ref[9:53], "held in every episode" if not fails
            else "broke in %s" % fails))
        if fails:
            print("    per-episode fit record (WHERE it broke):")
            for e, v in sorted(per_ep.items()):
                print("      episode %d: r %s n=%d -> %s"
                      % (e, "insufficient" if v["insufficient"]
                         else "%+.3f" % v["r"], v["n"],
                         "held" if (not v["insufficient"]
                                    and v["r"] >= CONFIRM_MIN) else "FAILED"))
    for p in a3["combined_m13"]:
        if p["failing"]:
            print("  combined-history propose+M13: %s REFUSED, failing "
                  "episodes %s (automatic, no human input)"
                  % (p["ref"][9:53], p["failing"]))
    for e in a3["pb"]["interventions"]:
        pair = e["organs"]
        print("  do-gate on [%s] + [%s]: obs r %+.2f -> effect %+.2f = %s"
              % ("+".join(bd._sig_features(pair[0]))[:16],
                 "+".join(bd._sig_features(pair[1]))[:16],
                 e["obs_coupling"], e["effect"],
                 "BOUND" if e["verdict"] == "bound"
                 else "common-cause, REFUSED"))
    print("  ledger events after the restructure:")
    for e in a3["ledger_events"]:
        what = e["payload"].get("members",
                                e["payload"].get("leaving_member",
                                                 e["payload"].get("reason",
                                                                  "")))
        if isinstance(what, list):
            what = "%s" % sorted(_latent(
                [f for m in what for f in bd._sig_features(m)], fmap))
        extra = e["payload"].get("proposal", "")
        print("    #%d %s %-14s %s %s" % (e["seq"], e["obj"], e["act"],
                                          str(what)[:64],
                                          ("via " + extra[9:53]) if extra
                                          else ""))
    alive = [b for b in a3["registry"].bodies.values() if b.alive]
    for b in sorted(alive, key=lambda x: x.body_id):
        print("  alive body %s members=%s state=%s"
              % (b.body_id,
                 sorted(_latent([f for m in b.members
                                 for f in bd._sig_features(m)], fmap)),
                 b.state))
    print()

    print("--- ACT 4 CONTROL (identical protocol, NO flip) ---")
    print("  control ledger events: %s"
          % [(e["seq"], e["act"]) for e in a4["ledger_events"]
             [a1["frozen"].events_at_freeze:]])
    ctrl_stale = [b for b in a4["registry"].bodies.values()
                  if b.alive and b.state == "confirmed"
                  and frozenset(fmap[f] for m in b.members
                                for f in bd._sig_features(m))
                  == frozenset(("T2a", "T2b"))]
    print("  the counterpart stale body: alive=%s members=%s"
          % (bool(ctrl_stale),
             sorted(_latent([f for m in ctrl_stale[0].members
                             for f in bd._sig_features(m)], fmap))
             if ctrl_stale else "-"))
    print()

    # ---------------- GATES -------------------------------------------------
    print("=== GATES (the result) ===")
    check("ACT1 learn: the unmodified pipeline confirms the freeze-window "
          "bodies (2/2 true bodies) and the gates refuse both decoys",
          len(frozen_sets) == 2 and set(frozen_sets) == set(bd.TRUE_BODIES_W1)
          and len(a1["res"]["gate_refused"]) == 2,
          "bodies %s; gate refusals %d"
          % (sorted(sorted(s) for s in frozen_sets),
             len(a1["res"]["gate_refused"])))

    stale_rs = []
    for ref, per_ep in a2["frozen_pair_new_window"].items():
        vals = [v["r"] for v in per_ep.values() if not v["insufficient"]]
        if not all(v["r"] >= CONFIRM_MIN for v in per_ep.values()):
            stale_rs = vals
    strong = [(k, v) for k, v in a2["unbound_best_new"].items()
              if v["min"] >= COUPLE_EPISODE_MIN]
    check("ACT2 contradict, measured on the stream alone: one frozen binding "
          "fails the confirm floor in EVERY new episode while new coupling "
          "appears among never-bound pairs (>= the coupling floor in every "
          "new episode)",
          bool(stale_rs) and all(r < CONFIRM_MIN for r in stale_rs)
          and len(strong) >= 1
          and all(v["min"] >= COUPLE_EPISODE_MIN
                  for _, v in strong),
          "stale new-window r %s; never-bound pairs clearing the floor: %s"
          % ([round(r, 2) for r in stale_rs],
             [k[9:53] for k, _ in strong]))
    check("ACT2 surgical: freeze window byte-identical across variants and "
          "every non-involved organ's measured levels identical afterwards",
          a2["freeze_identical"] and a2["new_changed"]
          and a2["others_identical"],
          "freeze identical %s, new differ %s, surgery clean %s"
          % (a2["freeze_identical"], a2["new_changed"],
             a2["others_identical"]))

    broke = [(ref, per_ep) for ref, per_ep
             in a3["rev"]["break_record"].items()
             if any(v["insufficient"] or v["r"] < CONFIRM_MIN
                    for v in per_ep.values())]
    check("ACT3 M13 over the FULL combined history: exactly one frozen "
          "binding no longer reproduces every episode, and it breaks in "
          "exactly the new episodes",
          len(broke) == 1
          and set(broke[0][1]) == set(range(N_EPISODES))
          and all(broke[0][1][e]["r"] >= CONFIRM_MIN
                  for e in range(N_FREEZE)
                  if not broke[0][1][e]["insufficient"])
          and all(broke[0][1][e]["r"] < CONFIRM_MIN
                  for e in range(N_FREEZE, N_EPISODES)
                  if not broke[0][1][e]["insufficient"]),
          "broke ref %s in episodes %s"
          % (broke[0][0][9:53] if broke else "-",
             [e for e, v in sorted(broke[0][1].items())
              if v["insufficient"] or v["r"] < CONFIRM_MIN] if broke else []))
    check("ACT3 combined-history propose+M13 also refuses it automatically "
          "(naming the failing episodes, as the M13 law requires)",
          any(p["failing"] == list(range(N_FREEZE, N_EPISODES))
              for p in a3["combined_m13"]),
          "%d combined-history proposal(s) M13-refused"
          % sum(1 for p in a3["combined_m13"] if p["failing"]))

    stale_rev = a3["rev"]["revisions"]
    stale_body_id = stale_rev[0]["body"].body_id if stale_rev else None
    split_ev = [e for e in a3["ledger_events"][frozen.events_at_freeze:]
                if e["act"] in ("body_split", "body_dissolved")
                and e["obj"] == stale_body_id]
    released = True
    for rev_i in stale_rev:
        for m in rev_i["leaving"]:
            holder = a3["registry"].body_of(m)
            if holder is None:
                continue                      # back in Air
            confirmed_refs = [bd._pair_from_ref(r) for r
                              in holder.binding_evidence]
            if not any(pair and m in pair for pair in confirmed_refs):
                released = False              # held with no confirmed evidence
    check("ACT3a restructure, stale half: the dead binding's body is SPLIT "
          "and DISSOLVED on the frozen ledger; every released member leaves "
          "the body and none is held without confirmed binding evidence",
          len(stale_rev) == 1
          and [e["act"] for e in split_ev]
          == ["body_split", "body_dissolved"] and released
          and not a3["registry"].bodies[stale_body_id].alive,
          "body %s events %s, released members %s"
          % (stale_body_id, [(e["seq"], e["act"]) for e in split_ev],
             [sorted(_latent([f for f in bd._sig_features(m)], fmap))
              for rev_i in stale_rev for m in rev_i["leaving"]]))

    new_bound = [e for e in a3["ledger_events"][frozen.events_at_freeze:]
                 if e["act"] == "body_bound"]
    new_entry = None
    for e in a3["pb"]["interventions"]:
        pair_sets = frozenset(
            fmap[f] for org in e["organs"]
            for f in bd._sig_features(org))
        if pair_sets == frozenset((FLIP_CHILD, FLIP_NEW_PARENT)):
            new_entry = e
    grew = [b for b in a3["registry"].bodies.values() if b.alive
            if frozenset(fmap[f] for m in b.members
                         for f in bd._sig_features(m))
            == frozenset(("T1a", "T1b", "T1c", "T2b"))]
    new_ref_hit = new_entry is not None and any(
        e["payload"].get("proposal") == "proposal[%s+%s]"
        % tuple(sorted(new_entry["organs"])) for e in new_bound)
    in_confirmed = any(
        frozenset(fmap[f] for org in p.pair_key for f in bd._sig_features(org))
        == frozenset((FLIP_CHILD, FLIP_NEW_PARENT))
        for p in a3["pb"]["confirmed"])
    check("ACT3b restructure, new half: the never-before-bound pair is "
          "proposed on the new window, M13 holds it there, the do-gate "
          "passes it fresh (effect >= %.2f), and the binding lands on the "
          "ledger" % DO_BOUND_MIN,
          new_entry is not None and new_entry["verdict"] == "bound"
          and new_entry["effect"] >= DO_BOUND_MIN and new_ref_hit
          and in_confirmed
          and len(grew) == 1 and len(grew[0].members) == 4,
          "effect %s, ledger bound-with-new-ref %s, receiving body members %s"
          % ("%+.2f" % new_entry["effect"] if new_entry else "-",
             new_ref_hit,
             sorted(_latent([f for m in grew[0].members
                             for f in bd._sig_features(m)], fmap)) if grew
             else "-"))

    src = RESTRUCTURE_SOURCE.lower()
    named = [n for n in bd.ORGAN_FEATURES if n.lower() in src]
    check("ACT3 zero human naming: the restructure stages take no target and "
          "their source names no latent organ - only the frozen gates decide",
          not named, "latent names found in restructure source: %s"
          % (named or "none"))

    ctrl_counts = a4["registry"].ledger.counts()
    ctrl_frozen_sets = [frozenset(fmap[f] for m in b.members
                                  for f in bd._sig_features(m))
                        for b in a4["registry"].bodies.values()
                        if b.alive and b.state == "confirmed"]
    ctrl_delta = {k: ctrl_counts[k] - a1["ledger_counts_at_freeze"][k]
                  for k in ctrl_counts}
    check("ACT4 control: with no contradiction there is NO restructure - "
          "zero splits, the only born+dissolved body is the gate-refuted "
          "decoy (same as at freeze), the stale body stands confirmed with "
          "both members, and the alive confirmed sets are exactly the "
          "frozen ones",
          ctrl_delta["body_split"] == 0
          and ctrl_delta["body_born"] == 1
          and ctrl_delta["body_dissolved"] == 1
          and bool(ctrl_stale) and len(ctrl_stale[0].members) == 2
          and set(ctrl_frozen_sets) == set(bd.TRUE_BODIES_W1),
          "control act-3 delta %s; alive confirmed %s; stale body alive %s"
          % (ctrl_delta, sorted(sorted(s) for s in ctrl_frozen_sets),
             bool(ctrl_stale)))

    check("LEDGER law: bus.Signal shape, position order, no clocks, both "
          "registries",
          all(set(e) == {"seq", "domain", "obj", "act", "payload"}
              and e["domain"] == "structure"
              for e in a3["ledger_events"] + a4["ledger_events"])
          and [e["seq"] for e in a3["ledger_events"]]
          == list(range(len(a3["ledger_events"])))
          and [e["seq"] for e in a4["ledger_events"]]
          == list(range(len(a4["ledger_events"]))),
          "treatment %d events, control %d events"
          % (len(a3["ledger_events"]), len(a4["ledger_events"])))

    o2 = run_protocol()
    check("DETERMINISM: the whole protocol reruns byte-identical",
          o2["act3"]["registry"].to_json() == a3["registry"].to_json()
          and o2["act4"]["registry"].to_json() == a4["registry"].to_json(),
          "")

    sl = o["stale_lift"]
    check("HONESTY: the removed binding predicts nothing on the new episodes "
          "(held-out lift <= 0.10 z, fitted on the freeze window only)",
          sl is not None and sl["lift"] <= 0.10,
          "removed binding lift %+.3f z (n=%d)"
          % (sl["lift"] if sl else 0.0, sl["n"] if sl else 0))

    n_fail = FAILS.count(False)
    print("\n%s (%d/%d checks)"
          % ("ALL GATES PASS - error-driven restructuring demonstrated"
             if n_fail == 0 else "FAILURES PRESENT",
             len(FAILS) - n_fail, len(FAILS)))
    raise SystemExit(0 if n_fail == 0 else 1)


def _surgery_check(organs, stats, treat_all, ctrl_all):
    """Evaluator-side: the flip is surgical - every organ except the flipped
    child measures identically in both variants across the whole stream."""
    lv_t = {o.organ_id: organ_levels(o, treat_all, stats) for o in organs}
    lv_c = {o.organ_id: organ_levels(o, ctrl_all, stats) for o in organs}
    for o in organs:
        latent = {bd.TRUTH["feature_organ"].get(f, "?") for f in o.features}
        if latent == {FLIP_CHILD}:
            continue
        a, b = lv_t[o.organ_id], lv_c[o.organ_id]
        if set(a) != set(b) or any(abs(a[i] - b[i]) > 1e-9 for i in a):
            return False
    return True


if __name__ == "__main__":
    main()
