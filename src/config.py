"""Fund benchmarks (from current prospectuses) and report parameters.

Prospectuses: BTE, BVV, RUT, MTD dated 31/10/2025; BTK dated 11/05/2026.
Series choices verified on 2026-12-21 (see README "Doğrulama"):
- "XTKJS Getiri" = XTKJS_CFCNTLTL for every fund (BTK included).
- RUT "Nasdaq CTA AI & Robotics Total Return (NQROBO)" = NQROBOT (NQROBO is the price index).
- MTD "S&P World Materials NTR (SPDL15UP)" is not freely available -> proxy MSCI World Materials NETR USD.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Leg:
    key: str          # series key in the raw data
    weight: float
    label: str        # short label used in the report


# Series catalogue: key -> (source, code, currency, description, proxy?)
SERIES = {
    "NTTR":       ("nasdaq",    "NTTR",            "USD", "NASDAQ-100 Technology Sector Total Return", False),
    "NQROBOT":    ("nasdaq",    "NQROBOT",         "USD", "Nasdaq CTA Artificial Intelligence & Robotics TR", False),
    "SOLHERO":    ("solactive", "DE000SLA9Q30",    "USD", "Solactive Video Games & Esports (NTR)", False),
    "SPACENT":    ("vettafi",   "space",           "USD", "VettaFi S-Network Space Net Total Return", False),
    "IBOTZN2":    ("indxx",     "IBOTZN2",         "USD", "Indxx Global Robotics & AI Thematic v2 (NTR)", False),
    "MSCIWMAT":   ("msci",      "106797",          "USD", "MSCI World Materials Net USD (vekil: S&P World Materials NTR)", True),
    "XTKJS_G":    ("bist",      "XTKJS_CFCNTLTL",  "TRY", "BIST Teknoloji Ağırlık Sınırlamalı Getiri", False),
    "XKMYA_G":    ("bist",      "XKMYA_CFNNTLTL",  "TRY", "BIST Kimya Petrol Plastik Getiri", False),
    "XMADN_G":    ("bist",      "XMADN_CFNNTLTL",  "TRY", "BIST Madencilik Getiri", False),
    "XILTM_G":    ("bist",      "XILTM_CFNNTLTL",  "TRY", "BIST İletişim Getiri", False),
    "REPBR":      ("bist",      "REPBR",           "TRY", "BIST-KYD O/N Repo (Brüt)", False),
    "KARTL":      ("bist",      "KARTL",           "TRY", "BIST-KYD 1 Aylık Kar Payı TL", False),
}

FUNDS = {
    "BTE": ("BV Portföy Oyun ve Teknoloji Değişken Fon", [
        Leg("SOLHERO", 0.45, "Solactive Video Games"),
        Leg("NTTR", 0.20, "Nasdaq-100 Tech TR"),
        Leg("XTKJS_G", 0.20, "BIST Teknoloji Getiri"),
        Leg("REPBR", 0.15, "KYD Repo Brüt"),
    ]),
    "MTD": ("BV Portföy Malzeme Teknolojileri Değişken Fon", [
        Leg("MSCIWMAT", 0.60, "World Materials (vekil)"),
        Leg("XKMYA_G", 0.15, "BIST Kimya Getiri"),
        Leg("XMADN_G", 0.10, "BIST Madencilik Getiri"),
        Leg("REPBR", 0.15, "KYD Repo Brüt"),
    ]),
    "RUT": ("BV Portföy Robotik ve Uzay Teknolojileri Değişken Fon", [
        Leg("SPACENT", 0.30, "VettaFi Space NTR"),
        Leg("IBOTZN2", 0.15, "Indxx Robotics & AI"),
        Leg("NQROBOT", 0.15, "Nasdaq CTA AI&Robotics TR"),
        Leg("XTKJS_G", 0.15, "BIST Teknoloji Getiri"),
        Leg("XILTM_G", 0.10, "BIST İletişim Getiri"),
        Leg("REPBR", 0.15, "KYD Repo Brüt"),
    ]),
    "BVV": ("BV Portföy Teknoloji Değişken Fon", [
        Leg("NTTR", 0.60, "Nasdaq-100 Tech TR"),
        Leg("XTKJS_G", 0.25, "BIST Teknoloji Getiri"),
        Leg("REPBR", 0.15, "KYD Repo Brüt"),
    ]),
    "BTK": ("BV Portföy Teknoloji Katılım Fonu", [
        Leg("NTTR", 0.60, "Nasdaq-100 Tech TR"),
        Leg("XTKJS_G", 0.30, "BIST Teknoloji Getiri"),
        Leg("KARTL", 0.10, "KYD 1A Kar Payı TL"),
    ]),
}

# Alert thresholds on fund minus benchmark, in percentage points.
ALERT_WEEK_PT = 2.0
ALERT_YTD_PT = 5.0

# Data freshness guard: stop (no mail) if the last common date is older than this.
MAX_STALE_DAYS = 4

for _code, (_name, _legs) in FUNDS.items():
    assert abs(sum(l.weight for l in _legs) - 1) < 1e-9, _code
    assert all(l.key in SERIES for l in _legs), _code
