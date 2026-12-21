"""Fetch every series needed by the report."""
import datetime as dt

from . import sources
from .config import FUNDS, SERIES


def fetch_all(today=None, log=print):
    today = today or dt.date.today()
    start = dt.date(today.year - 1, 12, 1)  # covers last year's close for YTD in early January too
    raw = {"start": start, "end": today, "series": {}, "errors": {}}
    for key, (src, code, _ccy, _desc, _proxy) in SERIES.items():
        try:
            raw["series"][key] = sources.FETCHERS[src](code, start, today)
            s = raw["series"][key]
            log(f"  {key:9s} {len(s):4d} gün  son {s.index[-1]:%Y-%m-%d}")
        except Exception as e:  # keep going; compute decides whether a fund can be reported
            raw["errors"][key] = repr(e)
            log(f"  {key:9s} HATA {e!r}")
    raw["usdtry"] = sources.tcmb_usd(start, today)
    log(f"  USDTRY    {len(raw['usdtry']):4d} gün  son {raw['usdtry'].index[-1]:%Y-%m-%d}")
    raw["funds"] = sources.tefas(list(FUNDS), start, today)
    for c, s in raw["funds"].items():
        log(f"  {c:9s} {len(s):4d} gün  son {s.index[-1]:%Y-%m-%d}")
    return raw
