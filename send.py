"""Mail the latest report. Env: SMTP_USER, SMTP_PASS, MAIL_TO, MAIL_CC (optional), OUT_DIR (default out)."""
import datetime as dt
import glob
import os
import smtplib
import sys
from email.message import EmailMessage

OUT = os.environ.get("OUT_DIR", "out")
pdfs = sorted(glob.glob(f"{OUT}/Tematik_Fon_Olcut_Takibi_*.pdf"))
if not pdfs:
    sys.exit("Rapor bulunamadı; gönderilmedi.")
pdf = pdfs[-1]
xlsx = pdf[:-4] + ".xlsx"
date = dt.date.fromisoformat(os.path.basename(pdf).rsplit("_", 1)[1][:10])
if (dt.date.today() - date).days > 6:
    sys.exit(f"Rapor bayat ({date}); gönderilmedi.")

user = os.environ["SMTP_USER"]
m = EmailMessage()
m["From"] = user
m["To"] = os.environ["MAIL_TO"]
if os.environ.get("MAIL_CC"):
    m["Cc"] = os.environ["MAIL_CC"]
m["Subject"] = f"Tematik Fonlar · Karşılaştırma Ölçütü Takibi · {date:%d.%m.%Y}"
m.set_content(
    "Merhaba,\n\n"
    "Tematik fonlarımızın karşılaştırma ölçütlerine göre haftalık performans takibini ekte paylaşıyorum. "
    "Özet aşağıda:\n\n"
    + open(f"{OUT}/summary.txt").read()
    + "\n\nSorularınız ve yorumlarınız için bana ulaşabilirsiniz.\n\nSaygılarımla,\nKamil Postaagasi"
)
for f, (mt, st) in [(pdf, ("application", "pdf")),
                    (xlsx, ("application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet"))]:
    m.add_attachment(open(f, "rb").read(), maintype=mt, subtype=st, filename=os.path.basename(f))
with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
    s.login(user, os.environ["SMTP_PASS"])
    s.send_message(m)
print("Gönderildi:", m["Subject"])  # recipients are not logged
