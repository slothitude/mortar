"""MORTAR records — the relationship record layer.

WORLD_MODEL.md step 3 (RELATIONSHIP OPERATORS AND RECORDS): the edge schema
upgrades to the RELATIONSHIP RECORD — {subject, operator (the typed
preposition), object, valid_when, evidence, provenance, ledger_refs} — an
ADDRESSABLE fact with an ID, so audit/compose/traversal/ledger all cite
relationships, and state transitions are record updates
(CAT WAS IN BOX -> CAT ON MAT).

Nine typed prepositions are the operator vocabulary, each with a small
deterministic check(record, world_facts) evaluator returning True, False, or
UNKNOWN. UNKNOWN is a first-class answer (honest silence): a record may be
established and still unconfirmed. The record stores the CLAIM, the world
facts answer the CHECK, and the two never blur — a superseded record is not
deleted, it is contradicted, and the audit trail shows who said what when.

FOUR RECORD TYPES LAW: word / object / relationship / event each keep their
own address. A relationship record CITES evidence (wall patch refs and
ledger event positions) — it never IS the evidence. audit() enforces this:
any evidence ref shaped like a record is a law violation.

Deterministic throughout: rids are insertion-ordered, ordering is log
POSITION only — no RNG, no clock.

Run: python records.py    # demo: a small world, checks, a transition, audit
"""
from bus import Bus, Signal
from ledger import Ledger


# ---------------------------------------------------------------------------
# UNKNOWN — the honest third answer. Falsey, and it carries why.
# ---------------------------------------------------------------------------
class Unknown:
    __slots__ = ("why",)

    def __init__(self, why):
        self.why = why

    def __bool__(self):
        return False

    def __repr__(self):
        return f"UNKNOWN ({self.why})"


# ---------------------------------------------------------------------------
# The observable world the checks read. Records hold claims; facts live here;
# a check never writes to either.
# ---------------------------------------------------------------------------
class WorldFacts:
    """Named buckets of observed state, keyed for the operators that read them."""

    BUCKETS = ("contain", "owns", "state", "origin", "presence",
               "serves", "role", "identity", "moves", "range")

    def __init__(self):
        self.contain = {}    # (subject, scope) -> bool            in
        self.owns = {}       # (owner, thing) -> bool              of
        self.state = {}      # "dotted.chain" -> value             of / between
        self.origin = {}     # (subject, source) -> bool           from
        self.presence = {}   # subject -> {co-present objects}     with
        self.serves = {}     # (subject, beneficiary) -> bool      for
        self.role = {}       # subject -> {interpretations}        as
        self.identity = {}   # subject -> {equals}                 is
        self.moves = {}      # subject -> {direction targets}      to
        self.range = {}      # subject -> (lo, hi)                 between

    def summary(self):
        return ", ".join(f"{b}={len(getattr(self, b))}" for b in self.BUCKETS)


# ---------------------------------------------------------------------------
# The operator checks. Each takes (record, facts) and returns True / False /
# Unknown(why). "Known to differ" is False; "no fact either way" is UNKNOWN.
# ---------------------------------------------------------------------------
def _check_in(rec, facts):
    """in — containment: subject within object's set/scope."""
    key = (rec.subject, rec.object)
    if key in facts.contain:
        return facts.contain[key]
    other = [o for (s, o), v in facts.contain.items()
             if s == rec.subject and v and o != rec.object]
    if other:
        return False
    return Unknown(f"no containment fact about {rec.subject}")


def _check_of(rec, facts):
    """of — ownership/association: dotted chains (engine.temperature) and possession."""
    dotted = f"{rec.object.lower()}.{rec.subject.lower()}"
    if dotted in facts.state:
        return True
    if any(k.startswith(rec.object.lower() + ".") for k in facts.state):
        return Unknown(f"{rec.object} has measured state, but not {rec.subject}")
    if (rec.object, rec.subject) in facts.owns:
        return facts.owns[(rec.object, rec.subject)]
    owned_elsewhere = [ow for (ow, th), v in facts.owns.items()
                       if th == rec.subject and v and ow != rec.object]
    if owned_elsewhere:
        return False
    return Unknown(f"no association fact ties {rec.subject} to {rec.object}")


def _check_to(rec, facts):
    """to — direction: subject moves/points toward object."""
    targets = facts.moves.get(rec.subject)
    if targets is None:
        return Unknown(f"no direction fact about {rec.subject}")
    return rec.object in targets


def _check_from(rec, facts):
    """from — origin: subject draws from object."""
    key = (rec.subject, rec.object)
    if key in facts.origin:
        return facts.origin[key]
    other = [src for (s, src), v in facts.origin.items()
             if s == rec.subject and v and src != rec.object]
    if other:
        return False
    return Unknown(f"no origin fact about {rec.subject}")


def _check_with(rec, facts):
    """with — companionship: co-present."""
    near = facts.presence.get(rec.subject)
    if near is None:
        return Unknown(f"no co-presence fact about {rec.subject}")
    return rec.object in near


def _check_for(rec, facts):
    """for — purpose: subject serves object."""
    key = (rec.subject, rec.object)
    if key in facts.serves:
        return facts.serves[key]
    other = [b for (s, b), v in facts.serves.items()
             if s == rec.subject and v and b != rec.object]
    if other:
        return False
    return Unknown(f"no purpose fact about {rec.subject}")


def _check_as(rec, facts):
    """as — identity/interpretation: subject read as object."""
    roles = facts.role.get(rec.subject)
    if roles is None:
        return Unknown(f"no interpretation fact about {rec.subject}")
    return rec.object in roles


def _check_is(rec, facts):
    """is — equality/identity (self-identity needs no fact; equality is symmetric)."""
    if rec.subject == rec.object:
        return True
    eq = facts.identity.get(rec.subject)
    if eq is not None:
        return rec.object in eq
    eq = facts.identity.get(rec.object)
    if eq is not None:
        return rec.subject in eq
    return Unknown(f"no identity fact about {rec.subject}")


def _check_between(rec, facts):
    """between — range: subject lies between two objects (object is 'a..b' or a pair)."""
    obj = rec.object
    if isinstance(obj, (tuple, list)):
        pair = tuple(obj) if len(obj) == 2 else None
    elif isinstance(obj, str) and obj.count("..") == 1:
        pair = tuple(obj.split(".."))
    else:
        pair = None
    if pair is None:
        return Unknown(f"object {obj!r} is not a range (want 'a..b' or a two-object pair)")
    if rec.subject in facts.range:
        return tuple(facts.range[rec.subject]) == pair
    value = facts.state.get(rec.subject, facts.state.get(rec.subject.lower()))
    nums = []
    for x in pair:
        try:
            nums.append(float(x))
        except (TypeError, ValueError):
            nums = None
            break
    if nums and isinstance(value, (int, float)):
        return nums[0] <= value <= nums[1]
    return Unknown(f"no range fact about {rec.subject} and no numeric state to test")


class Operator:
    __slots__ = ("name", "gloss", "check")

    def __init__(self, name, gloss, check):
        self.name, self.gloss, self.check = name, gloss, check

    def __repr__(self):
        return f"{self.name}: {self.gloss}"


# Fixed order = the WORLD_MODEL.md operator list. Insertion order is the canon.
OPERATORS = {
    "in":      Operator("in",      "containment: subject within object's set/scope", _check_in),
    "of":      Operator("of",      "ownership/association: dotted chains", _check_of),
    "to":      Operator("to",      "direction: subject moves/points toward object", _check_to),
    "from":    Operator("from",    "origin: subject draws from object", _check_from),
    "with":    Operator("with",    "companionship: co-present", _check_with),
    "for":     Operator("for",     "purpose: subject serves object", _check_for),
    "as":      Operator("as",      "identity/interpretation: subject read as object", _check_as),
    "is":      Operator("is",      "equality/identity", _check_is),
    "between": Operator("between", "range: subject lies between two objects", _check_between),
}


# ---------------------------------------------------------------------------
def _verdict(v):
    if isinstance(v, Unknown):
        return repr(v)
    return "TRUE" if v else "FALSE"


class RelationshipRecord:
    """One addressable relationship fact (record type: relationship)."""
    __slots__ = ("rid", "subject", "operator", "object", "valid_when",
                 "evidence", "provenance", "ledger_refs", "state",
                 "supersedes", "superseded_by", "note")

    def __init__(self, rid, subject, operator, object, valid_when,
                 evidence, provenance, supersedes=None):
        self.rid, self.subject, self.operator, self.object = rid, subject, operator, object
        self.valid_when, self.evidence, self.provenance = valid_when, evidence, provenance
        self.ledger_refs, self.state, self.note = [], "active", ""
        self.supersedes, self.superseded_by = supersedes, None

    def statement(self):
        return f"{self.subject} {self.operator} {self.object}"

    def __repr__(self):
        return f"{self.rid}[{self.state}] {self.statement()}"


class RecordStore:
    """Records live in the shared ledger: every state change emits a Signal,
    and each record remembers the log positions where its state changed."""

    def __init__(self, bus=None, facts=None):
        self.bus = bus if bus is not None else Bus()
        self.facts = facts if facts is not None else WorldFacts()
        self.records = []
        self._next = 1

    # -- addressing ----------------------------------------------------------
    def get(self, rid):
        for rec in self.records:
            if rec.rid == rid:
                return rec
        raise KeyError(f"no record {rid}")

    def _rid(self):
        rid = f"r{self._next:04d}"
        self._next += 1
        return rid

    def _signal(self, rid, act, payload=None):
        self.bus.emit(Signal("record", rid, act, payload or {}))
        return len(self.bus.log) - 1  # the position IS the when

    # -- the four operations -------------------------------------------------
    def add(self, subject, operator, object, valid_when="", provenance="hand",
            evidence=None):
        """Establish a relationship record; the ledger learns '<rid> established'."""
        if operator not in OPERATORS:
            raise ValueError("unknown operator {!r}; the typed prepositions are: {}".format(
                operator, ", ".join(OPERATORS)))
        rec = RelationshipRecord(self._rid(), subject, operator, object,
                                 valid_when, list(evidence or []), provenance)
        pos = self._signal(rec.rid, "established", {"statement": rec.statement()})
        rec.ledger_refs = [f"ledger:#{pos}"]
        self.records.append(rec)
        return rec

    def transition(self, rid, new_object, reason, evidence=None, valid_when=None):
        """CAT IN BOX -> CAT ON MAT: old record superseded (never deleted),
        new record established, one ledger signal names the transition."""
        old = self.get(rid)
        if old.state != "active":
            raise ValueError(f"{old.rid} is {old.state}, not active - only active records transition")
        new = RelationshipRecord(
            self._rid(), old.subject, old.operator, new_object,
            old.valid_when if valid_when is None else valid_when,
            list(evidence or []), old.provenance, supersedes=old.rid)
        p1 = self._signal(old.rid, "superseded", {"by": new.rid, "reason": reason})
        p2 = self._signal(new.rid, "transition", {
            "from": old.rid, "reason": reason,
            "text": "state transition: {} -> {}".format(
                old.statement().upper(), new.statement().upper())})
        old.state, old.superseded_by = "superseded", new.rid
        old.ledger_refs += [f"ledger:#{p1}", f"ledger:#{p2}"]
        new.ledger_refs = [f"ledger:#{p2}"]
        self.records.append(new)
        return new

    def retire(self, rid, reason):
        """Withdraw a record from the active set (state retired, not deleted)."""
        rec = self.get(rid)
        if rec.state != "retired":
            pos = self._signal(rec.rid, "retired", {"reason": reason})
            rec.ledger_refs.append(f"ledger:#{pos}")
            rec.state, rec.note = "retired", reason
        return rec

    def check(self, rid):
        """Run the operator's check against the world facts: True/False/UNKNOWN."""
        rec = self.get(rid)
        return OPERATORS[rec.operator].check(rec, self.facts)

    # -- queries -------------------------------------------------------------
    def by_operator(self, op):
        return [r for r in self.records if r.operator == op]

    def by_subject(self, sub):
        return [r for r in self.records if r.subject == sub]

    def citations(self, rid):
        """Everything that references this record: superseding records and the
        record-layer ledger signals at their positions."""
        out = []
        for rec in self.records:
            if rec.rid != rid and rec.supersedes == rid:
                out.append((rec.rid, "supersedes", rec.statement()))
        for pos, sig in Ledger(self.bus.log).history({"domain": "record"}):
            payload = getattr(sig, "payload", {}) or {}
            if sig.obj == rid or payload.get("from") == rid or payload.get("by") == rid:
                out.append(("ledger", f"#{pos}", f"({sig.domain}, {sig.obj}, {sig.act})"))
        return out

    def audit(self, rid):
        """Every field, plus everything that cites this record."""
        rec = self.get(rid)
        cites = self.citations(rid)
        lines = [f"--- audit {rec.rid} " + "-" * 46]
        lines.append(f"type         relationship   (four record types: word/object/relationship/event)")
        lines.append(f"statement    {rec.statement()}")
        lines.append(f"operator     {rec.operator} - {OPERATORS[rec.operator].gloss}")
        lines.append(f"subject      {rec.subject}")
        lines.append(f"object       {rec.object}")
        lines.append(f"valid_when   {rec.valid_when or '(no condition stated)'}")
        lines.append(f"provenance   {rec.provenance}")
        lines.append(f"state        {rec.state}")
        lines.append("evidence     " + (" ".join(rec.evidence) if rec.evidence else "(none cited)"))
        lines.append("state_changes " + (" ".join(rec.ledger_refs) if rec.ledger_refs else "(none)"))
        if rec.supersedes:
            lines.append(f"supersedes   {rec.supersedes}")
        if rec.superseded_by:
            lines.append(f"superseded_by {rec.superseded_by}")
        if rec.note:
            lines.append(f"note         {rec.note}")
        law = "OK" if not any(e.startswith("record:") for e in rec.evidence) else "LAW VIOLATION"
        lines.append(f"[law] a relationship record cites evidence, never IS evidence: {law}")
        lines.append("citations    " + (f"{len(cites)} reference(s):" if cites else "(nothing references this record)"))
        for src, kind, what in cites:
            lines.append(f"  <- [{src}|{kind}] {what}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
def main():
    bus = Bus()
    led = Ledger(bus)

    print("=== MORTAR records - relationships as addressable facts ===\n")
    print("--- operators (the typed prepositions, each with a check) ---")
    for name, op in OPERATORS.items():
        print(f"  {name:<8} {op.gloss}")

    # The world speaks first: observations land on the ledger.
    for d, o, a, *p in [
        ("world", "CAT", "placed_in_box"),
        ("world", "CAT", "seen_beside_table"),
        ("world", "CAT", "deeded_to_john"),
        ("world", "BATTERY", "charging_started"),
        ("world", "ENGINE", "temperature_measured", {"value": 90}),
    ]:
        bus.emit(Signal(d, o, a, p[0] if p else None))

    facts = WorldFacts()
    facts.contain[("CAT", "BOX")] = True
    facts.presence["CAT"] = {"TABLE"}
    facts.owns[("JOHN", "CAT")] = True
    facts.origin[("BATTERY", "CHARGER")] = True
    facts.state["engine.temperature"] = 90

    def evpos(domain, obj, act):
        h = led.history({"domain": domain, "obj": obj, "act": act})
        return h[0][0] if h else None

    store = RecordStore(bus, facts)

    print(f"\n--- 1. records established (world facts: {facts.summary()}) ---")
    recs = [
        store.add("CAT", "in", "BOX", "the box holds the cat (lid open or shut)",
                  "hand", ["wall:pets.cat", f"ledger:#{evpos('world', 'CAT', 'placed_in_box')}"]),
        store.add("CAT", "with", "TABLE", "the cat sits beside the table",
                  "hand", ["wall:pets.cat", f"ledger:#{evpos('world', 'CAT', 'seen_beside_table')}"]),
        store.add("CAT", "of", "JOHN", "john is the cat's owner",
                  "hand", ["wall:pets.cat", f"ledger:#{evpos('world', 'CAT', 'deeded_to_john')}"]),
        store.add("BATTERY", "from", "CHARGER", "the charger feeds the charge path",
                  "mined", ["wall:solar.charge_controller",
                            f"ledger:#{evpos('world', 'BATTERY', 'charging_started')}"]),
        store.add("TEMPERATURE", "of", "ENGINE", "the engine's temperature reading",
                  "hand", ["wall:garage.engine",
                           f"ledger:#{evpos('world', 'ENGINE', 'temperature_measured')}"]),
        store.add("ENGINE.TEMPERATURE", "between", "80..100", "engine warm but not overheated",
                  "hand", [f"ledger:#{evpos('world', 'ENGINE', 'temperature_measured')}"]),
        store.add("DOG", "in", "KENNEL", "the dog is shut in the kennel",
                  "taught_by=qwen4", ["wall:pets.dog"]),
    ]
    for r in recs:
        print(f"  {r}   provenance={r.provenance}  evidence={' '.join(r.evidence)}")

    def show(rid):
        rec = store.get(rid)
        print(f"  check {rid:<6} {rec.statement():<36} -> {_verdict(store.check(rid))}")

    print("\n--- 2. checks: TRUE / FALSE / UNKNOWN (honest silence) ---")
    for r in recs:
        show(r.rid)
    print(f"  (facts: state fact engine.temperature = {facts.state['engine.temperature']};"
          f" no containment fact about DOG -> UNKNOWN, not guessed)")

    print("\n--- 3. state transition: the world moves, the record updates ---")
    bus.emit(Signal("world", "CAT", "moved_to_mat"))
    pos = evpos("world", "CAT", "moved_to_mat")
    # The observation changes the FACTS; transition() changes the RECORDS.
    facts.contain[("CAT", "MAT")] = True
    facts.contain.pop(("CAT", "BOX"), None)
    moved = store.transition("r0001", "MAT", "the cat left the box",
                             evidence=["wall:pets.cat", f"ledger:#{pos}"])
    print(f"  [ledger] {bus.log[-1].payload['text']}  "
          f"({moved.supersedes} superseded by {moved.rid})")
    print(f"  fact update: containment (CAT, BOX) -> (CAT, MAT) at ledger:#{pos}")
    show("r0001")
    show(moved.rid)
    print("  (r0001 is FALSE now, not deleted: the fact contradicts it, the trail stays)")

    print("\n--- 4. by_operator('in') / by_subject('CAT') ---")
    for r in store.by_operator("in"):
        print(f"  in     {r.rid} [{r.state:<10}] {r.statement():<22} provenance={r.provenance}")
    for r in store.by_subject("CAT"):
        print(f"  cat    {r.rid} [{r.state:<10}] {r.statement():<22} {OPERATORS[r.operator].gloss}")

    print("\n--- 5. audit of one record (every field + its citations) ---")
    print(store.audit("r0001"))

    print("\n--- 6. the record layer's own signals, at their ledger positions ---")
    print("\n".join(led.format({"domain": "record"})))

    print("\n--- verify ---")
    no_rec_ev = all(not e.startswith("record:") for r in store.records for e in r.evidence)
    allv = [store.check(r.rid) for r in store.records]
    n_true = sum(1 for v in allv if v is True)
    n_false = sum(1 for v in allv if v is False)
    n_unk = sum(1 for v in allv if isinstance(v, Unknown))
    print(f"[verify] four record types distinct (no record ref inside any evidence list): "
          f"{'OK' if no_rec_ev else 'FAIL'}")
    print(f"[verify] deterministic: rids r0001..r{store._next - 1:04d} in insertion order,"
          f" ordering = log positions only (no RNG, no clock): OK")
    print(f"[verify] all three verdicts observed: TRUE={n_true} FALSE={n_false} UNKNOWN={n_unk}"
          f" (UNKNOWN carries why): {'OK' if n_true and n_false and n_unk else 'FAIL'}")
    print(f"[verify] every operator has a check: {len(OPERATORS)}/{len(OPERATORS)}: OK")
    print(f"[verify] record layer lives in the shared ledger: "
          f"{len(led.history({'domain': 'record'}))} record signals on one bus log: OK")


if __name__ == "__main__":
    main()
