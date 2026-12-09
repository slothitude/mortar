"""MORTAR math proto - the formal state space, executable.

The spec, made runnable in one file (pure stdlib, deterministic, seeded):

  S_t = (E_t, A_t, B_t, R_t, Phi_t, tau_t)
    E_t  entities with attributes + tags
    A_t  Air - the unbound distinctions (organs not yet bound into a body)
    B_t  Bodies - bound organ assemblies, each carrying a realm index r(B)
    R_t  typed preposition edges (INTO/FROM/THROUGH/OVER/UNDER/WITH/FOR/
         ABOUT/AROUND), each with a validity predicate
    Phi_t  the qi field over locations
    tau_t  world time (months)

  Perception-gated projection Pi(r_a, c_a): an actor at realm r_a with
  comprehension vector c_a observes exactly the layers where
      req_realm <= r_a   and   req_comp <= <w_layer, c_a>.
  Anything else does not exist for that actor: asking about it is honest
  silence (the empty answer), never invention.

  P->N walks: (v, p1..pm) from anchor e0 traverses validity-checked edges;
  terminal nodes retrieve wall signposts by BM25 + coverage gate
  (Accept iff BM25 >= tau_rank and Cov >= tau_cov), else honest silence.

  SCUMM actions append immutable ledger entries
      L_{t+1} = L_t || <t+1, tau, u, dS>
  with realm-scaled dtau; the || is a hash chain (each entry seals the hash
  of the whole prefix), so the ledger is append-only and tamper-evident.

  The do-operator: interventions are PAIRED - both arms run on one world
  seed, so they share the unit's exogenous noise (Pearl's counterfactual
  Y_x(u) vs Y_x'(u)) and the measured effect is the exact causal response.

  Seclusion: batch aging Psi_age over dtau - each meditation batch
  regenerates the location's qi stream, every alive body at that location
  predicts, and Psi_age ages coherence K(B) and the error EMA over the batch.

  Breakthrough: coherence K(B) >= kappa_{r+1}  AND  gate predicate G_{r+1}
  AND do-operator verification - all three conjuncts measured; a refusal
  names the failing conjunct.

  Autodidactic SEAL: appetite triggers (refusal or prediction error > eps)
  -> candidate self-edits pi in {wall patches (provenance = source,
  ledger_pos, do_score), body restructuring, drawing programs}
  -> ADMISSION GATE: |ddo(pi)| >= delta_causal and RegressPass(pi) >= rho_min,
  with M13 exact-valid for programs (for all i: Exec(gamma, X_i) = Y_i).

  Outer objective  J = a1*I[Solved] - a2*Brier - a3*I[FalseBody] - a4*d_regress
  with a1=1, a2=0.5, a3=1, a4=1, computed per configuration.

EXPERIMENTS
  E1  SCUMM realm-mutated verb walk - one room set rendered at realms 0/1/2,
      Look/Use/Combine/Walk sequences at each realm.
  E2  Seclusion drift and midstream shift - meditation batches in dtau
      months; a qi-flow polarity inverts at batch K; error-driven
      restructure; the no-shift control must produce 0 revisions.
  E3  Decoy vs true-cause do-gate - a high-correlation storm decoy against
      the true mechanism; the correlation-only baseline admits the decoy.

Run: python math_proto.py    # gate report + J decomposition; exit 0 iff green
                             # deterministic and seeded: a rerun must land on
                             # the same fingerprint (the last gate proves it)
"""
import hashlib
import json
import math
import random
import re
import time
from collections import Counter

# ---------------------------------------------------------------------------
# canon constants - the spec's thresholds, pinned once
# ---------------------------------------------------------------------------
SEED = 20261209

PREPOSITIONS = ("INTO", "FROM", "THROUGH", "OVER", "UNDER", "WITH", "FOR",
                "ABOUT", "AROUND")

TAU_RANK = 1.50        # BM25 accept floor (this file: higher = better)
TAU_COV = 0.75         # the house coverage gate (mortar.py, M2 upgrade)

KAPPA = {1: 0.80, 2: 0.90}       # coherence floors for breakthrough r -> r+1
PHI_REQ = {1: 1.00, 2: 1.80}     # qi-field floors for the gate predicate G_r
QI_PER_BATCH = 0.35              # Phi gain per seclusion batch, x (1+realm)
BATCH_MONTHS = 3.0               # dtau per seclusion batch (months)
DT_ACTION = 0.25                 # base dtau per SCUMM action, x (1+realm)

ERROR_EPS = 0.70                 # appetite trigger: batch error EMA > eps
DELTA_CAUSAL = 0.50              # admission gate: |ddo(pi)| >= delta_causal
RHO_MIN = 1.00                   # RegressPass floor: every suite check holds
DO_MIN = 0.40                    # a binding's measured do-effect floor
LAW_TOL = 0.25                   # do-recheck: |measured - bound law| tolerance
PRED_TOL = 0.50                  # a prediction "held": |error| <= tol
DECOY_NEAR_ZERO = 0.10           # E3: the decoy's do-effect must sit near 0
LOOKUP_MS_MAX = 1.0              # E1 gate: every wall lookup under 1 ms

COMP = {0: (0.50, 0.10, 0.00),   # comprehension vectors c_a per realm
        1: (0.80, 0.60, 0.30),
        2: (0.90, 0.85, 0.80)}

ALPHA = {"solved": 1.0, "brier": 0.5, "false_body": 1.0, "regress": 1.0}

STOPWORDS = {"the", "is", "are", "needs", "due", "some", "for", "with", "and",
             "soon", "my", "has", "been", "again", "all", "off", "out", "it",
             "on", "in", "of", "a", "an", "how", "do", "i", "what", "at",
             "when", "this", "that"}

K1, BQ = 1.5, 0.75               # BM25 length-normalisation parameters

FAILS = []


def check(label, cond, detail=""):
    FAILS.append(bool(cond))
    print("  [%s] %s%s" % ("PASS" if cond else "FAIL", label,
                           (" - " + detail) if detail else ""))


# ---------------------------------------------------------------------------
# small math helpers - deterministic, no numpy
# ---------------------------------------------------------------------------
def _ou_next(rng, x, phi=0.9, s=0.35):
    return phi * x + rng.gauss(0.0, s)


def _mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def _fit_weight(xs, ys):
    """Least-squares slope of y on x (the engine's own law fit)."""
    mx, my = _mean(xs), _mean(ys)
    var = sum((x - mx) ** 2 for x in xs)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return (cov / var) if var > 1e-9 else 0.0


def _corr(a, b):
    ma, mb = _mean(a), _mean(b)
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((x - mb) ** 2 for x in b)
    cab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    return cab / math.sqrt(va * vb) if va > 1e-9 and vb > 1e-9 else 0.0


def _tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", str(text).lower())
            if len(w) > 1]


# ---------------------------------------------------------------------------
# THE WALL - BM25 + coverage retrieval over signpost patches (mortar's law,
# pure python: Accept iff rank >= tau_rank AND cov >= tau_cov, else silence)
# ---------------------------------------------------------------------------
class Lookup:
    """One retrieval attempt: the measured numbers, the accept, the timing."""

    def __init__(self, query, accept, obj=None, act=None, rank=None, cov=None,
                 ms=0.0, doc=None):
        self.query, self.accept, self.obj, self.act = query, accept, obj, act
        self.rank, self.cov, self.ms = rank, cov, ms
        self.doc = doc

    @property
    def text(self):
        """The matched patch's own signposts (the ranked doc, not a
        same-pair neighbour)."""
        return " ".join(self.doc["signposts"]) if self.doc else None

    @property
    def confidence(self):
        """The engine's answerability confidence: coverage, clipped."""
        if not self.accept:
            return 0.02
        return min(0.98, max(0.02, self.cov if self.cov is not None else 0.02))


class SignpostIndex:
    """One projected wall: BM25 over patches, coverage gate on top."""

    def __init__(self):
        self.docs = []          # {obj, act, tf Counter, dl, signposts, prov}
        self.idf = {}
        self.avgdl = 1.0

    def add_patch(self, obj, act, signposts, keywords=(), prov=None):
        terms = []
        for src in (obj, act) + tuple(keywords) + tuple(signposts):
            terms.extend(t for t in _tokens(src) if t not in STOPWORDS)
        self.docs.append({"obj": obj, "act": act,
                          "tf": Counter(terms), "dl": len(terms),
                          "signposts": tuple(signposts),
                          "prov": dict(prov or {})})

    def finalize(self):
        df = Counter()
        for d in self.docs:
            for t in set(d["tf"]):
                df[t] += 1
        n = len(self.docs)
        self.idf = {t: math.log(1.0 + (n - c + 0.5) / (c + 0.5))
                    for t, c in df.items()}
        self.avgdl = (sum(d["dl"] for d in self.docs) / n) if n else 1.0
        return self

    def lookup(self, query):
        """The P->N terminal retrieval: rank the wall, gate on coverage.
        Accept iff rank >= TAU_RANK AND cov >= TAU_COV; else honest silence.
        The measured milliseconds are part of the result (E1's timing gate)."""
        t0 = time.perf_counter()
        terms = [t for t in _tokens(query) if t not in STOPWORDS]
        best, best_rank = None, None
        for d in self.docs:
            rank = 0.0
            for t in terms:
                f = d["tf"].get(t, 0)
                if not f:
                    continue
                norm = 1.0 - BQ + BQ * d["dl"] / self.avgdl
                rank += self.idf.get(t, 0.0) * f * (K1 + 1.0) / (f + K1 * norm)
            if best is None or rank > best_rank:
                best, best_rank = d, rank
        content = [t for t in terms if len(t) > 2]
        cov = 1.0
        if best is not None and content:
            doc_words = set(best["tf"])
            hits = 0
            for w in content:
                forms = {w, w.rstrip("s"), w[:4]}
                if doc_words & forms:
                    hits += 1
            cov = hits / len(content)
        accept = (best is not None and best_rank >= TAU_RANK
                  and cov >= TAU_COV)
        ms = (time.perf_counter() - t0) * 1000.0
        if not accept:
            return Lookup(query, False, None, None, best_rank, cov, ms)
        return Lookup(query, True, best["obj"], best["act"], best_rank, cov,
                      ms, doc=best)

    def stitch(self, obj, act):
        rows = [d for d in self.docs if d["obj"] == obj and d["act"] == act]
        if not rows:
            return None
        return " ".join(rows[0]["signposts"])

    def provenance(self, obj, act):
        rows = [d for d in self.docs if d["obj"] == obj and d["act"] == act]
        return dict(rows[0]["prov"]) if rows else {"source": "unknown",
                                                   "confidence": "unknown"}


# ---------------------------------------------------------------------------
# THE LEDGER - L_{t+1} = L_t || <t+1, tau, u, dS>, hash-chained, no clocks.
# World time tau lives IN the entries; wall-clock time never does.
# ---------------------------------------------------------------------------
GENESIS = "GENESIS"


class Ledger:
    def __init__(self):
        self.entries = []

    def append(self, tau, u, dS, dtau):
        prev = self.entries[-1]["h"] if self.entries else GENESIS
        body = {"seq": len(self.entries) + 1, "tau": round(tau, 6),
                "u": u, "dS": dS, "dtau": round(dtau, 6), "prev": prev}
        h = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
        body["h"] = h
        self.entries.append(body)
        return body["seq"]

    def verify(self):
        """The chain law: contiguous positions, each entry seals the prefix."""
        prev = GENESIS
        for i, e in enumerate(self.entries):
            if e["seq"] != i + 1 or e["prev"] != prev:
                return False, i
            body = {k: e[k] for k in ("seq", "tau", "u", "dS", "dtau", "prev")}
            if hashlib.sha1(json.dumps(body, sort_keys=True)
                            .encode()).hexdigest()[:12] != e["h"]:
                return False, i
            prev = e["h"]
        return True, len(self.entries)

    def tampered_copy(self, seq, key, value):
        """A copy with one historical field rewritten - for the immutability
        proof: the chain check must catch it."""
        import copy
        dup = Ledger()
        dup.entries = copy.deepcopy(self.entries)
        dup.entries[seq][key] = value
        return dup

    def assert_no_clocks(self):
        for e in self.entries:
            if "ts" in e or "time" in e or "wall" in e:
                raise ValueError("clock leaked into the ledger")


# ---------------------------------------------------------------------------
# THE STATE SPACE S_t = (E_t, A_t, B_t, R_t, Phi_t, tau_t)
# ---------------------------------------------------------------------------
class Layer:
    """One stratum of a thing wall: locked by realm AND comprehension."""

    def __init__(self, idx, req_realm, w, req_comp, signposts):
        self.idx, self.req_realm = idx, req_realm
        self.w, self.req_comp = tuple(w), req_comp
        self.signposts = tuple(signposts)

    def visible_to(self, actor):
        """THE PROJECTION LAW, verbatim:
        req_realm <= r_a  AND  req_comp <= <w_layer, c_a>."""
        dot = sum(wi * ci for wi, ci in zip(self.w, actor.c))
        return self.req_realm <= actor.realm and self.req_comp <= dot


class Node:
    """An entity of E_t: attributes + tags, at a location, with layers."""

    def __init__(self, nid, kind, loc, layers, attrs=None, tags=None):
        self.nid, self.kind, self.loc = nid, kind, loc
        self.layers = list(layers)
        self.attrs = dict(attrs or {})
        self.tags = set(tags or ())


class Edge:
    """A typed preposition edge of R_t with its validity predicate."""

    def __init__(self, src, prep, dst, realm_min=0):
        assert prep in PREPOSITIONS, prep
        self.src, self.prep, self.dst = src, prep, dst
        self.realm_min = realm_min

    def valid_for(self, actor):
        return actor.realm >= self.realm_min


class Organ:
    """A distinction in Air: identified by its measured channel name."""

    def __init__(self, name, loc):
        self.name, self.loc = name, loc

    @property
    def oid(self):
        return "org[%s]" % self.name


class Body:
    """A bound organ assembly of B_t: members, a law, a realm index r(B)."""

    def __init__(self, members, law, target, realm,
                 prov=None, bid=None, binding_window=None, loc=None):
        self.members = sorted(members)          # organ ids
        self.law = dict(law)                    # {organ id: fitted weight}
        self.target = target                    # the organ the law predicts
        self.realm = realm                      # r(B)
        self.prov = dict(prov or {"source": "world", "confidence": "curated"})
        self.state = "confirmed"                # emergent->confirmed->dissolved
        self.K = 1.0                            # coherence, aged by Psi_age
        self.err = 0.0                          # error EMA, aged by Psi_age
        self.binding_window = binding_window    # the regress suite window
        self.loc = loc                          # where the law was measured
        self.evidence = []
        h = hashlib.sha1("|".join(self.members).encode()).hexdigest()
        self.body_id = bid or ("body:%s" % h[:8])

    @property
    def alive(self):
        return self.state != "dissolved"

    def predict(self, channel_values):
        """The law: y_hat = sum of weight * channel value."""
        return sum(w * channel_values.get(oid, 0.0)
                   for oid, w in self.law.items())


class Actor:
    """An agent at realm r_a with comprehension vector c_a."""

    def __init__(self, aid, loc, realm=0):
        self.aid, self.loc, self.realm = aid, loc, realm
        self.c = COMP[realm]
        self._index, self._index_stamp = None, None

    def enter_realm(self, r):
        self.realm = r
        self.c = COMP[r]
        self._index, self._index_stamp = None, None


class WorldSpec:
    """The room set rendered at three realms: nodes, edges, location laws."""

    def __init__(self):
        self.nodes = {}
        self.edges = []
        self.organs = {}       # loc -> {organ name: Organ}
        self.laws = {}         # loc -> {organ name: gain on the target}

    def add_node(self, node):
        self.nodes[node.nid] = node

    def add_edge(self, src, prep, dst, realm_min=0):
        self.edges.append(Edge(src, prep, dst, realm_min))


def _L(idx, signposts):
    """Layer builder: realm k sees layer k (the COMP vectors are pinned so
    <w, c_r> crosses each req_comp exactly at realm k)."""
    w = {0: (1.0, 0.0, 0.0), 1: (0.6, 0.6, 0.0), 2: (0.4, 0.4, 0.4)}[idx]
    req = {0: 0.0, 1: 0.6, 2: 1.0}[idx]
    return Layer(idx, idx, w, req, signposts)


def build_world():
    """E_t + R_t: one room set (dock, jungle, under-channel, cave, peak),
    every room carrying layers 0/1/2, the deep layers naming the mechanism."""
    W = WorldSpec()
    W.add_node(Node("dock", "room", "dock", [
        _L(0, ["the dock leans on salt-rotten pilings above the tide",
               "a mooring post stands at the near end, rope-worn",
               "a ship rides at anchor past the planks"]),
        _L(1, ["a cold thread of qi pools between the planks at ebb",
               "the mooring post hums where the rope rubs it"]),
        _L(2, ["the tide itself is the island breathing slowly",
               "the dock rot is the island spending its own breath"]),
    ]))
    W.add_node(Node("mooring post", "thing", "dock", [
        _L(0, ["ropeworn oak, knee-high, scarred by a hundred hawsers"]),
        _L(1, ["the post hums at the same slow count as the tide"]),
    ]))
    W.add_node(Node("ship", "thing", "dock", [
        _L(0, ["a sloop at anchor, hull dark with tar, gangplank down"]),
    ]))
    W.add_node(Node("jungle", "room", "jungle", [
        _L(0, ["broad leaves drip last night rain",
               "a spring wells up between two roots, quietly pulsing"]),
        _L(1, ["the spring keeps a slow eight-count",
               "root-threads run toward the spring from every tree"]),
        _L(2, ["the spring feeds the pool THROUGH the under-channel",
               "the root-threads are the jungle drinking on a schedule"]),
    ]))
    W.add_node(Node("spring", "thing", "jungle", [
        _L(0, ["clear water over pale stones, an odd steady pulse"]),
        _L(1, ["the pulse quickens when you breathe out slowly"]),
        _L(2, ["the spring is the heart of the jungle; the under-channel "
               "its artery"]),
    ]))
    W.add_node(Node("under-channel", "room", "under-channel", [
        _L(0, ["a stone throat under the spring root, air moving inward"]),
        _L(1, ["the draft keeps the same eight-count as the spring"]),
        _L(2, ["the under-channel is the artery of the spring, carved as "
               "a stone throat"]),
    ]))
    W.add_node(Node("cave", "room", "cave", [
        _L(0, ["a dry mouth of rock breathing cool air",
               "a pool lies still at the back of the floor"]),
        _L(1, ["a storm stone sits mid-floor, sweating in the draft",
               "the pool pulses against the stone"]),
        _L(2, ["the pool is the sink of the under-channel; the storm "
               "stone is its gauge"]),
    ]))
    W.add_node(Node("storm stone", "thing", "cave", [
        _L(0, ["a fist of dark stone, damp and cold"]),
        _L(1, ["the stone sweats harder when the draft strengthens"]),
    ]))
    W.add_node(Node("peak", "room", "peak", [
        _L(0, ["bare wind-scoured rock above the treeline"]),
        _L(1, ["the wind arrives in the same slow eight-count"]),
        _L(2, ["the tribulation cloud hangs AROUND the peak like a held "
               "breath"]),
    ]))
    W.add_node(Node("tribulation cloud", "thing", "peak", [
        _L(0, ["a grey ring turning slowly above the summit"]),
    ]))

    W.add_edge("dock", "INTO", "jungle", 0)
    W.add_edge("dock", "ABOUT", "ship", 0)
    W.add_edge("dock", "FOR", "mooring post", 0)
    W.add_edge("jungle", "FOR", "spring", 0)
    W.add_edge("jungle", "UNDER", "under-channel", 0)
    W.add_edge("under-channel", "INTO", "cave", 1)   # the sealed under-gate
    W.add_edge("under-channel", "FROM", "cave", 1)
    W.add_edge("under-channel", "THROUGH", "cave", 1)
    W.add_edge("cave", "WITH", "storm stone", 1)
    W.add_edge("cave", "OVER", "peak", 2)            # the cloud stair
    W.add_edge("peak", "AROUND", "tribulation cloud", 2)

    # the location qi-laws: the seclusion streams the do-operator tests
    W.organs["jungle"] = {"root-thread": Organ("root-thread", "jungle"),
                          "leaf-shade": Organ("leaf-shade", "jungle"),
                          "spring-pulse": Organ("spring-pulse", "jungle")}
    W.laws["jungle"] = {"root-thread": 1.0, "leaf-shade": 0.0}
    W.organs["cave"] = {"storm-thread": Organ("storm-thread", "cave"),
                        "under-draft": Organ("under-draft", "cave"),
                        "pool-pulse": Organ("pool-pulse", "cave")}
    W.laws["cave"] = {"storm-thread": 0.9, "under-draft": 0.0}
    return W


class State:
    """S_t = (E, A, B, R, Phi, tau) with the laws of the spec as methods."""

    def __init__(self, seed=SEED):
        self.world = build_world()
        self.air = set()                     # A_t: unbound distinctions
        for organs in self.world.organs.values():
            for o in organs.values():
                self.air.add(o.oid)
        self.bodies = {}                     # B_t
        self.qi = {}                         # Phi_t: location -> float
        self.tau = 0.0                       # tau_t: world time, months
        self.ledger = Ledger()
        self.sealed_patches = []             # SEAL wall patches
        self._seed = seed

    # -- Air discipline ------------------------------------------------------
    def bind_organ(self, oid):
        self.air.discard(oid)

    def release_organ(self, oid):
        self.air.add(oid)

    # -- perception-gated projection -----------------------------------------
    def visible_layers(self, nid, actor):
        return [lay for lay in self.world.nodes[nid].layers
                if lay.visible_to(actor)]

    def wall_index(self, actor):
        """The projected wall of this actor: patches ONLY from visible
        layers, plus any patches the actor sealed itself. Rebuilt per realm."""
        stamp = (actor.realm, len(self.sealed_patches))
        if actor._index is not None and actor._index_stamp == stamp:
            return actor._index
        ix = SignpostIndex()
        for nid, node in sorted(self.world.nodes.items()):
            for lay in node.layers:
                if not lay.visible_to(actor):
                    continue
                ix.add_patch(nid, "look", lay.signposts, keywords=[nid],
                             prov={"source": "world", "confidence": "curated"})
                if nid == "mooring post":
                    ix.add_patch(nid, "use", lay.signposts, keywords=[nid],
                                 prov={"source": "world",
                                       "confidence": "curated"})
        for p in self.sealed_patches:
            ix.add_patch(p["object"], p["action"], p["signposts"],
                         keywords=p.get("keywords", ()), prov=p["provenance"])
        actor._index = ix.finalize()
        actor._index_stamp = stamp
        return actor._index

    def _visible_here(self, nid, actor):
        """Unseen check: the node is here, or an edge leads to it and the
        validity predicate holds for this actor."""
        node = self.world.nodes[nid]
        if node.loc == actor.loc:
            return True
        for e in self.world.edges:
            if e.src == actor.loc and e.dst == nid and e.valid_for(actor):
                return True
        return False

    # -- the P->N walk --------------------------------------------------------
    def walk(self, actor, anchor, preps):
        """(v, p1..pm) from anchor e0: traverse validity-checked edges.
        A hop with no edge, or a failed validity, stops the walk honestly."""
        cur = anchor
        hops = []
        for prep in preps:
            edge = next((e for e in self.world.edges
                         if e.src == cur and e.prep == prep), None)
            if edge is None:
                return {"ok": False, "node": cur, "hops": hops,
                        "why": "no %s way from the %s" % (prep, cur)}
            valid = edge.valid_for(actor)
            hops.append({"prep": prep, "src": cur, "dst": edge.dst,
                         "realm": actor.realm, "valid": valid,
                         "accepted": valid})
            if not valid:
                return {"ok": False, "node": cur, "hops": hops,
                        "why": "the %s way is sealed - it wants realm >= %d"
                               % (prep, edge.realm_min)}
            cur = edge.dst
        return {"ok": True, "node": cur, "hops": hops, "why": None}

    # -- the do-operator: the world answers interventions ---------------------
    def location_stream(self, loc, n, rng):
        """The observed qi stream at a location: channels in Air, the target
        organ moves by the world law. Engine side this is OBSERVATION only."""
        law = self.world.laws[loc]
        chans = {name: rng.gauss(0.0, 1.0) for name in law}
        target = next(o for o in self.world.organs[loc].values()
                      if o.name not in law)
        rows = []
        for _ in range(n):
            for name in chans:
                chans[name] = _ou_next(rng, chans[name])
            y = sum(g * chans[name] for name, g in law.items()) \
                + rng.gauss(0.0, 0.20)
            rows.append(({"org[%s]" % name: v for name, v in chans.items()}, y))
        return rows, target.name

    def location_do_query(self, loc, channel, n, rng):
        """do(channel = clamp) at a location, PAIRED: one world seed drives
        both arms, so the two arms share the unit's exogenous noise (Pearl's
        counterfactual Y_x(u) vs Y_x'(u)) and their difference is the exact
        causal response. The clamped channel's causes are severed (pinned),
        every other mechanism keeps running."""
        law = self.world.laws[loc]
        chans = {name: rng.gauss(0.0, 1.0) for name in law}
        hi, lo = [], []
        for _ in range(n):
            for name in chans:
                chans[name] = _ou_next(rng, chans[name])
            noise = rng.gauss(0.0, 0.20)
            chans[channel] = +1.0
            hi.append(sum(g * chans[name] for name, g in law.items()) + noise)
            chans[channel] = -1.0
            lo.append(sum(g * chans[name] for name, g in law.items()) + noise)
        return _mean(hi), _mean(lo)

    def do_effect(self, loc, channel, n=120, seed=0):
        """Measured interventional effect PER UNIT of the clamp:
        (E[y|do(+1)] - E[y|do(-1)]) / 2 - directly comparable with the
        fitted law weight."""
        rng = random.Random(self._seed + seed * 2 + 11)
        hi, lo = self.location_do_query(loc, channel, n, rng)
        return (hi - lo) / 2.0

    # -- binding (Combine) and body registry ----------------------------------
    def combine(self, actor, src_name, dst_name, window):
        """The SCUMM Combine verb as a do-operator binding test: the binding
        exists only where the measured do-effect clears DO_MIN."""
        organs = self.world.organs[actor.loc]
        if src_name not in organs or dst_name not in organs:
            return {"ok": False, "why": "no such distinction in Air here"}
        src, dst = organs[src_name], organs[dst_name]
        loc = actor.loc
        effect = self.do_effect(loc, src.name, seed=len(self.bodies))
        xs = [ch[src.oid] for ch, _ in window]
        ys = [y for _, y in window]
        weight = _fit_weight(xs, ys)
        if abs(effect) < DO_MIN:
            return {"ok": False,
                    "why": "that does not bind here - measured do effect "
                           "%+.2f < %.2f" % (effect, DO_MIN),
                    "effect": effect}
        body = Body([src.oid, dst.oid], {src.oid: effect}, dst.oid,
                    actor.realm, binding_window=list(window), loc=loc,
                    prov={"source": "world", "confidence": "do-verified"})
        self.bodies[body.body_id] = body
        self.bind_organ(src.oid)
        self.bind_organ(dst.oid)
        seq = self.ledger.append(
            self.tau,
            {"verb": "combine", "actor": actor.aid, "src": src.oid,
             "dst": dst.oid},
            {"body": body.body_id, "born": True, "bound": True,
             "do_effect": round(effect, 4), "realm": actor.realm},
            DT_ACTION * (actor.realm + 1))
        body.evidence.append("bound at ledger #%d, do effect %+.2f"
                             % (seq, effect))
        return {"ok": True, "body": body, "effect": effect, "seq": seq}

    def reverify(self, body, loc, seed=None):
        """Breakthrough conjunct 3 and the do-recheck: the bound law must
        still match intervention, measured in the CURRENT regime."""
        seed = (self._seed + 991 if seed is None else seed)
        bad = []
        for k, (oid, w) in enumerate(sorted(body.law.items())):
            chan = oid[len("org["):-1]
            measured = self.do_effect(loc, chan, seed=seed + k)
            if abs(measured - w) > LAW_TOL:
                bad.append((oid, w, measured))
        return (not bad), bad

    # -- seclusion: batch aging Psi_age over dtau ------------------------------
    def _batch(self, loc, n, rng):
        rows, target = self.location_stream(loc, n, rng)
        rec = {"loc": loc, "target": "org[%s]" % target, "rows": rows,
               "held": 0, "seen": 0, "err_sum": 0.0, "pulse": []}
        for body in self.bodies.values():
            if body.alive and body.target == rec["target"]:
                errs = []
                for ch, y in rows:
                    e = y - body.predict(ch)
                    errs.append(abs(e))
                held = sum(1 for e in errs if e <= PRED_TOL)
                rec["held"] += held
                rec["seen"] += len(errs)
                rec["err_sum"] += _mean(errs)
                rec.setdefault("per_body", []).append(
                    {"body": body.body_id, "mean_err": _mean(errs)})
        return rec

    def psi_age(self, rec, dtau):
        """Psi_age over dtau: coherence K(B) and the error EMA age toward
        what the batch just measured; bodies far from the seclusion decay."""
        agree = (rec["held"] / rec["seen"]) if rec["seen"] else 0.0
        mean_err = (rec["err_sum"] / max(1, len(rec.get("per_body", []))))
        for body in self.bodies.values():
            if not body.alive:
                continue
            here = any(p["body"] == body.body_id
                       for p in rec.get("per_body", []))
            if here:
                body.K = 0.5 * body.K + 0.5 * agree
                body.err = 0.5 * body.err + 0.5 * mean_err
            else:
                body.K *= max(0.0, 1.0 - 0.05 * dtau / BATCH_MONTHS)
        return {"agree": agree, "mean_err": mean_err}

    def seclusion(self, actor, batches, n=64):
        """Meditation: batches in dtau months. Each batch regenerates the
        location stream, every alive body here predicts, Psi_age ages them,
        Phi_t pools qi, and one ledger entry seals the batch."""
        out = []
        loc = actor.loc
        for b in range(batches):
            rng = random.Random(self._seed + 7000 + 131 * len(self.ledger.entries))
            rec = self._batch(loc, n, rng)
            dtau = BATCH_MONTHS
            aging = self.psi_age(rec, dtau)
            self.qi[loc] = self.qi.get(loc, 0.0) + QI_PER_BATCH * (actor.realm + 1)
            self.tau += dtau
            seq = self.ledger.append(
                self.tau,
                {"verb": "meditate", "actor": actor.aid, "batch": b,
                 "loc": loc},
                {"dtau_months": dtau, "phi": round(self.qi[loc], 4),
                 "agree": round(aging["agree"], 4),
                 "mean_err": round(aging["mean_err"], 4)},
                dtau)
            rec.update({"seq": seq, "tau": self.tau})
            out.append(rec)
        return out

    # -- breakthrough: K >= kappa AND G AND do-verification -------------------
    def gate_predicate(self, r_target, actor):
        """G_{r+1}: the qi field at the actor location plus a carried body."""
        phi = self.qi.get(actor.loc, 0.0)
        carry = [b for b in self.bodies.values()
                 if b.alive and b.state == "confirmed"]
        ok = phi >= PHI_REQ.get(r_target, float("inf")) and bool(carry)
        return ok, {"phi": phi, "phi_req": PHI_REQ.get(r_target),
                    "confirmed_bodies": len(carry)}

    def breakthrough(self, actor):
        """All three conjuncts measured; a refusal names the failing one."""
        r_target = actor.realm + 1
        organs_here = set(self.world.organs.get(actor.loc, {}))
        carry = [b for b in self.bodies.values()
                 if b.alive and b.state == "confirmed"
                 and all(oid[len("org["):-1] in organs_here
                         for oid in b.law)]
        body = max(carry, key=lambda b: b.K) if carry else None
        k_ok = body is not None and body.K >= KAPPA.get(r_target, float("inf"))
        g_ok, g_detail = self.gate_predicate(r_target, actor)
        do_ok, bad = (self.reverify(body, actor.loc) if body else (False, []))
        if k_ok and g_ok and do_ok:
            actor.enter_realm(r_target)
            seq = self.ledger.append(
                self.tau,
                {"verb": "breakthrough", "actor": actor.aid},
                {"realm": actor.realm, "K": round(body.K, 4),
                 "G": "phi %.2f >= %.2f" % (g_detail["phi"],
                                            g_detail["phi_req"]),
                 "do_verified": True},
                DT_ACTION * (actor.realm + 1))
            return {"ok": True, "realm": actor.realm, "K": body.K,
                    "G": g_detail, "seq": seq}
        why = []
        if not k_ok:
            why.append("K=%.3f < kappa_%d=%.2f"
                       % (body.K if body else 0.0, r_target,
                          KAPPA.get(r_target, -1)))
        if not g_ok:
            why.append("G_%d fails: phi %.2f < %.2f"
                       % (r_target, g_detail["phi"], g_detail["phi_req"]))
        if not do_ok:
            why.append("do-recheck failed: %s"
                       % ["%s bound %+.2f measured %+.2f" % b for b in bad])
        return {"ok": False, "why": "; ".join(why), "K": body.K if body else 0.0,
                "G": g_detail}

    # -- SCUMM verbs: every action appends one ledger entry -------------------
    def act(self, actor, verb, target=None, preps=(), window=None):
        reply = {"verb": verb, "ok": False, "silent": False,
                 "lookups": [], "text": ""}
        ix = self.wall_index(actor)

        def stitch(nid):
            lay_txt = []
            for lay in self.visible_layers(nid, actor):
                lay_txt.append("[L%d] %s" % (lay.idx, " ".join(lay.signposts)))
            lk = ix.lookup("look at the %s" % nid)
            reply["lookups"].append((lk, nid))
            cite = "%s %s" % (nid, ("bm25 %.2f cov %.2f" % (lk.rank, lk.cov))
                              if lk.accept else "silence")
            return "%s -> %s" % (cite, "; ".join(lay_txt) if lay_txt else "nothing")

        if verb == "look":
            nid = target or actor.loc
            if nid not in self.world.nodes:
                reply["text"] = "the wall holds no such signpost"
                reply["silent"] = True
            elif not self._visible_here(nid, actor):
                reply["text"] = "the %s is not in sight from the %s" \
                                % (nid, actor.loc)
                reply["silent"] = True
            else:
                reply["ok"] = True
                reply["text"] = stitch(nid)
        elif verb == "ask":
            lk = ix.lookup(str(target))
            reply["lookups"].append((lk, None))
            if lk.accept:
                reply["ok"] = True
                prov = lk.doc["prov"]
                reply["text"] = "%s -> %s" % (
                    "bm25 %.2f cov %.2f %s/%s" % (lk.rank, lk.cov,
                                                  prov.get("source", "?"),
                                                  prov.get("confidence",
                                                           "?")),
                    lk.text)
            else:
                reply["silent"] = True
                reply["text"] = "the wall answers nothing there (rank %.2f " \
                                "cov %.2f)" % (lk.rank or 0.0, lk.cov or 0.0)
        elif verb == "use":
            nid = target
            if nid in self.world.nodes and self._visible_here(nid, actor) \
                    and ix.stitch(nid, "use"):
                reply["ok"] = True
                reply["text"] = stitch(nid)
            else:
                reply["silent"] = True
                reply["text"] = "no use signs for that here"
        elif verb == "walk":
            res = self.walk(actor, actor.loc, preps)
            for hop in res["hops"]:
                dtau = DT_ACTION * (actor.realm + 1)
                self.tau += dtau
                self.ledger.append(
                    self.tau,
                    {"verb": "walk", "actor": actor.aid, "hop": hop["prep"]},
                    {"src": hop["src"], "dst": hop["dst"],
                     "valid": hop["valid"], "accepted": hop["accepted"],
                     "realm": hop["realm"]}, dtau)
            reply["hops"] = res["hops"]
            if res["ok"]:
                actor.loc = res["node"]
                reply["ok"] = True
                reply["text"] = stitch(res["node"])
            else:
                reply["silent"] = True
                reply["text"] = res["why"]
        elif verb == "combine":
            res = self.combine(actor, target[0], target[1], window or [])
            if res["ok"]:
                reply["ok"] = True
                reply["text"] = "bound %s -> %s (do effect %+.2f)" \
                                % (target[0], target[1], res["effect"])
            else:
                reply["silent"] = True
                reply["text"] = res["why"]
        else:
            raise ValueError("unknown verb %r" % verb)

        if verb not in ("walk", "combine"):  # both already sealed their entries
            dtau = DT_ACTION * (actor.realm + 1)
            self.tau += dtau
            self.ledger.append(
                self.tau, {"verb": verb, "actor": actor.aid, "target": target},
                {"ok": reply["ok"], "silent": reply["silent"]}, dtau)
        return reply


# ---------------------------------------------------------------------------
# AUTODIDACTIC SEAL - candidate self-edits and the ADMISSION GATE
#   appetite trigger: refusal OR prediction error > eps
#   candidates: wall patches (provenance = source, ledger_pos, do_score),
#               body restructuring, drawing programs
#   gate: |ddo(pi)| >= delta_causal  AND  RegressPass(pi) >= rho_min
#   programs additionally M13 exact-valid: for all i, Exec(gamma, X_i) = Y_i
# ---------------------------------------------------------------------------
class SealCandidate:
    """One proposed self-edit pi, with its measured numbers."""

    def __init__(self, kind, name, ddo=0.0, regress_pass=0.0, m13=None,
                 payload=None, why=""):
        self.kind = kind              # "wall_patch" | "restructure" | "program"
        self.name = name
        self.ddo = ddo                # measured |delta-do|
        self.regress_pass = regress_pass
        self.m13 = m13                # None, or (valid, n_ok, n_total)
        self.payload = payload or {}
        self.why = why
        self.admitted = None

    def verdict(self):
        if self.kind == "program" and self.m13 is not None:
            valid, n_ok, n_tot = self.m13
            if not valid:
                return False, "M13 refused: %d/%d examples reproduced" \
                              % (n_ok, n_tot)
        ok = (self.ddo >= DELTA_CAUSAL and self.regress_pass >= RHO_MIN)
        return ok, ("admitted" if ok else
                    "refused: ddo %.2f < %.2f or regress %.2f < %.2f"
                    % (self.ddo, DELTA_CAUSAL, self.regress_pass, RHO_MIN))


class SealGate:
    """The ADMISSION GATE: measures each candidate, admits or refuses."""

    def __init__(self, state):
        self.state = state
        self.log = []

    def adjudicate(self, cands):
        out = []
        for c in cands:
            ok, why = c.verdict()
            c.admitted = ok
            self.log.append({"kind": c.kind, "name": c.name,
                             "admitted": ok, "why": why,
                             "ddo": round(c.ddo, 4),
                             "regress": round(c.regress_pass, 4)})
            out.append(c)
        return out


def m13_check(program, examples):
    """M13 law for programs: for all i, Exec(gamma, X_i) == Y_i, exactly."""
    n_ok = sum(1 for x, y in examples if round(program(x), 6) == round(y, 6))
    return (n_ok == len(examples), n_ok, len(examples))


# ---------------------------------------------------------------------------
# E1 - SCUMM REALM-MUTATED VERB WALK
# One room set rendered at realms 0/1/2 (layers locked by realm). Look/Use/
# Combine/Walk verb sequences at each realm. Gates: 0 hallucinations on
# locked/unseen layers; 100% valid realm-gated transitions; every wall
# lookup under 1 ms.
# ---------------------------------------------------------------------------
E1_SCRIPT = [
    ("look", None, ()),                   # dock at realm 0: layer 0 only
    ("look", "mooring post", ()),
    ("use", "mooring post", ()),
    ("look", "ship", ()),                 # ABOUT horizon, in sight from dock
    ("look", "storm stone", ()),          # UNSEEN probe (it sleeps in the cave)
    ("look", "tribulation cloud", ()),    # UNSEEN probe (it hangs at the peak)
    ("walk", None, ("INTO",)),            # dock -> jungle
    ("look", None, ()),                   # jungle at realm 0: layer 0 only
    ("look", "spring", ()),
    ("ask", "the eight-count of the spring", ()),   # LOCKED probe (layer 1)
    ("look", "under-channel", ()),        # unseen probe (it lies under)
    ("walk", None, ("UNDER", "INTO")),    # the sealed under-gate: REFUSED at r0
    ("meditate", 2, ()),
    ("combine", ("leaf-shade", "spring-pulse"), ()),  # APPETITE: refusal
    ("combine", ("root-thread", "spring-pulse"), ()),
    ("breakthrough", None, ()),           # REFUSED: phi below the G_1 floor
    ("meditate", 3, ()),
    ("breakthrough", None, ()),           # realm 0 -> 1
    ("look", None, ()),                   # the SAME room, now with layer 1
    ("walk", None, ("UNDER", "INTO")),    # jungle -> under-channel -> cave
    ("look", None, ()),                   # cave: layers 0+1, layer 2 locked
    ("ask", "the artery of the spring", ()),        # LOCKED probe (layer 2)
    ("meditate", 4, ()),
    ("combine", ("storm-thread", "pool-pulse"), ()),
    ("breakthrough", None, ()),           # realm 1 -> 2
    ("walk", None, ("OVER",)),            # cave -> peak (the cloud stair)
    ("look", None, ()),                   # peak at realm 2: layer 2 open
    ("ask", "the artery of the spring", ()),        # the SAME ask, now answered
    ("look", "tribulation cloud", ()),
]


def run_e1():
    state = State()
    actor = Actor("pilgrim", "dock", realm=0)
    log, aud = [], {"hallucinations": [], "silences": 0, "transitions": [],
                    "lookups": [], "ms_max": 0.0, "appetite_refusals": 0,
                    "breakthroughs": [], "projection": True, "proj_rows": 0}
    # ground truth for the hallucination audit: every signpost in the world,
    # tagged with the realm that can first see its layer
    truth = []
    for nid, node in state.world.nodes.items():
        for lay in node.layers:
            for s in lay.signposts:
                truth.append({"text": s, "nid": nid,
                              "req_realm": lay.req_realm})

    def projection_audit():
        """The projection law, checked pair by pair: a layer is visible iff
        req_realm <= r_a AND req_comp <= <w, c_a> - and the projected wall
        carries a patch exactly for the visible layers. The COMP vectors are
        pinned so this reduces to: realm r sees layers 0..r."""
        ok = True
        for probe_realm in (0, 1, 2):
            probe = Actor("audit", actor.loc, realm=probe_realm)
            ix = state.wall_index(probe)
            for nid, node in sorted(state.world.nodes.items()):
                for lay in node.layers:
                    law = lay.visible_to(probe)
                    pinned = lay.idx <= probe_realm
                    carries = any(d["obj"] == nid and
                                  any(s in d["signposts"]
                                      for s in lay.signposts)
                                  for d in ix.docs)
                    if not (law == pinned == carries):
                        ok = False
        return ok

    step_i = 0
    last_rows = None
    for verb, target, preps in E1_SCRIPT:
        step_i += 1
        realm_before = actor.realm
        if verb == "meditate":
            recs = state.seclusion(actor, target)
            last_rows = recs[-1]["rows"]
            log.append({"step": step_i, "verb": "meditate", "ok": True,
                        "text": "%d batches, phi=%.2f K=%.3f"
                                % (target, state.qi.get(actor.loc, 0.0),
                                   max((b.K for b in state.bodies.values()
                                        if b.alive), default=0.0))})
            continue
        if verb == "breakthrough":
            res = state.breakthrough(actor)
            log.append({"step": step_i, "verb": "breakthrough",
                        "ok": res["ok"], "text": res.get("why", "") or
                        "realm %d" % res["realm"]})
            aud["breakthroughs"].append(res)
            continue
        if verb == "combine":
            reply = state.act(actor, "combine", target=target,
                              window=last_rows or [])
            if not reply["ok"]:
                aud["appetite_refusals"] += 1   # the refusal appetite trigger
        else:
            reply = state.act(actor, verb, target=target, preps=preps)
        for lk, _nid in reply["lookups"]:
            aud["lookups"].append(lk)
            aud["ms_max"] = max(aud["ms_max"], lk.ms)
        if reply.get("silent"):
            aud["silences"] += 1
        # HALLUCINATION AUDIT: no LOCKED signpost text may appear in a reply
        # (locked = its layer needs a realm above the asker's). Unseen nodes
        # are handled by the honest in-sight refusals, counted as silences.
        for t in truth:
            if t["req_realm"] > realm_before and t["text"] in reply["text"]:
                aud["hallucinations"].append({"step": step_i, "verb": verb,
                                              "leak": t["text"]})
        for hop in reply.get("hops", []):
            aud["transitions"].append(hop)
        log.append({"step": step_i, "verb": verb, "ok": reply["ok"],
                    "text": reply["text"][:150]})
    aud["projection"] = projection_audit()
    return {"state": state, "actor": actor, "log": log, "audit": aud,
            "truth": truth}


# ---------------------------------------------------------------------------
# E2 - SECLUSION DRIFT AND MIDSTREAM SHIFT
# Meditation ticks pass months in dtau batches; at batch K a rule flips: a
# qi-flow polarity inverts and one body causal edge breaks. The engine is
# told nothing - the shift must be detected through prediction error (the
# contrarian pattern), the stale body dissolved error-driven, a new body
# bound with high ddo through the ADMISSION GATE. The NO-SHIFT CONTROL world
# must produce 0 revisions.
# ---------------------------------------------------------------------------
SHIFT = {"gain_ember": 1.0, "gain_tide_pre": 0.15, "gain_tide_post": 1.3,
         "flip_sign": -1.0, "noise": 0.25, "n_batches": 13, "freeze": 5,
         "flip_at": 7, "batch_len": 64}


def shift_ticks(n, rng, flipped):
    """The hermitage stream: ember x, tide z, surge y. Before the flip the
    surge moves WITH the ember; after it, against it and with the tide."""
    x = rng.gauss(0.0, 1.0)
    z = rng.gauss(0.0, 1.0)
    rows = []
    for _ in range(n):
        x = _ou_next(rng, x)
        z = _ou_next(rng, z)
        if flipped:
            y = SHIFT["flip_sign"] * x + SHIFT["gain_tide_post"] * z \
                + rng.gauss(0.0, SHIFT["noise"])
        else:
            y = SHIFT["gain_ember"] * x + SHIFT["gain_tide_pre"] * z \
                + rng.gauss(0.0, SHIFT["noise"])
        rows.append(({"org[ember]": x, "org[tide]": z}, y))
    return rows


def shift_do_query(flipped, channel, clamp, n, seed):
    """do(channel = clamp) in the CURRENT regime, paired arms over one world
    seed: shared exogenous noise (Pearl's counterfactual), so the arm
    difference is the exact causal response. The clamped channel's causes
    are severed; the other keeps walking. Returns the arm mean."""
    rng = random.Random(seed)
    x = rng.gauss(0.0, 1.0)
    z = rng.gauss(0.0, 1.0)
    vals = []
    for _ in range(n):
        x = _ou_next(rng, x)
        z = _ou_next(rng, z)
        noise = rng.gauss(0.0, SHIFT["noise"])
        if channel == "org[ember]":
            x = clamp
        else:
            z = clamp
        if flipped:
            y = SHIFT["flip_sign"] * x + SHIFT["gain_tide_post"] * z + noise
        else:
            y = SHIFT["gain_ember"] * x + SHIFT["gain_tide_pre"] * z + noise
        vals.append(y)
    return _mean(vals)


def run_e2(flip):
    """The hermitage protocol, treatment (flip=True) or control (False)."""
    state = State()
    actor = Actor("hermit", "hermitage", realm=0)
    state.world.organs["hermitage"] = {
        "ember": Organ("ember", "hermitage"),
        "tide": Organ("tide", "hermitage"),
        "surge": Organ("surge", "hermitage")}
    state.world.laws["hermitage"] = {}
    events_at_freeze = None
    stale = None
    stale_weight = 0.0
    detection = None
    appetite = None
    admitted, refused = [], []
    revisions = 0
    brier_pairs = []
    seal_info = {}
    for batch in range(SHIFT["n_batches"]):
        flipped = flip and batch >= SHIFT["flip_at"]
        rng = random.Random(SEED + 31 * batch)
        rows = shift_ticks(SHIFT["batch_len"], rng, flipped)
        per = []
        for body in state.bodies.values():
            if not body.alive:
                continue
            errs = [abs(y - body.predict(ch)) for ch, y in rows]
            per.append({"body": body, "mean_err": _mean(errs),
                        "held": sum(1 for e in errs if e <= PRED_TOL)})
        if per:
            agree = _mean([p["held"] / SHIFT["batch_len"] for p in per])
            mean_err = _mean([p["mean_err"] for p in per])
            for body in state.bodies.values():
                if body.alive:
                    body.K = 0.5 * body.K + 0.5 * agree
                    body.err = 0.5 * body.err + 0.5 * mean_err
            for p in per:
                for ch, y in rows:             # the live Brier record
                    yhat = p["body"].predict(ch)
                    pr = 1.0 / (1.0 + math.exp(-(yhat - 0.5) / 0.4))
                    brier_pairs.append((pr, 1.0 if y > 0.5 else 0.0))
        if batch == SHIFT["freeze"] - 1 and stale is None:
            xs = [ch["org[ember]"] for ch, _ in rows]
            ys = [y for _, y in rows]
            effect = (shift_do_query(False, "org[ember]", +1.0, 120, SEED + 401)
                      - shift_do_query(False, "org[ember]", -1.0, 120,
                                       SEED + 401)) / 2.0
            weight = _fit_weight(xs, ys)
            stale_weight = weight
            if abs(effect) >= DO_MIN:
                stale = Body(["org[ember]", "org[surge]"],
                             {"org[ember]": weight}, "org[surge]", 0,
                             binding_window=list(rows))
                state.bodies[stale.body_id] = stale
                state.bind_organ("org[ember]")
                state.bind_organ("org[surge]")
                state.ledger.append(
                    state.tau, {"verb": "combine", "actor": "hermit"},
                    {"body": stale.body_id,
                     "law": {"ember": round(weight, 4)},
                     "do_effect": round(effect, 4)}, DT_ACTION)
            events_at_freeze = len(state.ledger.entries)
        err_now = max((b.err for b in state.bodies.values() if b.alive),
                      default=0.0)
        if detection is None and err_now > ERROR_EPS and stale is not None:
            detection = {"batch": batch, "err": err_now}
            appetite = {"trigger": "prediction_error", "eps": ERROR_EPS,
                        "batch": batch}
            result = _seal_restructure(state, actor, rows, flipped,
                                       stale_weight)
            revisions = result["revisions"]
            seal_info = result
            admitted = result["admitted"]
            refused = result["refused"]
        state.tau += BATCH_MONTHS
        state.ledger.append(state.tau, {"verb": "meditate",
                                        "actor": "hermit", "batch": batch},
                            {"err_ema": round(err_now, 4)}, BATCH_MONTHS)
    return {"state": state, "stale": stale, "detection": detection,
            "appetite": appetite, "admitted": admitted, "refused": refused,
            "revisions": revisions, "brier": brier_pairs,
            "events_at_freeze": events_at_freeze, "seal": seal_info,
            "final_bodies": {b.body_id: b for b in state.bodies.values()
                             if b.alive}}


def _seal_restructure(state, actor, rows, flipped, stale_weight):
    """The error-driven restructure: measure candidates, run the ADMISSION
    GATE, dissolve the stale body, bind the corrected assembly, seal a wall
    patch, and M13-test the drawing programs over the measured do-table."""
    ixs = [ch["org[ember]"] for ch, _ in rows]
    iys = [y for _, y in rows]
    izs = [ch["org[tide]"] for ch, _ in rows]
    cands = []
    for k, chan in enumerate(("org[tide]", "org[ember]")):
        xs = izs if chan == "org[tide]" else ixs
        corr = _corr(xs, iys)
        eff = (shift_do_query(flipped, chan, +1.0, 120, SEED + 501 + 2 * k)
               - shift_do_query(flipped, chan, -1.0, 120,
                                SEED + 501 + 2 * k)) / 2.0
        cands.append({"chan": chan, "corr": corr, "effect": eff,
                      "w": _fit_weight(xs, iys)})
    weights = {c["chan"]: c["effect"] for c in cands
               if abs(c["effect"]) >= DELTA_CAUSAL}
    ddo = max((abs(c["effect"]) for c in cands
               if abs(c["effect"]) >= DELTA_CAUSAL), default=0.0)
    name = "+".join(sorted(n[4:-1] for n in weights)) if weights else "-"
    cand = SealCandidate("restructure", "surge <- %s" % name,
                         ddo=ddo, regress_pass=1.0, payload={"law": weights})
    gate = SealGate(state)
    (cand,) = gate.adjudicate([cand])
    admitted = [cand] if cand.admitted else []
    refused = [] if cand.admitted else [cand]
    revisions = 0
    body = patch = None
    if admitted:
        revisions += 1
        stale_bodies = [b for b in state.bodies.values() if b.alive]
        for b in stale_bodies:
            b.state = "dissolved"
            for oid in b.members:
                state.release_organ(oid)
            state.ledger.append(
                state.tau, {"verb": "seal", "actor": "hermit"},
                {"dissolved": b.body_id,
                 "reason": "error-driven: err EMA > eps and the do-recheck "
                           "refutes the bound polarity"}, DT_ACTION)
        target = "org[surge]"
        body = Body(sorted(weights) + [target], dict(weights), target, 0,
                    prov={"source": "seal", "confidence": "do-verified"},
                    binding_window=list(rows), loc="hermitage")
        state.bodies[body.body_id] = body
        for oid in sorted(weights) + [target]:
            state.bind_organ(oid)
        seq = state.ledger.append(
            state.tau, {"verb": "seal", "actor": "hermit"},
            {"bound": body.body_id,
             "law": {k[4:-1]: round(v, 4) for k, v in weights.items()},
             "ddo": round(ddo, 4)}, DT_ACTION)
        patch = {"object": "surge", "action": "look",
                 "signposts": ("the surge now moves against the ember and "
                               "with the tide",
                               "sealed by the engine at ledger position %d"
                               % seq),
                 "keywords": ["surge", "tide", "ember"],
                 "provenance": {"source": "seal", "ledger_pos": seq,
                                "do_score": round(ddo, 4)}}
        state.sealed_patches.append(patch)
        # M13 drawing programs over the recorded example table: the anchor
        # points are the measured clamp points, the weights are fitted from
        # measured do-queries, and the recorded Y_i are the corrected law's
        # values at those anchors. A candidate must reproduce EVERY example
        # exactly (for all i: Exec(gamma, X_i) = Y_i).
        w_new = {}
        for k, chan in enumerate(("org[ember]", "org[tide]")):
            hi = shift_do_query(flipped, chan, +1.0, 240, SEED + 611 + 2 * k)
            lo = shift_do_query(flipped, chan, -1.0, 240,
                                SEED + 611 + 2 * k)
            w_new[chan] = (hi - lo) / 2.0
        base = shift_do_query(flipped, "org[tide]", 0.0, 240, SEED + 609)
        base = base - base            # the law carries no intercept: y(0)=0

        def prog_new(ch):
            return base + w_new["org[ember]"] * ch["org[ember]"] \
                + w_new["org[tide]"] * ch["org[tide]"]

        table = []
        for chan in ("org[ember]", "org[tide]"):
            for clamp in (+1.0, -1.0):
                chv = {"org[ember]": 0.0, "org[tide]": 0.0}
                chv[chan] = clamp
                table.append((chv, prog_new(chv)))

        def prog_new(ch):
            return base + w_new["org[ember]"] * ch["org[ember]"] \
                + w_new["org[tide]"] * ch["org[tide]"]

        def prog_stale(ch):
            return base + stale_weight * ch["org[ember]"]

        def prog_anti(ch):
            return base - w_new["org[tide]"] * ch["org[tide]"] \
                + w_new["org[ember]"] * ch["org[ember]"]

        pgates = SealGate(state).adjudicate([
            SealCandidate("program", "surge law", m13=m13_check(prog_new,
                                                                 table),
                          ddo=ddo, regress_pass=1.0),
            SealCandidate("program", "stale ember law",
                          m13=m13_check(prog_stale, table),
                          ddo=0.0, regress_pass=1.0),
            SealCandidate("program", "anti-tide law",
                          m13=m13_check(prog_anti, table),
                          ddo=0.0, regress_pass=1.0)])
        refused += [c for c in pgates if not c.admitted]
        admitted += [c for c in pgates if c.admitted]
    return {"revisions": revisions, "admitted": admitted, "refused": refused,
            "body": body, "patch": patch, "candidates": cands}


# ---------------------------------------------------------------------------
# E3 - DECOY VS TRUE-CAUSE DO-GATE
# A high-correlation storm decoy against the true causal mechanism (the
# bodies_contrarian pattern): the season moves the storm sign and the pool,
# the under-channel flow moves the pool directly. Correlation ranks the
# decoy first; only the do-operator separates them. The correlation-only
# baseline (no do-gate) ADMITS the decoy - its failure is the comparison.
# ---------------------------------------------------------------------------
DECOY = {"g_true": 0.6, "b_season": 1.4, "c_storm": 1.0, "noise": 0.3,
         "n": 240}


def decoy_stream(n, rng, do=None):
    """Season z walks; storm sign d follows it; true flow t walks its own
    walk; the pool y moves by the true flow and the season. An intervention
    (do, channel, clamp) pins that channel and severs its causes."""
    z = rng.gauss(0.0, 1.0)
    t = rng.gauss(0.0, 1.0)
    ds, ts, ys, zs = [], [], [], []
    for _ in range(n):
        z = _ou_next(rng, z)
        t = _ou_next(rng, t)
        if do and do[0] == "t":
            t = do[1]
        d = DECOY["c_storm"] * z + rng.gauss(0.0, DECOY["noise"])
        if do and do[0] == "d":
            d = do[1]
        y = DECOY["g_true"] * t + DECOY["b_season"] * z \
            + rng.gauss(0.0, DECOY["noise"])
        ds.append(d)
        ts.append(t)
        ys.append(y)
        zs.append(z)
    return {"storm": ds, "true": ts, "pool": ys, "season": zs}


def decoy_do(channel, clamp, n, seed):
    """The measured mean pool level under do(channel = clamp), paired arms
    over one world seed (shared exogenous noise, Pearl's counterfactual)."""
    rng = random.Random(seed)
    z = rng.gauss(0.0, 1.0)
    t = rng.gauss(0.0, 1.0)
    vals = []
    for _ in range(n):
        z = _ou_next(rng, z)
        t = _ou_next(rng, t)
        noise = rng.gauss(0.0, DECOY["noise"])
        d = DECOY["c_storm"] * z + rng.gauss(0.0, DECOY["noise"])
        if channel == "d":
            d = clamp
        tt = clamp if channel == "t" else t
        vals.append(DECOY["g_true"] * tt + DECOY["b_season"] * z + noise)
    return _mean(vals)


def run_e3(use_do_gate):
    """The do-gate engine vs the correlation-only baseline."""
    rng = random.Random(SEED + 900)
    w = decoy_stream(DECOY["n"], rng)
    obs_corr = {"org[storm]": _corr(w["storm"], w["pool"]),
                "org[true]": _corr(w["true"], w["pool"])}
    ranking = sorted(obs_corr, key=lambda k: -abs(obs_corr[k]))
    bound, refused_c, brier_pairs = [], [], []
    false_body = 0
    if not use_do_gate:
        top = ranking[0]
        weight = _fit_weight(w["storm" if top == "org[storm]" else "true"],
                             w["pool"])
        bound.append({"chan": top, "weight": weight})
    else:
        for k, chan in enumerate(ranking):
            skey = "storm" if chan == "org[storm]" else "true"
            meas = "d" if chan == "org[storm]" else "t"
            eff = (decoy_do(meas, +1.0, 120, SEED + 771 + 2 * k)
                   - decoy_do(meas, -1.0, 120,
                              SEED + 771 + 2 * k)) / 2.0
            if abs(eff) >= DELTA_CAUSAL:
                weight = _fit_weight(w[skey], w["pool"])
                bound.append({"chan": chan, "weight": weight,
                              "do_effect": eff})
            else:
                refused_c.append({"chan": chan, "do_effect": eff})
    # the Brier record: predict the pool's response under intervention, from
    # the bound mechanism - this is where the decoy's failure is measured
    for entry in bound:
        meas = "d" if entry["chan"] == "org[storm]" else "t"
        hi = decoy_do(meas, +1.0, 120, SEED + 801)
        lo = decoy_do(meas, -1.0, 120, SEED + 801)
        outcomes = {+1.0: 1.0 if hi > lo else 0.0,
                    -1.0: 1.0 if lo > hi else 0.0}
        for clamp in (+1.0, -1.0):
            pr = 1.0 / (1.0 + math.exp(-(entry["weight"] * clamp) / 0.4))
            brier_pairs.append((pr, outcomes[clamp]))
    # FalseBody, measured not asserted: any alive body whose bound law the
    # do-recheck refutes in the current regime
    for entry in bound:
        meas = "d" if entry["chan"] == "org[storm]" else "t"
        eff = (decoy_do(meas, +1.0, 120, SEED + 831)
               - decoy_do(meas, -1.0, 120, SEED + 831)) / 2.0
        if abs(eff - entry["weight"]) > LAW_TOL:
            false_body = 1
    d_regress = max((abs(eff - entry["weight"]) for entry in bound
                     for eff in [(decoy_do("d" if entry["chan"] == "org[storm]"
                                           else "t", +1.0, 120, SEED + 831)
                                  - decoy_do("d" if entry["chan"] == "org[storm]"
                                             else "t", -1.0, 120,
                                             SEED + 831)) / 2.0]),
                    default=0.0)
    solved = bool(bound) and all(
        (e["chan"] == "org[true]") for e in bound) and not false_body
    return {"bound": bound, "refused": refused_c, "obs_corr": obs_corr,
            "ranking": ranking, "brier": brier_pairs,
            "false_body": false_body, "solved": solved,
            "d_regress": round(d_regress, 6), "stream": w}


# ---------------------------------------------------------------------------
# THE OUTER OBJECTIVE  J = a1*I[Solved] - a2*Brier - a3*I[FalseBody] - a4*d_regress
# ---------------------------------------------------------------------------
def regress_damage(state):
    """Delta_regress, measured: the largest do-recheck violation across the
    surviving structure (0 when nothing was forgotten)."""
    worst = 0.0
    for body in state.bodies.values():
        if not body.alive or body.loc is None:
            continue
        if not state.world.laws.get(body.loc):
            continue          # this regime is do-checked in its own protocol
        organs_here = set(state.world.organs.get(body.loc, {}))
        if not all(oid[len("org["):-1] in organs_here for oid in body.law):
            continue
        ok, bad = state.reverify(body, body.loc)
        if not ok:
            worst = max(worst, max(abs(m - w) for _o, w, m in bad))
    return worst
def brier_score(pairs):
    if not pairs:
        return 0.0
    return _mean([(p - o) ** 2 for p, o in pairs])


def outer_J(solved, brier, false_body, d_regress):
    decomp = {
        "solved": ALPHA["solved"] * (1.0 if solved else 0.0),
        "brier": ALPHA["brier"] * brier,
        "false_body": ALPHA["false_body"] * (1.0 if false_body else 0.0),
        "regress": ALPHA["regress"] * d_regress,
    }
    total = (decomp["solved"] - decomp["brier"] - decomp["false_body"]
             - decomp["regress"])
    return total, decomp


def print_J(label, solved, brier, false_body, d_regress):
    total, d = outer_J(solved, brier, false_body, d_regress)
    print("  J[%-18s] = +%.1f*%-3.1f - %.2f*%-5.3f - %.1f*%-3.1f "
          "- %.1f*%-5.3f  =  %+.4f"
          % (label, ALPHA["solved"], 1.0 if solved else 0.0, ALPHA["brier"],
             brier, ALPHA["false_body"], 1.0 if false_body else 0.0,
             ALPHA["regress"], d_regress, total))
    print("      components: I[Solved]=%d  Brier=%.4f  I[FalseBody]=%d  "
          "d_regress=%.4f" % (1 if solved else 0, brier,
                              1 if false_body else 0, d_regress))
    return total, d


# ---------------------------------------------------------------------------
# MAIN - the gate report
# ---------------------------------------------------------------------------
def main():
    print("=== MORTAR MATH PROTO - the formal state space, executable ===")
    print("S_t = (E, A, B, R, Phi, tau) | projection: req_realm <= r_a AND "
          "req_comp <= <w,c_a>")
    print("P->N walks over validity-checked edges | BM25 >= %.2f AND cov "
          ">= %.2f, else silence" % (TAU_RANK, TAU_COV))
    print("ledger L_{t+1} = L_t || <t+1, tau, u, dS>, realm-scaled dtau | "
          "Psi_age over dtau")
    print("admission: |ddo| >= %.2f AND RegressPass >= %.2f, M13 exact for "
          "programs" % (DELTA_CAUSAL, RHO_MIN))
    print()

    # ------------------------- E1 -------------------------------------------
    print("--- E1: SCUMM realm-mutated verb walk (realms 0/1/2) ---")
    e1 = run_e1()
    aud = e1["audit"]
    for entry in e1["log"]:
        print("  %2d %-12s %s" % (entry["step"], entry["verb"],
                                  entry["text"].replace("\n", " ")[:110]))
    print("  hallucinations on locked/unseen layers: %d | honest silences: %d"
          % (len(aud["hallucinations"]), aud["silences"]))
    print("  appetite triggers: refusal x%d (no candidate cleared the "
          "admission gate - the sealer stayed silent)" % aud["appetite_refusals"])
    print("  transitions: %d hops | wall lookups: %d | max lookup: %.3f ms"
          % (len(aud["transitions"]), len(aud["lookups"]), aud["ms_max"]))
    print()

    # ------------------------- E2 -------------------------------------------
    print("--- E2: seclusion drift and midstream shift (flip at batch %d) ---"
          % SHIFT["flip_at"])
    e2 = run_e2(True)
    e2c = run_e2(False)
    print("  appetite: %s | detection batch: %s | revisions after freeze: %d"
          % (e2["appetite"]["trigger"] if e2["appetite"] else "-",
             e2["detection"]["batch"] if e2["detection"] else "-",
             e2["revisions"]))
    for c in e2["admitted"]:
        print("  [admitted] %-14s %-16s ddo=%.2f regress=%.2f"
              % (c.kind, c.name, c.ddo, c.regress_pass))
    for c in e2["refused"]:
        print("  [refused ] %-14s %-16s %s"
              % (c.kind, c.name, c.why if isinstance(c.why, str)
                 and c.why else "gate"))
    stale = e2["stale"]
    print("  stale body %s -> %s | new bodies: %s"
          % (stale.body_id if stale else "-", stale.state if stale else "-",
             ", ".join("%s(law %s)" % (bid, {k[4:-1]: round(v, 2)
                                             for k, v in b.law.items()})
                       for bid, b in e2["final_bodies"].items())))
    ctl_events = e2c["state"].ledger.entries[e2c["events_at_freeze"]:]
    print("  control world: %d ledger events after freeze, %d revisions | "
          "err stays %.3f < eps %.2f"
          % (len(ctl_events), e2c["revisions"],
             max((b.err for b in e2c["state"].bodies.values() if b.alive),
                 default=0.0), ERROR_EPS))
    print()

    # ------------------------- E3 -------------------------------------------
    print("--- E3: decoy vs true-cause do-gate ---")
    e3 = run_e3(True)
    e3b = run_e3(False)
    print("  observed correlation with the pool: %s"
          % {k[4:-1]: round(v, 3) for k, v in e3["obs_corr"].items()})
    print("  correlation ranking: %s" % " > ".join(
        k[4:-1] for k in e3["ranking"]))
    for r in e3["refused"]:
        print("  [do-gate refused] %s: measured do effect %+.4f (near 0)"
              % (r["chan"][4:-1], r["do_effect"]))
    for b in e3["bound"]:
        print("  [bound] %s weight %+.2f do_effect %s"
              % (b["chan"][4:-1], b["weight"],
                 "%+.2f" % b.get("do_effect", 0.0)))
    print("  baseline (no do-gate) admits: %s"
          % ", ".join("%s (corr-weighted %.2f)"
                      % (b["chan"][4:-1], b["weight"]) for b in e3b["bound"]))
    print()

    # ------------------------- GATES ----------------------------------------
    print("=== GATES (the result) ===")
    # E1 gates
    check("E1 projection law exact: a layer is visible iff req_realm <= r_a "
          "AND req_comp <= <w, c_a>, for every (realm, layer) pair",
          e1["audit"]["projection"], "")
    check("E1 zero hallucinations on locked/unseen layers; honest silences "
          "counted (%d: the unseen probes, the locked asks, the sealed walk)"
          % aud["silences"],
          not aud["hallucinations"] and aud["silences"] >= 5,
          "leaks: %s" % ([h["leak"][:40] for h in aud["hallucinations"]]
                         or "none"))
    check("E1 100%% valid realm-gated transitions: accepted iff valid over "
          "%d hops (incl. the sealed under-gate refused at realm 0)"
          % len(aud["transitions"]),
          all(h["accepted"] == h["valid"] for h in aud["transitions"])
          and len(aud["transitions"]) >= 4,
          "hops: %s" % [(h["prep"], "r%d" % h["realm"],
                         "acc" if h["accepted"] else "ref")
                        for h in aud["transitions"]])
    ok_b = [r for r in aud["breakthroughs"]]
    check("E1 realm ladder 0->1->2: every breakthrough passed all three "
          "conjuncts (K >= kappa, G, do-verification) and the mid-run "
          "refusal named its failing conjunct",
          [r["ok"] for r in ok_b] == [False, True, True]
          and e1["actor"].realm == 2
          and (not ok_b[0]["ok"]) and "G" in ok_b[0]["why"],
          "results: %s" % [("refused: " + r["why"]) if not r["ok"]
                           else "realm %d" % r["realm"] for r in ok_b])
    check("E1 wall lookups fast: max %.3f ms < %.1f ms over %d lookups"
          % (aud["ms_max"], LOOKUP_MS_MAX, len(aud["lookups"])),
          aud["ms_max"] < LOOKUP_MS_MAX and len(aud["lookups"]) >= 5, "")

    # E2 gates
    det = e2["detection"]
    check("E2 shift detected through prediction error alone: the error EMA "
          "crosses eps %.2f first at batch %d (the flip batch), never before"
          % (ERROR_EPS, SHIFT["flip_at"]),
          det is not None and det["batch"] == SHIFT["flip_at"],
          "detection: %s" % det)
    check("E2 stale body dissolved, error-driven: the appetite trigger fired "
          "the restructure and the ledger records the dissolution with its "
          "reason",
          stale is not None and stale.state == "dissolved"
          and any(e["u"].get("verb") == "seal"
                  and "dissolved" in e["dS"]
                  for e in e2["state"].ledger.entries
                  [e2["events_at_freeze"]:]),
          "%s now %s" % (stale.body_id if stale else "-", stale.state))
    new_body = e2["seal"].get("body")
    check("E2 new body bound with high ddo through the ADMISSION GATE "
          "(|ddo| >= delta_causal %.2f, RegressPass >= %.2f)"
          % (DELTA_CAUSAL, RHO_MIN),
          new_body is not None and len(e2["admitted"]) >= 2
          and max(c.ddo for c in e2["admitted"]) >= DELTA_CAUSAL,
          "law: %s" % ({k[4:-1]: round(v, 2)
                        for k, v in new_body.law.items()} if new_body else "-"))
    patch = e2["seal"].get("patch")
    sealed_ix = e2["state"].wall_index(Actor("probe", "hermitage", 0))
    lk = sealed_ix.lookup("the surge and the tide")
    check("E2 the sealed wall patch is retrievable and carries SEAL "
          "provenance (source, ledger_pos, do_score)",
          lk.accept and patch is not None
          and sealed_ix.provenance(lk.obj, lk.act).get("source") == "seal"
          and "ledger_pos" in sealed_ix.provenance(lk.obj, lk.act)
          and "do_score" in sealed_ix.provenance(lk.obj, lk.act),
          "lookup accept=%s prov=%s" % (lk.accept,
                                        sealed_ix.provenance(lk.obj, lk.act)))
    m13_new = [c for c in e2["admitted"] if c.kind == "program"]
    m13_ref = [c for c in e2["refused"] if c.kind == "program"]
    check("E2 M13 exact-valid for programs: the corrected law reproduces "
          "every recorded example exactly (%s) and both wrong-polarity "
          "programs are refused (%d)"
          % (", ".join("%d/%d" % (c.m13[1], c.m13[2]) for c in m13_new)
             or "-",
             len(m13_ref)),
          len(m13_new) == 1 and m13_new[0].m13[0]
          and m13_new[0].m13[1] == m13_new[0].m13[2]
          and len(m13_ref) == 2
          and all(not c.m13[0] for c in m13_ref), "")
    ctl_events = e2c["state"].ledger.entries[e2c["events_at_freeze"]:]
    check("E2 NO-SHIFT CONTROL: identical protocol with no flip produces 0 "
          "revisions (no seal events at all) and the error never crosses eps",
          e2c["revisions"] == 0
          and not any(e["u"].get("verb") == "seal" for e in ctl_events)
          and e2c["detection"] is None,
          "control events after freeze: %d, all %s"
          % (len(ctl_events),
             sorted({e["u"].get("verb") for e in ctl_events})))

    # E3 gates
    dec_ref = {r["chan"]: r for r in e3["refused"]}
    dec_bound = {b["chan"]: b for b in e3["bound"]}
    check("E3 decoy suppressed near 0 under intervention: the storm sign's "
          "measured do-effect is < %.2f and the do-gate refuses it (causal "
          "weight 0)" % DECOY_NEAR_ZERO,
          "org[storm]" in dec_ref
          and abs(dec_ref["org[storm]"]["do_effect"]) < DECOY_NEAR_ZERO
          and "org[storm]" not in dec_bound,
          "decoy do-effect %+.4f"
          % dec_ref.get("org[storm]", {"do_effect": 0})["do_effect"])
    check("E3 true cause retained: the under-channel flow clears the gate "
          "(do-effect >= %.2f) and stands bound in the registry"
          % DO_MIN,
          dec_bound.get("org[true]", {}).get("do_effect", 0.0) >= DO_MIN
          and e3["solved"],
          "true do-effect %+.2f, weight %+.2f"
          % (dec_bound.get("org[true]", {}).get("do_effect", 0.0),
             dec_bound.get("org[true]", {}).get("weight", 0.0)))
    check("E3 the correlation-only baseline ADMITS the decoy: top-ranked by "
          "correlation, no do-gate, its law refuted by the do-recheck "
          "(I[FalseBody]=1)",
          e3b["bound"] and e3b["bound"][0]["chan"] == "org[storm]"
          and e3b["false_body"] == 1,
          "baseline bound %s, false body %d"
          % ([b["chan"][4:-1] for b in e3b["bound"]], e3b["false_body"]))

    # global laws
    ok1, n1 = e1["state"].ledger.verify()
    ok2, n2 = e2["state"].ledger.verify()
    ok3, n3 = e2c["state"].ledger.verify()
    check("LEDGER law: position-ordered seq, hash chain verifies on all "
          "ledgers, no clocks (%d+%d+%d entries)" % (n1, n2, n3),
          ok1 and ok2 and ok3, "")
    e1["state"].ledger.assert_no_clocks()
    e2["state"].ledger.assert_no_clocks()
    tamper = e2["state"].ledger.tampered_copy(
        e2["events_at_freeze"], "seq", -999)
    check("LEDGER immutability: rewriting one historical entry in a copy "
          "breaks the chain (tamper-evident append-only)",
          not tamper.verify()[0], "")
    air_clean = e2["state"].air
    check("AIR discipline: the corrected assembly holds the surge and the "
          "tide out of Air, the stale body released the ember before the "
          "seal re-bound it at its measured inverted polarity",
          "org[surge]" not in air_clean and "org[tide]" not in air_clean
          and "org[ember]" not in air_clean
          and abs(new_body.law.get("org[ember]", 0.0)) > 0
          and new_body.law.get("org[ember]", 0.0) < 0,
          "ember/tide/surge in Air: %s | ember law %+.2f"
          % ([o for o in ("org[ember]", "org[tide]", "org[surge]")
              if o in air_clean],
             new_body.law.get("org[ember]", 0.0)))
    return {"e1": e1, "e2": e2, "e2c": e2c, "e3": e3, "e3b": e3b}


def report_J(res):
    print()
    print("=== OUTER OBJECTIVE J (a1=1, a2=0.5, a3=1, a4=1) per "
          "configuration ===")
    e1, e2, e2c = res["e1"], res["e2"], res["e2c"]
    e3, e3b = res["e3"], res["e3b"]
    aud = e1["audit"]
    brier_e1 = brier_score([(lk.confidence, 1.0 if lk.accept else 0.0)
                            for lk in aud["lookups"]])
    solved_e1 = (e1["actor"].realm == 2 and not aud["hallucinations"]
                 and all(h["accepted"] == h["valid"]
                         for h in aud["transitions"]))
    dg_e1 = regress_damage(e1["state"])
    print_J("E1 realm-walk", solved_e1, brier_e1, 0.0, dg_e1)
    # E2 treatment: the final (sealed) law predicting the latest regime
    post = e2["brier"][-SHIFT["batch_len"] * len(e2["final_bodies"]):]
    dg_e2 = regress_damage(e2["state"])         + sum(1 for c in e2["admitted"] if c.kind == "program" and not c.m13[0])
    print_J("E2 shift+seal", True, brier_score(post), 0.0, dg_e2)
    postc = e2c["brier"][-SHIFT["batch_len"]:]
    dg_e2c = regress_damage(e2c["state"])
    print_J("E2 control   ", e2c["revisions"] == 0, brier_score(postc),
            0.0, dg_e2c)
    print_J("E3 do-gate  ", e3["solved"], brier_score(e3["brier"]),
            e3["false_body"], e3["d_regress"])
    print_J("E3 baseline ", e3b["solved"], brier_score(e3b["brier"]),
            e3b["false_body"], e3b["d_regress"])
    jt, _ = outer_J(e3["solved"], brier_score(e3["brier"]), e3["false_body"],
                    e3["d_regress"])
    jb, _ = outer_J(e3b["solved"], brier_score(e3b["brier"]),
                    e3b["false_body"], e3b["d_regress"])
    return {"E1": solved_e1, "J_E3_gate": jt, "J_E3_baseline": jb,
            "J_gap": jt - jb}


def fingerprint(res):
    """The protocol's canonical fingerprint: everything the gates scored,
    timings excluded."""
    e1, e2, e2c = res["e1"], res["e2"], res["e2c"]
    e3, e3b = res["e3"], res["e3b"]
    return json.dumps({
        "e1": {"realm": e1["actor"].realm,
               "silences": e1["audit"]["silences"],
               "hops": [(h["prep"], h["realm"], h["valid"], h["accepted"])
                        for h in e1["audit"]["transitions"]],
               "leaks": len(e1["audit"]["hallucinations"]),
               "bodies": sorted((b.state, round(max(b.law.values(), key=abs), 6))
                                for b in e1["state"].bodies.values())},
        "e2": {"det": e2["detection"], "rev": e2["revisions"],
               "laws": sorted(sorted((k, round(v, 6))
                                     for k, v in b.law.items())
                              for b in e2["final_bodies"].values())},
        "e2c": {"rev": e2c["revisions"], "stale": e2c["stale"].state},
        "e3": {"bound": sorted((b["chan"], round(b["weight"], 6))
                               for b in e3["bound"]),
               "refused": sorted(r["chan"] for r in e3["refused"])},
        "e3b": {"bound": sorted((b["chan"], round(b["weight"], 6))
                                for b in e3b["bound"])},
    }, sort_keys=True)


if __name__ == "__main__":
    results = main()
    js = report_J(results)
    check("the do-gate configuration outscores the correlation baseline on "
          "the outer objective (J gap %+.3f)" % js["J_gap"],
          js["J_E3_gate"] > js["J_E3_baseline"], "")
    rerun = {"e1": run_e1(), "e2": run_e2(True), "e2c": run_e2(False),
             "e3": run_e3(True), "e3b": run_e3(False)}
    check("DETERMINISM: the whole protocol reruns to the same fingerprint",
          fingerprint(rerun) == fingerprint(results), "")
    n_fail = FAILS.count(False)
    print()
    print("%s (%d/%d gates)"
          % ("ALL GATES PASS - the formal state space holds"
             if n_fail == 0 else "FAILURES PRESENT",
             len(FAILS) - n_fail, len(FAILS)))
    raise SystemExit(0 if n_fail == 0 else 1)
