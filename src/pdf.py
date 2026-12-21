"""PDF: one summary page, one page per fund, one methodology page."""
import io
import os
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import font_manager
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
LOGO = os.path.join(ASSETS, "bv_logo.png")      # rendered from bvportfoy.com/storage/site-images/logo.svg
_FONT = os.path.join(ASSETS, "fonts")           # Plus Jakarta Sans (bvportfoy.com font, SIL OFL)
pdfmetrics.registerFont(TTFont("PJ", os.path.join(_FONT, "PlusJakartaSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("PJB", os.path.join(_FONT, "PlusJakartaSans-Bold.ttf")))
registerFontFamily("PJ", normal="PJ", bold="PJB")
for _f in ("PlusJakartaSans-Regular.ttf", "PlusJakartaSans-Bold.ttf"):
    font_manager.fontManager.addfont(os.path.join(_FONT, _f))
plt.rcParams.update({"font.family": "Plus Jakarta Sans", "font.size": 7, "axes.edgecolor": "#8E8E8E",
                     "axes.labelcolor": "#1D1D1D", "xtick.color": "#7C7C7C", "ytick.color": "#7C7C7C"})

# BV Portföy palette (bvportfoy.com main.css)
BV_RED = colors.HexColor("#E23030")
BV_RED_DARK = colors.HexColor("#CC1717")
BV_BLACK = colors.HexColor("#1D1D1D")
HEAD_GRAY = colors.HexColor("#5E5E5E")   # table headers
GRAY_700 = colors.HexColor("#7C7C7C")
GRAY_300 = colors.HexColor("#E6E6E6")
LIGHT = colors.HexColor("#F6F6F6")
ALERT_BG = colors.HexColor("#FDECEC")
HEX = {"red": "#E23030", "black": "#6B6B6B", "green": "#36B37E", "blue": "#0699C7", "gray": "#8E8E8E",
       "lightblue": "#3DCAF7"}

H1 = ParagraphStyle("h1", fontName="PJB", fontSize=14, textColor=BV_BLACK, spaceAfter=3, leading=17)
H2 = ParagraphStyle("h2", fontName="PJB", fontSize=9.5, textColor=BV_RED_DARK, spaceBefore=7, spaceAfter=3)
B = ParagraphStyle("b", fontName="PJ", fontSize=7.8, leading=10.4, textColor=BV_BLACK)
S = ParagraphStyle("s", fontName="PJ", fontSize=6.6, leading=8.6, textColor=GRAY_700)
TC = ParagraphStyle("tc", fontName="PJ", fontSize=7.2, leading=8.8, textColor=BV_BLACK)
TCR = ParagraphStyle("tcr", parent=TC, alignment=2)
TH = ParagraphStyle("th", fontName="PJB", fontSize=7.2, leading=8.8, textColor=colors.white)
THR = ParagraphStyle("thr", parent=TH, alignment=2)
THC = ParagraphStyle("thc", parent=TH, alignment=1)
W = 182 * mm


def _band(end):
    def draw(c, d):
        w, h = A4
        c.saveState()
        lh = 7.2 * mm                                   # logo height; png is 1680x270
        c.drawImage(LOGO, 14 * mm, h - 14.5 * mm, width=lh * 1680 / 270, height=lh, mask="auto")
        c.setFillColor(BV_BLACK)
        c.setFont("PJB", 10.5)
        c.drawRightString(w - 14 * mm, h - 9.6 * mm, TITLE)
        c.setFont("PJ", 7.2)
        c.setFillColor(GRAY_700)
        c.drawRightString(w - 14 * mm, h - 13.6 * mm, f"Veri tarihi: {end:%d.%m.%Y}  ·  İç kullanım içindir")
        c.setStrokeColor(BV_RED)
        c.setLineWidth(1.4)
        c.line(14 * mm, h - 17.5 * mm, w - 14 * mm, h - 17.5 * mm)
        c.setStrokeColor(GRAY_300)
        c.setLineWidth(0.5)
        c.line(14 * mm, 11.5 * mm, w - 14 * mm, 11.5 * mm)
        c.setFont("PJ", 6.5)
        c.setFillColor(GRAY_700)
        c.drawString(14 * mm, 8 * mm, "BV Portföy Yönetimi A.Ş.  ·  Yatırım tavsiyesi değildir. Kaynaklar: TEFAS, Borsa İstanbul, TCMB, endeks yöneticileri.")
        c.drawRightString(w - 14 * mm, 8 * mm, f"{d.page}")
        c.restoreState()
    return draw


def _table(data, widths, styles=()):
    rows = []
    for i, row in enumerate(data):
        rows.append([Paragraph(str(x), (TH if j == 0 else THR) if i == 0 else (TC if j == 0 else TCR))
                     for j, x in enumerate(row)])
    t = Table(rows, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), HEAD_GRAY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
          ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
          ("LINEBELOW", (0, 0), (-1, 0), 1.2, BV_RED), ("LINEBELOW", (0, -1), (-1, -1), 0.5, GRAY_300)]
    st += [("BACKGROUND", (0, i), (-1, i), LIGHT) for i in range(2, len(rows), 2)]
    t.setStyle(TableStyle(st + list(styles)))
    return t


TR_MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def _months(ax, idx=None):
    if idx is not None:
        ax.set_xlim(idx[0], idx[-1])
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: (lambda d: f"{TR_MONTHS[d.month - 1]} {d:%y}")(mdates.num2date(v))))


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
    ax.plot(bi.index, bi.values, color=HEX["black"], lw=1.2, ls=(0, (4, 1.5)), label="Ölçüt")
    ax.plot(fi.index, fi.values, color=HEX["red"], lw=1.5, label=f"{code} (zaman uyumlu)")
    ax.axhline(100, color="#999999", lw=0.5)
    ax.set_ylabel("Yıl başı = 100")
    ax.legend(loc="upper left", frameon=False)
    ax.grid(alpha=0.25, lw=0.4)
    gap = fi - bi                      # cumulative return difference, points
    ax2.fill_between(gap.index, gap.values, 0, where=gap.values >= 0, color=HEX["green"], alpha=0.45, lw=0)
    ax2.fill_between(gap.index, gap.values, 0, where=gap.values < 0, color=HEX["red"], alpha=0.40, lw=0)
    ax2.axhline(0, color="#666666", lw=0.5)
    ax2.set_ylabel("Fark (puan)")
    ax2.grid(alpha=0.25, lw=0.4)
    ax2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: "0" if round(v) == 0 else f"{v:+.0f}"))
    for a in (ax, ax2):
        a.spines[["top", "right"]].set_visible(False)
    _months(ax2, gap.index)
    fig.autofmt_xdate()
    return fig


def fund_grid_chart(res, figsize=None):
    """One row per fund: fund vs benchmark over the last 3 months and year to date (period start = 100)."""
    items = [(c, f) for c, f in res["funds"].items() if "error" not in f]
    n = len(items)
    fig, axes = plt.subplots(n, 2, figsize=figsize or (7.2, 1.55 * n + 0.4), sharex="col", squeeze=False)
    tick = lambda v, _: (lambda d: f"{TR_MONTHS[d.month - 1]} {d:%y}")(mdates.num2date(v))
    for row, (code, f) in zip(axes, items):
        for ax, p, label in [(row[0], "3 Ay", "Son 3 ay"), (row[1], "Yıl başı", "Yıl başından")]:
            b0 = res["base"][p]
            fi = f["fund_idx_full"].loc[b0:] / f["fund_idx_full"][b0] * 100
            bi = f["bench_idx_full"].loc[b0:] / f["bench_idx_full"][b0] * 100
            ax.plot(bi.index, bi.values, color=HEX["black"], lw=1.0, ls=(0, (4, 1.5)), label="Ölçüt")
            ax.plot(fi.index, fi.values, color=HEX["red"], lw=1.3, label="Fon")
            ax.axhline(100, color="#BBBBBB", lw=0.5)
            r = f["table"].loc[p]
            ax.set_title(f"{code} · {label}   fon {pct(r.Fon, 1)} · ölçüt {pct(r['Ölçüt'], 1)} · fark {pt(r.Fark, 1)}",
                         fontsize=7, loc="left", fontweight="bold", color="#1D1D1D")
            ax.set_xlim(fi.index[0], fi.index[-1])
            ax.grid(alpha=0.25, lw=0.4)
            ax.spines[["top", "right"]].set_visible(False)
            ax.tick_params(labelsize=6.2)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}"))
    axes[0, 0].xaxis.set_major_locator(mdates.MonthLocator())
    axes[0, 1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 3, 5, 7, 9, 11]))
    for ax in axes[0]:
        ax.xaxis.set_major_formatter(FuncFormatter(tick))
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h[::-1], l[::-1], loc="upper right", ncol=2, frameon=False, fontsize=7, bbox_to_anchor=(1, 1.0))
    fig.tight_layout(h_pad=0.9, w_pad=1.2, rect=(0, 0, 1, 0.975))
    return fig


def week_chart(res, figsize=(7.2, 2.3)):
    from .config import ALERT_WEEK_PT
    codes = [c for c, f in res["funds"].items() if "error" not in f]
    fr = [res["funds"][c]["table"].loc["Hafta", "Fon"] * 100 for c in codes]
    br = [res["funds"][c]["table"].loc["Hafta", "Ölçüt"] * 100 for c in codes]
    x = range(len(codes))
    fig, ax = plt.subplots(figsize=figsize)
    ax.bar([i - 0.19 for i in x], fr, 0.38, color=HEX["red"], label="Fon")
    ax.bar([i + 0.19 for i in x], br, 0.38, color=HEX["black"], label="Ölçüt")
    for i, (a, b) in enumerate(zip(fr, br)):
        gap = a - b
        top = max(a, b, 0)
        ax.text(i, top + 0.25, f"fark {gap:+.2f}".replace(".", ","), ha="center", va="bottom", fontsize=6.5,
                color="#CC1717" if abs(gap) > ALERT_WEEK_PT else "#1D1D1D", fontweight="bold")
    ax.axhline(0, color="#666666", lw=0.5)
    ax.set_xticks(list(x), codes)
    ax.set_ylabel("Haftalık getiri (%)")
    lo, hi = min(fr + br + [0]), max(fr + br + [0])
    ax.set_ylim(lo - 0.6 if lo < 0 else 0, hi + 1.2)
    ax.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, 1.0), ncol=2)
    ax.grid(axis="y", alpha=0.25, lw=0.4)
    ax.spines[["top", "right"]].set_visible(False)
    return fig


def save_mail_charts(res, out_dir):
    """PNG charts embedded in the mail body."""
    paths = {}
    n = sum("error" not in f for f in res["funds"].values())
    for name, fn, size in [("week", week_chart, (6.4, 2.4)), ("funds", fund_grid_chart, (6.4, 1.45 * n + 0.4))]:
        fig = fn(res, figsize=size)
        paths[name] = os.path.join(out_dir, f"mail_{name}.png")
        fig.savefig(paths[name], dpi=170, bbox_inches="tight", facecolor="white")
        plt.close(fig)
    return paths


def _summary_page(res, story):
    from .config import ALERT_WEEK_PT, ALERT_YTD_PT
    story.append(Paragraph("Özet", H1))
    story.append(Paragraph(
        f"Ölçüt kapanışı <b>{res['end']:%d.%m.%Y}</b>. Fonlar yıl başından farka göre sıralıdır. Fark = fon getirisi − ölçüt getirisi (puan). "
        f"Kırmızı: haftalık ±{ALERT_WEEK_PT:g} veya yıl başından ±{ALERT_YTD_PT:g} puan eşiği aşıldı.", B))
    story.append(Spacer(1, 4))
    # each period is a 3-column group preceded by a narrow white gap column
    n = len(PERIODS)
    c0 = lambda j: 2 + 4 * j                              # first column of group j
    g1, g2 = [""], ["Fon"]
    for p in PERIODS:
        g1 += ["", PERIOD_LABEL[p], "", ""]
        g2 += ["", "Fon", "Ölçüt", "<b>Fark</b>"]
    rows = [[Paragraph(x, THC) for x in g1], [Paragraph(x, TH if j == 0 else THR) for j, x in enumerate(g2)]]
    st = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2.2),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2), ("LEFTPADDING", (0, 0), (-1, -1), 3),
          ("RIGHTPADDING", (0, 0), (-1, -1), 3),
          ("BACKGROUND", (0, 0), (0, 1), HEAD_GRAY), ("LINEBELOW", (0, 1), (0, 1), 1.2, BV_RED),
          ("LINEBELOW", (0, -1), (0, -1), 0.5, GRAY_300)]
    for j in range(n):
        a_, b_ = c0(j), c0(j) + 2
        st += [("SPAN", (a_, 0), (b_, 0)), ("BACKGROUND", (a_, 0), (b_, 1), HEAD_GRAY),
               ("LINEBELOW", (a_, 0), (b_, 0), 0.4, colors.HexColor("#9A9A9A")),
               ("LINEBELOW", (a_, 1), (b_, 1), 1.2, BV_RED), ("LINEBELOW", (a_, -1), (b_, -1), 0.5, GRAY_300)]
    alert_cells = []
    for i, (code, f) in enumerate(res["funds"].items(), start=2):
        if i % 2 == 1:
            st.append(("BACKGROUND", (0, i), (0, i), LIGHT))
            st += [("BACKGROUND", (c0(j), i), (c0(j) + 2, i), LIGHT) for j in range(n)]
        if "error" in f:
            rows.append([Paragraph(f"<b>{code}</b>", TC), Paragraph(escape(f["error"]), TC)] + [""] * (4 * n - 1))
            st.append(("SPAN", (1, i), (-1, i)))
            continue
        t = f["table"]
        row = [Paragraph(f"<b>{code}</b>" + (" †" if f["has_proxy"] else ""), TC)]
        for j, p in enumerate(PERIODS):
            r = t.loc[p]
            limit = ALERT_WEEK_PT if p == "Hafta" else (ALERT_YTD_PT if p == "Yıl başı" else 1e9)
            hit = abs(r.Fark * 100) > limit
            col = "#CC1717" if hit else "#1D1D1D"
            row += ["", Paragraph(pct(r.Fon), TCR), Paragraph(pct(r["Ölçüt"]), TCR),
                    Paragraph(f"<font color='{col}'><b>{pt(r.Fark)}</b></font>", TCR)]
            if hit:
                alert_cells.append(("BACKGROUND", (c0(j) + 2, i), (c0(j) + 2, i), ALERT_BG))
        rows.append(row)
    st += alert_cells
    tbl = Table(rows, colWidths=[14 * mm] + [2.5 * mm, 13.6 * mm, 13.6 * mm, 13.6 * mm] * n, repeatRows=2)
    tbl.setStyle(TableStyle(st))
    story.append(tbl)
    story.append(Paragraph("† Ölçütte vekil seri var (MTD: S&amp;P World Materials yerine MSCI World Materials). "
                           "Fon getirisi, ölçüt kapanışını yansıtan ilk TEFAS fiyatıyla hesaplanır; ayrıntı son sayfada.", S))

    story.append(Paragraph("Uyarılar", H2))
    al = [(c, a) for c, f in res["funds"].items() for a in f.get("alerts", [])]
    if not al:
        story.append(Paragraph("Bu hafta eşik aşan fon yok.", B))
    for c, a in al:
        story.append(Paragraph(f"<b>{c}</b>: {a}", B))
    story.append(Paragraph("Bu hafta: fon ve ölçüt getirisi", H2))
    story.append(_img(week_chart(res)))
    story.append(PageBreak())
    story.append(Paragraph("Fon ve ölçüt: son 3 ay ve yıl başından", H1))
    story.append(Paragraph("Dönem başı = 100. Fonlar yıl başından farka göre sıralıdır.", S))
    story.append(Spacer(1, 3))
    story.append(_img(fund_grid_chart(res)))


def _fund_page(code, f, res, story):
    from .config import ALERT_WEEK_PT, ALERT_YTD_PT
    story.append(Paragraph(f"{code} · {f['name']}", H1))
    story.append(Paragraph("Ölçüt: " + " + ".join(f"%{l.weight*100:g} {escape(SERIES[l.key][3])}" for l in f["legs"]), S))
    if f["alerts"]:
        story.append(Paragraph("<font color='#CC1717'><b>Uyarı:</b> " + "; ".join(f["alerts"]) + "</font>", B))
    story.append(Spacer(1, 4))
    t = f["table"]
    data = [["Dönem", "Başlangıç", "Fon", "Ölçüt", "Fark (puan)", "Fon (aynı tarih)", "Fark (aynı tarih)"]]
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
                            topMargin=23 * mm, bottomMargin=14 * mm, title=TITLE, author="BV Portföy Yönetimi A.Ş.")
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
        "(aynı ölçütü kullanan başka bir fonun yayımlanmış 2026 ilk yarı ölçüt getirisi bu seriyle birebir tutmaktadır).",
        "RUT'taki \"Nasdaq CTA AI & Robotics Total Return (NQROBO)\" için toplam getiri versiyonu NQROBOT kullanılır; "
        "NQROBO kodu Nasdaq'ta fiyat endeksidir.",
        "MTD izahnamesindeki SPDL15UP kodu Bloomberg kuralına göre fiyat endeksini gösterebilir; ölçüt adı \"Net Total "
        "Return\" olduğu için net getiri versiyonu esas alınmıştır.",
    ]:
        story.append(Paragraph("• " + escape(line), B))
    story.append(Paragraph("Kaynaklar", H2))
    story.append(Paragraph(
        "TEFAS (fon fiyatları), Borsa İstanbul (BIST getiri ve BIST-KYD endeksleri), TCMB (15:30 gösterge kur), "
        "Nasdaq Global Index Watch, Solactive, VettaFi, Indxx, MSCI.", B))
    doc.build(story, onFirstPage=_band(res["end"]), onLaterPages=_band(res["end"]))
