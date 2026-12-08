"""MORTAR second-corpus miner — real Git docs text -> seed JSON (wall #2).

Godot hunt first (C:/Godot, C:/Users/aaron/Godot): those hold engine binaries
only, no .xml/.md doc tree — so this falls back to the guaranteed-local Git
for Windows documentation at
  C:/Program Files/Git/mingw64/share/doc/git-doc/*.adoc
(one asciidoc man page / guide per topic; the shipped .html twins are the
same content and are skipped so nothing is mined twice).

Pattern is miner.py's, adapted to asciidoc (no ast):

  object    = the topic: "git commit" for man pages, the section topic
              ("exploring history") for guides/manuals, lane-prefixed
              ("howto revert a faulty merge", "technical api trace2")
  action    = the doc block's dominant verb (lexicon-counted, git verbs in
              the lexicon: commit/push/pull/fetch/clone/rebase/merge/...)
  keywords  = name parts + doc-alias words mined out of the prose (3-5 each)
  signposts = the doc's own informative sentences — lowercased, clause-split,
              markup stripped, junk filtered (TOC/nav/link/literal-block
              lanes skipped)

Run:
  python godot_miner.py            # mine (bound: 1500 files) -> agents/git.seed.json

The default run validates end-to-end: builds the wall via
mortar.build_agent_wall, then runs 5 bm25_search asks through
mortar.MortarAgent, printing (object, action, rank, coverage) per hit.
"""
from __future__ import annotations

import argparse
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

CORPUS_ROOT = os.path.abspath(os.path.join("C:" + os.sep, "Program Files",
                                           "Git", "mingw64", "share", "doc", "git-doc"))
SEED_PATH = os.path.join(HERE, "agents", "git.seed.json")

FILE_CAP = 1500          # corpus bound: never walk more than this many files
CLAUSE_CAP = 8           # signposts kept per (object, action) patch
MIN_CLAUSES = 3          # seed schema: 3+ signposts per patch
KEYWORD_CAP = 5          # seed schema: 3-5 keywords per slot
MIN_WORDS, MAX_WORDS = 5, 30   # informative-clause word bounds
HEADING_WORDS_MAX = 7    # longer section titles don't become objects
SKIP_DIRS = {"RelNotes"}            # release notes, not topical docs
SKIP_PREFIXES = ("cmds-",)          # git's TOC lanes, links only
SKIP_SECTIONS = {"SYNOPSIS", "SEE ALSO", "GIT"}  # flag soup / link lanes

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
record report explain describe specify include avoid require assume
restore recover roll overwrite stage commit push pull clone rebase bisect
stash tag branch blame diff reset revert checkout prune annotate rewrite
snapshot sync publish pack bundle archive graft pick track synchronize
fork contribute submit review maintain document inspect document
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
example examples code line lines command commands git ref refs""".split())

_JUNK_PHRASES = (
    "copyright", "licensed", "license", "redistribution", "free software",
    "gnu general public", "warranty", "http", "www.", "mailto:", "@",
    "see link", "linkgit:", "footnote", "part of the git", "manual page",
    "content-type", "abstract:", "keywords:", "subject:", "this file is",
    "original authors", "contributed by", "documentation by",
    "as described in",  # half-sentence pointer clauses, no wall value
)
_RULER = re.compile(r"^[\s=\-_*+#~.|<>]{4,}$")
_SENT_SPLIT = re.compile(r"(?<=[.!?;:])\s+")
_WORD = re.compile(r"[a-z][a-z0-9'’-]*")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_UNDERLINE = re.compile(r"^([-~=^+])\1{3,}$")
_FENCE = re.compile(r"^[-]{4,}$|^[-=~]{4,}$")
_PIPES = re.compile(r"[+|]\s*[-=]{2,}")
_GENERIC_HEADINGS = {
    "description", "synopsis", "options", "examples", "configuration",
    "output", "notes", "git", "see also", "name", "bugs", "commands",
    "background", "discussion", "summary", "introduction", "overview",
    "usage", "environment", "details", "data", "syntax", "description of",
    "how it works", "working tree", "specifying ranges", "conventions",
    "table of contents", "abstract", "contributors", "audience",
}
_INLINE = (
    (re.compile(r"linkgit:([\w.-]+)\[\d*\]"), r"\1"),        # linkgit:git-add[1] -> git-add
    (re.compile(r"(?:link|xref):[^,\s\[\]]*\[([^\]]*)\]"), r"\1"),
    (re.compile(r"<[^<>\n]{2,60}>"), " "),                   # <commit> placeholders, emails
    (re.compile(r"``([^`]*)''"), r"\1"),                     # ``quoted''
    (re.compile(r"`([^`]*)`"), r"\1"),                       # `literal`
    (re.compile(r"\*\*([^*]+)\*\*"), r"\1"),                 # **bold**
    (re.compile(r"(?<![\w'’])\*([^*\n]{1,60})\*(?![\w'’])"), r"\1"),   # *bullet/bold*
    (re.compile(r"(?<![\w'’])__([^_\n]{1,60})__(?![\w'’])"), r"\1"),   # __italic__
    (re.compile(r"(?<![\w'’])_([^_\n]{1,60})_(?![\w'’])"), r"\1"),     # _italic_
    (re.compile(r"\+\+([^+]+)\+\+"), r"\1"),
    (re.compile(r"(?<![\w'’])\+([^+\n]{1,60})\+(?![\w'’])"), r"\1"),   # +mono+
    (re.compile(r"footnote:\[[^\]]*\]"), " "),
)
_DIRECTIVE_LINE = re.compile(
    r"^(include::|ifdef::|ifndef::|ifeval::|endif::|ifdef |ifndef |image::|"
    r"\[\[|\[NOTE|\[TIP|\[WARNING|\[CAUTION|\[verse|\[disabled|"
    r"[+.]\s*$|\.[\w ]+$)")   # also asciidoc list-continuation "+" lines
_LIST_BULLET = re.compile(r"^(?:[*+-]\s+|\d+[.)]\s+|\.\s+|[A-Z][.)]\s+)")
_FLAG_LINE = re.compile(r"^--?[\w-]*$")   # bare option tokens, no prose


# ---------------------------------------------------------------------------
# Text shaping
# ---------------------------------------------------------------------------
def humanize(name):
    """git-commit -> "git commit"; MyFirstContribution -> "my first contribution";
    git-commit(1) -> "git commit"."""
    s = re.sub(r"\(\d+\)", " ", name)          # man page "(1)" suffix
    s = s.replace("_", " ").replace("-", " ").replace(".", " ").strip()
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^the\s+", "", s, flags=re.I)
    return " ".join(w.lower() for w in s.split() if w)


def heading_ok(h):
    """Section titles that may become objects. Diff/graph/PGP/tree-sample
    lines and furniture can sit next to a `---` separator line and impersonate
    headings — this is the guard that keeps them out."""
    if not h or len(h) > 60:
        return False
    if any(ch in h for ch in ":;$|_<>=#`\"'@/\\[]*\t?"):
        return False
    if re.search(r"[-~=^+]{4,}", h) or re.search(r"[0-9a-f]{16,}|\d{6,}", h):
        return False
    words = re.findall(r"[A-Za-z]{2,}", h)
    return len(words) >= 2 and sum(len(w) for w in words) >= 5


def strip_markup(line):
    """One asciidoc line -> plain prose text."""
    for rx, repl in _INLINE:
        line = rx.sub(repl, line)
    line = _LIST_BULLET.sub("", line)
    return line.strip()


def is_junk(clause):
    """Lowercased clause in, junk verdict out (link lanes, furniture, code,
    identifier soup, e-mail residue, git man-page footers)."""
    c = clause.strip()
    if not c or _RULER.match(c) or c.startswith(("..", "|", "$", ">")):
        return True
    if ">>>" in c or c.startswith(("[", ":", "--", "- ", "/", "#", "@", "\\", "&")):
        return True
    if _PIPES.search(c) or c.count("|") >= 2 or re.search(r"[-=~^]{4,}", c):
        return True
    if _FLAG_LINE.match(re.sub(r"^git\s+", "", c)):
        return True
    for bad in _JUNK_PHRASES:
        if bad in c:
            return True
    words = _WORD.findall(c)
    if not (MIN_WORDS <= len(words) <= MAX_WORDS):
        return True
    alnum = re.findall(r"[a-z0-9]", c)
    if alnum and sum(ch.isalpha() for ch in alnum) / len(alnum) < 0.75:
        return True  # table / synopsis / identifier soup, not prose
    return False


def block_clauses(lines):
    """Prose lines (already fenced-out) -> informative clauses."""
    chunks, buf = [], []
    for raw in lines:
        line = strip_markup(raw)
        if not line or _DIRECTIVE_LINE.match(line):
            if buf:
                chunks.append(" ".join(buf))
                buf = []
            continue
        buf.append(line)
        if re.search(r"[.!?:;]$", line) or len(" ".join(buf)) > 240:
            chunks.append(" ".join(buf))
            buf = []
    if buf:
        chunks.append(" ".join(buf))

    out, seen = [], set()
    for chunk in chunks:
        for part in _SENT_SPLIT.split(chunk):
            c = _CONTROL.sub(" ", re.sub(r"\s+", " ", part)).strip()
            c = c.strip(".,;:!?*'\"“”").strip().lower()
            # placeholders (<name>) were stripped; heal the seams they left
            c = re.sub(r"\s+([,.;:!?])", r"\1", c)
            c = re.sub(r"\(\s*\)", " ", c)
            c = re.sub(r"\s{2,}", " ", c).strip()
            if c and len(c.split()) < 3:
                continue  # fragments aren't signposts; don't pad the next clause
            if not c or c in seen or is_junk(c):
                continue
            seen.add(c)
            out.append(c)
    return out


# ---------------------------------------------------------------------------
# Slot mapping: action + keywords
# ---------------------------------------------------------------------------
def verb_stem(tok):
    """records -> record, rebased -> rebase, bisecting -> bisect; None if not
    a lexicon verb."""
    if tok in VERBS:
        return tok
    tried = []
    for suf in ("s", "es", "ed", "ing"):
        if tok.endswith(suf) and len(tok) > len(suf) + 2:
            stem = tok[:-len(suf)]
            tried += [stem, stem + "e"]
            if stem.endswith(stem[-1] * 2):
                tried += [stem[:-1], stem[:-1] + "e"]
    for cand in tried:
        if cand in VERBS:
            return cand
    return None


def _tokens(clause):
    return [t for t in re.split(r"[^a-z0-9'-]+", clause) if t]


def pick_action(clauses, source_names):
    """The block's dominant verb: clause-initial verbs win, then any verb in
    the leading clause, then corpus-wide count, then the topic's own words."""
    for c in clauses:
        toks = _tokens(c)
        if toks:
            stem = verb_stem(toks[0].strip("'’-"))
            if stem:
                return stem
    if clauses:
        for w in _tokens(clauses[0])[1:]:
            stem = verb_stem(w.strip("'’-"))
            if stem:
                return stem
    counts = Counter()
    for c in clauses:
        for w in _tokens(c):
            stem = verb_stem(w.strip("'’-"))
            if stem:
                counts[stem] += 1
    if counts:
        return max(counts.items(), key=lambda kv: kv[1])[0]
    for nm in source_names:
        for tok in re.split(r"[^a-z0-9]+", nm.lower()):
            if not tok:
                continue
            stem = verb_stem(tok) or verb_stem(tok.rstrip("s"))
            if stem:
                return stem
    return "use"


def action_keywords_for(action, clauses):
    """Seed schema 3-5: the verb, inflections the prose actually uses, then
    generated inflections to fill the floor."""
    toks = Counter(w.strip(".,;:!?()'\"") for c in clauses for w in c.split())
    stem = action.rstrip("e")
    kws = [action]
    for w, _ in toks.most_common():
        if len(kws) >= KEYWORD_CAP:
            break
        if w in kws:
            continue
        # only true inflection shapes of this verb, not same-prefix bystanders
        if w.startswith(action[:4]) and w.endswith(("s", "ed", "ing")):
            kws.append(w)
    gen = []
    if not action.endswith("s"):
        gen.append(action + "s")
    gen += [stem + "ing", stem + ("ed" if not action.endswith("e") else "d")]
    for w in gen:
        if len(kws) >= KEYWORD_CAP:
            break
        if w not in kws:
            kws.append(w)
    return kws[:KEYWORD_CAP]


def object_aliases(clauses):
    """Words the prose itself repeats — mined object aliases."""
    toks = Counter(w for c in clauses for w in _tokens(c) if "-" not in w)
    return [w for w, n in toks.most_common(8) if n >= 2 and w not in STOP
            and w not in VERBS and 3 <= len(w) <= 18]


def build_object_keywords(obj, extra_names, clauses):
    """Seed schema 3-5: object words, then alias words from the topic's own
    names, then mined aliases from the prose."""
    kws = []
    for w in obj.split():
        if w not in kws:
            kws.append(w)
    for nm in extra_names:
        for w in humanize(nm).split():
            if w not in kws and w not in STOP:
                kws.append(w)
    for w in object_aliases(clauses):
        if len(kws) >= KEYWORD_CAP:
            break
        if w not in kws:
            kws.append(w)
    if len(kws) < 3:  # schema floor: pad with the prose's most common words
        for w, _ in Counter(w for c in clauses for w in _tokens(c)).most_common():
            if len(kws) >= 3:
                break
            if w not in kws and w not in STOP and len(w) >= 3:
                kws.append(w)
    return kws[:KEYWORD_CAP] if len(kws) >= 3 else None


# ---------------------------------------------------------------------------
# Corpus walk + doc parsing
# ---------------------------------------------------------------------------
def walk_corpus():
    files = []
    for dirpath, dirnames, filenames in os.walk(CORPUS_ROOT):
        dirnames[:] = sorted(d for d in dirnames
                             if d not in SKIP_DIRS and not d.startswith("."))
        for fn in sorted(filenames):
            if fn.endswith(".adoc") and not fn.startswith(SKIP_PREFIXES):
                files.append(os.path.join(dirpath, fn))
            if len(files) >= FILE_CAP:
                break
        if len(files) >= FILE_CAP:
            break
    return files


def object_for_file(path):
    """git-commit.adoc -> "git commit"; howto/x.adoc -> "howto x"."""
    rel = os.path.relpath(path, CORPUS_ROOT).replace(os.sep, "/")
    stem = os.path.basename(rel)[:-len(".adoc")]
    parts = rel.split("/")[:-1]
    obj = humanize(stem)
    if parts:
        obj = (humanize(parts[-1]) + " " + obj).strip()
    return obj


_ATX = re.compile(r"^(={1,3})\s+(.+?)\s*$")   # = h1 / == h2 / === h3


def parse_sections(text):
    """Asciidoc text -> [(level, heading, body_lines)], code fences dropped.
    Two heading styles ship in this corpus: git's man pages underline their
    titles (DESCRIPTION\\n----), guides use ATX (= / == / ===)."""
    lines = text.splitlines()
    sections, cur_head, cur_level, body = [], "", 1, []
    fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if not fence and line.strip():
            atx = _ATX.match(line)
            under = len(line.strip()) <= 90 and _UNDERLINE.match(nxt)
            if atx or under:
                if body:
                    sections.append((cur_level, cur_head, body))
                    body = []
                if atx:
                    cur_head, cur_level = atx.group(2), len(atx.group(1))
                else:
                    cur_head = line.strip()
                    cur_level = 2 if nxt.lstrip()[0] == "-" else 3
                i += 2
                continue
        if not line.strip():
            fence = False  # fences end on the blank line after them
            if body:
                sections.append((cur_level, cur_head, body))
                body = []
            i += 1
            continue
        if not fence and _FENCE.match(line.strip()):
            fence = True       # literal/code block: skip everything inside
            if body:
                sections.append((cur_level, cur_head, body))
                body = []
            i += 1
            continue
        body.append(line)
        i += 1
    if body:
        sections.append((cur_level, cur_head, body))
    return sections


def name_clause(sections):
    """The NAME section's summary — the doc's own one-line definition."""
    for level, head, body in sections:
        if head.upper().startswith("NAME"):
            txt = " ".join(strip_markup(l) for l in body)
            if " - " in txt:
                txt = txt.split(" - ", 1)[1]
            return [c for c in block_clauses(txt.splitlines())][:1]
    return []


# ---------------------------------------------------------------------------
# Mining
# ---------------------------------------------------------------------------
def mine():
    files = walk_corpus()
    patches = {}   # (object, action) -> {"clauses": [...], "names": [...]}
    parsed = docs = blocks = used = 0

    for path in files:
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                text = f.read().lstrip("\ufeff")
        except OSError:
            continue
        parsed += 1
        obj_file = object_for_file(path)
        stem = os.path.basename(path)[:-len(".adoc")]
        is_manpage = stem.startswith("git-")
        sections = parse_sections(text)
        summary = name_clause(sections)
        parent = ""
        for level, head, body in sections:
            if level <= 2:
                parent = head.upper()
            if head.upper() in SKIP_SECTIONS or parent in SKIP_SECTIONS:
                continue
            clauses = block_clauses(body)
            if not clauses and head.upper().startswith("NAME") and summary:
                clauses = summary
            if not clauses:
                continue
            blocks += 1
            # man pages key on the command; guides key on their section topic
            obj = obj_file
            if not is_manpage and head and level >= 2 and heading_ok(head):
                h = humanize(head)
                if h and len(h.split()) <= HEADING_WORDS_MAX and h not in _GENERIC_HEADINGS:
                    obj = h
            used += 1
            act = pick_action(clauses, [head, stem])
            if (obj, act) in patches:
                bucket = patches[(obj, act)]
            else:
                bucket = patches.setdefault((obj, act), {"clauses": [], "names": []})
                bucket["clauses"].extend(summary)   # the doc's own definition leads
            seen = set(bucket["clauses"])
            for c in clauses:
                if len(bucket["clauses"]) >= CLAUSE_CAP:
                    break
                if c not in seen:
                    bucket["clauses"].append(c)
                    seen.add(c)
            for nm in ([stem] + ([head] if obj != obj_file and heading_ok(head) else [])):
                if len(bucket["names"]) < 6 and nm not in bucket["names"]:
                    bucket["names"].append(nm)
        if any(s[2] for s in sections):
            docs += 1

    seed_patches = []
    for (obj, act), bucket in sorted(patches.items()):
        clauses = bucket["clauses"]
        if len(clauses) < MIN_CLAUSES:
            continue
        kws = build_object_keywords(obj, bucket["names"], clauses)
        if kws is None:
            continue
        seed_patches.append({
            "object": obj,
            "object_keywords": kws,
            "action": act,
            "action_keywords": action_keywords_for(act, clauses),
            "signposts": clauses,
        })
    stats = {
        "total_files": len(files), "parsed": parsed, "docs_with_prose": docs,
        "prose_blocks": blocks, "blocks_pinned": used, "patches": len(seed_patches),
    }
    return {"domain": "git", "mined_by": "godot_miner", "patches": seed_patches}, stats


# ---------------------------------------------------------------------------
# Validation — the mined seed through the real engine path
# ---------------------------------------------------------------------------
ASKS = [
    "how do I commit changes",
    "create a new branch",
    "rebase commits onto another branch",
    "push commits to a remote",
    "clone a repository",
]


def validate(seed_path):
    t0 = time.perf_counter()
    wall_path, n = engine.build_agent_wall(seed_path)
    build_s = time.perf_counter() - t0
    print(f"[wall] built {os.path.basename(wall_path)} ({n} patches) in {build_s:.2f}s")
    agent = engine.MortarAgent(seed_path)
    con = agent.wall()
    gate = getattr(engine, "COVERAGE_GATE", None)
    for ask in ASKS:
        hit = engine.bm25_search(con, ask)
        print(f"ask: {ask}")
        if not hit:
            print("  hit: none (honest no-wall)")
            continue
        obj, act, rank = hit[0], hit[1], hit[2]
        cov = hit[3]
        flags = []
        if rank <= engine.BM25_FLOOR:
            flags.append("below floor")
        else:
            flags.append("ABOVE FLOOR (dubious)")
        flags.append(f"coverage {cov:.2f}")
        if gate is not None:
            ok = cov >= gate or (rank <= engine.BM25_FLOOR and cov >= 0.5)
            flags.append("PASSES gate" if ok else "FAILS gate")
        dec = agent.decide(ask)
        print(f"  hit: ({obj}, {act}) rank {rank:.2f} [{', '.join(flags)}]")
        print(f"  decider: {dec}")
        stitched = engine.stitch(con, obj, act)
        print(f"  wall: {(stitched or '')[:180]}")
    con.close()


def main():
    global FILE_CAP
    ap = argparse.ArgumentParser(
        description="MORTAR corpus miner: Git docs asciidoc -> seed JSON")
    ap.add_argument("--limit", type=int, default=FILE_CAP,
                    help=f"max corpus files to mine (hard cap {FILE_CAP})")
    args = ap.parse_args()

    FILE_CAP = max(1, min(args.limit, FILE_CAP))
    seed, st = mine()

    os.makedirs(os.path.dirname(SEED_PATH), exist_ok=True)
    with open(SEED_PATH, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)
    size_mb = os.path.getsize(SEED_PATH) / 1e6

    print(f"[miner] corpus {CORPUS_ROOT}")
    print(f"[miner] walked {st['total_files']} files (cap {FILE_CAP}, RelNotes + cmds-* TOC "
          f"lanes skipped), parsed {st['parsed']}, {st['docs_with_prose']} with prose")
    print(f"[miner] {st['prose_blocks']} prose blocks, {st['blocks_pinned']} pinned")
    print(f"[miner] wrote {SEED_PATH} — {st['patches']} patches, {size_mb:.2f} MB")

    print("\n=== validation: mined wall through the real engine ===\n")
    validate(SEED_PATH)


if __name__ == "__main__":
    main()
