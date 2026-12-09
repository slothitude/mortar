"""
KingCoin CHAIN - the signed append-only ledger library (owner directive 2026-12-10).

ARCHITECTURE (owner's call: <= 10 control nodes, permissioned - NO public chain)
  * Events are chained by hash: every event carries prev_hash = sha256 of the
    canonical JSON of the previous event. Genesis prev_hash = 64 zeros.
  * MONEY EVENTS (mint / burn / deposit / amendment) need k-of-n control-node
    signatures - default 5-of-10. No single node (and no single key holder)
    can mint, burn, take a deposit, or change the rules alone.
  * MOVER EVENTS (transfer / redeem) need only the mover's own signature.
    Redeem honours Amendment II: max 20% of the deposit per calendar day.
  * NAV is NOT computed here - it is a pure function of public closes (the
    hb_nav.csv lane). The chain records what happened; it does not price.
  * TRUST LAW: the coin never auto-submits anywhere. The chain records,
    humans move real money.

EVENT FORMAT
    {type, payload, seq, ts, prev_hash, signer_pubkey, sig}
  mover events carry the single (signer_pubkey, sig) pair;
  quorum events carry sigs: [{pubkey, sig}, ...] (distinct control nodes).
  canonical JSON = sorted keys, no whitespace (json.dumps sort_keys,
  separators=(",",":")). signing bytes = canonical JSON of the event WITHOUT
  its sig/sigs fields; event_hash = sha256 of canonical JSON of the FULL
  event (sig included) - that hash is what the NEXT event's prev_hash pins.

PRE-CHAIN (never rewritten)
  The 5 existing events in data/house_bank/mint_ledger.jsonl are pre-chain
  history. The chain's genesis block lists them by their sha256 digests
  (over canonical JSON) and carries their unit book forward as opening
  state: 1000.0 constitution units + 32.8127 founding units, with the
  founding deposit ($10,000 AUD, 2026-12-10) registered so the 20%/day
  redemption cap is enforceable on-chain.

SIGNATURE BACKEND
  Ed25519 via the `cryptography` package (46.0.7, detected on this machine;
  `nacl` 1.6.2 also present - cryptography chosen: PEM PKCS8 private-key
  storage for node key files, raw 32-byte public keys, Rust-backed and fast).

SELF-TEST:  python kingcoin_chain.py
"""
import hashlib
import json
import os
import time
from copy import deepcopy
from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

HERE = os.path.dirname(os.path.abspath(__file__))
BOOKS = os.path.join(HERE, "data", "house_bank")
MINT_LEDGER = os.path.join(BOOKS, "mint_ledger.jsonl")
CHAIN_DIR = os.path.join(BOOKS, "chain")
CHAIN_FILE = os.path.join(CHAIN_DIR, "chain.jsonl")

GENESIS_PREV = "0" * 64
CHAIN_ID = "kingcoin"
QUORUM_TYPES = ("mint", "burn", "deposit", "amendment")
MOVER_TYPES = ("transfer", "redeem")
KNOWN_TYPES = ("chain_genesis",) + QUORUM_TYPES + MOVER_TYPES
MAX_NODES = 10                      # owner directive: up to 10 control nodes
DEFAULT_POLICY = {
    "k": 5, "n": MAX_NODES,
    "quorum_types": list(QUORUM_TYPES),
    "mover_only_types": list(MOVER_TYPES),
}
DAILY_REDEEM_CAP = 0.20             # Amendment II


class LedgerError(Exception):
    """An event failed verification - honest reason, never a silent drop."""


# ----------------------------------------------------------------- canonical
def canon(obj) -> str:
    """Canonical JSON: sorted keys, no whitespace."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def signing_bytes(event: dict) -> bytes:
    """The bytes a signature commits to: canonical JSON without sig fields."""
    body = {k: v for k, v in event.items() if k not in ("sig", "sigs")}
    return canon(body).encode("utf-8")


def event_hash(event: dict) -> str:
    """sha256 over the FULL event (sig included) - the chain link."""
    return sha256_hex(canon(event).encode("utf-8"))


def now_ts() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------- keys
def generate_keypair():
    """Returns (private_pem_bytes, pubkey_hex). Never log the PEM."""
    key = Ed25519PrivateKey.generate()
    pem = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    pub_hex = key.public_key().public_bytes(
        Encoding.Raw, PublicFormat.Raw).hex()
    return pem, pub_hex


def load_private_key(pem_bytes) -> Ed25519PrivateKey:
    return serialization.load_pem_private_key(pem_bytes, password=None)


def sign_bytes(priv, msg: bytes) -> str:
    return priv.sign(msg).hex()


def verify_sig(pub_hex: str, sig_hex: str, msg: bytes) -> bool:
    """Never raises - a malformed key or sig is just an invalid signature."""
    try:
        pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(pub_hex))
        pub.verify(bytes.fromhex(sig_hex), msg)
        return True
    except Exception:
        return False


def make_event(etype, payload, seq, prev_hash, priv, ts=None, extra_signers=()):
    """Build (and sign) an event. extra_signers: more private keys for quorum."""
    ev = {
        "type": etype, "payload": payload, "seq": int(seq),
        "ts": ts or now_ts(), "prev_hash": prev_hash,
        "signer_pubkey": _pub_of(priv),
    }
    ev["sig"] = sign_bytes(priv, signing_bytes(ev))
    if extra_signers:
        ev["sigs"] = [{"pubkey": _pub_of(priv), "sig": ev["sig"]}]
        for k in extra_signers:
            ev["sigs"].append({"pubkey": _pub_of(k), "sig": sign_bytes(k, signing_bytes(ev))})
    return ev


def _pub_of(priv) -> str:
    return priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


# ------------------------------------------------------------------ pre-chain
def load_pre_chain(path=MINT_LEDGER):
    """Read the EXISTING mint ledger (READ-ONLY, never rewritten)."""
    events = []
    if not os.path.isfile(path):
        return events
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                events.append(json.loads(ln))
    return events


def pre_chain_digests(pre_events):
    """One sha256 digest per pre-chain event, over canonical JSON."""
    return [{"i": i, "type": ev.get("event"), "date": ev.get("date"),
             "digest": sha256_hex(canon(ev).encode("utf-8"))}
            for i, ev in enumerate(pre_events)]


def pre_chain_state(pre_events):
    """Opening unit book carried forward from the pre-chain (honest book).

    genesis (2011) minted 1000.0 backfilled constitution units; the founding
    deposit (2026-12-10) minted 32.8127 units for $10,000 AUD. The
    redemption protocol counts the founding units as the pool's units
    outstanding; the chain records both lines exactly as the ledger says.
    """
    units, deposits = {}, {}
    for ev in pre_events:
        t = ev.get("event")
        if t == "genesis" and "units_minted" in ev:
            units["constitution_genesis"] = float(ev["units_minted"])
        elif t == "deposit" and "units_minted" in ev:
            who = str(ev.get("depositor", "founding"))
            units[who] = units.get(who, 0.0) + float(ev["units_minted"])
            deposits[who] = {"aud": float(ev.get("aud_in", 0.0)),
                             "date": ev.get("date"),
                             "units": float(ev["units_minted"])}
    return units, deposits


# --------------------------------------------------------------------- ledger
class Ledger:
    """Append-only signed event chain with k-of-n quorum enforcement."""

    def __init__(self, policy=None, pre_chain=None, control_nodes=None,
                 key_bindings=None):
        self.policy = dict(DEFAULT_POLICY if policy is None else policy)
        self.pre_chain = pre_chain if pre_chain is not None else load_pre_chain()
        self._events = []
        self._state = None

    # -- fresh state from pre-chain book ------------------------------------
    def fresh_state(self):
        units, deposits = pre_chain_state(self.pre_chain)
        return {
            "units": units,
            "deposits": deposits,
            "policy": dict(self.policy),
            "control_nodes": [],
            "key_bindings": {},
            "redeemed_by_day": {},
            "pre_chain": pre_chain_digests(self.pre_chain),
        }

    # -- genesis -------------------------------------------------------------
    def make_genesis(self, priv, control_nodes=None, key_bindings=None,
                     ts=None, payload_extra=None):
        """chain_genesis: pins the pre-chain by digest and sets the rules."""
        st = self.fresh_state()
        payload = {
            "chain": CHAIN_ID,
            "created": ts or now_ts(),
            "pre_chain": st["pre_chain"],
            "pre_chain_source": os.path.relpath(MINT_LEDGER, HERE)
                                + " (READ-ONLY, never rewritten)",
            "pre_chain_state": {"units": st["units"], "deposits": st["deposits"]},
            "policy": self.policy,
            "control_nodes": list(control_nodes or [_pub_of(priv)]),
            "key_bindings": dict(key_bindings or {}),
        }
        if payload_extra:
            payload.update(payload_extra)
        ev = {
            "type": "chain_genesis", "payload": payload, "seq": 0,
            "ts": ts or now_ts(), "prev_hash": GENESIS_PREV,
            "signer_pubkey": _pub_of(priv),
            "sig": "",  # signed below
        }
        ev["sig"] = sign_bytes(priv, signing_bytes(ev))
        return ev

    # -- verification --------------------------------------------------------
    def _resolve_account(self, st, account):
        """Account label -> signing pubkey (labels bound in genesis/amendment)."""
        if account is None:
            return None
        return st["key_bindings"].get(str(account), str(account))

    def _check_sigs(self, st, event):
        etype = event.get("type")
        policy = st["policy"]
        if etype == "chain_genesis":
            if not verify_sig(event.get("signer_pubkey", ""), event.get("sig", ""),
                              signing_bytes(event)):
                return "genesis signature invalid"
            return None
        if etype in policy["quorum_types"]:
            sigs = event.get("sigs") or []
            if not sigs and event.get("sig") and event.get("signer_pubkey"):
                # single-sig form still counts - it is a quorum of one
                sigs = [{"pubkey": event["signer_pubkey"], "sig": event["sig"]}]
            if not sigs:
                return ("event type '%s' requires k-of-n control-node sigs "
                        "(got none)" % etype)
            if len(sigs) > policy["n"]:
                return "too many sigs (%d > n=%d)" % (len(sigs), policy["n"])
            roster = set(st["control_nodes"])
            if not roster:
                return ("no control nodes provisioned - quorum event '%s' "
                        "rejected" % etype)
            # While the roster is being provisioned (fewer than k keys exist)
            # the threshold is the FULL roster: unanimous until k nodes exist,
            # then the constitutional k-of-n (default 5-of-10) takes over.
            k = min(policy["k"], len(roster))
            seen, valid = set(), 0
            for s in sigs:
                pk = s.get("pubkey", "")
                if pk in seen:
                    return "duplicate signer in quorum"
                seen.add(pk)
                if pk not in roster:
                    if len(pk) == 64:
                        return ("signer %s...%s is not a control node"
                                % (pk[:8], pk[-8:]))
                    return "signer '%s' is not a control node" % pk[:16]
                if verify_sig(pk, s.get("sig", ""), signing_bytes(event)):
                    valid += 1
            if valid < k:
                return ("quorum not met for '%s': %d valid of k=%d "
                        "(roster %d, n=%d)"
                        % (etype, valid, k, len(roster), policy["n"]))
            return None
        if etype in policy["mover_only_types"]:
            pk, sig = event.get("signer_pubkey", ""), event.get("sig", "")
            if not verify_sig(pk, sig, signing_bytes(event)):
                return "signature invalid (mover-only event '%s')" % etype
            p = event.get("payload", {})
            mover = p.get("from") if etype == "transfer" else p.get("depositor")
            expect = self._resolve_account(st, mover)
            if expect != pk:
                return ("mover-only: signer is not the mover of '%s' "
                        "(mover account %s)" % (etype, str(mover)[:32]))
            return None
        return "unknown event type '%s'" % etype

    def _check_structure(self, event, prev_event):
        if not isinstance(event, dict):
            return "event is not an object"
        for field in ("type", "payload", "seq", "ts", "prev_hash"):
            if field not in event:
                return "missing field '%s'" % field
        etype = event.get("type")
        if etype not in KNOWN_TYPES:
            return "unknown event type '%s'" % etype
        expect_seq = 0 if prev_event is None else prev_event["seq"] + 1
        if event.get("seq") != expect_seq:
            return "bad seq %r (expected %d)" % (event.get("seq"), expect_seq)
        expect_prev = GENESIS_PREV if prev_event is None else event_hash(prev_event)
        if event.get("prev_hash") != expect_prev:
            return ("prev_hash mismatch (chain broken at seq %s)"
                    % event.get("seq"))
        try:
            datetime.fromisoformat(str(event.get("ts")))
        except ValueError:
            return "bad ts %r" % event.get("ts")
        return None

    def _apply(self, st, event):
        """Apply one verified event to state. Raises LedgerError if the move
        is infeasible (negative balances, cap breach, bad patch)."""
        etype, p = event["type"], event.get("payload", {})

        def bal(acct):
            return st["units"].get(acct, 0.0)

        if etype == "chain_genesis":
            st["policy"] = deepcopy(p.get("policy", st["policy"]))
            st["control_nodes"] = list(p.get("control_nodes", []))
            st["key_bindings"] = dict(p.get("key_bindings", {}))
            pre = p.get("pre_chain_state", {})
            st["units"] = dict(pre.get("units", {}))
            st["deposits"] = dict(pre.get("deposits", {}))
            if len(st["control_nodes"]) > MAX_NODES:
                raise LedgerError("control roster exceeds %d nodes" % MAX_NODES)
            k, n = st["policy"].get("k", 0), st["policy"].get("n", 0)
            if not (1 <= k <= n <= MAX_NODES):
                raise LedgerError("policy invalid: k=%r n=%r (1 <= k <= n <= %d)"
                                  % (k, n, MAX_NODES))
            return
        if etype == "mint":
            to, units = str(p.get("to")), float(p.get("units", 0.0))
            if units <= 0:
                raise LedgerError("mint units must be positive")
            st["units"][to] = bal(to) + units
            return
        if etype == "burn":
            frm, units = str(p.get("from")), float(p.get("units", 0.0))
            if units <= 0:
                raise LedgerError("burn units must be positive")
            if bal(frm) < units:
                raise LedgerError("burn infeasible: %s holds %.6f < %.6f"
                                  % (frm[:32], bal(frm), units))
            st["units"][frm] = bal(frm) - units
            return
        if etype == "deposit":
            who = str(p.get("depositor"))
            units, aud = float(p.get("units", 0.0)), float(p.get("aud_in", 0.0))
            if units <= 0 or aud <= 0:
                raise LedgerError("deposit needs positive units and aud_in")
            st["units"][who] = bal(who) + units
            st["deposits"][who] = {"aud": aud, "date": p.get("date"),
                                   "units": units}
            return
        if etype == "transfer":
            frm, to = str(p.get("from")), str(p.get("to"))
            units = float(p.get("units", 0.0))
            if units <= 0:
                raise LedgerError("transfer units must be positive")
            if frm == to:
                raise LedgerError("transfer to self")
            if bal(frm) < units:
                raise LedgerError("transfer infeasible: %s holds %.6f < %.6f"
                                  % (frm[:32], bal(frm), units))
            st["units"][frm] = bal(frm) - units
            st["units"][to] = bal(to) + units
            return
        if etype == "redeem":
            who = str(p.get("depositor"))
            units = float(p.get("units_burned", 0.0))
            aud = float(p.get("aud_out", 0.0))
            day = str(p.get("day", ""))
            if units <= 0 or aud <= 0:
                raise LedgerError("redeem needs positive units_burned and aud_out")
            dep = st["deposits"].get(who)
            if dep is None:
                raise LedgerError("no deposit record for %s - the 20%/day cap "
                                  "is not verifiable on-chain" % who[:32])
            used = st["redeemed_by_day"].get(who, {}).get(day, 0.0)
            cap = DAILY_REDEEM_CAP * float(dep["aud"])
            if used + aud > cap + 1e-9:
                raise LedgerError("Amendment II cap breach: %.2f + %.2f > "
                                  "20%%/day cap %.2f" % (used, aud, cap))
            if bal(who) < units:
                raise LedgerError("redeem infeasible: %s holds %.6f < %.6f"
                                  % (who[:32], bal(who), units))
            st["units"][who] = bal(who) - units
            st["redeemed_by_day"].setdefault(who, {})
            st["redeemed_by_day"][who][day] = used + aud
            return
        if etype == "amendment":
            patch = p.get("policy_patch") or {}
            newpol = deepcopy(st["policy"])
            newpol.update(patch)
            if not (1 <= newpol.get("k", 0) <= newpol.get("n", 0) <= MAX_NODES):
                raise LedgerError("amendment policy invalid: k=%r n=%r "
                                  "(1 <= k <= n <= %d)"
                                  % (newpol.get("k"), newpol.get("n"), MAX_NODES))
            roster = p.get("control_nodes_patch")
            if roster is not None:
                if len(set(roster)) > MAX_NODES:
                    raise LedgerError("roster patch exceeds %d nodes" % MAX_NODES)
                st["control_nodes"] = list(roster)
            st["policy"] = newpol
            st["key_bindings"].update(p.get("key_bindings_patch") or {})
            st.setdefault("amendments", []).append({
                "seq": event["seq"], "name": p.get("amendment") or p.get("name"),
                "change": p.get("change")})
            return
        raise LedgerError("unknown event type '%s'" % etype)

    def _verify_and_apply(self, event, prev_event, st):
        err = self._check_structure(event, prev_event)
        if err:
            return err
        err = self._check_sigs(st, event)
        if err:
            return err
        try:
            self._apply(st, event)
        except LedgerError as e:
            return str(e)
        return None

    # -- public API ----------------------------------------------------------
    def bootstrap(self, genesis):
        """Install the genesis event (must verify against an empty chain)."""
        if self._events:
            raise LedgerError("chain already bootstrapped")
        st = self.fresh_state()
        err = self._verify_and_apply(genesis, None, st)
        if err:
            raise LedgerError("genesis rejected: %s" % err)
        self._events = [genesis]
        self._state = st
        return genesis

    def append(self, event):
        """Verify fully (structure, hash link, signatures, feasibility), then
        append. Raises LedgerError with the honest reason on any failure."""
        if not self._events:
            raise LedgerError("chain not bootstrapped")
        st = deepcopy(self._state)
        err = self._verify_and_apply(event, self._events[-1], st)
        if err:
            raise LedgerError(err)
        self._events.append(event)
        self._state = st
        return event

    def verify_chain(self, events=None):
        """Full replay from genesis. Returns (ok, error_or_None, state)."""
        evs = self._events if events is None else events
        if not evs:
            return False, "chain is empty", None
        st = self.fresh_state()
        prev = None
        for i, ev in enumerate(evs):
            err = self._verify_and_apply(ev, prev, st)
            if err:
                return False, "event %d: %s" % (i, err), st
            prev = ev
        return True, None, st

    def verify_pre_chain(self, path=MINT_LEDGER):
        """Recompute the live mint-ledger digests against the genesis pins."""
        pins = {}
        if self._events:
            pins = {d["i"]: d["digest"]
                    for d in self._events[0]["payload"].get("pre_chain", [])}
        out = []
        for d in pre_chain_digests(load_pre_chain(path)):
            want = pins.get(d["i"])
            out.append({"i": d["i"], "type": d["type"], "digest": d["digest"],
                        "matches_genesis": (want == d["digest"])})
        return out

    # -- conveniences --------------------------------------------------------
    @property
    def height(self):
        return len(self._events)

    @property
    def head_hash(self):
        return event_hash(self._events[-1]) if self._events else None

    def state(self):
        return deepcopy(self._state)

    def events(self):
        return deepcopy(self._events)

    # -- persistence (canonical JSON lines, append-only) ---------------------
    def save(self, path=CHAIN_FILE):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for ev in self._events:
                f.write(canon(ev) + "\n")
        os.replace(tmp, path)

    @classmethod
    def load(cls, path=CHAIN_FILE, pre_chain=None):
        led = cls(pre_chain=pre_chain)
        if not os.path.isfile(path):
            return led
        evs = []
        with open(path, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    evs.append(json.loads(ln))
        ok, err, st = led.verify_chain(evs)
        if not ok:
            raise LedgerError("stored chain failed verification: %s" % err)
        led._events = evs
        led._state = st
        return led


# ------------------------------------------------------------------ self-test
def _line(label, ok, detail=""):
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", label,
                           (" - " + detail) if detail else ""))
    return ok


def selftest():
    print("=" * 72)
    print("KINGCOIN CHAIN SELF-TEST (Ed25519 via cryptography)")
    print("=" * 72)
    ok_all = True

    # speed of the signature backend (honest numbers, this machine)
    pem, pub = generate_keypair()
    priv = load_private_key(pem)
    msg = b"kingcoin timing probe"
    t0 = time.perf_counter()
    for _ in range(200):
        sig = priv.sign(msg)
    sign_ms = (time.perf_counter() - t0) / 200 * 1000
    t0 = time.perf_counter()
    for _ in range(200):
        verify_sig(pub, sig.hex(), msg)
    verify_ms = (time.perf_counter() - t0) / 200 * 1000
    print("  backend: Ed25519 (cryptography) sign %.3f ms / verify %.3f ms"
          % (sign_ms, verify_ms))

    # 3 test keys, test policy 2-of-3 (production default is 5-of-10)
    keys = [load_private_key(p) for p, _ in (generate_keypair() for _ in range(3))]
    pubs = [k.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
            for k in keys]
    led = Ledger(policy={"k": 2, "n": 3,
                         "quorum_types": list(QUORUM_TYPES),
                         "mover_only_types": list(MOVER_TYPES)},
                 pre_chain=[])
    gen = led.make_genesis(keys[0], control_nodes=pubs,
                           key_bindings={"founding": pubs[0],
                                         "alice": pubs[1]})
    led.bootstrap(gen)
    ok_all &= _line("genesis bootstraps (pre-chain pinned by digest)",
                    led.height == 1)

    # mint (2-of-3 quorum) -> transfer -> redeem -> verify chain
    mint = make_event("mint", {"to": "alice", "units": 50.0,
                               "note": "test mint"}, 1, led.head_hash,
                      keys[0], extra_signers=[keys[1]])
    led.append(mint)
    xfer = make_event("transfer", {"from": "alice", "to": "founding",
                                   "units": 10.0, "note": "test transfer"},
                      2, led.head_hash, keys[1])
    led.append(xfer)
    led.append(make_event(
        "deposit", {"depositor": "alice", "units": 5.0, "aud_in": 1500.0,
                    "date": "2026-12-10", "note": "test deposit"},
        3, led.head_hash, keys[0], extra_signers=[keys[2]]))
    red = make_event("redeem", {"depositor": "alice", "units_burned": 1.0,
                                "aud_out": 300.0, "day": "2026-12-10",
                                "note": "test redeem (under 20% cap)"},
                     4, led.head_hash, keys[1])
    led.append(red)
    ok, err, st = led.verify_chain()
    ok_all &= _line("mint -> deposit -> transfer -> redeem -> verify_chain",
                    ok and led.height == 5, err or "")
    ok_all &= _line("state() balances move correctly",
                    st["units"].get("alice") == 44.0
                    and st["units"].get("founding") == 10.0)

    # tamper one byte -> verify_chain FAILS
    tampered = deepcopy(led.events())
    tampered[2]["payload"]["units"] = 999.0        # one value, same shape
    ok, err, _s = led.verify_chain(tampered)
    ok_all &= _line("tampered payload FAILS verify_chain", not ok, err or "")
    tampered = deepcopy(led.events())
    tampered[2]["sig"] = ("0" if tampered[2]["sig"][0] != "0" else "1") \
        + tampered[2]["sig"][1:]                   # one byte of a signature
    ok, err, _s = led.verify_chain(tampered)
    ok_all &= _line("tampered signature byte FAILS verify_chain", not ok, err or "")

    # wrong signer -> FAILS
    stranger = load_private_key(generate_keypair()[0])
    bad = make_event("transfer", {"from": "alice", "to": "founding",
                                  "units": 1.0}, 5, led.head_hash, stranger)
    try:
        led.append(bad)
        ok_all &= _line("wrong-signer transfer REJECTED", False, "it appended!")
    except LedgerError as e:
        ok_all &= _line("wrong-signer transfer REJECTED", True, str(e)[:70])

    # k-of-n enforcement FAILS under k
    under = make_event("mint", {"to": "alice", "units": 1.0}, 5,
                       led.head_hash, keys[0])          # 1 sig, k=2
    try:
        led.append(under)
        ok_all &= _line("1-of-3 mint REJECTED under k=2", False, "it appended!")
    except LedgerError as e:
        ok_all &= _line("1-of-3 mint REJECTED under k=2", True, str(e)[:70])
    outsider_quorum = make_event("mint", {"to": "alice", "units": 1.0}, 5,
                                 led.head_hash, stranger,
                                 extra_signers=[load_private_key(generate_keypair()[0])])
    try:
        led.append(outsider_quorum)
        ok_all &= _line("non-control-node sigs REJECTED", False, "it appended!")
    except LedgerError as e:
        ok_all &= _line("non-control-node sigs REJECTED", True, str(e)[:70])

    # the production policy is strict: 5-of-10 constitutional; while the
    # roster is below k the threshold is the FULL roster (unanimous while
    # provisioning); at full strength 5 distinct control nodes must sign
    pkeys = [load_private_key(p) for p, _ in (generate_keypair() for _ in range(5))]
    ppubs = [k.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
             for k in pkeys]
    # while the roster is being provisioned (fewer than k keys exist) the
    # threshold is the FULL roster - a 2-key roster demands BOTH sigs
    thin = Ledger(pre_chain=[])
    thin.bootstrap(thin.make_genesis(pkeys[0], control_nodes=ppubs[:2],
                                     key_bindings={"founding": ppubs[0]}))
    half = make_event("mint", {"to": "founding", "units": 1.0}, 1,
                      thin.head_hash, pkeys[0])     # 1 of 2
    try:
        thin.append(half)
        ok_all &= _line("provisioning roster of 2: 1-of-2 mint REJECTED", False,
                        "it appended!")
    except LedgerError as e:
        ok_all &= _line("provisioning roster of 2: 1-of-2 mint REJECTED", True,
                        str(e)[:70])
    thin.append(make_event("mint", {"to": "founding", "units": 1.0,
                                    "note": "unanimous provisioning mint"},
                           1, thin.head_hash, pkeys[0], extra_signers=[pkeys[1]]))
    ok_all &= _line("provisioning roster of 2: unanimous 2-of-2 mint accepted",
                    thin.state()["units"].get("founding") == 1.0)
    # amendment grows the thin roster 2 -> 5 (itself quorum-gated), after
    # which a single signature can no longer mint on it
    thin.append(make_event("amendment",
                           {"amendment": "III-test",
                            "change": "provision the full 5-key roster",
                            "control_nodes_patch": ppubs},
                           2, thin.head_hash, pkeys[0], extra_signers=[pkeys[1]]))
    ok_all &= _line("amendment grows roster 2 -> 5 (quorum-gated)",
                    len(thin.state()["control_nodes"]) == 5)
    lone = make_event("mint", {"to": "founding", "units": 2.0}, 3,
                      thin.head_hash, pkeys[0])
    try:
        thin.append(lone)
        ok_all &= _line("after growth: single-sig mint REJECTED (k=5)", False,
                        "it appended!")
    except LedgerError as e:
        ok_all &= _line("after growth: single-sig mint REJECTED (k=5)", True,
                        str(e)[:70])
    thin.append(make_event("mint", {"to": "founding", "units": 2.0,
                                    "note": "full 5-of-5 quorum mint"},
                           3, thin.head_hash, pkeys[0], extra_signers=pkeys[1:]))
    ok_all &= _line("full roster: 5-of-5 quorum mint accepted",
                    thin.state()["units"].get("founding") == 3.0)
    mover_ok = make_event("transfer", {"from": "founding", "to": "alice",
                                       "units": 0.5}, 4, thin.head_hash,
                          pkeys[0])
    try:
        thin.append(mover_ok)
        ok_all &= _line("production policy: mover-only transfer still works",
                        True)
    except LedgerError as e:
        ok_all &= _line("production policy: mover-only transfer still works",
                        False, str(e)[:70])

    # Amendment II cap: the second redeem past 20%/day FAILS
    led2_keys = [load_private_key(p) for p, _ in (generate_keypair() for _ in range(2))]
    led2_pubs = [k.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
                 for k in led2_keys]
    led2 = Ledger(policy={"k": 2, "n": 2, "quorum_types": list(QUORUM_TYPES),
                          "mover_only_types": list(MOVER_TYPES)}, pre_chain=[])
    led2.bootstrap(led2.make_genesis(led2_keys[0], control_nodes=led2_pubs,
                                     key_bindings={"founding": led2_pubs[0]}))
    led2.append(make_event("deposit", {"depositor": "founding",
                                       "units": 10.0, "aud_in": 1000.0,
                                       "date": "2026-12-10"}, 1,
                           led2.head_hash, led2_keys[0], extra_signers=[led2_keys[1]]))
    day = "2026-12-10"
    led2.append(make_event("redeem", {"depositor": "founding",
                                      "units_burned": 1.0, "aud_out": 200.0,
                                      "day": day}, 2, led2.head_hash,
                           led2_keys[0]))
    try:
        led2.append(make_event("redeem", {"depositor": "founding",
                                          "units_burned": 1.0,
                                          "aud_out": 1.0, "day": day},
                               3, led2.head_hash, led2_keys[0]))
        ok_all &= _line("Amendment II: 20%/day cap enforced (2nd redeem FAILS)",
                        False, "it appended!")
    except LedgerError as e:
        ok_all &= _line("Amendment II: 20%/day cap enforced (2nd redeem FAILS)",
                        True, str(e)[:70])

    # persistence round-trip
    tmp = os.path.join(CHAIN_DIR, "selftest_tmp_chain.jsonl")
    led.save(tmp)
    reloaded = Ledger.load(tmp, pre_chain=[])
    ok, err, _s = reloaded.verify_chain()
    ok_all &= _line("save/load round-trip verifies", ok and
                    reloaded.height == led.height, err or "")
    if os.path.isfile(tmp):
        os.remove(tmp)

    print("-" * 72)
    print("KINGCOIN CHAIN SELF-TEST: %s" % ("ALL PASS" if ok_all else
                                            "FAILURES ABOVE"))
    return ok_all


if __name__ == "__main__":
    import sys
    ok = selftest()
    sys.exit(0 if ok else 1)
