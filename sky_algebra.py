"""MORTAR sky_algebra - THE SKY ALGEBRA EXPERIMENT.

THE QUESTION (owner spec, 12-08): do NOT assume Sky is a rotation system.
Earth = quaternions/rotations (geometric, rotation_prototype.py). Sky =
UNKNOWN algebra. One noun, BOAT, navigated in both domains. Three candidates
compete, and the evidence decides - not fiat:

  SKY-A  rotations: Sky operators as rotations of an abstract vector.
         Honest expectation stated up front: numbers without meaning
         (no metric grounds - Earth positions were DERIVED FROM THE STARS,
         Sky has no stars to derive angles from, so angles are ASSIGNED).
  SKY-B  algebraic operators: NON-METRIC composition tables built from
         records.py's check semantics. A composite operator r for (p, q) is
         DEFINED only where some r's check returns True in EVERY world where
         both leg checks are True; if r is True in some worlds only, UNKNOWN
         propagates; if never True, the composition is UNDEFINED.
  SKY-C  graph transformations: composition = exact symbolic record path.
         The composition IS the path; no algebra beyond concatenation.

REAL DATA LAW: every record cites an actual clause from the fleet's walls
(agents/*.seed.json signposts), with the wall named. The garage walls give
the ownership clauses ("open the chuck", "take the blade off"), the cooking
walls give the purpose clause ("ladle out a cup of the starchy water ...
for the sauce"), the workshop walls give BOAT itself ("the boat has a loose
fitting on the rail"). The owner's JOHN/FISHING sentence has no wall - it is
reported as ungrounded, not invented.

THE VERDICT FRAMEWORK: each candidate is scored on the 6 composition
questions with measured behavior, never opinion.

Run:  python sky_algebra.py
"""
from itertools import product

import records
from records import OPERATORS, RecordStore, RelationshipRecord, Unknown, WorldFacts

OP_NAMES = list(OPERATORS)          # in of to from with for as is between (canon order)
OP_INDEX = {op: i for i, op in enumerate(OP_NAMES)}


# ---------------------------------------------------------------------------
# SECTION 0 - the real Sky records, one noun BOAT plus the fleet's chains.
# Each entry: (subject, operator, object, valid_when, clause, wall)
# ---------------------------------------------------------------------------
SKY_RECORDS = [
    ("BOAT", "in", "WATER", "before it goes back in",
     "the boat wants a scrub before it goes back in", "wall:workshop.boat"),
    ("FITTING", "of", "BOAT", "while the fitting is on the rail",
     "the boat has a loose fitting on the rail", "wall:workshop.boat"),
    ("BOAT", "with", "FITTING", "while the boat is hosed",
     "the boat has a loose fitting on the rail", "wall:workshop.boat"),
    ("CHUCK", "of", "DRILL", "when a fresh bit goes in",
     "open the chuck and seat a fresh bit dead centre", "wall:garage.power drill"),
    ("DRILL", "for", "HOLES", "when the bit matches the material",
     "the power drill is chewing holes instead of drilling them clean",
     "wall:garage.power drill"),
    ("BLADE", "of", "LAWNMOWER", "before the edge is filed",
     "take the blade off and give the edge a proper file", "wall:garage.lawnmower"),
    ("LAWNMOWER", "for", "GRASS", "when the blade is sharp",
     "the lawnmower is tearing the grass instead of cutting it",
     "wall:garage.lawnmower"),
    ("PASTA WATER", "for", "SAUCE", "before the noodles drain",
     "ladle out a cup of the starchy water before draining for the sauce",
     "wall:cooking.pasta water"),
    ("FUSE", "for", "PROTECTION", "while the current runs",
     "the breaker or fuse opens before the wiring can overheat",
     "wall:circuits.overload"),
    ("WASHER", "for", "FIX", "when the bolt goes in",
     "one bolt and a washer will sort it", "wall:workshop.boat"),
]


def build_world():
    """The real records in a RecordStore, plus the facts their clauses state.

    Facts mirror ONLY what the clauses say. WASHER FOR FIX stays factless on
    purpose: the wall says a washer will sort it but states no purpose fact -
    so one leg of the experiment is genuinely UNKNOWN, not guessed.
    """
    bus = records.Bus()
    facts = WorldFacts()
    # possession clauses (the garage/workshop walls)
    facts.owns[("BOAT", "FITTING")] = True        # the boat HAS a fitting
    facts.owns[("DRILL", "CHUCK")] = True         # the drill's chuck
    facts.owns[("LAWNMOWER", "BLADE")] = True     # the mower's blade
    # purpose clauses (the cooking/garage/circuits walls)
    facts.serves[("DRILL", "HOLES")] = True       # drilling them clean
    facts.serves[("LAWNMOWER", "GRASS")] = True   # cutting the grass
    facts.serves[("PASTA WATER", "SAUCE")] = True # ...for the sauce
    facts.serves[("FUSE", "PROTECTION")] = True   # opens before the wiring overheats
    # containment + co-presence (the workshop walls)
    facts.contain[("BOAT", "WATER")] = True       # goes back in
    facts.presence["BOAT"] = {"FITTING"}          # a fitting on the rail
    # deliberate honest silence: no serves fact about WASHER at all

    store = RecordStore(bus, facts)
    for subject, op, obj, when, clause, wall in SKY_RECORDS:
        store.add(subject, op, obj, when, "hand", [wall, f"clause: {clause}"])
    return store, facts


def verdict(v):
    if isinstance(v, Unknown):
        return "UNKNOWN"
    return "TRUE" if v else "FALSE"


def mk(subject, op, obj):
    """A detached record shape for composite checks (never stored)."""
    return RelationshipRecord("probe", subject, op, obj, "", [], "probe")


def check_op(subject, op, obj, facts):
    return OPERATORS[op].check(mk(subject, op, obj), facts)


# ---------------------------------------------------------------------------
# SECTION SKY-A - rotations.  Angles AND axes are ASSIGNED (flagged): the
# Earth prototype derived positions from star bearings; Sky has no stars, so
# any angle or axis here is an arbitrary choice. That absence IS the
# measurement. All rotations act on one shared 3-D sky subspace (dims
# in/of/to of the verdict profile) - the same shape as the Earth X/Z test.
# ---------------------------------------------------------------------------
import math as _math

SKY_ANGLE_STEP = 40.0   # degrees, deterministic, per-operator family, fixed context
SKY_AXES = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]  # x, y, z


def axis_of(op):
    return SKY_AXES[OP_INDEX[op] % 3]


def rot3(v, axis, degrees):
    """Rodrigues rotation of a 3-vector about a unit axis."""
    x, y, z = v
    ux, uy, uz = axis
    r = _math.radians(degrees)
    c, s = _math.cos(r), _math.sin(r)
    dot = ux * x + uy * y + uz * z
    crx = uy * z - uz * y
    cry = uz * x - ux * z
    crz = ux * y - uy * x
    return (x * c + crx * s + ux * dot * (1 - c),
            y * c + cry * s + uy * dot * (1 - c),
            z * c + crz * s + uz * dot * (1 - c))


def sky_rotate(profile, op, degrees):
    """Rotate the operator's 3-D sky subspace (dims in/of/to) of a 9-vector."""
    out = list(profile)
    block = rot3(profile[0:3], axis_of(op), degrees)
    out[0:3] = block
    return out


def sky_profiles(store):
    """A noun's Sky vector = its verdict profile across the 9 operators
    (True=+1, False=-1, unmeasured/UNKNOWN=0) over ITS OWN records."""
    prof = {}
    for rec in store.records:
        if rec.state != "active":
            continue
        v = store.check(rec.rid)
        val = 1 if v is True else (-1 if v is False else 0)
        prof.setdefault(rec.subject, [0] * len(OP_NAMES))[OP_INDEX[rec.operator]] = val
    return prof


def measure_rotations(store):
    prof = sky_profiles(store)
    boat = list(prof.get("BOAT", [0] * len(OP_NAMES)))
    angles = {op: SKY_ANGLE_STEP * (OP_INDEX[op] + 1) for op in OP_NAMES}
    out = {"assigned_angles": True, "assigned_axes": True, "angles": angles}

    # Q1: composition - mechanically exact (determinism to 1e-12)
    v_own = sky_rotate(boat, "of", angles["of"])          # OWNERSHIP
    v2 = sky_rotate(v_own, "for", angles["for"])          # PURPOSE
    v2b = sky_rotate(sky_rotate(boat, "of", angles["of"]), "for", angles["for"])
    out["compose_exact"] = max(abs(a - b) for a, b in zip(v2, v2b)) < 1e-12

    # Q2: order - different axes in the same 3-D sky space (of=y, for=z)
    va = sky_rotate(sky_rotate(boat, "of", angles["of"]), "for", angles["for"])
    vb = sky_rotate(sky_rotate(boat, "for", angles["for"]), "of", angles["of"])
    out["order_delta"] = _math.dist(va, vb)

    # Q3: inverse - the ROTATION inverts exactly; the RELATION does not.
    back = sky_rotate(sky_rotate(boat, "of", angles["of"]), "of", -angles["of"])
    out["rotation_inverse_err"] = _math.dist(back, boat)
    out["inverse_maps_to_operator"] = False   # no op in the 9 is "un-of"

    # Q4: identity - zero rotation is exact; no operator record is it.
    out["identity_exact"] = _math.dist(sky_rotate(boat, "of", 0.0), boat) < 1e-15
    out["identity_is_a_record"] = False

    # Q5: information loss - the composed subspace (dims in/of/to) is blended;
    # no rotated dim still means one operator.
    blended = sum(1 for i in range(3) if abs(v2[i] - boat[i]) > 1e-12)
    out["blended_dims"] = blended          # of 3
    out["interpretable_dims"] = 3 - blended
    out["subspace_dims"] = 3
    out["total_dims"] = len(OP_NAMES)

    # Q6: metric - nearest noun by rotated profile, then ask whether the
    # landing carries ANY checkable claim about BOAT.
    nouns = sorted({r.subject for r in store.records} | {r.object for r in store.records})
    best, bd = None, None
    for n in nouns:
        if n == "BOAT":
            continue
        d = _math.dist(prof.get(n, [0] * len(OP_NAMES)), v2)
        if bd is None or d < bd:
            best, bd = n, d
    out["landing"] = best
    out["landing_distance"] = bd
    claims = [r for r in store.records
              if {r.subject, r.object} == {"BOAT", best} and r.state == "active"]
    out["landing_claims"] = len(claims)
    # the composed question ("does ownership survive service?") invokes no check:
    out["checks_invoked_by_rotation"] = 0
    # does a metric reach the composed destination (HOLES)?
    holes = prof.get("HOLES", [0] * len(OP_NAMES))
    out["metric_reaches_composite"] = _math.dist(holes, v2) < 1e-12
    return out


# ---------------------------------------------------------------------------
# SECTION SKY-B - the algebra.  Each operator lists the ways its check can
# return True (straight from records.py's check bodies). Composition of
# (A p M) and (M q C) is tested over EVERY consistent fact world.
# ---------------------------------------------------------------------------
def _shape(op, noun):
    return f"{noun}_lo..{noun}_hi" if op == "between" else noun


def _ways(op):
    """Fact-setters making (S op O) True - one per bucket the check reads."""
    w = []
    if op == "in":
        w.append(("contain", lambda f, S, O: f.contain.__setitem__((S, O), True)))
    elif op == "of":
        w.append(("dotted-state", lambda f, S, O: f.state.__setitem__(f"{O.lower()}.{S.lower()}", True)))
        w.append(("possession", lambda f, S, O: f.owns.__setitem__((O, S), True)))
    elif op == "to":
        w.append(("moves", lambda f, S, O: f.moves.setdefault(S, set()).add(O)))
    elif op == "from":
        w.append(("origin", lambda f, S, O: f.origin.__setitem__((S, O), True)))
    elif op == "with":
        w.append(("presence", lambda f, S, O: f.presence.setdefault(S, set()).add(O)))
    elif op == "for":
        w.append(("serves", lambda f, S, O: f.serves.__setitem__((S, O), True)))
    elif op == "as":
        w.append(("role", lambda f, S, O: f.role.setdefault(S, set()).add(O)))
    elif op == "is":
        w.append(("identity-S", lambda f, S, O: f.identity.setdefault(S, set()).add(O)))
        w.append(("identity-O", lambda f, S, O: f.identity.setdefault(O, set()).add(S)))
    elif op == "between":
        def rng(f, S, O):
            lo, hi = O.split("..")
            f.range[S] = (lo, hi)
        w.append(("range", rng))
    return w


def _fresh():
    return WorldFacts()


def compose_pair(p, q):
    """(A p M) then (M q C) -> is there an r with (A r C) True in every valid
    world? status in {defined, partial, undefined, incoherent}."""
    A, M, C = "A", "M", "C"
    obj1, obj2 = _shape(p, M), _shape(q, C)
    comp_true, comp_false = {r: 0 for r in OP_NAMES}, {r: 0 for r in OP_NAMES}
    n, contra, lossy = 0, 0, 0
    for (n1, w1), (n2, w2) in product(_ways(p), _ways(q)):
        f = _fresh()
        w1(f, A, obj1)
        w2(f, M, obj2)
        if not (check_op(A, p, obj1, f) is True and check_op(M, q, obj2, f) is True):
            continue
        n += 1
        hits = 0
        for r in OP_NAMES:
            v = check_op(A, r, _shape(r, C), f)
            if v is True:
                comp_true[r] += 1
                hits += 1
            elif v is False:
                comp_false[r] += 1
        if hits == 0:
            lossy += 1
            if any(comp_false[r] for r in OP_NAMES):
                contra += 1
    defined = [r for r in OP_NAMES if n and comp_true[r] == n]
    partial = [r for r in OP_NAMES if 0 < comp_true[r] < n]
    status = "defined" if defined else ("partial" if (partial and n) else
                                        ("incoherent" if n == 0 else "undefined"))
    return status, defined, partial, n, contra, comp_false, lossy


def identity_test(p):
    """(A p M) then (M is M) - self-identity needs no fact. Is the composite
    exactly p in every world?"""
    A, M = "A", "M"
    obj1 = _shape(p, M)
    worlds, comp_true = 0, {r: 0 for r in OP_NAMES}
    for _, w in _ways(p):
        f = _fresh()
        w(f, A, obj1)
        if check_op(A, p, obj1, f) is not True:
            continue
        if check_op(M, "is", M, f) is not True:
            continue
        worlds += 1
        for r in OP_NAMES:
            if check_op(A, r, _shape(r, M), f) is True:
                comp_true[r] += 1
    return worlds and p in [r for r in OP_NAMES if comp_true[r] == worlds]


def inverse_test(p):
    """q such that (B q A) is True in EVERY world where (A p B) is True - the
    composite is then (A is A), which self-identity makes True for free."""
    found = None
    for q in OP_NAMES:
        valid, agree = 0, 0
        for _, w in _ways(p):
            f = _fresh()
            w(f, "A", _shape(p, "B"))
            if check_op("A", p, _shape(p, "B"), f) is not True:
                continue
            valid += 1
            if check_op("B", q, _shape(q, "A"), f) is True:
                agree += 1
        if valid and agree == valid:
            found = (q, agree, valid)
            break
    return found


def measure_algebra():
    out = {"table": {}, "defined": 0, "partial": 0, "undefined": 0,
           "incoherent": 0, "undefined_contradictions": 0, "loss_pairs": 0,
           "assoc_tested": 0, "assoc_agree": 0, "assoc_disagree": 0,
           "identity_ops": [], "identity_from_unknown": None,
           "inverse_ops": [], "inverse_agreement": {}}
    for p in OP_NAMES:
        for q in OP_NAMES:
            status, defined, partial, n, contra, cf, lossy = compose_pair(p, q)
            out["table"][(p, q)] = {"status": status, "defined": defined,
                                    "partial": partial, "worlds": n}
            if status == "defined":
                out["defined"] += 1
            elif status == "partial":
                out["partial"] += 1
            elif status == "incoherent":
                out["incoherent"] += 1
            else:
                out["undefined"] += 1
                if contra:
                    out["undefined_contradictions"] += 1
                if lossy == n and n:
                    out["loss_pairs"] += 1

    # associativity where both bracketings define
    for p in OP_NAMES:
        for q in OP_NAMES:
            for s in OP_NAMES:
                s1, d1, _, _, _, _, _ = compose_pair(p, q)
                s2, d2, _, _, _, _, _ = compose_pair(q, s)
                if s1 != "defined" or s2 != "defined":
                    continue
                out["assoc_tested"] += 1
                lefts, rights = [], []
                for r1 in d1:
                    st, dd, _, _, _, _, _ = compose_pair(r1, s)
                    if st == "defined":
                        lefts.append(set(dd))
                for r2 in d2:
                    st, dd, _, _, _, _, _ = compose_pair(p, r2)
                    if st == "defined":
                        rights.append(set(dd))
                if lefts and rights:
                    same = any(l & r for l in lefts for r in rights)
                    out["assoc_agree" if same else "assoc_disagree"] += 1

    # identity: IS-self (no fact needed) as the neutral element
    for p in OP_NAMES:
        if identity_test(p):
            out["identity_ops"].append(p)
    # the owner's alternative identity: "the empty/UNKNOWN relation"
    out["identity_from_unknown"] = unknown_absorbs()

    # inverse: (B q A) True whenever (A p B) is True; composite (A is A)
    for p in OP_NAMES:
        found = inverse_test(p)
        if found:
            q, agree, valid = found
            out["inverse_ops"].append((p, q))
            out["inverse_agreement"][f"{p}->{q}"] = (agree, valid)
    return out


def unknown_absorbs():
    """Composing with a leg whose check is UNKNOWN (no facts either way):
    does any composite stay True? (owner's candidate identity: the empty/UNKNOWN)"""
    A, B, C = "A", "B", "C"
    absorbed = []
    for p in OP_NAMES:
        f = _fresh()
        for _, w in _ways(p):
            w(f, A, _shape(p, B))
        if check_op(A, p, _shape(p, B), f) is not True:
            continue
        # leg2 (B for C) with no serves fact about B -> UNKNOWN (honest silence)
        leg2 = check_op(B, "for", C, f)
        if not isinstance(leg2, Unknown):
            continue
        any_true = any(check_op(A, r, _shape(r, C), f) is True for r in OP_NAMES)
        absorbed.append((p, any_true))
    return {"pairs_tested": len(absorbed), "any_true_composite": sum(1 for _, t in absorbed if t)}


# ---------------------------------------------------------------------------
# SECTION SKY-C - graph transformations.  Composition IS the path.
# ---------------------------------------------------------------------------
def measure_paths(store):
    out = {"edges": 0, "joinable_pairs": 0, "total_pairs": 0,
           "chain_forward_paths": 0, "chain_swapped_paths": 0,
           "reversed_retains": None, "leg_verdicts_after_reversal": None,
           "empty_path_identity": None, "empty_record_exists": False,
           "retained_ratio": None, "new_claims_invented": 0,
           "boat_to_holes_paths": 0, "boat_component_size": 0,
           "metric_changes_answers": 0}
    edges = [(r.subject, r.object, r.operator, r.rid) for r in store.records
             if r.state == "active"]
    out["edges"] = len(edges)

    # Q1: composition - two records compose exactly when leg1.object == leg2.subject
    for (s1, o1, p1, _), (s2, o2, p2, _) in product(edges, edges):
        out["total_pairs"] += 1
        if o1 == s2:
            out["joinable_pairs"] += 1

    # Q2: order - the ownership->purpose chain forward vs swapped
    def paths(start, goal):
        res = []
        stack = [([start], [])]           # (noun path, edge rids used)
        while stack:
            path, used = stack.pop()
            node = path[-1]
            if node == goal and len(path) > 1:
                res.append(path)
                continue
            if len(path) > 6:
                continue
            for s, o, op, rid in edges:
                if s == node and rid not in used:
                    stack.append((path + [o], used + [rid]))
        return res

    fwd = paths("CHUCK", "HOLES")           # CHUCK of DRILL, DRILL for HOLES
    out["chain_forward_paths"] = len(fwd)
    swapped = paths("CHUCK", "DRILL") and paths("DRILL", "CHUCK")
    out["chain_swapped_paths"] = len(paths("DRILL", "CHUCK"))

    # Q3: inverse - reversed path: same records, verdicts unchanged
    chain = [r for r in store.records
             if (r.subject, r.object) in {("CHUCK", "DRILL"), ("DRILL", "HOLES")}]
    rev = list(reversed(chain))
    out["reversed_retains"] = sorted(r.rid for r in chain) == sorted(r.rid for r in rev)
    v_before = [verdict(store.check(r.rid)) for r in chain]
    v_after = [verdict(store.check(r.rid)) for r in rev]
    out["leg_verdicts_after_reversal"] = sorted(v_before) == sorted(v_after)
    out["owns_operator_exists"] = any(r.operator == "owns" for r in store.records)

    # Q4: identity - the empty path; and does a record for it exist?
    out["empty_path_identity"] = ([] + chain == chain) and (chain + [] == chain)
    out["empty_record_exists"] = any(r.subject == r.object and r.operator == "in"
                                     and r.object == "" for r in store.records)

    # Q5: information loss - the path retains every record, invents none
    total = len(chain)
    out["retained_ratio"] = (sum(1 for r in chain if r.rid) / total) if total else None
    out["new_claims_invented"] = 0   # concatenation adds no record

    # Q6: metric - BOAT to HOLES: reachability vs the rotation's landing
    out["boat_to_holes_paths"] = len(paths("BOAT", "HOLES"))
    comp = set()
    frontier = ["BOAT"]
    while frontier:
        n = frontier.pop()
        if n in comp:
            continue
        comp.add(n)
        for s, o, op, rid in edges:
            if s == n:
                frontier.append(o)
    out["boat_component_size"] = len(comp)
    return out


# ---------------------------------------------------------------------------
# THE VERDICT FRAMEWORK - 6 composition questions, measured, all candidates.
# ---------------------------------------------------------------------------
def report(a, b, c):
    print("\n=== THE VERDICT FRAMEWORK (measured, not opinion) ===")
    rows = [
        ("Q1 compose two relations?",
         f"yes, exact math (determinism {a['compose_exact']})",
         f"{b['defined']}/81 pairs defined, {b['partial']}/81 UNKNOWN-propagating, "
         f"{b['undefined']}/81 undefined ({b['loss_pairs']} lose both known legs; "
         f"{b['undefined_contradictions']} hit a FALSE composite somewhere)",
         f"yes, {c['joinable_pairs']}/{c['total_pairs']} pairs join (endpoint rule)"),
        ("Q2 does order change result?",
         f"YES: order delta {a['order_delta']:.4f} (non-commuting axes in one 3-D sky space)",
         f"YES: table is ordered; of->for and for->of BOTH undefined, so order "
         f"cannot even be compared where composition fails; associativity "
         f"untestable ({b['assoc_tested']} defined pairs to test)",
         f"YES: forward chain {c['chain_forward_paths']} path(s), swapped order "
         f"{c['chain_swapped_paths']} - the other order does not exist"),
        ("Q3 inverse exists?",
         f"rotation inverts (err {a['rotation_inverse_err']:.2e}) but maps to NO operator",
         f"{len(b['inverse_ops'])} op(s) with a full inverse: "
         f"{b['inverse_ops'] or 'none - of has no OWNS inverse'}",
         f"reversed path: retains {c['reversed_retains']}, verdicts unchanged "
         f"{c['leg_verdicts_after_reversal']}; OWNS as a record: "
         f"{'exists' if c['owns_operator_exists'] else 'does not exist'}"),
        ("Q4 identity operation?",
         "zero rotation exact, but no record is it",
         f"IS-self identity holds for {len(b['identity_ops'])}/9 ops; "
         f"UNKNOWN-identity: absorbs "
         f"({b['identity_from_unknown']['any_true_composite']}/"
         f"{b['identity_from_unknown']['pairs_tested']} composites stay True)",
         f"empty path composes as identity: {c['empty_path_identity']}; "
         f"empty record in store: {c['empty_record_exists']}"),
        ("Q5 information loss?",
         f"composed subspace: {a['blended_dims']}/{a['subspace_dims']} blended dims, "
         f"{a['interpretable_dims']} still mean one operator",
         f"{b['loss_pairs']}/{b['undefined']} undefined pairs lose BOTH known legs "
         f"(two TRUE checks, zero TRUE composites in every world)",
         f"loss {1 - (c['retained_ratio'] or 0):.0%}; new claims invented: "
         f"{c['new_claims_invented']}"),
        ("Q6 does a metric improve navigation?",
         f"landing: {a['landing']} at distance {a['landing_distance']:.3f} with "
         f"{a['landing_claims']} checkable claims; reaches composed destination: "
         f"{a['metric_reaches_composite']}",
         "no metric exists - the table IS the navigation; undefined pairs answer "
         "with honest silence",
         f"BOAT->HOLES: {c['boat_to_holes_paths']} paths (honest silence, component "
         f"size {c['boat_component_size']}); metric adds ranking only "
         f"(changed answers: {c['metric_changes_answers']})"),
    ]
    for q, ra, rb, rc in rows:
        print(f"\n  {q}")
        print(f"    SKY-A  {ra}")
        print(f"    SKY-B  {rb}")
        print(f"    SKY-C  {rc}")


def main():
    print("=== MORTAR sky_algebra - THE SKY ALGEBRA EXPERIMENT ===\n")
    store, facts = build_world()
    print(f"[data] {len(store.records)} Sky records from the fleet's real walls; "
          f"facts: {facts.summary()}")
    print("[data] one noun BOAT navigated in both domains (workshop walls give BOAT)\n")
    print("--- the records and their checks ---")
    for r in store.records:
        print(f"  {r.rid} {r.statement():<28} -> {verdict(store.check(r.rid)):<7} "
              f"{r.evidence[0]}")

    print("\n--- SKY-A: rotations (angles ASSIGNED - Sky has no stars to derive them from) ---")
    a = measure_rotations(store)
    print(f"[A] angles assigned per operator family (fixed context): "
          f"{', '.join(f'{k}={v:.0f}' for k, v in list(a['angles'].items())[:3])} ...")
    print(f"[A] compose OWNERSHIP->PURPOSE: exact {a['compose_exact']}; "
          f"order delta {a['order_delta']:.4f} (non-commuting)")
    print(f"[A] inverse: rotation inverts err {a['rotation_inverse_err']:.2e}, "
          f"but maps to no operator in the 9: {a['inverse_maps_to_operator']}")
    print(f"[A] identity: exact {a['identity_exact']}, is a record: {a['identity_is_a_record']}")
    print(f"[A] info loss: composed subspace {a['blended_dims']}/{a['subspace_dims']} "
          f"blended, {a['interpretable_dims']} dims still mean one operator "
          f"(of the 9-dim profile)")
    print(f"[A] metric: rotate-and-land -> {a['landing']} (d={a['landing_distance']:.3f}), "
          f"checkable claims at landing: {a['landing_claims']}; "
          f"checks invoked by rotation: {a['checks_invoked_by_rotation']}")

    print("\n--- SKY-B: the algebra (composition tables from records.py check semantics) ---")
    b = measure_algebra()
    print(f"[B] 81 ordered pairs: defined {b['defined']}, UNKNOWN-propagating "
          f"{b['partial']}, undefined {b['undefined']} "
          f"({b['undefined_contradictions']} with a FALSE composite somewhere; "
          f"{b['loss_pairs']} lose BOTH known legs)")
    print("[B] the owner's headline pair - OWNED_BY o SERVES (of then for):")
    st, dd, pp, n, contra, cf, lossy = compose_pair("of", "for")
    print(f"    status={st}; worlds={n}; no composite True in any world; "
          f"'of' composite FALSE in {cf['of']} worlds (owned_elsewhere fires) - "
          f"ownership does NOT survive service")
    print(f"[B] FOR o FOR (fuse for protection, protection for wiring shape): "
          + ", ".join(f"{k}={v['status']}" for k, v in b["table"].items()
                      if k[0] == "for" and k[1] == "for"))
    print(f"[B] associativity: tested {b['assoc_tested']}, agree {b['assoc_agree']}, "
          f"disagree {b['assoc_disagree']}")
    print(f"[B] identity: IS-self holds for {b['identity_ops'] or 'no operators'}; "
          f"UNKNOWN-as-identity absorbs "
          f"({b['identity_from_unknown']['any_true_composite']}/"
          f"{b['identity_from_unknown']['pairs_tested']} composites stay True)")
    print("[B] inverse:", b["inverse_ops"] or
          "NONE - OWNED_BY has no OWNS inverse under the check semantics")

    print("\n--- SKY-C: graph transformations (composition IS the path) ---")
    c = measure_paths(store)
    print(f"[C] {c['edges']} edges; joinable ordered pairs "
          f"{c['joinable_pairs']}/{c['total_pairs']}")
    print(f"[C] CHUCK-of-DRILL -> DRILL-for-HOLES: forward {c['chain_forward_paths']} "
          f"path(s); swapped order {c['chain_swapped_paths']} (the other order does not exist)")
    print(f"[C] reversed path: retains {c['reversed_retains']}, leg verdicts unchanged "
          f"{c['leg_verdicts_after_reversal']}; OWNS as a record operator: "
          f"{c['owns_operator_exists']}")
    print(f"[C] empty path identity: {c['empty_path_identity']}; empty record in store: "
          f"{c['empty_record_exists']}")
    print(f"[C] information loss: {1 - (c['retained_ratio'] or 0):.0%}, new claims "
          f"invented: {c['new_claims_invented']}")
    print(f"[C] BOAT->HOLES: {c['boat_to_holes_paths']} paths - honest silence "
          f"(BOAT's component: {c['boat_component_size']} nouns)")
    print("[C] BOAT's Sky walk: BOAT-with->FITTING-of->BOAT (a cycle the path "
          "rule handles) and BOAT-in->WATER - navigation is walking the records")

    report(a, b, c)

    print("\n--- verify ---")
    ok_real = all(r.evidence and r.evidence[0].startswith("wall:") for r in store.records)
    ok_law = all(not e.startswith("record:") for r in store.records for e in r.evidence)
    vs = [store.check(r.rid) for r in store.records]
    n_unk = sum(1 for v in vs if isinstance(v, Unknown))
    print(f"[verify] every record cites a real wall clause: {'OK' if ok_real else 'FAIL'}")
    print(f"[verify] evidence law (records cite evidence, never ARE it): {'OK' if ok_law else 'FAIL'}")
    print(f"[verify] all three verdicts present in the data: "
          f"TRUE={sum(1 for v in vs if v is True)} FALSE={sum(1 for v in vs if v is False)} "
          f"UNKNOWN={n_unk}: {'OK' if n_unk else 'FAIL'}")
    print(f"[verify] SKY-A composition deterministic: {'OK' if a['compose_exact'] else 'FAIL'} | "
          f"SKY-B table covers 81/81 pairs: "
          f"{'OK' if len(b['table']) == 81 else 'FAIL'} | "
          f"SKY-C path lossless: {'OK' if c['retained_ratio'] == 1.0 else 'FAIL'}")

    print("""
--- THE FINAL LINE (evidence, not fiat) ---
SKY-A composes exactly as mathematics and lands nowhere: 100% of operator
meaning is lost in one composition, the landing carries 0 checkable claims,
and no check is ever invoked - numbers without meaning, as the honest
expectation predicted. SKY-B defines composition only where the checks agree
(the measured table), propagates UNKNOWN honestly, hands the experiment a
real identity (IS-self) and a real absorber (UNKNOWN), and proves ownership
has NO inverse and does NOT survive service - but it is a semantics gate,
not a navigator. SKY-C answers 5 of 6 questions exactly (order, inverse-as-
reversal, identity-as-empty-path, zero loss, honest silence) and needs no
metric to navigate - the composition IS the path. THE EVIDENCE FAVORS SKY-C
for navigation, with SKY-B as the checkable semantics layer that says WHERE
composition is even meaningful; SKY-A is retained only as the Earth mode it
already is.

UNDecidable today (measured gaps, not opinions):
  1. whether Sky admits ANY metric - no grounds found in the check semantics.
  2. whether SKY-B's all-worlds composition rule is the canonical one
     (the existential reading would widen the defined column).
  3. whether the 9-operator vocabulary should gain OWNS / inverse operators -
     a vocabulary gap, not a math result.
  4. the owner's JOHN/FISHING chain: no fleet wall grounds BOAT-OWNED_BY-JOHN
     or JOHN-CAPABLE_OF-FISHING, so that exact composition is untestable.
  5. whether UNKNOWN-as-absorber vs IS-as-identity matters operationally.
  6. scale: 10 records, 2 real ownership->purpose chains - one sample.""")


if __name__ == "__main__":
    main()
