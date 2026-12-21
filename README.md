# Tematik Fonlar · Karşılaştırma Ölçütü Takibi

BV Portföy tematik fonlarını (BTE, MTD, RUT, BVV, BTK) izahnamedeki karşılaştırma ölçütlerine göre izleyen haftalık rapor. Rapor fon yöneticilerinin iç takibi içindir: haftalık, ay başından ve yıl başından fon / ölçüt / fark, bileşen katkıları, eşik uyarıları.

Her pazartesi son kapanışla PDF + Excel üretir ve ekibe mail atar.

**Teknoloji:** Python, GitHub Actions, cron-job.org, Gmail SMTP. Veri kaynakları ücretsizdir (terminal gerekmez).

## Ölçütler (güncel izahnameler)
| Fon | Ölçüt | Seri kodları |
|---|---|---|
| BTE | %45 Solactive Video Games & Esports + %20 NASDAQ-100 Tech TR + %20 BIST Teknoloji Getiri + %15 BIST-KYD Repo Brüt | DE000SLA9Q30, NTTR, XTKJS_CFCNTLTL, REPBR |
| MTD | %60 S&P World Materials NTR (**vekil: MSCI World Materials Net USD**) + %15 BIST Kimya Getiri + %10 BIST Madencilik Getiri + %15 BIST-KYD Repo Brüt | MSCI 106797, XKMYA_CFNNTLTL, XMADN_CFNNTLTL, REPBR |
| RUT | %30 VettaFi Space NTR + %15 Indxx Robotics & AI v2 + %15 Nasdaq CTA AI & Robotics TR + %15 BIST Teknoloji Getiri + %10 BIST İletişim Getiri + %15 KYD O/N Repo Brüt | SPACENT, IBOTZN2, NQROBOT, XTKJS_CFCNTLTL, XILTM_CFNNTLTL, REPBR |
| BVV | %60 NASDAQ-100 Tech TR + %25 BIST Teknoloji Getiri + %15 KYD O/N Repo Brüt | NTTR, XTKJS_CFCNTLTL, REPBR |
| BTK | %60 NASDAQ-100 Tech TR + %30 BIST Teknoloji Getiri + %10 BIST-KYD 1 Aylık Kar Payı TL | NTTR, XTKJS_CFCNTLTL, KARTL |

İzahname tarihleri: BTE, BVV, RUT, MTD 31/10/2025; BTK 11/05/2026. Ölçüt değişirse `src/config.py` güncellenmeli.

## Metodoloji
- **Ölçüt:** bileşenlerin günlük getirilerinin ağırlıklı toplamı, günlük zincirlenir (günlük yeniden dengeleme). BV'nin resmi yöntemi operasyon ekibiyle teyit edilecek; sektörde dönem başı sabit ağırlık kullananlar da var.
- **Döviz:** yabancı endeksin t günü kapanışı × TCMB'nin t günü 15:30 gösterge USD alış kuru.
- **Takvim:** Borsa İstanbul işlem günleri; tatil günlerinde yabancı endeksin son değeri taşınır.
- **Zaman uyumu:** TEFAS'ta D tarihli fiyat önceki işlem gününün kapanışlarıyla hesaplanır. Ana fark, t günü ölçütü fonun t'den sonraki ilk TEFAS fiyatıyla eşler; 2026'da haftalık fark oynaklığını yaklaşık %40 azalttı. Performans sunum raporlarındaki aynı gün eşleştirmesi ayrı sütunda gösterilir.
- **Uyarı eşikleri:** haftalık fark ±2 puan, yıl başından fark ±5 puan (`src/config.py`).
- **Katkı:** bileşenin ölçüt getirisine zincirlenmiş katkısı; katkıların toplamı ölçüt getirisine eşittir.

## Doğrulama (21.12.2026)
`tools/validate_peers.py`, aynı ölçütü kullanan başka fonların yayımladığı rakamları yeniden üretir:
- Aktif Portföy CPU (BTK ile aynı ölçüt), 2026 ilk yarı: yayımlanan %59,934; XTKJS_CFCNTLTL ve dönem başı ağırlıkla %59,934. Fiyat endeksi XTKJS ile %59,812. Bu yüzden "XTKJS Getiri" = `XTKJS_CFCNTLTL`.
- İstanbul Portföy IRO (%65 NQROBO NTR + %35 KYD mevduat): yayımlanan 2024 %30,73 / 2025 %45,08; günlük zincirleme ve aynı gün kurla %30,70 / %45,07. Nasdaq'ta `NQROBO` fiyat endeksidir; RUT izahnamesi "Total Return" dediği için `NQROBOT` kullanılır.
- MSCI vekil serisi, S&P World Materials NTR ile (18.12.2025–18.12.2026, USD): günlük korelasyon 0,995, yıllık izleme farkı %2,2, haftalık fark standart sapması 0,28 puan (en fazla 0,87), 1 yıllık fark -0,59 puan. S&P serisi spglobal.com'dan ancak konut IP'siyle çekilebiliyor; otomatik akışta kullanılamaz.

## Açık konular
- MTD izahnamesindeki `SPDL15UP` kodu Bloomberg kuralına göre fiyat endeksi olabilir; ölçüt adı "Net Total Return" olduğu için net getiri esas alındı. Operasyon ekibiyle teyit edilmeli (fark 2026'da yaklaşık 1,7 puan/yıl, MTD ölçütüne etkisi ~1 puan).
- BV'nin resmi ölçüt hesaplama yöntemi (günlük zincirleme mi, dönem başı ağırlık mı) teyit edilmeli.

## Akış
cron-job.org pazartesi 10:30 (TR, iş #9129476) `build.yml` dosyasını `workflow_dispatch` ile tetikler → testler → `run.py` → çıktılar şifrelenip artifact olarak yüklenir (30 gün) → `send.py` ekibe yollar (6 günden eski rapor gönderilmez). Son ortak veri günü 4 günden eskiyse rapor üretilmez, mail gitmez.

## Gizlilik
- Rapor içeriği ve alıcılar Actions loglarına yazılmaz; artifact `ARTIFACT_PASS` ile AES-256 şifrelenir.
- Workflow yalnızca `workflow_dispatch` ile çalışır; fork/PR'lar secret'lara erişemez.
- Artifact'ı çözmek için: `openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in tematik-rapor.tar.gz.enc | tar -xzf -`

## Kurulum
1. Repoyu GitHub'a push et.
2. Settings → Secrets and variables → Actions: `SMTP_USER`, `SMTP_PASS` (Gmail uygulama şifresi), `MAIL_TO` (virgülle), `MAIL_CC` (opsiyonel), `ARTIFACT_PASS` (`openssl rand -base64 32`).
3. Actions → "Tematik ölçüt takibi - haftalık" → Run workflow (`send` kapalı) ile ilk testi yap.
4. cron-job.org: pazartesi 10:30 (TR) workflow_dispatch işi (#9129476). API anahtarı VPS'te `~/.config/cronjob.env` (CRONJOB_API_KEY); GitHub token'ı diğer rapor işleriyle aynı.

## Lokal çalıştırma
    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    python -m unittest discover -s tests -v
    python run.py                     # veri çek → hesapla → out/ (mail atmaz)
    python run.py --cache raw.pkl     # veriyi bir kez çek, sonraki koşularda önbellekten kullan
    python tools/validate_peers.py    # yöntemi yayımlanmış rakamlara karşı yeniden doğrula
    SMTP_USER=... SMTP_PASS=... MAIL_TO=... python send.py

## Dosyalar
- `src/config.py`: fonlar, ağırlıklar, seri kataloğu, eşikler
- `src/sources.py`: veri kaynakları (TEFAS, Borsa İstanbul, TCMB, Nasdaq GIW, Solactive, VettaFi, Indxx, MSCI). Uç noktalar belgelenmemiş site API'leridir; değişirse burası güncellenir.
- `src/compute.py`: ölçüt inşası, dönem getirileri, katkılar, uyarılar
- `src/pdf.py`, `src/xl.py`, `src/report_text.py`: çıktılar
- `tests/`: sentetik veriyle yöntem testleri

## Lisans
MIT (`LICENSE`). Lisans kodu kapsar; `assets/bv_logo.png` (BV Portföy logosu) ve marka kapsam dışıdır. Yazı tipi Plus Jakarta Sans, SIL OFL (`assets/fonts/OFL.txt`). Üretilen raporlar yatırım tavsiyesi değildir.
