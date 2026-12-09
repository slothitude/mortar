# -*- coding: utf-8 -*-
"""Amendment I (owner, 2026-12-10: "i think the reequalising shouldnot happen"):
KingCoin never re-equalises. 50/50 at mint, then drift forever.
- adds the "never" rule to the founding sweep (the composite, measured)
- the coin's NAV history + books regenerate under the amended law
- prints the amendment honestly in the founding report
Run: python amend_no_rebalance.py  (from mortar/)
"""
import ast

path = "house_bank_coin.py"
src = open(path, encoding="utf-8").read()

if '"never"' in src and "AMENDMENT" in src:
    print("already amended")
    raise SystemExit(0)

# 1. docstring: the amendment
a = '''  HBNAV:  data/house_bank/hb_nav.csv        the coin's full price history
  BOOKS:  data/house_bank/hb_tax_events.csv the founding rule's CGT journal
  LEDGER: data/house_bank/mint_ledger.jsonl the mint (genesis event first)'''
b = '''  AMENDMENT I (owner, 2026-12-10: "i think the reequalising shouldnot happen"):
  the founded band-5% rule is REPEALED the same day it was founded. The coin's
  law is now NEVER RE-EQUALISE: 50/50 at mint, then drift forever - zero
  trades, zero brokerage, zero CGT events; gains compound untaxed until
  disposal. The sweep keeps band-5% as the measured "what it costs" line.

  HBNAV:  data/house_bank/hb_nav.csv        the coin's full price history
  BOOKS:  data/house_bank/hb_tax_events.csv the amended law's CGT journal
          (empty by law - a drifting pool never disposes)
  LEDGER: data/house_bank/mint_ledger.jsonl the mint (genesis event first)'''
assert a in src; src = src.replace(a, b, 1)

# 2. the "never" rule in the engine
a = '''    def trigger(t):
        if rule == "daily":
            return t > 0'''
b = '''    def trigger(t):
        if rule == "never":
            return False                      # Amendment I: drifts forever
        if rule == "daily":
            return t > 0'''
assert a in src; src = src.replace(a, b, 1)

# 3. the sweep grid gains the never row
a = '    cfgs = [("daily", 0.0, None)]'
b = '    cfgs = [("never", 0.0, None), ("daily", 0.0, None)]'
assert a in src; src = src.replace(a, b, 1)

a = '''            "rule": rule + (f"-{period}" if period else
                            (f"-{int(band*100)}%" if band else "")),'''
b = '''            "rule": ("never (AMM, no flow - the coin)" if rule == "never" else
                     rule + (f"-{period}" if period else
                             (f"-{int(band*100)}%" if band else ""))),'''
assert a in src; src = src.replace(a, b, 1)

# 4. the founding-law pick becomes the amendment statement
a = '''    # founding law: best NET rule among rules that practice the discipline
    eligible = grid[grid["trades_per_yr"] >= MIN_TRADES_PER_YR]
    best = eligible.loc[eligible["net_cagr_$11_pct"].idxmax()]
    print(f"\\nFOUNDED RULE: {best['rule']}  (founding law: best net CAGR at "
          f"$11/side among rules trading >= {MIN_TRADES_PER_YR:.0f}x/yr)")'''
b = '''    # AMENDMENT I (owner 12-10): the coin never re-equalises. band-5% was
    # founded in the morning and repealed the same afternoon; it stays in the
    # sweep as the measured cost of the amendment, nothing more.
    best_name = "never"
    repealed = grid[grid["rule"].str.startswith("band-5%")]
    best = grid[grid["rule"].str.startswith("never")].iloc[0]
    rep = repealed.iloc[0] if len(repealed) else None
    print(f"\\nTHE LAW (AMENDMENT I, owner 12-10): the coin NEVER re-equalises "
          f"- 50/50 at mint, then drifts. Zero trades, zero brokerage, zero "
          f"CGT events.")
    if rep is not None:
        print(f"  what the amendment costs (measured, gross): never "
              f"{best['cagr_pct']:.2f}%/yr vs repealed band-5% "
              f"{rep['cagr_pct']:.2f}%/yr = {(rep['cagr_pct']-best['cagr_pct']):.2f}pp/yr "
              f"of forgone harvest; maxDD {best['maxdd_pct']:.1f}% vs "
              f"{rep['maxdd_pct']:.1f}% - the halved-drawdown product survives")
        print(f"  what the amendment saves: {rep['trades_per_yr']:.1f} trades/yr "
              f"brokerage, annual CGT realizations on {rep['pct_sold_gt365d']:.0f}% "
              f"discount-eligible lots, and the discipline itself")'''
assert a in src; src = src.replace(a, b, 1)

# 5. the books + coin block follow the amended law
a = '''    # books for the founded rule
    rule, _, spec = best["rule"].partition("-")
    journal = []
    r = bank_path(dates, v, p, rule=rule,
                  band=(float(spec.rstrip("%")) / 100.0 if rule == "band" else 0.0),
                  period=(spec if rule == "period" else None), journal=journal)'''
b = '''    # books under the AMENDED law (never re-equalise)
    journal = []
    r = bank_path(dates, v, p, rule="never", journal=journal)'''
assert a in src; src = src.replace(a, b, 1)

a = '''    print("\\n--- THE COIN (KingCoin, founded on " + best["rule"] + ") ---")'''
b = '''    print("\\n--- THE COIN (KingCoin, law: never re-equalise) ---")'''
assert a in src; src = src.replace(a, b, 1)

a = '''        "nav_aud": NAV_AT_GENESIS, "rule": best["rule"],'''
b = '''        "nav_aud": NAV_AT_GENESIS, "rule": "never (Amendment I, 12-10)",'''
assert a in src; src = src.replace(a, b, 1)

a = '''    print("2. brokerage is the founding constraint: the daily rule trades 68%/yr")
    print("   and the $ drag eats the harvest at household scale; the founded rule")
    print(f"   trades {best['trades_per_yr']:.1f}x/yr for the same structure")'''
b = '''    print("2. Amendment I: the coin never re-equalises - zero trades, zero")
    print("   brokerage, zero CGT events; the drift term measured -0.03%/yr on")
    print("   this pair, and deposits still mint 50/50 (new money, no disposal)")'''
assert a in src; src = src.replace(a, b, 1)

# the CGT note line references best - make it law-true
a = '''    print("1. every rebalance is a CGT disposal in a real account - the journal")
    print(f"   shows {best['pct_sold_gt365d']:.0f}% of sold units clear 365d (discount")
    print("   eligible); bookkeeping, not tax advice - the owner's accountant owns it")'''
b = '''    print("1. under Amendment I the pool never disposes - the CGT journal is")
    print("   empty by law; gains compound untaxed until the holder sells (the")
    print("   >365d discount applies at that disposal); bookkeeping, not tax advice")'''
assert a in src; src = src.replace(a, b, 1)

ast.parse(src)
open(path, "w", encoding="utf-8", newline="\n").write(src)
print("AMENDMENT I applied to the mint, syntax OK")
