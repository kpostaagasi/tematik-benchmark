"""Shared labels, formatting and the mail summary."""
import pandas as pd

from .config import ALERT_WEEK_PT, ALERT_YTD_PT

TITLE = "Tematik Fonlar · Karşılaştırma Ölçütü Takibi"
PERIODS = ["Hafta", "Ay başı", "Yıl başı"]
PERIOD_LABEL = {"Hafta": "1 Hafta", "Ay başı": "Ay başından", "Yıl başı": "Yıl başından"}


def _num(v, d):
    return f"{abs(v):.{d}f}".replace(".", ",")


def pct(x, d=2):
    """0.0135 -> '+%1,35' (Turkish style)."""
    if x is None or pd.isna(x):
        return "—"
    return ("-" if x < 0 else "+") + "%" + _num(x * 100, d)


def pt(x, d=2):
    """0.0135 -> '+1,35' (percentage points)."""
    if x is None or pd.isna(x):
        return "—"
    return ("-" if x < 0 else "+") + _num(x * 100, d)


def notes(res):
    out = [
        "Ölçüt getirisi bileşenlerin günlük getirilerinin ağırlıklı toplamıyla, günlük zincirlenerek hesaplanır. "
        "Yabancı endeksler aynı günün kapanışı ve TCMB 15:30 gösterge USD alış kuruyla TL'ye çevrilir.",
        "Fark = fon getirisi − ölçüt getirisi (puan). Ana fark zaman uyumludur: t günü ölçüt, fonun t'den sonraki ilk "
        "TEFAS fiyatıyla eşlenir (TEFAS fiyatı önceki günün kapanışlarını yansıtır). \"Aynı gün\" sütunu performans "
        "sunum raporlarındaki resmi eşleştirmedir.",
        f"Uyarı: haftalık fark ±{ALERT_WEEK_PT:g} puanı veya yıl başından fark ±{ALERT_YTD_PT:g} puanı aşarsa.",
        "MTD'nin %60'lık S&P World Materials NTR bacağı ücretsiz kaynaklardan çekilemediği için yerine MSCI World "
        "Materials Net USD kullanılır (vekil seri). 18.12.2025–18.12.2026 ölçümünde haftalık fark standart sapması "
        "0,28 puan, 1 yıllık fark -0,59 puandı (USD, endeks bazında).",
        "Fon getirileri yönetim ücreti düşülmüş net getiridir; ölçütte ücret yoktur.",
    ]
    if res["missing"]:
        out.append("Çekilemeyen seriler: " + ", ".join(res["missing"]))
    if res["stale"]:
        out.append("Güncel olmayan seriler: " + ", ".join(f"{k} (son {d:%d.%m.%Y})" for k, d in res["stale"]))
    return out


def summary(res):
    end = res["end"]
    L = [f"Veri tarihi: {end:%d.%m.%Y} (ölçüt kapanışı)", ""]
    L.append("Fon     1 Hafta (fon / ölçüt / fark)        Yıl başından (fon / ölçüt / fark)")
    for code, f in res["funds"].items():
        if "error" in f:
            L.append(f"{code}: hesaplanamadı ({f['error']})")
            continue
        t = f["table"]
        w, y = t.loc["Hafta"], t.loc["Yıl başı"]
        L.append(f"{code}:  {pct(w.Fon)} / {pct(w['Ölçüt'])} / {pt(w.Fark)} puan   |   "
                 f"{pct(y.Fon)} / {pct(y['Ölçüt'])} / {pt(y.Fark)} puan")
    al = [(c, a) for c, f in res["funds"].items() for a in f.get("alerts", [])]
    L += ["", "Uyarılar:" if al else "Uyarı yok: tüm farklar eşiklerin içinde."]
    L += [f"  {c}: {a}" for c, a in al]
    L += ["", "Fark = fon − ölçüt (zaman uyumlu). MTD ölçütünde S&P World Materials yerine MSCI World Materials "
          "vekil seri olarak kullanılır.", "Ayrıntılar ekteki PDF'te, günlük seriler Excel dosyasındadır."]
    return "\n".join(L)
