"""MORTAR fleet HTTP lane — stdlib-only server exposing the phrase walls.

Endpoints (port 8765):
  GET  /health -> {"ok": true, "agents": <n>, "domains": [...]}
  GET  /agents -> [{"domain": ..., "patches": <n pairs>}, ...]
  GET  /appetite -> {"work_orders": [...], "status": {word: hits, ...}}
  GET  /tense?q=<question>
            -> {"tense": ..., "via": ..., "answer": ...}   # tense.route:
       past -> ledger | future -> monte-carlo | present -> walls/graph.
       The query param is parsed defensively: a missing/empty `q` is 400.
  GET  /neurion -> {"events": <total>, "strengths": [...], "state":
                    "persisted"}   # the time domain's learned pairs
  POST /ask    body {"text": str, "lane": "bm25"|"keyword" (default bm25),
                     "stitch": bool (default false),
                     "audit": bool (default false, bm25 lane only)}
            -> {"domain": ..., "reply": ..., "stitched": ...,
                "stitch_seconds": ..., "audit": [...]}   # audit only when asked
                plus "verifier": {"verdict": ..., "evidence_class":
                                  "INFERENCE"}   # TEV1 VERIFIER WIRE, below

  With "audit": true the ask runs through audit.CognitiveLedger and the
  response carries "audit": a compact typed reasoning trail (max 60 entries;
  trails longer than that are head-trimmed, the closing inference/unknown
  entries always kept), each entry {etype, note, based_on: <citation count>}.

  Honest silences feed the appetite (appetite.M9, trigger 1): every
  "[no wall]"/"[no wall·...]" or "[<domain>·closed world]" reply is fed to
  the Appetite as the ask's content words (audit's extraction law: len>2,
  stopwords dropped). GET /appetite emits fresh — "work_orders" are the
  orders emitted by THAT call (confirmed candidates drain, so nothing is
  re-emitted); "ledger_orders" echoes the appetite's own JSONL ledger
  (data/appetite_work_orders.jsonl) so a work order stays visible after the
  ask that fired it. "status" carries the noted-not-built candidates under
  threshold.

  NEURION WIRE: every real ask — POST /ask's text and GET /tense's q — is
  fed to the NeurionFeed (neurion_feed.py) after its answer is produced: the
  ask's content-word sequence becomes observed events and learned in-ask
  transitions, persisted to data/neurion_state.json on every ingest. GET
  /neurion reads the time domain back: total events plus the strongest
  learned pairs (source word observed >= 3 times, strongest first). A feed
  failure never kills the lane.

  M11 AUTONOMY WIRE: after feeding a refusal, /ask calls Appetite.emit()
  right there and the governor decides. A refusal_cluster order with
  count >= TEACH_MIN_CLUSTER fires teacher.Teacher.teach() + admit()
  programmatically (no HTTP duplication — teacher.py's own flow), gated by
  AUTONOMY_ENABLED and rate-limited to MAX_TEACH_PER_HOUR completed teaches
  in a rolling hour. The response then carries "autonomy":
    {"taught": true, "admitted": true|false, "rid_or_seed": <seed path>}
  or the honest failure field (taught/admitted false + "reason"):
  rate-limited / Qwen4 at :8201 unreachable / admission failed. A successful
  admission joins the wall to agents\\ and the lane's fleet is rebuilt in
  place (appetite history kept), so the repeat ask now answers with no
  human hands. ledger_event orders are NEVER auto-fired — a world-first
  build needs human blessing. Every auto-teach action logs with
  "[autonomy]" and failures never crash the lane.

Builds the Fleet once at startup and reuses it for every ask (replaced
in-place only by a successful taught admission).

Run:  python serve.py
"""
import contextlib
import io
import json
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import appetite
import audit
import mortar
import mortar_game  # the game lane (POST /game): its own wall, bodies, journal
import neurion_feed  # read-only import: the M10 NeurionFeed (ingest_ask + persistence)
import stitcher
import teacher  # read-only import: the M11 teacher (teach + admission law)
import tense  # read-only import: the M10 tense router (route())
import urllib.request  # the TEV1 verifier consult (localhost :8766)

HOST = "0.0.0.0"
PORT = 8765
AUDIT_CAP = 60  # max ledger entries echoed per audited ask
AUDIT_TAIL = 4  # conclusion entries (inference + unknowns) kept under the cap
MAX_BODY_BYTES = 100_000  # ask cap: a larger Content-Length is refused 413, unread

# ---------------------------------------------------------------------------
# M11 GOVERNOR — the autonomy wire's law, as constants. The appetite says
# WHEN a box is demanded; this says whether the machine may act on it alone.
# ---------------------------------------------------------------------------
AUTONOMY_ENABLED = False  # serving instance: refusals still feed appetite work
                          # orders (the offline teacher consumes them) but the
                          # teacher NEVER runs inline on the serving thread —
                          # an inline teach froze all of :8765 for minutes under
                          # public demo traffic (12-09). Flip True only for
                          # private, non-serving runs.
MAX_TEACH_PER_HOUR = 3    # completed teaches allowed in a rolling hour
TEACH_MIN_CLUSTER = 3     # refusal_cluster count gate for auto-teaching;
                          # ledger_event orders always stay human
TEACH_WINDOW_S = 3600     # the rolling hour (the one wall clock on the lane:
                          # a rate limit is inherently temporal; appetite's
                          # own refusal window stays positional, no clocks)
AUTONOMY = "[autonomy] "  # log prefix for every auto-teach action

# ---------------------------------------------------------------------------
# TEV1 VERIFIER WIRE (M3): the trained lookup verifier — Qwen2.5-0.5B-Instruct
# + the tev1 LoRA adapter, served by verify_serve.py on this same host under
# the ssa-train-venv (CPU-only: it never touches the 3060, so the GPU law
# stays clean). The lane consults it when the gate is NOT decisive: the reply
# was an honest silence, or the winning candidate's coverage sits in the
# ambiguity band [0.5, COVERAGE_GATE] — the exact coverages the bench
# known_bug cases live in (splinter 0.50, tent 0.60, toaster 0.50, mower
# 0.75). The consult verifies the gate's DECISION UNIT: the winner as a
# single-candidate block, the trained row shape. The verdict is APPENDED to
# the response, never applied: the reply and every existing shape stay
# untouched, and a down service degrades silently (no "verifier" key).
# ---------------------------------------------------------------------------
VERIFY_URL = "http://127.0.0.1:8766/verify"
VERIFY_TIMEOUT_S = 30  # CPU inference is 1-2 s/call; warm-up tolerated
VERIFY_TOP_K = 8       # candidates shipped to the verifier (coverage-ranked)

# Reply prefixes look like "[pylib·bm25 1.23] ...", "[pets] ...",
# "[kitchen·closed world] ...", "[no wall·bm25] ...", "[no wall] ..."
PREFIX_RE = re.compile(r"^\[([^\]]+)\]\s?")
MIDDOT = "·"


def parse_reply(reply: str):
    """Split a fleet reply into (domain, remainder). domain is None for
    no-wall misses or replies with no recognizable prefix."""
    m = PREFIX_RE.match(reply)
    if not m:
        return None, reply
    tag, rest = m.group(1), reply[m.end():]
    if tag.startswith("no wall"):
        return None, rest
    return tag.split(MIDDOT)[0], rest


def is_refusal(reply: str) -> bool:
    """True when the reply is an honest silence — "[no wall]" / "[no wall·...]"
    or a closed-world hit "[<domain>·closed world] ..." (the wall exists but
    holds no matching signposts). These are the appetite's raw feed."""
    m = PREFIX_RE.match(reply)
    if not m:
        return False
    tag = m.group(1)
    return tag.startswith("no wall") or tag.endswith("closed world")


def log(msg: str):
    print(msg, flush=True)


def retrieval_candidates(text):
    """Every wall's best bm25 row as a verifier candidate, coverage-ranked
    (the gate's own governance: coverage wins, rank breaks ties). This is the
    same retrieval ask_bm25 runs — the verifier's honest view of what the
    walls actually returned for the ask."""
    cands = []
    for ag in FLEET.agents:
        r = mortar.bm25_search(ag.wall(), text)
        if r:
            cands.append({"wall": ag.domain,
                          "pair": "{}*{}".format(r[0], r[1]),
                          "rank": round(float(r[2]), 2),
                          "coverage": round(float(r[3]), 2)})
    cands.sort(key=lambda c: (-c["coverage"], c["rank"]))
    return cands[:VERIFY_TOP_K]


def gate_ambiguous(cands):
    """True when the gate's own decision unit — the winning candidate — sits
    in the ambiguity band: coverage in [0.5, COVERAGE_GATE]. Below the gate
    the pass rests on the rank floor (the bench's recall known_bugs: splinter
    0.50, tent 0.60, toaster 0.50); exactly at the gate the pass rides the
    boundary edge (the mower known_bug: 0.75). Both are zones the constants
    gate cannot decide alone — exactly what tev1 was trained to judge. A
    clean pass (coverage above the gate) is not consulted, and rank is never
    compared across walls (the gate's own law: rank is wall-size dependent)."""
    if not cands:
        return False
    return 0.5 <= cands[0]["coverage"] <= mortar.COVERAGE_GATE


def verifier_consult(text, cands):
    """One POST to the verifier service — the gate's decision unit as a
    single-candidate block (the trained row shape: every tev1_sft.jsonl row
    verifies ONE candidate, the one the gate acted on; a refusal consults its
    top-ranked candidate as the one the gate almost answered with). Returns
    {"verdict", "evidence_class"} or None on any failure — the wire degrades
    silently, never a crash."""
    payload_cands = cands[:1]
    payload = json.dumps({"ask": text, "candidates": payload_cands}).encode("utf-8")
    req = urllib.request.Request(
        VERIFY_URL, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=VERIFY_TIMEOUT_S) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if isinstance(data, dict) and data.get("verdict") in (
            "VERIFIED", "REJECTED", "UNKNOWN"):
        return {"verdict": data["verdict"],
                "evidence_class": data.get("evidence_class", "INFERENCE")}
    return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30  # socket timeout: a stalled/partial sender can never hold a read open forever

    def _send(self, code: int, payload):
        self.last_code = code
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # default logger writes to stderr; we log our own line
        pass

    def _game(self, t0):
        """POST /game {"command": str} — the textual SCUMM lane. Narration
        comes from the wall, the journal is the ledger, every binding the
        player solves is a real body. One Game per lane; autonomy-free."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 < length <= MAX_BODY_BYTES:
                raise ValueError("bad body size %r" % length)
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            command = str(body.get("command") or "").strip()
            if not command:
                raise ValueError("'command' must be a non-empty string")
            # the world selector: {"world": "pirate" | "cultivation"} picks the lane
            self._send(200, mortar_game.world(
                str(body.get("world") or "pirate")).handle(command))
        except Exception as e:
            self._send(400, {"error": f"bad game command: {e}"})
        log(f"POST /game -> {self.last_code} ({time.perf_counter() - t0:.3f}s)")

    def do_GET(self):
        t0 = time.perf_counter()
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, {
                "ok": True,
                "agents": FLEET.size(),
                "domains": [ag.domain for ag in FLEET.agents],
            })
        elif path == "/agents":
            self._send(200, [
                {"domain": ag.domain, "patches": len(ag.pairs)}
                for ag in FLEET.agents
            ])
        elif path == "/appetite":
            # Live: emit() fresh on every request. New work orders are
            # appended to data/appetite_work_orders.jsonl by appetite's own
            # ledger; confirmed candidates drain out of the pending pool, so
            # a built candidate is never re-emitted. "ledger_orders" echoes
            # that JSONL — a work order stays visible after the ask that
            # fired it (and after the M11 auto-teach acted on it).
            try:
                fresh = APPETITE.emit()
            except Exception as e:  # ledger write failure must not kill the lane
                self._send(500, {"error": f"appetite failed: {e}"})
            else:
                self._send(200, {"work_orders": fresh,
                                 "ledger_orders": _read_work_orders(),
                                 "status": APPETITE.status()})
        elif path == "/tense":
            # The tense router's front door: one ask, the tense picks the
            # component. `q` is parsed defensively — anything missing or
            # empty is a 400; a router failure is a 500, not a crash.
            qs = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
            values = qs.get("q")
            question = (values[0] if values else "").strip()
            if not question:
                self._send(400, {
                    "error": "missing required query param 'q' — "
                             "GET /tense?q=<question>"})
                log(f"GET /tense -> 400 bad q ({time.perf_counter() - t0:.3f}s)")
                return
            try:
                routed = tense.route(question)
            except Exception as e:  # router down must not kill the lane
                self._send(500, {"error": f"tense routing failed: {e}"})
                log(f"GET /tense -> 500 route error "
                    f"({time.perf_counter() - t0:.3f}s)")
                return
            # every routed ask feeds the time domain too (answer produced,
            # now the word sequence is observed); a feed failure never
            # kills the lane
            try:
                NEURION_FEED.ingest_ask(question)
            except Exception as e:
                log(f"[neurion] ingest failed: {e}")
            self._send(200, {"tense": routed.get("tense"),
                             "via": routed.get("via"),
                             "answer": routed.get("answer")})
            log(f"GET /tense q={question!r} -> 200 tense={routed.get('tense')} "
                f"via={routed.get('via')} ({time.perf_counter() - t0:.3f}s)")
        elif path == "/neurion":
            # The time domain's live read: the ask-fed ledger's total event
            # count and its strongest learned pairs — source word observed
            # >= 3 times (strengths' min_observations), strongest first, top
            # 10. "persisted" names the state that survives restarts.
            tops = NEURION_FEED.top(10)  # = strengths(min_observations=3)[:10]
            self._send(200, {
                "events": NEURION_FEED.neu.n,
                "strengths": [{"pair": [a, b], "strength": w}
                              for (a, b), w in tops],
                "state": "persisted",
            })
        elif path == "/liveloop":
            # LIVELOOP FEED: the learning-loop state mortar_live.py persists to
            # data/liveloop_state.json, served verbatim. A missing or torn file
            # serves the honest empty feed (zero organs, nothing invented).
            try:
                with open(os.path.join("data", "liveloop_state.json"), encoding="utf-8") as f:
                    self._send(200, json.load(f))
            except (OSError, ValueError):
                self._send(200, {"as_of": None, "organs": [], "bodies": [],
                                 "refusals": [], "counts": {}})
        else:
            self._send(404, {"error": "not found"})
        log(f"GET {path} -> {self.last_code} ({time.perf_counter() - t0:.3f}s)")

    def do_POST(self):
        t0 = time.perf_counter()
        path = self.path.split("?")[0]
        if path == "/game":
            return self._game(t0)
        if path != "/ask":
            self._send(404, {"error": "not found"})
            log(f"POST {path} -> 404 ({time.perf_counter() - t0:.3f}s)")
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY_BYTES:  # the wedge fix: refuse oversized asks UNREAD
            self.close_connection = True
            self._send(413, {"error": f"body too large: {length} > "
                                      f"{MAX_BODY_BYTES} bytes"})
            log(f"POST {path} -> 413 body {length}B over cap "
                f"({time.perf_counter() - t0:.3f}s)")
            return
        raw = self.rfile.read(length) if length > 0 else b""
        try:
            body = json.loads(raw.decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError("body must be a JSON object")
        except (ValueError, UnicodeDecodeError) as e:
            self._send(400, {"error": f"bad JSON body: {e}"})
            log(f"POST /ask -> 400 bad json ({time.perf_counter() - t0:.3f}s)")
            return

        text = body.get("text")
        lane = body.get("lane", "bm25")
        stitch = body.get("stitch", False)
        want_audit = body.get("audit", False)
        if not isinstance(text, str) or not text.strip():
            self._send(400, {"error": "'text' must be a non-empty string"})
            log(f"POST /ask -> 400 bad text ({time.perf_counter() - t0:.3f}s)")
            return
        if lane not in ("bm25", "keyword"):
            self._send(400, {"error": "'lane' must be 'bm25' or 'keyword'"})
            log(f"POST /ask -> 400 bad lane ({time.perf_counter() - t0:.3f}s)")
            return
        if not isinstance(stitch, bool):
            stitch = bool(stitch)
        if not isinstance(want_audit, bool):
            want_audit = bool(want_audit)
        if want_audit and lane != "bm25":
            self._send(400, {"error": "'audit' requires lane 'bm25' — "
                             "the CognitiveLedger mirrors ask_bm25"})
            log(f"POST /ask -> 400 audit+keyword ({time.perf_counter() - t0:.3f}s)")
            return

        try:
            imgs = []
            reply = (FLEET.ask_bm25(text, images_out=imgs) if lane == "bm25"
                     else FLEET.ask(text))
        except Exception as e:  # engine failure must not kill the lane
            self._send(500, {"error": f"fleet ask failed: {e}"})
            log(f"POST /ask -> 500 fleet error ({time.perf_counter() - t0:.3f}s)")
            return

        # every real ask feeds the time domain (answer produced, now the
        # ask's word sequence is observed + persisted); a feed failure
        # never kills the lane
        try:
            NEURION_FEED.ingest_ask(text)
        except Exception as e:
            log(f"[neurion] ingest failed: {e}")

        audit_entries = None
        audit_error = None
        if want_audit:
            try:
                reply, trail = LEDGER.ask(text)  # cross-checked vs the engine
                # Cap at AUDIT_CAP compact entries; when the trail is longer
                # the gate-fire detail is head-trimmed but the conclusion
                # (inference + unknowns) always rides at the end.
                kept = trail if len(trail) <= AUDIT_CAP else (
                    trail[:AUDIT_CAP - AUDIT_TAIL] + trail[-AUDIT_TAIL:])
                audit_entries = [{"etype": e.etype, "note": e.note,
                                  "based_on": len(e.based_on)}
                                 for e in kept]
            except Exception as e:  # ledger down -> the answer still ships
                audit_entries = None
                audit_error = f"audit failed: {e}"

        # TEV1 VERIFIER WIRE: consult the trained verifier when the gate is
        # not decisive — an honest-silence reply, a candidate in the
        # gate-strictness band, or a SHORT ask (<= 2 content words). Short
        # asks read as decisive on presence alone: a one-term query scores
        # coverage 1.00 above the gate, and common-word asks admit through
        # the rank floor ("hello" -> git gitignore doc, "are you there" ->
        # pydicom test doc, both served verified 12-10 with tev1 never
        # asked; consult says REJECTED / UNKNOWN). The constants cannot
        # shape-judge these; the trained decider can. The verdict rides the
        # response as an appended field; it never rewrites the reply. Any
        # failure (service down, timeout, odd payload) degrades to no
        # "verifier" key at all.
        verifier = None
        try:
            cands = retrieval_candidates(text)
            short_ask = len(LEDGER._content_words(text)) <= 2
            if is_refusal(reply) or gate_ambiguous(cands) or short_ask:
                verifier = verifier_consult(text, cands)
                if verifier is not None:
                    unit = (f"{cands[0]['wall']} {cands[0]['pair']} "
                            f"rank={cands[0]['rank']} "
                            f"coverage={cands[0]['coverage']}") if cands else "no candidates"
                    log("[verifier] {} on [{}] ({})".format(
                        verifier["verdict"], unit, VERIFY_URL))
        except Exception as e:
            log(f"[verifier] consult degraded: {e}")
            verifier = None

        domain, remainder = parse_reply(reply)
        autonomy = None
        if is_refusal(reply):
            # honest silence -> appetite trigger 1 (noted, not built). The ask
            # travels as its content words, audit's extraction law.
            APPETITE.feed_refusal(LEDGER._content_words(text), "serve")
            # M11: the governor watches emit() in this same ask's path — a
            # qualifying refusal_cluster order fires the teacher here. Any
            # wire failure stays an honest field, never a crash.
            try:
                autonomy = maybe_autonomy(text)
            except Exception as e:
                log(AUTONOMY + f"autonomy wire crashed: {e}")
                autonomy = {"taught": False, "admitted": False,
                            "reason": f"autonomy error: {e}"}
        out = {
            "domain": domain,
            "reply": reply,
            "stitched": None,
            "stitch_seconds": None,
        }
        if audit_error:
            out["error"] = audit_error
        if want_audit:
            out["audit"] = audit_entries
        if imgs:
            # the winner's figures, domain-prefixed logical paths — the
            # console maps them to served assets; absent when the patch has
            # none (honest absence, never an empty promise)
            out["images"] = imgs
        if autonomy is not None:
            out["autonomy"] = autonomy
        if verifier is not None:
            out["verifier"] = verifier
        if stitch:
            try:
                smooth, dt = stitcher.smooth(remainder)
                out["stitched"] = smooth
                out["stitch_seconds"] = round(dt, 3)
            except Exception as e:  # stitcher down / timeout -> stay honest
                out["stitched"] = None
                out["stitch_seconds"] = None
                out["error"] = f"stitcher failed: {e}"

        self._send(200, out)
        log(f"POST /ask lane={lane} stitch={stitch}"
            + (f" audit={len(audit_entries)}" if audit_entries is not None else "")
            + (f" autonomy={'taught' if autonomy.get('taught') else 'failed'}"
               if autonomy else "")
            + f" -> 200 domain={domain} "
            f"({time.perf_counter() - t0:.3f}s)")


FLEET = mortar.Fleet()
# One ledger for the lane's whole life: every audited ask appends to the same
# position-ordered log, constructed over the fleet's agents (audit demo form,
# fleet shared instead of rebuilt).
LEDGER = audit.CognitiveLedger(FLEET)
# One appetite for the lane's whole life: honest silences from /ask feed it,
# /appetite emits its work orders. Walls are read-only on disk, so it shares
# the fleet instead of building its own.
APPETITE = appetite.Appetite(FLEET)
# One NeurionFeed for the lane's whole life: every /ask text and /tense q
# feeds the time domain after its answer is produced. It loads its persisted
# state (data/neurion_state.json) at startup and saves on every ingest, so
# the learned ledger survives restarts.
NEURION_FEED = neurion_feed.NeurionFeed()
# One world per name for the lane's whole life: its own wall, bodies
# registry and journal. POST /game drives it; all state is the journal.
# GAME stays the pirate island; mortar_game.world(name) selects per request.
GAME = mortar_game.world("pirate")
# M11: one teacher for the lane's whole life (teacher.py's own flow, reused
# programmatically — teach() stages the seed, admit() runs the bench gate)
# plus the rate-limit bookkeeping: wall-clock stamps of COMPLETED teach()
# runs. appetite's refusal window stays positional; the rate limit is the
# lane's one temporal measurement.
TEACHER = teacher.Teacher()
_TEACH_TIMES = []
# last autonomy outcome per candidate ("telescope" -> {...}). A repeat ask of
# an already-worked topic still refuses when the wall never joined, and it
# then carries that attempt's note instead of silence.
_AUTONOMY_HISTORY = {}


def _read_work_orders(limit=200):
    """The appetite's own JSONL ledger, parsed, oldest first. emit() only
    returns orders emitted by THAT call (confirmed candidates drain), so the
    lane echoes the ledger to keep work orders visible after their ask."""
    try:
        with open(appetite.WORK_ORDER_PATH, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-limit:]:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue  # a torn line never kills the endpoint
    return out


def _sync_fleet_views(fleet):
    """Point the lane at a rebuilt fleet (a taught wall just joined agents\\)
    without losing state: the ledger's log and the appetite's feed history
    live on those objects, so they are re-aimed, not recreated."""
    global FLEET
    FLEET = fleet
    LEDGER.fleet = fleet
    APPETITE.fleet = fleet
    APPETITE.pairs = set()
    for ag in fleet.agents:
        APPETITE.pairs |= ag.pairs


def maybe_autonomy(text):
    """The M11 governor. Called right after a refusal feed; returns the
    response's "autonomy" field, or None when this ask produced nothing
    teachable. Never raises: every failure degrades into an honest field so
    the lane keeps answering.

    The loop: emit() -> qualifying refusal_cluster order (count >=
    TEACH_MIN_CLUSTER) -> rate-limit check -> TEACHER.teach() (Qwen4 ->
    patches -> staged seed) -> TEACHER.admit() (bench gate) -> on PASS the
    wall joins agents\\ and the fleet is rebuilt in place, so the repeat ask
    answers. ledger_event orders are never auto-fired."""
    if not AUTONOMY_ENABLED:
        return None
    try:
        orders = APPETITE.emit()
    except Exception as e:
        log(AUTONOMY + f"appetite emit failed: {e}")
        return None

    first = next((i for i, o in enumerate(orders)
                  if o["type"] == "refusal_cluster"
                  and o.get("count", 0) >= TEACH_MIN_CLUSTER), None)
    for i, o in enumerate(orders):
        if i == first:
            continue
        why = ("left in the ledger — one auto-teach per ask"
               if (o["type"] == "refusal_cluster"
                   and o.get("count", 0) >= TEACH_MIN_CLUSTER)
               else "not auto-teachable — needs a human")
        log(AUTONOMY + f"work order {o['type']}:{o['object_candidate']} "
            f"(x{o.get('count')}) {why}")
    if first is None:
        # Nothing emitted now — but if this ask names a candidate that was
        # already worked and whose wall never joined, the honest thing is to
        # say so again rather than go silent about the autonomy wire.
        words = set(LEDGER._content_words(text))
        hit = next((c for c in sorted(_AUTONOMY_HISTORY) if c in words), None)
        if hit:
            result = dict(_AUTONOMY_HISTORY[hit])
            if not (result.get("taught") and result.get("admitted")):
                result["note"] = (f"'{hit}' was already worked; wall never "
                                  f"joined — ask still refused honestly")
                return result
        return None
    order = orders[first]
    candidate = order["object_candidate"]
    log(AUTONOMY + f"refusal_cluster '{candidate}' x{order['count']} qualifies "
        f"(min {TEACH_MIN_CLUSTER}) — firing the teacher")

    # rate limit: only teaches completed inside the rolling hour count
    now = time.time()
    while _TEACH_TIMES and now - _TEACH_TIMES[0] >= TEACH_WINDOW_S:
        _TEACH_TIMES.pop(0)
    if len(_TEACH_TIMES) >= MAX_TEACH_PER_HOUR:
        log(AUTONOMY + f"rate-limited: {len(_TEACH_TIMES)} teaches in the "
            f"last hour (max {MAX_TEACH_PER_HOUR}) — '{candidate}' stays "
            f"in the work-order ledger")
        result = {"taught": False, "admitted": False,
                  "reason": (f"rate-limited: {len(_TEACH_TIMES)} teaches in the "
                             f"last hour (max {MAX_TEACH_PER_HOUR})")}
        _AUTONOMY_HISTORY[candidate] = result
        return result

    # teach: Qwen4 proposes the patches (a dead :8201 raises fast and stays
    # an honest field; a completed teach counts against the rate limit)
    try:
        t = TEACHER.teach(text, order["needed_signposts"])
    except Exception as e:
        reason = str(e)
        if "unreachable" in reason.lower():
            log(AUTONOMY + f"teach failed for '{candidate}' — {reason}")
            reason = f"qwen4 unreachable: {reason}"
        else:
            log(AUTONOMY + f"teach failed for '{candidate}': {reason}")
        result = {"taught": False, "admitted": False, "reason": reason}
        _AUTONOMY_HISTORY[candidate] = result
        return result
    _TEACH_TIMES.append(time.time())
    log(AUTONOMY + f"taught '{candidate}': {t['n_patches']} patches staged "
        f"(model {t['model_used']}, seed {os.path.basename(t['seed_path'])}) "
        f"— running the admission law")

    # admit: bench scores baseline vs candidate; PASS joins, FAIL quarantines
    try:
        v = TEACHER.admit(t["seed_path"])
    except Exception as e:
        log(AUTONOMY + f"admission crashed for '{candidate}': {e}")
        result = {"taught": True, "admitted": False,
                  "rid_or_seed": t["seed_path"],
                  "reason": f"admission failed: {e}"}
        _AUTONOMY_HISTORY[candidate] = result
        return result
    if v["admitted"]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            _sync_fleet_views(mortar.Fleet())   # the new wall rides the lane
        log(AUTONOMY + f"ADMITTED '{candidate}': candidate "
            f"{v['candidate_total'][0]}/{v['candidate_total'][1]} >= gate, "
            f"route ok — wall joined, fleet now {FLEET.size()} agents")
        result = {"taught": True, "admitted": True,
                  "rid_or_seed": t["seed_path"],
                  "domain": os.path.splitext(
                      os.path.basename(t["seed_path"]))[0]}
        _AUTONOMY_HISTORY[candidate] = result
        return result
    log(AUTONOMY + f"QUARANTINED '{candidate}': overall_ok={v['overall_ok']} "
        f"route_ok={v['route_ok']} candidate "
        f"{v['candidate_total'][0]}/{v['candidate_total'][1]} — seed stays "
        f"in taught\\, agents\\ untouched")
    result = {"taught": True, "admitted": False,
              "rid_or_seed": t["seed_path"],
              "reason": (f"admission failed: overall_ok={v['overall_ok']} "
                         f"route_ok={v['route_ok']} candidate "
                         f"{v['candidate_total'][0]}/{v['candidate_total'][1]}")}
    _AUTONOMY_HISTORY[candidate] = result
    return result


if __name__ == "__main__":
    log(f"[mortar-serve] fleet ready: {FLEET.size()} agents "
        f"({', '.join(ag.domain for ag in FLEET.agents)})")
    log(f"[mortar-serve] autonomy: enabled={AUTONOMY_ENABLED} "
        f"max_teach/hour={MAX_TEACH_PER_HOUR} "
        f"min_cluster={TEACH_MIN_CLUSTER}")
    log(f"[mortar-serve] listening on {HOST}:{PORT}")
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)
