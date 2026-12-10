"""UNIX v6 wall miner — Lions Commentary + 6th Edition source (12-10).

Owner dropped archive.org/details/CommentarySixthEditionUNIX — the house
just mined git docs, C man-pages and a first-aid manual; the ancestor
corpus of them all becomes a wall.

Two EPUBs (downloaded to data/unix6/): 6thEdLions.epub (John Lions' page-
by-page commentary, prose anchored to source line numbers: "3158: The
information stored in the buffer area is copied into the stack ...") and
6thEdSourceCode.epub (the full kernel listing).

The miner walks BOTH books' pages, normalises the scan glyphs, splits the
commentary into sentences/clauses, and distills patches for the unix6 wall
by topic: each TOPIC names kernel concepts (fork, exec, swapper, buffer,
inode, pipe, trap, clock, malloc, ...); a sentence joins a topic's
signposts when it mentions the concept (extractive only — Lions' own
words, provenance per patch "Lions Commentary documented"). The source
book's pages contribute the raw listing context per topic as secondary
signposts ONLY where the same object name appears in the code region.

Run:  python unix6_miner.py   -> agents/unix6.seed.json + wall build
"""
import json
import os
import re
import sys
import zipfile
import html as htmllib

import mortar

HERE = os.path.dirname(os.path.abspath(__file__))
LIONS = os.path.join(HERE, "data", "unix6", "6thEdLions.epub")
SOURCE = os.path.join(HERE, "data", "unix6", "6thEdSourceCode.epub")
SEED_PATH = os.path.join(HERE, "agents", "unix6.seed.json")

AWFA_PROV = {"source": "Lions Commentary on the Sixth Edition UNIX Operating "
                      "System (archive.org, owner-supplied link)",
             "confidence": "documented"}

FIXES = [("�", ""), ("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'),
         ("—", "-"), ("–", "-")]

# the kernel concepts worth a wall entry. keywords route sentences to the
# object; word-boundary regex, case-sensitive on the CamelCase names.
TOPICS = [
    ("fork", ["fork", "newproc"]),
    ("exec", ["exec", "execl"]),
    ("process table", ["proc array", "proc structure", "process table", "proc["]),
    ("swapper", ["swapper"]),
    ("scheduler", ["sched", "scheduling", "reschedules"]),
    ("sleep", ["sleep", "wakeup", "wait channel", "event waiting"]),
    ("buffer", ["buffer", "buf structure", "buffer pool", "brelse", "bread", "bwrite"]),
    ("inode", ["inode", "iget", "iput", "i-list"]),
    ("pipe", ["pipe"]),
    ("trap", ["trap", " Trap"]),
    ("system call", ["system call", "sysent", "indirect call"]),
    ("clock", ["clock", "time-out", "timeout"]),
    ("signal", ["signal"]),
    ("malloc", ["malloc", "core map", "free list of core"]),
    ("stack", ["kernel stack", "user stack", "stack pointer", "r6", "r7 ps"]),
    ("character handling", ["cblock", "character list", "tty", "console"]),
    ("mount", ["mount"]),
    ("super block", ["super block", "superblock"]),
    ("directory", ["directory", "dir entry"]),
    ("file", ["file table", "open file", "ftruncate"]),
    ("access", ["permissions", "access permissions", "mode bits", "setuid"]),
    ("special file", ["special file", "device switch", "block device", "character device"]),
    ("boot", ["startup", "bootstrap", "initialises the system"]),
]
MIN_CHARS, MAX_CHARS = 30, 170
MAX_SIGNPOSTS = 8


def _fix(s):
    for a, b in FIXES:
        s = s.replace(a, b)
    return s


def join_lines(lines):
    out, buf = [], ""
    for ln in lines:
        ln = _fix(ln)
        if not buf:
            buf = ln
        elif buf[-1] in ".:;?!":
            out.append(buf)
            buf = ln
        elif ln[:1].islower():
            buf += " " + ln
        else:
            out.append(buf)
            buf = ln
    if buf:
        out.append(buf)
    return out


def epub_pages(path):
    """(page_no, text) for every content page of one EPUB — one strip pass,
    headers and page-number chrome dropped."""
    z = zipfile.ZipFile(path)
    pages = []
    for name in sorted(z.namelist()):
        m = re.match(r"EPUB/page_(\d+)\.html", name)
        if not m:
            continue
        raw = z.read(name).decode("utf-8", "replace")
        txt = htmllib.unescape(re.sub(r"<[^>]+>", "\n", raw))
        lines = join_lines([l.strip() for l in txt.splitlines() if l.strip()])
        # the running header lives INSIDE the content line ("UNIX 6th Edition
        # Commentary 3158: The information ...") — strip the prefix, keep the
        # content; a line that is ONLY chrome dies here
        cleaned = []
        for l in lines:
            if re.match(r"^Page \d+$", l) or l.startswith("A commentary on the"):
                continue
            l = re.sub(r"^UNIX 6th Edition (Commentary|Source Code)\s*", "", l)
            if l.strip():
                cleaned.append(l.strip())
        if cleaned:
            pages.append((int(m.group(1)), cleaned))
    return pages


def signposts_from(lines, keywords):
    """Extractive: sentences/clauses whose text mentions one of the topic's
    keywords. Lions' prose runs as one giant paragraph per page, so the
    line is sentence-split first (period boundaries), then clause-split on
    '; ', then length-bounded."""
    pat = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(k) for k in keywords)
                     + r")(?![A-Za-z])", re.I)
    out = []
    for ln in lines:
        if not pat.search(ln):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", ln):
            if not pat.search(sentence):
                continue
            for clause in re.split(r";\s*", sentence):
                c = clause.strip().rstrip(". ")
                if not (MIN_CHARS <= len(c) <= MAX_CHARS):
                    continue
                if " " not in c:
                    continue
                if not pat.search(c):
                    continue
                if not c[:2].isupper():
                    c = c[0].lower() + c[1:]
                out.append(c)
        if len(out) >= MAX_SIGNPOSTS:
            break
    return out[:MAX_SIGNPOSTS]


def main():
    lions = epub_pages(LIONS)
    src = epub_pages(SOURCE)
    lion_lines = [l for _, ls in lions for l in ls]
    src_lines = [l for _, ls in src for l in ls]
    print(f"lions: {len(lions)} pages, {len(lion_lines)} lines | "
          f"source: {len(src)} pages, {len(src_lines)} lines")

    patches = []
    for obj, keywords in TOPICS:
        sps = signposts_from(lion_lines, keywords)
        code_sps = signposts_from(src_lines, keywords)
        sps = (sps + code_sps)[:MAX_SIGNPOSTS]
        if len(sps) < 3:
            print(f"!! {obj}: only {len(sps)} signposts - dropped", file=sys.stderr)
            continue
        kws = sorted({w.lower() for k in keywords for w in [k]})[:8]
        patches.append({
            "object": obj,
            "object_keywords": kws,
            "action": "explain",
            "action_keywords": ["explain", "how does", "what is", "work",
                                "meaning", "source"],
            "signposts": sps,
            "images": [],
            "provenance": dict(AWFA_PROV),
        })

    seed = {"domain": "unix6", "patches": patches,
            "provenance": {"source": "Lions Commentary + 6th Ed UNIX source "
                                     "(archive.org)", "confidence": "documented"}}
    with open(SEED_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(seed, f, indent=1, ensure_ascii=False)
        f.write("\n")
    wall_path, n = mortar.build_agent_wall(SEED_PATH)
    print(f"unix6 wall: {len(patches)} patches ({n} signposts) -> {wall_path}")


if __name__ == "__main__":
    main()
