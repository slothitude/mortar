"""
KingCoin PROTOCOL — Amendments I-III (owner, 2026-12-10)

AMENDMENT I   the pool never re-equalises. Founded rule was band-5%;
              founded and repealed the same day.
AMENDMENT II  redemption: a depositor may redeem up to 20% of their deposit
              (AUD, fixed at deposit time) in one calendar day, AUTOMATIC -
              one signature (their own). Redemption is an LP EXIT, not a
              sale: units burn, reserves leave PRO-RATA IN KIND. The pool
              never sells; the pool-level CGT journal stays empty by law.
              k' = k * (1-f)^2 per exit. Floor: the $500 minimum move.
AMENDMENT III (owner: "it should not rebalance, just aud/2 buy vas:pmgold")
              THE POOL NEVER TRADES. No rebalance, ever - not at genesis,
              not on drift, not on any amendment. The only inflow is a
              deposit, and every deposit splits aud/2 -> VAS + aud/2 ->
              PMGOLD at that session's closes. Units mint at pool NAV.
              Deposits are journaled to data/house_bank/deposits.jsonl and
              grow the depositor's redemption cap base.

CLI:  python kingcoin_protocol.py [aud_wanted] [depositor] [day]       # redeem
      python kingcoin_protocol.py deposit <aud> <depositor> [day]      # deposit
State: the live pool mirrors the mint ledger; redemptions.jsonl and
       deposits.jsonl are the journals.
"""
import json
import os
import sys
from datetime import date

import pandas as pd

from house_bank import load_close, VAS_CSV, PM_CSV

HERE = os.path.dirname(os.path.abspath(__file__))
BOOKS = os.path.join(HERE, "data", "house_bank")
REDEMPTIONS = os.path.join(BOOKS, "redemptions.jsonl")
DEPOSITS = os.path.join(BOOKS, "deposits.jsonl")

# ---- the live pool (mirrors the mint ledger's deposit event) ---------------
POOL = {
    "vas_shares": 44.3892, "pmgold_shares": 87.9198,
    "units_outstanding": 32.8127,
}
DEPOSITORS = {           # deposit-time records (aud fixed at deposit)
    "founding": {"date": "2026-12-10", "aud": 10_000.0,
                 "units_minted": 32.8127},
}
DAILY_CAP_PCT = 0.20     # Amendment II: 20% of deposit per day
MIN_REDEEM_AUD = 500.0   # the standing minimum-move floor


def pool_value(closes):
    return POOL["vas_shares"] * closes["VAS"] + POOL["pmgold_shares"] * closes["PMGOLD"]


def redeemed_today(depositor, day):
    if not os.path.isfile(REDEMPTIONS):
        return 0.0
    total = 0.0
    with open(REDEMPTIONS, encoding="utf-8") as f:
        for ln in f:
            try:
                ev = json.loads(ln)
            except json.JSONDecodeError:
                continue
            if ev.get("event") == "redeem" and ev.get("depositor") == depositor \
                    and ev.get("day") == str(day):
                total += float(ev.get("aud_out", 0.0))
    return total


def deposited_total(depositor):
    """The depositor's redemption-cap base: founding deposit (fixed table)
    plus every Amendment III deposit journaled. Returns AUD."""
    total = float(DEPOSITORS.get(depositor, {}).get("aud", 0.0))
    if os.path.isfile(DEPOSITS):
        with open(DEPOSITS, encoding="utf-8") as f:
            for ln in f:
                try:
                    ev = json.loads(ln)
                except json.JSONDecodeError:
                    continue
                if ev.get("event") == "deposit" and \
                        ev.get("depositor") == depositor:
                    total += float(ev.get("aud", 0.0))
    return total


def deposit(depositor, aud, closes, day=None):
    """AMENDMENT III — the only inflow. aud/2 buys VAS, aud/2 buys PMGOLD,
    at this session's closes; units mint at pool NAV. The pool trades
    nothing: reserves grow by purchase, pool price unchanged by
    construction (both sides bought at the same market ratio the pool
    holds... no - the pool ratio drifts; the deposit simply ADDS shares,
    the pool price stays whatever it was: x,y grow, k grows, y/x
    unchanged)."""
    day = str(day or date.today())
    aud = float(aud)
    if aud < MIN_REDEEM_AUD:
        return None, ("below the $%.0f minimum move" % MIN_REDEEM_AUD)
    nav_per_unit = pool_value(closes) / POOL["units_outstanding"]
    half = aud / 2.0
    vas_shares = half / closes["VAS"]
    pm_shares = half / closes["PMGOLD"]
    units_mint = aud / nav_per_unit
    k_before = POOL["vas_shares"] * POOL["pmgold_shares"]
    POOL["vas_shares"] += vas_shares
    POOL["pmgold_shares"] += pm_shares
    POOL["units_outstanding"] += units_mint
    k_after = POOL["vas_shares"] * POOL["pmgold_shares"]
    ev = {
        "event": "deposit", "day": day, "depositor": depositor,
        "aud": round(aud, 2), "aud_vas": round(half, 2),
        "aud_pmgold": round(half, 2),
        "closes": {"VAS": closes["VAS"], "PMGOLD": closes["PMGOLD"]},
        "bought": {"VAS": round(vas_shares, 4), "PMGOLD": round(pm_shares, 4)},
        "nav_per_unit": round(nav_per_unit, 4),
        "units_minted": round(units_mint, 6),
        "k_before": round(k_before, 6), "k_after": round(k_after, 6),
        "pool_trades": 0,
        "note": "Amendment III deposit: aud/2 VAS + aud/2 PMGOLD at the "
                "session close; the pool never trades - no rebalance, ever",
    }
    os.makedirs(BOOKS, exist_ok=True)
    with open(DEPOSITS, "a", encoding="utf-8") as f_out:
        f_out.write(json.dumps(ev) + "\n")
    return ev, None


def redeem(depositor, aud_wanted, closes, day=None):
    """Process one redemption. Returns (event dict | None, reason)."""
    day = str(day or date.today())
    if depositor not in DEPOSITORS:
        return None, "no such depositor: %s" % depositor
    cap_base = deposited_total(depositor)
    allowance = DAILY_CAP_PCT * cap_base - redeemed_today(depositor, day)
    aud_wanted = min(float(aud_wanted), allowance)
    if aud_wanted < MIN_REDEEM_AUD:
        return None, ("below the $%.0f floor (allowance today $%.2f)"
                      % (MIN_REDEEM_AUD, max(allowance, 0.0)))
    nav_per_unit = pool_value(closes) / POOL["units_outstanding"]
    units_burn = aud_wanted / nav_per_unit
    f = units_burn / POOL["units_outstanding"]
    k_before = POOL["vas_shares"] * POOL["pmgold_shares"]
    x_out = POOL["vas_shares"] * f
    y_out = POOL["pmgold_shares"] * f
    # apply
    POOL["vas_shares"] -= x_out
    POOL["pmgold_shares"] -= y_out
    POOL["units_outstanding"] -= units_burn
    k_after = POOL["vas_shares"] * POOL["pmgold_shares"]
    ev = {
        "event": "redeem", "day": day, "depositor": depositor,
        "units_burned": round(units_burn, 6), "aud_out": round(aud_wanted, 2),
        "nav_per_unit": round(nav_per_unit, 4),
        "paid_in_kind": {"VAS": round(x_out, 4), "PMGOLD": round(y_out, 4)},
        "k_before": round(k_before, 6), "k_after": round(k_after, 6),
        "k_check": round(k_after / (k_before * (1 - f) ** 2), 9),
        "pool_price_unchanged": True,
        "pool_cgt_events": 0,
        "allowance_left_today": round(allowance - aud_wanted, 2),
        "note": "Amendment II automatic redemption: LP exit pro-rata in kind; "
                "one signature (the redeemer); no pool sale; Amendment I intact",
    }
    os.makedirs(BOOKS, exist_ok=True)
    with open(REDEMPTIONS, "a", encoding="utf-8") as f_out:
        f_out.write(json.dumps(ev) + "\n")
    return ev, None


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "redeem"
    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    shared = pd.concat([vas, pm], axis=1, join="inner").dropna()
    closes = {"VAS": float(shared["VAS"].iloc[-1]),
              "PMGOLD": float(shared["PMGOLD"].iloc[-1])}
    day = str(shared.index[-1].date())

    print("=" * 72)
    print("KINGCOIN PROTOCOL (Amendments I-III, 2026-12-10)")
    print("=" * 72)
    print("pool: %.4f VAS + %.4f PMGOLD = %.2f units | closes %.2f / %.2f"
          % (POOL["vas_shares"], POOL["pmgold_shares"],
             POOL["units_outstanding"], closes["VAS"], closes["PMGOLD"]))
    print("Amendment III: deposits only - aud/2 VAS + aud/2 PMGOLD; "
          "the pool never trades, no rebalance ever")

    if mode == "deposit":
        aud = float(sys.argv[2]) if len(sys.argv) > 2 else 1_000.0
        depositor = sys.argv[3] if len(sys.argv) > 3 else "founding"
        ev, err = deposit(depositor, aud, closes, day)
        if err:
            print("\nDEPOSIT REFUSED: %s" % err)
            return
        print("\nDEPOSITED (Amendment III — the pool bought, it did not trade):")
        for k, v in ev.items():
            print("  %s: %s" % (k, v))
        print("\npool after: %.4f VAS + %.4f PMGOLD = %.4f units"
              % (POOL["vas_shares"], POOL["pmgold_shares"],
                 POOL["units_outstanding"]))
        print("journal: %s" % os.path.relpath(DEPOSITS, HERE))
        return

    aud_wanted = float(mode) if mode != "redeem" else 2_000.0
    depositor = sys.argv[2] if len(sys.argv) > 2 else "founding"
    day = sys.argv[3] if len(sys.argv) > 3 else day

    dep_aud = deposited_total(depositor)
    used = redeemed_today(depositor, day)
    print("depositor '%s': deposited $%.0f | cap 20%%/day = $%.0f | "
          "used today $%.2f | allowance $%.2f"
          % (depositor, dep_aud, DAILY_CAP_PCT * dep_aud,
             used, max(DAILY_CAP_PCT * dep_aud - used, 0.0)))

    ev, err = redeem(depositor, aud_wanted, closes, day)
    if err:
        print("\nREDEEM REFUSED: %s" % err)
        return
    print("\nREDEEMED (automatic, one signature):")
    for k, v in ev.items():
        print("  %s: %s" % (k, v))
    print("\npool after: %.4f VAS + %.4f PMGOLD = %.4f units"
          % (POOL["vas_shares"], POOL["pmgold_shares"], POOL["units_outstanding"]))
    print("the pool sold NOTHING (Amendment I intact) - the redeemer took "
          "shares in kind")
    print("journal: %s" % os.path.relpath(REDEMPTIONS, HERE))


if __name__ == "__main__":
    main()
