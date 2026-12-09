"""MORTAR LIVE - the learning loop on REAL telemetry (the demonstration feed).

The demonstration's lane: run the REAL pipeline (organ_pool -> organ_binding
-> the do-operator common-cause control -> bodies -> world_projection) on the
REAL Lappy telemetry stream (data/observations_live.jsonl, fetched from
aaron@192.168.0.33:mortar/data/), and emit the state a UI panel polls:
organs, bodies, refusals, projection - as discovered, never as invented.

    WORLD -> OBSERVATIONS -> ORGANS -> BODIES -> LANGUAGE -> PROJECTION
                  (this file drives the whole chain on live telemetry)

THE STREAM (measured, not assumed): continuous readings per sample -
    {"seq": int, "readings": {cpu_load, memory_pct, disk_pct, cpu_temp_c},
     "provenance": "observation"}
No labels of any kind: no organ ids, no body ids, no hidden structure. The
engine is told nothing about what the sensors are; the structures in the
feed are DISCOVERED and reported with their measured numbers.

THE ONE DOCUMENTED ADAPTATION (the organs_real.py precedent - adaptation
declared, model class preserved): organ_pool consumes a co-occurrence event
stream; the telemetry is continuous readings. Readings become regime events
by the DECLARED scale-free half-split: feature "<metric>.high" is present on
ticks where the reading sits at/above the record median. Why this rule and
not a tuned threshold:
  - absolute mid-points leave pct metrics with no contrast in this record
    (measured: memory_pct never crosses 50, disk_pct never drops below 77 -
    presence 0% and 100%, no regime to discover);
  - regime HALVES are the only banding whose co-occurrence can physically
    reach organ_pool's 0.60 cohesion floor (any finer banding caps pairwise
    Jaccard at 0.5 by construction - two 10%-presence bands overlap at
    most 1:1, J = 0.10/0.19 < 0.60). Nothing is tuned to produce organs:
    the split point is the record median, and the floor does the judging.
Pre-engine refusal (organs_real INSUFFICIENT_VARIATION precedent, run
BEFORE the mapping): a metric with sd = 0 (cpu_temp_c: constant 20.0 across
all 1929 samples) has no regimes to discover - refused, nothing invented.

THE DO-OPERATOR ON A PASSIVE STREAM (the second documented limit): the
common-cause control needs do-worlds - a world in which an organ is FORCED.
The stream itself declares the fact: every sample carries
provenance="observation" (1929/1929, measured at load). Zero interventions
occurred, so no do-world exists and the control cannot run. The gate's
verdict is therefore refused_no_do_world with do_effect NULL - never a
faked number - and every emergent body dissolves on the canon law
("no binding survived the common-cause control"). Correlation alone never
binds; on a passive sensor stream NOTHING binds. That refusal is the
architecture refusing to invent, and it is the feed's headline.

HONESTY (the demonstration law):
- zero truth leakage: the stream has no hidden labels; every structure in
  the feed is reported AS discovered, with its cohesion / coupling / do
  numbers;
- refusals are shown AS refusals - the most important element of the feed;
- the projection is labeled SIMULATED end to end (world_projection's own
  PROJECTION_LABEL);
- if the real structure is too weak, the feed says so: verdict
  bindings_insufficient, the measured why (which thresholds, which numbers),
  and what data would change it.

CLI: python mortar_live.py [--stream PATH] [--out PATH]
Deterministic per input: no RNG outside world_projection's seeded sampler;
reruns over the same stream write a byte-identical feed.
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path

from organ_pool import OrganPool, COHESION_MIN
from organ_binding import (feature_stats, organ_levels, episode_coupling,
                           propose, DO_BOUND_MIN, CONFIRM_MIN,
                           COUPLE_MEAN_MIN, COUPLE_EPISODE_MIN)
from bodies import BodyRegistry
from world_projection import (StructuralState, project, measure_pair_stats,
                              PROJECTION_LABEL, SEED_PROJ, N_TRAJ, HORIZON)

# -- canon constants (declared, not fit) -------------------------------------
MODEL_VERSION = "mortar-live-v0"
STREAM_LABEL = "live"          # the window name inside every evidence signature
EPISODE_LEN = 60               # ticks per episode: 30 min at the 30 s sampling
                               # law (organs_real.py records dt = 30 s/tick)
VAR_EPS = 1e-12                # sd at/below this is a constant series
FEED_INDENT = 1                # house feed style (bodies.py to_json)

HERE = Path(__file__).resolve().parent
DEFAULT_STREAM = HERE / "data" / "observations_live.jsonl"
DEFAULT_OUT = HERE / "data" / "liveloop_state.json"

FAILS = []


def check(label, cond, detail=""):
    FAILS.append(bool(cond))
    print("  [%s] %s%s" % ("PASS" if cond else "FAIL", label,
                           (" - " + detail) if detail else ""))


# ---------------------------------------------------------------------------
# stream ingestion (the real record; schema validated, nothing repaired)
# ---------------------------------------------------------------------------
def load_stream(path):
    rows = [json.loads(l) for l in
            Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        raise SystemExit("mortar_live: empty stream %s" % path)
    metrics = sorted({k for r in rows for k in r["readings"]})
    provenance = {}
    for r in rows:
        provenance[r["provenance"]] = provenance.get(r["provenance"], 0) + 1
    return rows, metrics, provenance


def pstdev(values):
    n = len(values)
    mu = sum(values) / n
    return math.sqrt(sum((x - mu) ** 2 for x in values) / n)


def pre_engine_refusals(series):
    """Constant series are refused BEFORE the engine runs (the organs_real
    INSUFFICIENT_VARIATION precedent): a constant driver has no regimes to
    discover - none invented."""
    out = []
    for m in sorted(series):
        vs = series[m]
        sd = pstdev(vs)
        if sd <= VAR_EPS:
            out.append({"metric": m, "sd": round(sd, 9),
                        "constant_value": vs[0],
                        "reason": "refused: INSUFFICIENT_VARIATION (sd = 0) - "
                                  "a constant series has no regimes to "
                                  "discover; none invented"})
    return out


def median(values):
    return sorted(values)[len(values) // 2]


def regime_stream(rows, series, varying):
    """The declared mapping: readings -> regime events (see module docstring).
    Returns the tick/event stream organ_pool consumes, plus the mapping's own
    declared description for the feed."""
    medians = {m: median(series[m]) for m in varying}
    stream = []
    for i in range(len(rows)):
        events = [{"feature": "%s.high" % m, "value": series[m][i]}
                  for m in varying if series[m][i] >= medians[m]]
        stream.append({"episode": i // EPISODE_LEN, "events": events})
    mapping = {"rule": "declared scale-free half-split: <metric>.high present "
                      "on ticks at/above the record median (see module "
                      "docstring: absolute mid-points leave pct metrics with "
                      "no contrast; finer banding caps Jaccard at 0.5, below "
                      "the 0.60 cohesion floor)",
               "episode_len_ticks": EPISODE_LEN,
               "split_points": {m: round(medians[m], 6) for m in varying},
               "presence_fraction": {m: round(sum(1 for v in series[m]
                                                  if v >= medians[m])
                                              / len(rows), 6)
                                     for m in varying}}
    return stream, mapping


# ---------------------------------------------------------------------------
# the learning loop (the real pipeline, verbatim where the canon runs)
# ---------------------------------------------------------------------------
def run_loop(stream, provenance, n_samples):
    """organs -> proposals -> M13 -> the do-operator gate -> bodies ->
    world_projection. Returns every stage's measured output for the feed."""
    pool = OrganPool()
    rep = pool.discover(stream, STREAM_LABEL)
    organs = rep.organs
    last_episode = stream[-1]["episode"]

    registry = BodyRegistry()
    stats = feature_stats(stream) if organs else {}
    proposals, spikes, m13_refused, gate_refusals = [], 0, [], []
    if organs:
        proposals, spikes = propose(organs, stream, stats)
        for p in proposals:
            ok, failing, reason = p.m13_verdict()
            if not ok:
                m13_refused.append({"pair": [p.pair_key[0], p.pair_key[1]],
                                    "kind": "m13",
                                    "reason": reason,
                                    "do_effect": None})
                continue
            # emergent bodies are born BEFORE the gate (the states law:
            # emergent -> confirmed | dissolved)
            held_a, held_b = registry.body_of(p.pair_key[0]), \
                registry.body_of(p.pair_key[1])
            if held_a is None and held_b is None:
                registry.birth([p.pair_key[0], p.pair_key[1]], p.ref(),
                               ["coupling >= %.2f in every episode"
                                % CONFIRM_MIN,
                                "pooled do-effect >= %.2f in the do-world"
                                % DO_BOUND_MIN],
                               STREAM_LABEL)
            else:
                base = held_a or held_b
                other = held_b if held_a is None else held_a
                members = sorted(set(base.members)
                                 | set(other.members if other else [])
                                 | {p.pair_key[0], p.pair_key[1]})
                base.members.extend(m for m in members
                                    if m not in base.members)

        # THE GATE. No do-world exists for a passive sensor stream (measured:
        # provenance is "observation" for every sample), so every M13
        # survivor is refused with do_effect NULL - never faked. Verdict
        # != "bound" takes the canon downstream path (emergent dissolves).
        obs_only = provenance.get("observation", 0)
        for p in proposals:
            ok, _f, _r = p.m13_verdict()
            if not ok:
                continue
            entry = {"type": "INTERVENTION", "proposal": p.ref(),
                     "organs": list(p.pair_key), "directions": {},
                     "do_effect": None,
                     "obs_coupling": round(p.mean_coupling, 6),
                     "threshold": DO_BOUND_MIN,
                     "verdict": "refused_no_do_world",
                     "reason": "the do-operator common-cause control has no "
                               "do-world to test in: %d/%d stream samples "
                               "carry provenance=observation (zero "
                               "interventions occurred), so no binding can "
                               "be confirmed - correlation alone never "
                               "binds" % (obs_only, n_samples)}
            gate_refusals.append({"pair": [_sig_features(p.pair_key[0]),
                                           _sig_features(p.pair_key[1])],
                                  "kind": "no_do_world",
                                  "reason": entry["reason"],
                                  "do_effect": None,
                                  "obs_coupling": entry["obs_coupling"]})
        # canon law: emergent bodies with no surviving binding dissolve
        for bid in sorted(registry.bodies):
            body = registry.bodies[bid]
            if body.alive and body.state == "emergent":
                registry.dissolve(body, "no binding survived the common-cause "
                                        "control: the stream affords no "
                                        "do-world (zero interventions) - "
                                        "correlation only")

    # -- world projection (the structural forecast; SIMULATED end to end) ---
    pair_stats = (measure_pair_stats(organs, stream, stats, last_episode)
                  if organs else {})
    refused_pairs = set()
    state = StructuralState.from_registry(
        registry, [o.organ_id for o in organs], pair_stats, refused_pairs,
        last_episode, last_episode + 1)
    proj = project(state, n=N_TRAJ, horizon=HORIZON, seed=SEED_PROJ)
    top = proj.top_events(k=1)
    projection = {"label": PROJECTION_LABEL, "n_trajectories": N_TRAJ,
                  "horizon_steps": HORIZON, "seed": SEED_PROJ,
                  "top_candidate": None, "p_vs_base_rate": None,
                  "mean_consistency": proj.mean_consistency()}
    if top:
        (kind, payload), rate, align = top[0]
        if kind == "bind":
            a, b = payload
            cand = "bind [%s] + [%s]" % (a, b)
        elif kind == "split":
            cand = "split %s (member %s leaves)" % payload
        else:
            cand = "dissolve %s" % payload[0]
        base_state = state.without_refusal_memory()
        blind = project(base_state, n=N_TRAJ, horizon=HORIZON,
                        seed=SEED_PROJ + 2000)
        key = top[0][0]
        projection["top_candidate"] = {"event": cand, "p": round(rate, 6),
                                       "consistency": round(align, 6)}
        projection["p_vs_base_rate"] = {
            "candidate_p": round(rate, 6),
            "base_rate_p": round(blind.rate(key), 6),
            "base_rate_note": "the correlation-only control "
                              "(without_refusal_memory): what a projector "
                              "without the causal gate samples"}

    return {"report": rep, "organs": organs, "registry": registry,
            "proposals": proposals, "spikes": spikes,
            "m13_refused": m13_refused, "gate_refusals": gate_refusals,
            "projection": projection, "state": state, "stats": stats,
            "last_episode": last_episode}


def _sig_features(organ_id):
    """The feature set inside an evidence signature (organ_pool law)."""
    return organ_id[organ_id.index("[") + 1:organ_id.rindex("]")].split("+")


# ---------------------------------------------------------------------------
# the feed (the state a UI panel polls)
# ---------------------------------------------------------------------------
def build_feed(rows, metrics, provenance, loop, series, pre_refusals, mapping):
    rep, organs, registry = loop["report"], loop["organs"], loop["registry"]
    n_obs = provenance.get("observation", 0)
    n_samples = len(rows)

    organs_feed = [{"id": o.organ_id, "features": list(o.features),
                    "cohesion": round(o.cohesion, 6), "alive": True,
                    "support_ticks": o.support, "window": o.window}
                   for o in organs]

    bodies_feed = []
    for bid in sorted(registry.bodies):
        b = registry.bodies[bid]
        bodies_feed.append({
            "id": b.body_id,
            "members": list(b.members),
            "member_features": sorted({f for m in b.members
                                       for f in _sig_features(m)}),
            "state": b.state,
            "evidence_summary": " | ".join(b.evidence[-2:]) or "-",
            "alive": b.alive})

    refusals = []
    for r in rep.refused:
        refusals.append({"pair": list(r["features"]),
                         "kind": "cohesion_floor",
                         "reason": r["reason"],
                         "do_effect": None,
                         "cohesion": r["cohesion"],
                         "floor": COHESION_MIN})
    refusals.extend(loop["m13_refused"])
    refusals.extend(loop["gate_refusals"])
    if not loop["gate_refusals"]:
        # the stream-level gate fact stands even with no proposals: no
        # binding could have been confirmed on this record
        refusals.append({
            "pair": None, "kind": "no_do_world",
            "reason": "the do-operator common-cause control has no do-world "
                      "to test in: %d/%d stream samples carry "
                      "provenance=observation (zero interventions), so no "
                      "binding could be confirmed - correlation alone never "
                      "binds" % (n_obs, n_samples),
            "do_effect": None})

    # the honest-state verdict: measured why + what data would change it
    best_cohesion = (max((r["cohesion"] for r in rep.refused), default=None)
                     if rep.refused else None)
    raw_corr = {}
    for i, a in enumerate(sorted(series)):
        for b in sorted(series)[i + 1:]:
            va, vb = series[a], series[b]
            n = min(len(va), len(vb))
            raw_corr["%s x %s" % (a, b)] = round(_pearson(va[:n], vb[:n]), 6)
    honest = {
        "verdict": "bindings_insufficient" if not bodies_feed
                   else "bodies_bound",
        "organs_discovered": len(organs),
        "bodies_alive": sum(1 for b in bodies_feed if b["alive"]),
        "why": {
            "cohesion_floor": COHESION_MIN,
            "best_measured_cohesion": best_cohesion,
            "best_measured_gap": (round(COHESION_MIN - best_cohesion, 6)
                                  if best_cohesion is not None else None),
            "proposal_floors": {"coupled_episode_r": COUPLE_EPISODE_MIN,
                                "mean_r": COUPLE_MEAN_MIN,
                                "m13_confirm_r": CONFIRM_MIN,
                                "co_ticks_per_episode": 12},
            "refusal_groups": rep.refused,
            "raw_correlations": raw_corr,
            "mapping": mapping,
            "no_intervention_channel": "%d/%d samples provenance=observation"
                                       % (n_obs, n_samples)},
        "what_would_change_it": [
            "organs: a record in which two sensors enter the same regime "
            "together on >= 60%% of ticks (pairwise Jaccard >= %.2f, support "
            ">= 8) - e.g. a co-scheduled workload pair whose load and memory "
            "regimes fire together; the current best measured cohesion is "
            "%.3f" % (COHESION_MIN, best_cohesion if best_cohesion is not None
                      else 0.0),
            "bindings: episode structure whose coupling clears r >= %.2f in "
            "EVERY episode (the M13 law); the current record shows no "
            "organ-grade co-movement to couple in the first place"
            % CONFIRM_MIN,
            "confirmation: samples with provenance=intervention - do-episodes "
            "the common-cause control could test in; this stream declares "
            "zero interventions, so nothing can be confirmed on it"],
        "pre_engine_refusals": pre_refusals,
    }

    counts = {"organs": len(organs_feed), "bodies": len(bodies_feed),
              "refusals": len(refusals),
              "ledger_events": len(registry.ledger.events)}

    return {
        "model_version": MODEL_VERSION,
        "samples": n_samples,
        "as_of": loop["last_episode"],
        "as_of_seq": rows[-1]["seq"],
        "metrics": sorted(metrics),
        "mapping": mapping,
        "organs": organs_feed,
        "bodies": bodies_feed,
        "refusals": refusals,
        "projection": loop["projection"],
        "counts": counts,
        "honest_state": honest,
    }


def _pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sx = math.sqrt(sum((a - mx) ** 2 for a in xs))
    sy = math.sqrt(sum((b - my) ** 2 for b in ys))
    if sx <= 0.0 or sy <= 0.0:
        return 0.0
    return sxy / (sx * sy)


def feed_text(feed):
    """The exact bytes a rerun must reproduce (sort_keys, house indent)."""
    return json.dumps(feed, indent=FEED_INDENT, sort_keys=True) + "\n"


def write_feed(feed, out_path):
    """Atomic temp + rename (the bodies.py persistence precedent)."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(feed_text(feed), encoding="utf-8")
    os.replace(tmp, out)
    return out


# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="MORTAR LIVE - the learning loop on real telemetry")
    ap.add_argument("--stream", default=str(DEFAULT_STREAM),
                    help="the telemetry jsonl to read")
    ap.add_argument("--out", default=str(DEFAULT_OUT),
                    help="the pollable state feed to write")
    args = ap.parse_args(argv)

    print("=== MORTAR LIVE - the learning loop on REAL telemetry ===")
    print("contract: discovery first, refusals as refusals, projection "
          "SIMULATED - the stream has no hidden labels, nothing is invented\n")

    rows, metrics, provenance = load_stream(args.stream)
    series = {m: [float(r["readings"][m]) for r in rows] for m in metrics}
    n_samples = len(rows)
    seqs = [r["seq"] for r in rows]
    gaps = sum(1 for a, b in zip(seqs, seqs[1:]) if b != a + 1)
    print("stream: %s" % args.stream)
    print("  %d real samples, seq %d..%d (%d discontinuity), metrics %s"
          % (n_samples, seqs[0], seqs[-1], gaps, ", ".join(sorted(metrics))))
    print("  provenance: %s" % ", ".join("%s=%d" % (k, v)
                                         for k, v in sorted(provenance.items())))

    pre_ref = pre_engine_refusals(series)
    varying = [m for m in sorted(series)
               if m not in {r["metric"] for r in pre_ref}]
    for r in pre_ref:
        print("  PRE-ENGINE REFUSAL %s: %s" % (r["metric"], r["reason"]))

    stream, mapping = regime_stream(rows, series, varying)
    loop = run_loop(stream, provenance, n_samples)
    feed = build_feed(rows, metrics, provenance, loop, series, pre_ref,
                      mapping)

    # ---------------- the human summary ------------------------------------
    print("\n--- 1. ORGANS discovered from the unlabeled regime stream ---")
    if loop["organs"]:
        for o in loop["organs"]:
            print("  %s cohesion %.3f support %d ticks"
                  % (o.organ_id, o.cohesion, o.support))
    else:
        print("  none: every measured co-regime structure sits below the "
              "%.2f cohesion floor" % COHESION_MIN)
    for r in loop["report"].refused:
        print("  REFUSED [%s] cohesion %.3f - %s"
              % (",".join(r["features"]), r["cohesion"], r["reason"]))

    print("\n--- 2. BINDINGS proposed / refused ---")
    if loop["proposals"]:
        for p in loop["proposals"]:
            ok, failing, _ = p.m13_verdict()
            print("  %s + %s mean r %+.3f -> %s"
                  % (_sig_features(p.pair_key[0]), _sig_features(p.pair_key[1]),
                     p.mean_coupling,
                     "M13 held" if ok else "M13 REFUSED (episodes %s)"
                     % sorted(failing)))
    else:
        print("  none: %d organs in Air cannot propose (%d single-episode "
              "spike(s) rejected at proposal stage)"
              % (len(loop["organs"]), loop["spikes"]))
    for r in feed["refusals"]:
        print("  REFUSAL [%s] %s: %s" % (r.get("kind"), r.get("pair"),
                                         r["reason"][:100]))

    print("\n--- 3. BODIES on the structure ledger ---")
    if feed["bodies"]:
        for b in feed["bodies"]:
            print("  %s members=%d state=%s evidence: %s"
                  % (b["id"], len(b["members"]), b["state"],
                     b["evidence_summary"][:80]))
    else:
        print("  none: no proposal survived, so nothing was born - "
              "%d ledger events" % feed["counts"]["ledger_events"])

    print("\n--- 4. PROJECTION (the structural forecast) ---")
    p = feed["projection"]
    print("  [SIMULATED] %d trajectories x %d steps (seed %d)"
          % (p["n_trajectories"], p["horizon_steps"], p["seed"]))
    if p["top_candidate"]:
        print("  top sampled event: %s at p=%.3f (base rate %.3f)"
              % (p["top_candidate"]["event"], p["top_candidate"]["p"],
                 (p["p_vs_base_rate"] or {}).get("base_rate_p", -1)))
    else:
        print("  no structural future sampled: the pool holds %d organs to "
              "bind - an empty Air projects an empty Air" % len(loop["organs"]))

    print("\n--- HONEST VERDICT: %s ---" % feed["honest_state"]["verdict"])
    why = feed["honest_state"]["why"]
    print("  best measured cohesion %.3f vs floor %.2f (gap %.3f); "
          "floors: episode-r >= %.2f, mean-r >= %.2f, m13 >= %.2f"
          % (why["best_measured_cohesion"], why["cohesion_floor"],
             why["best_measured_gap"],
             why["proposal_floors"]["coupled_episode_r"],
             why["proposal_floors"]["mean_r"],
             why["proposal_floors"]["m13_confirm_r"]))
    for w in feed["honest_state"]["what_would_change_it"]:
        print("  would change it: %s" % w[:110])

    out = write_feed(feed, args.out)
    print("\nfeed: %s (%d bytes) - keys a panel polls: as_of, organs, "
          "bodies, refusals, projection{label=%s}, counts"
          % (out, out.stat().st_size, feed["projection"]["label"]))

    # ---------------- checks -----------------------------------------------
    print("\n--- checks ---")
    check("the stream is the real record and declares its own intervention "
          "channel (all samples provenance=observation: zero do-worlds)",
          provenance.get("observation", 0) == n_samples
          and set(provenance) == {"observation"},
          str(provenance))
    check("constant series refused BEFORE the engine (nothing invented from "
          "a flat line)", all(r["metric"] == "cpu_temp_c" for r in pre_ref)
          and len(pre_ref) >= 1,
          "; ".join(r["metric"] for r in pre_ref))
    check("the mapping is declared, not tuned: split points are the record "
          "medians and the feed carries them",
          feed["mapping"]["split_points"] == {
              m: round(median(series[m]), 6) for m in varying},
          str(feed["mapping"]["split_points"]))
    check("organ_pool ran verbatim: the feed's cohesion refusal IS the "
          "DiscoveryReport's (features, cohesion, reason)",
          feed["refusals"] and feed["refusals"][0]["pair"]
          == loop["report"].refused[0]["features"]
          and feed["refusals"][0]["cohesion"]
          == loop["report"].refused[0]["cohesion"],
          "cohesion %.6f vs floor %.2f"
          % (loop["report"].refused[0]["cohesion"], COHESION_MIN))
    check("the honest chain: zero organs -> zero proposals -> zero bodies "
          "-> zero ledger events (the architecture refusing to invent)",
          not loop["organs"] and not loop["proposals"]
          and not feed["bodies"] and feed["counts"]["ledger_events"] == 0
          and feed["honest_state"]["verdict"] == "bindings_insufficient",
          "organs=%d proposals=%d bodies=%d ledger=%d"
          % (feed["counts"]["organs"], len(loop["proposals"]),
             feed["counts"]["bodies"], feed["counts"]["ledger_events"]))
    check("every refusal carries do_effect NULL (never a faked number)",
          all(r["do_effect"] is None for r in feed["refusals"]),
          "%d refusals" % len(feed["refusals"]))
    check("the projection is labeled SIMULATED end to end",
          feed["projection"]["label"] == PROJECTION_LABEL)
    check("the feed carries the panel schema (as_of, organs, bodies, "
          "refusals, projection, counts)",
          all(k in feed for k in ("as_of", "organs", "bodies", "refusals",
                                  "projection", "counts"))
          and set(feed["counts"]) == {"organs", "bodies", "refusals",
                                      "ledger_events"})
    check("no clocks anywhere in the feed (the time law: position, not "
          "wall-clock)", not any(k in feed_text(feed)
                                 for k in ('"ts"', '"time"')))
    rebuild = build_feed(rows, metrics, provenance,
                         run_loop(stream, provenance, n_samples),
                         series, pre_ref, mapping)
    check("deterministic: a full rerun over the same stream reproduces the "
          "feed byte-for-byte", feed_text(rebuild) == feed_text(feed))

    n_fail = FAILS.count(False)
    print("\n%s (%d/%d checks)" % ("ALL CHECKS PASS" if n_fail == 0
                                   else "FAILURES PRESENT",
                                   len(FAILS) - n_fail, len(FAILS)))
    raise SystemExit(0 if n_fail == 0 else 1)


if __name__ == "__main__":
    main()
