"""MORTAR git-history miner — mortar's own commits -> SWE ledger + seed wall.

Mortar's git history is the raw material: every commit is a causal event
(problem -> change -> evidence). This miner walks it READ-ONLY (log/show/
diff-tree only; the repo is never mutated) and folds two artifacts:

  data/git_ledger.jsonl         one line per commit, oldest first:
                                sha, message, body, files, hunks (changed
                                line ranges per file), delta (+/- lines),
                                event_type (fix|feature|docs|infra),
                                ledger_position
  agents/swe-mortar.seed.json   a wall whose patches are the repo's own
                                modules, two families:
                                  - commit patches: object = module name,
                                    action = dominant verb of the commit
                                    messages that touched it, signposts =
                                    the messages' informative clauses
                                    (lowercased, no periods)
                                  - docstring patches: the module's CURRENT
                                    docstrings through the miner.py slot
                                    conventions (same object/action/keywords/
                                    signposts shape as pylib.seed.json)

Bounded the miner.py way: signpost caps, schema floor 3 (commit-only pins
may hold 2 — a message pool is short but real), hunk ranges capped per
file. The default run validates end-to-end: builds the wall via
mortar.build_agent_wall and pushes three asks from the repo's own history
through MortarAgent + bm25_search, printing (object, action, rank,
coverage) against the BM25_FLOOR / COVERAGE_GATE laws.

Run:
  python git_ledger.py
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mortar as engine
import miner  # seed-schema conventions; used read-only

LEDGER_PATH = os.path.join(HERE, "data", "git_ledger.jsonl")
SEED_PATH = os.path.join(HERE, "agents", "swe-mortar.seed.json")

POOL_CAP = 30          # commit-clause pool kept per module before slotting
CLAUSE_CAP = 10        # signposts kept per patch (commit voice runs hotter)
PER_COMMIT = 5         # one commit may claim at most 5 pool slots per module
                       # (the root import carries a whole README body; without
                       # a share it would crowd out every later commit)
MIN_CLAUSES = miner.MIN_CLAUSES      # 3 — seed schema law
COMMIT_FLOOR = 2       # a commit-only pin may hold 2; a 1-clause pool drops
KEYWORD_CAP = miner.KEYWORD_CAP
HUNK_CAP = 80          # changed-line ranges recorded per file

# Repair evidence: the message must show the change REPAIRED something
# ("Fixed: ...", "the bug", "root cause: ...", "failed the contract").
# Loose tokens misfire here — "no regression" is an admission result and
# "root cause measured" is an investigation, neither is a repair.
FIX_RE = re.compile(
    r"fixed:|fixed the|\bthe bug\b|bug:|failed the contract|first run failed"
    r"|root cause:|caught the bug|\bcrash\b",
    re.I,
)
INFRA_RE = re.compile(r"deploy|tunnel|quarantin|gitignore|reorganiz", re.I)

# The SWE commit corpus uses verbs outside the stdlib lexicon. miner.py is
# untouched on disk; the lexicon is widened in-process only so verb_stem /
# pick_action stay the single code path.
SWE_VERBS = set("""
wire route christen admit deploy mine record refuse validate ship declare
expose stitch teach quarantine refresh align adopt authorize demonstrate
""".split())
miner.VERBS = miner.VERBS | SWE_VERBS

ASKS = [
    "why did the download crash loop",
    "the bench gate failed",
    "wire the appetite into the server",
]


# ---------------------------------------------------------------------------
# Git — read-only law. log / diff-tree / show never mutate the repo.
# ---------------------------------------------------------------------------
def git(*args):
    out = subprocess.run(
        ["git", "-C", HERE, *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        check=True,
    )
    return out.stdout


# Field/record separators are unit/record-separator BYTES, never NUL — Windows
# CreateProcess cannot carry an embedded NUL in a command line.
FSEP, RSEP = "\x1f", "\x1e"


def walk_commits():
    """Oldest-first commit walk: sha, subject, timestamp, full body."""
    raw = git("log", "--reverse", f"--pretty=format:%H{FSEP}%s{FSEP}%ci{FSEP}%B{RSEP}")
    commits = []
    for chunk in raw.split(RSEP):
        chunk = chunk.lstrip("\n")
        if not chunk.strip():
            continue
        sha, subject, date, body = chunk.split(FSEP, 3)
        commits.append({"sha": sha, "subject": subject, "date": date, "body": body})
    return commits


_NUMSTAT = re.compile(r"^(\d+|-)\t(\d+|-)\t(.+)$")


def commit_numstat(sha):
    """Files changed + per-file +/- lines (numstat, no patch body)."""
    out = git("diff-tree", "--root", "-r", "--numstat", "--no-commit-id", sha)
    files = []
    for line in out.splitlines():
        m = _NUMSTAT.match(line)
        if not m:
            continue  # blank separator or mode line
        adds, dels, path = m.groups()
        files.append({
            "path": path,
            "binary": adds == "-",
            "additions": None if adds == "-" else int(adds),
            "deletions": None if dels == "-" else int(dels),
        })
    return files


_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def commit_hunks(sha):
    """Changed line ranges (+ side) per file for one commit, from one
    unified=0 show pass. Binary and metadata-only files get []."""
    out = git("show", "--unified=0", "--no-color", "--format=", sha)
    hunks, current, truncated = {}, None, False
    for line in out.splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.*) b/(.*)$", line)
            current = m.group(2) if m else None
            hunks.setdefault(current, [])
            continue
        m = _HUNK.match(line)
        if m and current is not None:
            start, count = int(m.group(1)), int(m.group(2) or 1)
            if count > 0 and len(hunks[current]) < HUNK_CAP:
                hunks[current].append(f"{start}-{start + count - 1}")
            elif count > 0:
                truncated = True
    return hunks, truncated


def merge_count():
    return len(git("log", "--merges", "--pretty=format:%H").splitlines())


# ---------------------------------------------------------------------------
# Event typing — the commit message is the "why"; the files are the "what".
# ---------------------------------------------------------------------------
def classify(subject, body, files):
    text = subject + "\n" + body
    code = any(f["path"].endswith((".py", ".gd")) for f in files)
    if code and FIX_RE.search(text):
        return "fix"                        # a repair touches behavior
    if not code:
        return "infra" if INFRA_RE.search(text) else "docs"
    return "feature"


# ---------------------------------------------------------------------------
# Commit-message clauses — the signpost voice of the SWE wall.
# ---------------------------------------------------------------------------
_COAUTHOR = re.compile(r"^Co-Authored-By:", re.I)
_BULLET = re.compile(r"^[-*•]\s*")
_NAMED = re.compile(r"^([A-Za-z0-9_\-]{1,32})\.(?:py|md|json|gd):(?:\s+|$)")
_LABEL = re.compile(r"^[A-Za-z0-9_.\-]{1,24}:\s+")   # "serve.py: ", "Wave: " — tags, not prose
_SENT = re.compile(r"(?<=[.!?;:])\s+")
_DASH = re.compile(r"\s+[—–-]\s+")
_SHA = re.compile(r"^[0-9a-f]{7,40}$")
_URL = re.compile(r"https?://|www\.", re.I)

BULK_FILES = 6   # commits touching more files than this are repo-wide imports;
                 # their prose is not per-module evidence (subject still is)


def _clean(text):
    return re.sub(r"\s+", " ", text).strip().strip(".,;:!?").lower()


def _finish(parts):
    """Clean, forward-fold sub-3-word fragments, junk-filter, dedupe."""
    out, pending = [], []
    for c in parts:
        if not c:
            continue
        if len(c.split()) < 3:
            pending.append(c)               # fold forward, never backward
            continue
        if pending:
            c = " ".join(pending + [c])
            pending = []
        if c not in out:
            out.append(c)
    if pending and out:
        out[-1] += " " + " ".join(pending)  # dangling tail keeps its clause
    kept = []
    for c in out:
        words = c.split()
        if not (3 <= len(words) <= 45) or _SHA.match(c) or _URL.search(c):
            continue
        if not any(ch.isalpha() for ch in c):
            continue
        if c not in kept:
            kept.append(c)
    return kept


def subject_clauses(subject):
    """Subject -> clauses; the leading tag ("Wave:", "M9 canon:") is a label,
    not prose."""
    subj = _LABEL.sub("", subject.strip())
    return _finish(_clean(p) for p in re.split(r"\s*[;:]\s*|" + _DASH.pattern, subj))


def body_clauses(body, subject):
    """Body -> (named {module: clauses}, other clauses).

    A line that names a file ("serve.py: refusals feed the appetite live")
    attributes its clauses to THAT module only — the bullet is the per-file
    why. Unattributed prose is repo-level: it returns as `other` and the
    caller decides whether a bulk commit may spend it on every module.
    """
    lines = body.splitlines()
    if lines and lines[0].strip() == subject.strip():
        lines = lines[1:]                   # %B carries the subject again
    named, other, buf, owner = {}, [], [], None

    def flush():
        nonlocal buf, owner
        if buf:
            cls = _finish(
                _clean(p)
                for ln in buf
                for p in _SENT.split(_LABEL.sub("", _BULLET.sub("", ln.strip())))
            )
            if owner is not None:
                named.setdefault(owner, []).extend(cls)
            else:
                other.extend(cls)
        buf, owner = [], None

    for raw in lines:
        line = raw.strip()
        if not line or _COAUTHOR.match(line):
            continue
        m = _NAMED.match(_BULLET.sub("", line))
        if m and owner != m.group(1):
            flush()
            owner = m.group(1)
        buf.append(line)
        if re.search(r"[.!?:;]$", line) or len(" ".join(buf)) > 240:
            flush()
    flush()
    return named, other


# ---------------------------------------------------------------------------
# Slot mapping (miner conventions, SWE corpus)
# ---------------------------------------------------------------------------
def commit_action(clauses, names):
    """The dominant verb of a module's commit clauses. Commit subjects are
    noun-led ("serve.py: the learning wire"), so this is frequency-first —
    and hyphen-aware, because this history talks in "live-wired",
    "wall-less", "hand-authored" and miner.verb_stem sees one long token."""
    counts = Counter()
    for c in clauses:
        for w in c.split():
            for tok in w.split("-"):
                stem = miner.verb_stem(tok.strip("'’-"))
                if stem:
                    counts[stem] += 1
    if counts:
        return max(counts.items(), key=lambda kv: kv[1])[0]
    return miner.pick_action(clauses, names)   # honest fallback


def slot_patch(obj, act, clauses, names, source):
    kws = []
    for w in obj.split():
        if w not in kws:
            kws.append(w)
    for nm in names:
        for w in miner.humanize(nm).split():
            if w not in kws and w not in miner.STOP:
                kws.append(w)
    for w in miner.object_aliases(clauses):
        if w not in kws:
            kws.append(w)
    return {
        "object": obj,
        "object_keywords": kws[:KEYWORD_CAP],
        "action": act,
        "action_keywords": miner.action_keywords_for(act, clauses),
        "signposts": clauses,
        "_source": source,
    }


# ---------------------------------------------------------------------------
# Mining
# ---------------------------------------------------------------------------
def mine(commits):
    """Two patch families -> (seed dict, stats)."""
    # family 1: commit-message patches — one pool per module, ledger order.
    # Attribution: subject clauses reach every module the commit touched;
    # body lines naming a file reach that module only; other prose reaches
    # every touched module unless the commit is a bulk import.
    pools, order = {}, []
    for c in commits:
        bulk = len(c["files"]) > BULK_FILES
        subj = subject_clauses(c["subject"])
        named, other = body_clauses(c["body"], c["subject"])
        for f in c["files"]:
            if not f["path"].endswith(".py"):
                continue
            mod = os.path.splitext(os.path.basename(f["path"]))[0]
            if mod not in pools:
                pools[mod] = []
                order.append(mod)
            take = subj + named.get(mod, []) + ([] if bulk else other)
            for cl in take[:PER_COMMIT]:
                if cl not in pools[mod]:
                    pools[mod].append(cl)

    patches = {}  # (object, action) -> patch dict (commit family first)
    dropped = []
    for mod in order:
        pool = pools[mod][:POOL_CAP]
        if len(pool) < COMMIT_FLOOR:
            dropped.append((mod, len(pool)))
            continue
        act = commit_action(pool, [mod])
        patch = slot_patch(miner.humanize(mod), act, pool[:CLAUSE_CAP], [mod], "commit")
        patches[(patch["object"], act)] = patch

    # family 2: docstring patches — the modules' CURRENT text, miner flow
    doc_mods = sorted({
        f["path"] for c in commits for f in c["files"]
        if f["path"].endswith(".py") and os.path.exists(os.path.join(HERE, f["path"]))
    })
    parsed = unparseable = nodes = 0
    for path in doc_mods:
        try:
            with open(os.path.join(HERE, path), encoding="utf-8", errors="replace") as fh:
                tree = ast.parse(fh.read().lstrip("﻿"))
        except (SyntaxError, ValueError, MemoryError, RecursionError):
            unparseable += 1
            continue
        parsed += 1
        modname = os.path.splitext(os.path.basename(path))[0]
        for kind, name, doc in miner.extract_nodes(tree, modname):
            if not doc or (kind != "module" and name.startswith("_")):
                continue
            nodes += 1
            clauses = miner.doc_clauses(doc)
            if len(clauses) < MIN_CLAUSES:
                continue
            obj = miner.object_for(kind, name, modname)
            if not obj:
                continue
            act = miner.pick_action(clauses, [name])
            key = (obj, act)
            if key in patches:            # merge: commit voice + current voice
                base = patches[key]
                for cl in clauses:
                    if cl not in base["signposts"] and len(base["signposts"]) < CLAUSE_CAP:
                        base["signposts"].append(cl)
                base["_source"] = "commit+doc"
                continue
            patches[key] = slot_patch(obj, act, clauses[:miner.CLAUSE_CAP], [name], "doc")

    seed_patches = []
    for (_, _), p in sorted(patches.items()):
        seed_patches.append({k: v for k, v in p.items() if not k.startswith("_")})
    stats = {
        "commits": len(commits),
        "modules_with_commits": len(order),
        "doc_files": len(doc_mods),
        "parsed": parsed,
        "unparseable": unparseable,
        "docstring_nodes": nodes,
        "dropped_1clause": dropped,
        "sources": Counter(p["_source"] for p in patches.values()),
    }
    return {"domain": "swe-mortar", "mined_by": "git_ledger", "patches": seed_patches}, stats


# ---------------------------------------------------------------------------
# Ledger
# ---------------------------------------------------------------------------
def write_ledger(commits):
    os.makedirs(os.path.dirname(LEDGER_PATH), exist_ok=True)
    quirks = {"binary_files": 0, "hunks_truncated": False}
    with open(LEDGER_PATH, "w", encoding="utf-8") as f:
        for i, c in enumerate(commits, 1):
            hunks, trunc = c["hunks"]
            quirks["hunks_truncated"] |= trunc
            rec = {
                "sha": c["sha"],
                "message": c["subject"],
                "body": c["body"].strip(),
                "files": [f["path"] for f in c["files"]],
                "hunks": hunks,
                "delta": {
                    "insertions": sum(f["additions"] or 0 for f in c["files"]),
                    "deletions": sum(f["deletions"] or 0 for f in c["files"]),
                    "binary": any(f["binary"] for f in c["files"]),
                },
                "event_type": c["event_type"],
                "ledger_position": i,
            }
            quirks["binary_files"] += sum(1 for f in c["files"] if f["binary"])
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return i, quirks


# ---------------------------------------------------------------------------
# Validation — the repo's own asks through the real engine path
# ---------------------------------------------------------------------------
def validate(seed_path):
    t0 = time.perf_counter()
    wall_path, n = engine.build_agent_wall(seed_path)
    build_s = time.perf_counter() - t0
    print(f"[wall] built {os.path.basename(wall_path)} ({n} patches) in {build_s:.2f}s")
    con = engine.open_wall(wall_path)
    agent = engine.MortarAgent(seed_path)
    results = []
    for ask in ASKS:
        hit = engine.bm25_search(con, ask)
        dec = agent.decide(ask)
        obj, act, rank = (hit[0], hit[1], hit[2]) if hit else (None, None, None)
        cov = hit[3] if hit and len(hit) > 3 else None
        flags = []
        if hit is None:
            flags.append("no-wall (honest silence)")
        else:
            flags.append("ABOVE FLOOR (dubious)" if rank > engine.BM25_FLOOR else "below floor")
            if cov is not None:
                ok = cov >= engine.COVERAGE_GATE or (rank <= engine.BM25_FLOOR and cov >= 0.5)
                flags.append(f"coverage {cov:.2f}", )
                flags.append("PASSES gate" if ok else "FAILS gate")
        print(f"ask: {ask}")
        print(f"  bm25 : ({obj}, {act}) rank {rank if rank is None else round(rank, 2)} [{', '.join(flags)}]")
        print(f"  agent: {dec}")
        if hit:
            print(f"  wall : {engine.stitch(con, obj, act)}")
        results.append({"ask": ask, "object": obj, "action": act,
                        "rank": rank, "coverage": cov, "decide": dec})
    con.close()
    return results


def main():
    commits = walk_commits()
    for c in commits:
        c["files"] = commit_numstat(c["sha"])
        c["hunks"] = commit_hunks(c["sha"])
        c["event_type"] = classify(c["subject"], c["body"], c["files"])

    lines, quirks = write_ledger(commits)
    seed, st = mine(commits)
    with open(SEED_PATH, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)

    kinds = Counter(c["event_type"] for c in commits)
    print(f"[ledger] {LEDGER_PATH} — {lines} commits, "
          f"types: {', '.join(f'{k}={v}' for k, v in sorted(kinds.items()))}")
    print(f"[seed] {SEED_PATH} — {len(seed['patches'])} patches "
          f"(sources: {dict(st['sources'])}); "
          f"{st['modules_with_commits']} commit modules, {st['doc_files']} parsed docs, "
          f"dropped 1-clause pools: {st['dropped_1clause'] or 'none'}")
    print(f"[quirks] merge commits: {merge_count()}, binary files: {quirks['binary_files']}, "
          f"hunks truncated: {quirks['hunks_truncated']}")

    print("\n=== validation: mortar's own history through the real engine ===\n")
    validate(SEED_PATH)


if __name__ == "__main__":
    main()
