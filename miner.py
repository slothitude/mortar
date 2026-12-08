"""MORTAR corpus miner — real stdlib text -> seed JSON (M3 wall growth).

Walks the Python 3.13 stdlib at C:/Python313/Lib (bounded: <= 1500 files,
depth <= 3, noise lanes skipped), pulls module/class/function docstrings with
ast, and folds them into mortar seed patches:

  object    = humanized module or class name ("json/decoder" -> "json decoder")
  action    = the docstring's dominant verb (lexicon-counted, name fallback)
  keywords  = name parts + aliases mined out of the docstring itself
  signposts = the docstring's own informative sentences — lowercased,
              clause-split, trailing periods stripped, junk filtered out

Run:
  python miner.py                # mine (default limit 800) -> agents/pylib.seed.json
  python miner.py --limit 300

The default run then validates end-to-end: builds the wall via
mortar.build_agent_wall and runs 5 bm25_search asks, printing each
(object, action, rank) hit against the engine's BM25_FLOOR law, plus the
stitched wall answer so the whole path is proven on real text.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mortar as engine  # read-only engine use: build_agent_wall, bm25_search, stitch

CORPUS_ROOT = os.path.abspath(os.path.join("C:" + os.sep, "Python313", "Lib"))
SEED_PATH = os.path.join(HERE, "agents", "pylib.seed.json")

FILE_CAP = 1500        # corpus bound: never walk more than this many files
DEPTH_CAP = 3          # corpus bound: at most 3 path parts under Lib
SKIP_DIRS = {"test", "idle_test", "__pycache__", "site-packages"}  # noise lanes
DOC_CAP = 20000        # chars of one docstring considered
CLAUSE_CAP = 6         # signposts kept per (object, action) patch
MIN_CLAUSES = 3        # seed schema: 3+ signposts per patch
KEYWORD_CAP = 8
MIN_WORDS, MAX_WORDS = 5, 30   # informative-clause word bounds

# ---------------------------------------------------------------------------
# Verb lexicon — the closed action enum the miner buckets docstrings into.
# ---------------------------------------------------------------------------
VERBS = set("""
return parse open read write convert register load clean close format
encode decode serialize deserialize dump create build make construct
initialize remove delete drop set get fetch retrieve update insert append
extend sort reverse shuffle filter map reduce iterate walk traverse
check validate verify test assert raise handle run execute invoke call
start stop launch spawn kill terminate wait poll notify
compile eval exec import export search find locate match scan replace
strip trim pad join split connect bind send receive listen accept
download upload compress decompress encrypt decrypt hash sign quote escape
normalize render print display show log measure schedule
lock unlock acquire release seek tell flush group zip pack unpack merge
patch apply transform provide support manage configure install represent
determine detect estimate calculate resolve translate refresh expire
perform understand allow ignore contain occur enable disable implement
extend copy move rename yield emit signal trigger resume cancel retry
define declare annotate suspend
""".split())

STOP = set("""a an the this that these those it its they their them he she his her we our you your
i me my us is are was were be been being am do does did done can could may might must shall
should will would and or but if then else when while for from into onto with without within
by at as in on of to up down out over under again further once here there all any both each
few more most other some such no nor not only own same so than too very just also about above
after before below between during through until because who whom whose which what how why where
has have had having get gets got make makes made use uses used using new like well one two three
first last next previous via non per etc eg ie version note see also given value values type
types name names key keys item items object objects data number string bytes list dict set tuple
true false none null default defaults optional required argument arguments parameter parameters
param return returns returning result results function method class instance attribute attributes
example examples code line lines""".split())

# Class names too generic to stand alone as objects ("Error", "Result", ...) —
# they get prefixed with their module so the wall stays keyed and unambiguous.
GENERIC_OBJECTS = {
    "error", "exception", "result", "handler", "base", "wrapper", "iterator",
    "context", "mixin", "case", "suite", "test", "server", "client", "reader",
    "writer", "formatter", "finder", "loader", "parser", "converter", "codec",
}

_JUNK_PHRASES = (
    "copyright", "licensed", "license", "redistribution", "python software foundation",
    "warranty", "free software", "gnu general public", "psf", "for accurate signature",
    "http://", "https://", "www.", "__doc__", "undocumented", "see help(type",
)
_RULER = re.compile(r"^[\s=\-_*+#~.|<>]{4,}$")
_DIRECTIVE = re.compile(r"^:[a-z]+")            # :param x:, :rtype:, ...
_GRID = re.compile(r"[+|]\s*[-=]{2,}")          # RST/ASCII table furniture
_SENT_SPLIT = re.compile(r"(?<=[.!?;:])\s+")
_WORD = re.compile(r"[a-z][a-z0-9'’-]*")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


# ---------------------------------------------------------------------------
# Text shaping
# ---------------------------------------------------------------------------
def humanize(name):
    """JSONDecoder -> "json decoder";  json/decoder -> "json decoder"."""
    s = name.replace("_", " ").replace(".", " ").strip()
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    return " ".join(w.lower() for w in s.split() if w)


def strip_markup(s):
    """Drop RST literal/bold markers and LaTeX-style ``x'' / `x' quotes, keep
    things like __init__ intact."""
    s = s.replace("``", " ").replace("''", " ").replace("`", " ").replace("**", " ")
    s = re.sub(r"(?<!\w)'([^']+)'(?!\w)", r"\1", s)   # 'r' -> r
    return re.sub(r"(\w)'(?=\s|$)", r"\1", s)         # latex `name' -> name


def is_junk(clause):
    """Lowercased clause in, junk verdict out (license heads, RST furniture,
    table grids, directives, identifier soup, stubs like 'Self')."""
    c = clause.strip()
    if not c or _RULER.match(c) or _DIRECTIVE.match(c):
        return True
    if ">>>" in c or c.startswith(("..", "|", "$")):
        return True
    if _GRID.search(c) or c.count("|") >= 2 or re.search(r"[-=]{4,}", c):
        return True
    for bad in _JUNK_PHRASES:
        if bad in c:
            return True
    words = _WORD.findall(c)
    if not (MIN_WORDS <= len(words) <= MAX_WORDS):
        return True
    alnum = re.findall(r"[a-z0-9]", c)
    if alnum and sum(ch.isalpha() for ch in alnum) / len(alnum) < 0.75:
        return True  # table / identifier soup, not prose
    return False


def doc_clauses(doc):
    """Docstring -> ordered informative clauses: lowercased, sentence/clause
    split, trailing punctuation stripped, deduped, junk filtered."""
    doc = doc[:DOC_CAP]
    # keep abbreviations from splitting mid-sentence
    doc = re.sub(r"\be\.g\.", "e.g,", doc)
    doc = re.sub(r"\bi\.e\.", "i.e,", doc)
    doc = re.sub(r"\betc\.", "etc,", doc)

    chunks, buf = [], []
    for raw in doc.splitlines():
        line = raw.strip()
        table_row = line.startswith(("|", "+--", "+==", "===", "---"))
        if not line or table_row:
            if buf:
                chunks.append(" ".join(buf))
                buf = []
            if table_row:
                chunks.append(line)  # emitted alone so the junk filter kills it
            continue
        buf.append(strip_markup(line))
        if re.search(r"[.!?:;]$", line) or len(" ".join(buf)) > 240:
            chunks.append(" ".join(buf))
            buf = []
    if buf:
        chunks.append(" ".join(buf))

    out, seen = [], set()
    for chunk in chunks:
        parts = _SENT_SPLIT.split(chunk)
        merged = []
        for part in parts:
            c = _CONTROL.sub(" ", re.sub(r"\s+", " ", part)).strip()
            c = c.strip(".,;:!?''").strip().lower()
            # fold tiny fragments ("to e.g") into the clause that follows
            if c and len(c.split()) < 3 and merged:
                merged[-1] = merged[-1] + " " + c
            else:
                merged.append(c)
        for c in merged:
            if not c or c in seen or is_junk(c):
                continue
            seen.add(c)
            out.append(c)
    return out


# ---------------------------------------------------------------------------
# Slot mapping: action + keywords
# ---------------------------------------------------------------------------
def verb_stem(tok):
    """performs -> perform, encoded -> encode, writing -> write; None if not a
    lexicon verb."""
    if tok in VERBS:
        return tok
    tried = []
    for suf in ("s", "es", "ed", "ing"):
        if tok.endswith(suf) and len(tok) > len(suf) + 2:
            stem = tok[:-len(suf)]
            tried += [stem, stem + "e"]
            if stem.endswith(stem[-1] * 2):     # running -> runn -> run
                tried += [stem[:-1], stem[:-1] + "e"]
    for cand in tried:
        if cand in VERBS:
            return cand
    return None


def pick_action(clauses, source_names):
    """The docstring's action verb. Stdlib convention: the summary line opens
    with the verb, so clause-initial verbs win, then the summary line's other
    verbs, then corpus-wide frequency, then the name's own verb token."""
    for c in clauses:                       # summary-line leading verbs first
        stem = verb_stem(c.split()[0].strip("'’-"))
        if stem:
            return stem
    if clauses:                             # any verb in the summary line
        for w in clauses[0].split()[1:]:
            stem = verb_stem(w.strip("'’-"))
            if stem:
                return stem
    counts = Counter()                      # corpus-wide frequency fallback
    for c in clauses:
        for w in c.split():
            stem = verb_stem(w.strip("'’-"))
            if stem:
                counts[stem] += 1
    if counts:
        return max(counts.items(), key=lambda kv: kv[1])[0]
    for nm in source_names:                 # the name's own verb token
        tok = re.split(r"[^a-z0-9]+", nm.lower())[0]
        stem = verb_stem(tok) or verb_stem(tok.rstrip("s"))
        if stem:
            return stem
    return "use"


def action_keywords_for(action, clauses):
    """The verb plus the inflections the docstring actually uses."""
    stems = {s for s in (action, action.rstrip("e")) if len(s) >= 3}
    toks = Counter(w.strip(".,;:!?()'\"") for c in clauses for w in c.split())
    kws = [action]
    for w, _ in toks.most_common():
        if len(kws) >= 6:
            break
        if w in kws:
            continue
        if any(w == s or w.startswith(s) for s in stems):
            kws.append(w)
    return kws


def object_aliases(clauses):
    """Words the docstring itself repeats — mined object aliases."""
    toks = Counter(w for c in clauses for w in re.findall(r"[a-z][a-z0-9_]*", c))
    return [w for w, n in toks.most_common(6) if n >= 2 and w not in STOP and w not in VERBS
            and 3 <= len(w) <= 18]


# ---------------------------------------------------------------------------
# Corpus walk + node extraction
# ---------------------------------------------------------------------------
def walk_corpus():
    files = []
    for dirpath, dirnames, filenames in os.walk(CORPUS_ROOT):
        dirnames[:] = sorted(d for d in dirnames
                             if d not in SKIP_DIRS and not d.startswith("."))
        rel = os.path.relpath(dirpath, CORPUS_ROOT)
        depth = 0 if rel == "." else len(rel.split(os.sep))
        if depth >= DEPTH_CAP:
            dirnames[:] = []  # depth law: stop descending
        for fn in sorted(filenames):
            if fn.endswith(".py") and depth + 1 <= DEPTH_CAP:
                files.append(os.path.join(dirpath, fn))
    return files


def module_of(path):
    rel = os.path.relpath(path, CORPUS_ROOT).replace(os.sep, "/")
    parts = rel[:-3].split("/")
    if parts[-1] == "__init__":
        parts = parts[:-1] or ["stdlib"]
    return ".".join(parts)


def extract_nodes(tree, modname):
    """(kind, source name, docstring) for the module, its top-level classes and
    their methods, and its top-level functions. One level deep — nested
    helpers are noise for a phrase wall."""
    nodes = [("module", modname, ast.get_docstring(tree, clean=True))]
    for stmt in tree.body:
        if isinstance(stmt, ast.ClassDef):
            nodes.append(("class", stmt.name, ast.get_docstring(stmt, clean=True)))
            for sub in stmt.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    nodes.append(("method", stmt.name, ast.get_docstring(sub, clean=True)))
        elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            nodes.append(("function", stmt.name, ast.get_docstring(stmt, clean=True)))
    return nodes


def object_for(kind, class_name, modname):
    """Module and its functions key on the module; classes key on the class,
    with generic one-word classes prefixed by their module."""
    if kind in ("class", "method"):
        obj = humanize(class_name.lstrip("_"))
        if obj in GENERIC_OBJECTS:
            obj = (humanize(modname) + " " + obj).strip()
        return obj
    return humanize(modname)


# ---------------------------------------------------------------------------
# Mining
# ---------------------------------------------------------------------------
def mine(limit):
    files = walk_corpus()
    total = len(files)
    files = files[:limit]
    patches = {}   # (object, action) -> {"clauses": [...], "names": [...]}
    parsed = bad = nodes = used = 0

    for path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                src = f.read().lstrip("\ufeff")
            tree = ast.parse(src)
        except (SyntaxError, ValueError, MemoryError, RecursionError):
            bad += 1
            continue
        parsed += 1
        modname = module_of(path)
        for kind, name, doc in extract_nodes(tree, modname):
            if not doc or (kind != "module" and name.startswith("_")):
                continue
            nodes += 1
            clauses = doc_clauses(doc)
            if len(clauses) < MIN_CLAUSES:
                continue  # not enough informative text to pin a wall patch
            used += 1
            obj = object_for(kind, name, modname)
            if not obj:
                continue
            act = pick_action(clauses, [name])
            bucket = patches.setdefault((obj, act), {"clauses": [], "names": []})
            seen = set(bucket["clauses"])
            for c in clauses:
                if len(bucket["clauses"]) >= CLAUSE_CAP:
                    break
                if c not in seen:
                    bucket["clauses"].append(c)
                    seen.add(c)
            if len(bucket["names"]) < 10 and name not in bucket["names"]:
                bucket["names"].append(name)

    seed_patches = []
    for (obj, act), bucket in sorted(patches.items()):
        clauses = bucket["clauses"]
        if len(clauses) < MIN_CLAUSES:
            continue
        kws = []
        for w in obj.split():
            if w not in kws:
                kws.append(w)
        for nm in bucket["names"]:
            for w in humanize(nm).split():
                if w not in kws and w not in STOP:
                    kws.append(w)
        for w in object_aliases(clauses):
            if w not in kws:
                kws.append(w)
        seed_patches.append({
            "object": obj,
            "object_keywords": kws[:KEYWORD_CAP],
            "action": act,
            "action_keywords": action_keywords_for(act, clauses),
            "signposts": clauses,
        })
    stats = {
        "total_files": total, "taken": len(files), "parsed": parsed,
        "unparseable": bad, "docstring_nodes": nodes, "wall_patches_nodes": used,
        "patches": len(seed_patches),
    }
    return {"domain": "pylib", "mined_by": "miner", "patches": seed_patches}, stats


# ---------------------------------------------------------------------------
# Validation — the mined seed through the real engine path
# ---------------------------------------------------------------------------
ASKS = [
    "how do I parse json",
    "open a file for reading",
    "encode bytes to base64",
    "run a command in a subprocess",
    "match a regular expression in a string",
]


def validate(seed_path):
    t0 = time.perf_counter()
    wall_path, n = engine.build_agent_wall(seed_path)
    build_s = time.perf_counter() - t0
    print(f"[wall] built {os.path.basename(wall_path)} ({n} patches) in {build_s:.2f}s")
    con = engine.open_wall(wall_path)
    gate = getattr(engine, "COVERAGE_GATE", None)
    for ask in ASKS:
        hit = engine.bm25_search(con, ask)
        print(f"ask: {ask}")
        if not hit:
            print("  hit: none (honest no-wall)")
            continue
        obj, act, rank = hit[0], hit[1], hit[2]
        cov = hit[3] if len(hit) > 3 else None  # engine grew a coverage gate mid-run
        flags = []
        if rank <= engine.BM25_FLOOR:
            flags.append("below floor")
        else:
            flags.append("ABOVE FLOOR (dubious)")
        if cov is not None:
            flags.append(f"coverage {cov:.2f}")
            if gate is not None:
                ok = cov >= gate or (rank <= engine.BM25_FLOOR and cov >= 0.5)
                flags.append("PASSES gate" if ok else "FAILS gate")
        print(f"  hit: ({obj}, {act}) rank {rank:.2f} [{', '.join(flags)}]")
        stitched = engine.stitch(con, obj, act)
        print(f"  wall: {stitched}")
    con.close()


def main():
    ap = argparse.ArgumentParser(description="MORTAR corpus miner: stdlib docstrings -> seed JSON")
    ap.add_argument("--limit", type=int, default=800,
                    help=f"max corpus files to mine (hard cap {FILE_CAP})")
    args = ap.parse_args()
    limit = max(1, min(args.limit, FILE_CAP))

    seed, st = mine(limit)
    os.makedirs(os.path.dirname(SEED_PATH), exist_ok=True)
    with open(SEED_PATH, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)
    size_mb = os.path.getsize(SEED_PATH) / 1e6

    print(f"[miner] corpus {CORPUS_ROOT}")
    print(f"[miner] files in corpus {st['total_files']}, mined {st['taken']} "
          f"(limit {limit}, depth {DEPTH_CAP}, noise lanes skipped: {', '.join(sorted(SKIP_DIRS))})")
    print(f"[miner] parsed {st['parsed']} files ({st['unparseable']} unparseable), "
          f"{st['docstring_nodes']} docstring nodes, {st['wall_patches_nodes']} pinned")
    print(f"[miner] wrote {SEED_PATH} — {st['patches']} patches, {size_mb:.2f} MB")

    print("\n=== validation: mined wall through the real engine ===\n")
    validate(SEED_PATH)


if __name__ == "__main__":
    main()
