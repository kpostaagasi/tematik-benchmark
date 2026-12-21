"""Method checks on synthetic data (no network)."""
import datetime as dt
import unittest

import numpy as np
import pandas as pd

from src import compute as C
from src.config import FUNDS, SERIES


def synthetic(seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2025-12-01", "2026-03-13")
    raw = {"series": {}, "errors": {}}
    for k in SERIES:
        raw["series"][k] = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, len(days))), index=days)
    raw["usdtry"] = pd.Series(np.linspace(43, 45, len(days)), index=days)
    fund_days = days.append(pd.DatetimeIndex([days[-1] + pd.Timedelta(days=3)]))
    raw["funds"] = {c: pd.Series(np.cumprod(1 + rng.normal(0, 0.01, len(fund_days))), index=fund_days) for c in FUNDS}
    return raw, days


class TestCompute(unittest.TestCase):
    def setUp(self):
        self.raw, self.days = synthetic()
        self.res = C.compute(self.raw, today=dt.date(2026, 3, 16))

    def test_periods(self):
        b = self.res["base"]
        self.assertEqual(self.res["end"], pd.Timestamp("2026-03-13"))
        self.assertEqual(b["Yıl başı"], pd.Timestamp("2025-12-31"))
        self.assertEqual(b["Ay başı"], pd.Timestamp("2026-02-27"))
        self.assertEqual(b["Hafta"], pd.Timestamp("2026-03-06"))
        self.assertEqual(b["3 Ay"], pd.Timestamp("2025-12-12"))

    def test_contributions_sum_to_benchmark(self):
        for code, f in self.res["funds"].items():
            for p in ["Hafta", "Ay başı", "3 Ay", "Yıl başı"]:
                self.assertAlmostEqual(f["legtable"][f"{p} katkı"].sum(), f["table"].loc[p, "Ölçüt"], places=10, msg=code)

    def test_daily_chaining_and_fx(self):
        f = self.res["funds"]["BVV"]
        d = self.res["days"]
        lv = pd.DataFrame({k: self.raw["series"][k].reindex(d) for k in ["NTTR", "XTKJS_G", "REPBR"]})
        lv["NTTR"] = lv["NTTR"] * self.raw["usdtry"].reindex(d)
        r = lv.pct_change().fillna(0)
        expect = (1 + 0.60 * r.NTTR + 0.25 * r.XTKJS_G + 0.15 * r.REPBR).prod() - 1
        self.assertAlmostEqual(f["table"].loc["Yıl başı", "Ölçüt"], expect, places=12)

    def test_aligned_fund_price_is_next_tefas_date(self):
        f = self.res["funds"]["BTE"]
        fp = self.raw["funds"]["BTE"]
        end = self.res["end"]
        y0 = self.res["base"]["Yıl başı"]
        nxt = lambda t: fp[fp.index > t].iloc[0]
        self.assertAlmostEqual(f["table"].loc["Yıl başı", "Fon"], nxt(end) / nxt(y0) - 1, places=12)
        self.assertAlmostEqual(f["table"].loc["Yıl başı", "Fon (aynı gün)"], fp[end] / fp[y0] - 1, places=12)

    def test_funds_sorted_by_ytd_gap(self):
        y = [f["table"].loc["Yıl başı", "Fark"] for f in self.res["funds"].values()]
        self.assertEqual(y, sorted(y, reverse=True))

    def test_stale_data_stops(self):
        with self.assertRaises(C.DataError):
            C.compute(self.raw, today=dt.date(2026, 3, 30))


if __name__ == "__main__":
    unittest.main()
