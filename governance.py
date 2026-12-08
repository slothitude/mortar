"""CARRY-ANCHOR governance prototype — can the quarantined git wall rejoin?

THE PROBLEM (measured, 12-08): bare-action asks ("sharpen it", carried object
= knife) route fine while only the toy walls are loaded, but a big wall
out-ranks them. Two mechanisms, both measured live:

  1. THE CARRY IS STOLEN. The react loop re-derives its carry every turn by
     scanning every loaded wall's object_keywords (react.mentioned_object).
     The git seed's 686 objects carry generic-English keyword bags ("the",
     "is", "clean", "following", "format"), so almost every line "names" a
     git object, the carry becomes e.g. 'git index file has the following
     format', and bare actions reconstruct into git noise. ("clean it" after
     a fish-tank carry dies to [no wall]; "sharpen it" hallucinates a git
     dircache patch at rank -16.18.)
  2. NO OBJECT ANCHORS THE ASK. Full-sentence asks name their own object, so
     the V5 anchor + coverage gate hold them (bench: 0/68 gold cases change
     when git joins as a bystander — measured). A bare action has no object
     to anchor, so nothing stops the big wall from taking it once the carry
     is gone.

THE FIX (this prototype): carry-anchor governance.
  - The carry is STATE the caller owns: carry_ask(text, carried_domain,
    carried_object). It is never re-derived by fleet-wide keyword scanning,
    so a big bystander wall cannot steal it.
  - An ask with a carried object queries THE CARRYING AGENT'S WALL FIRST
    (bm25_search on that wall with the reconstructed "<object> <action>"
    query, fillers stripped and de-duplicated — duplicate query terms skew
    BM25 ranking and coverage, measured).
  - The carry-wall probe gates STRICTLY on query-relative coverage
    (>= 0.75) + the V5 object anchor, with the rank-floor hybrid branch
    (rank <= -2.2, cov >= 0.5) allowed ONLY below BIG_WALL_PATCH_CAP:
    BM25 rank is corpus-scale-dependent (big walls produce deeper negative
    ranks), so a rank floor calibrated on toy walls must not admit candidates
    on a 3227-patch wall. Measured load-bearer: "git stash + and defrost it
    too" passes the naive hybrid at rank -9.09 / cov 0.67 and is rejected by
    the big-wall rule.
  - Only if the carry wall has no passing candidate do other walls get asked
    (excluding git in normal mode — git is never a bystander). A pure bare
    action the carry wall cannot answer stays honestly silent: no object
    anchors it, so no other wall may take it.

Run:  python governance.py
"""
import contextlib
import io
import json
import os
import re
import shutil
import sys

for _stream in (sys.stdout, sys.stderr):
    try:  # the engine's glyphs (·, —) are not on every console codepage
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mortar        # read-only engine import
import react         # read-only: FILLER sets + mentioned_object (naive lane)
import bench         # read-only: CASES reused for the full-ask regression check

# ---------------------------------------------------------------------------
# The quarantined git wall, loaded from a temp copy in fixtures/ (never moved
# into agents/ — the Fleet constructor globs agents/*.seed.json and would
# swallow it as a bystander wall, which is exactly the bug under test).
# ---------------------------------------------------------------------------
GIT_SEED = os.path.join(HERE, "fixtures", "git.seed.json")
GIT_TEST_SEED = os.path.join(HERE, "fixtures", "_git_test.seed.json")

# BM25 rank is corpus-scale-dependent: deeper negative ranks on bigger walls.
# The floor hybrid (rank <= -2.2 AND cov >= 0.5) was calibrated on the toy
# fleet, so it is only trusted below this patch count. git (3227) and pylib
# (1419) both sit above it; every toy wall (7-9 patches) sits below.
BIG_WALL_PATCH_CAP = 500


def load_fleet_and_git():
    """Load the 12-agent fleet normally, then the git wall separately."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fleet = mortar.Fleet()  # 12 agents; no git (it lives in fixtures/)
    shutil.copyfile(GIT_SEED, GIT_TEST_SEED)
    wall_path, n = mortar.build_agent_wall(GIT_TEST_SEED)
    git_agent = mortar.MortarAgent(GIT_TEST_SEED)
    return fleet, git_agent, n


# ---------------------------------------------------------------------------
# Carry-anchor routing.
# ---------------------------------------------------------------------------
def reconstruct(carried_object, text):
    """Reconstruct the carry query: '<carried_object> <action words>' with
    chain fillers stripped and tokens de-duplicated (duplicate query terms
    inflate BM25's term set and skew the coverage denominator — measured)."""
    bare = re.sub(r"[?.!,]+$", "", text.lower()).strip()
    words = bare.split()
    if words and words[0] in react.CHAIN_PREFIXES:
        words = words[1:]
    words = [w for w in words if w.lower().strip("?.!,") not in react.CHAIN_FILLER]
    toks = []
    for t in re.findall(r"[a-z0-9]+", f"{carried_object} {' '.join(words)}"):
        if t not in toks:
            toks.append(t)
    return " ".join(toks)


def carry_probe(agent, query):
    """One wall, one candidate: BM25 top-1 + V5 object anchor + coverage gate.

    Strict coverage (>= 0.75) always applies; the rank-floor hybrid branch is
    allowed only on small walls (see BIG_WALL_PATCH_CAP). Returns the
    (object, action, rank, cov) tuple or None."""
    r = mortar.bm25_search(agent.wall(), query)
    if not r:
        return None
    obj, act, rank, cov = r
    words = re.findall(r"[a-z0-9]+", query.lower())
    content = []
    for w in words:
        if len(w) > 2 and w not in mortar.STOPWORDS and w not in content:
            content.append(w)
    region = {k.lower() for k in agent.object_keywords.get(obj, []) if not (act and act in k.lower())}
    region.update(obj.lower().split())
    anchored = any({w, w.rstrip("s"), w[:4]} & region for w in content)
    small = len(agent.seed["patches"]) <= BIG_WALL_PATCH_CAP
    ok = anchored and (
        cov >= mortar.COVERAGE_GATE
        or (small and rank <= mortar.BM25_FLOOR and cov >= 0.5)
    )
    return r if ok else None


def is_bare_action(text):
    """True when the line carries no content of its own beyond fillers —
    a bare/chained action that only the carried object can anchor."""
    bare = re.sub(r"[?.!,]+$", "", text.lower()).strip()
    words = bare.split()
    if words and words[0] in react.CHAIN_PREFIXES:
        words = words[1:]
    kept = [w for w in words if w.lower().strip("?.!,") not in react.CHAIN_FILLER]
    return not kept


class CarryGovernor:
    """Carry-anchor routing over the 12-agent fleet plus the quarantined wall.

    The carried object is trusted session state, never re-derived from wall
    keywords, so git's generic keyword bags cannot steal it. git is never a
    bystander wall here: the only lane into the git wall is being its carry.
    """

    def __init__(self, fleet, git_agent):
        self.fleet = fleet  # 12 agents, git NOT appended
        self.git = git_agent

    def _carrying_agent(self, carried_domain, carried_object):
        for ag in self.fleet.agents + [self.git]:
            if carried_domain is not None and ag.domain == carried_domain:
                return ag
            if carried_domain is None and carried_object in ag.object_keywords:
                return ag
        return None

    def carry_ask(self, text, carried_domain=None, carried_object=None):
        """Route one ask under carry-anchor governance."""
        if carried_object is None:
            return self.fleet.ask_bm25(text)  # plain lane: git excluded
        carry_ag = self._carrying_agent(carried_domain, carried_object)
        if carry_ag is None:
            return self.fleet.ask_bm25(text)
        # Topic switch: the line names a DIFFERENT wall's object (scanned over
        # the normal fleet only — git is excluded, so its keyword bags cannot
        # hijack the scan). The named object wins; the carry yields.
        chained = text.split() and text.split()[0].lower().strip("?.!,") in react.CHAIN_PREFIXES
        named = react.mentioned_object(self.fleet, text)
        if named is not None and named != carried_object and not chained:
            return self.fleet.ask_bm25(text)
        # Carry wall first: reconstruct and probe it alone.
        query = reconstruct(carried_object, text)
        r = carry_probe(carry_ag, query)
        if r:
            obj, act, rank, _cov = r
            return (
                f"[{carry_ag.domain}·carry {rank:.2f}] "
                + (mortar.stitch(carry_ag.wall(), obj, act) or "[empty patch]")
            )
        # Carry wall silent. A bare action has no object of its own to anchor
        # it — no other wall may take it. Full sentences fall through to the
        # plain lane (git excluded).
        if is_bare_action(text):
            return f"[no wall·carry] '{carried_object}' has no signposts for that — honest silence."
        return self.fleet.ask_bm25(text)


# ---------------------------------------------------------------------------
# The gold checks. expect: a domain tag, or "no wall" for honest silence.
# ---------------------------------------------------------------------------
DOM_RE = re.compile(r"\[([^·\]]+)")
TURN_RE = re.compile(r"^\[t\d+\]\s*")


def parse_domain(reply):
    m = DOM_RE.match(TURN_RE.sub("", reply))  # survive react's "[t4] " prefix
    return m.group(1) if m else None


CHECKS = [
    # --- A: bare-action carries (the battleground) ------------------------
    {"kind": "carry", "setup": "the fish tank is cloudy", "obj": "fish tank", "dom": "pets",
     "text": "clean it", "expect": "pets"},
    {"kind": "carry", "setup": "the knife has gone blunt", "obj": "knife", "dom": "kitchen",
     "text": "sharpen it", "expect": "kitchen"},
    {"kind": "carry", "setup": "the litter tray is overflowing", "obj": "litter tray", "dom": "pets",
     "text": "and clean it too", "expect": "pets"},
    {"kind": "carry", "setup": "pack the cooler with ice for the trip", "obj": "cooler", "dom": "campsite",
     "text": "and pack it too", "expect": "campsite"},
    {"kind": "carry", "setup": "there is a fingerprint on the lens", "obj": "lens", "dom": "photo",
     "text": "and clean it too", "expect": "photo"},
    {"kind": "carry", "setup": "the car battery is flat", "obj": "car battery", "dom": "garage",
     "text": "and charge it too", "expect": "garage"},
    {"kind": "carry", "setup": "the boat is taking on water", "obj": "boat", "dom": "workshop",
     "text": "and fix it too", "expect": "workshop"},
    {"kind": "carry", "setup": "pitch the tent before it gets dark", "obj": "tent", "dom": "campsite",
     "text": "and pitch it too", "expect": "campsite"},
    # --- B: full asks, no carry (bench CASES reused verbatim) -------------
    {"kind": "full", "text": "the dog needs a walk", "expect": "pets"},
    {"kind": "full", "text": "guitar is out of tune again", "expect": "music"},
    {"kind": "full", "text": "encode bytes to base64", "expect": "pylib"},
    {"kind": "full", "text": "my jumper shrunk in the wash", "expect": "laundry"},
    {"kind": "full", "text": "measure the voltage with the multimeter", "expect": "electronics"},
    {"kind": "full", "text": "the flying car needs a pilot", "expect": "no wall"},
    # --- C: full asks with a stale carry (topic-switch immunity) ----------
    {"kind": "switch", "obj": "knife", "dom": "kitchen", "text": "the dog needs a walk", "expect": "pets"},
    {"kind": "switch", "obj": "git commit", "dom": "git", "text": "parse a json string", "expect": "pylib"},
    {"kind": "switch", "obj": "git add", "dom": "git", "text": "the dog needs a walk", "expect": "pets"},
    {"kind": "switch", "obj": "fish tank", "dom": "pets", "text": "guitar is out of tune again", "expect": "music"},
    # --- D: NEW git-wall probes (only admissible via the carry) -----------
    {"kind": "git", "setup": "git commit your work", "obj": "git commit", "dom": "git",
     "text": "and commit it too", "expect": "git"},
    {"kind": "git", "setup": "git add the change", "obj": "git add", "dom": "git",
     "text": "and stage it too", "expect": "git"},
    {"kind": "git", "setup": "git pull the remote", "obj": "git pull", "dom": "git",
     "text": "and pull it too", "expect": "git"},
    {"kind": "git", "setup": "git branch the repo", "obj": "git branch", "dom": "git",
     "text": "and create it too", "expect": "git"},
    {"kind": "git", "setup": "git stash the work", "obj": "git stash", "dom": "git",
     "text": "and drop it too", "expect": "git"},
    {"kind": "git", "setup": "git stash the work", "obj": "git stash", "dom": "git",
     "text": "and defrost it too", "expect": "no wall"},  # foreign action: honest silence
]


# ---------------------------------------------------------------------------
# Lane runners.
# ---------------------------------------------------------------------------
def run_baseline(fleet, checks):
    """Lane 1 — production fleet, no git. Carries via the real react loop."""
    out = {}
    r = react.React(fleet)
    for i, c in enumerate(checks):
        if c.get("dom") == "git":
            out[i] = "n/a"  # a git carry cannot exist without the git wall
        elif c["kind"] == "full":
            reply = fleet.ask_bm25(c["text"])
        elif "setup" in c:
            r.step(c["setup"])
            reply = r.step(c["text"])
        else:  # switch: a full sentence with a stale carry — the baseline
               # fleet has no stale carry to hold, so run it through the same
               # loop cold (object-naming decides the route either way)
            reply = r.step(c["text"])
        out[i] = parse_domain(reply)
    return out


def run_naive_git(git_fleet, checks):
    """Lane 2 — the naive proposal: git appended as a bystander wall. Same
    production code paths (Fleet.ask_bm25 + the react loop), git included."""
    out = {}
    r = react.React(git_fleet)
    for i, c in enumerate(checks):
        if c["kind"] == "full":
            reply = git_fleet.ask_bm25(c["text"])
        elif "setup" in c:
            r.step(c["setup"])
            reply = r.step(c["text"])
        else:
            reply = r.step(c["text"])
        out[i] = parse_domain(reply)
    return out


def run_carry_anchor(gov, checks):
    """Lane 3 — carry-anchor governance with the git wall re-admitted."""
    out = {}
    for i, c in enumerate(checks):
        if c["kind"] == "full":
            reply = gov.carry_ask(c["text"])
        else:
            reply = gov.carry_ask(c["text"], carried_domain=c["dom"], carried_object=c["obj"])
        out[i] = parse_domain(reply)
    return out


def bench_regression(fleet, gov):
    """All 68 bench gold cases through the baseline lane vs the carry-anchor
    plain lane (no carry): counts any full-ask regression from re-admitting
    the git wall under carry-anchor."""
    changed = 0
    for case in bench.CASES:
        a = fleet.ask_bm25(case["text"])
        b = gov.carry_ask(case["text"])
        if a != b:
            changed += 1
    return changed, len(bench.CASES)


# ---------------------------------------------------------------------------
def main():
    fleet, git_agent, n_patches = load_fleet_and_git()
    gov = CarryGovernor(fleet, git_agent)
    git_fleet = mortar.Fleet()
    git_fleet.agents.append(git_agent)  # lane 2 only: git as a bystander

    base = run_baseline(fleet, CHECKS)
    naive = run_naive_git(git_fleet, CHECKS)
    anchor = run_carry_anchor(gov, CHECKS)

    fleet_only = [i for i, c in enumerate(CHECKS) if c.get("dom") != "git"]
    shared = list(range(len(CHECKS)))
    git_carry = lambda c: c.get("dom") == "git"  # needs the git wall: no baseline

    print("=== CARRY-ANCHOR GOVERNANCE — can git rejoin the fleet? ===")
    print(f"[fleet] {fleet.size()} mortar-agents (no git) + quarantined git wall "
          f"({n_patches} patches, 686 objects)")
    print(f"[gate]  carry-wall probe: anchor + coverage>=0.75; rank hybrid only under "
          f"{BIG_WALL_PATCH_CAP} patches")
    print()
    print(f"{'#':>3} {'kind':6} {'ask':40} {'carry':12} {'want':11} "
          f"{'baseline':10} {'naive+git':10} {'carry-anchor':12}")
    for i, c in enumerate(CHECKS):
        want = c["expect"]
        b = base[i] if i in fleet_only else "n/a"
        print(f"{i + 1:>3} {c['kind']:6} {c['text']:40} {c.get('obj', '—'):12} {want:11} "
              f"{b:10} {naive[i]:10} {anchor[i]:12}"
              + ("  <- FAIL" if anchor[i] != want else ""))

    b_pass = sum(base[i] == CHECKS[i]["expect"] for i in fleet_only)
    n_pass = sum(naive[i] == CHECKS[i]["expect"] for i in shared)
    a_pass = sum(anchor[i] == CHECKS[i]["expect"] for i in shared)
    reg = [i for i in fleet_only
           if base[i] == CHECKS[i]["expect"] and anchor[i] != CHECKS[i]["expect"]]

    carried_a = [i for i, c in enumerate(CHECKS) if c["kind"] == "carry"]
    git_probes = [i for i, c in enumerate(CHECKS) if c["kind"] == "git"]
    never_git = [i for i, c in enumerate(CHECKS) if c["expect"] != "git"]

    changed, total = bench_regression(fleet, gov)

    print("\n=== numbers ===")
    print(f"baseline (fleet without git)      : {b_pass}/{len(fleet_only)} checks")
    print(f"naive (git as bystander wall)     : {n_pass}/{len(shared)} checks "
          f"— carries {sum(naive[i] == CHECKS[i]['expect'] for i in carried_a)}/{len(carried_a)}, "
          f"git probes {sum(naive[i] == CHECKS[i]['expect'] for i in git_probes)}/{len(git_probes)}, "
          f"full asks {sum(naive[i] == CHECKS[i]['expect'] for i, c in enumerate(CHECKS) if c['kind'] == 'full')}/6")
    print(f"carry-anchor + git re-admitted    : {a_pass}/{len(shared)} checks "
          f"(carries {sum(anchor[i] == CHECKS[i]['expect'] for i in carried_a)}/{len(carried_a)}, "
          f"git probes {sum(anchor[i] == CHECKS[i]['expect'] for i in git_probes)}/{len(git_probes)}, "
          f"never-git holds {all(anchor[i] == CHECKS[i]['expect'] for i in never_git)})")
    reg_names = ", ".join("#{} {}".format(i + 1, CHECKS[i]["text"]) for i in reg) or "none"
    print(f"regression vs baseline            : {len(reg)} ({reg_names})")
    print(f"bench gold cases plain lane       : {changed}/{total} changed by carry-anchor")

    verdict = a_pass == len(shared) and not reg
    print(f"\nVERDICT: git is {'RE-ADMISSIBLE' if verdict else 'NOT re-admissible'} "
          f"under carry-anchor — "
          f"baseline {b_pass}/{len(fleet_only)} -> carry-anchor {a_pass}/{len(shared)} with "
          f"{len(reg)} regressions; the git wall answers only through its own carry "
          f"({len(git_probes) - 1} probes routed git, 1 foreign action held silent).")
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
