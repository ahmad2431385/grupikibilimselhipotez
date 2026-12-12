# Açık Verilerden Bilimsel Hipoteze: MIMIC-IV analiz hattı

## Ürün: Triaj Öncelik Asistanı (araştırma prototipi)

Acil serviste sarı alanda bekleyen hastaları triaj anındaki bilgilerle canlı olarak önceliklendiren karar destek prototipi:
kritik müdahale riski, yatış olasılığı, öncelik düzeyi (P1–P4), gizli yüksek risk uyarısı ve SHAP gerekçeleri.
Ayrıntılar, sonuçlar ve ekran görüntüleri: **[docs/urun_triage_oncelik.md](docs/urun_triage_oncelik.md)**.
Kod: `triage/` (veri hattı, özellikler, eğitim, skorlama), `app/` (FastAPI + arayüz), `tests/`.
Klinik kullanım için onaylı değildir; demo yalnızca sentetik hastalarla çalışır.

---

Bu repo **yalnızca kod ve özet çıktı** içerir. MIMIC-IV verisinin kendisi buraya asla girmez.

## Neden böyle?

Drive klasöründeki veri (MIMIC-IV 3.1, MIMIC-IV-ED 2.2, MIMIC-IV-Ext Clinical Decision Support 1.0.2)
**PhysioNet Credentialed Health Data License 1.5.0** ile lisanslıdır. Bu lisans:

- erişimin başkasıyla paylaşılmasını yasaklar (madde 3),
- verinin güvenliğinin korunmasını ister (madde 4),
- yayınlara ait kodun açık bir depoya konmasını ister (madde 8).

PhysioNet'in [LLM kullanım duyurusu](https://physionet.org/news/post/llm-responsible-use/) (24 Eylül 2025)
verinin üçüncü taraf yapay zekâ servislerine gönderilmemesini, yerel modellerin tercih edilmesini söyler.

Bu yüzden iş bölümü şöyle:

| Kim | Ne yapar |
|---|---|
| Claude | Kodu yazar, sentetik veriyle test eder, özet tabloları yorumlar, hipotez üretir |
| Yetkili araştırmacı (PhysioNet onaylı, DUA imzalı) | Kodu **kendi bilgisayarında** gerçek veriyle çalıştırır, yalnızca `outputs/shareable/` içeriğini paylaşır |

Veriye erişen herkesin kendi PhysioNet kimlik doğrulaması ve her veri seti için ayrı imzalanmış DUA'sı olmalıdır.

## Kurulum

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Adımlar

1. Drive'daki `mimiciv_3.1` klasörünü (hosp/, icu/, zip dosyaları, SHA256SUMS.txt) bilgisayarınızda `data/raw/` içine indirin.
2. Parquet'e dönüştürün (büyük tablolar için ~30-90 dk, ~25 GB boş disk):
   ```bash
   python scripts/01_convert.py --raw data/raw --out parquet --sha data/raw/SHA256SUMS.txt
   ```
3. Veri sözlüğü:
   ```bash
   python scripts/02_dictionary.py
   ```
4. Keşifsel analiz:
   ```bash
   python scripts/03_eda.py
   ```
5. `outputs/shareable/` içindeki `eda_report.md` ve `data_dictionary.md` dosyalarını **gözle kontrol edip** paylaşın.

### Gerçek veri olmadan test

```bash
python scripts/make_synthetic.py --out synthetic/raw
python scripts/01_convert.py --raw synthetic/raw --staging synthetic/staging --out synthetic/parquet
MIMIC_PARQUET=synthetic/parquet MIMIC_OUT=synthetic/out python scripts/03_eda.py
```

## Gizlilik korumaları

- `.gitignore` tüm csv, csv.gz, parquet, zip ve `data/`, `parquet/` klasörlerini dışarıda bırakır.
- Tüm sayımlarda 10'dan küçük hücreler `<10` olarak gizlenir; payı gizlenen oranlar da boş bırakılır.
- Veri sözlüğü hiçbir zaman min/max, kimlik kolonu değeri veya serbest metin örneği göstermez.
- Laboratuvar dilimlerinde uç değerler yerine dilim içi p10/p90 verilir.

## Klasörler

| Yol | İçerik |
|---|---|
| `scripts/01_convert.py` | ZIP açma, SHA256 doğrulama, CSV.GZ → Parquet (DuckDB, akış halinde) |
| `scripts/02_dictionary.py` | Otomatik veri sözlüğü |
| `scripts/03_eda.py` | Keşifsel analiz, 13 özet tablo |
| `scripts/make_synthetic.py` | MIMIC şemasında sahte test verisi |
| `scripts/pilot_ed/` | MIMIC-IV-ED pilot betikleri (şema, dağılımlar, pilot testler, sızıntı kontrolü) |
| `docs/triage_model_plani.md` | Triage risk skoru modeli oluşturma planı |
| `docs/hipotez_yonleri.md` | İlk hipotez adayları ve test planları |
| `triage/`, `app/`, `tests/` | Triaj Öncelik Asistanı (bkz. `docs/urun_triage_oncelik.md`) |
| `outputs/shareable/` | Paylaşılabilir özet çıktılar (repoya yalnızca README girer) |
