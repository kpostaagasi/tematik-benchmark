"""Benchmark construction and fund-vs-benchmark metrics.

Method (decided with Kamil, 2026-12-21; to be confirmed with BV fund operations):
- Benchmark return is the weighted sum of component daily returns, chained daily (daily rebalancing).
- Foreign (USD) indices: close of the same date t times the TCMB 15:30 USD buying rate dated t.
  This convention reproduced a peer fund's published benchmark (İstanbul Portföy IRO) within 0.03 pt.
- Calendar: Borsa İstanbul trading days. Missing foreign closes (US/EU holidays) carry the last value.
- Fund return: TEFAS unit price change (net of fees).
- Timing: the TEFAS price dated D is computed from the closes of the previous trading day (a Monday
  price exists on Monday morning). The main gap therefore pairs the benchmark on day t with the
  fund's next TEFAS price after t ("zaman uyumlu"); this cut weekly gap volatility ~40% in 2026.
  The same-date gap used in official performance reports is shown alongside ("resmi yöntem").
"""
import datetime as dt

import numpy as np
import pandas as pd

from .report_text import pt
from .config import ALERT_WEEK_PT, ALERT_YTD_PT, FUNDS, MAX_STALE_DAYS, SERIES


class DataError(RuntimeError):
    pass


def _asof(s, days):
    return s.reindex(s.index.union(days)).sort_index().ffill().reindex(days)


def try_levels(raw, key, days):
    s = raw["series"][key]
    lv = _asof(s, days)
    if SERIES[key][2] == "USD":
        lv = lv * _asof(raw["usdtry"], days)
    return lv


def periods(days, end):
    """Base dates (last trading day before each period) for week / MTD / YTD."""
    d = days[days <= end]
    prev = lambda cond: d[cond][-1] if cond.any() else d[0]
    return {
        "Hafta": prev(d <= end - pd.Timedelta(days=7)),
        "Ay başı": prev(d < pd.Timestamp(end.year, end.month, 1)),
        "3 Ay": prev(d <= end - pd.DateOffset(months=3)),
        "Yıl başı": prev(d < pd.Timestamp(end.year, 1, 1)),
    }


def compute(raw, today=None):
    today = pd.Timestamp(today or dt.date.today())
    cal = raw["series"].get("XTKJS_G")
    if cal is None:
        raise DataError("BIST takvim serisi (XTKJS getiri) çekilemedi")
    days = cal.index
    # the aligned comparison needs a fund price dated after the last benchmark day
    fund_last = min(s.index[-1] for s in raw["funds"].values())
    if fund_last <= days[-1]:
        late = [c for c, s in raw["funds"].items() if s.index[-1] <= days[-1]]
        raise DataError(f"{days[-1]:%d.%m.%Y} kapanışını yansıtan TEFAS fiyatı henüz yok ({', '.join(late)}); "
                        "rapor eksik haftayla gönderilmedi")
    end = days[-1]
    if (today - end).days > MAX_STALE_DAYS:
        raise DataError(f"Son ortak veri günü {end:%d.%m.%Y}, {MAX_STALE_DAYS} günden eski")
    base = periods(days, end)
    ytd0 = base["Yıl başı"]
    first = min(base.values())                       # 3-month base precedes Jan 1 in Q1
    d = days[(days >= first) & (days <= end)]
    dy = d[d >= ytd0]                                # charts and daily sheets: year to date

    res = {"end": end, "base": base, "days": dy, "funds": {}, "stale": [], "missing": []}
    for key, s in raw["series"].items():
        if (end - s.index[-1]).days > 5:
            res["stale"].append((key, s.index[-1]))
    res["missing"] = sorted(raw.get("errors", {}))

    for code, (name, legs) in FUNDS.items():
        miss = [l.key for l in legs if l.key not in raw["series"]]
        if miss:
            res["funds"][code] = {"name": name, "error": "Eksik seri: " + ", ".join(miss)}
            continue
        lv = pd.DataFrame({l.key: try_levels(raw, l.key, d) for l in legs})
        if lv.iloc[0].isna().any():
            bad = list(lv.columns[lv.iloc[0].isna()])
            res["funds"][code] = {"name": name, "error": "Dönem başı değeri yok: " + ", ".join(bad)}
            continue
        r = lv.pct_change().fillna(0.0)
        w = pd.Series({l.key: l.weight for l in legs})
        br = (r * w).sum(axis=1)
        bidx = (1 + br).cumprod()                       # benchmark index, 1.0 at YTD base
        fp = raw["funds"][code]
        same = _asof(fp, d)
        nxt_pos = fp.index.searchsorted(d, side="right")       # first TEFAS date strictly after t
        aligned = pd.Series(fp.values[nxt_pos], index=d)
        fidx = aligned / aligned.iloc[0]
        sidx = same / same.iloc[0]

        rows, contrib = [], {}
        for pname, b0 in base.items():
            fr = fidx[end] / fidx[b0] - 1
            fr_same = sidx[end] / sidx[b0] - 1
            bret = bidx[end] / bidx[b0] - 1
            win = d[(d > b0) & (d <= end)]
            growth = bidx.shift(1).reindex(win) / bidx[b0]   # chained contribution weights
            contrib[pname] = {l.key: float((w[l.key] * r.loc[win, l.key] * growth).sum()) for l in legs}
            rows.append({"Dönem": pname, "Başlangıç": b0, "Fon": fr, "Ölçüt": bret, "Fark": fr - bret,
                         "Fon (aynı gün)": fr_same, "Fark (aynı gün)": fr_same - bret})
        tab = pd.DataFrame(rows).set_index("Dönem")
        legtab = pd.DataFrame([{
            "Bileşen": l.label, "Seri": SERIES[l.key][3], "Ağırlık": l.weight, "Vekil": SERIES[l.key][4],
            **{f"{p} getiri": lv[l.key][end] / lv[l.key][base[p]] - 1 for p in base},
            **{f"{p} katkı": contrib[p][l.key] for p in base},
        } for l in legs])
        wk, ytd = tab.loc["Hafta", "Fark"] * 100, tab.loc["Yıl başı", "Fark"] * 100
        alerts = []
        if abs(wk) > ALERT_WEEK_PT:
            alerts.append(f"Haftalık fark {pt(wk / 100)} puan (eşik ±{ALERT_WEEK_PT:g})")
        if abs(ytd) > ALERT_YTD_PT:
            alerts.append(f"Yıl başından fark {pt(ytd / 100)} puan (eşik ±{ALERT_YTD_PT:g})")
        rebase = lambda s: s.loc[dy] / s[ytd0]       # rebase to 1.0 at the YTD base
        res["funds"][code] = {
            "name": name, "legs": legs, "table": tab, "legtable": legtab,
            "fund_idx": rebase(fidx), "fund_idx_same": rebase(sidx), "bench_idx": rebase(bidx),
            "fund_idx_full": fidx, "bench_idx_full": bidx,      # whole window (3-month base may precede YTD)
            "fund_dates": pd.Index(fp.index[nxt_pos])[d >= ytd0], "bench_daily": br.loc[dy], "levels": lv.loc[dy],
            "alerts": alerts, "has_proxy": any(SERIES[l.key][4] for l in legs),
        }
    # funds ordered by YTD gap (fund - benchmark), best first; funds that failed go last
    res["funds"] = dict(sorted(res["funds"].items(),
                               key=lambda kv: -kv[1]["table"].loc["Yıl başı", "Fark"] if "table" in kv[1] else float("inf")))
    return res
