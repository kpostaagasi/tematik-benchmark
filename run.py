"""Weekly thematic fund benchmark report: fetch -> compute -> Excel + PDF + mail summary (no mail sent here).

Usage: python run.py [--cache raw.pkl]   (--cache reuses/stores fetched data for local iteration)
"""
import argparse
import os
import pickle
import sys

from src.compute import DataError, compute
from src.fetch import fetch_all
from src.pdf import save_mail_charts, write_pdf
from src.report_text import summary, summary_html
from src.xl import write_xlsx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", help="pickle file to load raw data from (or save to if missing)")
    a = ap.parse_args()
    out = os.environ.get("OUT_DIR", "out")
    os.makedirs(out, exist_ok=True)

    if a.cache and os.path.exists(a.cache):
        raw = pickle.load(open(a.cache, "rb"))
        print("== veri: önbellekten", a.cache)
    else:
        print("== veri çekiliyor")
        raw = fetch_all()
        if a.cache:
            pickle.dump(raw, open(a.cache, "wb"))
    try:
        res = compute(raw)
    except DataError as e:
        sys.exit(f"Rapor üretilmedi: {e}")
    ok = [c for c, f in res["funds"].items() if "error" not in f]
    if not ok:
        sys.exit("Rapor üretilmedi: hiçbir fon hesaplanamadı")

    stem = f"{out}/Tematik_Fon_Olcut_Takibi_{res['end']:%Y-%m-%d}"
    print("== hesap tamam; veri tarihi", f"{res['end']:%d.%m.%Y}")
    write_xlsx(res, raw, stem + ".xlsx")
    write_pdf(res, stem + ".pdf")
    open(f"{out}/summary.txt", "w").write(summary(res))
    save_mail_charts(res, out)
    open(f"{out}/summary.html", "w").write(summary_html(res, {"week": "chart_week", "funds": "chart_funds"}))
    print("== yazıldı:", stem + ".pdf/.xlsx", "ve summary.txt")  # contents are not printed (public CI logs)


if __name__ == "__main__":
    main()
