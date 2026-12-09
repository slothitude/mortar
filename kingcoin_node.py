"""
KingCoin NODE - the node service for the house coin's signed chain.

A permissioned control node (<= 10 in the whole network, owner directive
2026-12-10). stdlib http.server only (house style), no frameworks.

  GET  /health   liveness + identity + height + head hash + policy
  GET  /ledger   the full chain as JSON (genesis first, every event)
  GET  /state    the derived unit book (balances, deposits, policy, roster)
  GET  /peers    the peer list from peers.json
  POST /event    submit a fully-signed event - verified completely
                 (hash link, signatures, quorum, feasibility) before it
                 appends; rejected with an honest error otherwise
  POST /gossip   accept another node's chain ONLY if it shares our genesis,
                 is fully valid, and is LONGER than ours (longest-valid-chain
                 for this permissioned net). The coin never auto-submits
                 anywhere - gossip is inbound-only (trust law).

FILES (all under data/house_bank/chain/)
  node_<name>_key.pem   this node's Ed25519 PRIVATE key (PKCS8) - NEVER
                        printed, never committed (chain/.gitignore *_key.pem)
  node_<name>_pub.json  this node's PUBLIC key (safe to share)
  peers.json            peer list (default [])
  chain.jsonl           the chain itself (canonical JSON, one event/line)

USAGE
  python kingcoin_node.py                     serve on :8477
  python kingcoin_node.py serve --port 8477   same, explicit
  python kingcoin_node.py init [--init-roster k1,k2,...]   create genesis
  python kingcoin_node.py selftest            in-process HTTP self-test

QUORUM (from kingcoin_chain.py)
  mint / burn / deposit / amendment events need k-of-n control-node
  signatures (default 5-of-10; while the roster has fewer than k keys the
  threshold is the FULL roster). transfer / redeem need only the mover's
  own signature (Amendment II caps redeem at 20% of deposit per day).
"""
import argparse
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import kingcoin_chain as kc

HERE = os.path.dirname(os.path.abspath(__file__))
CHAIN_DIR = os.path.join(HERE, "data", "house_bank", "chain")
PEERS_FILE = os.path.join(CHAIN_DIR, "peers.json")
DEFAULT_PORT = 8477
DEFAULT_NAME = "rog"


# --------------------------------------------------------------------- files
def ensure_chain_dir(path=CHAIN_DIR):
    os.makedirs(path, exist_ok=True)
    gitignore = os.path.join(path, ".gitignore")
    if not os.path.isfile(gitignore):
        with open(gitignore, "w", encoding="utf-8") as f:
            f.write("# PRIVATE node keys never leave the machine\n*_key.pem\n")


def ensure_keypair(name, path=CHAIN_DIR):
    """Load or create this node's Ed25519 keypair. NEVER print the PEM."""
    ensure_chain_dir(path)
    pem_path = os.path.join(path, "node_%s_key.pem" % name)
    pub_path = os.path.join(path, "node_%s_pub.json" % name)
    if os.path.isfile(pem_path):
        with open(pem_path, "rb") as f:
            priv = kc.load_private_key(f.read())
    else:
        pem, _ = kc.generate_keypair()
        with open(pem_path, "wb") as f:
            f.write(pem)
        priv = kc.load_private_key(pem)
    pub_hex = priv.public_key().public_bytes(
        kc.Encoding.Raw, kc.PublicFormat.Raw).hex()
    if not os.path.isfile(pub_path):
        with open(pub_path, "w", encoding="utf-8") as f:
            json.dump({"name": name, "algo": "ed25519",
                       "pubkey": pub_hex,
                       "created": kc.now_ts()}, f, indent=2)
    return priv, pub_hex, pem_path, pub_path


def load_peers(path=PEERS_FILE):
    if not os.path.isfile(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            peers = json.load(f)
        return peers if isinstance(peers, list) else []
    except (json.JSONDecodeError, OSError):
        return []


# ---------------------------------------------------------------------- node
class KingCoinNode:
    """One control node: keys, chain file, HTTP surface."""

    def __init__(self, name=DEFAULT_NAME, port=DEFAULT_PORT,
                 key_dir=CHAIN_DIR, chain_path=None, init_roster=None,
                 peers_path=None):
        self.name = name
        self.port = port
        self.key_dir = key_dir
        self.chain_path = chain_path or os.path.join(key_dir, "chain.jsonl")
        self.peers_path = peers_path or os.path.join(key_dir, "peers.json")
        self.lock = threading.Lock()
        self.priv, self.pubkey, self.pem_path, self.pub_path = \
            ensure_keypair(name, key_dir)
        self.ledger = self._load_or_create(init_roster)

    # -- chain lifecycle -----------------------------------------------------
    def _load_or_create(self, init_roster):
        if os.path.isfile(self.chain_path):
            led = kc.Ledger.load(self.chain_path)
            return led
        led = kc.Ledger()
        roster = list(init_roster or [self.pubkey])
        bindings = {"founding": self.pubkey}  # owner's founding units bound
        gen = led.make_genesis(self.priv, control_nodes=roster,
                               key_bindings=bindings)
        led.bootstrap(gen)
        led.save(self.chain_path)
        print("[node %s] new genesis written: %s (pre-chain pinned by digest)"
              % (self.name, self.chain_path))
        return led

    def _save(self):
        self.ledger.save(self.chain_path)

    # -- operations ----------------------------------------------------------
    def accept_event(self, event):
        """Verify fully, append, persist. Returns (ok, detail)."""
        with self.lock:
            try:
                ev = self.ledger.append(event)
            except kc.LedgerError as e:
                return False, str(e)
            self._save()
            return True, {"seq": ev["seq"], "head_hash": self.ledger.head_hash}

    def accept_gossip(self, peer_name, their_events):
        """Longest-valid-chain for this permissioned net.

        Adopt another node's chain only if: same genesis (same chain!),
        fully valid on replay, and longer than ours. Otherwise refuse with
        the honest reason. Returns (adopted, reason).
        """
        with self.lock:
            mine = self.ledger.events()
            if not isinstance(their_events, list) or not their_events:
                return False, "gossip body must be {\"chain\": [events...]}"
            if kc.event_hash(their_events[0]) != kc.event_hash(mine[0]):
                return False, "divergent genesis - not our chain"
            ok, err, _st = self.ledger.verify_chain(their_events)
            if not ok:
                return False, "their chain fails verification: %s" % err
            if len(their_events) <= len(mine):
                return False, ("not longer (theirs %d, ours %d) - keeping ours"
                               % (len(their_events), len(mine)))
            tmp = self.chain_path + ".gossip"
            with open(tmp, "w", encoding="utf-8") as f:
                for ev in their_events:
                    f.write(kc.canon(ev) + "\n")
            os.replace(tmp, self.chain_path)
            self.ledger = kc.Ledger.load(self.chain_path)
            print("[node %s] adopted chain from %s (%d events, height %d)"
                  % (self.name, peer_name or "?", len(their_events),
                     self.ledger.height))
            return True, {"height": self.ledger.height,
                          "head_hash": self.ledger.head_hash}

    def health(self):
        pre_ok = all(m["matches_genesis"]
                     for m in self.ledger.verify_pre_chain())
        with self.lock:
            return {
                "ok": True,
                "service": "kingcoin-node",
                "name": self.name,
                "pubkey": self.pubkey,
                "height": self.ledger.height,
                "head_hash": self.ledger.head_hash,
                "policy": self.ledger.state()["policy"],
                "control_nodes": len(self.ledger.state()["control_nodes"]),
                "peers": len(load_peers(self.peers_path)),
                "pre_chain_verified": pre_ok,
                "backend": "ed25519 (cryptography)",
            }


# --------------------------------------------------------------------- HTTP
def make_handler(node):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            length = int(self.headers.get("Content-Length", 0))
            if length <= 0:
                raise ValueError("empty body")
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def log_message(self, fmt, *args):  # quiet console
            pass

        def do_GET(self):
            path = self.path.split("?")[0].rstrip("/") or "/"
            if path == "/health":
                self._send(200, node.health())
            elif path == "/ledger":
                with node.lock:
                    self._send(200, {
                        "name": node.name, "height": node.ledger.height,
                        "head_hash": node.ledger.head_hash,
                        "events": node.ledger.events()})
            elif path == "/state":
                with node.lock:
                    self._send(200, node.ledger.state())
            elif path == "/peers":
                self._send(200, {"peers": load_peers(node.peers_path)})
            else:
                self._send(404, {"ok": False,
                                 "error": "no such endpoint %s" % path})

        def do_POST(self):
            path = self.path.split("?")[0].rstrip("/") or "/"
            try:
                body = self._body()
            except (ValueError, json.JSONDecodeError) as e:
                self._send(400, {"ok": False,
                                 "error": "bad JSON body: %s" % e})
                return
            if path == "/event":
                ok, detail = node.accept_event(body)
                self._send(200 if ok else 400, {"ok": ok, **(
                    {"seq": detail["seq"], "head_hash": detail["head_hash"]}
                    if ok else {"error": detail})})
            elif path == "/gossip":
                peer = body.get("name", "") if isinstance(body, dict) else ""
                chain = body.get("chain", []) if isinstance(body, dict) else body
                adopted, reason = node.accept_gossip(peer, chain)
                self._send(200, {"adopted": adopted,
                                 "reason": reason if isinstance(reason, str)
                                 else None,
                                 **(reason if isinstance(reason, dict) else {})})
            else:
                self._send(404, {"ok": False,
                                 "error": "no such endpoint %s" % path})

    return Handler


def serve(node=None, port=DEFAULT_PORT, name=DEFAULT_NAME, init_roster=None):
    node = node or KingCoinNode(name=name, port=port, init_roster=init_roster)
    print("=" * 72)
    print("KINGCOIN NODE '%s' - Ed25519 control node (permissioned, <=10)" %
          node.name)
    print("pubkey: %s" % node.pubkey)
    print("chain : %s (height %d)" % (node.chain_path, node.ledger.height))
    print("policy: %s" % json.dumps(node.ledger.state()["policy"]))
    print("=" * 72)
    httpd = ThreadingHTTPServer(("0.0.0.0", port), make_handler(node))
    print("listening on 0.0.0.0:%d  (GET /health /ledger /state /peers, "
          "POST /event /gossip)" % port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[node %s] shutting down" % node.name)
    finally:
        httpd.server_close()


# ------------------------------------------------------------------ self-test
def _line(label, ok, detail=""):
    print("  [%s] %s%s" % ("PASS" if ok else "FAIL", label,
                           (" - " + detail) if detail else ""))
    return ok


def selftest(name=DEFAULT_NAME):
    print("=" * 72)
    print("KINGCOIN NODE SELF-TEST (in-process HTTP, temp chain file)")
    print("=" * 72)
    ok_all = True

    # the node uses THIS machine's real rog key, but a TEMP chain file so the
    # live chain stays clean
    tmpdir = tempfile.mkdtemp(prefix="kingcoin_node_selftest_")
    tmp_chain = os.path.join(tmpdir, "chain.jsonl")
    tmp_peers = os.path.join(tmpdir, "peers.json")
    node = KingCoinNode(name=name, key_dir=CHAIN_DIR, chain_path=tmp_chain,
                        peers_path=tmp_peers)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(node))
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d" % port

    import urllib.request
    import urllib.error

    def get(path):
        with urllib.request.urlopen(base + path, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))

    def post(path, obj):
        data = json.dumps(obj).encode("utf-8")
        req = urllib.request.Request(base + path, data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    status, health = get("/health")
    ok_all &= _line("GET /health", status == 200 and health.get("ok")
                    and health.get("height") == 1
                    and health.get("pre_chain_verified") is True)
    _pub = health.get("pubkey", "")
    ok_all &= _line("health carries the rog pubkey (never the private key)",
                    len(_pub) == 64 and _pub == node.pubkey)

    # a mover-only transfer signed by the rog key
    xfer = kc.make_event("transfer",
                         {"from": "founding", "to": "rog:test",
                          "units": 1.0,
                          "note": "node self-test transfer (Amendment II lane)"},
                         1, node.ledger.head_hash, node.priv)
    status, resp = post("/event", xfer)
    ok_all &= _line("POST /event (rog-signed transfer) accepted",
                    status == 200 and resp.get("ok") and resp.get("seq") == 1)

    status, state = get("/state")
    units = state.get("units", {})
    ok_all &= _line("GET /state shows the transfer (founding -1.0, rog:test +1.0)",
                    abs(units.get("founding", 0.0) - (32.8127 - 1.0)) < 1e-9
                    and abs(units.get("rog:test", 0.0) - 1.0) < 1e-9,
                    "founding=%s rog:test=%s" % (units.get("founding"),
                                                 units.get("rog:test")))

    # tampered event rejects
    bad = kc.make_event("transfer", {"from": "founding", "to": "rog:test",
                                     "units": 0.5, "note": "will be tampered"},
                        2, node.ledger.head_hash, node.priv)
    bad["payload"]["units"] = 99.0          # one byte of payload, post-signature
    status, resp = post("/event", bad)
    ok_all &= _line("tampered event REJECTED (400, honest error)",
                    status == 400 and not resp.get("ok"), resp.get("error", "")[:70])

    # wrong signer rejects
    stranger = kc.load_private_key(kc.generate_keypair()[0])
    wrong = kc.make_event("transfer", {"from": "founding", "to": "rog:test",
                                       "units": 0.5}, 2,
                          node.ledger.head_hash, stranger)
    status, resp = post("/event", wrong)
    ok_all &= _line("wrong-signer event REJECTED (mover-only)",
                    status == 400 and not resp.get("ok"), resp.get("error", "")[:70])

    # quorum law holds over HTTP: a NON-control-node signature cannot mint
    stranger_key = kc.load_private_key(kc.generate_keypair()[0])
    mint = kc.make_event("mint", {"to": "rog:test", "units": 5.0}, 2,
                         node.ledger.head_hash, stranger_key)
    status, resp = post("/event", mint)
    ok_all &= _line("non-control-node mint REJECTED (quorum-gated type)",
                    status == 400 and not resp.get("ok"), resp.get("error", "")[:70])

    # honest provisioning semantics: this node's genesis has a 1-key roster,
    # and the rule is unanimous-while-provisioning - so the LONE control node
    # can mint (all existing control nodes signed), upgrading to 5-of-10
    # automatically once the roster reaches 5 keys
    solo = kc.make_event("mint", {"to": "rog:test", "units": 5.0,
                                  "note": "unanimous provisioning mint (roster "
                                          "of 1 = unanimous)"},
                         2, node.ledger.head_hash, node.priv)
    status, resp = post("/event", solo)
    ok_all &= _line("lone control node CAN mint while provisioning "
                    "(unanimous 1-of-1, 5-of-10 at full roster)",
                    status == 200 and resp.get("ok"), resp.get("error", ""))

    # gossip: same-length chain refused, tampered-longer refused, longer valid adopted
    mine = node.ledger.events()
    status, resp = post("/gossip", {"name": "peer-a", "chain": mine})
    ok_all &= _line("gossip of equal-length chain NOT adopted",
                    status == 200 and not resp.get("adopted"), resp.get("reason", ""))

    # probe moves FROM founding (bound to the rog key) - the mover-only law
    longer = kc.make_event("transfer", {"from": "founding", "to": "rog:test",
                                        "units": 0.25, "note": "gossip probe"},
                           len(mine), kc.event_hash(mine[-1]), node.priv)
    tampered_chain = mine + [longer]
    tampered_chain[-1]["payload"]["units"] = 9.99
    status, resp = post("/gossip", {"name": "peer-b", "chain": tampered_chain})
    ok_all &= _line("gossip of tampered-longer chain NOT adopted",
                    status == 200 and not resp.get("adopted"),
                    resp.get("reason", "")[:70])

    good_longer = kc.make_event("transfer", {"from": "founding", "to": "rog:test",
                                             "units": 0.25, "note": "gossip probe"},
                                len(mine), kc.event_hash(mine[-1]), node.priv)
    status, resp = post("/gossip", {"name": "peer-c",
                                    "chain": mine + [good_longer]})
    ok_all &= _line("gossip of longer VALID chain adopted",
                    status == 200 and resp.get("adopted")
                    and resp.get("height") == len(mine) + 1,
                    resp.get("reason") or "")

    status, ledger = get("/ledger")
    ok_all &= _line("GET /ledger returns the full adopted chain",
                    status == 200 and ledger.get("height") == len(mine) + 1
                    and isinstance(ledger.get("events"), list)
                    and len(ledger["events"]) == len(mine) + 1)

    status, peers = get("/peers")
    ok_all &= _line("GET /peers returns the peer list", status == 200
                    and isinstance(peers.get("peers"), list))

    httpd.shutdown()
    httpd.server_close()
    for f in (tmp_chain, tmp_peers):
        if os.path.isfile(f):
            os.remove(f)
    try:
        os.rmdir(tmpdir)
    except OSError:
        pass

    print("-" * 72)
    print("KINGCOIN NODE SELF-TEST: %s" % ("ALL PASS" if ok_all else
                                           "FAILURES ABOVE"))
    return ok_all


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="KingCoin control node")
    ap.add_argument("command", nargs="?", default="serve",
                    choices=["serve", "init", "selftest"])
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--name", default=DEFAULT_NAME)
    ap.add_argument("--init-roster", default=None,
                    help="comma-separated control-node pubkeys for genesis "
                         "(init only; provisioning all keys BEFORE the first "
                         "events means 5-of-10 from day one)")
    args = ap.parse_args()

    if args.command == "selftest":
        ok = selftest(name=args.name)
        sys.exit(0 if ok else 1)

    roster = None
    if args.init_roster:
        roster = [p.strip() for p in args.init_roster.split(",") if p.strip()]

    if args.command == "init":
        ensure_chain_dir()
        chain_path = os.path.join(CHAIN_DIR, "chain.jsonl")
        if os.path.isfile(chain_path):
            led = kc.Ledger.load(chain_path)
            print("chain exists: %s (height %d) - init is a no-op"
                  % (chain_path, led.height))
        else:
            node = KingCoinNode(name=args.name, chain_path=chain_path,
                                init_roster=roster)
            print("genesis created at %s" % chain_path)
        if not os.path.isfile(PEERS_FILE):
            with open(PEERS_FILE, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)
            print("peers file created: %s (empty default)" % PEERS_FILE)
        priv, pub, pem_path, pub_path = ensure_keypair(args.name)
        print("node   : %s" % args.name)
        print("pubkey : %s" % pub)
        print("pub key file : %s" % pub_path)
        print("private key at: %s (NEVER printed, NEVER committed)"
              % pem_path)
        return

    serve(port=args.port, name=args.name, init_roster=roster)


if __name__ == "__main__":
    main()
