# KINGCOIN CHAIN FINDINGS

*KingCoin chain lane, 2026-12-10. Files: `kingcoin_chain.py` (ledger library),
`kingcoin_node.py` (node service). Everything else in mortar/ is READ-ONLY to
this lane.*

## Architecture (owner directive, 2026-12-10)

KingCoin is a **permissioned coin with up to 10 control nodes** — explicitly
NOT a from-scratch public blockchain. One append-only hash-chained event log,
fully verifiable by anyone who holds it:

- **Money events** (`mint`, `burn`, `deposit`, `amendment`) need **k-of-n
  control-node signatures** — default **5-of-10**. No single key holder can
  mint, burn, take a deposit, or change the rules alone.
- **Mover events** (`transfer`, `redeem`) need **only the mover's own
  signature**. Amendment II rides on this: a depositor may redeem up to 20%
  of their deposit per calendar day with one signature, no quorum
  (`kingcoin_protocol.py` is the mechanical protocol; the chain records the
  burn and enforces the 20%/day cap on-chain when a deposit record exists).
- **NAV is not on-chain.** It is a pure function of public closes (the
  `hb_nav.csv` lane) — anyone re-derives it; the chain only records events.
- **Trust law**: the coin never auto-submits anywhere. The chain records,
  humans move real money. Gossip is inbound-only; nothing pushes out.

### Provisioning semantics (honest note)

While the roster holds fewer than k keys, the threshold is the **FULL roster**
(unanimous). A 1-key roster means that one key signs money events; a 5-key
roster means all 5; from 5 keys up the constitutional **5-of-10** applies and
the 6th–10th keys dilute it back down to 5-of-n. This is deliberate and
visible: 5-of-10 is unmeetable with fewer than 5 keys, and "unanimous while
provisioning" is the strictest rule that can actually run. Deploy should
create genesis with all 10 keys up front (`--init-roster`), making it 5-of-10
from day one.

## Signature backend

**Ed25519 via `cryptography` 46.0.7** (measured on Rog: sign ~0.03 ms, verify
~0.08 ms per op). `nacl` 1.6.2 (PyNaCl) is also installed and would have
worked; `cryptography` was chosen because it gives PEM/PKCS8 private-key
files (the `node_<name>_key.pem` layout) and raw 32-byte public keys with a
Rust-backed, widely audited implementation. Keys: Ed25519PrivateKey.generate()
→ PKCS8 PEM on disk, raw-bytes hex in `node_<name>_pub.json`.

## Event format

```json
{"type", "payload", "seq", "ts", "prev_hash", "signer_pubkey", "sig"}
```

- Canonical JSON = sorted keys, no whitespace (`separators=(",",":")`).
- **Signing bytes** = canonical JSON of the event *without* its `sig`/`sigs`
  fields. Quorum events additionally carry `sigs: [{pubkey, sig}, ...]` from
  distinct control nodes (the single-sig form also verifies — it is just a
  quorum of one, and still must clear k).
- **Chain link**: `prev_hash` = sha256 of canonical JSON of the FULL previous
  event (signature included). So tampering ANY byte of ANY event — payload,
  signature, seq — breaks every `prev_hash` after it, and `verify_chain`
  (full replay: hash links + seq + signatures + quorum + balance feasibility
  + Amendment II cap) fails loudly.
- Genesis: `seq 0`, `prev_hash` = 64 zeros, single signature by the creating
  node. Genesis failure is caught early: a policy like k=5 with a roster that
  can never reach it is rejected at bootstrap.

## Pre-chain linkage (the existing 5-event ledger, never rewritten)

`data/house_bank/mint_ledger.jsonl` (genesis, deposit, christening,
amendment I, amendment II) is **pre-chain history** — untouched. The chain
genesis pins each of the 5 events by `sha256(canonical JSON)` digest and
carries the opening book forward:

| pin | pre-chain event | digest (first 16) |
|-----|-----------------|-------------------|
| 0 | genesis (2011-01-05, 1000 constitution units) | `647133a1e1843207` |
| 1 | deposit ($10,000 → 32.8127 units, 2026-12-10) | `5f6a6902483a7e28` |
| 2 | christening (KingCoin) | `d42c89a4a5ce499d` |
| 3 | amendment I (never re-equalise, x*y=k) | `43212e57f1d3198e` |
| 4 | amendment II (20%/day redemption) | `0a42ba02c8c047ea` |

`GET /health` → `pre_chain_verified: true` means the live file still digests
to every pin — the chain would refuse to silently ride a rewritten ledger.
Opening state: `constitution_genesis` 1000.0 units + `founding` 32.8127 units,
with the founding deposit registered ($10,000 AUD) so the 20%/day cap is
enforceable. The redemption protocol counts the founding 32.8127 as units
outstanding; the chain records both lines exactly as the ledger says.

## Node service (`kingcoin_node.py`)

stdlib `ThreadingHTTPServer`, house style, no frameworks. Default port 8477.

| endpoint | what |
|----------|------|
| `GET /health` | identity, pubkey, height, head hash, policy, roster size, `pre_chain_verified` |
| `GET /ledger` | full chain JSON (genesis first) |
| `GET /state` | derived unit book (units, deposits, policy, roster) |
| `GET /peers` | peers.json |
| `POST /event` | verify EVERYTHING (hash link, signatures, quorum, feasibility, cap) before appending; honest 400 error otherwise |
| `POST /gossip` | accept a peer's chain only if it shares our genesis, fully verifies, and is LONGER (longest-valid-chain for the permissioned net); otherwise refused with the reason |

Files under `data/house_bank/chain/`: `chain.jsonl` (the chain, canonical
JSON lines), `peers.json` (list, currently `[]`), `node_rog_pub.json`
(PUBLIC — committed), `node_rog_key.pem` (PRIVATE — gitignored via
`chain/.gitignore`, `*_key.pem`), `chain/.gitignore`.

**rog node pubkey (public, safe to share):**
`d55211cb733ab421de469317be380c1aecf1a31be2c5f97903dd58444e5a1311`
The founding account is bound to this key in genesis (`key_bindings`), so
whoever holds `node_rog_key.pem` can move the founding units — key custody
is the owner's action.

## Self-test results (all green)

`python kingcoin_chain.py` — **16/16 PASS**:
genesis bootstrap with pre-chain digests; mint(2-of-3 quorum) → deposit →
transfer → redeem → full `verify_chain`; state balances move correctly;
**tampered payload byte FAILS** verify_chain; **tampered signature byte
FAILS**; **wrong-signer transfer REJECTED**; **1-of-3 mint REJECTED under
k=2**; **non-control-node sigs REJECTED**; provisioning roster of 2:
1-of-2 REJECTED / unanimous 2-of-2 accepted; amendment grows roster 2→5
(quorum-gated); after growth single-sig mint REJECTED (k=5); full roster
5-of-5 quorum mint accepted; mover-only transfer still works;
**Amendment II cap enforced** (2nd redeem past 20%/day FAILS); save/load
round-trip verifies.

`python kingcoin_node.py selftest` — **13/13 PASS** (in-process HTTP on an
ephemeral port, temp chain file so the live chain stays clean, real rog key):
`GET /health`; health carries pubkey but never the private key;
`POST /event` rog-signed transfer accepted; `GET /state` shows founding
31.8127 / rog:test 1.0; **tampered event REJECTED** (400, honest error);
**wrong-signer REJECTED** (mover-only); **non-control-node mint REJECTED**;
lone control node can mint while provisioning (unanimous 1-of-1);
gossip of equal-length chain NOT adopted; gossip of tampered-longer chain
NOT adopted; gossip of longer valid chain ADOPTED (height 4);
`GET /ledger` full chain; `GET /peers`.

Live smoke test: `serve --port 8477` on Rog → `/health` height 1,
`pre_chain_verified: true`, policy 5-of-10, opening units carried from the
pre-chain.

## Deployment plan (NEXT — not this lane)

The chain software is done; wiring the other 3 nodes is the next owner
action. Exact commands:

1. **Key ceremony first (before any events!)** — generate a keypair on each
   machine (keys never leave their machine):
   - Lappy: `python3 kingcoin_node.py init --name lappy`
   - Ryan: `python3 kingcoin_node.py init --name ryan`
   - Edge VPS: `python3 kingcoin_node.py init --name edge`
   Then collect the three `node_<name>_pub.json` pubkeys (public, safe to
   copy).
2. **Re-create the Rog genesis with the full roster** (delete
   `data/house_bank/chain/chain.jsonl` — it is still height 1, nothing
   recorded yet — then):
   `python kingcoin_node.py init --name rog --init-roster <rog_pub>,<lappy_pub>,<ryan_pub>,<edge_pub>`
   → genesis roster of 4, unanimous-while-provisioning until the owner
   provisions up to 10, k=5 constitutional.
3. **Open the ports** (LAN + tailnet): rog serves 8477; each node serves on
   its own 8477. **peers.json wiring** — on each node, write
   `data/house_bank/chain/peers.json` as a JSON list of the OTHER nodes'
   URLs, e.g. on rog:
   `["http://192.168.0.33:8477", "http://192.168.0.209:8477"]`
4. **Run them**: `python kingcoin_node.py serve --port 8477` on each
   (a systemd unit / Task Scheduler entry per box is the follow-up).
5. **Gossip check**: `curl -X POST http://<rog>:8477/gossip -d
   '{"name":"lappy","chain":<lappy /ledger events>}'` — the longer valid
   chain wins; identical-height chains are refused (no re-org churn).

## Honest trust notes

- **Key custody is the owner's action.** Each `*_key.pem` is the power it
  holds: rog's key can move the founding units (it is bound to `founding`
  in genesis); once 5+ control keys exist, no single key can mint. Copying a
  PEM is copying that power — they never leave their machine, and they are
  never committed (`chain/.gitignore: *_key.pem`).
- **A node holder canNOT mint alone.** Money events need the quorum; the
  chain verifies k distinct control-node signatures on every replay, on
  every node. During provisioning (roster < k) the rule is unanimous — a
  single key still cannot mint once a second key exists.
- **The chain records; humans move money.** A `deposit` event does not move
  AUD, a `redeem` event does not sell VAS/PMGOLD — execution stays
  staging-only, the human places the orders (the coin never auto-submits
  anywhere).
- **Longest-valid-chain is honest, not Byzantine.** In this permissioned net
  a hostile node can feed you a longer chain only if it carries k-of-n
  valid signatures on every money event — forgery still requires k keys.
  What gossip can't fix: two honest nodes that both appended different
  mover events at the same height will simply refuse each other's chains
  (equal height). Reconciliation is a human step, by design at this scale.
- **Redemption cap enforcement depends on the deposit record.** The chain
  rejects redeems from accounts with no on-chain deposit (it refuses to
  enforce a cap it cannot verify) — the founding deposit came in through the
  pre-chain and is registered in genesis.
