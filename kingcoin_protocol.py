"""
KingCoin REDEMPTION PROTOCOL — Amendment II (owner, 2026-12-10):
"allow the automatic selling of up to 20% of their deposit in one day"

THE LAW
  A depositor may redeem up to 20% of their deposit (AUD, fixed at deposit
  time) in one calendar day, AUTOMATICALLY - one signature (their own), no
  quorum, no human broker step at the ledger level.
  * Redemption is an LP EXIT, not a sale: units burn, reserves leave the
    pool PRO-RATA IN KIND (VAS + PMGOLD shares). The pool never sells -
    Amendment I (never re-equalise) stays intact; the pool-level CGT
    journal stays empty by law.
  * Pool price is unchanged by any redemption (pro-rata keeps y/x); the
    invariant shrinks with the pool: k' = k * (1-f)^2.
  * Cap: 20% of deposit per calendar day, no rollover. Floor: the $500
    minimum move applies. Worst case a depositor is fully out in 5 days.
  * The redeemer's CGT event is on THEIR units at THEIR cost basis -
    the pool's books are untouched by any exit.

CLI:  python kingcoin_protocol.py [aud_wanted] [depositor] [day]
      (defaults: demo 2000 AUD, "founding", today)
State: reads the live pool from BANK_MINT-equivalent constants + the tapes;
       redeemed-today state lives in data/house_bank/redemptions.jsonl.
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


def redeem(depositor, aud_wanted, closes, day=None):
    """Process one redemption. Returns (event dict | None, reason)."""
    day = str(day or date.today())
    if depositor not in DEPOSITORS:
        return None, "no such depositor: %s" % depositor
    dep = DEPOSITORS[depositor]
    allowance = DAILY_CAP_PCT * dep["aud"] - redeemed_today(depositor, day)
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
    aud_wanted = float(sys.argv[1]) if len(sys.argv) > 1 else 2_000.0
    depositor = sys.argv[2] if len(sys.argv) > 2 else "founding"
    day = sys.argv[3] if len(sys.argv) > 3 else None

    vas = load_close(VAS_CSV, "VAS")
    pm = load_close(PM_CSV, "PMGOLD")
    shared = pd.concat([vas, pm], axis=1, join="inner").dropna()
    closes = {"VAS": float(shared["VAS"].iloc[-1]),
              "PMGOLD": float(shared["PMGOLD"].iloc[-1])}
    day = day or str(shared.index[-1].date())

    print("=" * 72)
    print("KINGCOIN REDEMPTION PROTOCOL (Amendment II, 2026-12-10)")
    print("=" * 72)
    print("pool: %.4f VAS + %.4f PMGOLD = %.2f units | closes %.2f / %.2f"
          % (POOL["vas_shares"], POOL["pmgold_shares"],
             POOL["units_outstanding"], closes["VAS"], closes["PMGOLD"]))
    dep = DEPOSITORS[depositor]
    used = redeemed_today(depositor, day)
    print("depositor '%s': deposit $%.0f (%s) | cap 20%%/day = $%.0f | "
          "used today $%.2f | allowance $%.2f"
          % (depositor, dep["aud"], dep["date"], DAILY_CAP_PCT * dep["aud"],
             used, max(DAILY_CAP_PCT * dep["aud"] - used, 0.0)))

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
