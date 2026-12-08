"""MORTAR third-corpus miner — the C standard library as a mortar-agent.

CORPUS + TRANSPORT CHOICE (documented per the brief):
  The corpus lives on Lappy (192.168.0.33, Ubuntu): /usr/share/man/man3/*.gz,
  ~2600 pages. The miner RUNS ON ROG and drives ssh itself (sshpass + ssh via
  subprocess) — no local roff toolchain is needed because pages are RENDERED
  REMOTELY by man-db/groff (`man -P cat 3 <name>`), which already strips the
  roff markup (.SH/.B/.I/\fB/\fP/.TP/.PP and escapes) into clean sections.
  Fetches are BATCHED: 50 pages per ssh call, hard bound of 600 pages.
  Symlinked family members (sinf.3.gz -> sin.3.gz) are listed with
  `find ! -type l` and identical bodies are content-hash deduped.

Selection (quality over count): only plain `*.3.gz` C pages — perl (.3pm,
.3perl), type (.3type), const (.3const), head (.3head), gawk (.3am) and
readline (.3readline) pages are skipped, as are 3p/3pstat-style POSIX prose
duplicates (none ship as man3 here) and noisy niche families (BSD queue
macros, ONC RPC/XDR, ASN.1, trace-cmd, IDN, resolver internals, `__`-prefixed
glibc internals). A curated core-stdlib list (~200 families: stdio, malloc,
string, ctype, math, pthread, sockets, time, regex, ...) is mined FIRST, the
remaining slots fill alphabetically.

Per page:
  object    = the function family's primary name (printf, malloc, memcpy,
              pthread_create)
  keywords  = the NAME/SYNOPSIS member names (fprintf, sprintf, snprintf)
              + up to two descriptor words mined from the NAME summary line
  action    = dominant verb: the family name's own verb token first
              (pthread_create -> create), else the DESCRIPTION verb counts
              (malloc's prose -> allocate; strcmp's -> compare)
  signposts = the doc's real informative sentences (NAME definition leads,
              then DESCRIPTION/RETURN VALUE/ERRORS/NOTES/BUGS): lowercased,
              clause-split to >= 3 words, no trailing periods, junk-filtered
              (colophon/date/author/feature-test-macro/table lanes dropped)

Run:
  python c_miner.py            # mine (bound 600 pages) -> agents/c.seed.json
  python c_miner.py --limit N  # smaller bound

The default run validates end-to-end the engine way: mortar.build_agent_wall,
then 5 bm25_search asks through mortar.MortarAgent printing
(object, action, rank, coverage) per hit.
"""
from __future__ import annotations

import argparse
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

import mortar as engine  # read-only engine use: build_agent_wall, bm25_search, stitch

SEED_PATH = os.path.join(HERE, "agents", "c.seed.json")
DOMAIN = "c"

# --- transport -------------------------------------------------------------
SSH_HOST = "aaron@192.168.0.33"
SSH = ["sshpass", "-p", "7243", "ssh", "-o", "StrictHostKeyChecking=no",
       "-o", "ConnectTimeout=15", SSH_HOST]
PAGE_CAP = 600          # corpus bound
BATCH = 50              # pages per ssh round trip

REMOTE_LIST = (
    "find /usr/share/man/man3 -maxdepth 1 -name '*.3.gz' ! -type l "
    "-printf '%f\\n' | sort"
)


def remote_run(cmd, timeout=420):
    p = subprocess.run(SSH + [cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError(f"remote failed rc={p.returncode}: {p.stderr[:300]}")
    return p.stdout


def remote_list_pages():
    out = remote_run(REMOTE_LIST, timeout=60)
    return [ln.strip()[:-len(".3.gz")] for ln in out.splitlines()
            if ln.strip().endswith(".3.gz")]


def remote_fetch_batch(names):
    """One ssh call: render 50 pages through man-db, delimiter-framed."""
    inner = (
        "LC_ALL=C.UTF-8; export LC_ALL; for p in "
        + " ".join("'" + n + "'" for n in names)
        + "; do echo \"@@@PAGE:$p@@@\"; man -P cat 3 \"$p\" 2>/dev/null; done"
    )
    return remote_run(inner, timeout=420)


# --- selection -------------------------------------------------------------
# Noisy niche families: legalese/macros/duplicates, not core stdlib prose.
NOISE_PREFIXES = (
    "TAILQ_", "CIRCLEQ_", "STAILQ_", "SLIST_", "LIST_", "SIMPLEQ_", "INSQUEUE_",
    "rpc_", "clnt_", "svc_", "xdr_", "xprt_", "auth_", "des_", "rnaddr",
    "ASN1", "tracecmd", "idn_", "res_", "CPU_", "__", "tsearch",  # internals +
    "mpool", "dbopen", "recno", "hash_", "btree",
)
# Core stdlib families mined first, in teaching order.
PRIORITY = """
printf fprintf sprintf snprintf scanf fscanf sscanf fopen fdopen freopen fclose
fread fwrite fgets fputs fgetc fputc getchar putchar gets puts ungetc fflush
fseek ftell rewind fgetpos fsetpos clearerr feof ferror perror remove rename
tmpfile tmpnam setbuf setvbuf
malloc free calloc realloc aligned_alloc posix_memalign abort exit atexit qsort
bsearch abs labs llabs div rand srand strtol strtoul strtod strtold strtof atof
atoi atol getenv setenv unsetenv putenv system
strcpy strncpy strcat strncat strcmp strncmp strcasecmp strncasecmp strdup
strndup strchr strrchr strstr strtok strlen strerror memset memcpy memmove
memccpy memcmp bcopy bzero strspn strcspn strpbrk stpcpy wcslen wcscpy wcsdup
isalpha isalnum isdigit isspace isupper islower tolower toupper
sin cos tan asin acos atan atan2 sqrt pow exp log log10 log2 floor ceil fabs
fmod round trunc modf hypot cbrt
pthread_create pthread_exit pthread_join pthread_detach pthread_cancel
pthread_self pthread_equal pthread_mutex_init pthread_mutex_lock
pthread_mutex_unlock pthread_mutex_destroy pthread_mutex_trylock
pthread_cond_init pthread_cond_wait pthread_cond_signal pthread_cond_broadcast
pthread_cond_destroy pthread_attr_init pthread_attr_destroy pthread_key_create
pthread_once pthread_rwlock_rdlock pthread_rwlock_wrlock pthread_cleanup_push
socket bind listen accept connect shutdown send recv sendto recvfrom sendmsg
recvmsg socketpair getsockname getpeername setsockopt getsockopt inet_addr
htonl getaddrinfo getnameinfo gethostbyname getservent getprotoent
opendir readdir closedir scandir seekdir telldir rewinddir alphasort
asctime ctime gmtime localtime mktime strftime tzset difftime
regcomp regexec regerror fnmatch glob wordexp
dlopen dlsym dlclose dlerror setlocale iconv gettext
getopt getopt_long subpage assert alloca errno error execv popen pclose
""".split()


def select_pages(all_names):
    names = []
    for n in all_names:
        if any(n.startswith(p) or n.lower().startswith(p.lower())
               for p in NOISE_PREFIXES):
            continue
        if n.startswith("_"):
            continue
        names.append(n)
    chosen, seen = [], set()
    for n in PRIORITY:                       # curated core first
        if n in set(names) and n not in seen:
            chosen.append(n)
            seen.add(n)
    for n in names:                          # alphabetical fill to the bound
        if len(chosen) >= PAGE_CAP:
            break
        if n not in seen:
            chosen.append(n)
            seen.add(n)
    return chosen[:PAGE_CAP]


# --- text shaping ----------------------------------------------------------
_SECTION = re.compile(r"^([A-Z][A-Z0-9 ]{1,30})\s*$")
_SUBFN = re.compile(r"^\s{2,7}([a-zA-Z_][\w]*\(\))\s*$")   # "   malloc()"
_BOX = re.compile(r"[│┌┐└┘├┤┬┴┼─]"
                  r"|[\x00-\x08\x0b\x0c\x0e-\x1f]|\x1b\[")
_SOFT = "‐"           # groff's line-break hyphen
_SOFT2 = "­"
_SENT = re.compile(r"(?<=[.;:!?])\s+")
_JUNK = (
    "linux man-pages", "man-pages project", "reporting bugs", "bug reports",
    "copyright", "license", "author", "colophon", "tarball", "git://",
    "http", "mailto", "@", "gpl", "free software foundation", "fsf",
    "for an explanation of the terms used in this section",
    "feature test macro", "_xopen_source", "_gnu_source", "_default_source",
    "_isoc99", "_bsd_source", "_posix_c_source", "_svid_source", "_atanh",
    "since glibc", "glibc 2.", "see feature_test_macros",
    "conforming to", "posix.1", "posix.2", "c99", "c11", "c17", "svr4",
    "4.3bsd", "4.4bsd", "bsd,", "iso/iec", "ansi c", "x/open",
    "linux 2.", "linux 3.", "linux 4.", "linux 5.", "linux 6.",
    "linux kernel", "kernel 2.", "kernel 3.", "kernel 4.", "kernel 5.",
    "kernel 6.", "man-pages 2.", "man-pages 3.", "man-pages 4.",
    "man-pages 5.", "man-pages 6.",
)
_MONTHS = ("january|february|march|april|may|june|july|august|september|"
           "october|november|december")
_DATEISH = re.compile(rf"\b({_MONTHS})\b\s+\d{{4}}\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b"
                      r"|\bversion \d|\bv\d+\.\d+")
_KEEP_SECTIONS = ("NAME", "DESCRIPTION", "RETURN VALUE", "ERRORS", "NOTES",
                  "BUGS", "CAVEATS", "EXAMPLES")
_SKIP_SECTIONS = ("SYNOPSIS", "LIBRARY", "VERSIONS", "ATTRIBUTES",
                  "CONFORMING TO", "STANDARDS", "SEE ALSO", "ENVIRONMENT")
MIN_WORDS, MAX_WORDS = 3, 34
CLAUSE_CAP = 8
KEYWORD_CAP = 5

# Words that must never become object keywords: generic prose the bench's
# honest/route asks carry ("will not start", "read a csv file", ...). They
# would anchor big-wall candidates onto asks the wall doesn't own.
KEYWORD_BLOCK = set("""
a an the this that these those it its they their them we our you your i me my
us is are was were be been being am do does did done can could may might must
shall should will would and or but if then else when while for from into onto
with without within by at as in on of to up down out over under again further
once here there all any both each few more most other some such no nor not
only own same so than too very just also about above after before below
between during through until because who whom whose which what how why where
has have had having get gets got use uses used using new like well one two
three first last next previous via non per etc eg ie version note see also
given value values type types name names key keys item items object objects
data number string bytes list set true false none null default defaults
optional required argument arguments parameter parameters param return returns
returning result results function functions method class instance attribute
attributes example examples code line lines command commands file files time
system information error errors input start starts started starting mower
""".split())


def unwrap(lines):
    """De-hyphenate groff line breaks, join wrapped lines into paragraphs."""
    paras, buf = [], []
    for raw in lines:
        line = raw.rstrip("\n").rstrip()
        if not line.strip() or _BOX.search(line):
            if buf:
                paras.append(" ".join(buf))
                buf = []
            continue
        if buf and (buf[-1].endswith(_SOFT) or buf[-1].endswith(_SOFT2)):
            buf[-1] = buf[-1][:-1] + line.lstrip()
        elif buf and buf[-1].endswith("-") and line[:1].islower():
            buf[-1] = buf[-1] + line.lstrip()
        else:
            buf.append(line.strip())
    if buf:
        paras.append(" ".join(buf))
    return [re.sub(r"\s{2,}", " ", p) for p in paras]


def is_junk(clause):
    c = clause.strip().lower()
    if not c:
        return True
    if _BOX.search(c):
        return True
    if _DATEISH.search(c):
        return True
    for bad in _JUNK:
        if bad in c:
            return True
    if c.startswith(("see ", "refer to ", "as explained in")):
        return True
    words = re.findall(r"[a-z0-9]+", c)
    if not (MIN_WORDS <= len(words) <= MAX_WORDS):
        return True
    alpha = [ch for ch in c if ch.isalnum()]
    if alpha and sum(ch.isalpha() for ch in alpha) / len(alpha) < 0.72:
        return True          # prototype/table/flag soup, not prose
    return False


def clauses_from(paras):
    out, seen = [], set()
    for para in paras:
        for part in _SENT.split(para):
            c = re.sub(r"\s+", " ", part).strip().lower()
            c = c.strip(".,;:!?*\"'()[]").strip()
            c = re.sub(r"\s+([,.;:!?])", r"\1", c)
            c = re.sub(r"\(\s*\)", "()", c)
            if not c or c in seen or is_junk(c):
                continue
            seen.add(c)
            out.append(c)
    return out


def parse_page(text):
    """Rendered man page -> {section: paragraphs} + DESCRIPTION sub-func map."""
    sections, order = {}, []
    cur = None
    buf = []
    subs = {}
    sub = None
    for line in text.splitlines():
        m = _SECTION.match(line.rstrip())
        if m and line == line.rstrip() and not line.startswith(" "):
            if cur and buf:
                sections[cur] = sections.get(cur, []) + buf
            cur, buf, sub = m.group(1).strip(), [], None
            if cur not in sections:
                order.append(cur)
            continue
        sm = _SUBFN.match(line)
        if sm and cur == "DESCRIPTION":
            if buf:
                sections[cur] = sections.get(cur, []) + buf
                buf = []
            sub = sm.group(1)[:-2].lower()
            continue
        if sub and cur == "DESCRIPTION" and line[:1] == " ":
            subs.setdefault(sub, []).append(line)
            buf.append(line)
            continue
        buf.append(line)
    if cur and buf:
        sections[cur] = sections.get(cur, []) + buf
    return sections, subs, order


# --- actions ---------------------------------------------------------------
# Family name token -> its verb (the pin the ask lays: pthread_create).
NAME_VERB = {
    "malloc": "allocate", "calloc": "allocate", "realloc": "resize",
    "reallocarray": "resize", "aligned_alloc": "allocate",
    "posix_memalign": "allocate", "free": "free",
    "memcpy": "copy", "memmove": "copy", "memccpy": "copy", "strcpy": "copy",
    "strncpy": "copy", "strcat": "append", "strncat": "append", "stpcpy": "copy",
    "wcslen": "compute", "wcscpy": "copy", "wcsdup": "duplicate",
    "strcmp": "compare", "strncmp": "compare", "strcasecmp": "compare",
    "strncasecmp": "compare", "memcmp": "compare", "wcsncmp": "compare",
    "strchr": "search", "strrchr": "search", "strstr": "search",
    "strtok": "split", "strlen": "compute", "strerror": "describe",
    "memset": "fill", "bzero": "fill", "bcopy": "copy",
    "printf": "print", "fprintf": "print", "sprintf": "format",
    "snprintf": "format", "dprintf": "print", "scanf": "scan",
    "fscanf": "scan", "sscanf": "scan", "fopen": "open", "fdopen": "open",
    "freopen": "reopen", "fclose": "close", "fread": "read", "fwrite": "write",
    "fgets": "read", "fputs": "write", "fgetc": "read", "fputc": "write",
    "getchar": "read", "putchar": "write", "gets": "read", "puts": "write",
    "ungetc": "push", "fflush": "flush", "fseek": "seek", "ftell": "seek",
    "rewind": "rewind", "fgetpos": "seek", "fsetpos": "seek",
    "remove": "remove", "rename": "rename", "tmpfile": "create",
    "tmpnam": "create", "setbuf": "configure", "setvbuf": "configure",
    "abort": "abort", "exit": "terminate", "atexit": "register",
    "qsort": "sort", "bsearch": "search", "abs": "compute", "labs": "compute",
    "llabs": "compute", "div": "compute", "rand": "generate",
    "srand": "generate", "strtol": "convert", "strtoul": "convert",
    "strtod": "convert", "strtof": "convert", "strtold": "convert",
    "atof": "convert", "atoi": "convert", "atol": "convert",
    "getenv": "read", "setenv": "set", "unsetenv": "remove", "putenv": "set",
    "system": "execute", "execv": "execute", "popen": "execute",
    "pclose": "close", "sin": "compute", "cos": "compute", "tan": "compute",
    "asin": "compute", "acos": "compute", "atan": "compute", "atan2": "compute",
    "sqrt": "compute", "pow": "compute", "exp": "compute", "log": "compute",
    "log10": "compute", "log2": "compute", "floor": "compute", "ceil": "compute",
    "fabs": "compute", "fmod": "compute", "round": "compute", "trunc": "compute",
    "modf": "compute", "hypot": "compute", "cbrt": "compute",
    "pthread_create": "create", "pthread_exit": "terminate",
    "pthread_join": "join", "pthread_detach": "detach", "pthread_cancel": "cancel",
    "pthread_self": "read", "pthread_equal": "compare",
    "pthread_mutex_init": "initialize", "pthread_mutex_lock": "lock",
    "pthread_mutex_unlock": "unlock", "pthread_mutex_destroy": "destroy",
    "pthread_mutex_trylock": "lock", "pthread_cond_init": "initialize",
    "pthread_cond_wait": "wait", "pthread_cond_signal": "signal",
    "pthread_cond_broadcast": "signal", "pthread_cond_destroy": "destroy",
    "pthread_attr_init": "initialize", "pthread_attr_destroy": "destroy",
    "pthread_key_create": "create", "pthread_once": "initialize",
    "pthread_rwlock_rdlock": "lock", "pthread_rwlock_wrlock": "lock",
    "pthread_cleanup_push": "register",
    "socket": "create", "bind": "bind", "listen": "listen", "accept": "accept",
    "connect": "connect", "shutdown": "close", "send": "send",
    "recv": "receive", "sendto": "send", "recvfrom": "receive",
    "sendmsg": "send", "recvmsg": "receive", "socketpair": "create",
    "getsockname": "read", "getpeername": "read", "setsockopt": "configure",
    "getsockopt": "read", "inet_addr": "convert", "htonl": "convert",
    "htons": "convert", "ntohl": "convert", "ntohs": "convert",
    "getaddrinfo": "resolve", "getnameinfo": "resolve",
    "gethostbyname": "resolve", "getservent": "read", "getprotoent": "read",
    "opendir": "open", "readdir": "read", "closedir": "close",
    "scandir": "scan", "seekdir": "seek", "telldir": "seek",
    "rewinddir": "rewind", "alphasort": "sort",
    "asctime": "format", "ctime": "format", "gmtime": "convert",
    "localtime": "convert", "mktime": "convert", "strftime": "format",
    "tzset": "configure", "difftime": "compute",
    "regcomp": "compile", "regexec": "match", "regerror": "describe",
    "fnmatch": "match", "glob": "search", "wordexp": "expand",
    "dlopen": "open", "dlsym": "search", "dlclose": "close", "dlerror": "describe",
    "setlocale": "configure", "iconv": "convert", "gettext": "translate",
    "getopt": "parse", "getopt_long": "parse", "assert": "verify",
    "alloca": "allocate", "errno": "report", "error": "report",
}
VERBS = set("""
allocate resize free copy append duplicate compare search split fill describe
print format scan open reopen close read write push flush seek rewind remove
rename create configure register abort terminate generate set convert execute
compute join detach cancel initialize destroy lock unlock wait signal accept
connect bind listen send receive resolve sort match compile expand translate
parse verify report return occur fail occur provide support allow avoid
require specify perform implement define declare hold keep contain
""".split())
_NO_ACT = {"return", "occur", "fail", "provide", "support", "allow", "avoid",
           "require", "specify", "perform", "implement", "define", "declare",
           "hold", "keep", "contain", "use"}


def verb_stem(tok):
    if tok in VERBS:
        return tok
    tried = []
    for suf in ("ing", "ies", "es", "ed", "s"):
        if tok.endswith(suf) and len(tok) > len(suf) + 2:
            stem = tok[:-len(suf)]
            tried += [stem, stem + "e"]
            if suf == "ies":
                tried.append(stem + "y")
            if stem.endswith(stem[-1] * 2):
                tried += [stem[:-1], stem[:-1] + "e"]
    for cand in tried:
        if cand in VERBS:
            return cand
    return None


def _tokens(clause):
    return [t for t in re.split(r"[^a-z0-9]+", clause) if t]


def action_keywords_for(action, clauses):
    """[verb, observed inflections..., generated inflections...] capped at 5."""
    toks = Counter(w.strip(".,;:!?()'\"") for c in clauses for w in c.split())
    stem = action.rstrip("e")
    kws = [action]
    for w, _ in toks.most_common():
        if len(kws) >= KEYWORD_CAP:
            break
        if w in kws:
            continue
        if w.startswith(action[:4]) and w.endswith(("s", "es", "ed", "ing")):
            kws.append(w)
    gen = [] if action.endswith("s") else [action + "s"]
    gen += [stem + "ing", stem + ("ed" if not action.endswith("e") else "d")]
    for w in gen:
        if len(kws) >= KEYWORD_CAP:
            break
        if w not in kws:
            kws.append(w)
    return kws[:KEYWORD_CAP]


def pick_actions(name, members, desc_clauses, sub_names):
    """Primary + one secondary action: name-derived verb first, then prose."""
    cands = []
    for nm in [name] + members + sub_names:
        for tok in _tokens(nm.lower()):
            v = NAME_VERB.get(tok.lower()) or verb_stem(tok)
            if v and v not in _NO_ACT and v not in cands:
                cands.append(v)
                break
    counts = Counter()
    for c in desc_clauses:
        toks = _tokens(c)
        for w in toks:
            v = verb_stem(w)
            if v and v not in _NO_ACT:
                counts[v] += 1
                break
    for v, _ in counts.most_common():
        if v not in cands:
            cands.append(v)
    cands = [c for c in cands if c not in _NO_ACT]
    return cands[:2] if cands else ["use"]


# --- keywords --------------------------------------------------------------
def build_object_keywords(name, members, desc_line):
    """NAME/SYNOPSIS mining: the family name, its member names, then up to two
    descriptor words from the NAME summary line — never blocklisted generics."""
    kws = [name.lower()]
    for m in members:
        m = m.lower()
        if len(m) >= 3 and m not in kws and m not in KEYWORD_BLOCK \
                and len(kws) < KEYWORD_CAP - 2:
            kws.append(m)
    for w in _tokens(desc_line):
        if len(w) >= 4 and w not in kws and w not in KEYWORD_BLOCK \
                and not w.isdigit():
            kws.append(w)
            if len(kws) >= KEYWORD_CAP:
                break
    return kws[:KEYWORD_CAP]


# --- mining ----------------------------------------------------------------
def mine_page(name, text, buckets, stats):
    if not text.strip():
        stats["empty"] += 1
        return
    key = (name, hash(text))
    if any(k[1] == hash(text) for k in stats["_seen_texts"]):
        stats["dupes"] += 1
        return
    stats["_seen_texts"].add(key)
    sections, subs, _order = parse_page(text)
    if "NAME" not in sections:
        stats["noname"] += 1
        return
    name_paras = unwrap(sections["NAME"])
    name_line = " ".join(name_paras)
    primary, members, desc_line = name, [], ""
    if " - " in name_line:
        head, desc_line = name_line.split(" - ", 1)
        members = [m.strip() for m in re.split(r",", head)
                   if m.strip() and m.strip().lower() != primary]
    elif name_paras:
        desc_line = name_line
    desc_line = desc_line.strip().lower()

    body_sections = [s for s in _KEEP_SECTIONS if s in sections and s != "NAME"]
    paras = []
    for s in body_sections:
        paras.extend(unwrap(sections[s]))
    # DESCRIPTION prose first (its sub-function blocks already inline)
    clauses = clauses_from(paras)
    if not clauses:
        stats["noprose"] += 1
        return
    stats["pages"] += 1

    sub_names = sorted(subs.keys())
    acts = pick_actions(primary, members, clauses, sub_names)
    kws = build_object_keywords(primary, members, desc_line)
    lead = [c for c in clauses_from([desc_line])][:1] or []
    for act in acts:
        mine_bucket(buckets, primary, kws, act, lead, clauses, subs, acts[0])


def mine_bucket(buckets, obj, kws, act, lead, clauses, subs, primary_act):
    """Assign clauses to this action's bucket; sub-function prose steers."""
    scored = []
    for c in clauses:
        v = None
        for w in _tokens(c)[:2]:
            v = verb_stem(w) or NAME_VERB.get(w)
            if v:
                break
        scored.append((1 if v == act else (0 if act == primary_act else -1), c))
    scored = [s for s in scored if s[0] >= 0]
    ordered = lead + [c for _s, c in scored if c not in lead]
    seen, kept = set(), []
    for c in ordered:
        if c in seen:
            continue
        seen.add(c)
        kept.append(c)
        if len(kept) >= CLAUSE_CAP:
            break
    if len(kept) < 3:
        return
    b = buckets.setdefault((obj, act), {"kws": kws, "clauses": []})
    for c in kept:
        if c not in b["clauses"] and len(b["clauses"]) < CLAUSE_CAP:
            b["clauses"].append(c)


def mine(pages, fetch):
    buckets = {}
    stats = Counter(pages=0, empty=0, dupes=0, noname=0, noprose=0)
    stats["_seen_texts"] = set()
    t0 = time.perf_counter()
    for i in range(0, len(pages), BATCH):
        chunk = pages[i:i + BATCH]
        text = fetch(chunk)
        cur, buf = None, []
        for line in text.splitlines():
            if line.startswith("@@@PAGE:") and line.rstrip().endswith("@@@"):
                if cur:
                    mine_page(cur, "\n".join(buf), buckets, stats)
                cur, buf = line[len("@@@PAGE:"):-3], []
            else:
                buf.append(line)
        if cur:
            mine_page(cur, "\n".join(buf), buckets, stats)
        print(f"[miner] batch {i // BATCH + 1}/{(len(pages) + BATCH - 1) // BATCH}"
              f" done ({time.perf_counter() - t0:.0f}s)", flush=True)
    return buckets, stats


def build_seed(buckets):
    patches = []
    for (obj, act), b in sorted(buckets.items()):
        clauses = b["clauses"]
        if len(clauses) < 3:
            continue
        patches.append({
            "object": obj,
            "object_keywords": b["kws"],
            "action": act,
            "action_keywords": action_keywords_for(act, clauses),
            "signposts": clauses,
        })
    return {"domain": DOMAIN, "mined_by": "c_miner", "patches": patches}


# --- validation ------------------------------------------------------------
ASKS = [
    "how do I print formatted text",
    "allocate memory",
    "copy memory blocks",
    "create a thread",
    "compare two strings",
]


def validate(seed_path):
    t0 = time.perf_counter()
    wall_path, n = engine.build_agent_wall(seed_path)
    print(f"[wall] built {os.path.basename(wall_path)} ({n} patches) "
          f"in {time.perf_counter() - t0:.2f}s")
    agent = engine.MortarAgent(seed_path)
    con = agent.wall()
    gate = getattr(engine, "COVERAGE_GATE", None)
    results = []
    for ask in ASKS:
        hit = engine.bm25_search(con, ask)
        print(f"ask: {ask}")
        if not hit:
            print("  hit: none (honest no-wall)")
            results.append((ask, None))
            continue
        obj, act, rank, cov = hit
        ok = cov >= gate or (rank <= engine.BM25_FLOOR and cov >= 0.5)
        flags = [f"rank {rank:.2f}", f"coverage {cov:.2f}",
                 "PASSES gate" if ok else "FAILS gate"]
        print(f"  hit: ({obj}, {act}) [{', '.join(flags)}]")
        print(f"  decider: {agent.decide(ask)}")
        stitched = engine.stitch(con, obj, act)
        print(f"  wall: {(stitched or '')[:170]}")
        results.append((ask, (obj, act, rank, cov, ok)))
    con.close()
    return results


def main():
    global PAGE_CAP
    ap = argparse.ArgumentParser(
        description="MORTAR miner: Lappy C stdlib man pages -> agents/c.seed.json")
    ap.add_argument("--limit", type=int, default=PAGE_CAP,
                    help=f"max pages to mine (hard cap {PAGE_CAP})")
    args = ap.parse_args()
    PAGE_CAP = max(1, min(args.limit, PAGE_CAP))

    all_names = remote_list_pages()
    print(f"[miner] Lappy /usr/share/man/man3: {len(all_names)} plain C pages "
          f"(symlinks + .3pm/.3perl/.3type/.3const/.3head/.3am/.3readline skipped)")
    pages = select_pages(all_names)
    print(f"[miner] selected {len(pages)} pages (cap {PAGE_CAP}); "
          f"fetching in batches of {BATCH} via man -P cat")

    buckets, stats = mine(pages, remote_fetch_batch)
    seed = build_seed(buckets)

    os.makedirs(os.path.dirname(SEED_PATH), exist_ok=True)
    with open(SEED_PATH, "w", encoding="utf-8") as f:
        json.dump(seed, f, ensure_ascii=False, indent=1)
    print(f"[miner] stats: pages {stats['pages']}, empty {stats['empty']}, "
          f"dupe-bodies {stats['dupes']}, no-name {stats['noname']}, "
          f"no-prose {stats['noprose']}")
    print(f"[miner] wrote {SEED_PATH} — {len(seed['patches'])} patches, "
          f"{os.path.getsize(SEED_PATH) / 1e6:.2f} MB")

    print("\n=== validation: mined wall through the real engine ===\n")
    validate(SEED_PATH)


if __name__ == "__main__":
    main()
