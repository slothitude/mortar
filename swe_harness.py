"""MORTAR mini-SWE harness — SWE tasks from Mortar's own git history, A/B scored.

Tasks: data/swe_tasks.jsonl — 12 commits that touched 1-3 .py files, issues
rewritten as past-tense bug-reports/feature-requests (no fix-location spoilers).
Every task is answerable from the repo state at its PARENT commit; the harness
shows that old code as the task's "repo snapshot" via read-only `git show
parent:path`. Patches are scored as TEXT only — never applied, zero repo
mutation.

Arms (the A/B that measures Mortar's contribution):
  mortar : fleet.ask_bm25(issue) over the swe-mortar wall (agents/
           swe-mortar.seed.json — the parallel git_ledger lane's artifact; when
           that lane is absent, mined inline from git history) returns the
           predicted files/functions, which are marked "likely locations" in
           the solver prompt.
  none   : the baseline — same snapshot, same prompt, no predictions.

Solver: Qwen4 at 127.0.0.1:8201 (OpenAI-compatible, model "qwen4"). Probed with
a 5s timeout first; if unreachable the harness runs OFFLINE-NAV mode: navigation
is scored on its own (file-hit/function-hit are navigator-only), solver=skipped,
attempted=0. Both arms stay identical except the likely-locations annotation.

Run: python swe_harness.py
"""
import ast
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS_PATH = os.path.join(HERE, "data", "swe_tasks.jsonl")
WALL_SEED = os.path.join(HERE, "agents", "swe-mortar.seed.json")
QWEN4_BASE = "http://127.0.0.1:8201/v1"
QWEN4_MODEL = "qwen4"
PROBE_TIMEOUT = 5          # seconds — the 5s reachability probe
CHAT_TIMEOUT = 120
SNAPSHOT_LINE_CAP = 300    # per-file cap on parent code shown to the solver
MAX_PRED_FILES = 3

ACTION_KEYWORDS = ["edit", "fix", "change", "add", "update", "modify",
                   "implement", "repair", "write", "create", "improve", "patch"]
WALL_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "into", "over", "to",
    "of", "in", "on", "a", "an", "is", "are", "was", "were", "be", "it", "its",
    "as", "at", "by", "not", "no", "we", "our", "own", "all", "new", "true",
    "readme", "deploy", "notes", "plan", "doc", "docs",
}


# ---------------------------------------------------------------------------
# read-only git lanes
# ---------------------------------------------------------------------------
def git(*args):
    out = subprocess.run(
        ["git", "-C", HERE] + list(args), capture_output=True, encoding="utf-8",
        errors="replace",
    )
    return out.returncode, out.stdout, out.stderr


def file_at(rev, path):
    """Read-only `git show rev:path`. Returns (text, None) or (None, reason)."""
    rc, out, err = git("show", f"{rev}:{path}")
    if rc != 0:
        return None, (err or "git show failed").strip().splitlines()[0]
    return out, None


def top_level_names(src):
    """Ordered top-level def/class/assign names via ast (the diff-hunk-header
    vocabulary; for new files every added top-level name is touched)."""
    names = []
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return names
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    names.append(t.id)
    return names


def function_regions(src):
    """{name: (start_line, end_line)} for top-level defs/classes — 1-based,
    inclusive. Used to test whether a patch's search_lines land inside a gold
    function's region in the PARENT file (text-only, no repo mutation)."""
    regions = {}
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return regions
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if hasattr(node, "end_lineno") and node.end_lineno:
                regions[node.name] = (node.lineno, node.end_lineno)
    return regions


# ---------------------------------------------------------------------------
# the swe-mortar wall — mined inline from git history (the git_ledger lane's
# job; its agents/swe-mortar.seed.json wins when it already exists)
# ---------------------------------------------------------------------------
def mine_wall_seed():
    rc, out, _ = git("ls-files", "*.py")
    paths = sorted(set(l.strip() for l in out.splitlines() if l.strip().endswith(".py")))
    patches = []
    for path in paths:
        stem = os.path.splitext(os.path.basename(path))[0]
        _, head, _ = git("show", f"HEAD:{path}")
        docline = ""
        fns = []
        if head:
            try:
                docline = ast.get_docstring(ast.parse(head)) or ""
                docline = re.sub(r"\s+", " ", docline).strip()
            except SyntaxError:
                docline = ""
            fns = top_level_names(head)[:8]
        _, bodies, _ = git("log", "--format=%B", "-n", "8", "--", path)
        msgs = [m.strip() for m in bodies.splitlines() if m.strip()
                and not m.startswith("Co-Authored-By")]
        kws = []
        for s in [docline] + msgs:
            for w in re.findall(r"[a-z][a-z0-9_]+", s.lower()):
                if len(w) > 2 and w not in WALL_STOP and w not in kws:
                    kws.append(w)
        kws = kws[:28]
        signposts = [f"file {path}", f"handles {stem}"]
        if docline:
            signposts.append(f"summary: {docline[:160]}")
        signposts += [f"function {fn} in {path}" for fn in fns]
        signposts += [f"history: {m[:100]}" for m in msgs[:3]]
        patches.append({
            "object": stem,
            "object_keywords": [stem, f"{stem}.py", path] + kws,
            "action": "edit",
            "action_keywords": ACTION_KEYWORDS,
            "signposts": signposts[:16],
        })
    return {"domain": "swe-mortar", "patches": patches}


INLINE_MARKER = "swe_harness-inline"


def git_ledger_lane():
    """The parallel git_ledger lane, when it has landed (read-only use)."""
    ledger = os.path.join(HERE, "data", "git_ledger.jsonl")
    script = os.path.join(HERE, "git_ledger.py")
    if os.path.exists(script) and os.path.exists(ledger):
        try:
            import git_ledger
            return git_ledger
        except Exception:
            return None
    return None


def wall_seed_from_lane(gl):
    """Build the seed from git_ledger.py's data (its own walk is read-only:
    log/show/diff-tree only). Same artifact the lane's `python git_ledger.py`
    writes."""
    commits = gl.walk_commits()
    for c in commits:
        c["files"] = gl.commit_numstat(c["sha"])
        c["hunks"] = gl.commit_hunks(c["sha"])
        c["event_type"] = gl.classify(c["subject"], c["body"], c["files"])
    seed, _ = gl.mine(commits)
    return seed


def ensure_wall():
    """Build the swe-mortar wall once (idempotent, deterministic). Preference:
    the parallel git_ledger lane's artifact (agents/swe-mortar.seed.json, from
    git_ledger.py's data); inline mining from git history only as the fallback
    when that lane is absent."""
    import mortar
    gl = git_ledger_lane()
    need_build = False
    if os.path.exists(WALL_SEED):
        with open(WALL_SEED, encoding="utf-8") as f:
            existing = json.load(f)
        if existing.get("mined_by") == INLINE_MARKER and gl is not None:
            need_build = True          # lane landed; replace the placeholder
    else:
        need_build = True
    if need_build:
        if gl is not None:
            seed = wall_seed_from_lane(gl)
            with open(WALL_SEED, "w", encoding="utf-8") as f:
                json.dump(seed, f, indent=1, ensure_ascii=False)
            print(f"[wall seeded] agents/swe-mortar.seed.json from git_ledger.py's "
                  f"data ({len(seed['patches'])} patches)")
        else:
            seed = mine_wall_seed()
            seed["mined_by"] = INLINE_MARKER
            with open(WALL_SEED, "w", encoding="utf-8") as f:
                json.dump(seed, f, indent=1, sort_keys=False)
            print(f"[wall seeded] agents/swe-mortar.seed.json "
                  f"({len(seed['patches'])} patches, mined inline from git history)")
    for attempt in range(3):          # Windows file-lock retry (the parallel
        try:                          # git_ledger lane validates the same wall)
            return mortar.build_agent_wall(WALL_SEED)
        except PermissionError:
            if attempt == 2:
                raise
            time.sleep(2)


_FLEET = None
_REPO_PY = None
_REVERSE_IDX = None


def repo_py_files():
    global _REPO_PY
    if _REPO_PY is None:
        rc, out, _ = git("ls-files", "*.py")
        _REPO_PY = set(l.strip() for l in out.splitlines() if l.strip().endswith(".py"))
    return _REPO_PY


def extract_predictions(text):
    pred_files, pred_fns = [], []
    for m in re.findall(r"\b([a-z_][a-z_0-9]*\.py)\b", text):
        if m in repo_py_files() and m not in pred_files:
            pred_files.append(m)
    for m in re.findall(r"\bfunction\s+([A-Za-z_][A-Za-z_0-9]*)", text):
        if m not in pred_fns:
            pred_fns.append(m)
    return pred_files, pred_fns


_HUMANIZE_CACHE = {}


def humanized(name):
    if not _HUMANIZE_CACHE:
        gl = git_ledger_lane()
        if gl is not None:
            _HUMANIZE_CACHE["h"] = gl.miner.humanize
        else:
            def _h(name):
                s = name.replace("_", " ").replace(".", " ").strip()
                return s.lower()
            _HUMANIZE_CACHE["h"] = _h
    return _HUMANIZE_CACHE["h"](name)


def reverse_fn_index():
    """humanized top-level name -> ordered [(file, name)] over HEAD."""
    global _REVERSE_IDX
    if _REVERSE_IDX is None:
        idx = {}
        for path in sorted(repo_py_files()):
            _, head, _ = git("show", f"HEAD:{path}")
            for name in top_level_names(head or ""):
                idx.setdefault(humanized(name), []).append((path, name))
        _REVERSE_IDX = idx
    return _REVERSE_IDX


def map_object(agent, obj):
    """(object, action) -> predicted (files, functions). Handles both wall
    shapes: the git_ledger lane's miner conventions (object = humanized module
    stem / class / function name) and the inline shape (object = file stem,
    explicit '<file>.py' markers in the FTS doc)."""
    kws = set(agent.object_keywords.get(obj, []))
    files = []
    for path in sorted(repo_py_files()):
        stem = os.path.splitext(os.path.basename(path))[0]
        if (path in kws or f"{stem}.py" in kws or stem in kws
                or humanized(stem) == obj):
            files.append(path)
    fns = []
    if not files:
        hits = reverse_fn_index().get(obj, [])
        fns = [n for _, n in hits]
        files = [p for p, _ in hits]
    else:
        fns = [n for p, n in reverse_fn_index().get(obj, []) if p in files]
    return files[:MAX_PRED_FILES], fns[:8]


def navigate(issue):
    """Navigator = the swe-mortar wall. Lane 1 (spec-exact): the fleet's gated
    bm25 route, fleet.ask_bm25(issue). Lane 2 (diagnostic + fallback): when the
    gate returns '[no wall]' — mortar.py's coverage gate is calibrated for
    short household asks and rejects all 12 long-form SWE issues even with an
    ideal ledger doc (measured ceiling 0.15-0.33 coverage vs the 0.5 the rank
    branch needs) — the same wall's ungated BM25 top-1 signpost is used,
    object-anchored the way ask_bm25 anchors, restricted to the swe-mortar wall
    (no cross-domain competition). Deterministic either way."""
    global _FLEET
    import mortar
    if _FLEET is None:
        _FLEET = mortar.Fleet()
    reply = _FLEET.ask_bm25(issue)
    lane = "gated"
    files, fns = [], []
    swe_ag = next((a for a in _FLEET.agents if a.domain == "swe-mortar"), None)
    if reply.startswith("[no wall"):
        lane = "ungated-fallback"
        r = mortar.bm25_search(swe_ag.wall(), issue) if swe_ag else None
        if r and anchor_ok(swe_ag, r[0], r[1], issue):
            obj, act = r[0], r[1]
            row = swe_ag.wall().execute(
                "SELECT doc FROM ft WHERE object=? AND action=? LIMIT 1", (obj, act)
            ).fetchone()
            doc = row[0] if row else ""
            files, fns = extract_predictions(doc)
            if not files:
                m_files, m_fns = map_object(swe_ag, obj)
                files, fns = m_files, fns or m_fns
            reply = (f"[swe-mortar·bm25-ungated {r[2]:.2f}] "
                     + (mortar.stitch(swe_ag.wall(), obj, act) or doc))
    elif swe_ag is not None:
        # gated lane: enrich the stitched answer with the object mapping too
        r = mortar.bm25_search(swe_ag.wall(), issue)
        if r:
            files, fns = map_object(swe_ag, r[0])
    return {
        "reply": reply,
        "lane": lane,
        "predicted_files": files[:MAX_PRED_FILES],
        "predicted_functions": fns[:8],
        "wall_hit": not reply.startswith("[no wall"),
    }
    return {
        "reply": reply,
        "lane": lane,
        "predicted_files": files[:MAX_PRED_FILES],
        "predicted_functions": fns[:8],
        "wall_hit": not reply.startswith("[no wall"),
    }


def anchor_ok(agent, obj, act, issue):
    """The V5 object-anchor, harness-side: a query content word must anchor the
    candidate patch's OBJECT region (same rule fleet.ask_bm25 applies)."""
    import re as _re
    words = _re.findall(r"[a-z0-9]+", issue.lower())
    content = [w for w in words if len(w) > 2]
    region = {k.lower() for k in agent.object_keywords.get(obj, [])
              if not (act and act in k.lower())}
    region.update(obj.lower().split())
    return any({w, w.rstrip("s"), w[:4]} & region for w in content)


# ---------------------------------------------------------------------------
# solver — Qwen4 (mirrors teacher.py's lane: /v1/chat/completions, qwen4)
# ---------------------------------------------------------------------------
def qwen4_reachable():
    try:
        urllib.request.urlopen(f"{QWEN4_BASE}/models", timeout=PROBE_TIMEOUT)
        return True
    except Exception:
        return False


def chat(prompt):
    body = json.dumps({
        "model": QWEN4_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "stream": False,
        "max_tokens": 1500,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{QWEN4_BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=CHAT_TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"]


def extract_json(text):
    """First balanced {...} in the reply (fences tolerated)."""
    depth = start = None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth is None:
                depth, start = 1, i
            else:
                depth += 1
        elif ch == "}" and depth is not None:
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    depth = None
    return None


def normalize_lines(v):
    if isinstance(v, list):
        return "\n".join(str(x) for x in v)
    return str(v or "")


def solve_task(task, nav, mode):
    """Both arms share this solver; only the likely-locations annotation
    differs. Returns the raw patch dict (never applied anywhere)."""
    snap_parts, full_sources = [], {}
    for path in task["gold_files"]:
        src, why = file_at(task["parent"], path)
        if src is None:
            snap_parts.append(f"--- {path} (parent {task['parent'][:8]}) ---\n"
                              f"[did not exist at the parent commit — this was a new module]")
            continue
        full_sources[path] = src
        lines = src.splitlines()
        shown = lines
        if len(lines) > SNAPSHOT_LINE_CAP:
            shown = (lines[:SNAPSHOT_LINE_CAP - 20]
                     + [f"... [{len(lines) - SNAPSHOT_LINE_CAP} more lines truncated]"]
                     + lines[-19:])
        snap_parts.append(f"--- {path} (state at parent {task['parent'][:8]}) ---\n"
                          + "\n".join(shown))
    prompt = (
        "You are fixing an issue in a Python repository.\n\n"
        f"ISSUE:\n{task['issue']}\n\n"
        "REPO SNAPSHOT (the relevant code as it stands):\n"
        + "\n\n".join(snap_parts)
        + "\n\nRespond with ONLY one JSON object, no prose, no fences:\n"
        '{"file": "<path>", "search_lines": "<exact lines from the file to replace>", '
        '"replace_lines": "<the replacement code>"}\n'
    )
    if mode == "mortar" and nav["predicted_files"]:
        locs = ", ".join(nav["predicted_files"])
        hint = (f"LIKELY LOCATIONS (retrieval-predicted): {locs}"
                + (f" — functions: {', '.join(nav['predicted_functions'][:4])}"
                   if nav["predicted_functions"] else ""))
        prompt += f"\n{hint}\n"
    raw = chat(prompt)
    patch = extract_json(raw)
    if not isinstance(patch, dict) or "file" not in patch:
        return {"status": "unparseable", "patch": None, "raw": raw[:400]}
    patch.setdefault("search_lines", "")
    patch.setdefault("replace_lines", "")
    patch["_search"] = normalize_lines(patch["search_lines"])
    patch["_replace"] = normalize_lines(patch["replace_lines"])
    patch["_raw"] = raw
    patch["status"] = "ok"
    return patch


# ---------------------------------------------------------------------------
# scoring — text only, zero repo mutation
# ---------------------------------------------------------------------------
def score_patch(task, patch):
    """file_hit: patch names a gold file. function_hit: its search_lines land
    inside a gold function's region in the parent file (ast ranges); for
    new-module tasks (no parent file) a gold function name must appear in the
    patch text itself."""
    if not patch:
        return {"attempted": False, "file_hit": False, "function_hit": False,
                "file": None, "method": None}
    pf = os.path.basename(str(patch.get("file", "")).strip().strip('"'))
    file_hit = pf in [os.path.basename(g) for g in task["gold_files"]]
    attempted = bool(pf)
    fn_hit, method = False, None
    if file_hit:
        gfn = set(task["gold_functions"])
        src, _ = file_at(task["parent"], pf)
        search = patch.get("_search", "")
        replace = patch.get("_replace", "")
        if src is not None:
            regions = function_regions(src)
            pos = -1
            if search.strip():
                pos = src.find(search)
            if pos < 0 and replace.strip():
                pos = src.find(replace)
            if pos >= 0:
                line = src[:pos].count("\n") + 1
                fn_hit = any(s <= line <= e for s, e in
                             (regions.get(n, (0, -1)) for n in gfn))
                method = "region"
        if not fn_hit:
            fn_hit = any(n in search or n in replace for n in gfn)
            method = "name-mention" if fn_hit else method
    return {"attempted": attempted, "file_hit": file_hit,
            "function_hit": bool(fn_hit), "file": pf or None, "method": method}


def run_task(task, navigator):
    nav = navigate(task["issue"]) if navigator == "mortar" else {
        "reply": "", "predicted_files": [], "predicted_functions": [],
        "wall_hit": False, "lane": "none",
    }
    nav_file_hit = bool(set(os.path.basename(f) for f in nav["predicted_files"])
                        & set(task["gold_files"]))
    nav_fn_hit = bool(set(nav["predicted_functions"]) & set(task["gold_functions"]))
    result = {
        "id": task["id"], "navigator": navigator,
        "mode": SOLVER_MODE,
        "nav": {"reply": nav["reply"], "lane": nav["lane"],
                "predicted_files": nav["predicted_files"],
                "predicted_functions": nav["predicted_functions"],
                "file_hit": nav_file_hit, "function_hit": nav_fn_hit},
        "solver": {"status": "skipped", "attempted": False, "file_hit": False,
                   "function_hit": False, "file": None},
    }
    if SOLVER_MODE == "solver":
        try:
            patch = solve_task(task, nav, navigator)
        except Exception as e:
            result["solver"] = {"status": f"error: {type(e).__name__}: {e}",
                                "attempted": False, "file_hit": False,
                                "function_hit": False, "file": None}
            return result
        if patch.get("status") == "ok":
            result["solver"] = dict(score_patch(task, patch), status="ok")
        else:
            result["solver"] = {"status": patch.get("status", "unparseable"),
                                "attempted": False, "file_hit": False,
                                "function_hit": False, "file": None,
                                "raw": patch.get("raw", "")[:200]}
    return result


# ---------------------------------------------------------------------------
# main — the A/B
# ---------------------------------------------------------------------------
def load_tasks():
    with open(TASKS_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def pct(n, d):
    return f"{n}/{d} ({(100.0 * n / d if d else 0):.0f}%)"


def main():
    global SOLVER_MODE
    tasks = load_tasks()
    ensure_wall()
    SOLVER_MODE = "solver" if qwen4_reachable() else "offline-nav"
    print(f"[mode] {SOLVER_MODE}"
          + ("" if SOLVER_MODE == "solver"
             else " (Qwen4 :8201 unreachable after 5s probe — file-hit metrics "
                  "are navigator-only, solver=skipped)"))

    rows = {"mortar": [], "none": []}
    for task in tasks:
        for arm in ("mortar", "none"):
            rows[arm].append(run_task(task, arm))
        m, n = rows["mortar"][-1], rows["none"][-1]
        gold = " ".join(task["gold_files"])
        def cell(r):
            s = r["solver"]
            nv = r["nav"]
            lane = "" if nv["lane"] in ("gated", "none") else f"[{nv['lane']}]"
            if r["mode"] == "offline-nav":
                return (f"nav F{'Y' if nv['file_hit'] else '-'} "
                        f"FN{'Y' if nv['function_hit'] else '-'} {lane}")
            return (f"nav F{'Y' if nv['file_hit'] else '-'} "
                    f"sol F{'Y' if s['file_hit'] else '-'} "
                    f"FN{'Y' if s['function_hit'] else '-'}"
                    f"{'' if s['attempted'] else ' [no attempt]'}")
        print(f"{task['id']}  {gold:<28} mortar {cell(m)}  |  none {cell(n)}")
        print(f"     mortar wall: {m['nav']['reply'][:110]}")

    print()
    for metric, key in (("FILE-HIT", "file_hit"), ("FN-HIT", "function_hit")):
        if SOLVER_MODE == "offline-nav":
            mk = sum(1 for r in rows["mortar"] if r["nav"][key])
            nk = sum(1 for r in rows["none"] if r["nav"][key])
            mg = sum(1 for r in rows["mortar"]
                     if r["nav"]["lane"] == "gated" and r["nav"][key])
            att_m = att_n = 0
            tail = (f"(gated lane {mg}/{len(tasks)}, rest via ungated-fallback: "
                    f"mortar.py's coverage gate is tuned for short household asks "
                    f"and rejects long-form SWE issues)")
        else:
            mk = sum(1 for r in rows["mortar"]
                     if r["solver"]["attempted"] and r["solver"][key])
            nk = sum(1 for r in rows["none"]
                     if r["solver"]["attempted"] and r["solver"][key])
            mg, tail = None, ""
            att_m = sum(1 for r in rows["mortar"] if r["solver"]["attempted"])
            att_n = sum(1 for r in rows["none"] if r["solver"]["attempted"])
        print(f"{metric}  mortar {pct(mk, len(tasks))}  |  none {pct(nk, len(tasks))}"
              + (f"  attempted mortar {pct(att_m, len(tasks))} none {pct(att_n, len(tasks))}"
                 if SOLVER_MODE == "solver" else "  solver skipped (offline-nav)")
              + (f"  {tail}" if tail else "")
              + f"  |  DELTA {mk - nk:+d} pts  <- MORTAR'S MEASURED CONTRIBUTION")


SOLVER_MODE = "offline-nav"

if __name__ == "__main__":
    main()
