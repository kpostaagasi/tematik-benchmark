"""Free official data sources. Every fetcher returns a pandas Series of daily levels indexed by date.

Endpoints were verified on 2026-12-21; they are undocumented site APIs and may change.
"""
import datetime as dt
import re
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
S = requests.Session()
S.headers["User-Agent"] = UA


def _retry(fn, tries=4, wait=5):
    for i in range(tries):
        try:
            return fn()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(wait * (i + 1))


def _series(pairs, name):
    s = pd.Series({pd.Timestamp(d): float(v) for d, v in pairs if v is not None}, name=name).sort_index()
    if s.empty:
        raise RuntimeError(f"{name}: boş seri")
    return s[~s.index.duplicated(keep="last")]


def nasdaq(code, start, end):
    def go():
        r = S.post("https://indexes.nasdaqomx.com/Index/HistoryData", timeout=60, data={
            "id": code, "startDate": f"{start:%Y-%m-%d}T00:00:00.000",
            "endDate": f"{end:%Y-%m-%d}T00:00:00.000", "timeOfDay": "EOD"})
        r.raise_for_status()
        return [(x["TimeStamp"][:10], x["Value"]) for x in r.json()["aaData"]]
    return _series(_retry(go), code)


def solactive(isin, start, end):
    def go():
        r = S.post("https://www.solactive.com/_actions/getDayHistoryChartData/", timeout=90,
                   headers={"Content-Type": "application/json", "Accept": "application/json",
                            "Referer": f"https://www.solactive.com/index/{isin}/"},
                   json={"isin": isin, "indexCreatingTimeStamp": 0,
                         "dayDate": int(time.time() * 1000)})
        r.raise_for_status()
        a = r.json()  # Astro "devalue" flat array: objects hold indexes into the array
        out = []
        for o in a:
            if isinstance(o, dict) and "timestamp" in o and "value" in o:
                ts = a[o["timestamp"]] / 1000 + 3600  # CET midnight -> safely inside the day in UTC
                out.append((dt.datetime.fromtimestamp(ts, dt.UTC).date().isoformat(), float(a[o["value"]])))
        return out
    s = _series(_retry(go), isin)
    return s[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]


def vettafi(slug, start, end, key="Net Total Return"):
    def go():
        r = S.get(f"https://vettafi-assets.b-cdn.net/JSON/{slug}_performance.json", timeout=60,
                  headers={"Referer": "https://www.vettafi.com/"})
        r.raise_for_status()
        return [(x["d"], x["l"]) for x in r.json()[key]]
    s = _series(_retry(go), slug)
    return s[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]


def indxx(code, start, end):
    def go():
        r = S.post("https://prod-api.indxx.com/api/v1/index/graph-data", timeout=60,
                   headers={"Origin": "https://www.indxx.com", "Referer": "https://www.indxx.com/"},
                   json={"filters": {"start_date": f"{start:%Y-%m-%d}T00:00:00.000Z",
                                     "end_date": f"{end:%Y-%m-%d}T23:59:59.999Z",
                                     "index_code": code, "benchmark_code": "INXTNT"}})
        r.raise_for_status()
        return [(x["index_date_string"], x["value"]) for x in r.json()["data"]["index_list"]]
    return _series(_retry(go), code)


def msci(code, start, end, variant="NETR"):
    def go():
        r = S.get("https://app2.msci.com/products/service/index/indexmaster/getLevelDataForGraph", timeout=60,
                  params={"currency_symbol": "USD", "index_variant": variant, "start_date": f"{start:%Y%m%d}",
                          "end_date": f"{end:%Y%m%d}", "data_frequency": "DAILY", "index_codes": code})
        r.raise_for_status()
        lv = r.json()["indexes"]["INDEX_LEVELS"]
        return [(dt.datetime.strptime(str(x["calc_date"]), "%Y%m%d").date().isoformat(), x["level_eod"]) for x in lv]
    return _series(_retry(go), code)


def bist(code, start, end):
    def go():
        r = S.get("https://www.borsaistanbul.com/graphic.php", timeout=60,
                  params={"veriTuru": "endeks-graphic", "indexCode": code},
                  headers={"Referer": "https://www.borsaistanbul.com/"})
        r.raise_for_status()
        j = r.json()
        if j.get("status") != "success":
            raise RuntimeError(f"BIST {code}: {j.get('status')}")
        return [(x["hisTs"][:10], x["clval"]) for x in j["data"]]
    s = _series(_retry(go), code)
    return s[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]


def _tcmb_day(d):
    try:
        r = S.get(f"https://www.tcmb.gov.tr/kurlar/{d:%Y%m}/{d:%d%m%Y}.xml", timeout=30)
        if r.status_code != 200:
            return None
        m = re.search(r'Kod="USD".*?<ForexBuying>([\d.]+)</ForexBuying>', r.text, re.S)
        return (d.isoformat(), float(m.group(1))) if m else None
    except requests.RequestException:
        return None


def tcmb_usd(start, end):
    """TCMB 15:30 indicative USD buying rate (ForexBuying), one XML per business day."""
    days = [start + dt.timedelta(n) for n in range((end - start).days + 1)]
    days = [d for d in days if d.weekday() < 5]
    with ThreadPoolExecutor(6) as ex:
        rows = [r for r in ex.map(_tcmb_day, days) if r]
    return _series(rows, "USDTRY")


TEFAS_URL = "https://www.tefas.gov.tr/api/funds/fonGnlBlgSiraliGetir"
TEFAS_HEADERS = {"Content-Type": "application/json", "Origin": "https://www.tefas.gov.tr",
                 "Referer": "https://www.tefas.gov.tr/"}


def tefas(codes, start, end, window=27, pause=10):
    """Daily unit prices for the given funds. TEFAS allows max ~1 month per request and rate-limits."""
    out = {c: {} for c in codes}
    a = start
    while a <= end:
        b = min(a + dt.timedelta(window), end)
        body = {"fonTipi": "YAT", "fonKodu": None, "aramaMetni": None, "fonTurKod": None, "fonGrubu": None,
                "sfonTurKod": None, "basTarih": f"{a:%Y%m%d}", "bitTarih": f"{b:%Y%m%d}", "basSira": 1,
                "bitSira": 100000, "fonTurAciklama": None, "dil": "TR", "kurucuKod": None}

        def go():
            r = S.post(TEFAS_URL, headers=TEFAS_HEADERS, json=body, timeout=180)
            r.raise_for_status()
            j = r.json()
            if j.get("resultList") is None:
                raise RuntimeError(f"TEFAS: {j.get('errorMessage')}")
            return j["resultList"]
        for x in _retry(go, wait=15):
            if x["fonKodu"] in out and x.get("fiyat") is not None:
                out[x["fonKodu"]][x["tarih"][:10]] = x["fiyat"]
        a = b + dt.timedelta(1)
        if a <= end:
            time.sleep(pause)
    return {c: _series(v.items(), c) for c, v in out.items()}


FETCHERS = {"nasdaq": nasdaq, "solactive": solactive, "vettafi": vettafi, "indxx": indxx,
            "msci": msci, "bist": bist}
