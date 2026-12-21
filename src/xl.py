"""Excel workbook: summary, one sheet per fund with daily series, methodology."""
import pandas as pd

from .config import FUNDS, SERIES
from .report_text import PERIODS, notes


def write_xlsx(res, raw, path):
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        rows = []
        for code, f in res["funds"].items():
            if "error" in f:
                rows.append({"Fon": code, "Hata": f["error"]})
                continue
            row = {"Fon": code, "Fon adı": f["name"]}
            for p in PERIODS:
                t = f["table"].loc[p]
                row.update({f"{p} fon %": t.Fon * 100, f"{p} ölçüt %": t["Ölçüt"] * 100, f"{p} fark (puan)": t.Fark * 100,
                            f"{p} fark aynı gün (puan)": t["Fark (aynı gün)"] * 100})
            row["Uyarılar"] = "; ".join(f["alerts"])
            rows.append(row)
        pd.DataFrame(rows).round(4).to_excel(xw, sheet_name="Özet", index=False)

        for code, f in res["funds"].items():
            if "error" in f:
                continue
            df = pd.DataFrame({
                "Ölçüt endeksi (YB=100)": f["bench_idx"] * 100,
                "Ölçüt günlük getiri %": f["bench_daily"] * 100,
                "Fon endeksi zaman uyumlu (YB=100)": f["fund_idx"] * 100,
                "Fon endeksi aynı gün (YB=100)": f["fund_idx_same"] * 100,
            })
            for l in f["legs"]:
                df[f"{l.label} (TL seviye)"] = f["levels"][l.key]
            df = df.round(6)
            df.insert(3, "Eşlenen TEFAS tarihi", f["fund_dates"])
            df.index.name = "Tarih"
            df.to_excel(xw, sheet_name=code)
            lt = f["legtable"].copy()
            for c in lt.columns:
                if c.endswith("getiri") or c.endswith("katkı"):
                    lt[c] = lt[c] * 100
            lt.round(4).to_excel(xw, sheet_name=code, startrow=0, startcol=len(df.columns) + 2, index=False)

        raw_df = pd.DataFrame(raw["series"])
        raw_df["USDTRY (TCMB alış)"] = raw["usdtry"]
        for c, s in raw["funds"].items():
            raw_df[f"{c} TEFAS fiyat"] = s
        raw_df.sort_index().to_excel(xw, sheet_name="Ham seriler")

        meta = [{"Anahtar": k, "Kaynak": v[0], "Kod": v[1], "Para birimi": v[2], "Açıklama": v[3],
                 "Vekil": "Evet" if v[4] else ""} for k, v in SERIES.items()]
        pd.DataFrame(meta).to_excel(xw, sheet_name="Metodoloji", index=False)
        bench = [{"Fon": c, "Ölçüt": " + ".join(f"%{l.weight*100:g} {SERIES[l.key][3]}" for l in legs)}
                 for c, (_, legs) in FUNDS.items()]
        pd.DataFrame(bench).to_excel(xw, sheet_name="Metodoloji", index=False, startrow=len(meta) + 2)
        pd.DataFrame({"Not": notes(res)}).to_excel(xw, sheet_name="Metodoloji", index=False, startrow=len(meta) + len(bench) + 5)

        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col[:60])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)
            ws.freeze_panes = "B2"
