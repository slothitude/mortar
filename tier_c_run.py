"""MORTAR Tier-C SWE experiment — 23 SWE-bench Lite dev tasks, 6 repos, A/B scored.

Adapts swe_astroid.py's proven single-repo pattern (per-base-commit mining,
navigation, solver, gold scoring) to the multi-repo stage built by tier_c.py.
Tasks: data/swebench_lite_full.jsonl. Repos already cloned in swe_repos/
{astroid,marshmallow,pvlib-python,pydicom,sqlfluff,pyvista}; each task's
base_commit is parked serially with read-only `git checkout <sha>` (task state);
all file content is read via `git show sha:path` — zero repo mutation, patches
are applied TEXT-ONLY in memory.

Per task:
  1. checkout base_commit, mine the repo source BLIND (no test/gold patches):
     module docstrings, class defs, every function (nested included) as its own
     wall patch — name / args / docstring clauses / module / class context.
  2. rebuild the wall (agents/tierc-<repo>.seed.json + .sqlite — per-repo wall
     staging this experiment owns) from that base-commit state.
  3. navigate: BM25 top-K over the wall, object-anchored, deterministic ->
     predicted files + functions.
  4. THE SOLVER: Qwen4 via relay :8201 (temp 0, enable_thinking False) with
     problem_statement + predicted files' code (cap 200 lines) -> patch JSON
     {file, search_lines, replace_lines}. Text-only.
  5. SCORE vs gold: file-hit (basename in gold files), function-hit (patch
     region lands in a gold hunk-header function of the base file, or names
     one), exact-patch honesty (normalized replace == gold added lines).
Arms: mortar (navigation-hinted) vs alone (same solver, problem_statement +
repo README only). Deterministic: temp 0. If the relay is unreachable after the
socat re-establish attempt, run NAV-ONLY mode (solver recorded as not attempted)
and report honestly.

Run: python tier_c_run.py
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
TASKS_PATH = os.path.join(HERE, "data", "swebench_lite_full.jsonl")
REPO_DIR = os.path.join(HERE, "swe_repos")
AGENTS_DIR = os.path.join(HERE, "agents")
RESULTS_PATH = os.path.join(HERE, "data", "tier_c_results.jsonl")
QWEN4_BASE = "http://127.0.0.1:8201/v1"
QWEN4_MODEL = "qwen4"
MAX_TOKENS = 6000
TEMPERATURE = 0
CHAT_TIMEOUT = 900
TEACHER_KWARGS = {"chat_template_kwargs": {"enable_thinking": False}}
CODE_CAP = 200
TOP_K = 10
README_CAP = 120

# per-repo config: source prefix, README, prompt name (tier_c.py's 6 repos)
REPOS = {
    "pylint-dev/astroid": {"dir": "astroid", "prefix": "astroid/",
                           "readme": "README.rst"},
    "marshmallow-code/marshmallow": {"dir": "marshmallow", "prefix": "src/marshmallow/",
                                     "readme": "README.rst"},
    "pvlib/pvlib-python": {"dir": "pvlib-python", "prefix": "pvlib/",
                           "readme": "README.md"},
    "pydicom/pydicom": {"dir": "pydicom", "prefix": "pydicom/",
                        "readme": "README.md"},
    "sqlfluff/sqlfluff": {"dir": "sqlfluff", "prefix": "src/sqlfluff/",
                          "readme": "README.md"},
    "pyvista/pyvista": {"dir": "pyvista", "prefix": "pyvista/",
                        "readme": "README.rst"},
}

STOPWORDS = {"the", "is", "are", "needs", "due", "some", "for", "with", "and",
             "soon", "my", "has", "been", "again", "all", "off", "out", "it",
             "on", "in", "of", "a", "an", "how", "do", "i", "what", "this",
             "that", "when", "while", "should", "would", "instead", "just",
             "not", "but", "was", "were", "get", "have", "had"}
WALL_STOP = {"init", "py", "true", "false", "none", "self"}


# ---------------------------------------------------------------------------
# read-only git lanes (checkout parks the task state; everything else via show)
# ---------------------------------------------------------------------------
def git(repo, *args):
    out = subprocess.run(
        ["git", "-C", repo] + list(args), capture_output=True, encoding="utf-8",
        errors="replace",
    )
    return out.returncode, out.stdout, out.stderr


def checkout(repo, sha):
    """Fetch the sha if the blobless/shallow clone lacks it, detach, verify."""
    rc, out, _ = git(repo, "rev-parse", "-q", "--verify", sha)
    if rc != 0 or out.strip() != sha:
        rc2, _, err2 = git(repo, "fetch", "--depth", "1", "origin", sha)
        if rc2 != 0:
            raise RuntimeError(f"fetch {sha}: {err2.strip()}")
    rc3, _, err3 = git(repo, "checkout", "-q", "--detach", "--force", sha)
    if rc3 != 0:
        raise RuntimeError(f"checkout {sha}: {err3.strip()}")
    _, head, _ = git(repo, "rev-parse", "HEAD")
    if head.strip() != sha:
        raise RuntimeError(f"checkout verify {sha}: got {head.strip()}")


def file_at(repo, sha, path):
    """Read-only `git show sha:path` — returns (text|None)."""
    rc, out, _ = git(repo, "show", f"{sha}:{path}")
    return out if rc == 0 else None


def py_files_at(repo, sha, prefix):
    rc, out, _ = git(repo, "ls-tree", "-r", "--name-only", sha, "--", prefix)
    return sorted(l.strip() for l in out.splitlines() if l.strip().endswith(".py"))


# ---------------------------------------------------------------------------
# mining — function granularity: each function its own patch
# ---------------------------------------------------------------------------
def docstring_clauses(doc, n=3, w=110):
    if not doc:
        return []
    text = re.sub(r"\s+", " ", doc).strip()
    parts = re.split(r"(?<=[.:;])\s+", text)
    return [p[:w] for p in parts if p][:n]


def camel_split(name):
    parts = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", name)
    return [p.lower() for p in parts if len(p) > 2] if parts else []


def walk_defs(tree, prefix=""):
    """Yield (dotted_name, node, class_names) for every def/class, nested."""
    out = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append((f"{prefix}{node.name}", node, prefix.rstrip(".")))
        elif isinstance(node, ast.ClassDef):
            out.append((f"{prefix}{node.name}", node, prefix.rstrip(".")))
            out.extend(walk_defs(node, f"{prefix}{node.name}."))
    return out


def sig_of(node):
    try:
        a = node.args
        parts = [t.arg for t in getattr(a, "args", [])]
        if getattr(a, "vararg", None):
            parts.append("*" + a.vararg.arg)
        for kw in getattr(a, "kwonlyargs", []):
            parts.append(kw.arg)
        if getattr(a, "kwarg", None):
            parts.append("**" + a.kwarg.arg)
        return "(" + ", ".join(parts) + ")"
    except Exception:
        return "()"


def mine_seed(repo, sha, cfg):
    """Blind mine of the repo source at base_commit -> wall seed."""
    repo_stop = WALL_STOP | {cfg["dir"]}
    patches = []
    for path in py_files_at(repo, sha, cfg["prefix"]):
        src = file_at(repo, sha, path)
        if not src:
            continue
        stem = os.path.splitext(os.path.basename(path))[0]
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        mod_doc = re.sub(r"\s+", " ", ast.get_docstring(tree) or "").strip()
        mod_kws = []
        for w in re.findall(r"[a-z][a-z0-9_]+", (mod_doc + " " + path).lower()):
            if len(w) > 2 and w not in repo_stop and w not in mod_kws:
                mod_kws.append(w)
        signposts = [f"module {path}"]
        if mod_doc:
            signposts += [f"summary: {c}" for c in docstring_clauses(mod_doc)]
        patches.append({
            "object": stem,
            "object_keywords": [stem, f"{stem}.py", path] + mod_kws[:20],
            "action": "edit",
            "action_keywords": ["edit", "fix", "change", "add", "update",
                                "modify", "implement", "repair", "patch"],
            "signposts": signposts[:12],
        })
        for dotted, node, cls in walk_defs(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                cdoc = ast.get_docstring(node) or ""
                signposts = [f"class {dotted} in {path}"]
                signposts += [f"summary: {c}" for c in docstring_clauses(cdoc, 2)]
                patches.append({
                    "object": node.name,
                    "object_keywords": [node.name, dotted, path, stem, cls],
                    "action": "edit",
                    "action_keywords": ["edit", "fix", "change", "add", "update"],
                    "signposts": signposts[:10],
                })
                continue
            doc = ast.get_docstring(node) or ""
            sig = sig_of(node)
            arg_names = [t.arg for t in getattr(node.args, "args", []) if t.arg != "self"]
            obj_kws = [node.name, dotted, path, stem]
            if cls:
                obj_kws.append(cls)
            obj_kws += arg_names
            obj_kws += [arg for a in arg_names for arg in camel_split(a)]
            signposts = [f"function {dotted} in {path}", f"args: {sig}"]
            signposts += [f"doc: {c}" for c in docstring_clauses(doc)]
            if cls:
                signposts.append(f"method of class {cls}")
            patches.append({
                "object": node.name,
                "object_keywords": obj_kws,
                "action": "edit",
                "action_keywords": ["edit", "fix", "change", "add", "update",
                                    "modify", "implement", "repair", "patch"],
                "signposts": signposts[:14],
            })
    return {"domain": f"tierc-{cfg['dir']}-swe", "mined_by": "tier_c_run",
            "patches": patches}


def build_wall(seed, cfg):
    """Deterministic rebuild of this repo's wall from the seed."""
    import mortar
    seed_path = os.path.join(AGENTS_DIR, f"tierc-{cfg['dir']}.seed.json")
    with open(seed_path, "w", encoding="utf-8") as f:
        json.dump(seed, f, indent=1, ensure_ascii=False)
    for attempt in range(3):  # Windows sqlite file-lock retry
        try:
            return mortar.build_agent_wall(seed_path)
        except PermissionError:
            if attempt == 2:
                raise
            time.sleep(2)


# ---------------------------------------------------------------------------
# navigation — BM25 top-K, object-anchored, deterministic
# ---------------------------------------------------------------------------
def query_terms(text):
    words = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text)
    terms, seen = [], set()
    for w in words:
        low = w.lower()
        cands = {low, low.rstrip("s")}
        cands |= {p for p in camel_split(w)}
        cands |= {p.lower() for p in w.split("_") if len(p) > 2}
        for c in cands:
            if len(c) > 1 and c not in seen:
                seen.add(c)
                terms.append(c)
    return terms[:140]


def navigate(problem, seed, cfg):
    """BM25 top-K with the object-anchor, over this task's wall. Deterministic."""
    import mortar
    wall_path, n = build_wall(seed, cfg)
    con = mortar.open_wall(wall_path)
    terms = query_terms(problem)
    if not terms:
        return {"predicted_files": [], "predicted_functions": [],
                "candidates": [], "top_k": 0, "wall_patches": n}
    q = " OR ".join(f'"{t}"' for t in terms)
    rows = con.execute(
        "SELECT object, action, bm25(ft), doc FROM ft WHERE ft MATCH ? "
        "ORDER BY rank LIMIT ?", (q, TOP_K),
    ).fetchall()
    content = [w for w in terms if len(w) > 2 and w not in STOPWORDS]
    kw_by_object = {}
    for p in seed["patches"]:
        kw_by_object.setdefault(p["object"], []).extend(p["object_keywords"])

    def anchored(obj, act):
        region = {k.lower() for k in kw_by_object.get(obj, [])
                  if not (act and act in k.lower())}
        region.update(obj.lower().split())
        return any({w, w.rstrip("s"), w[:4]} & region for w in content)

    cands = []
    for obj, act, rank, doc in rows:
        if anchored(obj, act):
            cands.append((rank, obj, doc))
    file_re = re.compile(r"(" + re.escape(cfg["prefix"]) + r"[A-Za-z0-9_/]+\.py)")
    predicted_files, predicted_functions = [], []
    for _rank, obj, doc in cands:
        for m in file_re.findall(doc):
            if m not in predicted_files:
                predicted_files.append(m)
    for _rank, obj, _doc in cands:
        if obj not in predicted_functions and obj not in ("edit",):
            predicted_functions.append(obj)
    return {
        "predicted_files": predicted_files[:3],
        "predicted_functions": predicted_functions[:8],
        "candidates": [(round(r, 3), o) for r, o, _ in cands],
        "top_k": len(rows),
        "wall_patches": n,
    }


def predicted_code(repo, sha, nav, cfg):
    """The predicted files' relevant code (cap 200 lines total)."""
    files = nav["predicted_files"]
    fns = nav["predicted_functions"]
    if not files:
        return "[no predicted files] " + cfg["prefix"] + " modules:\n" + "\n".join(
            py_files_at(repo, sha, cfg["prefix"])[:40])
    parts, used = [], 0
    for path in files:
        src = file_at(repo, sha, path)
        if src is None:
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            tree = None
        lines = src.splitlines()
        blocks = []
        if tree and fns:
            for dotted, node, _cls in walk_defs(tree):
                base = dotted.split(".")[-1]
                if base in fns and hasattr(node, "end_lineno"):
                    blocks.append((node.lineno, node.end_lineno, dotted))
        shown = 0
        body = []
        for s, e, dotted in blocks[:4]:
            seg = lines[s - 1:e][:60]
            body.append(f"# --- {dotted} (lines {s}-{e}) ---\n" + "\n".join(seg))
            shown += len(seg) + 1
        if shown < 60:
            head = "\n".join(lines[:max(30, 60 - shown)])
            body.insert(0, f"# --- {path} (head) ---\n" + head)
            shown += max(30, 60 - shown)
        remaining = max(0, (CODE_CAP - used) // max(1, len(files)))
        take = "\n".join(body).splitlines()[:remaining]
        used += len(take)
        parts.append(f"--- {path} ---\n" + "\n".join(take))
        if used >= CODE_CAP:
            break
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# the solver — Qwen4 :8201 via relay
# ---------------------------------------------------------------------------
def health():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8201/health", timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def establish_relay():
    """Re-establish the socat relay ON LAPPY (:8201 -> llama-swap :8180)."""
    cmd = ("sudo pkill -f 'socat.*8201' ; nohup socat TCP-LISTEN:8201,fork,"
           "reuseaddr TCP:127.0.0.1:8180 >/dev/null 2>&1 &")
    subprocess.run(["ssh", "aaron@192.168.0.33", cmd],
                   capture_output=True, timeout=60)
    time.sleep(3)
    return health()


def teacher_chat(prompt):
    body = json.dumps({
        "model": QWEN4_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": TEMPERATURE,
        "stream": False,
        "max_tokens": MAX_TOKENS,
        **TEACHER_KWARGS,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{QWEN4_BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=CHAT_TIMEOUT) as r:
        d = json.loads(r.read().decode("utf-8"))
    msg = d["choices"][0]["message"]
    return msg.get("content") or "", msg.get("reasoning_content") or "", \
        d["choices"][0]["finish_reason"], d.get("usage", {})


def extract_json(text):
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


def tolerant_extract(text):
    """Reasoning-model salvage: raw newlines inside JSON string spans."""
    p = extract_json(text)
    if isinstance(p, dict) and "file" in p:
        return p
    fields = {}
    for key in ("file", "search_lines", "replace_lines"):
        m = re.search(r'"%s"\s*:\s*"' % re.escape(key), text)
        if not m:
            continue
        i, buf = m.end(), []
        while i < len(text):
            c = text[i]
            if c == "\\" and i + 1 < len(text):
                nxt = text[i + 1]
                if nxt == "n":
                    buf.append("\n")
                elif nxt == "t":
                    buf.append("\t")
                elif nxt == '"':
                    buf.append('"')
                elif nxt == "\\":
                    buf.append("\\")
                elif nxt == "r":
                    buf.append("\n")
                else:
                    buf.append("\\" + nxt)
                i += 2
                continue
            if c == '"':
                break
            buf.append(c)
            i += 1
        fields[key] = "".join(buf)
    if fields.get("file", "").strip():
        return fields
    return None


def normalize_lines(v):
    if isinstance(v, list):
        return "\n".join(str(x) for x in v)
    return str(v or "")


def solve(repo, sha, task, nav, cfg, arm):
    """THE SOLVER. mortar arm: problem + predicted code + likely-locations.
    alone arm: problem + repo README only. Returns the patch dict, text-only."""
    problem = task["problem_statement"]
    if arm == "mortar":
        code = predicted_code(repo, sha, nav, cfg)
        locs = ""
        if nav["predicted_files"]:
            locs = "\nLIKELY LOCATIONS (retrieval-predicted): " + ", ".join(
                nav["predicted_files"]) + \
                (f" — functions: {', '.join(nav['predicted_functions'][:4])}"
                 if nav["predicted_functions"] else "")
        prompt = (
            f"You are fixing an issue in the {cfg['dir']} Python repository.\n\n"
            f"ISSUE:\n{problem}\n\n"
            "RELEVANT CODE (as it stands at this commit):\n"
            f"{code}\n"
            f"{locs}\n\n"
            "Respond with ONLY one JSON object, no prose, no fences:\n"
            '{"file": "<path>", "search_lines": "<exact lines from the file '
            'to replace>", "replace_lines": "<the replacement code>"}\n'
        )
    else:
        readme = file_at(repo, sha, cfg["readme"]) or ""
        readme = "\n".join(readme.splitlines()[:README_CAP])
        prompt = (
            f"You are fixing an issue in the {cfg['dir']} Python repository.\n\n"
            f"ISSUE:\n{problem}\n\n"
            "REPO README (context only — no code):\n"
            f"{readme}\n\n"
            "Respond with ONLY one JSON object, no prose, no fences:\n"
            '{"file": "<path>", "search_lines": "<exact lines from the file '
            'to replace>", "replace_lines": "<the replacement code>"}\n'
        )
    content, reasoning, finish, usage = teacher_chat(prompt)
    patch = tolerant_extract(content)
    source = "content"
    if not isinstance(patch, dict) and reasoning:
        patch = tolerant_extract(reasoning)
        source = "reasoning_content"
    if not isinstance(patch, dict) or "file" not in patch:
        return {"status": "unparseable", "patch": None,
                "finish": finish, "raw": (content or reasoning)[:600]}
    patch.setdefault("search_lines", "")
    patch.setdefault("replace_lines", "")
    patch["_search"] = normalize_lines(patch["search_lines"])
    patch["_replace"] = normalize_lines(patch["replace_lines"])
    patch["status"] = "ok"
    patch["_finish"] = finish
    patch["_source"] = source
    patch["_usage"] = {k: usage.get(k) for k in
                       ("completion_tokens", "total_tokens")}
    return patch


# ---------------------------------------------------------------------------
# gold extraction + scoring — text only, zero repo mutation
# ---------------------------------------------------------------------------
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$", re.M)


def gold_from_patch(repo, sha, task):
    """Scoring-side gold: files from diff headers, functions by mapping each
    hunk's old-file region onto the base file's ast function regions."""
    gp = task["gold_patch"]
    per_file = {}
    for m in re.finditer(r"^diff --git a/(.*) b/(.*)$", gp, re.M):
        path = m.group(2)
        body = gp[m.end():]
        nxt = re.search(r"^diff --git ", body, re.M)
        hunks = [(int(a), int(b or 1))
                 for a, b, _c, _d, _ctx in HUNK_RE.findall(
                     body[:nxt.start() if nxt else None])]
        per_file[path] = hunks
    files = sorted(per_file)
    gold_fns = []
    for path, hunks in per_file.items():
        src = file_at(repo, sha, path)
        if src is None:
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        regions = {}
        for dotted, node, _cls in walk_defs(tree):
            if hasattr(node, "end_lineno") and node.end_lineno:
                regions[dotted] = (node.lineno, node.end_lineno)
        for start, count in hunks:
            if count == 0:
                lo = hi = max(1, start)
            else:
                lo, hi = start, start + count - 1
            for dotted, (s, e) in regions.items():
                if s <= hi and lo <= e and dotted not in gold_fns:
                    gold_fns.append(dotted)
    return files, gold_fns, per_file


def gold_added_lines(task, path):
    """The gold patch's added lines for one file, normalized."""
    gp = task["gold_patch"]
    m = re.search(rf"^diff --git a/{re.escape(path)} b/", gp, re.M)
    if not m:
        return ""
    body = gp[m.end():]
    nxt = re.search(r"^diff --git ", body, re.M)
    body = body[:nxt.start() if nxt else None]
    added = []
    for line in body.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added.append(line[1:].strip())
    while added and not added[-1]:
        added.pop()
    return "\n".join(added)


def apply_in_memory(src, search, replace):
    """The patch is applied to the in-memory text only — never the repo."""
    if not search.strip():
        return src, False
    idx = src.find(search)
    if idx < 0:
        return src, False
    return src[:idx] + replace + src[idx + len(search):], True


def score(repo, sha, task, patch, gold_files, gold_fns):
    if not patch:
        return {"attempted": False, "file_hit": False, "function_hit": False,
                "exact_match": False, "file": None, "method": None,
                "applied": False, "status": "unparseable"}
    pf = str(patch.get("file", "")).strip().strip('"')
    base = os.path.basename(pf)
    gold_bases = [os.path.basename(g) for g in gold_files]
    file_hit = base in gold_bases
    fn_hit, method, exact, applied = False, None, False, False
    if file_hit:
        gpath = next(g for g in gold_files if os.path.basename(g) == base)
        src = file_at(repo, sha, gpath) or ""
        search, replace = patch.get("_search", ""), patch.get("_replace", "")
        gold_set = set()
        for dotted in gold_fns:
            gold_set.add(dotted)
            gold_set.add(dotted.split(".")[-1])
        try:
            tree = ast.parse(src)
            regions = {d: (n.lineno, n.end_lineno)
                       for d, n, _ in walk_defs(tree)
                       if hasattr(n, "end_lineno")}
        except SyntaxError:
            regions = {}
        pos = src.find(search) if search.strip() else -1
        if pos < 0 and replace.strip():
            pos = src.find(replace)
        if pos >= 0:
            line = src[:pos].count("\n") + 1
            for dotted, (s, e) in regions.items():
                if s <= line <= e and dotted in gold_set:
                    fn_hit, method = True, "region"
                    break
        if not fn_hit and gold_set:
            hit_names = [n for n in gold_set if n in search or n in replace]
            if hit_names:
                fn_hit, method = True, "name-mention"
        _, applied = apply_in_memory(src, search, replace)
        norm = lambda t: "\n".join(l.strip() for l in t.splitlines() if l.strip())
        exact = norm(replace) == norm(gold_added_lines(task, gpath)) \
            if replace.strip() else False
    return {"attempted": bool(base), "file_hit": file_hit,
            "function_hit": bool(fn_hit), "exact_match": bool(exact),
            "file": base or None, "method": method, "applied": applied,
            "status": patch.get("status", "?")}


# ---------------------------------------------------------------------------
# the A/B across 6 repos
# ---------------------------------------------------------------------------
def load_tasks():
    with open(TASKS_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def pct(n, d):
    return f"{n}/{d} ({(100.0 * n / d if d else 0):.0f}%)"


def main():
    tasks = load_tasks()
    missing = sorted({t["repo"] for t in tasks} - set(REPOS))
    if missing:
        print(f"[config] repos not in REPOS map: {missing} — aborting")
        return 1
    health_ok = health()
    mode = "teacher"
    if not health_ok:
        print("[relay] :8201 down — re-establishing socat relay on Lappy...")
        health_ok = establish_relay()
        mode = "teacher" if health_ok else "nav-only"
        print(f"[relay] health after fix: {health_ok} -> mode={mode}")
    rows = []
    t_all = time.time()
    with open(RESULTS_PATH, "w", encoding="utf-8") as res:
        for i, task in enumerate(tasks, 1):
            instance = task["instance_id"]
            rcfg = REPOS[task["repo"]]
            repo = os.path.join(REPO_DIR, rcfg["dir"])
            sha = task["base_commit"]
            t0 = time.time()
            checkout(repo, sha)
            seed = mine_seed(repo, sha, rcfg)
            nav = navigate(task["problem_statement"], seed, rcfg)
            nav["instance_id"] = instance
            gold_files, gold_fns, _per = gold_from_patch(repo, sha, task)
            nav_bases = {os.path.basename(f) for f in nav["predicted_files"]}
            gold_bases = {os.path.basename(g) for g in gold_files}
            nav_file_hit = bool(nav_bases & gold_bases)
            nav_fn_hit = bool(
                {f.split(".")[-1] for f in nav["predicted_functions"]}
                & {d.split(".")[-1] for d in gold_fns})
            for arm in ("mortar", "alone"):
                if mode == "teacher":
                    patch = solve(repo, sha, task, nav, rcfg, arm)
                    s = score(repo, sha, task, patch, gold_files, gold_fns)
                else:
                    s = {"attempted": False, "file_hit": False,
                         "function_hit": False, "exact_match": False,
                         "file": None, "method": None, "applied": False,
                         "status": "nav-only-mode"}
                rec = {
                    "instance_id": instance, "repo": task["repo"],
                    "base_commit": sha, "arm": arm, "mode": mode,
                    "nav": {"predicted_files": nav["predicted_files"],
                            "predicted_functions": nav["predicted_functions"],
                            "top_k": nav["top_k"],
                            "candidates": nav["candidates"][:TOP_K],
                            "file_hit": nav_file_hit,
                            "function_hit": nav_fn_hit,
                            "nav_only_file_win": nav_file_hit and not s["file_hit"]},
                    "solver": s,
                    "gold": {"files": gold_files, "functions": gold_fns},
                    "wall_patches": nav.get("wall_patches",
                                            len(seed["patches"])),
                }
                rows.append(rec)
                res.write(json.dumps(rec, ensure_ascii=False) + "\n")
                res.flush()
                print(f"[{i}/23 {instance}/{arm}] file={s['file']}"
                      f" F={int(s['file_hit'])} FN={int(s['function_hit'])}"
                      f" EX={int(s['exact_match'])} method={s['method']}"
                      f" navF={int(nav_file_hit)} navFN={int(nav_fn_hit)}"
                      f" [{time.time() - t0:.0f}s]", flush=True)

    # summary
    n = len(tasks)
    repos = []
    for r in tasks:
        if r["repo"] not in repos:
            repos.append(r["repo"])
    print("\n=== per-repo breakdown (solver F/FN/EX, mortar | alone) ===")
    for r in repos:
        rs = [x for x in rows if x["repo"] == r]
        k = len(rs) // 2
        line = f"{r.split('/')[-1]:<14} n={k}  "
        for arm in ("mortar", "alone"):
            arm_r = [x["solver"] for x in rs if x["arm"] == arm]
            line += f"{arm} F={pct(sum(x['file_hit'] for x in arm_r), k)}" \
                    f" FN={pct(sum(x['function_hit'] for x in arm_r), k)}" \
                    f" EX={pct(sum(x['exact_match'] for x in arm_r), k)}  "
        line += f"navF={pct(sum(x['nav']['file_hit'] for x in rs if x['arm'] == 'mortar'), k)}"
        print(line)
    print("\n=== overall ===")
    for label, key in (("FILE-HIT", "file_hit"), ("FN-HIT", "function_hit"),
                       ("EXACT", "exact_match")):
        m = sum(1 for r in rows if r["arm"] == "mortar" and r["solver"][key])
        a = sum(1 for r in rows if r["arm"] == "alone" and r["solver"][key])
        print(f"sol {label:<8} mortar {pct(m, n)}  alone {pct(a, n)}  DELTA {m - a:+d}")
    mf = sum(1 for r in rows if r["arm"] == "mortar" and r["nav"]["file_hit"])
    mfn = sum(1 for r in rows if r["arm"] == "mortar" and r["nav"]["function_hit"])
    wins = sum(1 for r in rows if r["arm"] == "mortar"
               and r["nav"]["nav_only_file_win"])
    print(f"nav FILE-HIT mortar {pct(mf, n)}   nav FN-HIT mortar {pct(mfn, n)}"
          f"   nav-only-file-wins (nav right where solver-alone wrong) {wins}/{n}")
    print(f"\nHONEST CEILING: Qwen4 training knowledge may saturate file-hit on "
          f"popular repos ({', '.join(k.split('/')[-1] for k in repos)}); the "
          f"discriminating metrics are fn-hit and the NAVIGATION-ONLY file-hit "
          f"where the solver is wrong ({wins} nav-only wins).")
    if mode == "nav-only":
        print("MODE = NAV-ONLY: solver unreachable; arms recorded as not attempted.")
    print(f"[elapsed] {time.time() - t_all:.0f}s  [results] {RESULTS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
