"""MORTAR organs — Phase 2. The compartment schema for noun/verb node organisms.

A compartment is one latent first-order state of a node:

    dx/dt = (u - x) / tau            (the spec's first-order compartment form;
                                      diagonal A to start — couplings record the
                                      sparse off-diagonal terms for the later
                                      dx/dt = Ax + Bu coupling step)

Discovery (Phase 3/4) fills this schema from observations; the schema NEVER
invents a candidate_function — that field stays None unless an external source
attaches one, with provenance.

LAWS (schema layer, per the spec and ORGANS_INTEGRATION.md):
- no invented candidate_function: None until externally attached WITH a source;
  persistence stores the source descriptor, never a fabricated callable.
- no fixed universal compartment count: k is whatever discovery earned.
- discovery_status is honest at every stage; INSUFFICIENT_EVIDENCE is
  first-class (below the observation floor => zero compartments, no invention).
- deterministic: no RNG anywhere in this module.
- structural changes (compartment born / merged / retired) are recorded as
  ledger-compatible signals reusing the bus.Signal shape — (domain, obj, act,
  payload), position-ordered, NO clocks (the time law).
- noun and verb organisms NEVER share a compartment id space: every
  compartment_id is kind-prefixed ("noun:..." / "verb:..."), enforced at
  construction, at attachment, and auditable across the whole store.
- organisms attach OFF the walls (keyed by node_id "domain.obj"); wall seeds
  stay pure (integration rule 2).

Run: python organs.py   (schema self-check: round-trips, id-space law,
                         structural signals, honest insufficiency — exit 0)
"""
import json
import os
import re
from pathlib import Path

# -- canon constants ---------------------------------------------------------
ORGANS_DOMAIN = "organs"                     # ledger signal domain for this tier
MODEL_VERSION = "organs-v0"

NODE_KINDS = ("noun", "verb")
DISCOVERY_STATUSES = (
    "insufficient_evidence",   # below the observation floor — first-class, honest
    "one_candidate",           # exactly one retained compartment, not yet settled
    "multiple_candidates",     # >1 retained compartments, selection not settled
    "discovery_uncertain",     # stability check failed (or canon emptied the set)
    "discovered",              # all retained compartments confirmed
)
COMPARTMENT_STATUSES = ("candidate", "confirmed", "retired")
STRUCTURAL_ACTS = ("compartment born", "merged", "retired")

MIN_OBSERVATIONS_FOR_DISCOVERY = 24   # below this, discovery is honestly refused

_NODE_ID_RE = re.compile(r"^[A-Za-z0-9_]+\.[A-Za-z0-9_.\-]+$")
_COMP_ID_RE = re.compile(r"^(noun|verb):[A-Za-z0-9_]+\.[A-Za-z0-9_.\-]+:[A-Za-z0-9_.\-]+$")


def _r6(x):
    """Round for stable JSON bytes (deterministic persistence)."""
    return None if x is None else round(float(x), 6)


# ---------------------------------------------------------------------------
class Compartment:
    """One latent first-order state of a node.

    compartment_id   kind-prefixed, globally unique: "<kind>:<node_id>:<label>"
    node_id          the owning node ("domain.obj")
    latent_dimension state dimension (1 for the first-order v0 form)
    candidate_function  NEVER invented — None until an external source attaches
                        one (attach_candidate_function requires provenance)
    state            current internal state (runtime), or None
    response_time    tau of dx/dt = (u - x)/tau, or None (not yet fitted)
    couplings        sparse off-diagonal terms: [{"to": comp_id, "coefficient": w}]
    evidence         ordered evidence refs (observations, ledger positions,
                     discovery provenance) — the compartment law: every
                     discovered compartment carries its evidence
    confidence       discovery confidence in [0,1], or None
    status           "candidate" | "confirmed" | "retired"
    """

    def __init__(self, compartment_id, node_id, latent_dimension=1,
                 candidate_function=None, state=None, response_time=None,
                 couplings=None, evidence=None, confidence=None,
                 status="candidate"):
        if not _COMP_ID_RE.match(compartment_id or ""):
            raise ValueError(
                f"compartment_id must be '<noun|verb>:<domain.obj>:<label>', "
                f"got {compartment_id!r} (noun/verb id spaces never share)")
        if status not in COMPARTMENT_STATUSES:
            raise ValueError(f"bad compartment status {status!r}")
        self.compartment_id = compartment_id
        self.node_id = node_id
        self.latent_dimension = int(latent_dimension)
        self.candidate_function = candidate_function      # None = never invented
        self.candidate_function_source = None             # external provenance
        self.state = state
        self.response_time = response_time
        self.couplings = list(couplings or [])
        self.evidence = list(evidence or [])
        self.confidence = confidence
        self.status = status

    # -- identity ------------------------------------------------------------
    @property
    def kind(self):
        """Node kind implied by the id prefix (the id-space law, structural)."""
        return self.compartment_id.split(":", 1)[0]

    @property
    def label(self):
        return self.compartment_id.rsplit(":", 1)[-1]

    @property
    def is_alive(self):
        return self.status != "retired"

    def add_evidence(self, ref):
        if not isinstance(ref, str) or not ref.strip():
            raise ValueError("evidence refs must be non-empty strings")
        self.evidence.append(ref)

    def add_coupling(self, to_compartment_id, coefficient):
        if to_compartment_id == self.compartment_id:
            raise ValueError("a compartment cannot couple to itself")
        self.couplings.append({"to": to_compartment_id,
                               "coefficient": _r6(coefficient)})

    def attach_candidate_function(self, fn, source):
        """Attach an EXTERNAL candidate function with provenance. Never called
        by discovery — the schema never invents dynamics."""
        if not isinstance(source, str) or not source.strip():
            raise ValueError(
                "candidate_function requires an external source string; "
                "it is NEVER invented by the schema or the discovery engine")
        self.candidate_function = fn
        self.candidate_function_source = source

    # -- persistence -----------------------------------------------------------
    def to_dict(self):
        # candidate_function serializes as its SOURCE DESCRIPTOR only (or None):
        # the callable is never fabricated back on load — honest provenance.
        cf = self.candidate_function_source if self.candidate_function is not None else None
        return {
            "compartment_id": self.compartment_id,
            "node_id": self.node_id,
            "latent_dimension": self.latent_dimension,
            "candidate_function": cf,
            "state": _r6(self.state) if isinstance(self.state, float) else self.state,
            "response_time": _r6(self.response_time),
            "couplings": [dict(c) for c in self.couplings],
            "evidence": list(self.evidence),
            "confidence": _r6(self.confidence),
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, d):
        comp = cls(
            d["compartment_id"], d["node_id"],
            latent_dimension=d.get("latent_dimension", 1),
            candidate_function=None,               # never reconstructed (law)
            state=d.get("state"),
            response_time=d.get("response_time"),
            couplings=d.get("couplings", []),
            evidence=d.get("evidence", []),
            confidence=d.get("confidence"),
            status=d.get("status", "candidate"),
        )
        comp.candidate_function_source = d.get("candidate_function")
        return comp


# ---------------------------------------------------------------------------
class NodeOrganism:
    """The organ model of ONE node: k discovered compartments, honestly statused."""

    def __init__(self, node_id, node_kind, model_version=MODEL_VERSION,
                 discovery_status="insufficient_evidence", model_confidence=None,
                 observation_count=0, last_updated_seq=None):
        if node_kind not in NODE_KINDS:
            raise ValueError(f"node_kind must be one of {NODE_KINDS}, got {node_kind!r}")
        if not _NODE_ID_RE.match(node_id or ""):
            raise ValueError(f"node_id must be 'domain.obj', got {node_id!r}")
        if discovery_status not in DISCOVERY_STATUSES:
            raise ValueError(f"bad discovery_status {discovery_status!r}")
        self.node_id = node_id
        self.node_kind = node_kind
        self.model_version = model_version
        self.discovery_status = discovery_status
        self.compartments = []
        self.model_confidence = model_confidence
        self.observation_count = int(observation_count)
        self.last_updated_seq = last_updated_seq

    # -- identity / id space ---------------------------------------------------
    def make_compartment_id(self, label):
        """Kind-prefixed compartment id — the structural noun/verb separation.
        The prefix comes from the ORGANISM's kind, never from the caller."""
        return f"{self.node_kind}:{self.node_id}:{label}"

    @property
    def compartment_count(self):
        return len(self.compartments)

    def compartment(self, compartment_id):
        for c in self.compartments:
            if c.compartment_id == compartment_id:
                return c
        return None

    # -- observations -----------------------------------------------------------
    def note_observations(self, count_new, last_seq):
        if count_new < 0:
            raise ValueError("count_new must be >= 0")
        self.observation_count += int(count_new)
        if last_seq is not None:
            self.last_updated_seq = last_seq

    # -- structural operations (each returns a ledger-shaped signal or None) ----
    def add_compartment(self, comp):
        """Birth a compartment. Emits the 'compartment born' signal."""
        if not isinstance(comp, Compartment):
            raise TypeError("add_compartment expects a Compartment")
        if comp.kind != self.node_kind:
            raise ValueError(
                f"id-space law violated: compartment {comp.compartment_id!r} is "
                f"{comp.kind}-spaced but organism {self.node_id!r} is "
                f"{self.node_kind}-spaced")
        if comp.node_id != self.node_id:
            raise ValueError(f"compartment belongs to node {comp.node_id!r}, not {self.node_id!r}")
        if self.compartment(comp.compartment_id) is not None:
            raise ValueError(f"compartment id already used: {comp.compartment_id!r}")
        self.compartments.append(comp)
        return self._signal("compartment born", {
            "compartment_id": comp.compartment_id, "status": comp.status,
            "response_time": _r6(comp.response_time),
        })

    def retire_compartment(self, compartment_id, reason):
        comp = self.compartment(compartment_id)
        if comp is None:
            raise ValueError(f"no compartment {compartment_id!r} on {self.node_id!r}")
        if comp.status == "retired":
            return None
        comp.status = "retired"
        comp.add_evidence(f"retired: {reason}")
        return self._signal("retired", {
            "compartment_id": compartment_id, "reason": reason,
        })

    def merge_compartments(self, keep_id, drop_id, note=""):
        """Merge a redundant compartment into a keeper: the drop is retired and
        the act is recorded as 'merged' (redundant dimensions are never kept)."""
        keep, drop = self.compartment(keep_id), self.compartment(drop_id)
        if keep is None or drop is None:
            raise ValueError("merge needs two existing compartments")
        if keep_id == drop_id:
            raise ValueError("cannot merge a compartment into itself")
        if keep.status == "retired" or drop.status == "retired":
            raise ValueError("merge operands must be alive")
        drop.status = "retired"
        drop.add_evidence(f"merged into {keep_id}: {note}")
        keep.add_evidence(f"absorbed {drop_id} (redundant dimension): {note}")
        return self._signal("merged", {
            "kept": keep_id, "dropped": drop_id, "note": note,
        })

    def confirm_compartment(self, compartment_id, note=""):
        comp = self.compartment(compartment_id)
        if comp is None:
            raise ValueError(f"no compartment {compartment_id!r} on {self.node_id!r}")
        comp.status = "confirmed"
        if note:
            comp.add_evidence(note)

    # -- honest status -----------------------------------------------------------
    def refresh_status(self, uncertain=False):
        """Recompute discovery_status honestly from the current fields.
        INSUFFICIENT_EVIDENCE is first-class: below the observation floor the
        organism must carry zero compartments."""
        alive = [c for c in self.compartments if c.is_alive]
        confirmed = [c for c in alive if c.status == "confirmed"]
        candidates = [c for c in alive if c.status == "candidate"]
        if self.observation_count < MIN_OBSERVATIONS_FOR_DISCOVERY:
            if self.compartments:
                raise ValueError(
                    "honesty violation: insufficient evidence but compartments exist")
            status = "insufficient_evidence"
        elif uncertain:
            status = "discovery_uncertain"
        elif confirmed and not candidates:
            status = "discovered"
        elif confirmed and candidates:
            status = "multiple_candidates"
        elif candidates:
            status = "one_candidate" if len(candidates) == 1 else "multiple_candidates"
        else:
            status = "discovery_uncertain"   # enough observations, nothing survived
        self.discovery_status = status
        return status

    # -- persistence --------------------------------------------------------------
    def to_dict(self):
        d = {
            "node_id": self.node_id,
            "node_kind": self.node_kind,
            "model_version": self.model_version,
            "compartment_count": self.compartment_count,
            "discovery_status": self.discovery_status,
            "compartments": [c.to_dict() for c in self.compartments],
            "model_confidence": _r6(self.model_confidence),
            "observation_count": self.observation_count,
            "last_updated_seq": self.last_updated_seq,
        }
        return d

    @classmethod
    def from_dict(cls, d):
        org = cls(
            d["node_id"], d["node_kind"],
            model_version=d.get("model_version", MODEL_VERSION),
            discovery_status=d.get("discovery_status", "insufficient_evidence"),
            model_confidence=d.get("model_confidence"),
            observation_count=d.get("observation_count", 0),
            last_updated_seq=d.get("last_updated_seq"),
        )
        comps = [Compartment.from_dict(c) for c in d.get("compartments", [])]
        ids = [c.compartment_id for c in comps]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate compartment ids in stored organism {org.node_id!r}")
        if d.get("compartment_count", len(comps)) != len(comps):
            raise ValueError(
                f"stored compartment_count disagrees with compartments for {org.node_id!r}")
        for c in comps:
            if c.kind != org.node_kind:
                raise ValueError(
                    f"stored id-space violation on {org.node_id!r}: {c.compartment_id!r}")
            org.compartments.append(c)
        return org

    # -- helpers -------------------------------------------------------------------
    def _signal(self, act, payload):
        return {"domain": ORGANS_DOMAIN, "obj": self.node_id, "act": act,
                "payload": payload}


# ---------------------------------------------------------------------------
class OrganismStore:
    """Organisms keyed by node_id ("domain.obj" addressing, fleet-consistent),
    persisted to data/organism_models.json (atomic temp+rename), loaded on init.
    Structural changes are recorded as ledger-shaped signals, position-ordered."""

    def __init__(self, path=None):
        self.path = Path(path) if path else \
            Path(__file__).resolve().parent / "data" / "organism_models.json"
        self.organisms = {}
        self.signals = []          # structural log; list index IS the position
        self._alive = {}           # last-stored alive compartment ids per node
        self._load()

    # -- access ------------------------------------------------------------------
    def get(self, node_id):
        return self.organisms.get(node_id)

    def get_or_create(self, node_id, node_kind):
        org = self.organisms.get(node_id)
        if org is None:
            org = NodeOrganism(node_id, node_kind)
            self.organisms[node_id] = org
        elif org.node_kind != node_kind:
            raise ValueError(f"node {node_id!r} already stored as {org.node_kind!r}")
        return org

    # -- structural ops (organism mutation + signal + persist) ---------------------
    def put(self, organism, note=""):
        """Store an organism; diff against the last-stored alive-compartment
        snapshot and record born/retired signals for any change. (A snapshot,
        not the previous object: callers mutate organisms in place.)"""
        old_alive = self._alive.get(organism.node_id, set())
        new_alive = {c.compartment_id for c in organism.compartments if c.is_alive}
        self.organisms[organism.node_id] = organism
        self._alive[organism.node_id] = set(new_alive)
        for cid in sorted(new_alive - old_alive):
            c = organism.compartment(cid)
            self.signals.append(_log_entry(len(self.signals), organism.node_id,
                                           "compartment born",
                                           {"compartment_id": cid,
                                            "response_time": _r6(c.response_time),
                                            "note": note}))
        for cid in sorted(old_alive - new_alive):
            self.signals.append(_log_entry(len(self.signals), organism.node_id,
                                           "retired",
                                           {"compartment_id": cid, "note": note}))
        return self._persist()

    def merge(self, node_id, keep_id, drop_id, note=""):
        """Record an explicit merge of two live compartments (redundant-dimension law)."""
        org = self.organisms.get(node_id)
        if org is None:
            raise ValueError(f"no organism for {node_id!r}")
        sig = org.merge_compartments(keep_id, drop_id, note)
        self._alive.setdefault(node_id, set()).discard(drop_id)
        self.signals.append(_log_entry(len(self.signals), node_id, "merged",
                                       sig["payload"]))
        return self._persist()

    def record_signal(self, node_id, act, payload):
        """Append an already-shaped structural signal (position = log length)."""
        if act not in STRUCTURAL_ACTS:
            raise ValueError(f"act must be one of {STRUCTURAL_ACTS}, got {act!r}")
        self.signals.append(_log_entry(len(self.signals), node_id, act, payload))
        return self._persist()

    # -- ledger-compatible views (the time law: order = position) -------------------
    def structural_log(self):
        return list(self.signals)

    def chain_of(self, node_id):
        """The ordered structural event sequence for one node (ledger.chain_of shape)."""
        return [(i, s) for i, s in enumerate(self.signals) if s["obj"] == node_id]

    # -- id-space audit (T7) ----------------------------------------------------------
    def id_space_report(self):
        spaces = {k: set() for k in NODE_KINDS}
        for org in self.organisms.values():
            for c in org.compartments:
                spaces[c.kind].add(c.compartment_id)
        return {"noun": sorted(spaces["noun"]), "verb": sorted(spaces["verb"]),
                "disjoint": not (spaces["noun"] & spaces["verb"])}

    def assert_id_spaces_disjoint(self):
        rep = self.id_space_report()
        if not rep["disjoint"]:
            raise ValueError(
                f"noun/verb compartment id spaces overlap: "
                f"{sorted(set(rep['noun']) & set(rep['verb']))}")
        return rep

    # -- persistence: atomic temp + rename ---------------------------------------------
    def to_json(self):
        doc = {
            "model_version": MODEL_VERSION,
            "min_observations_for_discovery": MIN_OBSERVATIONS_FOR_DISCOVERY,
            "organisms": {nid: self.organisms[nid].to_dict()
                          for nid in sorted(self.organisms)},
            "signals": [dict(s) for s in self.signals],
        }
        return json.dumps(doc, indent=1, sort_keys=True)

    def _persist(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(self.to_json() + "\n", encoding="utf-8")
        os.replace(tmp, self.path)          # atomic on the same volume
        return self.path

    def _load(self):
        if not self.path.exists():
            return
        doc = json.loads(self.path.read_text(encoding="utf-8"))
        for nid, d in doc.get("organisms", {}).items():
            org = NodeOrganism.from_dict(d)
            self.organisms[nid] = org
            self._alive[nid] = {c.compartment_id for c in org.compartments if c.is_alive}
        self.signals = list(doc.get("signals", []))
        self.assert_id_spaces_disjoint()


def _log_entry(seq, obj, act, payload):
    """Ledger-shaped structural signal: (domain, obj, act, payload) + position."""
    return {"seq": seq, "domain": ORGANS_DOMAIN, "obj": obj, "act": act,
            "payload": dict(payload)}


# ---------------------------------------------------------------------------
def main():
    """Schema self-check (deterministic, no RNG): round-trips, the id-space
    law, structural signals, honest insufficiency. Exit 0 required."""
    checks = []

    def check(label, cond, detail=""):
        checks.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))

    print("=== MORTAR organs — Phase 2 schema self-check ===")

    # 1. round-trip, both kinds
    for kind in NODE_KINDS:
        org = NodeOrganism("workshop.probe", kind)
        comp = Compartment(org.make_compartment_id("c1"), "workshop.probe",
                           response_time=5.0, evidence=["observation seq=1"],
                           confidence=0.9, status="confirmed")
        org.add_compartment(comp)
        org.note_observations(40, 40)
        org.refresh_status()
        org2 = NodeOrganism.from_dict(json.loads(json.dumps(org.to_dict())))
        check(f"{kind} organism JSON round-trip",
              org2.to_dict() == org.to_dict() and org2.compartment_count == 1)

    # 2. id-space law: cross-kind attachment is structurally impossible
    noun = NodeOrganism("workshop.battery", "noun")
    verb = NodeOrganism("garage.tyre_change", "verb")
    try:
        noun.add_compartment(Compartment(verb.make_compartment_id("s1"),
                                         "workshop.battery"))
        ok = False
    except ValueError:
        ok = True
    check("noun organism rejects a verb-spaced compartment id", ok)
    check("noun/verb id prefixes differ structurally",
          noun.make_compartment_id("x").startswith("noun:")
          and verb.make_compartment_id("x").startswith("verb:")
          and noun.make_compartment_id("x") != verb.make_compartment_id("x"))

    # 3. structural signals, ledger-shaped, position-ordered, no clocks
    _sc_path = Path(__file__).resolve().parent / "data" / "_organs_selfcheck.json"
    _sc_path.unlink(missing_ok=True)     # idempotent self-check (no stale state)
    store = OrganismStore(path=_sc_path)
    store.get_or_create("workshop.battery", "noun").note_observations(60, 60)
    store.get_or_create("workshop.battery", "noun").refresh_status()
    n0 = store.get("workshop.battery")
    store.put(n0)
    c1 = Compartment(n0.make_compartment_id("c1"), "workshop.battery", response_time=2.0,
                     status="confirmed")
    n0.add_compartment(c1)
    store.put(n0)
    c2 = Compartment(n0.make_compartment_id("c2"), "workshop.battery", response_time=50.0,
                     status="confirmed")
    n0.add_compartment(c2)
    store.put(n0)
    store.merge("workshop.battery", n0.make_compartment_id("c1"),
                n0.make_compartment_id("c2"),
                note="redundant dimension (corr 0.99)")
    acts = [(s["act"], s["obj"]) for _, s in store.chain_of("workshop.battery")]
    check("structural signals born/merged recorded in position order",
          [a for a, _ in acts] == ["compartment born", "compartment born", "merged"]
          and all(a in STRUCTURAL_ACTS for a, _ in acts), str(acts))
    check("signals carry the ledger Signal shape (domain,obj,act,payload)",
          all(set(s) == {"seq", "domain", "obj", "act", "payload"}
              for s in store.signals)
          and all(s["domain"] == ORGANS_DOMAIN for s in store.signals))
    check("no timestamps in the structural log (time law)",
          all("ts" not in s and "time" not in s for s in store.signals))

    # 4. honest insufficiency is enforced, not just allowed
    thin = NodeOrganism("workshop.thin", "noun")
    thin.note_observations(10, 10)
    try:
        thin.add_compartment(Compartment(thin.make_compartment_id("c1"), "workshop.thin"))
        thin.refresh_status()
        ok = False
    except ValueError:
        ok = True
    check("insufficient evidence + a compartment = rejected (no invention)", ok)
    thin_clean = NodeOrganism("workshop.thin", "noun")
    thin_clean.note_observations(10, 10)
    thin_clean.refresh_status()
    check("insufficient node reports insufficient_evidence with 0 compartments",
          thin_clean.discovery_status == "insufficient_evidence"
          and thin_clean.compartment_count == 0)

    # 5. candidate_function law: attach requires external provenance
    c = Compartment(noun.make_compartment_id("cf"), "workshop.battery")
    try:
        c.attach_candidate_function(lambda u: u, "")
        ok = False
    except ValueError:
        ok = True
    check("candidate_function without a source is refused (never invented)", ok)
    c.attach_candidate_function(lambda u: u, "teacher.py:supplied-function")
    d = c.to_dict()
    check("persistence stores the source descriptor, never a fabricated callable",
          d["candidate_function"] == "teacher.py:supplied-function"
          and Compartment.from_dict(d).candidate_function is None)

    rep = store.assert_id_spaces_disjoint()
    check("store id-space audit: noun/verb disjoint", rep["disjoint"])

    store.path.unlink(missing_ok=True)   # self-check artifact cleaned up
    print(f"\n{'ALL CHECKS PASS' if all(checks) else 'FAILURES PRESENT'} "
          f"({sum(checks)}/{len(checks)})")
    raise SystemExit(0 if all(checks) else 1)


if __name__ == "__main__":
    main()
