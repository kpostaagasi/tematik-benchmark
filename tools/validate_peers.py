"""Re-check the method and series choices against peer funds' published benchmark returns (needs network).

- Aktif Portföy CPU: %30 XTKJS getiri + %10 KYD 1A Kar Payı TL + %60 NTTR -> 2026 H1 published 59.934%
  (CPU uses period-start weights; reproduced exactly with XTKJS_CFCNTLTL).
- İstanbul Portföy IRO: %65 NQROBO NTR (NQROBON) + %35 KYD 1A Mevduat TL -> 2024 30.73%, 2025 45.08%
  (daily chaining, same-day close and TCMB rate).
Usage: python tools/validate_peers.py
"""
import datetime as dt
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import sources  # noqa: E402


def lv(s, fx, days, foreign):
    x = s.reindex(s.index.union(days)).ffill().reindex(days)
    if foreign:
        x = x * fx.reindex(fx.index.union(days)).ffill().reindex(days)
    return x


def daily(legs, days):
    r = sum(w * x.pct_change().fillna(0) for w, x in legs)
    return ((1 + r).prod() - 1) * 100


def fixed(legs, days):
    return sum(w * (x.iloc[-1] / x.iloc[0] - 1) for w, x in legs) * 100


def main():
    a, b = dt.date(2023, 12, 1), dt.date(2026, 7, 1)
    fx = sources.tcmb_usd(a, b)
    cal = sources.bist("XTKJS_CFCNTLTL", a, b)
    get = lambda f, c: f(c, a, b)
    nttr, nqn = get(sources.nasdaq, "NTTR"), get(sources.nasdaq, "NQROBON")
    xt, kar, mev = cal, get(sources.bist, "KARTL"), get(sources.bist, "MEVTL")

    d = cal.index[(cal.index >= "2025-12-31") & (cal.index <= "2026-06-30")]
    legs = [(0.30, lv(xt, fx, d, False)), (0.10, lv(kar, fx, d, False)), (0.60, lv(nttr, fx, d, True))]
    print(f"CPU 2026H1 published 59.934 | fixed-weight {fixed(legs, d):.3f} | daily {daily(legs, d):.3f}")
    for s, e, t in [("2023-12-29", "2024-12-31", 30.73), ("2024-12-31", "2025-12-31", 45.08)]:
        d = cal.index[(cal.index >= s) & (cal.index <= e)]
        legs = [(0.65, lv(nqn, fx, d, True)), (0.35, lv(mev, fx, d, False))]
        print(f"IRO {e[:4]} published {t} | daily {daily(legs, d):.3f}")


if __name__ == "__main__":
    main()
