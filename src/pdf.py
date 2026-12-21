"""PDF: one summary page, one page per fund, one methodology page."""
import io
import os
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .config import FUNDS, SERIES
from .report_text import PERIOD_LABEL, PERIODS, TITLE, notes, pct, pt

_F = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")  # DejaVu: Turkish glyphs
pdfmetrics.registerFont(TTFont("DV", os.path.join(_F, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", os.path.join(_F, "DejaVuSans-Bold.ttf")))
registerFontFamily("DV", normal="DV", bold="DVB")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7})

NAVY = colors.HexColor("#12314F")
GOLD = colors.HexColor("#B8862B")
RED = colors.HexColor("#C62828")
GREEN = colors.HexColor("#2E7D32")
LIGHT = colors.HexColor("#F2F4F7")
ALERT_BG = colors.HexColor("#FDECEA")

H1 = ParagraphStyle("h1", fontName="DVB", fontSize=13, textColor=NAVY, spaceAfter=3, leading=16)
H2 = ParagraphStyle("h2", fontName="DVB", fontSize=9.5, textColor=NAVY, spaceBefore=6, spaceAfter=3)
B = ParagraphStyle("b", fontName="DV", fontSize=7.6, leading=10)
S = ParagraphStyle("s", fontName="DV", fontSize=6.5, leading=8.4, textColor=colors.HexColor("#444444"))
TC = ParagraphStyle("tc", fontName="DV", fontSize=7, leading=8.6)
TCR = ParagraphStyle("tcr", parent=TC, alignment=2)
TH = ParagraphStyle("th", fontName="DVB", fontSize=7, leading=8.6, textColor=colors.white)
THR = ParagraphStyle("thr", parent=TH, alignment=2)
W = 182 * mm


def _band(end):
    def draw(c, d):
        w, h = A4
        c.saveState()
        c.setFillColor(NAVY)
        c.rect(0, h - 16 * mm, w, 16 * mm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("DVB", 11)
        c.drawString(14 * mm, h - 10 * mm, TITLE)
        c.setFont("DV", 7.5)
        c.drawRightString(w - 14 * mm, h - 10 * mm, f"Veri tarihi: {end:%d.%m.%Y}  |  BV Portföy iç kullanım")
        c.setStrokeColor(GOLD)
        c.setLineWidth(1.6)
        c.line(0, h - 16.8 * mm, w, h - 16.8 * mm)
        c.setFont("DV", 6.5)
        c.setFillColor(colors.grey)
        c.drawString(14 * mm, 8 * mm, "Yatırım tavsiyesi değildir. Kaynaklar: TEFAS, Borsa İstanbul, TCMB, endeks yöneticileri.")
        c.drawRightString(w - 14 * mm, 8 * mm, f"Sayfa {d.page}")
        c.restoreState()
    return draw


def _table(data, widths, styles=()):
    rows = []
    for i, row in enumerate(data):
        rows.append([Paragraph(str(x), (TH if j == 0 else THR) if i == 0 else (TC if j == 0 else TCR))
                     for j, x in enumerate(row)])
    t = Table(rows, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
          ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
          ("LINEBELOW", (0, 0), (-1, 0), 0.8, GOLD)]
    st += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st + list(styles)))
    return t


def _img(fig, w=W):
    b = io.BytesIO()
    fig.savefig(b, format="png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    b.seek(0)
    iw, ih = fig.get_size_inches()
    return Image(b, width=w, height=w * ih / iw)


def _chart(f, code):
    fi, bi = f["fund_idx"] * 100, f["bench_idx"] * 100
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(7.2, 3.6), sharex=True, gridspec_kw={"height_ratios": [3, 1.3]})
    ax.plot(bi.index, bi.values, color="#B8862B", lw=1.3, label="Ölçüt")
    ax.plot(fi.index, fi.values, color="#12314F", lw=1.3, label=f"{code} (zaman uyumlu)")
    ax.axhline(100, color="#999999", lw=0.5)
    ax.set_ylabel("Yıl başı = 100")
    ax.legend(loc="upper left", frameon=False)
    ax.grid(alpha=0.25, lw=0.4)
    gap = fi - bi                      # cumulative return difference, points
    ax2.fill_between(gap.index, gap.values, 0, where=gap.values >= 0, color="#2E7D32", alpha=0.35, lw=0)
    ax2.fill_between(gap.index, gap.values, 0, where=gap.values < 0, color="#C62828", alpha=0.35, lw=0)
    ax2.axhline(0, color="#666666", lw=0.5)
    ax2.set_ylabel("Fark (puan)")
    ax2.grid(alpha=0.25, lw=0.4)
    ax2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}"))
    for a in (ax, ax2):
        a.spines[["top", "right"]].set_visible(False)
    fig.autofmt_xdate()
    return fig


def _summary_page(res, story):
    from .config import ALERT_WEEK_PT, ALERT_YTD_PT
    story.append(Paragraph("Özet", H1))
    story.append(Paragraph(
        f"Ölçüt kapanışı <b>{res['end']:%d.%m.%Y}</b>. Fark = fon − ölçüt, puan (zaman uyumlu). "
        f"Kırmızı: haftalık ±{ALERT_WEEK_PT:g} veya yıl başından ±{ALERT_YTD_PT:g} puan eşiği aşıldı.", B))
    story.append(Spacer(1, 4))
    head = ["Fon"] + [f"{PERIOD_LABEL[p]}<br/>fon / ölçüt / <b>fark</b>" for p in PERIODS] + ["YB fark<br/>aynı gün"]
    data, st = [head], []
    for i, (code, f) in enumerate(res["funds"].items(), start=1):
        if "error" in f:
            data.append([code, f["error"], "", "", ""])
            continue
        t = f["table"]
        row = [f"<b>{code}</b>" + (" †" if f["has_proxy"] else "")]
        for j, p in enumerate(PERIODS, start=1):
            r = t.loc[p]
            limit = ALERT_WEEK_PT if p == "Hafta" else (ALERT_YTD_PT if p == "Yıl başı" else 1e9)
            col = "#C62828" if abs(r.Fark * 100) > limit else "#000000"
            row.append(f"{pct(r.Fon)} / {pct(r['Ölçüt'])} / <font color='{col}'><b>{pt(r.Fark)}</b></font>")
            if abs(r.Fark * 100) > limit:
                st.append(("BACKGROUND", (j, i), (j, i), ALERT_BG))
        row.append(pt(t.loc["Yıl başı", "Fark (aynı gün)"]))
        data.append(row)
    story.append(_table(data, [18 * mm, 47 * mm, 47 * mm, 47 * mm, 23 * mm], st))
    story.append(Paragraph("† Ölçütte vekil seri var (MTD: MSCI World Materials).", S))

    story.append(Paragraph("Uyarılar", H2))
    al = [(c, a) for c, f in res["funds"].items() for a in f.get("alerts", [])]
    if not al:
        story.append(Paragraph("Bu hafta eşik aşan fon yok.", B))
    for c, a in al:
        story.append(Paragraph(f"<b>{c}</b>: {a}", B))

    story.append(Paragraph("Yıl başından fark (fon − ölçüt, puan)", H2))
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    pal = ["#12314F", "#B8862B", "#2E7D32", "#7B1FA2", "#C62828"]
    for k, (code, f) in enumerate(res["funds"].items()):
        if "error" in f:
            continue
        g = (f["fund_idx"] - f["bench_idx"]) * 100
        ax.plot(g.index, g.values, lw=1.2, color=pal[k % len(pal)], label=code)
    ax.axhline(0, color="#666666", lw=0.5)
    ax.set_ylabel("Yıl başından fark (puan)")
    ax.grid(alpha=0.25, lw=0.4)
    ax.legend(ncol=5, frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.autofmt_xdate()
    story.append(_img(fig))


def _fund_page(code, f, res, story):
    from .config import ALERT_WEEK_PT, ALERT_YTD_PT
    story.append(Paragraph(f"{code} · {f['name']}", H1))
    story.append(Paragraph("Ölçüt: " + " + ".join(f"%{l.weight*100:g} {escape(SERIES[l.key][3])}" for l in f["legs"]), S))
    if f["alerts"]:
        story.append(Paragraph("<font color='#C62828'><b>Uyarı:</b> " + "; ".join(f["alerts"]) + "</font>", B))
    story.append(Spacer(1, 4))
    t = f["table"]
    data = [["Dönem", "Başlangıç", "Fon", "Ölçüt", "Fark (puan)", "Fon aynı gün", "Fark aynı gün"]]
    st = []
    for i, p in enumerate(PERIODS, start=1):
        r = t.loc[p]
        data.append([PERIOD_LABEL[p], f"{r['Başlangıç']:%d.%m.%Y}", pct(r.Fon), pct(r["Ölçüt"]), f"<b>{pt(r.Fark)}</b>",
                     pct(r["Fon (aynı gün)"]), pt(r["Fark (aynı gün)"])])
        limit = ALERT_WEEK_PT if p == "Hafta" else (ALERT_YTD_PT if p == "Yıl başı" else 1e9)
        if abs(r.Fark * 100) > limit:
            st.append(("BACKGROUND", (4, i), (4, i), ALERT_BG))
    story.append(_table(data, [26 * mm, 24 * mm, 24 * mm, 24 * mm, 26 * mm, 29 * mm, 29 * mm], st))
    story.append(Spacer(1, 4))
    story.append(_img(_chart(f, code)))
    story.append(Paragraph("Bileşenler (TL bazında getiri ve ölçüte katkı)", H2))
    lt = f["legtable"]
    data = [["Bileşen", "Ağırlık", "Hafta getiri", "Hafta katkı", "YB getiri", "YB katkı"]]
    for _, r in lt.iterrows():
        data.append([escape(r["Bileşen"]) + (" (vekil)" if r["Vekil"] and "vekil" not in r["Bileşen"] else ""),
                     f"%{r['Ağırlık']*100:g}", pct(r["Hafta getiri"]), pt(r["Hafta katkı"]),
                     pct(r["Yıl başı getiri"]), pt(r["Yıl başı katkı"])])
    data.append(["<b>Ölçüt toplam</b>", "%100", "", f"<b>{pt(lt['Hafta katkı'].sum())}</b>", "",
                 f"<b>{pt(lt['Yıl başı katkı'].sum())}</b>"])
    story.append(_table(data, [62 * mm, 18 * mm, 26 * mm, 24 * mm, 26 * mm, 26 * mm]))
    story.append(Paragraph("Katkı: bileşenin ölçüt getirisine puan olarak katkısı; katkıların toplamı ölçüt getirisine eşittir.", S))


def write_pdf(res, path):
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm,
                            topMargin=22 * mm, bottomMargin=14 * mm, title=TITLE, author="BV Portföy")
    story = []
    _summary_page(res, story)
    for code, f in res["funds"].items():
        if "error" in f:
            continue
        story.append(PageBreak())
        _fund_page(code, f, res, story)
    story.append(PageBreak())
    story.append(Paragraph("Metodoloji ve kaynaklar", H1))
    for n in notes(res):
        story.append(Paragraph("• " + escape(n), B))
        story.append(Spacer(1, 2))
    story.append(Paragraph("Ölçütler (güncel izahnameler)", H2))
    for code, (name, legs) in FUNDS.items():
        story.append(Paragraph(f"<b>{code}</b>: " + " + ".join(f"%{l.weight*100:g} {escape(SERIES[l.key][3])}" for l in legs), B))
    story.append(Paragraph("Seri seçimleri", H2))
    for line in [
        "\"BIST Teknoloji Ağırlık Sınırlamalı Getiri (XTKJS)\" tüm fonlarda XTKJS_CFCNTLTL getiri endeksiyle hesaplanır "
        "(Aktif Portföy CPU'nun aynı ölçüt için yayımladığı 2026 ilk yarı getirisi bu seriyle birebir tutar).",
        "RUT'taki \"Nasdaq CTA AI & Robotics Total Return (NQROBO)\" için toplam getiri versiyonu NQROBOT kullanılır; "
        "NQROBO kodu Nasdaq'ta fiyat endeksidir.",
        "MTD izahnamesindeki SPDL15UP kodu Bloomberg kuralına göre fiyat endeksini gösterebilir; ölçüt adı \"Net Total "
        "Return\" olduğu için net getiri esas alınmıştır (operasyon ekibiyle teyit edilecek).",
    ]:
        story.append(Paragraph("• " + escape(line), B))
    story.append(Paragraph("Kaynaklar", H2))
    story.append(Paragraph(
        "TEFAS (fon fiyatları), Borsa İstanbul (BIST getiri ve BIST-KYD endeksleri), TCMB (15:30 gösterge kur), "
        "Nasdaq Global Index Watch, Solactive, VettaFi, Indxx, MSCI.", B))
    doc.build(story, onFirstPage=_band(res["end"]), onLaterPages=_band(res["end"]))
