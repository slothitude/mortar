"""MORTAR star world — the HIDDEN side of star grounding (12-09).

THE OWNER'S QUESTION (PREPOSITION_STARS.md): can Mortar learn what a
preposition star MEANS from the journeys that pass through it, rather than
being told its definition?

This file is the hidden world. It holds:
  - the noun inventory (30 Earth places + 30 Sky things) with raw geometry,
  - the six HIDDEN star semantics, written as GENERATION RULES ONLY,
  - the journey generator (a training corpus + a held-out corpus), each hop
    produced by a hidden rule and stamped with provenance the learner never
    sees.

THE HONESTY LAW (experiment spec, point 5): ZERO DEFINITION LEAKAGE.
  - This file is written BEFORE the learner exists.
  - The learner (star_grounding.py) receives journeys and raw geometry
    through the learner_* functions and NEVER reads the truth structures.
  - The *_truth functions exist for the SCORING sections alone; the learner
    calls them only after its learned results are fixed, and the call sites
    say so.

The six hidden semantics (drive journey GENERATION ONLY — the learner never
sees this table):
  THROUGH  connects things on a path between two endpoints: the mover enters
           the conduit at one end and leaves from the other, the journey
           continuing beyond it.
  INTO     connects a mover to a container/destination: the journey comes to
           rest inside it.
  PAST     connects a mover to a landmark it passes without entering: the
           destination sits beside the route, the journey continuing on.
  ABOUT    connects an abstract item to its subject.
  FOR      connects an item to its purpose/beneficiary.
  FROM     connects a destination to its source: the hop names the source the
           mover departs; everything the journey reaches lies downstream of
           it. (The traversal edge runs origin -> first waypoint; the SOURCE
           is the noun carried on the LEFT of the star — the learner has to
           discover that side for itself.)

Run: python star_world.py   (world inventory + hidden definitions + sample
                             journeys with provenance; no learner output)
"""
import random

SEED_TRAIN = 7
SEED_HOLD = 99
N_TRAIN = 400
N_HOLD = 120

# ---------------------------------------------------------------------------
# The nouns. Earth nouns carry raw geometry (position, extent radius, and for
# conduits a segment with a traversal width). Sky nouns carry no geometry —
# the abstract axis is a noun-level fact (AIR's domain split), not a star
# fact. The "kind" field below is TRUTH (it drives generation); the learner
# receives only domain + raw geometry, never kind.
# ---------------------------------------------------------------------------
EARTH = {
    # containers — regions with room inside them (a journey can come to rest here)
    "reservoir": {"kind": "container", "pos": (10.0, 50.0), "r": 7.0},
    "tank":      {"kind": "container", "pos": (88.0, 52.0), "r": 6.0},
    "house":     {"kind": "container", "pos": (62.0, 18.0), "r": 6.5},
    "kitchen":   {"kind": "container", "pos": (60.0, 16.0), "r": 3.0},
    "cellar":    {"kind": "container", "pos": (58.0, 23.0), "r": 2.8},
    "attic":     {"kind": "container", "pos": (66.0, 22.0), "r": 2.6},
    "shed":      {"kind": "container", "pos": (44.0, 10.0), "r": 3.5},
    "barn":      {"kind": "container", "pos": (80.0, 34.0), "r": 5.0},
    "courtyard": {"kind": "container", "pos": (52.0, 34.0), "r": 4.5},
    "cave":      {"kind": "container", "pos": (16.0, 86.0), "r": 5.5},
    "well":      {"kind": "container", "pos": (32.0, 40.0), "r": 2.2},
    "boat":      {"kind": "container", "pos": (20.0, 68.0), "r": 2.8},
    # conduits — stretches the route travels ALONG (enter one end, leave the other)
    "pipe":      {"kind": "conduit", "pos": (48.0, 50.5), "r": 1.0,
                  "seg": ((12.0, 50.0), (84.0, 51.0)), "w": 1.0},
    "filter":    {"kind": "conduit", "pos": (34.0, 50.6), "r": 1.2,
                  "seg": ((30.0, 50.5), (38.0, 50.8)), "w": 1.2},
    "road":      {"kind": "conduit", "pos": (49.0, 36.0), "r": 2.0,
                  "seg": ((8.0, 28.0), (90.0, 44.0)), "w": 2.0},
    "path":      {"kind": "conduit", "pos": (51.0, 21.0), "r": 1.2,
                  "seg": ((44.0, 12.0), (58.0, 30.0)), "w": 1.2},
    "tunnel":    {"kind": "conduit", "pos": (34.0, 82.0), "r": 1.8,
                  "seg": ((20.0, 88.0), (48.0, 76.0)), "w": 1.8},
    "river":     {"kind": "conduit", "pos": (33.0, 70.0), "r": 3.0,
                  "seg": ((14.0, 66.0), (52.0, 74.0)), "w": 3.0},
    "bridge":    {"kind": "conduit", "pos": (31.0, 69.0), "r": 1.5,
                  "seg": ((28.0, 62.0), (34.0, 76.0)), "w": 1.5},
    "channel":   {"kind": "conduit", "pos": (67.0, 65.0), "r": 2.0,
                  "seg": ((54.0, 72.0), (80.0, 58.0)), "w": 2.0},
    "stairwell": {"kind": "conduit", "pos": (58.0, 22.0), "r": 1.2,
                  "seg": ((57.0, 18.0), (59.0, 26.0)), "w": 1.2},
    # landmarks — things beside the route (passed without entering)
    "pump":      {"kind": "landmark", "pos": (13.0, 48.5), "r": 1.5},
    "valve":     {"kind": "landmark", "pos": (48.0, 50.7), "r": 1.5},
    "dam":       {"kind": "landmark", "pos": (34.0, 70.0), "r": 1.8},
    "gate":      {"kind": "landmark", "pos": (50.0, 22.0), "r": 1.4},
    "jetty":     {"kind": "landmark", "pos": (24.0, 64.0), "r": 1.4},
    "chimney":   {"kind": "landmark", "pos": (65.0, 13.0), "r": 1.3},
    "fence":     {"kind": "landmark", "pos": (56.0, 8.0), "r": 1.2},
    "ladder":    {"kind": "landmark", "pos": (61.0, 21.0), "r": 1.0},
    "dock":      {"kind": "landmark", "pos": (76.0, 56.0), "r": 1.4},
}

SKY = {
    # movers — the abstract items that travel (observations, claims, ...)
    "observation": {"kind": "mover"},
    "claim":       {"kind": "mover"},
    "fact":        {"kind": "mover"},
    "model":       {"kind": "mover"},
    "conclusion":  {"kind": "mover"},
    "exception":   {"kind": "mover"},
    # abstract containers — wholes an item can come to rest inside
    "evidence":    {"kind": "absc"},
    "memory":      {"kind": "absc"},
    "story":       {"kind": "absc"},
    "contract":    {"kind": "absc"},
    "law":         {"kind": "absc"},
    "argument":    {"kind": "absc"},
    # subjects — what items are ABOUT
    "theory":      {"kind": "subject"},
    "cause":       {"kind": "subject"},
    "idea":        {"kind": "subject"},
    "mystery":     {"kind": "subject"},
    "dream":       {"kind": "subject"},
    "pattern":     {"kind": "subject"},
    "anomaly":     {"kind": "subject"},
    "belief":      {"kind": "subject"},
    "doubt":       {"kind": "subject"},
    "question":    {"kind": "subject"},
    # purposes — what items are FOR
    "hypothesis":  {"kind": "purpose"},
    "proof":       {"kind": "purpose"},
    "method":      {"kind": "purpose"},
    "answer":      {"kind": "purpose"},
    "reason":      {"kind": "purpose"},
    "prediction":  {"kind": "purpose"},
    "promise":     {"kind": "purpose"},
    "rule":        {"kind": "purpose"},
}

EARTH_CONTAINERS = [n for n, g in EARTH.items() if g["kind"] == "container"]
EARTH_SOURCES = ["memory", "model", "story", "argument"]  # Sky derivation sources

# ---------------------------------------------------------------------------
# THE HIDDEN SEMANTICS — generation rules and the owner's definitions.
# Truth. The learner never reads this table; scoring reads it only at the end.
# ---------------------------------------------------------------------------
TRUTH_STARS = {
    "THROUGH": {
        "family": "path",
        "definition": "connects things on a path between two endpoints - the "
                      "mover enters the conduit at one end and leaves from the "
                      "other, the journey continuing beyond it",
        "rule": "conduit_traversed",
    },
    "INTO": {
        "family": "path",
        "definition": "connects a mover to a container/destination - the "
                      "journey comes to rest inside it",
        "rule": "destination_reached",
    },
    "PAST": {
        "family": "path",
        "definition": "connects a mover to a landmark it passes without "
                      "entering - the destination sits beside the route and "
                      "the journey continues on",
        "rule": "landmark_passed",
    },
    "ABOUT": {
        "family": "discourse",
        "definition": "connects an abstract item to its subject",
        "rule": "about_a_subject",
    },
    "FOR": {
        "family": "discourse",
        "definition": "connects an item to its purpose/beneficiary",
        "rule": "for_a_purpose",
    },
    "FROM": {
        "family": "origin",
        "definition": "connects a destination to its source - the hop names "
                      "the source the mover departs",
        "rule": "departed_source",
    },
}
STAR_FAMILIES = {s: v["family"] for s, v in TRUTH_STARS.items()}

# journeys the world's inhabitants walk often (reversal-planting pairs)
POPULAR_PAIRS = [
    ("reservoir", "tank"), ("tank", "reservoir"),
    ("reservoir", "house"), ("house", "reservoir"),
    ("reservoir", "cave"), ("cave", "reservoir"),
    ("tank", "barn"), ("barn", "tank"),
    ("house", "shed"), ("shed", "house"),
    ("boat", "cave"), ("cave", "boat"),
    ("house", "courtyard"), ("courtyard", "kitchen"),
    ("kitchen", "cellar"), ("cellar", "kitchen"),
    ("house", "well"), ("well", "house"),
    ("tank", "courtyard"), ("courtyard", "house"),
    ("boat", "house"), ("house", "boat"),
    ("tank", "shed"), ("shed", "tank"),
    ("cave", "tank"), ("tank", "cave"),
    ("house", "cave"), ("cave", "house"),
    ("tank", "kitchen"), ("kitchen", "tank"),
    ("courtyard", "cellar"), ("cellar", "courtyard"),
    ("reservoir", "barn"), ("barn", "reservoir"),
]

# ---------------------------------------------------------------------------
# geometry helpers (world-internal)
# ---------------------------------------------------------------------------
def _dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _pt_seg_dist(p, seg):
    (a, b) = seg
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay
    if L2 == 0:
        return _dist(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return _dist(p, (a[0] + t * ax, a[1] + t * ay))


def _seg_seg_dist(s1, s2):
    return min(_pt_seg_dist(s1[0], s2), _pt_seg_dist(s1[1], s2),
               _pt_seg_dist(s2[0], s1), _pt_seg_dist(s2[1], s1))


def _seg_len(seg):
    return _dist(seg[0], seg[1])


def _corridor_candidates(o, d):
    """Conduits roughly on/along the o->d corridor and landmarks beside it."""
    p0, p1 = EARTH[o]["pos"], EARTH[d]["pos"]
    conduits, landmarks = [], []
    for name, g in EARTH.items():
        if name in (o, d):
            continue
        if g["kind"] == "conduit":
            dd = _seg_seg_dist(g["seg"], (p0, p1))
            if dd <= 8.5 and _seg_len(g["seg"]) >= 3.0:
                conduits.append((round(dd, 2), name))
        elif g["kind"] == "landmark":
            dd = _pt_seg_dist(g["pos"], (p0, p1))
            if dd <= 6.5:
                landmarks.append((round(dd, 2), name))
    conduits.sort()
    landmarks.sort()
    return conduits, landmarks


def _waypoint_t(g, corridor):
    """Projection (0..1) of where the route meets a noun onto the corridor.
    Conduits are met where their segment comes closest to the corridor (the
    traversal point), landmarks at their position."""
    p0, p1 = corridor
    vx, vy = p1[0] - p0[0], p1[1] - p0[1]
    td2 = vx * vx + vy * vy
    if td2 == 0:
        return 0.0
    pts = [g["pos"]]
    if g.get("seg"):
        a, b = g["seg"]
        pts = [(a[0] + (b[0] - a[0]) * i / 24.0,
                a[1] + (b[1] - a[1]) * i / 24.0) for i in range(25)]
    best, bt = None, None
    for pt in pts:
        dd = _pt_seg_dist(pt, corridor)
        t = ((pt[0] - p0[0]) * vx + (pt[1] - p0[1]) * vy) / td2
        if best is None or dd < best:
            best, bt = dd, t
    return bt


def _inside(pt, g):
    """Is a point inside a noun's extent? (world-internal; the learner has
    its own copy of this idea built from raw geometry alone)"""
    if "seg" in g and g["seg"]:
        return _pt_seg_dist(pt, g["seg"]) <= g["w"] + 0.8
    return _dist(pt, g["pos"]) <= g["r"]


# ---------------------------------------------------------------------------
# the journey generator — the ONLY place the hidden semantics act
# ---------------------------------------------------------------------------
def _earth_journey(rng, jid, pair=None, depth=0):
    """One Earth journey (plus, sometimes, the same route walked back the
    other way — the learner must DETECT that symmetry from statistics; it is
    never told the world contains return trips)."""
    for _ in range(80):
        if pair is not None:
            o, d = pair
        elif rng.random() < 0.6:
            o, d = rng.choice(POPULAR_PAIRS)
        else:
            o, d = rng.sample(EARTH_CONTAINERS, 2)
        if o == d:
            continue
        conduits, landmarks = _corridor_candidates(o, d)
        if not conduits and not landmarks:
            continue
        p0, p1 = EARTH[o]["pos"], EARTH[d]["pos"]
        corridor = (p0, p1)
        td = _dist(p0, p1)
        wps = []
        take_c = rng.randint(1, min(3, len(conduits)))
        take_l = rng.randint(0, min(2, len(landmarks)))
        if rng.random() < 0.35 and landmarks:
            take_l = max(take_l, 1)
        for _, name in rng.sample(conduits, take_c):
            t = _waypoint_t(EARTH[name], corridor)
            if 0.03 < t < 0.97:
                wps.append((t * td, name))
        for _, name in rng.sample(landmarks, take_l):
            t = _waypoint_t(EARTH[name], corridor)
            if 0.03 < t < 0.97:
                wps.append((t * td, name))
        if not wps:
            continue
        wps.sort(key=lambda x: (x[0], x[1]))
        mids = [w for _, w in wps]
        from_marked = rng.random() < 0.75
        nouns = ([o] if from_marked else []) + mids + [d]
        hops, roles = [], []
        for i in range(len(nouns) - 1):
            a, b = nouns[i], nouns[i + 1]
            if i == 0 and from_marked:
                hops.append((a, "FROM", b))
                roles.append("departed_source")
            elif i == len(nouns) - 2:
                hops.append((a, "INTO", b))
                roles.append("destination_reached")
            elif EARTH[b]["kind"] == "conduit":
                hops.append((a, "THROUGH", b))
                roles.append("conduit_traversed")
            else:
                hops.append((a, "PAST", b))
                roles.append("landmark_passed")
        if len(hops) < 2:
            continue
        out = {"id": jid, "domain": "earth", "hops": hops, "roles": roles,
               "origin": o, "terminal": d}
        if depth == 0 and rng.random() < 0.35:
            back = _earth_journey(rng, jid + "R", pair=(d, o), depth=1)
            if back:
                return [out] + back
        return [out]
    return []


_SKY_TEMPLATES = [
    # (weight, shape) shape = list of step kinds; F=FROM, I=INTO, Fp=FOR, Ab=ABOUT
    (0.30, ["F", "I", "Fp", "Ab"]),
    (0.20, ["I", "Fp", "Ab"]),
    (0.15, ["F", "Fp", "Ab"]),
    (0.15, ["Ab"]),
    (0.10, ["Fp"]),
    (0.10, ["F", "I"]),
]


def _sky_journey(rng, jid):
    movers = [n for n, g in SKY.items() if g["kind"] == "mover"]
    absc = [n for n, g in SKY.items() if g["kind"] == "absc"]
    subjects = [n for n, g in SKY.items() if g["kind"] == "subject"]
    purposes = [n for n, g in SKY.items() if g["kind"] == "purpose"]
    r = rng.random()
    acc = 0.0
    shape = _SKY_TEMPLATES[-1][1]
    for w, sh in _SKY_TEMPLATES:
        acc += w
        if r <= acc:
            shape = sh
            break
    # assign nouns along the chain: source -> mover -> container -> purpose -> subject
    src = rng.choice(EARTH_SOURCES) if rng.random() < 0.5 else rng.choice(movers)
    m = rng.choice([x for x in movers if x != src] or movers)
    c = rng.choice(absc)
    p = rng.choice(purposes)
    t = rng.choice(subjects)
    fill = {"F": (src, m), "I": (m, c), "Fp": (m, p), "Ab": (m, t)}
    hops, roles, nouns = [], [], []
    prev = None
    for step in shape:
        a, b = fill[step]
        if prev is not None and a != prev:
            # chain continuity: re-anchor the mover at the previous target
            a = prev
        star = {"F": "FROM", "I": "INTO", "Fp": "FOR", "Ab": "ABOUT"}[step]
        hops.append((a, star, b))
        roles.append(TRUTH_STARS[star]["rule"])
        if not nouns:
            nouns.append(a)
        nouns.append(b)
        prev = b
    from_marked = "F" in shape
    if not from_marked:
        nouns = nouns  # journey starts at the mover itself
    out = {"id": jid, "domain": "sky", "hops": hops, "roles": roles,
           "origin": nouns[0], "terminal": nouns[-1]}
    return out


def generate_journeys(n, seed, jid_prefix="j"):
    """The corpus. Provenance ('roles') is stamped here and STRIPPED before
    anything reaches the learner."""
    rng = random.Random(seed)
    journeys = []
    i = 0
    while len(journeys) < n:
        if rng.random() < 0.6:
            for j in _earth_journey(rng, "%s%d" % (jid_prefix, i)):
                if len(journeys) < n:
                    journeys.append(j)
        else:
            journeys.append(_sky_journey(rng, "%s%d" % (jid_prefix, i)))
        i += 1
    return journeys[:n]


# ---------------------------------------------------------------------------
# LEARNER-FACING API — journeys and raw geometry. Nothing else crosses.
# ---------------------------------------------------------------------------
def learner_journeys(n=N_TRAIN, seed=SEED_TRAIN):
    return [{"id": j["id"], "hops": list(j["hops"])}
            for j in generate_journeys(n, seed)]


def learner_geometry():
    """Raw geometry per noun: domain, position (None = abstract), extent
    radius, traversal segment. NO kind, NO role, NO star information."""
    out = {}
    for n, g in EARTH.items():
        out[n] = {"domain": "earth", "pos": g["pos"], "r": g["r"],
                  "seg": g.get("seg"), "w": g.get("w", 0.0)}
    for n, g in SKY.items():
        out[n] = {"domain": "sky", "pos": None, "r": 0.0, "seg": None, "w": 0.0}
    return out


def heldout_journeys(n=N_HOLD, seed=SEED_HOLD):
    return learner_journeys(n, seed)


# ---------------------------------------------------------------------------
# SCORING-FACING API — truth, revealed ONLY after the learner's results are
# fixed. Every call site in star_grounding.py must sit below its SCORING mark.
# ---------------------------------------------------------------------------
def heldout_truth(n=N_HOLD, seed=SEED_HOLD):
    """Held-out hop labels (star names) - SCORING ONLY."""
    return {j["id"]: [h[1] for h in j["hops"]]
            for j in generate_journeys(n, seed)}


def true_families():
    return dict(STAR_FAMILIES)


def true_roles():
    return {s: s for s in TRUTH_STARS}


def hidden_definitions():
    return {s: v["definition"] for s, v in TRUTH_STARS.items()}


def world_meta():
    j = generate_journeys(N_TRAIN, SEED_TRAIN)
    hops = [h for x in j for h in x["hops"]]
    by_star = {}
    for _, s, _ in hops:
        by_star[s] = by_star.get(s, 0) + 1
    n_earth = sum(1 for x in j if x["domain"] == "earth")
    return {"journeys": len(j), "earth": n_earth, "sky": len(j) - n_earth,
            "hops": len(hops), "by_star": by_star}


# ---------------------------------------------------------------------------
def main():
    print("=== MORTAR STAR WORLD - the hidden side (evaluator only) ===")
    print("the owner's question: can a star's meaning be learned from the")
    print("journeys that pass through it, rather than from its definition?")
    print("nouns: %d Earth places, %d Sky things | hidden stars: %s"
          % (len(EARTH), len(SKY), ", ".join(sorted(TRUTH_STARS))))
    print("\n--- the hidden definitions (GENERATION TRUTH - the learner never reads these) ---")
    for s, v in TRUTH_STARS.items():
        print("  %-8s [%s] %s" % (s, v["family"], v["definition"]))
    meta = world_meta()
    print("\n--- corpus (train seed %d) ---" % SEED_TRAIN)
    print("  %d journeys (%d Earth / %d Sky), %d hops: %s"
          % (meta["journeys"], meta["earth"], meta["sky"], meta["hops"],
             ", ".join("%s %d" % kv for kv in sorted(meta["by_star"].items()))))
    print("\n--- sample journeys, with the provenance the learner NEVER sees ---")
    for j in generate_journeys(N_TRAIN, SEED_TRAIN)[:4]:
        chain = j["hops"][0][0]
        for a, s, b in j["hops"]:
            chain += " -%s-> %s" % (s, b)
        print("  [%s] %s" % (j["id"], chain))
        for (a, s, b), role in zip(j["hops"], j["roles"]):
            print("      hop (%s %s %s) <- %s" % (a, s, b, role))
    print("\nlearner interface: learner_journeys() + learner_geometry() only;")
    print("truth functions are for scoring sections alone (audited in star_grounding.py).")


if __name__ == "__main__":
    main()
