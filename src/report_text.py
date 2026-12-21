"""Shared labels, formatting and the mail summary."""
import pandas as pd

from .config import ALERT_WEEK_PT, ALERT_YTD_PT

TITLE = "Tematik Fonlar · Karşılaştırma Ölçütü Takibi"
PERIODS = ["Hafta", "Ay başı", "3 Ay", "Yıl başı"]
PERIOD_LABEL = {"Hafta": "1 Hafta", "Ay başı": "Ay başından", "3 Ay": "Son 3 ay", "Yıl başı": "Yıl başından"}


def _num(v, d):
    return f"{abs(v):.{d}f}".replace(".", ",")


def pct(x, d=2):
    """0.0135 -> '%1,35', -0.0135 -> '-%1,35'."""
    if x is None or pd.isna(x):
        return "—"
    return ("-" if x < 0 else "") + "%" + _num(x * 100, d)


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
        "TEFAS fiyatıyla eşlenir (TEFAS fiyatı önceki işlem gününün kapanışlarını yansıtır). \"Aynı tarih\" "
        "sütunları performans sunum raporlarındaki eşleştirmedir (fon ve ölçüt aynı tarihli).",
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
    L.append("Fonlar yıl başından farka göre sıralıdır. Her dönem: fon / ölçüt / fark (puan)")
    for code, f in res["funds"].items():
        if "error" in f:
            L.append(f"{code}: hesaplanamadı ({f['error']})")
            continue
        t = f["table"]
        parts = [f"{PERIOD_LABEL[p]} {pct(t.loc[p].Fon)} / {pct(t.loc[p]['Ölçüt'])} / {pt(t.loc[p].Fark)}"
                 for p in ["Hafta", "3 Ay", "Yıl başı"]]
        L.append(f"{code}:  " + "  |  ".join(parts))
    al = [(c, a) for c, f in res["funds"].items() for a in f.get("alerts", [])]
    L += ["", "Uyarılar:" if al else "Uyarı yok: tüm farklar eşiklerin içinde."]
    L += [f"  {c}: {a}" for c, a in al]
    L += ["", "Fark = fon − ölçüt (zaman uyumlu). MTD ölçütünde S&P World Materials yerine MSCI World Materials "
          "vekil seri olarak kullanılır.", "Ayrıntılar ekteki PDF'te, günlük seriler Excel dosyasındadır."]
    return "\n".join(L)


def summary_html(res, cids):
    """Mail body (HTML) with the two summary charts embedded by Content-ID."""
    from html import escape as h
    red, black, gray = "#CC1717", "#1D1D1D", "#7C7C7C"
    hdr = "#5E5E5E"
    td = "padding:4px 8px;border-bottom:1px solid #E6E6E6;text-align:right;"
    gap = "<td style='width:8px;padding:0;border:0'></td>"
    th = f"padding:4px 8px;background:{hdr};color:#fff;text-align:right;font-weight:600;"
    rows = []
    for code, f in res["funds"].items():
        if "error" in f:
            rows.append(f"<tr><td style='{td}text-align:left'><b>{code}</b></td><td colspan='11' style='{td}'>"
                        f"hesaplanamadı: {h(f['error'])}</td></tr>")
            continue
        t = f["table"]
        cells = [f"<td style='{td}text-align:left'><b>{code}</b></td>"]
        for p, lim in [("Hafta", ALERT_WEEK_PT), ("3 Ay", 1e9), ("Yıl başı", ALERT_YTD_PT)]:
            r = t.loc[p]
            hit = abs(r.Fark * 100) > lim
            cells += [gap,f"<td style='{td}'>{pct(r.Fon)}</td>", f"<td style='{td}'>{pct(r['Ölçüt'])}</td>",
                      f"<td style='{td}{'background:#FDECEC;' if hit else ''}color:{red if hit else black}'>"
                      f"<b>{pt(r.Fark)}</b></td>"]
        rows.append("<tr>" + "".join(cells) + "</tr>")
    al = [(c, a) for c, f in res["funds"].items() for a in f.get("alerts", [])]
    alerts = ("<ul style='margin:4px 0 0 18px;padding:0'>" + "".join(f"<li><b>{c}</b>: {h(a)}</li>" for c, a in al)
              + "</ul>") if al else "<p style='margin:4px 0'>Bu hafta eşik aşan fon yok.</p>"
    img = lambda cid, alt: (f"<img src='cid:{cid}' alt='{alt}' width='600' "
                            "style='display:block;max-width:100%;height:auto;margin:6px 0 14px'>")
    return f"""<div style="font-family:'Plus Jakarta Sans',Helvetica,Arial,sans-serif;font-size:13px;color:{black};max-width:640px">
<p>Merhaba,</p>
<p>Tematik fonlarımızın karşılaştırma ölçütlerine göre haftalık performans takibini ekte paylaşıyorum. Veri tarihi: <b>{res['end']:%d.%m.%Y}</b> (ölçüt kapanışı). Fonlar yıl başından farka göre sıralıdır.</p>
<table cellspacing="0" style="border-collapse:collapse;font-size:12px;margin:6px 0 10px">
<tr><th style="{th}text-align:left" rowspan="2">Fon</th>{gap}<th style="{th}text-align:center" colspan="3">1 Hafta</th>{gap}<th style="{th}text-align:center" colspan="3">Son 3 ay</th>{gap}<th style="{th}text-align:center" colspan="3">Yıl başından</th></tr>
<tr>{(gap + '<th style="' + th + '">Fon</th><th style="' + th + '">Ölçüt</th><th style="' + th + '">Fark</th>') * 3}</tr>
{''.join(rows)}
</table>
<p style="margin:10px 0 2px;color:{red};font-weight:700">Uyarılar</p>{alerts}
<p style="margin:14px 0 0;font-weight:700">Bu hafta: fon ve ölçüt getirisi</p>{img(cids['week'], 'Haftalık getiri')}
<p style="margin:0;font-weight:700">Fon ve ölçüt: son 3 ay ve yıl başından (dönem başı = 100)</p>{img(cids['funds'], 'Fon ve ölçüt')}
<p style="color:{gray};font-size:11px">Fark = fon getirisi − ölçüt getirisi (puan). Kırmızı: haftalık ±{ALERT_WEEK_PT:g} veya yıl başından ±{ALERT_YTD_PT:g} puan eşiği aşıldı. MTD ölçütünde S&amp;P World Materials yerine MSCI World Materials vekil seri olarak kullanılır. Ayrıntılar ekteki PDF'te, günlük seriler Excel dosyasındadır.</p>
<p>Sorularınız ve yorumlarınız için bana ulaşabilirsiniz.</p>
<p>Saygılarımla,<br>Kamil Postaagasi</p>
</div>"""
