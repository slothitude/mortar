"""MORTAR corpus miner — the JDK's own javadoc -> java seed JSON (M3 wall growth).

Corpus is the local JDK source zip (src.zip shipped inside every JDK install):
C:/Program Files/Java/jdk-25.0.2/lib/src.zip. Nothing is downloaded — if no
src.zip exists on this box the miner stops and says so honestly.

Walks the zip (bounded: <= 1200 .java files, java.base priority lanes first —
java/lang (String...), java/util, java/io, java/nio/file, java/text,
java/math, java/time; module-info / package-info skipped), mines the javadoc
blocks (/** ... */) — class docs and method docs — and folds them into mortar
seed patches exactly the way miner.py folds docstrings:

  object    = the documented type, humanized ("ArrayList" -> "array list";
              every javadoc block in the file joins its top-level type)
  action    = the doc's dominant verb (summary line opens with it in JDK
              convention: "Opens a file...", "Compares this string...")
  object_keywords = name parts + key words from the javadoc first sentence
  signposts = the javadoc's own informative sentences: *// line stars and HTML
              stripped, {@code}/{@link} resolved to their prose, @param/
              @return/@throws sections kept as prose with the @-tags dropped,
              lowercased, clause-split, junk filtered

Run:
  python java_miner.py           # mine (default limit 1200) -> agents/java.seed.json
  python java_miner.py --limit 400

The default run then validates end-to-end through the real engine: builds the
wall with mortar.build_agent_wall and runs 5 bm25_search asks, printing each
(object, action, rank, coverage) hit against the engine's BM25_FLOOR law and
the COVERAGE_GATE, plus the stitched wall answer.

Admission: `python bench.py` decides. overall < 90% or a route regression vs
the 75/80 baseline -> the seed + wall move to fixtures/ (quarantined);
otherwise the agent joins the fleet.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mortar as engine   # read-only engine use: build_agent_wall, open_wall, bm25_search, stitch
import miner as pyminer   # read-only reuse: humanize, doc_clauses, is_junk, STOP

CORPUS_PROBES = [
    "C:/Program Files/Java",
    "C:/Program Files/Eclipse Adoptium",
    "C:/Program Files/Microsoft",
    "C:/Program Files/Zulu",
    "C:/Program Files/Amazon Corretto",
    "C:/Program Files (x86)/Java",
]
SEED_PATH = os.path.join(HERE, "agents", "java.seed.json")
DOMAIN = "java"

FILE_CAP = 1200      # corpus bound: never mine more than this many .java files
CLAUSE_CAP = 6       # signposts kept per (object, action) patch (pylib parity)
MIN_CLAUSES = 3      # seed schema: 3+ signposts per patch
KEYWORD_CAP = 8
MIN_KW_LEN = 3       # keyword law: never a 1-2 letter token (the pylib 't navigator' lesson)

# java.base priority lanes, mined first and in this order. The file cap is
# generous enough that all of them fit (1169 files on the found JDK).
PRIORITY_LANES = (
    "java.base/java/lang/",
    "java.base/java/util/",
    "java.base/java/io/",
    "java.base/java/nio/file/",
    "java.base/java/text/",
    "java.base/java/math/",
    "java.base/java/time/",
)
SKIP_FILES = ("module-info.java", "package-info.java")   # not class/method families

# JDK-convention verbs the summary lines open with, on top of the stdlib
# lexicon reused from miner.py.
EXTRA_VERBS = set("""
signal implement override indicate specify represent annotate compute
evaluate instantiate clone obtain block interrupt await synchronize wrap
combine accumulate collect partition delegate traverse atomize compare
""".split())
VERBS = pyminer.VERBS | EXTRA_VERBS


# ---------------------------------------------------------------------------
# Action slots — miner.py's pick_action/verb_stem are bound to its own module
# VERBS, so they are mirrored here against the JDK-extended lexicon.
# ---------------------------------------------------------------------------
def verb_stem(tok):
    """opens -> open, compared -> compare, signalling -> signal; None if not a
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
    """The doc's dominant verb. JDK convention: the summary line opens with the
    verb ("Opens a file...", "Compares this string..."), so clause-initial
    verbs win, then the summary line's other verbs, then corpus-wide
    frequency, then the name's own verb token."""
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
        tok = re.split(r"[^a-z0-9]+", pyminer.humanize(nm))[0]
        stem = verb_stem(tok) or verb_stem(tok.rstrip("s"))
        if stem:
            return stem
    return "use"


def action_keywords_for(action, clauses):
    """The verb plus the inflections the javadoc actually uses. Tokens must be
    clean words — no signature fragments like "delete(path"."""
    stems = {s for s in (action, action.rstrip("e")) if len(s) >= 3}
    toks = Counter(w.strip(".,;:!?()'\"") for c in clauses for w in c.split())
    toks = Counter({w: n for w, n in toks.items() if w.isalpha()})
    kws = [action]
    for w, _ in toks.most_common():
        if len(kws) >= 6:
            break
        if w in kws:
            continue
        if any(w == s or w.startswith(s) for s in stems):
            kws.append(w)
    return kws


# ---------------------------------------------------------------------------
# Corpus hunt — local JDK src.zip only. No downloads, ever.
# ---------------------------------------------------------------------------
def find_src_zip():
    """Bounded probe of the known JDK homes plus a `where java` sibling probe.
    Returns the first src.zip found or None."""
    cands = []
    for root in CORPUS_PROBES:
        if not os.path.isdir(root):
            continue
        for d in sorted(os.listdir(root)):
            base = os.path.join(root, d)
            for sub in ("lib", ""):
                p = os.path.join(base, sub, "src.zip")
                if os.path.isfile(p):
                    cands.append(p)
    try:
        out = subprocess.run(["where", "java"], capture_output=True, text=True,
                             timeout=15).stdout
        for line in out.splitlines():
            java_exe = line.strip()
            if not java_exe.lower().endswith("java.exe"):
                continue
            home = os.path.dirname(os.path.dirname(os.path.abspath(java_exe)))
            for sub in ("lib", ""):
                p = os.path.join(home, sub, "src.zip")
                if os.path.isfile(p):
                    cands.append(p)
    except (OSError, subprocess.SubprocessError):
        pass
    return cands[0] if cands else None


# ---------------------------------------------------------------------------
# Javadoc shaping — HTML + inline tags -> plain prose the stdlib junk filter
# can then judge.
# ---------------------------------------------------------------------------
_TAG = re.compile(r"^@(\w+)\s*(.*)$")
DROP_TAGS = {"see", "since", "author", "serial", "serialfield", "jls", "spec",
             "version", "hidden", "uses", "provides"}          # metadata, not prose
_PROSE_TAGS = {"param", "return", "throws", "exception", "deprecated",
               "apinote", "implspec", "implnote"}               # keep the prose text
_ENTITY = {"&lt;": "<", "&gt;": ">", "&amp;": "&", "&quot;": '"',
           "&apos;": "'", "&#39;": "'", "&nbsp;": " "}


def _link_text(m):
    """{@link pkg.Class#member label} -> the human-readable label (or the
    member/class name when the link has no label)."""
    ref = m.group(1).strip()
    if " " in ref:
        label = ref.split(None, 1)[1].strip()
    else:
        label = ref.split("#", 1)[-1] if "#" in ref else ref.split(".")[-1]
        label = re.sub(r"\(.*$", "", label)
    return " " + label.strip() + " "


def inline_tags(s):
    """Resolve {@code x} / {@link ...} / {@literal x} to their prose text,
    dropping the @-braces themselves (brace-safe for one nesting level)."""
    inner = r"((?:[^{}]|\{[^{}]*\})*)"
    for _ in range(6):
        prev = s
        s = re.sub(r"\{@(?:code|literal|value)\s+" + inner + r"\}", r" \1 ", s)
        s = re.sub(r"\{@link(?:plain)?\s+" + inner + r"\}", _link_text, s)
        s = re.sub(r"\{@inheritDoc\}", " ", s)
        s = re.sub(r"\{@\w+\s+" + inner + r"\}", r" \1 ", s)
        if s == prev:
            break
    return s


def strip_html(s):
    """Block tags to whitespace, <p>/<li> to paragraph/bullet breaks."""
    s = re.sub(r"<p(?:\s[^>]*)?>", "\n\n", s, flags=re.I)
    s = re.sub(r"</?(?:li|ul|ol|blockquote|pre)(?:\s[^>]*)?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^<>]+>", " ", s)
    for k, v in _ENTITY.items():
        s = s.replace(k, v)
    return s


def section_prose(body):
    """One javadoc section -> cleaned prose text."""
    s = strip_html(inline_tags(body))
    s = re.sub(r"[ \t]+", " ", s)
    return "\n".join(ln.strip() for ln in s.splitlines()).strip()


def block_prose(raw):
    """A javadoc block -> prose text. Head prose plus the prose of every kept
    tag section; @param/@throws lose their name/type token, @-tags themselves
    are always dropped (mining contract)."""
    lines = [re.sub(r"^\s*\*\s?", "", ln) for ln in raw.splitlines()]
    chunks, cur, cur_tag = [], [], None
    for ln in lines:
        m = _TAG.match(ln)
        if m and (m.group(1).lower() in DROP_TAGS or m.group(1).lower() in _PROSE_TAGS):
            if cur:
                chunks.append((cur_tag, " ".join(cur)))
                cur, cur_tag = [], None
            cur_tag = m.group(1).lower()
            cur = [m.group(2)] if m.group(2) else []
        elif cur_tag is not None:
            cur.append(ln)
        else:
            cur.append(ln)
    if cur:
        chunks.append((cur_tag, " ".join(cur)))

    out = []
    for tag, body in chunks:
        if tag in DROP_TAGS:
            continue
        if tag in ("param", "throws", "exception"):
            body = body.split(None, 1)[1] if len(body.split(None, 1)) > 1 else ""
        out.append(section_prose(body))
    return "\n\n".join(p for p in out if p)


_TYPE_RE = re.compile(r"\b(?:class|interface|record|enum)\s+([A-Z]\w*)")


def top_type(src):
    """The file's top-level type name, found with all comments stripped so
    javadoc prose mentioning 'interface' cannot fool the matcher."""
    s = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    s = re.sub(r"//[^\n]*", " ", s)
    m = _TYPE_RE.search(s)
    return m.group(1) if m else None


_JAVADOC = re.compile(r"/\*\*(.*?)\*/", re.S)
_KW_WORD = re.compile(r"[a-z][a-z0-9]*")


def object_keywords_for(name, clauses):
    """Name parts first, then key words from the javadoc first sentence —
    never below MIN_KW_LEN, never stopword junk (keyword law)."""
    kws = []
    for w in pyminer.humanize(name).split():
        if len(w) >= MIN_KW_LEN and w not in kws:
            kws.append(w)
    if clauses:
        for w in _KW_WORD.findall(clauses[0]):
            if len(w) < MIN_KW_LEN or w in pyminer.STOP or w in kws:
                continue
            if verb_stem(w):   # verb tokens are action fuel, not object identity
                continue       # (the pylib 'walk' carry-shadow lesson)
            kws.append(w)
            if len(kws) >= KEYWORD_CAP:
                break
    return kws[:KEYWORD_CAP]


# ---------------------------------------------------------------------------
# Mining
# ---------------------------------------------------------------------------
def corpus_files(zf, limit):
    """Priority lanes first (in lane order), then the cap. Bounded by design."""
    names = [n for n in zf.namelist() if n.endswith(".java")
             and not n.endswith(SKIP_FILES)]
    taken, seen = [], set()
    for lane in PRIORITY_LANES:
        for n in sorted(names):
            if n.startswith(lane) and n not in seen:
                seen.add(n)
                taken.append(n)
                if len(taken) >= limit:
                    return taken, len(names)
    return taken, len(names)


def mine(zf, limit):
    files, total = corpus_files(zf, limit)
    patches = {}   # (object, action) -> {"clauses": [...]}
    stats = {"corpus_files": total, "mined": len(files), "blocks": 0,
             "blocks_used": 0, "types": set()}
    t0 = time.perf_counter()

    for zi in files:
        try:
            src = zf.read(zi).decode("utf-8", errors="replace")
        except (KeyError, zipfile.BadZipFile, MemoryError):
            continue
        tname = top_type(src)
        if not tname:
            continue
        stats["types"].add(tname)
        obj = pyminer.humanize(tname)
        if not obj:
            continue
        blocks = _JAVADOC.findall(src)
        stats["blocks"] += len(blocks)
        for raw in blocks:
            clauses = pyminer.doc_clauses(block_prose(raw))
            if len(clauses) < MIN_CLAUSES:
                continue
            stats["blocks_used"] += 1
            act = pick_action(clauses, [tname])
            bucket = patches.setdefault((obj, act), [])
            for c in clauses:
                if len(bucket) >= CLAUSE_CAP:
                    break
                if c not in bucket:
                    bucket.append(c)

    stats["seconds"] = time.perf_counter() - t0
    stats["types"] = len(stats["types"])

    seed_patches = []
    for (obj, act), clauses in sorted(patches.items()):
        if len(clauses) < MIN_CLAUSES:
            continue
        seed_patches.append({
            "object": obj,
            "object_keywords": object_keywords_for(obj, clauses),
            "action": act,
            "action_keywords": action_keywords_for(act, clauses),
            "signposts": clauses,
        })
    seed = {"domain": DOMAIN, "mined_by": "java_miner", "patches": seed_patches}
    stats["patches"] = len(seed_patches)
    return seed, stats


# ---------------------------------------------------------------------------
# Validation — the mined seed through the real engine path
# ---------------------------------------------------------------------------
ASKS = [
    "how do I read a file line by line",
    "sort a list",
    "compare two strings",
    "map a list to another",
    "create a thread",
]


def validate(seed_path):
    t0 = time.perf_counter()
    wall_path, n = engine.build_agent_wall(seed_path)
    print(f"[wall] built {os.path.basename(wall_path)} ({n} patches) "
          f"in {time.perf_counter() - t0:.2f}s")
    con = engine.open_wall(wall_path)
    gate = getattr(engine, "COVERAGE_GATE", None)
    for ask in ASKS:
        hit = engine.bm25_search(con, ask)
        print(f"ask: {ask}")
        if not hit:
            print("  hit: none (honest no-wall)")
            continue
        obj, act, rank, cov = hit[0], hit[1], hit[2], hit[3]
        flags = []
        if rank <= engine.BM25_FLOOR:
            flags.append("below floor")
        else:
            flags.append("ABOVE FLOOR (dubious)")
        if gate is not None:
            ok = cov >= gate or (rank <= engine.BM25_FLOOR and cov >= 0.5)
            flags.append(f"coverage {cov:.2f}")
            flags.append("PASSES gate" if ok else "FAILS gate")
        print(f"  hit: ({obj}, {act}) rank {rank:.2f} cov {cov:.2f} [{', '.join(flags)}]")
        stitched = engine.stitch(con, obj, act)
        print(f"  wall: {stitched}")
    con.close()


def main():
    ap = argparse.ArgumentParser(
        description="MORTAR corpus miner: JDK javadoc -> seed JSON")
    ap.add_argument("--limit", type=int, default=FILE_CAP,
                    help=f"max corpus files to mine (hard cap {FILE_CAP})")
    args = ap.parse_args()
    limit = max(1, min(args.limit, FILE_CAP))

    corpus = find_src_zip()
    if corpus is None:
        print("[miner] NO JDK src.zip found in any known JDK home "
              "(or via `where java`) — corpus miss, nothing mined, "
              "nothing downloaded (the line is busy).")
        sys.exit(1)
    print(f"[miner] corpus {corpus}")

    with zipfile.ZipFile(corpus) as zf:
        seed, st = mine(zf, limit)

    os.makedirs(os.path.dirname(SEED_PATH), exist_ok=True)
    with open(SEED_PATH, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)
    size_mb = os.path.getsize(SEED_PATH) / 1e6

    print(f"[miner] files in corpus {st['corpus_files']}, mined {st['mined']} "
          f"(limit {limit}, java.base priority lanes first, "
          f"{', '.join(SKIP_FILES)} skipped)")
    print(f"[miner] {st['blocks']} javadoc blocks, {st['blocks_used']} with "
          f"3+ informative clauses, {st['types']} documented types")
    print(f"[miner] wrote {SEED_PATH} — {st['patches']} patches, {size_mb:.2f} MB "
          f"in {st['seconds']:.1f}s")

    print("\n=== validation: mined wall through the real engine ===\n")
    validate(SEED_PATH)


if __name__ == "__main__":
    main()
