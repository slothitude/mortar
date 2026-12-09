"""MORTAR body emergence - BODIES (organs bound into coherent assemblies).

A Body = {id, members (organ ids), binding_evidence (proposal refs),
validity_conditions, state}. The states are the doctrine's lifecycle:
emergent (a proposal survived the M13 law and the body is born) -> confirmed
(the common-cause control could not kill it: the binding survived
intervention) -> split (a member decoupled in a later window and left with
evidence) -> dissolved (no coherent body remains).

THE LEDGER IS THE STRUCTURAL HISTORY: births, bindings, splits and
dissolutions are recorded as ledger events on the "structure" channel,
reusing the bus.Signal shape (domain, obj, act, payload), position-ordered,
NO clocks - the time law (organs.py set this precedent for structural
signals; ledger.py: order = position, never wall-clock). A body's history is
read back as an ordered chain, and the chain IS the audit.

LAWS:
- organ ids are evidence signatures (organ_pool.py); a body's members are
  organ ids, never node ids.
- a body keeps its evidence: every state change carries the proposal refs and
  the measured verdicts that justify it (the evidence-signature law).
- events are append-only; nothing is deleted. A split removes a member; the
  removed organ simply returns to Air - free again.
- deterministic: ids derived from members (sha1 of the sorted member list),
  no counters, no RNG.

Run: python bodies.py   (self-check: lifecycle, event shape, no clocks,
                         persistence round-trip - exit 0)
"""
import hashlib
import json
import os
from pathlib import Path

# -- canon constants ---------------------------------------------------------
STRUCTURE_DOMAIN = "structure"     # the ledger channel bodies live on
MODEL_VERSION = "bodies-v0"

BODY_ACTS = ("body_born", "body_bound", "body_split", "body_dissolved")
BODY_STATES = ("emergent", "confirmed", "split", "dissolved")
MIN_MEMBERS = 2                    # below this there is no body, only Air


def body_id_for(member_ids):
    """Deterministic body id from the member signature set."""
    h = hashlib.sha1("|".join(sorted(member_ids)).encode("utf-8")).hexdigest()
    return "body:%s" % h[:8]


# ---------------------------------------------------------------------------
class Body:
    """A coherent assembly of free organs, honestly statused."""

    def __init__(self, members, binding_evidence=None, validity_conditions=None,
                 state="emergent", evidence=None, body_id=None, born_in=None):
        self.members = list(members)
        if len(set(self.members)) != len(self.members):
            raise ValueError("duplicate members in a body")
        if len(self.members) < MIN_MEMBERS and state != "dissolved":
            raise ValueError("a body needs at least %d organs"
                             % MIN_MEMBERS)   # a dissolved body may have
                                              # fewer: it dissolved because
                                              # it lost them
        self.body_id = body_id or body_id_for(self.members)
        self.binding_evidence = list(binding_evidence or [])  # proposal refs
        self.validity_conditions = list(validity_conditions or [])
        if state not in BODY_STATES:
            raise ValueError("bad body state %r" % state)
        self.state = state
        self.evidence = list(evidence or [])
        self.born_in = born_in

    @property
    def alive(self):
        return self.state != "dissolved"

    def add_evidence(self, ref):
        if not isinstance(ref, str) or not ref.strip():
            raise ValueError("evidence refs must be non-empty strings")
        self.evidence.append(ref)

    def to_dict(self):
        return {"body_id": self.body_id, "members": list(self.members),
                "binding_evidence": list(self.binding_evidence),
                "validity_conditions": list(self.validity_conditions),
                "state": self.state, "evidence": list(self.evidence),
                "born_in": self.born_in, "model_version": MODEL_VERSION}

    @classmethod
    def from_dict(cls, d):
        return cls(d["members"], binding_evidence=d.get("binding_evidence"),
                   validity_conditions=d.get("validity_conditions"),
                   state=d["state"], evidence=d.get("evidence"),
                   body_id=d.get("body_id"), born_in=d.get("born_in"))


# ---------------------------------------------------------------------------
class StructureLedger:
    """Ledger events on the structure channel: bus.Signal shape, position
    ordered, no clocks. Append-only; the log IS the structural history."""

    def __init__(self):
        self.events = []

    def emit(self, act, obj, payload):
        if act not in BODY_ACTS:
            raise ValueError("act must be one of %s, got %r" % (BODY_ACTS, act))
        entry = {"seq": len(self.events), "domain": STRUCTURE_DOMAIN,
                 "obj": obj, "act": act, "payload": dict(payload)}
        self.events.append(entry)
        return entry

    def history(self, act=None, obj=None):
        return [(e["seq"], e) for e in self.events
                if (act is None or e["act"] == act)
                and (obj is None or e["obj"] == obj)]

    def chain_of(self, body_id):
        return [(e["seq"], e) for e in self.events if e["obj"] == body_id]

    def counts(self):
        out = {a: 0 for a in BODY_ACTS}
        for e in self.events:
            out[e["act"]] += 1
        return out

    def assert_no_clocks(self):
        for e in self.events:
            if "ts" in e or "time" in e:
                raise ValueError("clock leaked into the structure ledger")

    def to_json(self):
        return json.dumps({"model_version": MODEL_VERSION,
                           "events": self.events}, indent=1, sort_keys=True)


# ---------------------------------------------------------------------------
class BodyRegistry:
    """Bodies + their ledger. Every state change emits its event here."""

    def __init__(self, ledger=None):
        self.ledger = ledger or StructureLedger()
        self.bodies = {}

    def get(self, body_id):
        return self.bodies.get(body_id)

    def body_of(self, organ_id):
        """The alive body currently holding this organ, if any."""
        for b in self.bodies.values():
            if b.alive and organ_id in b.members:
                return b
        return None

    # -- lifecycle ------------------------------------------------------------
    def birth(self, members, proposal_ref, validity_conditions, window):
        """A body EMERGES from proposals that survived the M13 law."""
        body = Body(members, binding_evidence=[proposal_ref],
                    validity_conditions=validity_conditions,
                    state="emergent", born_in=window)
        existing = self.bodies.get(body.body_id)
        if existing is not None and existing.alive:
            return existing, None
        self.bodies[body.body_id] = body
        ev = self.ledger.emit("body_born", body.body_id, {
            "members": list(body.members), "proposal": proposal_ref,
            "window": window, "state": body.state})
        body.add_evidence("born: " + ev["payload"]["proposal"])
        return body, ev

    def bind(self, body, proposal_ref, note=""):
        """One binding confirmed into the body (the do-operator held)."""
        if not body.alive:
            raise ValueError("cannot bind into a dead body")
        body.state = "confirmed"
        if proposal_ref not in body.binding_evidence:
            body.binding_evidence.append(proposal_ref)
        body.add_evidence("bound: %s %s" % (proposal_ref, note))
        ev = self.ledger.emit("body_bound", body.body_id, {
            "proposal": proposal_ref, "note": note, "members": list(body.members),
            "state": body.state})
        return ev

    def split(self, body, leaving_member, evidence_note):
        """A body losing members WITH EVIDENCE: the member decoupled in a
        later window; it returns to Air. If too little remains, the body
        dissolves - and both events are recorded."""
        if not body.alive:
            raise ValueError("cannot split a dead body")
        if leaving_member not in body.members:
            raise ValueError("member %r is not in body %s"
                             % (leaving_member, body.body_id))
        body.members.remove(leaving_member)
        body.state = "split"
        body.add_evidence("split: %s left (%s)" % (leaving_member,
                                                   evidence_note))
        ev = self.ledger.emit("body_split", body.body_id, {
            "leaving_member": leaving_member, "note": evidence_note,
            "remaining_members": list(body.members), "state": body.state})
        dissolved_ev = None
        if len(body.members) < MIN_MEMBERS:
            dissolved_ev = self.dissolve(
                body, "fewer than %d members remain after the split"
                % MIN_MEMBERS)
        return ev, dissolved_ev

    def dissolve(self, body, reason):
        """The body is refuted or emptied: recorded, never deleted."""
        if not body.alive:
            return None
        body.state = "dissolved"
        body.add_evidence("dissolved: " + reason)
        ev = self.ledger.emit("body_dissolved", body.body_id, {
            "reason": reason, "members": list(body.members),
            "state": body.state})
        return ev

    # -- persistence: atomic temp + rename (organs.py precedent) -------------
    def to_json(self):
        return json.dumps({
            "model_version": MODEL_VERSION,
            "bodies": {bid: b.to_dict()
                       for bid, b in sorted(self.bodies.items())},
            "events": self.ledger.events,
        }, indent=1, sort_keys=True)

    def persist(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(self.to_json() + "\n", encoding="utf-8")
        os.replace(tmp, path)
        return path

    @classmethod
    def load(cls, path):
        path = Path(path)
        reg = cls()
        if not path.exists():
            return reg
        doc = json.loads(path.read_text(encoding="utf-8"))
        for bid, d in doc.get("bodies", {}).items():
            reg.bodies[bid] = Body.from_dict(d)
        reg.ledger.events = list(doc.get("events", []))
        reg.ledger.assert_no_clocks()
        return reg


# ---------------------------------------------------------------------------
def main():
    checks = []

    def check(label, cond, detail=""):
        checks.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", label,
                               (" - " + detail) if detail else ""))

    print("=== MORTAR bodies - assemblies on the structure channel (self-check) ===")

    oa, ob = "org[a+b+c]@w1", "org[p+q+r]@w1"
    oc, od = "org[m+n+o]@w1", "org[d+e+f]@w1"

    reg = BodyRegistry()
    body, ev = reg.birth([oa, ob], "proposal[%s+%s]" % (oa, ob),
                         ["coupling >= 0.50 in every observed episode",
                          "do-effect >= 0.50 in every intervention episode"],
                         "w1")
    check("birth: body emergent, event on the structure channel",
          body.state == "emergent" and ev["domain"] == "structure"
          and ev["act"] == "body_born")
    check("body id derived from members, deterministic",
          body.body_id == body_id_for([oa, ob])
          and body.body_id == body_id_for([ob, oa]), body.body_id)
    check("validity conditions carried",
          len(body.validity_conditions) == 2)

    ev2 = reg.bind(body, "proposal[%s+%s]" % (oa, ob), "do-effect 0.94")
    check("bind: confirmed, second event recorded",
          body.state == "confirmed" and ev2["act"] == "body_bound")

    body2, _ = reg.birth([oc, oa], "proposal[%s+%s]" % (oc, oa), [], "w1")
    reg.bind(body2, "proposal[%s+%s]" % (oc, oa), "do-effect 0.91")
    merged = reg.body_of(oc)
    check("a three-organ assembly is two bodies sharing an organ until the "
          "experiment merges them by member set",
          merged is not None and merged.body_id != body.body_id)

    ev3, ev4 = reg.split(body, ob, "coupling failed in w2 episodes [6, 7]")
    check("a two-organ body that loses a member dissolves (both events)",
          ev3["act"] == "body_split"
          and ev4 is not None and ev4["act"] == "body_dissolved"
          and not body.alive)
    check("split event names the leaving member and what remained",
          ev3["payload"]["leaving_member"] == ob
          and ev3["payload"]["remaining_members"] == [oa])

    # a THREE-organ assembly survives losing one member: split, still alive
    body5, _ = reg.birth([oa, ob, oc], "proposal[triplet]", [], "w1")
    e5, e6 = reg.split(body5, ob, "decoupled in w2")
    check("a three-organ body survives member loss: split, alive, reduced",
          e5["act"] == "body_split" and e6 is None
          and body5.alive and body5.members == [oa, oc]
          and body5.state == "split")
    check("the leaving organ returns to Air: no alive body holds it",
          reg.body_of(ob) is None)

    # emergent body refuted by the control: dissolved, never deleted
    body4, _ = reg.birth([oa, od], "proposal[%s+%s]" % (oa, od), [], "w1")
    ev5 = reg.dissolve(body4, "common-cause: do-effect 0.04")
    check("a refuted emergent body dissolves with its reason recorded",
          ev5["act"] == "body_dissolved" and body4.state == "dissolved")

    # ledger law: shape, position order, no clocks, append-only
    counts = reg.ledger.counts()
    check("all four structural acts recorded",
          counts == {"body_born": 4, "body_bound": 2, "body_split": 2,
                     "body_dissolved": 2}, str(counts))
    check("events carry the bus.Signal shape and are position-ordered",
          all(set(e) == {"seq", "domain", "obj", "act", "payload"}
              for e in reg.ledger.events)
          and [e["seq"] for e in reg.ledger.events]
          == list(range(len(reg.ledger.events))))
    check("no clocks in the structural history (the time law)",
          all("ts" not in e and "time" not in e for e in reg.ledger.events))
    check("chain_of returns the ordered history of one body",
          [e["act"] for _, e in reg.ledger.chain_of(body.body_id)]
          == ["body_born", "body_bound", "body_split", "body_dissolved"])

    # bad acts refused
    try:
        reg.ledger.emit("body_merged", "x", {})
        ok = False
    except ValueError:
        ok = True
    check("acts outside the canon are refused", ok)

    # persistence round-trip (atomic temp+rename)
    path = Path(__file__).resolve().parent / "data" / "_bodies_selfcheck.json"
    path.unlink(missing_ok=True)
    reg.persist(path)
    reg2 = BodyRegistry.load(path)
    check("persistence round-trip keeps bodies and events",
          reg2.to_json() == reg.to_json())
    path.unlink(missing_ok=True)

    print("\n%s (%d/%d)" % ("ALL CHECKS PASS" if all(checks) else
                            "FAILURES PRESENT", sum(checks), len(checks)))
    raise SystemExit(0 if all(checks) else 1)


if __name__ == "__main__":
    main()
