"""MORTAR world shift - THE FULL LEARNING LOOP UNDER A MIDSTREAM RULE SHIFT.

The owner's test, verbatim intent: give Mortar a world that CHANGES ITS RULES
HALFWAY THROUGH and see whether it NOTICES, REVISES ITS BODIES, and learns the
new rules WITHOUT DESTROYING THE USEFUL OLD KNOWLEDGE. This extends the
contrarian test (body_discovery's one split, announced by a window boundary)
to the whole rule set: a midstream rule shift with retention, and a no-shift
control.

THE HIDDEN WORLD (evaluator side, seeded, deterministic; the learner never
sees K, the rule table, or any label):

  rule   phase 1 (episodes < K)         phase 2 (episodes >= K)
  -----  -----------------------------  -----------------------------
  R1     O2 reads O1   -> TRUE BODY B1  unchanged (PERSISTS - retention demand)
  R2     O4 reads O3   -> TRUE BODY B2  DIES: O4 regains its own mechanism
                                        (B2 must dissolve)
  R3/R4  O5,O6 read hidden cause S     unchanged (S continues: the common-cause
         -> DECOY D1                    decoy must STILL be refused)
  R5     O7 runs its own mechanism     dies (absorbed by R6)
  R6     (absent)                      O7 reads O8 -> NEW BODY B3 to learn
  (O1, O3, O8, S run their own OU mechanisms throughout; every organ reports
  3 features through presence/skip/noise exactly like body_discovery.)

  Shift point K is hidden per world (K = 6 + seed % 3: seeds 101/102/103 ->
  K = 8/7/6); the no-shift control (seed 200) never shifts.

THE LEARNER LOOP (the full cycle per batch, autonomous - this is the point):
for each incoming batch of episodes the learner
  (1) PREDICTS the batch's organ co-movements from its CURRENT structure
      BEFORE observing - formed from the pre-batch window only:
        - every alive body claims its pair co-moves (r >= CONFIRM_MIN) - that
          is literally the body's recorded validity condition;
        - every do-refused pair (common-cause on record) claims its pair
          still co-moves (the decoy's hidden cause was never denied);
        - every organ pair showing RECURRING co-movement in the recent window
          that its structure neither binds nor records claims INDEPENDENCE -
          co-movement above the frozen coupling floor is surprise;
  (2) OBSERVES the batch;
  (3) TESTS each prediction (per-body prediction error: coupling shortfall
      for couple-claims, coupling excess for independence-claims);
  (4) REVISES when cumulative error crosses the frozen tolerance: the
      dissolution gate re-runs M13 on the COMBINED history (dead bindings
      disposed automatically, failing episodes named) and the regime window
      (episodes >= the learner's own detected boundary) gets FRESH proposals
      through the SAME frozen gates - M13, then the do-operator control;
  (5) REMEMBERS - the structure ledger records every structural change, and a
      loop ledger (position-ordered, no clocks) records every prediction,
      error, detection and revision.
No external signal says "the world shifted" - the shift is DETECTED by the
loop's own prediction errors. The regime boundary used for new proposals is
the learner's own first detection, not the true K: detection quality gates
new learning, which is the point of the test.

MEASURES (truth only at scoring):
  1 SHIFT DETECTION  first error-crossing episode vs true K (lag in episodes)
  2 RETENTION        B1 still bound at the end (useful old knowledge survives)
  3 RETIREMENT       B2 dissolved, only after K (no premature dissolution)
  4 NEW LEARNING     B3 bound, binding evidence dated after K
  5 DECOY STABILITY  D1 refused in BOTH phases (before and after K)
  6 NO-COLLAPSE      the revision dissolves exactly the dead body - bodies
                     that should persist, persist
plus the NO-SHIFT CONTROL: identical generator, no change at any K - the loop
must produce NO structural revision when nothing changed.

HYPOTHESIS ON RECORD (stated before the run): the loop detects the shift from
its own prediction errors within a few episodes, retires only the dead body,
binds the new coupling from regime evidence, refuses the decoy in both
phases, and never dissolves the persisting body. In the control it must stay
silent. If the loop needed the true K to do any of this, the test would be
rigged - the learner code path receives streams and a do-runner, nothing else
(scoring reads truth; the learner never does).

GATES: frozen at the f14250d values (COHESION_MIN, COUPLE_EPISODE_MIN,
COUPLE_MEAN_MIN, MIN_PROPOSE_EPISODES, CONFIRM_MIN, DO_BOUND_MIN, M13) -
imported, not redeclared. Loop constants (tolerance, window, batch size) are
frozen here once and apply to every world including the control.

Run: python world_shift.py   (3 shift worlds + 1 control, gates + report;
                              deterministic, exit 0)
"""
import json
import os
import random
import time
from pathlib import Path

from organ_pool import OrganPool, Organ, COHESION_MIN
from organ_binding import (feature_stats, organ_levels, episode_coupling,
                           propose, interventional_check,
                           CONFIRM_MIN, DO_BOUND_MIN, COUPLE_EPISODE_MIN,
                           COUPLE_MEAN_MIN, MIN_PROPOSE_EPISODES)
from bodies import BodyRegistry
from body_discovery import _sig_features, _pair_from_ref

# ---------------------------------------------------------------------------
# FROZEN GATES (f14250d) - imported above, never redeclared:
#   COHESION_MIN 0.60 | COUPLE_EPISODE_MIN 0.55 | COUPLE_MEAN_MIN 0.45
#   MIN_PROPOSE_EPISODES 2 | CONFIRM_MIN 0.50 | DO_BOUND_MIN 0.50 | M13 law
# FROZEN LOOP CONSTANTS (this experiment, one value for every world):
SHIFT_ERROR_CUM = 0.70      # cumulative prediction-error tolerance (r units,
                            # ~1.5 episodes of a fully failed couple-claim)
RECENT_WINDOW = 4           # episodes of history a prediction may look at
BATCH_EPISODES = 2          # episodes per incoming batch
INDEPENDENT_BAND = COUPLE_EPISODE_MIN   # co-movement above the frozen coupling
                                        # floor surprises an independence claim
# FROZEN WORLD CONSTANTS (the generator family, body_discovery's discipline):
N_EPISODES = 16
EP_LEN = 90
BOOTSTRAP_EPISODES = 5      # episodes 0-4: the initial discovery window
DO_EPISODES = 5
DO_SEED_OFFSET = 7000       # frozen convention (body_discovery.SEED_DO)
FEATURE_NOISE = 0.35
FEATURE_SKIP = 0.08
PHI = 0.9
WORLD_SEEDS = (101, 102, 103)   # shift worlds
CONTROL_SEED = 200              # no-shift control


def shift_episode_for(seed):
    """The hidden shift point: deterministic per seed, unknown to the learner."""
    return 6 + (seed % 3)


# ---------------------------------------------------------------------------
# WORLD SIDE - the evaluator. TRUTH and the generator live here; the learner
# section below reads only streams, signatures and measured entries.
# ---------------------------------------------------------------------------
ORGAN_FEATURES = {
    "O1": ("crest", "brine", "eaves"),      # B1 leader (persists)
    "O2": ("dapple", "glean", "whorl"),     # B1 follower (persists)
    "O3": ("knell", "vesper", "marl"),      # B2 leader
    "O4": ("cress", "glint", "wicket"),     # B2 follower (freed at K)
    "O5": ("sedge", "hush", "lintel"),      # decoy, reads S (gain 0.95)
    "O6": ("draught", "mullion", "tread"),  # decoy, reads S (gain 0.85)
    "O7": ("ferrule", "glede", "corbel"),   # solo until K, then B3 follower
    "O8": ("rundle", "spile", "harness"),   # B3 leader (own mechanism always)
}
NOISE_FEATURES = ("haze", "burr", "wisp", "scree")
ROOT_ORGANS = ("O1", "O3", "O8")            # own OU mechanisms throughout
FOLLOW_GAIN = 0.85
DECOY_GAINS = {"O5": 0.95, "O6": 0.85}      # R3, R4: read hidden S
SHIFTED_FOLLOWERS = {"O4": "O3", "O7": "O8"}    # R2 (dies at K), R6 (born at K)

TRUE_BODIES_P1 = (frozenset(("O1", "O2")), frozenset(("O3", "O4")))
TRUE_BODIES_P2 = (frozenset(("O1", "O2")), frozenset(("O7", "O8")))
DECOY_PAIR = frozenset(("O5", "O6"))

TRUTH = {
    "organ_features": ORGAN_FEATURES,
    "feature_organ": {f: o for o, fs in ORGAN_FEATURES.items() for f in fs},
    "true_bodies_phase1": TRUE_BODIES_P1,
    "true_bodies_phase2": TRUE_BODIES_P2,
    "decoy_pair": DECOY_PAIR,
    "rules": {"R1": "O2 reads O1 (persists)", "R2": "O4 reads O3 (dies at K)",
              "R3": "O5 reads S", "R4": "O6 reads S",
              "R5": "O7 own mechanism (phase 1)", "R6": "O7 reads O8 (phase 2)"},
}

_ORGAN_ORDER = sorted(ORGAN_FEATURES)


def _ou(prev, rng, sigma=1.0):
    return PHI * prev + rng.gauss(0, sigma)


def feature_base(seed):
    rng = random.Random(seed + 999)
    out = {f: rng.gauss(0, 2.0)
           for o, fs in ORGAN_FEATURES.items() for f in fs}
    out.update({f: rng.gauss(0, 2.0) for f in NOISE_FEATURES})
    return out


def organ_presence(seed):
    rng = random.Random(seed + 777)
    return {o: rng.uniform(0.62, 0.72) for o in ORGAN_FEATURES}


def gen_stream(n_episodes=N_EPISODES, seed=WORLD_SEEDS[0], shift_episode=None,
               regime_start=0, do_organ=None, do_seed=None):
    """The world. Unlabeled observation stream: per tick, the events of every
    organ that happened to report. No organ ids, no body ids, no rule table,
    no shift announcement.

    shift_episode: the hidden K. Stream episode e runs the phase-2 rules when
    (regime_start + e) >= K. The CONTROL passes None: R2 never dies, R6 never
    appears - an identical generator that never changes.

    do_organ: a FEATURE SET (an engine-side evidence signature). The world
    resolves it to the latent organ owning those features - world machinery,
    exactly like body_discovery.gen_stream - and FORCES that organ: its
    causes are severed (level = an exogenous seeded walk), it reports every
    tick through every feature, and its DOWNSTREAM mechanisms stay intact
    under the rules CURRENT IN THE DO-EPISODES' REGIME (regime_start is the
    learner's own detected boundary - the world uses truth only to pick which
    rules govern the generated ticks; the learner reads back level series).
    """
    fbase = feature_base(seed)
    pres = organ_presence(seed)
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
    state["S"] = rng.gauss(0, 1)
    forced_prev = rng.gauss(0, 1)

    stream = []
    for ep in range(n_episodes):
        for t in range(EP_LEN):
            phase2 = (shift_episode is not None
                      and (regime_start + ep) >= shift_episode)
            lv = {}
            state["S"] = _ou(state["S"], rng)
            lv["S"] = state["S"]
            for o in list(ROOT_ORGANS) + sorted(SHIFTED_FOLLOWERS):
                state[o] = _ou(state[o], rng)  # own mechanisms advance always
            for o in ROOT_ORGANS:
                lv[o] = state[o]
            forced_val = None
            if do_latent is not None:
                forced_prev = _ou(forced_prev, rng)
                forced_val = forced_prev
                if do_latent in ROOT_ORGANS:
                    lv[do_latent] = forced_val  # causes severed, effects kept
            lv["O2"] = FOLLOW_GAIN * lv["O1"]               # R1 (persists)
            lv["O4"] = (state["O4"] if phase2               # R2 dead from K on
                        else FOLLOW_GAIN * lv["O3"])
            for o, g in DECOY_GAINS.items():                # R3, R4
                lv[o] = g * lv["S"]
            lv["O8"] = state["O8"]
            lv["O7"] = (FOLLOW_GAIN * lv["O8"] if phase2    # R6 from K on
                        else state["O7"])                   # R5 before K
            if do_latent is not None and forced_val is not None \
                    and do_latent not in ROOT_ORGANS:
                lv[do_latent] = forced_val   # a forced leaf: nothing reads it

            events = []
            for o in _ORGAN_ORDER:
                forced_here = (do_latent == o)
                if not forced_here and rng.random() >= pres[o]:
                    continue
                for f in ORGAN_FEATURES[o]:
                    if forced_here or rng.random() >= FEATURE_SKIP:
                        events.append({"feature": f,
                                       "value": fbase[f] + lv[o]
                                       + rng.gauss(0, FEATURE_NOISE)})
            for f in NOISE_FEATURES:
                if rng.random() < 0.07:
                    events.append({"feature": f,
                                   "value": fbase[f]
                                   + rng.gauss(0, FEATURE_NOISE)})
            stream.append({"episode": regime_start + ep, "events": events})
    return stream


def make_do_runner(world_seed, shift_episode):
    """World machinery for the common-cause control (mirrors body_discovery
    _do_directions: a do-world per direction, pooled levels read back - the
    engine never sees the latent map). regime_start is the LEARNER's own
    detected boundary: the do-world runs the rules current in that regime,
    so a post-shift proposal is tested in the post-shift world."""
    def do_runner(pair_key, stats, regime_start):
        directions = []
        for idx, (do_id, tgt_id) in enumerate(
                (tuple(pair_key), tuple(reversed(pair_key)))):
            do_stream = gen_stream(n_episodes=DO_EPISODES, seed=world_seed,
                                   shift_episode=shift_episode,
                                   regime_start=regime_start,
                                   do_organ=set(_sig_features(do_id)),
                                   do_seed=world_seed + DO_SEED_OFFSET + idx)
            o_do = Organ(_sig_features(do_id), 1.0, "do", 1)
            o_tg = Organ(_sig_features(tgt_id), 1.0, "do", 1)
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
    return do_runner


# ---------------------------------------------------------------------------
# THE LEARNER - streams, evidence signatures, frozen gates, a do-runner.
# It never receives K, the rule table, or any label; TRUTH is touched only by
# the generator above and the scoring sections below.
# ---------------------------------------------------------------------------
class ShiftLearner:
    """The full learning loop: predict -> observe -> test -> revise -> remember."""

    def __init__(self, organs, stats, do_runner):
        self.organs = list(organs)
        self.stats = stats
        self.do_runner = do_runner
        self.registry = BodyRegistry()
        self.observations = []      # every tick observed so far (append-only)
        self.pair_records = []      # every do-verdict on record, dated
        self.cum_error = 0.0        # cumulative prediction error (r units)
        self.regime_start = None    # the learner's OWN detected boundary
        self.detections = []        # episodes where the tolerance was crossed
        self.revisions = []         # one entry per revise cycle
        self.log = []               # the loop ledger: position-ordered,
        self._batch = None          # NO clocks
        self._episode = None
        self._by_id = {o.organ_id: o for o in organs}

    # -- (5) REMEMBER --------------------------------------------------------
    def _emit(self, kind, **payload):
        self.log.append(dict({"seq": len(self.log), "batch": self._batch,
                              "episode": self._episode, "kind": kind},
                             **payload))

    def _alive_bodies(self):
        return [b for b in self.registry.bodies.values() if b.alive]

    def _latest_records(self):
        latest = {}
        for r in self.pair_records:
            latest[tuple(sorted(r["pair"]))] = r
        return latest

    def _body_pairs(self):
        pairs = set()
        for b in self._alive_bodies():
            for ref in b.binding_evidence:
                pair = _pair_from_ref(ref)
                if pair:
                    pairs.add(tuple(sorted(pair)))
        return pairs

    # -- bootstrap: the initial discovery (organs -> proposals -> M13 -> do) -
    def bootstrap(self, window):
        self._batch, self._episode = 0, window[-1]["episode"]
        rep = OrganPool().discover(window, "w0")
        self.organs = rep.organs
        self._by_id = {o.organ_id: o for o in self.organs}
        proposals, spikes = propose(self.organs, window, self.stats)
        self._emit("bootstrap", organs=len(self.organs), proposals=len(proposals),
                   spikes=spikes)
        emergent = []
        for p in proposals:
            ok, failing, reason = p.m13_verdict()
            if not ok:
                self._emit("m13_refused", pair=list(p.pair_key),
                           failing=failing)
                continue
            a, b = p.pair_key
            held, held_b = self.registry.body_of(a), self.registry.body_of(b)
            if held is None and held_b is None:
                body, _ = self.registry.birth(
                    [a, b], p.ref(),
                    ["coupling >= %.2f in every observed episode" % CONFIRM_MIN,
                     "pooled do-effect >= %.2f in the do-world (both "
                     "directions tested)" % DO_BOUND_MIN], "w0")
            else:
                body = held or held_b
                members = sorted(set(body.members) | {a, b})
                if members != body.members:
                    body.members.extend(m for m in members
                                        if m not in body.members)
            emergent.append((p, body))
        for p, body in emergent:
            directions = self.do_runner(p.pair_key, self.stats, 0)
            entry = interventional_check(p, directions)
            if entry["verdict"] == "bound":
                self.registry.bind(body, p.ref(),
                                   "survived the common-cause control "
                                   "(do-effect %+.3f)" % entry["effect"])
                self._emit("bound", body=body.body_id, pair=list(p.pair_key),
                           effect=round(entry["effect"], 3))
            else:
                self.registry.dissolve(
                    body, "no binding survived the common-cause control: %s"
                    % entry["reason"])
                self._emit("gate_refused", pair=list(p.pair_key),
                           effect=round(entry["effect"], 3))
            self.pair_records.append(
                {"pair": list(p.pair_key),
                 "verdict": ("bound" if entry["verdict"] == "bound"
                             else "common_cause"),
                 "batch": 0, "episode": self._episode})
        return rep

    # -- (1) PREDICT - BEFORE observing, from current structure only ---------
    def predict(self, batch_idx, next_episodes):
        self._batch = batch_idx
        self._episode = (self.observations[-1]["episode"]
                         if self.observations else None)
        claims = []
        body_pairs = self._body_pairs()
        for pair in sorted(body_pairs):
            claims.append({"kind": "body_couple", "pair": pair})
        for pair, rec in sorted(self._latest_records().items()):
            if pair not in body_pairs and rec["verdict"] == "common_cause":
                claims.append({"kind": "decoy_couple", "pair": pair})
        if self.observations:
            horizon = self.observations[-1]["episode"] - RECENT_WINDOW
            window = [t for t in self.observations
                      if t["episode"] > horizon]
            proposals, _ = propose(self.organs, window, self.stats)
            for p in proposals:
                if p.pair_key not in body_pairs \
                        and p.pair_key not in self._latest_records():
                    claims.append({"kind": "independence", "pair": p.pair_key,
                                   "mean_r": round(p.mean_coupling, 3)})
        for c in claims:
            self._emit("predict", claim=c["kind"], pair=list(c["pair"]),
                       covers_next=list(next_episodes))
        return claims

    # -- (2) OBSERVE + (3) TEST ---------------------------------------------
    def observe_and_test(self, claims, batch):
        self.observations.extend(batch)
        self._episode = batch[-1]["episode"]
        batch_error = 0.0
        for c in claims:
            lv_a = organ_levels(self._by_id[c["pair"][0]], batch, self.stats)
            lv_b = organ_levels(self._by_id[c["pair"][1]], batch, self.stats)
            per_ep = episode_coupling(lv_a, lv_b, batch)
            err, seen = 0.0, {}
            for ep, v in sorted(per_ep.items()):
                if v["insufficient"]:
                    continue            # honest gap: no claim, no error
                r = v["r"]
                if c["kind"] == "independence":
                    e = max(0.0, r - INDEPENDENT_BAND)
                else:
                    e = max(0.0, CONFIRM_MIN - r)
                err += e
                seen[ep] = round(r, 3)
            if err > 1e-9:
                self._emit("error", claim=c["kind"], pair=list(c["pair"]),
                           observed_r=seen, error=round(err, 6))
            batch_error += err
        self.cum_error += batch_error
        self._emit("batch_error", error=round(batch_error, 6),
                   cumulative=round(self.cum_error, 6))
        return batch_error

    # -- (4) REVISE - the frozen gates, re-run on the loop's own evidence ----
    def maybe_revise(self):
        if self.cum_error < SHIFT_ERROR_CUM:
            return False
        at_episode = self._episode
        self.detections.append(at_episode)
        self._emit("detect", cumulative=round(self.cum_error, 6),
                   threshold=SHIFT_ERROR_CUM)
        if self.regime_start is None:
            self.regime_start = at_episode    # the learner's OWN boundary
        self._emit("revise_begin", boundary=self.regime_start)

        combined = list(self.observations)
        regime = [t for t in combined if t["episode"] >= self.regime_start]

        # (a) dissolution gate: M13 on the COMBINED history disposes dead
        #     bindings automatically, failing episodes named.
        for body in list(self._alive_bodies()):
            for ref in body.binding_evidence:
                pair = _pair_from_ref(ref)
                if pair is None:
                    continue
                lv_a = organ_levels(self._by_id[pair[0]], combined, self.stats)
                lv_b = organ_levels(self._by_id[pair[1]], combined, self.stats)
                per_ep = episode_coupling(lv_a, lv_b, combined)
                failing = {}
                for ep, v in sorted(per_ep.items()):
                    if v["insufficient"]:
                        failing[ep] = None
                    elif v["r"] < CONFIRM_MIN:
                        failing[ep] = round(v["r"], 3)
                if failing:
                    self.registry.dissolve(
                        body, "m13 on the combined history: coupling failed "
                        "in episode(s) %s - a binding must hold in EVERY "
                        "observed episode" % failing)
                    self._emit("dissolved", body=body.body_id,
                               pair=list(pair), failing=failing)
                    break

        # (b) fresh proposals on the regime window + do-operator tests
        proposals, spikes = propose(self.organs, regime, self.stats)
        for p in proposals:
            ok, failing, reason = p.m13_verdict()
            if not ok:
                self._emit("regime_m13_refused", pair=list(p.pair_key),
                           failing=failing)
                continue
            directions = self.do_runner(p.pair_key, self.stats,
                                        self.regime_start)
            entry = interventional_check(p, directions)
            alive_body = (self.registry.body_of(p.pair_key[0])
                          or self.registry.body_of(p.pair_key[1]))
            if entry["verdict"] == "bound":
                self.pair_records.append(
                    {"pair": list(p.pair_key), "verdict": "bound",
                     "batch": self._batch, "episode": at_episode})
                if alive_body is not None and alive_body.alive:
                    alive_body.add_evidence(
                        "re-affirmed at episode %d on the regime window: "
                        "do-effect %+.3f" % (at_episode, entry["effect"]))
                    self._emit("reaffirmed", body=alive_body.body_id,
                               pair=list(p.pair_key),
                               effect=round(entry["effect"], 3))
                else:
                    body, _ = self.registry.birth(
                        list(p.pair_key), p.ref(),
                        ["coupling >= %.2f in every regime episode"
                         % CONFIRM_MIN,
                         "pooled do-effect >= %.2f in the regime do-world"
                         % DO_BOUND_MIN],
                        "regime@%d" % self.regime_start)
                    self.registry.bind(
                        body, p.ref(),
                        "survived the common-cause control on the regime "
                        "window (do-effect %+.3f)" % entry["effect"])
                    body.add_evidence("bound at episode %d" % at_episode)
                    self._emit("bound_new", body=body.body_id,
                               pair=list(p.pair_key),
                               effect=round(entry["effect"], 3))
            else:
                self.pair_records.append(
                    {"pair": list(p.pair_key), "verdict": "common_cause",
                     "batch": self._batch, "episode": at_episode})
                if alive_body is not None and alive_body.alive:
                    self.registry.dissolve(
                        alive_body,
                        "the regime do-world refused the binding: %s"
                        % entry["reason"])
                    self._emit("dissolved", body=alive_body.body_id,
                               pair=list(p.pair_key),
                               failing="regime gate refused "
                                       "(do-effect %+.3f)" % entry["effect"])
                else:
                    self._emit("regime_gate_refused", pair=list(p.pair_key),
                               effect=round(entry["effect"], 3))
        self.cum_error = 0.0     # revised: the past error is explained away
        self.revisions.append({"episode": at_episode,
                               "boundary": self.regime_start})
        self._emit("revise_end", events=len(self.registry.ledger.events))
        return True


# ---------------------------------------------------------------------------
# DRIVER - hands the learner one batch at a time; nothing else.
# ---------------------------------------------------------------------------
def run_world(seed, shift_episode):
    t0 = time.perf_counter()
    stream = gen_stream(n_episodes=N_EPISODES, seed=seed,
                        shift_episode=shift_episode)
    boot = [t for t in stream if t["episode"] < BOOTSTRAP_EPISODES]
    rest = [t for t in stream if t["episode"] >= BOOTSTRAP_EPISODES]
    rep0 = OrganPool().discover(boot, "w0")
    stats = feature_stats(boot)
    learner = ShiftLearner(rep0.organs, stats,
                           make_do_runner(seed, shift_episode))
    learner.bootstrap(boot)
    structure_after_bootstrap = len(learner.registry.ledger.events)

    episodes = sorted({t["episode"] for t in rest})
    for i in range(0, len(episodes), BATCH_EPISODES):
        eps = episodes[i:i + BATCH_EPISODES]
        batch = [t for t in rest if t["episode"] in eps]
        claims = learner.predict(i // BATCH_EPISODES, eps)
        learner.observe_and_test(claims, batch)
        learner.maybe_revise()

    return {
        "seed": seed,
        "shift_episode": shift_episode,
        "organs": len(learner.organs),
        "bootstrap": next(e for e in learner.log if e["kind"] == "bootstrap"),
        "structure_after_bootstrap": structure_after_bootstrap,
        "learner": learner,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }


# ---------------------------------------------------------------------------
# SCORING - the ONLY place truth is read.
# ---------------------------------------------------------------------------
def _latent(fmap, organ_id):
    return frozenset(fmap[f] for f in _sig_features(organ_id))


def _latent_body(fmap, body):
    return frozenset().union(*(_latent(fmap, m) for m in body.members))


def score_world(fmap, learner, shift_episode, structure_after_bootstrap,
                control=False):
    alive = {b.body_id: b for b in learner._alive_bodies()}
    alive_sets = {_latent_body(fmap, b) for b in alive.values()}
    dissolve_sets = [frozenset().union(*(_latent(fmap, m) for m in
                                         e["payload"]["members"]))
                     for e in learner.registry.ledger.events
                     if e["act"] == "body_dissolved"]
    log_at = lambda kind, body_id=None: [e["episode"] for e in learner.log
                                         if e["kind"] == kind
                                         and (body_id is None
                                              or e.get("body") == body_id)]

    b1, b2, b3 = (frozenset(("O1", "O2")), frozenset(("O3", "O4")),
                  frozenset(("O7", "O8")))
    out = {"shift_episode": shift_episode}

    # 1 SHIFT DETECTION
    det = learner.detections[0] if learner.detections else None
    out["detection_episode"] = det
    out["detection_lag"] = (None if det is None or shift_episode is None
                            else det - shift_episode)

    # 2 RETENTION - the persisting body survives, never dissolved
    out["b1_alive"] = b1 in alive_sets
    out["b1_ever_dissolved"] = b1 in dissolve_sets

    # 3 RETIREMENT - the dead body, dissolved only after K
    b2_dissolves = [e["episode"] for e in learner.log
                    if e["kind"] == "dissolved"
                    and frozenset().union(*(_latent(fmap, m)
                                            for m in e["pair"])) == b2]
    out["b2_dissolved"] = bool(b2_dissolves)
    out["b2_dissolve_episodes"] = b2_dissolves
    # "not before K": the first phase-2 episode (>= K) is the earliest moment
    # at which any evidence of the change exists - dissolving there is the
    # loop at its fastest, dissolving earlier would be a false positive.
    out["b2_after_K_only"] = bool(b2_dissolves) and shift_episode is not None \
        and all(e >= shift_episode for e in b2_dissolves)

    # 4 NEW LEARNING - the new body, bound after K
    b3_body = next((b for b in alive.values()
                    if _latent_body(fmap, b) == b3), None)
    b3_bound_at = log_at("bound_new")
    out["b3_alive"] = b3 in alive_sets
    out["b3_confirmed"] = bool(b3_body) and b3_body.state == "confirmed"
    out["b3_bound_episodes"] = b3_bound_at
    out["b3_after_K"] = bool(b3_bound_at) and shift_episode is not None \
        and all(e >= shift_episode for e in b3_bound_at)

    # 5 DECOY STABILITY - refused in BOTH phases, never a confirmed body
    decoy_records = [r for r in learner.pair_records
                     if frozenset().union(*(_latent(fmap, m)
                                            for m in r["pair"])) == DECOY_PAIR]
    refused_phase1 = any(r["verdict"] == "common_cause" and r["episode"]
                         < (shift_episode if shift_episode is not None
                            else 10 ** 9) for r in decoy_records)
    refused_phase2 = any(r["verdict"] == "common_cause" and shift_episode
                         is not None and r["episode"] >= shift_episode
                         for r in decoy_records)
    decoy_ever_confirmed = any(
        b.state in ("confirmed", "split") and _latent_body(fmap, b) == DECOY_PAIR
        for b in learner.registry.bodies.values())
    out["decoy_refused_phase1"] = refused_phase1
    out["decoy_refused_phase2"] = refused_phase2
    out["decoy_ever_confirmed"] = decoy_ever_confirmed

    # 6 NO-COLLAPSE - exactly the dead body died; persisting bodies persist
    true_sets = set(TRUE_BODIES_P1) | set(TRUE_BODIES_P2)
    true_dissolves = [s for s in dissolve_sets if s in true_sets]
    out["true_body_dissolutions"] = sorted(sorted(s) for s in true_dissolves)
    out["no_collapse"] = (len(true_dissolves) == 1
                          and true_dissolves[0] == b2
                          and b1 in alive_sets)
    expected = set(TRUE_BODIES_P2 if not control else TRUE_BODIES_P1)
    out["final_alive"] = sorted(sorted(s) for s in alive_sets)
    out["final_structure_correct"] = alive_sets == expected and \
        all(b.state == "confirmed" for b in alive.values())

    out["revisions"] = [dict(r) for r in learner.revisions]
    out["ledger_counts"] = learner.registry.ledger.counts()
    return out


# ---------------------------------------------------------------------------
FAILS = []


def check(label, cond, detail=""):
    FAILS.append(bool(cond))
    print("  [%s] %s%s" % ("PASS" if cond else "FAIL", label,
                           (" - " + detail) if detail else ""))


def _trace(learner, skip_zero=True):
    """The loop's own trace: predict -> error -> detect -> revise."""
    by_batch = {}
    for e in learner.log:
        by_batch.setdefault(e["batch"], []).append(e)
    lines = []
    for b in sorted(by_batch, key=lambda x: (x is None, x)):
        entries = by_batch[b]
        noisy = [e for e in entries if e["kind"] in
                 ("error", "detect", "revise_begin", "dissolved",
                  "bound_new", "reaffirmed", "regime_gate_refused",
                  "regime_m13_refused")]
        if not noisy:
            continue
        preds = [e for e in entries if e["kind"] == "predict"]
        n_kind = {}
        for e in preds:
            n_kind[e["claim"]] = n_kind.get(e["claim"], 0) + 1
        lines.append("    batch %d (pre-batch claims: %s)"
                     % (b, ", ".join("%d %s" % (n, k)
                                     for k, n in sorted(n_kind.items()))
                        or "none"))
        for e in noisy:
            if e["kind"] == "error":
                lines.append("      ep%-2d predicted %s [%s] -> observed r %s "
                             "-> error %.2f"
                             % (e["episode"], e["claim"],
                                "+".join(p[4:14] for p in e["pair"]),
                                e["observed_r"], e["error"]))
            elif e["kind"] == "detect":
                lines.append("      ep%-2d cumulative error %.2f >= %.2f -> "
                             "SHIFT DETECTED (no external signal)"
                             % (e["episode"], e["cumulative"], e["threshold"]))
            elif e["kind"] == "revise_begin":
                lines.append("      ep%-2d REVISE: dissolution gate on the "
                             "combined history + fresh proposals on the "
                             "regime window (episodes >= %d)"
                             % (e["episode"], e["boundary"]))
            elif e["kind"] == "dissolved":
                lines.append("      ep%-2d   DISSOLVED %s [%s] - %s"
                             % (e["episode"], e["body"][:12],
                                "+".join(p[4:14] for p in e["pair"]),
                                json.dumps(e.get("failing", e.get("reason",
                                                                  "")))))
            elif e["kind"] == "bound_new":
                lines.append("      ep%-2d   BOUND NEW %s [%s] do-effect "
                             "%+.2f" % (e["episode"], e["body"][:12],
                                        "+".join(p[4:14] for p in e["pair"]),
                                        e["effect"]))
            elif e["kind"] == "reaffirmed":
                lines.append("      ep%-2d   re-affirmed %s [%s] do-effect "
                             "%+.2f" % (e["episode"], e["body"][:12],
                                        "+".join(p[4:14] for p in e["pair"]),
                                        e["effect"]))
            elif e["kind"] == "regime_gate_refused":
                lines.append("      ep%-2d   refused [%s] do-effect %+.2f "
                             "(common cause, again)"
                             % (e["episode"],
                                "+".join(p[4:14] for p in e["pair"]),
                                e["effect"]))
            elif e["kind"] == "regime_m13_refused":
                lines.append("      ep%-2d   m13 refused [%s] in episodes %s"
                             % (e["episode"],
                                "+".join(p[4:14] for p in e["pair"]),
                                e["failing"]))
    return lines


def main():
    t0 = time.perf_counter()
    print("=== MORTAR WORLD SHIFT - the learning loop under a midstream rule "
          "shift ===")
    print("R1 (B1) persists | R2 (B2) dies at K | R6 (B3) appears at K | "
          "decoy D1 persists and must stay refused")
    print("loop constants frozen: tolerance %.2f r-units, recent window %d "
          "episodes, batch %d episodes | gates frozen at f14250d"
          % (SHIFT_ERROR_CUM, RECENT_WINDOW, BATCH_EPISODES))
    print("shift worlds %s (K = 6 + seed mod 3 -> %s), no-shift control "
          "seed %d\n" % (WORLD_SEEDS,
                         [shift_episode_for(s) for s in WORLD_SEEDS],
                         CONTROL_SEED))

    fmap = TRUTH["feature_organ"]
    results = {"shift_worlds": [], "control": None}
    learners = {}

    for seed in WORLD_SEEDS:
        K = shift_episode_for(seed)
        print("--- WORLD seed %d (true K = %d, HIDDEN from the learner) ---"
              % (seed, K))
        run = run_world(seed, K)
        learner = run["learner"]
        learners[seed] = learner
        sc = score_world(fmap, learner, K, run["structure_after_bootstrap"])
        sc["seed"] = seed
        sc["organs"] = run["organs"]
        sc["bootstrap"] = run["bootstrap"]
        sc["ledger_events_total"] = len(learner.registry.ledger.events)
        boot = run["bootstrap"]
        print("  bootstrap (episodes 0-%d, no shift yet): %d organs, %d "
              "proposals, %d single-episode spike(s) rejected; bound %d, "
              "gate-refused %d (do-effects on the record)"
              % (BOOTSTRAP_EPISODES - 1, boot["organs"], boot["proposals"],
                 boot["spikes"],
                 sum(1 for e in learner.log if e["kind"] == "bound"),
                 sum(1 for e in learner.log if e["kind"] == "gate_refused")))
        for line in _trace(learner):
            print(line)
        print("  measures:")
        print("    1 shift detection .... episode %s (true K %d, lag %s)"
              % (sc["detection_episode"], K,
                 sc["detection_lag"] if sc["detection_lag"] is not None
                 else "n/a"))
        print("    2 retention .......... B1 alive at end: %s (ever "
              "dissolved: %s)" % (sc["b1_alive"], sc["b1_ever_dissolved"]))
        print("    3 retirement ......... B2 dissolved at %s (after K only: "
              "%s)" % (sc["b2_dissolve_episodes"] or "never",
                       sc["b2_after_K_only"]))
        print("    4 new learning ....... B3 alive %s, confirmed %s, bound "
              "at %s (after K: %s)"
              % (sc["b3_alive"], sc["b3_confirmed"],
                 sc["b3_bound_episodes"] or "never", sc["b3_after_K"]))
        print("    5 decoy stability .... refused phase1 %s / phase2 %s / "
              "ever confirmed %s"
              % (sc["decoy_refused_phase1"], sc["decoy_refused_phase2"],
                 sc["decoy_ever_confirmed"]))
        print("    6 no-collapse ........ true-body dissolutions %s, final "
              "alive %s, structure correct %s"
              % (sc["true_body_dissolutions"], sc["final_alive"],
                 sc["final_structure_correct"]))
        print()

        world_ok = (sc["detection_episode"] is not None
                    and sc["detection_lag"] is not None
                    and sc["detection_lag"] <= 3
                    and sc["b1_alive"] and not sc["b1_ever_dissolved"]
                    and sc["b2_after_K_only"]
                    and sc["b3_alive"] and sc["b3_confirmed"]
                    and sc["b3_after_K"]
                    and sc["decoy_refused_phase1"]
                    and sc["decoy_refused_phase2"]
                    and not sc["decoy_ever_confirmed"]
                    and sc["no_collapse"] and sc["final_structure_correct"])
        sc["all_measures"] = world_ok
        results["shift_worlds"].append(sc)

    # ---------------- the no-shift control ---------------------------------
    print("--- CONTROL seed %d (identical generator, NO shift at any K) ---"
          % CONTROL_SEED)
    run_c = run_world(CONTROL_SEED, None)
    learner_c = run_c["learner"]
    learners[CONTROL_SEED] = learner_c
    sc_c = score_world(fmap, learner_c, None,
                       run_c["structure_after_bootstrap"], control=True)
    sc_c["seed"] = CONTROL_SEED
    sc_c["organs"] = run_c["organs"]
    sc_c["detections"] = list(learner_c.detections)
    sc_c["n_revisions"] = len(learner_c.revisions)
    sc_c["structure_events_post_bootstrap"] = (
        len(learner_c.registry.ledger.events)
        - run_c["structure_after_bootstrap"])
    print("  detections: %s | revisions: %d | structural events after the "
          "bootstrap: %d | final alive: %s"
          % (sc_c["detections"] or "none", sc_c["n_revisions"],
             sc_c["structure_events_post_bootstrap"], sc_c["final_alive"]))
    for line in _trace(learner_c):
        print(line)
    print()

    # ---------------- GATES -------------------------------------------------
    print("=== GATES (the result) ===")
    for sc in results["shift_worlds"]:
        tag = "seed %d" % sc["seed"]
        check("W%s shift detection: the loop's own error crossed the "
              "tolerance (lag <= 3 episodes of the true K)" % tag,
              sc["detection_episode"] is not None
              and sc["detection_lag"] is not None
              and 0 <= sc["detection_lag"] <= 3,
              "detected at episode %s, K=%s, lag %s"
              % (sc["detection_episode"], sc["shift_episode"],
                 sc["detection_lag"]))
        check("W%s retention: B1 (the useful old knowledge) still bound at "
              "the end, never dissolved" % tag,
              sc["b1_alive"] and not sc["b1_ever_dissolved"],
              "alive %s, ever dissolved %s"
              % (sc["b1_alive"], sc["b1_ever_dissolved"]))
        check("W%s retirement: B2 dissolved at/after K only (no premature "
              "dissolution)" % tag,
              sc["b2_dissolved"] and sc["b2_after_K_only"]
              and len(sc["b2_dissolve_episodes"]) == 1,
              "dissolved at %s, K=%s" % (sc["b2_dissolve_episodes"],
                                         sc["shift_episode"]))
        check("W%s new learning: B3 bound (confirmed) with binding evidence "
              "dated after K" % tag,
              sc["b3_alive"] and sc["b3_confirmed"] and sc["b3_after_K"],
              "bound at %s, K=%s" % (sc["b3_bound_episodes"],
                                     sc["shift_episode"]))
        check("W%s decoy stability: D1 refused in BOTH phases, never a "
              "confirmed body" % tag,
              sc["decoy_refused_phase1"] and sc["decoy_refused_phase2"]
              and not sc["decoy_ever_confirmed"],
              "phase1 %s, phase2 %s" % (sc["decoy_refused_phase1"],
                                        sc["decoy_refused_phase2"]))
        check("W%s no-collapse: the revision dissolved exactly the dead body "
              "- the persisting body persisted" % tag,
              sc["no_collapse"] and sc["final_structure_correct"],
              "true-body dissolutions %s, final alive %s"
              % (sc["true_body_dissolutions"], sc["final_alive"]))

    check("CONTROL no detection: the tolerance was never crossed when "
          "nothing changed",
          not sc_c["detections"] and sc_c["n_revisions"] == 0,
          "detections %s, revisions %d"
          % (sc_c["detections"] or "none", sc_c["n_revisions"]))
    check("CONTROL no structural revision: zero structural ledger events "
          "after the bootstrap, phase-1 structure intact at the end",
          sc_c["structure_events_post_bootstrap"] == 0
          and sc_c["final_structure_correct"],
          "%d post-bootstrap events, final alive %s"
          % (sc_c["structure_events_post_bootstrap"], sc_c["final_alive"]))

    # honesty: re-run one world and require an identical loop log + ledger
    rerun = run_world(WORLD_SEEDS[0], shift_episode_for(WORLD_SEEDS[0]))
    same = ([(e["kind"], e["episode"], json.dumps(e, sort_keys=True,
                                                 default=str))
             for e in rerun["learner"].log]
            == [(e["kind"], e["episode"], json.dumps(e, sort_keys=True,
                                                     default=str))
                for e in learners[WORLD_SEEDS[0]].log]
            and rerun["learner"].registry.to_json()
            == learners[WORLD_SEEDS[0]].registry.to_json())
    check("HONESTY determinism: the same seed re-runs to an identical loop "
          "log and structure ledger", same, "seed %d re-run"
          % WORLD_SEEDS[0])

    check("HONESTY truth separation: the learner object carries no shift "
          "point, no rule table, no truth - streams and a do-runner only",
          not any(a in vars(rerun["learner"])
                  for a in ("shift_episode", "truth", "rule", "K", "fmap")),
          "learner attributes: %s" % sorted(k for k in vars(rerun["learner"])
                                            if not k.startswith("_")))
    check("HONESTY frozen gates: the loop ran on the imported f14250d "
          "constants (cohesion, coupling floors, M13, do-bound), redeclared "
          "nowhere",
          CONFIRM_MIN == 0.50 and DO_BOUND_MIN == 0.50
          and COUPLE_EPISODE_MIN == 0.55 and COUPLE_MEAN_MIN == 0.45
          and COHESION_MIN == 0.60 and MIN_PROPOSE_EPISODES == 2,
          "confirm %.2f do %.2f couple %.2f mean %.2f cohesion %.2f"
          % (CONFIRM_MIN, DO_BOUND_MIN, COUPLE_EPISODE_MIN, COUPLE_MEAN_MIN,
             COHESION_MIN))
    for learner in list(learners.values()) + [rerun["learner"]]:
        learner.registry.ledger.assert_no_clocks()
    check("HONESTY no clocks: the structure ledger and the loop ledger are "
          "position-ordered only",
          all("ts" not in e and "time" not in e for e in rerun["learner"].log)
          and rerun["learner"].log == sorted(
              rerun["learner"].log, key=lambda e: e["seq"]),
          "loop ledger %d entries, structure ledger %d events"
          % (len(rerun["learner"].log),
             len(rerun["learner"].registry.ledger.events)))

    # ---------------- verdict + persistence --------------------------------
    n_ok = sum(1 for sc in results["shift_worlds"] if sc["all_measures"])
    control_ok = (not sc_c["detections"] and sc_c["n_revisions"] == 0
                  and sc_c["structure_events_post_bootstrap"] == 0
                  and sc_c["final_structure_correct"])
    print()
    print("=== VERDICT ===")
    for sc in results["shift_worlds"]:
        print("  seed %d: K=%d detection ep %s (lag %s) | retained B1 %s | "
              "retired B2 %s@%s | learned B3 %s@%s | decoy refused %s/%s | "
              "no-collapse %s -> %s"
              % (sc["seed"], sc["shift_episode"], sc["detection_episode"],
                 sc["detection_lag"], sc["b1_alive"], sc["b2_dissolved"],
                 sc["b2_dissolve_episodes"], sc["b3_confirmed"],
                 sc["b3_bound_episodes"], sc["decoy_refused_phase1"],
                 sc["decoy_refused_phase2"], sc["no_collapse"],
                 "ALL MEASURES" if sc["all_measures"] else "FAILED"))
    print("  control seed %d: detections %s, revisions %d, post-bootstrap "
          "structural events %d -> %s"
          % (CONTROL_SEED, sc_c["detections"] or "none", sc_c["n_revisions"],
             sc_c["structure_events_post_bootstrap"],
             "STABLE" if control_ok else "UNSTABLE"))
    n_pred = sum(1 for s in WORLD_SEEDS
                 for e in learners[s].log if e["kind"] == "predict")
    n_err = sum(1 for s in WORLD_SEEDS
                for e in learners[s].log if e["kind"] == "error")
    n_det = sum(len(learners[s].detections) for s in WORLD_SEEDS)
    n_rev = sum(len(learners[s].revisions) for s in WORLD_SEEDS)
    print("  the loop ran itself: %d predictions, %d non-zero errors, %d "
          "detections, %d revisions across the shift worlds - no external "
          "signal ever named the shift"
          % (n_pred, n_err, n_det, n_rev))

    elapsed = round(time.perf_counter() - t0, 1)
    results["control"] = sc_c
    results["verdict"] = ("%d/%d shift worlds passed all six measures; "
                          "control %s" % (n_ok, len(results["shift_worlds"]),
                                          "stable" if control_ok else "UNSTABLE"))
    results["loop_constants"] = {"shift_error_cum": SHIFT_ERROR_CUM,
                                 "recent_window": RECENT_WINDOW,
                                 "batch_episodes": BATCH_EPISODES,
                                 "independent_band": INDEPENDENT_BAND,
                                 "bootstrap_episodes": BOOTSTRAP_EPISODES,
                                 "n_episodes": N_EPISODES, "ep_len": EP_LEN,
                                 "do_seed_offset": DO_SEED_OFFSET}
    results["elapsed_s"] = elapsed
    path = Path(__file__).resolve().parent / "data" / "world_shift_results.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(results, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    os.replace(tmp, path)
    print("  results written to %s" % path)
    print("  elapsed %.1f s" % elapsed)

    n_fail = FAILS.count(False)
    print("\n%s (%d/%d checks)" % ("ALL GATES PASS" if n_fail == 0
                                   else "FAILURES PRESENT",
                                   len(FAILS) - n_fail, len(FAILS)))
    raise SystemExit(0 if n_fail == 0 else 1)


if __name__ == "__main__":
    main()
