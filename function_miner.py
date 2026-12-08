"""MORTAR function miner — function-granularity patches from a python repo state.

The module walls (swe-mortar, git) key on module stems, so navigation can only
name a function when its humanized name collides with a stem — the measured
4/12 function-hit ceiling. This miner goes one level down: every TOP-LEVEL
def/class in a repo's .py files becomes its own wall patch, keyed on the
addressable address Tier A's scoring expects (gold_functions are top-level
names, so the object's suffix IS the prediction):

  object    = "modname.funcname" (dotted; class defs key "mod.ClassName")
  action    = the dominant verb — the name's own verb tokens first, then the
              docstring first line (miner's closed VERBS enum + a function-name
              supplement; "use" fallback, miner convention)
  keywords  = [funcname, name parts, module, module parts, file path, stem,
               argument names (>=3 chars)]  +  v2: up to 8 BODY identifiers —
               string-literal tokens (URLs, JSON keys, log/print text),
               assigned names, called names, nested def/class names,
               referenced loads, raised exceptions, decorator names, imported
               modules the body exercises — ranked by the wall's own BM25 law
               (idf x tf-saturation) with a graded prose prior: the more often
               the repo's own docstrings say a token, the closer it sits to
               full keyword weight, because issues are written in prose and
               rare-boilerplate call names never collide with one. Docstrings
               themselves are prose, never keywords (v1 carries them as
               signposts; a docstring that quotes an ask must not become a
               collision word). Python-reserved words and English filler never
               enter. THESE keywords are what BM25 matches and what the
               object-anchor region holds.
  signposts = [docstring summary clause, args/returns clause, one body-informed
               clause (raises / key calls / class methods)]

Honest gap: a def with NO docstring AND an uninformative name (no verb stem, no
name parts, boilerplate/short) is SKIPPED and counted — the wall refuses to
guess at code it cannot describe.

Repos:
  python function_miner.py              # mortar's own source (the Tier-A control)
                                        # -> agents/swe-fn.seed.json + wall, then
                                        # the navigation A/B and the bench gate
  python function_miner.py --repo swe_repos/astroid --demo
                                        # mine any repo at its parked HEAD; the
                                        # demo wall builds in a temp dir, nothing
                                        # is written into agents/
"""
from __future__ import annotations

import argparse
import ast
import builtins
import collections
import contextlib
import io
import json
import keyword
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mortar as engine          # read-only engine use: build_agent_wall
import miner as mminer           # read-only conventions: VERBS, verb_stem, humanize,
                                 # doc_clauses, strip_markup, action_keywords_for
import swe_harness               # read-only Tier A: navigate, anchor_ok, map_object,
                                 # top_level_names, file_at, load_tasks, MAX_PRED_FILES

FN_DOMAIN = "swe-fn"
SEED_PATH = os.path.join(HERE, "agents", "swe-fn.seed.json")
FILE_CAP = 1500                  # corpus bound (miner.py convention)
KEYWORD_CAP = 20                 # 12 v1 name/module/args keywords + up to 8 body
BODY_KW_CAP = 8                  # v2: body identifiers per patch (the BM25 diet)
BODY_CAND_CAP = 64               # v2 pass-1 candidate bound before the df ranking
PROSE_FLOOR = 0.15               # v2 prior floor: a pure-code token (never in
                                 # the repo's prose) keeps this much weight
PROSE_HALF = 2.0                 # v2 prior: prose occurrences that halve the gap
                                 # to full weight (tf/(tf+2) graded curve)
SIGNPOST_CAP = 3                 # summary + args/returns + body-informed
MIN_KW_LEN = 3                   # junk keywords (single letters) never enter a wall

# Pure-python-reserved words never become keywords (the v2 body-identifier law):
# the language's own vocabulary — keywords, soft keywords, builtins, and the
# self/cls receiver. `except Exception` and `: dict` annotations are code
# boilerplate, not issue vocabulary.
PY_RESERVED = ({k.lower() for k in keyword.kwlist}
               | {k.lower() for k in getattr(keyword, "softkwlist", [])}
               | {k.lower() for k in dir(builtins) if not k.startswith("_")}
               | {"self", "cls"})
# English filler that prose strings (docstrings, log lines, JSON text) carry but
# no issue collides on — the string-literal bucket's own stopword law.
STRING_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "for", "with", "without",
    "that", "this", "these", "those", "is", "are", "was", "were", "be", "been",
    "being", "it", "its", "as", "at", "by", "in", "on", "into", "from", "over",
    "when", "then", "than", "so", "if", "not", "no", "nor", "but", "we", "our",
    "you", "your", "they", "their", "there", "here", "can", "may", "will",
    "must", "should", "would", "do", "does", "did", "has", "have", "had",
    "also", "any", "all", "each", "per", "via", "up", "out", "off", "own",
    "new", "one", "two", "only", "same", "other", "such", "use", "used",
    "using", "non", "never", "every", "after", "before", "still",
    "even", "now", "yet", "his", "her", "him", "them",
}

# Function-name verb supplement: identifiers whose verb is real but missing from
# miner's prose lexicon. Still a closed enum — no open-ended verb guessing.
FN_VERBS = set("""
compose stitch cluster project route detect decode tokenize mine infer resolve
answer dispatch cue thread span emit feed record replay score select interleave
annotate govern carry probe reconstruct sync align prune seed
""".split())
LEXICON = mminer.VERBS | FN_VERBS

# Boilerplate names that tell us nothing on their own (with no docstring either).
GENERIC_NAMES = {
    "main", "misc", "util", "utils", "helper", "helpers", "common", "core",
    "base", "test", "tests", "init", "setup", "teardown", "app", "run", "cli",
}

_CAMEL1 = re.compile(r"([A-Z]+)([A-Z][a-z])")
_CAMEL2 = re.compile(r"([a-z0-9])([A-Z])")


# ---------------------------------------------------------------------------
# name / verb shaping (miner conventions)
# ---------------------------------------------------------------------------
def name_parts(name):
    """CarryGovernor -> [carry, governor]; run_baseline -> [run, baseline]."""
    out = []
    for part in re.split(r"[^A-Za-z0-9]+", name):
        if part:
            out.extend(mminer.humanize(part).split())
    return out


def fn_verb_stem(tok):
    """miner.verb_stem over the joined lexicon (prose VERBS + FN_VERBS)."""
    if tok in LEXICON:
        return tok
    tried = []
    for suf in ("s", "es", "ed", "ing"):
        if tok.endswith(suf) and len(tok) > len(suf) + 2:
            stem = tok[:-len(suf)]
            tried += [stem, stem + "e"]
            if stem.endswith(stem[-1] * 2):
                tried += [stem[:-1], stem[:-1] + "e"]
    for cand in tried:
        if cand in LEXICON:
            return cand
    return None


def is_informative(name):
    """The name alone carries signal: a verb stem, >=2 name parts, or a real
    (non-boilerplate, non-truncated) identifier."""
    parts = name_parts(name)
    if any(fn_verb_stem(p) for p in parts):
        return True
    if len(parts) >= 2:
        return True
    stripped = name.strip("_").lower()
    return len(stripped) >= 4 and stripped not in GENERIC_NAMES


def action_for(name, doc_first_line):
    """Dominant verb: the name's own verb tokens, then the docstring first
    line's first verb, then miner's 'use' fallback."""
    for p in name_parts(name):
        stem = fn_verb_stem(p)
        if stem:
            return stem
    if doc_first_line:
        for tok in re.findall(r"[a-z]+", doc_first_line.lower()):
            stem = fn_verb_stem(tok)
            if stem:
                return stem
    return "use"


# ---------------------------------------------------------------------------
# ast facts -> signposts
# ---------------------------------------------------------------------------
def arg_names(node):
    return [a.arg for a in list(node.args.args) + list(node.args.kwonlyargs)
            if a.arg not in ("self", "cls")]


def _elt_name(e):
    if isinstance(e, ast.Name):
        return e.id
    if isinstance(e, ast.Attribute):
        return e.attr
    return None


def returns_desc(node):
    """Honest return shape from the body (first value-return wins)."""
    if any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(node)):
        return "yields values"
    for n in ast.walk(node):
        if isinstance(n, ast.Return) and n.value is not None:
            v = n.value
            if isinstance(v, ast.Tuple):
                names = [x for x in (_elt_name(e) for e in v.elts[:3]) if x]
                if names:
                    return "returns (" + ", ".join(names) + ")"
                return "returns a tuple"
            if isinstance(v, ast.Constant):
                return f"returns a {type(v.value).__name__}"
            nm = _elt_name(v)
            return f"returns {nm}" if nm else "returns a value"
    return "returns none"


def signature_clause(node, kind="func"):
    """args/returns clause straight off the signature and body; classes report
    their constructor's parameters instead (a class def has no signature)."""
    if kind == "class":
        init = next((s for s in node.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and s.name == "__init__"), None)
        params = arg_names(init) if init else []
        takes = ", ".join(params[:6]) if params else "no arguments"
        if len(params) > 6:
            takes += f" (+{len(params) - 6} more)"
        return f"class; constructor takes {takes}"
    params = arg_names(node)
    takes = ", ".join(params[:6]) if params else "no arguments"
    if len(params) > 6:
        takes += f" (+{len(params) - 6} more)"
    return f"takes {takes}; {returns_desc(node)}"


def body_clause(node, kind, own_name):
    """One body-informed clause: raised exceptions, key calls, class methods."""
    raises, calls = [], []
    for n in ast.walk(node):
        if isinstance(n, ast.Raise):
            e = n.exc
            if isinstance(e, ast.Call) and isinstance(e.func, (ast.Name, ast.Attribute)):
                e = e.func
            if isinstance(e, ast.Name):
                raises.append(e.id)
            elif isinstance(e, ast.Attribute):
                raises.append(e.attr)
            elif isinstance(e, ast.Constant) and isinstance(e.value, str):
                s = e.value.strip()
                if s and len(s) <= 48:
                    raises.append(f"'{s[:48]}'")
        elif isinstance(n, ast.Call):
            f = n.func
            nm = f.id if isinstance(f, ast.Name) else (
                f.attr if isinstance(f, ast.Attribute) else None)
            if nm and len(nm) >= MIN_KW_LEN and nm != own_name:
                calls.append(nm)
    parts = []
    seen = set()

    def add(bucket, cap):
        out = []
        for x in bucket:
            if x not in seen:
                seen.add(x)
                out.append(x)
            if len(out) >= cap:
                break
        return out

    r = add(raises, 3)
    c = add(calls, 5)
    if r:
        parts.append("raises " + ", ".join(r))
    if c:
        parts.append("calls " + ", ".join(c))
    if kind == "class":
        methods = [s.name for s in node.body
                   if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))]
        m = add(methods, 5)
        if m:
            parts.append("defines methods " + ", ".join(m))
    return "; ".join(parts)[:140]


def summary_clause(doc):
    """First informative docstring clause (miner's own shaping); falls back to
    the raw first line when the junk filter eats a terse summary."""
    clauses = mminer.doc_clauses(doc)
    if clauses:
        return clauses[0]
    first = next((ln.strip() for ln in doc.splitlines() if ln.strip()), "")
    first = re.sub(r"\s+", " ", mminer.strip_markup(first)).strip().lower()
    if 3 <= len(first.split()) <= mminer.MAX_WORDS:
        return first.strip(".,;:!?")
    return ""


def module_imports(tree):
    """{bound alias: module root} for every import in the file — read-only
    context telling body-keyword mining which module names the body actually
    exercises (json/random/os stay; never-imported words are code, not modules)."""
    out = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                root = a.name.split(".")[0]
                out[a.asname or root] = root
        elif isinstance(n, ast.ImportFrom) and n.module:
            root = n.module.split(".")[0]
            for a in n.names:
                if a.name != "*":
                    out[a.asname or a.name] = root
    return out


def prose_tokens(tree):
    """The repo's own prose vocabulary, counted: every docstring's significant
    tokens (module, def, class, nested) with their prose frequency — the
    observable issue-language of the repo being mined. Issues are written in
    prose; body identifiers the prose never says are API/boilerplate tokens."""
    out = collections.Counter()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                          ast.ClassDef)):
            doc = ast.get_docstring(n) or ""
            for w in re.findall(r"[A-Za-z][A-Za-z0-9_]*", doc):
                for part in name_parts(w):
                    p = part.strip("_")
                    if (len(p) >= MIN_KW_LEN and p not in PY_RESERVED
                            and p not in STRING_STOP):
                        out[p] += 1
    return out


def prose_weight(ptf):
    """Graded prose prior: PROSE_FLOOR at zero prose occurrences, full weight
    once the repo's own docstrings say the token often enough."""
    return PROSE_FLOOR + (1.0 - PROSE_FLOOR) * ptf / (ptf + PROSE_HALF)


def body_candidates(node, imports):
    """V2 pass 1: the patch's own vocabulary, mined from the BODY — the words
    an issue about this code actually collides with ("Handler" issues say
    ask/audit/http; "Projection" issues say outcome/counterfactual/condition).

    Buckets: string-literal tokens (URLs, JSON keys, log/print text — closest
    to issue language), assigned names, called names, nested def/class names,
    referenced loads (module constants, foreign objects), raised exceptions,
    decorator names, imported modules the body exercises. Snake/camel parts,
    python-reserved words and English filler never enter. Returns (token, tf)
    candidates, tf-ordered, uncapped at BODY_CAND_CAP — pass 2 (the corpus df)
    decides the final 8."""
    buckets = {}
    freq = {}

    def tok(word, bucket):
        for part in name_parts(word):
            p = part.strip("_")
            if len(p) < MIN_KW_LEN or p in PY_RESERVED:
                continue
            buckets.setdefault(bucket, []).append(p)
            freq[p] = freq.get(p, 0) + 1

    def targets(t):
        for sub in ast.walk(t):
            nm = _elt_name(sub) if isinstance(sub, (ast.Name, ast.Attribute)) else None
            if nm:
                tok(nm, "assign")

    # Docstrings are PROSE, not body identifiers — v1 already carries them as
    # signposts, and a docstring that quotes an ask ("how do I commit changes")
    # or names example vocabulary ("Handler issues say ask/audit/http") must
    # never become a collision keyword.
    doc_ids = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            b = getattr(n, "body", [])
            if (b and isinstance(b[0], ast.Expr)
                    and isinstance(b[0].value, ast.Constant)
                    and isinstance(b[0].value.value, str)):
                doc_ids.add(id(b[0].value))

    used_imports = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            if id(n) in doc_ids:
                continue
            for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", n.value):
                if w.lower() not in STRING_STOP:
                    tok(w, "string")
        elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign,
                            ast.For, ast.NamedExpr)):
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    targets(t)
            else:
                targets(n.target)
        elif isinstance(n, ast.With):
            for item in n.items:
                if item.optional_vars is not None:
                    targets(item.optional_vars)
        elif isinstance(n, ast.Call):
            f = n.func
            nm = f.id if isinstance(f, ast.Name) else (
                f.attr if isinstance(f, ast.Attribute) else None)
            if nm:
                tok(nm, "call")
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            tok(n.id, "load")
            if n.id in imports:
                used_imports.add(imports[n.id])
        elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load):
            tok(n.attr, "load")
        elif isinstance(n, ast.Raise):
            e = n.exc
            if isinstance(e, ast.Call) and isinstance(e.func, (ast.Name, ast.Attribute)):
                e = e.func
            if isinstance(e, ast.Name):
                tok(e.id, "raise")
            elif isinstance(e, ast.Attribute):
                tok(e.attr, "raise")
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n is not node:
                tok(n.name, "def")
            for d in n.decorator_list:
                nm = d.id if isinstance(d, ast.Name) else (
                    d.attr if isinstance(d, ast.Attribute) else None)
                if nm:
                    tok(nm, "deco")
    for m in sorted(used_imports):
        tok(m, "import")

    order = ("string", "assign", "call", "def", "load", "raise", "deco", "import")
    pos = {}
    for b in order:
        for i, w in enumerate(buckets.get(b, [])):
            pos.setdefault((b, w), i)

    def rank(w):
        b, i = min((order.index(b), pos[(b, w)]) for b in order if (b, w) in pos)
        return (-freq[w], b, i)

    return [(w, freq[w]) for w in sorted(freq, key=rank)[:BODY_CAND_CAP]]


def rank_body_keywords(patches, prose_tf):
    """V2 pass 2: per-patch body candidates -> the final BODY_KW_CAP keywords,
    scored with the wall's own ranking law — Lucene BM25 idf x tf saturation,
    then the graded prose prior. A token nearly every patch carries (print,
    get, log) scores ~0; a token only this body reaches for tops the cap —
    scaled by how often the repo's own docstrings say it (pure-code boilerplate
    like send_response/makedirs sits at the floor). Ties: higher tf, then
    alphabetical — deterministic."""
    n = len(patches)
    if not n:
        return
    df = {}
    for p in patches:
        for w, _tf in p["_body_cands"]:
            df[w] = df.get(w, 0) + 1
    for p in patches:
        scored = sorted(
            ((math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5)) * tf / (tf + 1.2)
              * prose_weight(prose_tf[w]),
              -tf, w) for w, tf in p["_body_cands"]),
            key=lambda x: (-x[0], x[1], x[2]))
        kws = p["object_keywords"]
        added = 0
        for _s, _tf, w in scored:
            if added >= BODY_KW_CAP or len(kws) >= KEYWORD_CAP:
                break
            if w not in kws:
                kws.append(w)
                added += 1
        del p["_body_cands"]


def object_keywords(name, modname, stem, path, node, kind="func"):
    """v1 keyword shape (name/module/path/args, still capped at 12); the v2
    body identifiers are appended by rank_body_keywords' second pass."""
    kws = [name]
    kws += [p for p in name_parts(name) if len(p) >= MIN_KW_LEN]
    kws += [modname, stem, path]
    kws += [p for p in modname.split(".") if len(p) >= MIN_KW_LEN]
    args_node = node
    if kind == "class":
        args_node = next((s for s in node.body
                          if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))
                          and s.name == "__init__"), None)
    if args_node is not None:
        kws += [a for a in arg_names(args_node) if len(a) >= MIN_KW_LEN]
    out = []
    for k in kws:
        if k and k not in out:
            out.append(k)
        if len(out) >= KEYWORD_CAP - BODY_KW_CAP:
            break
    return out


def make_patch(modname, path, node, imports):
    name = node.name
    doc = ast.get_docstring(node) or ""
    stem = os.path.splitext(os.path.basename(path))[0]
    kind = "class" if isinstance(node, ast.ClassDef) else "func"
    first_line = next((ln.strip() for ln in doc.splitlines() if ln.strip()), "")
    summary = summary_clause(doc) if doc else ""
    signposts = [s for s in (summary, signature_clause(node, kind),
                             body_clause(node, kind, name)) if s][:SIGNPOST_CAP]
    act = action_for(name, first_line)
    return {
        "object": f"{modname}.{name}",
        "object_keywords": object_keywords(name, modname, stem, path, node, kind),
        "action": act,
        "action_keywords": mminer.action_keywords_for(act, signposts or [name]),
        "signposts": signposts,
        "_body_cands": body_candidates(node, imports),   # pass-2 ranked
    }


# ---------------------------------------------------------------------------
# repo walk
# ---------------------------------------------------------------------------
def tracked_py(repo):
    out = subprocess.run(["git", "-C", repo, "ls-files", "*.py"],
                         capture_output=True, encoding="utf-8", errors="replace")
    if out.returncode == 0:
        return sorted(set(l.strip().replace("\\", "/") for l in out.stdout.splitlines()
                          if l.strip().endswith(".py")))
    files = []
    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = sorted(d for d in dirnames
                             if d not in (".git", "__pycache__") and not d.startswith("."))
        for fn in sorted(filenames):
            if fn.endswith(".py"):
                files.append(os.path.relpath(os.path.join(dirpath, fn), repo).replace("\\", "/"))
    return sorted(files)


def modname_of(path):
    parts = path[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1] or ["pkg"]
    return ".".join(parts)


def head_sha(repo):
    out = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"],
                         capture_output=True, encoding="utf-8", errors="replace")
    return out.stdout.strip() if out.returncode == 0 else "(not a git repo)"


def mine_repo(repo, limit=FILE_CAP):
    """Walk the repo's .py files (worktree state), one patch per top-level
    def/class; skip-and-count the no-docstring uninformative gap."""
    files = tracked_py(repo)[:limit]
    stats = {"files": len(files), "parsed": 0, "parse_errors": 0, "defs": 0,
             "docstring_defs": 0, "no_doc_kept": 0, "gap_skipped": 0, "patches": 0}
    patches = []
    prose_tf = collections.Counter()   # repo-wide prose frequency (v2 prior)
    for path in files:
        full = os.path.join(repo, *path.split("/"))
        try:
            with open(full, encoding="utf-8", errors="replace") as f:
                src = f.read()
        except OSError:
            continue
        try:
            tree = ast.parse(src)
        except (SyntaxError, ValueError, MemoryError, RecursionError):
            stats["parse_errors"] += 1
            continue
        stats["parsed"] += 1
        modname = modname_of(path)
        imports = module_imports(tree)
        prose_tf.update(prose_tokens(tree))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            stats["defs"] += 1
            doc = ast.get_docstring(node) or ""
            if doc:
                stats["docstring_defs"] += 1
            elif not is_informative(node.name):
                stats["gap_skipped"] += 1     # the honest no-docstring gap
                continue
            else:
                stats["no_doc_kept"] += 1
            patches.append(make_patch(modname, path, node, imports))
    rank_body_keywords(patches, prose_tf)   # v2 pass 2: df + prose-ranked
    stats["patches"] = len(patches)
    return {"domain": FN_DOMAIN, "mined_by": "function_miner",
            "mined_at_sha": head_sha(repo), "patches": patches}, stats


# ---------------------------------------------------------------------------
# validation — Tier A navigation with the swe-fn wall added to the fleet
# ---------------------------------------------------------------------------
def make_fleet(exclude_fn):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fleet = engine.Fleet()
    if exclude_fn:
        fleet.agents = [a for a in fleet.agents if a.domain != FN_DOMAIN]
    return fleet


def fn_arm(ag, issue):
    """The swe-fn wall as a fleet navigator, mirroring swe_harness.navigate's
    ungated fallback: BM25 top-1 + the V5 object anchor. The dotted object's
    suffix is the predicted function, verified against HEAD's top-level names
    before it is claimed (no unverified function is ever predicted)."""
    r = engine.bm25_search(ag.wall(), issue)
    if not r or not swe_harness.anchor_ok(ag, r[0], r[1], issue):
        return [], []
    obj = r[0]
    fn = obj.rsplit(".", 1)[1] if "." in obj else ""
    if not fn:
        return [], []
    files, _ = swe_harness.map_object(ag, obj)
    fns = []
    for p in files:
        src, _ = swe_harness.file_at("HEAD", p)
        if src and fn in swe_harness.top_level_names(src) and fn not in fns:
            fns.append(fn)
    return (files, fns) if fns else ([], [])


def nav_rows(tasks, fleet, fn_agent):
    """Mortar arm (swe_harness.navigate, unchanged semantics) + the swe-fn arm's
    function predictions when fn_agent is given."""
    swe_harness._FLEET = fleet
    rows = []
    for t in tasks:
        nav = swe_harness.navigate(t["issue"])
        files, fns = list(nav["predicted_files"]), list(nav["predicted_functions"])
        fn_wall = None
        if fn_agent is not None:
            ff, fnn = fn_arm(fn_agent, t["issue"])
            for p in ff:
                if p not in files:
                    files.append(p)
            for n in fnn:
                if n not in fns:
                    fns.append(n)
            fn_wall = fnn[0] if fnn else None
        files = files[:swe_harness.MAX_PRED_FILES]
        fns = fns[:8]
        fhit = sorted(set(os.path.basename(p) for p in files) & set(t["gold_files"]))
        fnhit = sorted(set(fns) & set(t["gold_functions"]))
        rows.append({"id": t["id"], "files": files, "fns": fns,
                     "file_hit": fhit, "fn_hit": fnhit, "fn_wall": fn_wall})
    return rows


def run_bench():
    out = subprocess.run([sys.executable, os.path.join(HERE, "bench.py")],
                         capture_output=True, encoding="utf-8", errors="replace",
                         cwd=HERE)
    line = next((l for l in out.stdout.splitlines() if l.startswith("overall:")), "?")
    return out.returncode, line.strip()


def quarantine(out_path):
    """Admission law failed: pull the swe-fn wall out of the fleet."""
    for p in (out_path, os.path.splitext(out_path)[0] + ".sqlite"):
        if os.path.exists(p):
            os.remove(p)


def build_wall(seed_path):
    for attempt in range(3):                      # Windows file-lock retry
        try:                                      # (swe_harness convention)
            return engine.build_agent_wall(seed_path)
        except PermissionError:
            if attempt == 2:
                raise
            time.sleep(2)


def validate(tasks, seed, out_path):
    print("\n=== validation: Tier A navigation with swe-fn added to the fleet ===\n")
    # Deterministic A/B: the pre-fn fleet is the fleet with no swe-fn artifact at
    # all, so a stale seed from an earlier run is pulled first.
    for p in (out_path, os.path.splitext(out_path)[0] + ".sqlite"):
        if os.path.exists(p):
            os.remove(p)
    fleet = make_fleet(exclude_fn=True)
    before = nav_rows(tasks, fleet, None)

    bench_rc, bench_line = run_bench()
    print(f"[bench before] {bench_line} (exit {bench_rc})")

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)
    wall, n = build_wall(out_path)
    print(f"[wall built] {os.path.basename(wall)} ({n} patches)")
    fn_agent = engine.MortarAgent(out_path)
    after = nav_rows(tasks, fleet, fn_agent)

    fb = sum(1 for r in before if r["fn_hit"])
    fa = sum(1 for r in after if r["fn_hit"])
    flb = sum(1 for r in before if r["file_hit"])
    fla = sum(1 for r in after if r["file_hit"])
    for b, a in zip(before, after):
        mark = "FN +" if (a["fn_hit"] and not b["fn_hit"]) else (
            "FN -" if (b["fn_hit"] and not a["fn_hit"]) else "    ")
        print(f"{a['id']}  file:{','.join(b['file_hit']) or '-':<16}"
              f"  before FN:{','.join(b['fn_hit']) or '-':<18}"
              f"  after FN:{','.join(a['fn_hit']) or '-':<18} {mark}"
              + (f"  [swe-fn wall -> {a['fn_wall']}]" if a["fn_wall"] else ""))
    print(f"\nFN-HIT  before {fb}/{len(tasks)}  ->  after {fa}/{len(tasks)}  "
          f"(delta {fa - fb:+d})")
    print(f"FILE-HIT before {flb}/{len(tasks)}  ->  after {fla}/{len(tasks)}")

    rc2, line2 = run_bench()
    print(f"[bench after ] {line2} (exit {rc2})")
    if rc2 != 0:
        quarantine(out_path)
        rc3, line3 = run_bench()
        print(f"[QUARANTINED] swe-fn regressed the bench — seed + sqlite removed; "
              f"fleet re-benched: {line3} (exit {rc3})")
    else:
        print("[admitted] swe-fn stays in agents/ (bench gate held)")
    return fb, fa


def demo(repo, seed_out):
    """Mine any repo and prove the function wall through the real engine in a
    temp dir — nothing lands in agents/."""
    seed, st = mine_repo(repo)
    os.makedirs(os.path.dirname(seed_out), exist_ok=True)
    with open(seed_out, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)
    wall, n = engine.build_agent_wall(seed_out)
    con = engine.open_wall(wall)
    print(f"[demo wall] {wall} ({n} patches)")
    for ask in ("walk the statements of a module scope",
                "infer the class of a function call node",
                "raise an inference error for a missing name"):
        r = engine.bm25_search(con, ask)
        if r:
            print(f"ask: {ask}\n  -> ({r[0]}, {r[1]}) rank {r[2]:.2f} coverage {r[3]:.2f}")
        else:
            print(f"ask: {ask}\n  -> no wall (honest)")
    con.close()


def main():
    ap = argparse.ArgumentParser(description="MORTAR function miner: top-level defs -> swe-fn wall")
    ap.add_argument("--repo", default=HERE, help="repo root to mine (default: mortar itself)")
    ap.add_argument("--out", default=SEED_PATH, help="seed json path (default agents/swe-fn.seed.json)")
    ap.add_argument("--limit", type=int, default=FILE_CAP, help="max files to mine")
    ap.add_argument("--demo", action="store_true",
                    help="mine + temp-wall demo only; never write agents/ artifacts")
    args = ap.parse_args()
    repo = os.path.abspath(args.repo)

    sha = head_sha(repo)
    seed, st = mine_repo(repo, max(1, args.limit))
    sha_after = head_sha(repo)
    print(f"[miner] repo {repo} @ {sha[:12]}"
          + (" (sha stable through the read)" if sha == sha_after
             else f"  WARNING sha moved mid-read -> {sha_after[:12]}"))
    print(f"[miner] files {st['files']} (parsed {st['parsed']}, {st['parse_errors']} unparseable), "
          f"top-level defs {st['defs']}: {st['docstring_defs']} docstring'd, "
          f"{st['no_doc_kept']} kept on name alone, {st['gap_skipped']} SKIPPED "
          f"(no docstring + uninformative name = the honest gap)")
    print(f"[miner] {st['patches']} function-granularity patches"
          + (f" -> {args.out}" if not args.demo else " (demo — no agents/ artifact written)"))

    if args.demo:
        tmp = tempfile.mkdtemp(prefix="fnwall-")
        try:
            demo(repo, os.path.join(tmp, "demo.seed.json"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return

    ex = next(iter(seed["patches"]), None)
    if ex:
        print(f"[sample] {json.dumps(ex, ensure_ascii=False)}")
    validate(swe_harness.load_tasks(), seed, args.out)


if __name__ == "__main__":
    main()
