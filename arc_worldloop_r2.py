"""MORTAR / ARC lane -- THE WORLD-LOOP r2: OBJECT-SCOPED ORGANS.

r1's verdict (a430544): the loop machinery scored 0/20 and the break was
localized to the organ-episode mapping -- every r1 organ was a GLOBAL,
position-free grid->grid function, while 55/55 episodes carry content-
dependent change records (BECAME 475, MOVED 189, ADDED 84, REMOVED 59,
CROPPED 18, RESIZED 7).  Compositions of position-free functions are
position-free, so no body could ground "move THIS shape to where the marker
sits".  The named closure: organs must shrink to the size of the change
records -- per-object acts -- and the binder assembles per-object acts into
one body.  r2 is that closure.

THE r2 MACHINERY (replaces the global-operator organ set; the loop stages
keep their r1 meaning):

  episode     = train pair (arc_worldloop.LoopLedger reused unchanged: the
                adapter's change records ARE the episode's observations)
  an ORGAN    = one OBJECT-SCOPED ACT: "objects with signature S transform
                <form>", with parameters MEASURED PER PAIR from the same
                input->output comparison the adapter's change records
                perform, at per-object grain.  (Lineage, declared: r1's
                records name shape indices in components(background=0)
                order; r2 re-derives objects with background = each grid's
                dominant color -- a declared refinement grids with non-zero
                fields force -- and the M13 exact-reproduction check below
                is the stronger claim that the acts explain the records.)
  a BODY      = a bound set of acts that reproduces EVERY episode (M13 at
                body level, unchanged) AND connects to the TEST INPUT: the
                projection fires only through acts whose signatures match
                test-input objects; a body whose every act is inert in the
                test world cannot ground it (the prompt's applicability
                law -- a signature-scoped act with no matching object has
                nothing to apply to).  Inert acts (per-episode signatures
                absent from the test world) are reported, not hidden.
  projection  = find the test-input objects matching the bound signatures
                -> apply the bound acts -> the predicted grid (SIMULATED).

ACT VOCABULARY (declared before the run; forms x parameter slots):

  REMOVED      the object's cells -> background
  PAINT        the object is recolored in place      color = to C | of <sig>
  SHIFT        the object moves, color kept          dest  = by (dr,dc) | to <sig>
  SHIFT_PAINT  both                                  dest + color slots
  REPLACED     the object keeps its origin but is redrawn ("gained/lost
               parts"): new relative mask + color slot
  COPIED       objects of class S each spawn a copy of themselves at a
               derived destination ("added" records): dest = abs (r,c) |
               rel (<sig>,(dr,dc)); color slot as above

SIGNATURE SCOPES (declared, most specific first): color+mask ("cm"),
mask ("m"), color+size ("cs"), size ("s"), color ("c"), single-cell
("s1"), dominant-unique ("dom").  The last two are RELATIONAL scopes (the
sprite-selector lane's finding: selection is often not a property of one
sprite) -- aabf363d's rule is literally "the dominant object BECAME the
single marker's color; the marker was REMOVED", which no constant-color
parameter can bind across pairs whose marker colors differ.

RELATIONAL PARAMETERS carry the same law as the selectors lane's
anchor-uniqueness law: an anchor signature ("of M", "to M", "rel (M,d)")
is only derived when exactly ONE object of that pair matches M -- an
anchor is an anchor only if it marks one thing.

BINDING LAW (M13, at body level, unchanged from r1): an act survives only
if EVERY object instance carrying its signature, across ALL episodes,
shows the SAME act; a body survives only if applying its acts to each
train input reproduces the train output EXACTLY (direct re-verification,
no memo).  Signature ambiguity (same signature, different treatments) is
reported, never smoothed over.

CANVAS LAW: a body also binds the output canvas -- ("same",) dims as the
input, or ("fixed", dims) constant across pairs -- measured; no law =
honest abstention (crop/generate-class episodes are outside the act
vocabulary and are named as such).

HONESTY LAWS (inherited from r1, restated):
  - acts come from the TRAIN pairs' change records only; no test-output
    peeking at any stage; the scorer is external (arc_solve.score) and
    runs last
  - the TEST INPUT is read for the applicability gate and the projection
    only (which objects carry the bound signatures) -- never its output
  - abstention is first-class and names the failed stage (canvas law,
    signature ambiguity, unexplained added object, act matches nothing in
    the test input)
  - projections are SIMULATED; every number printed is measured over the
    named data; 0 LLM calls

KNOWN SCOPE LIMITS (stated up front, per the prompt's honesty clause):
  - signature matching may over-match (a test object sharing a signature
    with a changed train object gets the act too -- one-object-per-signature
    tasks are safe, multi-instance tasks are not) or under-match (a test
    object of the same shape in a new color misses a ("cm", ...) act)
  - one deterministic matcher pairs input objects to output objects (same
    mask, nearest origin); a wrong pairing surfaces as signature ambiguity
    or an M13 failure, never as a silent guess
  - objects are 4-connected same-color components (comp4, the adapter's
    native grain) or bbox-merged same-color sprites (arc_selectors.sprites,
    the selector lane's grain); the seg is a per-task measured choice,
    comp4 first, sprite second -- both train-side

REGRESSION: none expected -- r2 is new machinery alongside r1;
arc_worldloop.py is untouched and its run stays reproducible.

Run:  python arc_worldloop_r2.py
"""
import time
from collections import Counter, defaultdict

import arc_loader
import arc_selectors
import arc_solve
import arc_worldloop
from arc_worldloop import BASELINES, LoopLedger, agi2_cohort, arc1_cohort, \
    score_two
from arc_loader import COLOR_NAMES, grid_dims

# ---------------------------------------------------------------------------
# objects and signature scopes
# ---------------------------------------------------------------------------
SEGS = ("comp4", "sprite")       # declared preference order

SCOPE_PRIORITY = {"cm": 0, "m": 1, "cs": 2, "s": 3, "c": 4, "s1": 5,
                  "dom": 6}
FORM_PRIORITY = {"REPLACED": 0, "SHIFT_PAINT": 1, "SHIFT": 2, "PAINT": 3,
                 "REMOVED": 4, "COPIED": 5}
FORMS = ("REMOVED", "PAINT", "SHIFT", "SHIFT_PAINT", "REPLACED", "COPIED")


def _dominant(g):
    return Counter(v for row in g for v in row).most_common(1)[0][0]


def _objects(g, seg):
    """The grid's objects with signature scopes attached.  Deterministic
    row-major order; 'dom' only when the maximum size is unique (an anchor
    is an anchor only if it marks one thing)."""
    if seg == "comp4":
        raw = arc_loader.components(g, background=_dominant(g))
    else:
        raw = arc_selectors.sprites(g)
    objs = sorted(raw, key=lambda d: (d["r0"], d["c0"]))
    if not objs:
        return []
    mx = max(o["size"] for o in objs)
    n_dom = sum(1 for o in objs if o["size"] == mx)
    out = []
    for o in objs:
        rel = tuple(sorted((r - o["r0"], c - o["c0"]) for r, c in o["cells"]))
        mk = (o["h"], o["w"], rel)
        keys = [("cm", o["color"], mk), ("m", mk),
                ("cs", o["color"], o["size"]), ("s", o["size"]),
                ("c", o["color"])]
        if o["size"] == 1:
            keys.append(("s1",))
        if o["size"] == mx and n_dom == 1:
            keys.append(("dom",))
        o = dict(o)
        o["rel"], o["mk"], o["keys"], o["keyset"] = rel, mk, keys, set(keys)
        out.append(o)
    return out


def cname(v):
    return COLOR_NAMES.get(v, str(v))


# ---------------------------------------------------------------------------
# per-pair act-instance derivation (train pairs only)
# ---------------------------------------------------------------------------
def _unique_keys(objs, target):
    """Scope keys that identify `target` ALONE in this grid (the
    anchor-uniqueness law: an anchor is an anchor only if it marks one
    thing)."""
    out = []
    for k in target["keys"]:
        if sum(1 for o in objs if k in o["keyset"]) == 1:
            out.append(k)
    return out


def _cmode_cands(target_color, objs):
    """Color-slot candidates that resolve to `target_color`:
    ('to', C) always; ('of', K) when a uniquely-keyed object of that color
    exists in the same (input) grid."""
    cands = {("to", target_color)}
    for o in objs:
        if o["color"] != target_color:
            continue
        for k in _unique_keys(objs, o):
            cands.add(("of", k))
    return cands


def _pair_instances(p, seg):
    """One pair -> (instances, unexplained, dims_law_cands).
    instances: per INPUT object, {form: set(param tuples)} candidate acts.
    The matcher: same relative mask, nearest origin, deterministic."""
    gi, go = p["input"], p["output"]
    di, do = grid_dims(gi), grid_dims(go)
    Oi, Oo = _objects(gi, seg), _objects(go, seg)
    bymk = defaultdict(list)
    for j, o in enumerate(Oo):
        bymk[o["mk"]].append(j)
    used = set()
    inst = {}
    for i, s in enumerate(Oi):
        cc = defaultdict(set)
        cands = sorted(((( o["r0"] - s["r0"], o["c0"] - s["c0"]), j)
                        for j in bymk[s["mk"]] if j not in used),
                       key=lambda x: (abs(x[0][0]) + abs(x[0][1]), x[1]))
        if not cands:
            cc["REMOVED"].add(None)
            # REPLACED: an unmatched output object at this origin = the
            # object kept its place and was redrawn ("gained parts")
            for j, o in enumerate(Oo):
                if j in used or (o["r0"], o["c0"]) != (s["r0"], s["c0"]):
                    continue
                for m in _cmode_cands(o["color"], Oi):
                    cc["REPLACED"].add(
                        (o["mk"][0], o["mk"][1], o["mk"][2], m))
            inst[i] = {"obj": s, "cands": cc}
            continue
        d, j = cands[0]
        used.add(j)
        o = Oo[j]
        moved, recol = d != (0, 0), o["color"] != s["color"]
        if not moved and not recol:
            inst[i] = {"obj": s, "cands": cc}          # KEPT: no act
        else:
            form = "PAINT" if not moved else (
                "SHIFT" if not recol else "SHIFT_PAINT")
            dests = {("by", d)}
            for x in Oi:
                if (x["r0"], x["c0"]) != (o["r0"], o["c0"]):
                    continue
                for k in _unique_keys(Oi, x):
                    dests.add(("to", k))
            modes = _cmode_cands(o["color"], Oi)
            if form == "PAINT":
                cc["PAINT"] |= modes
            else:
                for dest in dests:
                    for m in modes:
                        cc[form].add((dest, m))
            inst[i] = {"obj": s, "cands": cc}
    # COPIED: unused output objects whose mask matches an input object --
    # that input object spawned a copy of itself
    unexplained = 0
    for j, o in enumerate(Oo):
        if j in used:
            continue
        srcs = [s for s in Oi if s["mk"] == o["mk"]]
        if not srcs:
            unexplained += 1
            continue
        dests = {("abs", (o["r0"], o["c0"]))}
        for x in Oi:
            delta = (o["r0"] - x["r0"], o["c0"] - x["c0"])
            for k in _unique_keys(Oi, x):
                dests.add(("rel", (k, delta)))
        modes = _cmode_cands(o["color"], Oi)
        for idx, s in enumerate(Oi):
            if s not in srcs:
                continue
            cur = inst.setdefault(idx, {"obj": s, "cands": defaultdict(set)})
            for dest in dests:
                for m in modes:
                    cur["cands"]["COPIED"].add((dest, m))
    return inst, unexplained, di, do


# ---------------------------------------------------------------------------
# consistency -> acts (M13 at act grain: one act, every matching instance)
# ---------------------------------------------------------------------------
class Act:
    def __init__(self, scope, form, params):
        self.scope, self.form, self.params = scope, form, params
        self.instances = 0      # measured matching object-instances (train)

    def key(self):
        return (self.scope, self.form, self.params)

    def words(self):
        s = _scope_words(self.scope)
        p = self.params
        if self.form == "REMOVED":
            return "%s REMOVED" % s
        if self.form == "PAINT":
            return "%s BECAME %s" % (s, _cword(p))
        if self.form in ("SHIFT", "SHIFT_PAINT"):
            dest, m = p
            col = "" if self.form == "SHIFT" else " and BECAME %s" % _cword(m)
            return "%s MOVED %s%s" % (s, _dword(dest), col)
        if self.form == "REPLACED":
            _h, _w, rel, m = p
            return "%s REPLACED by the %dx%d mask %s in %s" % (
                s, _h, _w, _maskword(rel), _cword(m))
        dest, m = p
        return "%s COPIED to %s in %s" % (s, _dword(dest), _cword(m))


def _scope_words(scope):
    k = scope[0]
    if k == "cm":
        _c, (h, w, _rel) = scope[1], scope[2]
        return "objects of %s shaped %dx%d" % (cname(_c), h, w)
    if k == "m":
        h, w, _rel = scope[1]
        return "objects shaped %dx%d (any color)" % (h, w)
    if k == "cs":
        return "objects of %s of size %d" % (cname(scope[1]), scope[2])
    if k == "s":
        return "objects of size %d" % scope[1]
    if k == "c":
        return "objects of %s" % cname(scope[1])
    if k == "s1":
        return "single-cell objects"
    return "the dominant object"


def _cword(m):
    if m[0] == "to":
        return cname(m[1])
    if m[0] == "same":
        return "the same color"
    return "the color of %s" % _sigword(m[1])


def _dword(d):
    if d[0] == "by":
        return "by (%+d,%+d)" % d[1]
    if d[0] == "to":
        return "to where %s sits" % _sigword(d[1])
    if d[0] == "abs":
        return "at fixed cell r%dc%d" % d[1]
    return "relative to %s by (%+d,%+d)" % (_sigword(d[1][0]), d[1][1][0],
                                            d[1][1][1])


def _sigword(k):
    if k[0] == "s1":
        return "a single-cell object"
    if k[0] == "dom":
        return "the dominant object"
    if k[0] == "c":
        return "the %s object" % cname(k[1])
    if k[0] == "s":
        return "the size-%d object" % k[1]
    if k[0] == "cs":
        return "the %s size-%d object" % (cname(k[1]), k[2])
    if k[0] == "m":
        return "the %dx%d-shaped object" % (k[1][0], k[1][1])
    if k[0] == "cm":
        return "the %s %dx%d object" % (cname(k[1]), k[2][0], k[2][1])
    return str(k)


def _maskword(rel):
    return "{%s}" % " ".join("r%dc%d" % (r, c) for r, c in rel)


def candidate_acts(all_inst):
    """acts = (scope, form, params) where EVERY object instance carrying the
    scope, across ALL episodes, carries the same (form, params) candidate.
    KEPT instances (empty candidate sets) block acts at their scopes -- a
    signature whose members disagree is ambiguity, reported not smoothed."""
    by_scope = defaultdict(list)
    for inst in all_inst:
        for k in inst["obj"]["keys"]:
            by_scope[k].append(inst)
    acts = []
    for scope, lst in by_scope.items():
        for form in FORMS:
            sets = []
            ok = True
            for x in lst:
                ps = x["cands"].get(form)
                if not ps:
                    ok = False
                    break
                sets.append(ps)
            if not ok:
                continue
            inter = set.intersection(*sets)
            for params in inter:
                a = Act(scope, form, params)
                a.instances = len(lst)
                acts.append(a)
    return acts


# ---------------------------------------------------------------------------
# bodies: claim cover x canvas law, M13-verified
# ---------------------------------------------------------------------------
def _claim_objects(objs, acts):
    """Exclusive claim resolution: most specific scope wins, then form
    priority, then deterministic params order.  COPIED acts are additive
    (a source can move AND spawn a copy), never exclusive."""
    excl = sorted((a for a in acts if a.form != "COPIED"),
                  key=lambda a: (SCOPE_PRIORITY[a.scope[0]],
                                 FORM_PRIORITY[a.form], repr(a.params)))
    claims = {}
    for i, o in enumerate(objs):
        for a in excl:
            if a.scope in o["keyset"]:
                claims[i] = a
                break
    return claims


def _apply_body(body, grid, gate=False):
    """Apply the bound acts to one grid -> (out|None, note, audit).
    None = the body cannot ground this grid (named).
    gate=True (the TEST projection only): acts whose signature matches no
    object in this world are INERT -- reported, not fatal (a body bound
    over several episodes carries per-episode signatures that another
    episode's world legitimately lacks); the body grounds the world only
    if >=1 act fires and every fired act applies fully.  M13 verification
    runs ungated."""
    objs = _objects(grid, body["seg"])
    if not objs:
        return None, "no objects in the grid", {}
    claims = _claim_objects(objs, body["acts"])
    audit = {"claims": {}, "anchors": {}, "acts_matched": {}}
    for a in body["acts"]:
        n = sum(1 for o in objs if a.scope in o["keyset"])
        audit["acts_matched"][a.words()] = n
    # canvas: the transformed grid starts as the input (kept objects live
    # there) when the bound canvas matches, else as a background field
    dims = grid_dims(grid)
    H, W = dims if body["law"] == "same" else body["law"][1]
    bg = _dominant(grid)
    if (H, W) == dims:
        out = [row[:] for row in grid]
    else:
        out = [[bg] * W for _ in range(H)]

    def anchor(sig):
        m = [o for o in objs if sig in o["keyset"]]
        if not m:
            audit["anchors"][_sigword(sig)] = "ABSENT"
            return None
        audit["anchors"][_sigword(sig)] = \
            "resolved (first of %d)" % len(m) if len(m) > 1 else "resolved"
        return m[0]

    def color_of(m):
        if m[0] == "to":
            return m[1]
        if m[0] == "same":
            return None                       # caller fills the source color
        x = anchor(m[1])
        return x["color"] if x else None

    def paint(cells, r0, c0, color):
        for dr, dc in cells:
            r, c = r0 + dr, c0 + dc
            if 0 <= r < H and 0 <= c < W:
                out[r][c] = color

    # applicability: at the gate, >=1 act must fire here (a body whose every
    # act is inert cannot ground this world); inert acts are reported
    if gate:
        fired = sum(n for n in audit["acts_matched"].values() if n)
        if not fired:
            return None, ("no bound act's signature matches any object in "
                          "this grid -- the body cannot ground it"), audit
    # pass 1: clear claimed origins
    for i, o in enumerate(objs):
        a = claims.get(i)
        if a is None:
            audit["claims"]["(kept)"] = audit["claims"].get("(kept)", 0) + 1
            continue
        audit["claims"][a.words()] = audit["claims"].get(a.words(), 0) + 1
        if a.form == "PAINT":
            continue
        for (r, c) in o["cells"]:
            if 0 <= r < H and 0 <= c < W:
                out[r][c] = bg
    # pass 2: paint
    for i, o in enumerate(objs):
        a = claims.get(i)
        if a is None:
            continue
        if a.form == "PAINT":
            col = color_of(a.params)
            if col is None:
                col = o["color"]
            paint(o["rel"], o["r0"], o["c0"], col)
        elif a.form in ("SHIFT", "SHIFT_PAINT"):
            dest, m = a.params
            if dest[0] == "by":
                r0, c0 = o["r0"] + dest[1][0], o["c0"] + dest[1][1]
            else:
                x = anchor(dest[1])
                if x is None:
                    return None, ("SHIFT anchor %s absent"
                                  % _sigword(dest[1])), audit
                r0, c0 = x["r0"], x["c0"]
            col = color_of(m) if a.form == "SHIFT_PAINT" else o["color"]
            if col is None:
                col = o["color"]
            paint(o["rel"], r0, c0, col)
        elif a.form == "REPLACED":
            _h, _w, rel, m = a.params
            col = color_of(m)
            if col is None:
                col = o["color"]
            paint(rel, o["r0"], o["c0"], col)
    # pass 3: copies (additive)
    for a in body["acts"]:
        if a.form != "COPIED":
            continue
        dest, m = a.params
        for o in objs:
            if a.scope not in o["keyset"]:
                continue
            if dest[0] == "abs":
                r0, c0 = dest[1]
            elif dest[0] == "rel":
                x = anchor(dest[1][0])
                if x is None:
                    return None, "COPIED anchor absent", audit
                r0, c0 = x["r0"] + dest[1][1][0], x["c0"] + dest[1][1][1]
            else:
                continue
            col = color_of(m)
            if col is None:
                col = o["color"]
            paint(o["rel"], r0, c0, col)
    return out, "body applied (%d acts)" % len(body["acts"]), audit


def _verify(body, pairs):
    """M13 at body level, direct re-check, no memo."""
    for p in pairs:
        out, _note, _a = _apply_body(body, p["input"])
        if out != p["output"]:
            return False
    return True


def _cover(acts, mode, all_inst):
    """Slot-1 body: the most-specific cover (drop any act whose train claim
    set is fully claimed by an already-kept act).  Slot-2 body: the FULL
    consistent act set (broader signatures may claim more of the test
    world).  Both are deterministic; both face the same M13 check."""
    if mode == "full":
        return list(acts)
    claim_of = []
    for x in all_inst:
        x["_id"] = id(x)
    set_of = {}
    for a in acts:
        set_of[a.key()] = {id(x) for x in all_inst
                           if a.scope in x["obj"]["keyset"]}
    kept, covered = [], set()
    for a in sorted(acts, key=lambda a: (SCOPE_PRIORITY[a.scope[0]],
                                         FORM_PRIORITY[a.form],
                                         repr(a.params))):
        if not (covered >= set_of[a.key()]):
            kept.append(a)
            covered |= set_of[a.key()]
    return kept


def form_bodies(pairs, seg):
    """-> (bodies, report).  Deterministic: derive instances, keep the
    consistent acts, bind the two declared covers, keep the M13-verified
    and distinct ones."""
    per_pair, unexplained_total = [], 0
    dims_i, dims_o = set(), set()
    for i, p in enumerate(pairs):
        inst, unexp, di, do = _pair_instances(p, seg)
        per_pair.append(inst)
        unexplained_total += unexp
        dims_i.add(di)
        dims_o.add(do)
    all_inst = [x for inst in per_pair for x in inst.values()]
    # canvas law
    if dims_o == dims_i:
        law = "same"
    elif len(dims_o) == 1:
        law = ("fixed", next(iter(dims_o)))
    else:
        return [], {"why": ("canvas law unavailable: output dims vary per "
                            "pair %s and differ from the inputs (crop/"
                            "generate-class episodes are outside the act "
                            "vocabulary)" % sorted(dims_o)),
                    "n_instances": len(all_inst), "n_consistent_acts": 0,
                    "law": None, "unexplained": unexplained_total}
    acts = candidate_acts(all_inst)
    rep = {"n_instances": len(all_inst), "n_consistent_acts": len(acts),
           "unexplained": unexplained_total, "law": law, "why": None}
    bodies = []
    for mode in ("cover", "full"):
        acts_m = _cover(acts, mode, all_inst)
        if not acts_m:
            continue
        body = {"seg": seg, "law": law, "acts": acts_m, "mode": mode}
        if not _verify(body, pairs):
            rep.setdefault("unverified", []).append(mode)
            continue
        bodies.append(body)
    if not bodies:
        if not acts:
            rep["why"] = ("no consistent object act: every signature class "
                          "either mixes treatments (signature ambiguity) or "
                          "its instances were kept")
        elif unexplained_total:
            rep["why"] = ("%d added object(s) have no input source (no act "
                          "can produce them)" % unexplained_total)
        else:
            rep["why"] = ("consistent acts exist but no declared cover "
                          "reproduced every episode (application semantics)")
    return bodies, rep


# ---------------------------------------------------------------------------
# one task through the r2 loop
# ---------------------------------------------------------------------------
def run_task_r2(tid, loader):
    task = loader(tid)
    pairs = task["train"]
    t0 = time.time()
    led = LoopLedger(tid, pairs)
    order_ok, n_eps = led.check_order()
    segs_tried = []
    bodies = None
    for seg in SEGS:                       # declared preference order
        b, rep = form_bodies(pairs, seg)
        segs_tried.append((seg, b, rep))
        if b:
            bodies = b
            break
    projections = []
    test_in = task["test"][0]["input"]
    applied_bodies = []
    seen_preds = set()
    if bodies:
        for body in bodies:
            pred, note, audit = _apply_body(body, test_in, gate=True)
            # ARC's 2-submission rule: the two slots must be DISTINCT --
            # duplicates are judged on the projected grid (where the two
            # bodies genuinely differ: cover vs full scoping)
            k = tuple(tuple(r) for r in (pred or []))
            if k in seen_preds:
                continue
            seen_preds.add(k)
            if pred is None:
                projections.append((None, note, "SIMULATED"))
            else:
                projections.append((pred, note, "SIMULATED"))
                applied_bodies.append((body, audit))
            if len(projections) == 2:
                break
    headline, slots = score_two(task, projections)
    return {"tid": tid, "headline": headline, "slots": slots,
            "projections": projections, "segs": segs_tried,
            "bodies": applied_bodies, "n_pairs": len(pairs),
            "n_episodes": n_eps, "order_ok": order_ok,
            "change_classes": dict(led.change_classes()),
            "secs": time.time() - t0}


def _fmt_scope_match(audit):
    parts = []
    for w, n in audit.get("acts_matched", {}).items():
        parts.append("%s -> %s" % (w, "%d test object(s)" % n if n
                                   else "INERT (no test match)"))
    for sig, how in audit.get("anchors", {}).items():
        parts.append("anchor %s: %s" % (sig, how))
    return parts


def run_cohort_r2(title, ids, loader):
    print()
    print("-" * 74)
    print("%s  (r1 baseline %s)" % (title, BASELINES.get(
        title, "0/10 (arc_worldloop r1, a430544)")))
    print("-" * 74)
    results = []
    for tid in ids:
        r = run_task_r2(tid, loader)
        results.append(r)
        print()
        print("task %s   (%d train pairs -> %d episodes; order law %s; "
              "change records %s)" % (
                  tid, r["n_pairs"], r["n_episodes"],
                  "HOLDS" if r["order_ok"] else "VIOLATED",
                  r["change_classes"]))
        for seg, b, rep in r["segs"]:
            tag = "body" if b else "no body"
            why = rep.get("why")
            extra = "" if not why else " -- %s" % why
            print("  seg %-6s: %s (%d instances, %d consistent acts, "
                  "law %s)%s" % (seg, tag, rep["n_instances"],
                                  rep["n_consistent_acts"], rep.get("law"),
                                  extra))
            if rep.get("unexplained"):
                print("     unexplained added objects: %d" % rep["unexplained"])
        if not r["bodies"]:
            print("  OBJECT-SCOPING FAILED: %s" % (
                r["segs"][-1][2].get("why") or "no verified body"))
        for bi, (body, audit) in enumerate(r["bodies"], 1):
            matched = audit.get("acts_matched", {})
            inert = sum(1 for n in matched.values() if n == 0)
            print("  body %d [%s, seg %s, canvas %s]: %d act(s) bound "
                  "(M13: reproduced all %d episodes, re-verified direct)"
                  % (bi, body["mode"], body["seg"], body["law"],
                     len(body["acts"]), r["n_pairs"]))
            shown = [a for a in body["acts"]
                     if matched.get(a.words(), 1) > 0]
            hidden = len(body["acts"]) - len(shown)
            for a in shown[:12]:
                print("    - %s   [%d train instances]" % (
                    a.words(), a.instances))
            if len(shown) > 12:
                print("    - ... %d more fired acts" % (len(shown) - 12))
            if hidden:
                print("    (%d inert act(s): per-episode signatures absent "
                      "from the test world)" % hidden)
            for line in _fmt_scope_match(audit):
                if "INERT" in line:
                    continue
                print("    test scoping: %s" % line)
        if not r["bodies"]:
            print("  projection 1: none -- honest abstain (no grounded body)")
        else:
            for i, (g, note, label) in enumerate(r["projections"], 1):
                print("  projection %d [%s]: %s" % (i, label,
                                                    "grid %sx%s projected" % (
                                                        len(g), len(g[0]))
                                                    if g else note))
        if len(r["projections"]) < 2:
            print("  projection 2: no distinct runner-up body -- slot left "
                  "honestly empty")
        for i, (v, why, _p) in enumerate(r["slots"], 1):
            print("  slot %d VERDICT: %s -- %s" % (i, v.upper(), why))
        print("  HEADLINE: %s   (%.1fs)" % (r["headline"].upper(), r["secs"]))
    solved = sum(1 for r in results if r["headline"] == "solved")
    abst = sum(1 for r in results if r["headline"] == "abstained")
    print()
    print("COHORT SCORE: %d/%d solved, %d honest abstentions  (%s)" % (
        solved, len(results), abst,
        ", ".join("%s:%s" % (r["tid"], r["headline"]) for r in results)))
    return results


def main():
    t0 = time.time()
    print("=" * 74)
    print("MORTAR / ARC -- THE WORLD-LOOP r2: OBJECT-SCOPED ORGANS")
    print("(the r1 closure: organs sized to the change records -- per-object")
    print(" acts bound as bodies, applied where the signatures match)")
    print("=" * 74)
    print("organ = (object-signature scope, act form, measured params):")
    print("  forms   : REMOVED | PAINT | SHIFT | SHIFT_PAINT | REPLACED |")
    print("            COPIED   (color slot: to C | of <sig>; dest slot:")
    print("            by (dr,dc) | to <sig> | abs (r,c) | rel (<sig>,d))")
    print("  scopes  : cm > m > cs > s > c > s1(single-cell) > dom(dominant)")
    print("  binding : M13 -- one act, every matching instance, every")
    print("            episode; body reproduces EVERY episode exactly; the")
    print("            projection fires only through acts whose signatures")
    print("            match TEST-INPUT objects (>=1 must fire; inert acts")
    print("            reported, never hidden)")
    print("honesty  : acts from TRAIN pairs' change records only; test INPUT")
    print("            read for applicability/projection only; scorer external")
    print("            and last; projections SIMULATED; abstention first-class")
    print()
    print("baselines (recorded):")
    for k, v in BASELINES.items():
        print("  %s: %s" % (k, v))
    print("  both cohorts via the r1 loop (a430544): 0/10 + 0/10 = 0/20")

    a_ids = arc1_cohort()
    b_ids = agi2_cohort()
    print()
    print("cohorts [MEASURED, deterministic -- identical to r1]:")
    print("  ARC-1 seed-44 (wave-2 fresh sample): %s" % a_ids)
    print("  AGI-2 seed-45 (probe-2 cohort B)   : %s" % b_ids)

    a = run_cohort_r2("ARC-1 seed-44 (wave-2 fresh sample)", a_ids,
                      arc_loader.load_task)
    b = run_cohort_r2("AGI-2 seed-45 (probe-2 cohort B)", b_ids,
                      arc_worldloop.agi2_probes.load_agi2_task)

    print()
    print("=" * 74)
    print("r2 vs r1 -- the object-scoping delta")
    print("=" * 74)

    def line(tag, res):
        solved = sum(1 for r in res if r["headline"] == "solved")
        bound = sum(1 for r in res if r["bodies"])
        abst = sum(1 for r in res if r["headline"] == "abstained")
        print("  %s: r2 %d/%d | bodies bound (and test-applicable) in %d | "
              "honest abstains %d" % (tag, solved, len(res), bound, abst))
        for r in res:
            acts = sum(len(b[0]["acts"]) for b in r["bodies"])
            print("    %s: %s; acts bound %d; %s" % (
                r["tid"], r["headline"].upper(), acts,
                "test objects matched: %s" % (
                    "; ".join("%d" % n for _w, n in
                              sorted(r["bodies"][0][1]
                                     .get("acts_matched", {}).items())))
                if r["bodies"] else "object-scoping failed on the train side"))
        return solved

    sa = line("ARC-1 seed-44 (r1: 0/10)", a)
    sb = line("AGI-2 seed-45 (r1: 0/10)", b)
    print()
    print("HEADLINE: object-scoped organs %d/%d + %d/%d = %d/%d across both "
          "cohorts (r1 global organs: 0/20)" % (
              sa, len(a), sb, len(b), sa + sb, len(a) + len(b)))
    print()
    print("[law] acts derived from the train pairs only (the adapter's change")
    print("      records at per-object grain); the test INPUT was read for")
    print("      the applicability gate and the projection, never the output;")
    print("      the scorer (arc_solve.score) ran last and is the only place")
    print("      truth appears; both projections labeled SIMULATED;")
    print("      abstentions honest and named.  REGRESSION: none expected --")
    print("      r2 is new machinery; arc_worldloop.py is untouched and its")
    print("      0/20 run stays reproducible.  0 LLM calls.  %.1fs wall." % (
        time.time() - t0))
    return a, b


if __name__ == "__main__":
    main()
