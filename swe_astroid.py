"""MORTAR Tier-B SWE experiment — 5 real SWE-bench astroid tasks, A/B scored.

Tasks: data/swebench_lite_tasks.jsonl (astroid-1196/1268/1333/1866/1978), each
with problem_statement + gold_patch. The astroid clone at swe_repos/astroid is
parked at each task's base_commit with read-only `git checkout <sha>` (the task
state); all file content is read via `git show sha:path` — zero repo mutation,
patches are applied TEXT-ONLY in memory.

Per task:
  1. checkout base_commit, mine the repo source BLIND (no test/gold patches):
     module docstrings, class defs, and every function (nested included) as its
     own wall patch — name / args / docstring clauses / module / class context.
  2. rebuild the wall (agents/astroid-swe.seed.json + .sqlite — the wall staging
     artifact this experiment owns) from that base-commit state.
  3. navigate: BM25 top-K over the wall, object-anchored (a query content word
     must anchor the candidate's object region), deterministic → predicted
     files + functions.
  4. THE TEACHER: Qwen4 :8201 (model "qwen4", temp 0) with problem_statement +
     predicted files' relevant code (cap 200 lines) → fix as JSON
     {file, search_lines, replace_lines}, parsed + applied in memory only.
  5. SCORE vs gold: file-hit (patch file ∈ gold files), function-hit (patch
     region lands in a gold function of the base file, or names one), and
     exact-match honesty (normalized replace == normalized gold added lines).
Arms: mortar (navigation-hinted) vs alone (same Qwen4, no navigation —
problem_statement + repo README only). Deterministic: temp 0.

Run: python swe_astroid.py
"""
import ast
import json
import os
import re
import subprocess
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS_PATH = os.path.join(HERE, "data", "swebench_lite_tasks.jsonl")
REPO = os.path.join(HERE, "swe_repos", "astroid")
WALL_SEED = os.path.join(HERE, "agents", "astroid-swe.seed.json")
RESULTS_PATH = os.path.join(HERE, "data", "astroid_results.jsonl")
QWEN4_BASE = "http://127.0.0.1:8201/v1"
QWEN4_MODEL = "qwen4"
MAX_TOKENS = 6000        # non-thinking teacher: headroom for patch JSON only
TEMPERATURE = 0
CHAT_TIMEOUT = 900       # 35B MoE on the 3060 — cold load + generation is slow
# Request-level teacher config (no server/model flag edits): the thinking-mode
# probes burned 15k+ reasoning tokens per call and truncated before any JSON;
# the uniform non-thinking teacher answers in ~1-3 min and parses cleanly.
TEACHER_KWARGS = {"chat_template_kwargs": {"enable_thinking": False}}
CODE_CAP = 200           # cap on predicted-file code lines shown to the teacher
TOP_K = 10               # BM25 top-K candidates, object-anchored
README_CAP = 120

STOPWORDS = {"the", "is", "are", "needs", "due", "some", "for", "with", "and",
             "soon", "my", "has", "been", "again", "all", "off", "out", "it",
             "on", "in", "of", "a", "an", "how", "do", "i", "what", "this",
             "that", "when", "while", "should", "would", "instead", "just",
             "not", "but", "was", "were", "get", "have", "had"}
WALL_STOP = {"astroid", "init", "py", "init", "true", "false", "none", "self"}


# ---------------------------------------------------------------------------
# read-only git lanes (the only repo interaction; checkout parks task state)
# ---------------------------------------------------------------------------
def git(*args):
    out = subprocess.run(
        ["git", "-C", REPO] + list(args), capture_output=True, encoding="utf-8",
        errors="replace",
    )
    return out.returncode, out.stdout, out.stderr


def checkout(sha):
    rc, out, err = git("checkout", "-q", sha)
    if rc != 0:
        raise RuntimeError(f"checkout {sha}: {err.strip()}")
    return rc, out, err


def file_at(sha, path):
    """Read-only `git show sha:path` — returns (text|None)."""
    rc, out, _ = git("show", f"{sha}:{path}")
    return out if rc == 0 else None


def py_files_at(sha, prefix="astroid/"):
    rc, out, _ = git("ls-tree", "-r", "--name-only", sha, "--", prefix)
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
        args = ast.unparse(node.args) if hasattr(node.args, "args") else ""
        # ast.unparse on arguments is not directly supported; rebuild from parts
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


def mine_seed(sha):
    """Blind mine of the repo source at base_commit → wall seed.

    Module docstrings + class defs + every function as its own patch with
    name/args/docstring clauses. No test/gold knowledge enters here."""
    patches = []
    for path in py_files_at(sha):
        src = file_at(sha, path)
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
            if len(w) > 2 and w not in WALL_STOP and w not in mod_kws:
                mod_kws.append(w)
        # module patch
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
        # class + function patches (nested included, function granularity)
        for dotted, node, cls in walk_defs(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # class patch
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
    return {"domain": "astroid-swe", "mined_by": "swe_astroid", "patches": patches}


def build_wall(seed):
    """Deterministic rebuild of the astroid-swe wall from the seed."""
    import mortar
    with open(WALL_SEED, "w", encoding="utf-8") as f:
        json.dump(seed, f, indent=1, ensure_ascii=False)
    for attempt in range(3):  # Windows sqlite file-lock retry
        try:
            return mortar.build_agent_wall(WALL_SEED)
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


def navigate(problem, seed):
    """BM25 top-K with the object-anchor, over this task's wall. Deterministic
    (FTS5 rank, then object name tiebreak). Returns predicted files/functions."""
    import mortar
    wall_path, n = build_wall(seed)
    con = mortar.open_wall(wall_path)
    terms = query_terms(problem)
    if not terms:
        return {"predicted_files": [], "predicted_functions": [],
                "candidates": [], "top_k": 0}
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
    predicted_files, predicted_functions = [], []
    for _rank, obj, doc in cands:
        for m in re.findall(r"(astroid/[a-z0-9_/]+\.py)", doc):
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
    }


def predicted_code(sha, nav):
    """The predicted files' relevant code (cap 200 lines total): predicted
    function regions first, then module head to fill the cap."""
    files = nav["predicted_files"]
    fns = nav["predicted_functions"]
    if not files:
        return "[no predicted files] astroid package modules:\n" + "\n".join(
            py_files_at(sha)[:40])
    parts, used = [], 0
    for path in files:
        src = file_at(sha, path)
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
# the teacher — Qwen4 :8201
# ---------------------------------------------------------------------------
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
    """The teacher is a reasoning model that often emits literal newlines
    inside JSON string values (invalid strict JSON). After the strict parse
    fails, salvage the three fields with an escape-aware scanner that allows
    raw newlines inside the string spans. Deterministic."""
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


def solve(task, sha, nav, arm):
    """THE TEACHER. mortar arm: problem + predicted code + likely-locations.
    alone arm: problem + repo README only. Returns the patch dict, text-only."""
    problem = task["problem_statement"]
    if arm == "mortar":
        code = predicted_code(sha, nav)
        locs = ""
        if nav["predicted_files"]:
            locs = "\nLIKELY LOCATIONS (retrieval-predicted): " + ", ".join(
                nav["predicted_files"]) + \
                (f" — functions: {', '.join(nav['predicted_functions'][:4])}"
                 if nav["predicted_functions"] else "")
        prompt = (
            "You are fixing an issue in the astroid Python repository.\n\n"
            f"ISSUE:\n{problem}\n\n"
            "RELEVANT CODE (as it stands at this commit):\n"
            f"{code}\n"
            f"{locs}\n\n"
            "Respond with ONLY one JSON object, no prose, no fences:\n"
            '{"file": "<path>", "search_lines": "<exact lines from the file '
            'to replace>", "replace_lines": "<the replacement code>"}\n'
        )
    else:
        readme = file_at(sha, "README.rst") or ""
        readme = "\n".join(readme.splitlines()[:README_CAP])
        prompt = (
            "You are fixing an issue in the astroid Python repository.\n\n"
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


def gold_from_patch(task, sha):
    """Scoring-side gold: files from diff headers, functions by mapping each
    hunk's old-file region onto the base file's ast function regions."""
    gp = task["gold_patch"]
    files = re.findall(r"^diff --git a/(.*) b/", gp, re.M)
    per_file = {}
    for m in re.finditer(r"^diff --git a/(.*) b/(.*)$", gp, re.M):
        path = m.group(2)
        body = gp[m.end():]
        nxt = re.search(r"^diff --git ", body, re.M)
        hunks = [(int(a), int(b or 1))
                 for a, b, _c, _d, _ctx in HUNK_RE.findall(
                     body[:nxt.start() if nxt else None])]
        per_file[path] = hunks
    gold_fns = []
    for path, hunks in per_file.items():
        src = file_at(sha, path)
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
    """The gold patch's added lines for one file, normalized (for exact-match
    honesty)."""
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


def score(task, sha, patch, gold_files, gold_fns):
    if not patch:
        return {"attempted": False, "file_hit": False, "function_hit": False,
                "exact_match": False, "file": None, "method": None,
                "applied": False}
    pf = str(patch.get("file", "")).strip().strip('"')
    base = os.path.basename(pf)
    gold_bases = [os.path.basename(g) for g in gold_files]
    file_hit = base in gold_bases
    fn_hit, method, exact, applied = False, None, False, False
    if file_hit:
        gpath = next(g for g in gold_files if os.path.basename(g) == base)
        src = file_at(sha, gpath) or ""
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
            "file": base or None, "method": method, "applied": applied}


# ---------------------------------------------------------------------------
# the A/B
# ---------------------------------------------------------------------------
def load_tasks():
    with open(TASKS_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def pct(n, d):
    return f"{n}/{d} ({(100.0 * n / d if d else 0):.0f}%)"


def main():
    tasks = load_tasks()
    rows = []
    with open(RESULTS_PATH, "w", encoding="utf-8") as res:
        for task in tasks:
            sha = task["base_commit"]
            instance = task["instance_id"]
            checkout(sha)
            seed = mine_seed(sha)
            nav = navigate(task["problem_statement"], seed)
            gold_files, gold_fns, _per = gold_from_patch(task, sha)
            nav_file_hit = bool({os.path.basename(f) for f in nav["predicted_files"]}
                                & {os.path.basename(g) for g in gold_files})
            nav_fn_hit = bool({f.split(".")[-1] for f in nav["predicted_functions"]}
                              & {d.split(".")[-1] for d in gold_fns})
            for arm in ("mortar", "alone"):
                patch = solve(task, sha, nav, arm)
                s = score(task, sha, patch, gold_files, gold_fns)
                rec = {
                    "instance_id": instance, "base_commit": sha, "arm": arm,
                    "mode": "teacher",
                    "nav": {"predicted_files": nav["predicted_files"],
                            "predicted_functions": nav["predicted_functions"],
                            "top_k": nav["top_k"],
                            "candidates": nav["candidates"][:TOP_K],
                            "file_hit": nav_file_hit,
                            "function_hit": nav_fn_hit},
                    "solver": s,
                    "gold": {"files": gold_files, "functions": gold_fns},
                    "wall_patches": len(seed["patches"]),
                }
                rows.append(rec)
                res.write(json.dumps(rec, ensure_ascii=False) + "\n")
                res.flush()
                print(f"[{instance}/{arm}] file={s['file']} F={int(s['file_hit'])}"
                      f" FN={int(s['function_hit'])} EX={int(s['exact_match'])}"
                      f" method={s['method']}")

    print()
    print("task                    gold-file                        mortar F/FN/EX   alone F/FN/EX")
    by = {}
    for r in rows:
        by.setdefault(r["instance_id"], {})[r["arm"]] = r
    for instance, arms in by.items():
        m, a = arms["mortar"], arms["alone"]
        g = ",".join(os.path.basename(f) for f in m["gold"]["files"])
        print(f"{instance:<24}{g:<32} nav F{int(m['nav']['file_hit'])}FN{'Y' if m['nav']['function_hit'] else '-'} "
              f"sol F{int(m['solver']['file_hit'])}FN{int(m['solver']['function_hit'])}EX{int(m['solver']['exact_match'])} | "
              f"sol F{int(a['solver']['file_hit'])}FN{int(a['solver']['function_hit'])}EX{int(a['solver']['exact_match'])}")

    print()
    n = len(tasks)
    for label, key in (("FILE-HIT", "file_hit"), ("FN-HIT", "function_hit"),
                       ("EXACT", "exact_match")):
        m = sum(1 for r in rows if r["arm"] == "mortar" and r["solver"][key])
        a = sum(1 for r in rows if r["arm"] == "alone" and r["solver"][key])
        print(f"sol {label:<8} mortar {pct(m, n)}  alone {pct(a, n)}  DELTA {m - a:+d}")
    mf = sum(1 for r in rows if r["arm"] == "mortar" and r["nav"]["file_hit"])
    mfn = sum(1 for r in rows if r["arm"] == "mortar" and r["nav"]["function_hit"])
    print(f"nav FILE-HIT mortar {pct(mf, n)}   nav FN-HIT mortar {pct(mfn, n)}")
    print(f"[results] {RESULTS_PATH}")


if __name__ == "__main__":
    main()
