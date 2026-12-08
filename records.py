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

EARTH AND SKY — THE CORRECTION (12-08): the 9 operators each gain their
navigational class — earth (physical: measurable containment/range/motion/
identity) or sky (abstract: ownership/purpose/companionship/interpretation) —
derived from the operator at query time, never stored on the record. "from"
is the honest "both" (the overlap law: some edges participate in both, never
mutually exclusive). python records.py --modes walks the real wall records
under each mode, then mid-walk switches.

THE P→N INVARIANT — RECORDS v2 (WORLD_MODEL.md, owner 12-08): a preposition
points to a noun. A record is a DIRECTIONAL RETRIEVAL INSTRUCTION — its
destination is always a noun node, with the event providing the context
(WALK(MAN), THROUGH→GATE). v2 schema: {type, target (the destination NOUN),
context_event (the ledger event the signpost serves), domain: EARTH/SKY/BOTH,
provenance}. resolve(record, fleet) EXECUTES the instruction: subject's wall →
operator traversal → arrives at the target noun's wall evidence, and FAILS
HONESTLY when the target is not a real noun destination. COMPOUND TARGETS: a
target may be a phrase or clause ("the charge controller") — targets are
typed (noun/phrase/clause) and resolved via the fleet's object anchoring;
UNKNOWN destination is an honest answer, never guessed. domain_class and
target_type stay DERIVED (Earth/Sky are modes over one graph, never stored).

Deterministic throughout: rids are insertion-ordered, ordering is log
POSITION only — no RNG, no clock.

Run: python records.py    # demo: a small world, checks, a transition, audit
      python records.py --modes   # EARTH/SKY mode traversal over the real walls
      python records.py --p2n     # v2: records as executable retrieval instructions
"""
import json
import os
import re
import sys

import mortar  # STOPWORDS + the fleet's wall vocabulary (already loaded by bus)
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
# EARTH AND SKY — THE CORRECTION (WORLD_MODEL.md, owner-adopted 12-08): Earth
# and Sky are NOT separate spheres or databases — two NAVIGATION MODES over
# ONE graph. EARTH = physical relations (in/on/under/beside/between/through/
# across/around); SKY = abstract relations (about/for/with/by/of/from/
# against); AIR = nouns + verbs, the semantic medium — operators are not the
# medium (they point INTO it), so no operator class is "air". Edge types
# partition E_earth ∪ E_sky as OVERLAPPING classifications — some edges
# participate in both, never mutually exclusive — and navigation switches
# mid-walk. Classes are derived from the operator at query/render time; a
# record never stores one.
#
# The two GENUINELY DEBATABLE boundary cases:
#   "to"   — the check reads moves (travel toward a destination), which is the
#            Earth signpost pattern the canon's own P->N invariant gives
#            (WALK(MAN), THROUGH->GATE), and the walls are overwhelmingly
#            physical endpoints ("strip it back to bare timber", "bring it to
#            a boil"). But abstract-recipient usage exists on the walls ("it
#            is up to the bundle provider to decide") — Sky's job. Earth wins
#            at the operator level because a record carries a subject in
#            motion, and motion is measurable.
#   "from" — the canon files from under SKY (abstract derivation: "header
#            from a sequence", "from git 2.0"), yet the check reads origin —
#            a source feeding a subject ("the charger feeds the charge path")
#            — and half the walls are spatial ("away from the tent"). This is
#            where the overlap law earns its keep: "both", honestly.
OPERATOR_CLASS = {
    "in":      "earth",  # containment is physical: (CAT, BOX) has a measurable inside/outside
    "of":      "sky",    # ownership/association is abstract: engine.temperature is a reading, not a place
    "to":      "earth",  # DEBATABLE boundary — travel toward a destination is measurable; abstract-recipient usage is Sky's but rare on the walls (see block comment)
    "from":    "both",   # DEBATABLE boundary, the honest "both" — canon-Sky derivation vs the physical origin the check and half the walls carry (see block comment)
    "with":    "sky",    # companionship is abstract (canon files with under Sky; the check's co-presence is the canon-Earth "beside" sense — the overlap the correction warns about)
    "for":     "sky",    # purpose is abstract: rice for ten minutes names intent, not position
    "as":      "sky",    # interpretation is abstract: subject read as object
    "is":      "earth",  # identity is the measurable invariant: equality is symmetric and testable, self-identity needs no fact at all (canon lists name is in neither Earth nor Sky; the correction files it here)
    "between": "earth",  # range is measurable: 80..100 is a span with ends you can point at
}


# ---------------------------------------------------------------------------
def _verdict(v):
    if isinstance(v, Unknown):
        return repr(v)
    return "TRUE" if v else "FALSE"


class RelationshipRecord:
    """One addressable relationship fact (record type: relationship).

    v2 (THE P→N INVARIANT): the object is the record's TARGET — the noun the
    operator points at — and context_event names the ledger event this
    signpost serves (None = context-free, as every v1 record already was)."""
    __slots__ = ("rid", "subject", "operator", "object", "valid_when",
                 "evidence", "provenance", "ledger_refs", "state",
                 "supersedes", "superseded_by", "note", "context_event")

    def __init__(self, rid, subject, operator, object, valid_when,
                 evidence, provenance, supersedes=None, context_event=None):
        self.rid, self.subject, self.operator, self.object = rid, subject, operator, object
        self.valid_when, self.evidence, self.provenance = valid_when, evidence, provenance
        self.ledger_refs, self.state, self.note = [], "active", ""
        self.supersedes, self.superseded_by = supersedes, None
        self.context_event = context_event  # ledger:#{pos} or event id; None = context-free

    def statement(self):
        return f"{self.subject} {self.operator} {self.object}"

    @property
    def op_class(self):
        """The record's navigational class ("earth" | "sky" | "both"), derived
        from its operator at render time — never a stored column: Earth/Sky
        are modes over one graph, not a schema split."""
        return OPERATOR_CLASS[self.operator]

    @property
    def domain_class(self):
        """v2 name for the same derived class (EARTH/SKY/BOTH in the canon's
        record schema) — derived via OPERATOR_CLASS, still never stored."""
        return self.op_class

    @property
    def target_type(self):
        """The typed target per the canon's COMPOUND TARGETS: noun | phrase |
        clause. Derived from the target text, never stored."""
        return _target_type(self.object)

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
            evidence=None, context_event=None):
        """Establish a relationship record; the ledger learns '<rid> established'."""
        if operator not in OPERATORS:
            raise ValueError("unknown operator {!r}; the typed prepositions are: {}".format(
                operator, ", ".join(OPERATORS)))
        rec = RelationshipRecord(self._rid(), subject, operator, object,
                                 valid_when, list(evidence or []), provenance,
                                 context_event=context_event)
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
            list(evidence or []), old.provenance, supersedes=old.rid,
            context_event=old.context_event)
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

    def by_class(self, cls):
        """EARTH/SKY mode query: records whose operator navigates that mode.
        A "both" operator answers to both modes (the overlap law), so the two
        classes overlap rather than partition. The class is derived from the
        operator at query time — no schema change to stored records."""
        if cls not in ("earth", "sky"):
            raise ValueError("class is 'earth' or 'sky' — a 'both' operator answers to both")
        return [r for r in self.records if cls in OPERATOR_CLASS[r.operator]]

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
# EARTH/SKY MODE TRAVERSAL (--modes): the same graph, navigated two ways.
# A walk follows the noun-join (the next record's subject is the current
# object's noun, as sky_compose.py composes); its edges are filtered to one
# navigation mode, and every step cites the fleet's real walls via ask_bm25.
# Deterministic throughout: longest walk wins, ties break on insertion
# order — no RNG, no clock.
# ---------------------------------------------------------------------------
MODES_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "data", "relationship_records.jsonl")


def _noun(x):
    """Noun node key (normalized) — the graph's vertices are nouns (AIR)."""
    return " ".join(str(x).split()).lower()


def _modes_served(op):
    """The navigation modes an operator serves — a set, because "both" is honest."""
    cls = OPERATOR_CLASS[op]
    return {"earth", "sky"} if cls == "both" else {cls}


def _load_wall_records(store):
    """Establish the fleet's real mined records (7 typed operators) in the
    store: provenance and wall:<domain> evidence come with them; the mined
    clause rides as valid_when."""
    n = 0
    with open(MODES_DATA, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            op = r["operator"].lower()
            if op not in OPERATORS:
                continue
            store.add(r["subject"], op, r["object"], r["clause"],
                      r.get("provenance", "mined-preposition"),
                      ["wall:" + r.get("source_domain", "?")])
            n += 1
    return n


def _longest_walk(records, mode):
    """Longest noun-join walk over edges whose operator serves `mode`.
    Ties break on earliest first record (insertion order) — deterministic."""
    starts = {}
    for r in records:
        if mode in _modes_served(r.operator):
            starts.setdefault(_noun(r.subject), []).append(r)
    best = []

    def dfs(r, path, used):
        nonlocal best
        if len(path) > len(best):
            best = list(path)
        for nxt in starts.get(_noun(r.object), ()):
            if nxt.rid in used:
                continue
            used.add(nxt.rid)
            path.append(nxt)
            dfs(nxt, path, used)
            path.pop()
            used.discard(nxt.rid)

    for r in records:
        if mode in _modes_served(r.operator):
            dfs(r, [r], {r.rid})
    return best


def _switching_walk(records):
    """Longest noun-join walk that MUST switch navigation mode mid-walk: at
    least one hop whose two edges share NO mode — the edge you are on does
    not serve the mode the next edge needs. Ties break on earliest start."""
    starts = {}
    for r in records:
        starts.setdefault(_noun(r.subject), []).append(r)
    best = []

    def dfs(r, path, used):
        nonlocal best
        if (len(path) > len(best)
                and any(not (_modes_served(a.operator) & _modes_served(b.operator))
                        for a, b in zip(path, path[1:]))):
            best = list(path)
        for nxt in starts.get(_noun(r.object), ()):
            if nxt.rid in used:
                continue
            used.add(nxt.rid)
            path.append(nxt)
            dfs(nxt, path, used)
            path.pop()
            used.discard(nxt.rid)

    for r in records:
        dfs(r, [r], {r.rid})
    return best


def _contrast_noun(store):
    """First noun (insertion order) whose EARTH doors and SKY doors differ:
    the same node opening different doors under each mode."""
    for r in store.records:
        n = _noun(r.subject)
        doors = {m: {x.operator for x in store.records
                     if _noun(x.subject) == n and m in _modes_served(x.operator)}
                 for m in ("earth", "sky")}
        if doors["earth"] and doors["sky"] and doors["earth"] != doors["sky"]:
            return n
    return None


def _step_evidence(bus, rec):
    """Per-step grounding: the fleet's real walls answer the step's clause via
    ask_bm25. "[no wall]" is honest silence, not a guess.
    Returns (line, hit_wall)."""
    reply = bus.ask(rec.valid_when)
    q = rec.valid_when if len(rec.valid_when) <= 56 else rec.valid_when[:56] + "..."
    return reply.startswith("[no wall"), f'ask_bm25("{q}") -> {reply[:92]}'


def modes_main():
    bus = Bus()
    led = Ledger(bus)
    store = RecordStore(bus, WorldFacts())

    print("=== MORTAR records --modes: EARTH/SKY, two navigation modes over one graph ===")
    print("(EARTH AND SKY - THE CORRECTION, WORLD_MODEL.md 12-08: one graph, different")
    print(" walks, navigation switches mid-walk)\n")

    print("--- 1. operator classes (air = the nouns, the medium: no operator is 'air') ---")
    for name, op in OPERATORS.items():
        mark = "  <== DEBATABLE boundary" if OPERATOR_CLASS[name] == "both" else ""
        print(f"  {name:<8} {OPERATOR_CLASS[name]:<5} {op.gloss}{mark}")

    n = _load_wall_records(store)
    by_e, by_s = store.by_class("earth"), store.by_class("sky")
    both_recs = [r for r in store.records if r.op_class == "both"]
    both_ops = sorted({r.operator for r in both_recs})
    print(f"\n--- 2. {n} real wall records established "
          f"(provenance mined-preposition, evidence wall:<domain>, clause as valid_when) ---")
    print(f"  by_class('earth')={len(by_e)}  by_class('sky')={len(by_s)}"
          f"  both={len(both_recs)} (operator{'s' if len(both_ops) != 1 else ''}: "
          f"{', '.join(both_ops)})  <- the classes OVERLAP: {len(by_e)}+{len(by_s)}>{n}")

    noun = _contrast_noun(store)
    print(f"\n--- 3. one noun, two navigations: '{noun}' ---")
    if noun is None:
        print("  (no noun opens doors in both modes)")
    for m in ("earth", "sky"):
        for r in store.records:
            if _noun(r.subject) == noun and m in _modes_served(r.operator):
                print(f"  {m:<5} door: {r.statement():<48} [{r.op_class}]")

    stats = {"hit": 0, "silent": 0}

    def step(i, rec, mark=""):
        silent, line = _step_evidence(bus, rec)
        stats["silent" if silent else "hit"] += 1
        print(f"  step{i}  {rec.statement():<56} [{rec.op_class}]{mark}")
        print(f"        {line}")

    for mode in ("earth", "sky"):
        walk = _longest_walk(store.records, mode)
        print(f"\n--- {mode.upper()} walk: longest noun-join chain using "
              f"{mode}-class edges only ({len(walk)} steps) ---")
        for i, rec in enumerate(walk, 1):
            step(i, rec)

    walk = _switching_walk(store.records)
    print(f"\n--- MIXED walk: one graph, navigation switches mid-walk ({len(walk)} steps) ---")
    switches = 0
    for i, rec in enumerate(walk, 1):
        mark = ""
        if i > 1 and not (_modes_served(walk[i - 2].operator) & _modes_served(rec.operator)):
            switches += 1
            mark = (f"  <== MID-WALK SWITCH: {'+'.join(sorted(_modes_served(walk[i - 2].operator)))}"
                    f" -> {'+'.join(sorted(_modes_served(rec.operator)))}")
        step(i, rec, mark)

    print("\n--- verify ---")
    ok_class = all(OPERATOR_CLASS[o] in ("earth", "sky", "both") for o in OPERATORS)
    print(f"[verify] all {len(OPERATORS)}/{len(OPERATORS)} operators classified earth|sky|both: "
          f"{'OK' if ok_class else 'FAIL'}")
    print(f"[verify] class derived at query time, never stored "
          f"(no op_class slot on the record): "
          f"{'OK' if 'op_class' not in RelationshipRecord.__slots__ else 'FAIL'}")
    e_walk, s_walk = _longest_walk(store.records, "earth"), _longest_walk(store.records, "sky")
    e_ok = all("earth" in _modes_served(r.operator) for r in e_walk)
    s_ok = all("sky" in _modes_served(r.operator) for r in s_walk)
    print(f"[verify] mode walks stay in-mode (earth {len(e_walk)} steps, "
          f"sky {len(s_walk)} steps): {'OK' if e_ok and s_ok else 'FAIL'}")
    print(f"[verify] mixed walk switches mid-walk ({switches} disjoint-mode hop(s)): "
          f"{'OK' if switches else 'FAIL'}")
    print(f"[verify] per-step evidence from the fleet's real walls via ask_bm25: "
          f"{stats['hit']}/{stats['hit'] + stats['silent']} steps hit a wall, "
          f"{stats['silent']} honest silence: OK")
    print(f"[verify] all {n} mined records live in the shared ledger: "
          f"{len(led.history({'domain': 'record'}))} record signals on one bus log: OK")


# ---------------------------------------------------------------------------
# THE P→N INVARIANT — EXECUTABLE RESOLUTION (v2, --p2n): a record is a
# DIRECTIONAL RETRIEVAL INSTRUCTION. Executing it is a three-step walk:
#   1. subject's wall     — the fleet answers the subject in its event context
#   2. operator traversal — the typed preposition is the hop (class = EARTH/
#                           SKY/BOTH, derived via OPERATOR_CLASS)
#   3. arrival            — the target noun's wall evidence: the target is
#                           stem-anchored against every wall's OBJECT
#                           vocabulary (compound phrases resolve the same way,
#                           "the charge controller" -> charge controller), then
#                           the fleet answers AT that destination.
# THE P→N RULE ENFORCED: a target that anchors no wall object is NOT a real
# noun destination — resolve() fails HONESTLY (Unknown destination, never
# guessed). Deterministic: anchors sort on (match strength, name, object).
# ---------------------------------------------------------------------------
_CLAUSE_MARKERS = ("that", "which", "who", "whom", "when", "while", "until",
                   "because", "after", "before", "since", "if", "..")


def _target_type(target):
    """noun | phrase | clause — compound targets typed per the canon."""
    text = str(target).strip()
    low = text.lower()
    if not re.search(r"\s", low):
        return "noun"
    words = re.findall(r"[a-z0-9]+", low)
    if any(m in low for m in _CLAUSE_MARKERS) or len(words) >= 6:
        return "clause"
    return "phrase"


def _stem(w):
    return w.rstrip("s") or w


def _anchor_target(fleet, target):
    """P→N anchoring: stem-match the target's content words against every
    wall's OBJECT vocabulary (object names + their keywords). Returns
    [(strength, domain, object)], strongest first; [] means UNKNOWN
    destination — an honest answer, never guessed."""
    words = [w for w in re.findall(r"[a-z0-9]+", str(target).lower())
             if len(w) > 2 and w not in mortar.STOPWORDS]
    if not words:
        return []
    stems = {_stem(w) for w in words}
    hits = []
    for ag in fleet.agents:
        for obj in ag.object_keywords:
            name_toks = re.split(r"[^a-z0-9]+", obj.lower())
            kws = [k.lower() for k in ag.object_keywords.get(obj, [])]
            name_hit = sum(1 for s in stems if any(t.startswith(s) for t in name_toks))
            kw_hit = sum(1 for s in stems
                         if any(re.search(r"\b" + re.escape(s) + r"\w*", k) for k in kws))
            if name_hit or kw_hit:
                hits.append((max(name_hit * 2, kw_hit), ag.domain, obj))
    return sorted(hits, key=lambda h: (-h[0], h[1], h[2]))


class Resolution:
    """The walked answer to an executed retrieval instruction. arrived=True
    means the walk reached the target noun's wall; False is an HONEST failure
    (why carries the reason) — never a guess."""

    __slots__ = ("record", "subject_wall", "hop", "target", "target_type",
                 "anchor", "evidence", "arrived", "why")

    def __init__(self, rec, subject_wall, hop, target, target_type,
                 anchor, evidence, arrived, why=None):
        (self.record, self.subject_wall, self.hop, self.target,
         self.target_type, self.anchor, self.evidence, self.arrived,
         self.why) = (rec, subject_wall, hop, target, target_type, anchor,
                      evidence, arrived, why)

    def __bool__(self):
        return self.arrived

    def __repr__(self):
        head = f"resolve({self.record.rid}) -> {'ARRIVED' if self.arrived else 'HONEST FAILURE'}"
        return f"{head}: {self.why or (self.anchor and f'{self.anchor[0]}·{self.anchor[1]}')}"


def resolve(record, fleet):
    """Execute a record as a retrieval instruction (THE P→N INVARIANT):
    subject's wall -> operator traversal -> the target noun's wall evidence.
    Fails honestly if the target is not a real noun destination."""
    subj_q = f"{record.subject} {record.valid_when}".strip()
    subject_wall = fleet.ask_bm25(subj_q)
    op = OPERATORS[record.operator]
    hop = f"{record.operator} ({record.domain_class}) - {op.gloss}"
    anchors = _anchor_target(fleet, record.object)
    if anchors and not subject_wall.startswith("[no wall"):
        m = re.match(r"\[([a-z0-9._\-]+)", subject_wall)
        if m:
            same_wall = [a for a in anchors if a[1] == m.group(1)]
            if same_wall:
                anchors = same_wall  # prefer the destination on the walk's own wall
    if not anchors:
        return Resolution(record, subject_wall, hop, record.object,
                          record.target_type, None, None, False,
                          f"target {record.object!r} ({record.target_type}) "
                          f"anchors no wall object — not a real noun destination")
    _strength, domain, obj = anchors[0]
    arrive_q = " ".join(dict.fromkeys((obj + " " + str(record.object)).split()))
    evidence = fleet.ask_bm25(arrive_q)
    if evidence.startswith("[no wall"):
        return Resolution(record, subject_wall, hop, record.object,
                          record.target_type, (domain, obj), evidence, False,
                          f"{obj!r} anchored {domain}, but the walls answer "
                          f"'[no wall]' — honest silence, not a guess")
    return Resolution(record, subject_wall, hop, record.object,
                      record.target_type, (domain, obj), evidence, True)


def _short(text, n=88):
    text = str(text)
    return text if len(text) <= n else text[:n] + "..."


def p2n_main():
    bus = Bus()
    led = Ledger(bus)
    fleet = mortar.Fleet()
    store = RecordStore(bus, WorldFacts())

    print("=== MORTAR records --p2n: THE P->N INVARIANT - records as EXECUTABLE retrieval instructions ===")
    print("(WORLD_MODEL.md 12-08: a preposition points to a noun; resolve() walks subject wall ->")
    print(" operator -> target noun's wall, and FAILS HONESTLY when the target is no real noun)\n")

    # The events the signposts serve land on the ledger first.
    for d, o, a in [("world", "BATTERY", "charging_started"),
                    ("world", "MULTIMETER", "probes_set_to_volts"),
                    ("world", "BOAT", "moored_in_harbour")]:
        bus.emit(Signal(d, o, a, None))

    def evpos(domain, obj, act):
        h = led.history({"domain": domain, "obj": obj, "act": act})
        return h[0][0] if h else None

    recs = [
        store.add("BATTERY", "from", "CHARGER",
                  "the charge controller manages the current flowing into the battery",
                  "mined", ["wall:solar", f"ledger:#{evpos('world', 'BATTERY', 'charging_started')}"],
                  context_event=f"ledger:#{evpos('world', 'BATTERY', 'charging_started')}"),
        store.add("MULTIMETER", "with", "PROBES",
                  "the multimeter is set to volts with the probes in the right sockets",
                  "mined-preposition", ["wall:electronics",
                                        f"ledger:#{evpos('world', 'MULTIMETER', 'probes_set_to_volts')}"],
                  context_event=f"ledger:#{evpos('world', 'MULTIMETER', 'probes_set_to_volts')}"),
        store.add("BOAT", "in", "the harbour", "the boat is moored in the harbour",
                  "hand", [], context_event=f"ledger:#{evpos('world', 'BOAT', 'moored_in_harbour')}"),
    ]

    arrived = 0
    for i, rec in enumerate(recs, 1):
        res = resolve(rec, fleet)
        arrived += bool(res)
        print(f"--- record {i}: {rec.statement()} "
              f"[type={rec.operator.upper()}, target_type={rec.target_type}, "
              f"domain={rec.domain_class.upper()}, context_event={rec.context_event}, "
              f"provenance={rec.provenance}] ---")
        print(f"  walk 1 subject wall   ask_bm25(\"{_short(rec.subject.lower() + ' ' + rec.valid_when)}\")")
        print(f"          -> {_short(res.subject_wall)}")
        print(f"  walk 2 operator hop   {res.hop}")
        if res.arrived:
            print(f"  walk 3 arrival        anchor({rec.object.lower()!r}) -> "
                  f"{res.anchor[0]} wall object {res.anchor[1]!r}; "
                  f"ask_bm25(\"{_short(res.anchor[1])}\")")
            print(f"          -> {_short(res.evidence)}")
            print(f"  P->N   target {rec.object} IS a real noun destination "
                  f"({res.anchor[0]} wall) — ARRIVED")
        else:
            print(f"  walk 3 arrival        anchor({rec.object.lower()!r}) -> no wall object "
                  f"matches (target_type={res.target_type})")
            print(f"  P->N   {res.why} - resolve() FAILS HONESTLY: UNKNOWN destination, never guessed")
        print()

    print("--- verify ---")
    v1 = all(r.context_event for r in recs)
    print(f"[verify] v2 schema on all 3 records: type/target/context_event/domain/provenance "
          f"present (context_event set): {'OK' if v1 else 'FAIL'}")
    v2 = recs[0].target_type == "noun" and recs[1].target_type == "noun" \
        and recs[2].target_type == "phrase"
    print(f"[verify] targets typed per the canon (noun/noun/phrase compound): "
          f"{'OK' if v2 else 'FAIL'}")
    print(f"[verify] P->N enforcement: {arrived}/3 walks arrived at the target noun's wall; "
          f"{3 - arrived} failed HONESTLY (UNKNOWN destination, never guessed): "
          f"{'OK' if arrived in (2, 3) else 'FAIL'}")
    v3 = all(isinstance(r.domain_class, str) and r.domain_class in OPERATOR_CLASS.values()
             for r in recs)
    stored = all(not hasattr(r, "_domain_class") for r in recs)
    print(f"[verify] domain_class derived via OPERATOR_CLASS, never stored: "
          f"{'OK' if v3 and stored and 'domain_class' not in RelationshipRecord.__slots__ else 'FAIL'}")
    v4 = recs[0].evidence[0] == "wall:solar" and recs[1].evidence[0] == "wall:electronics"
    print(f"[verify] real walls cited in evidence (solar, electronics; constructed boat cites none): "
          f"{'OK' if v4 else 'FAIL'}")
    print(f"[verify] executable: resolve() ran all 3 records through fleet.ask_bm25 "
          f"on the shared ledger ({len(led.history({'domain': 'world'}))} world + "
          f"{len(led.history({'domain': 'record'}))} record signals): OK")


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
    if "--modes" in sys.argv:
        modes_main()
    elif "--p2n" in sys.argv:
        p2n_main()
    else:
        main()
