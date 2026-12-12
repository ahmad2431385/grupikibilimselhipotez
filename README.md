# TriAIge: Triaj Öncelik Asistanı

[![testler](https://github.com/ahmad2431385/grupikibilimselhipotez/actions/workflows/testler.yml/badge.svg)](https://github.com/ahmad2431385/grupikibilimselhipotez/actions/workflows/testler.yml)

"Açık Verilerden Bilimsel Hipoteze" çalışmasının deposu. Acil serviste aynı triaj seviyesinde (sarı alan) bekleyen hastaları,
triaj anında bilinen bilgilerle kritik olay ve yatış riskine göre sıralayan bir karar destek prototipi ve arkasındaki analiz.

> **Araştırma prototipidir, klinik kullanım için onaylı değildir.** Demo yalnız uydurma (sentetik) hastalarla çalışır.
> Son karar klinisyene aittir; düşük skor hiçbir hastanın aciliyetini düşürmek için kullanılmaz.

**Hipotez:** Triaj seviyesini (ESI) hiç kullanmayan bir model, aynı seviyedeki (ESI 3, sarı alan) hastaları kritik olay riskine göre
sıralayabilir; böylece sırada bekleyen gizli yüksek riskli hasta öne alınabilir.

| Bulgu (test seti: modelin görmediği 102.248 başvuru, MIMIC-IV-ED v2.2) | Sayı |
|---|---|
| Yalnız ESI 3 hastaları içinde kritik olayı ayırt etme (AUROC) | **0,813** (%95 GA 0,800 ile 0,827) |
| Gizli yüksek risk uyarısı ESI 3 hastalarının %6,8'ine çıkar; bu grupta kritik olay oranı | **%8,0** (uyarı almayanlarda %1,35) |
| 50 kişilik sarı alan kuyruğu benzetiminde kritik hastanın ortanca sırası | rastgele sırada 25., model ile **7.** |
| Tüm test setinde AUROC: kritik olay, yatış | 0,899 ve 0,862 |

Canlı site ve demo: <https://triaige.hemsefer.com>

**Ekip (HSV Grup 2):** Ahmad Omar MUKHTAR, Zekeriyya Esad GEZEN, Muhammed KANAL, Abdullah KARA, İbrahim Talha KELEŞ. İletişim: triaige@hsvgrup2.com.tr, 0551 892 97 58, 0551 134 96 56.

## Nereden başlamalı: okuma rehberi

| Bakış açısı | Önce buraya bakın |
|---|---|
| Acil tıp | [`docs/urun_triage_oncelik.md`](docs/urun_triage_oncelik.md): ne yapar, kritik sonuç neden böyle tanımlandı, arayüz. [`docs/bilimsel_iz.md`](docs/bilimsel_iz.md): "Yorum" ve "Kendi itirazlarımız" |
| İstatistik | [`docs/bilimsel_iz.md`](docs/bilimsel_iz.md): plan ile yapılan arasındaki farklar, yayımlanmış sayılarla karşılaştırma. [`docs/model_card_triage_v1.json`](docs/model_card_triage_v1.json), [`docs/figurler/`](docs/figurler/), `triage/train.py`, `scripts/tutarlilik_kontrolu.py` |
| Veri mühendisliği | [`docs/analiz/mimic-iv-ed-veri-taramasi.md`](docs/analiz/mimic-iv-ed-veri-taramasi.md), `triage/build_dataset.py`, `triage/features.py`, `triage/outcomes.py`, `triage/comorbidity.py`, aşağıda "Veri ve gizlilik" |
| Yapay zekâ | `triage/train.py` (monoton kısıtlı LightGBM, izotonik kalibrasyon, sızıntı ve permütasyon sınamaları), `triage/model.py` (skorlama, SHAP gerekçeleri), model kartı |
| Yazılım | `app/server.py` (FastAPI), `app/static/` (arayüz), `tests/`, `web/` (site, `web/build.mjs`), aşağıda "Beş dakikada deneyin" |
| Ürün | [`docs/urun_triage_oncelik.md`](docs/urun_triage_oncelik.md) "Arayüz" bölümü, [`docs/triage_model_plani.md`](docs/triage_model_plani.md): klinik çerçeve, zayıf noktalar, yol haritası; canlı demo |
| Tanıtım | Canlı site, `web/public/` |

Zayıf yanlarımızı saklamıyoruz: plandan sapmalar, test setine kaç kez bakıldığı, modelin zayıf kaldığı gruplar ve
yapılmayan doğrulamalar [`docs/bilimsel_iz.md`](docs/bilimsel_iz.md) içinde açıkça yazılıdır.

## Beş dakikada deneyin (ham veri gerekmez)

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m pytest -q tests                  # bütün testler; gerçek veri gerekmez
python scripts/tutarlilik_kontrolu.py      # model kartındaki sayıları birbirine karşı sınar
pip install matplotlib && python scripts/figurler.py   # Figür A ve B'yi yeniden çizer
python -m triage.demo_bundle --serve       # arayüzü sentetik bir modelle açar: http://127.0.0.1:8000
```

**Son komut hakkında:** Gerçek model paketi veri lisansı gereği bu dosyalarda yoktur. `triage.demo_bundle`, kodun uçtan uca çalıştığını
görebilmeniz için uydurma hastalarla küçük bir model eğitir. Bu **yalnız kurulum denemesidir, başarı ölçümü değildir**: ekrandaki riskler
gerçek modelin sonuçları değildir ve model kartı ekranı boş gelir. Gerçek modelle çalışan demo canlı sitededir.

Belgelerdeki sayıları ham veriden yeniden üretmek için PhysioNet erişimi gerekir; adımlar
[`docs/urun_triage_oncelik.md`](docs/urun_triage_oncelik.md) "Çalıştırma" bölümündedir (eğitim yaklaşık 18 dakika).

## Veri ve gizlilik

**Depoda olan:** kod, toplu (özet) istatistikler, model kartı, belgeler. **Depoda olmayan:** hasta düzeyinde tek bir satır,
eğitilmiş model paketi (`*.joblib`), gizli anahtar. `.gitignore` bütün csv, parquet, zip ve model dosyalarını dışarıda bırakır;
git geçmişinin tamamı tarandı. Tüm sayımlarda 10'dan küçük hücreler `<10` olarak gizlenir.

Veri (MIMIC-IV 3.1, MIMIC-IV-ED 2.2) **PhysioNet Credentialed Health Data License 1.5.0** ile lisanslıdır. Bu lisans
erişimin başkasıyla paylaşılmasını yasaklar (madde 3), verinin güvenliğinin korunmasını ister (madde 4) ve yayınlara ait kodun
açık bir depoya konmasını ister (madde 8). Veriye erişen herkesin kendi PhysioNet kimlik doğrulaması ve imzalı sözleşmesi olmalıdır.

**Analiz nerede yapıldı:** Triaj modeli çalışmasında veri dosyaları, PhysioNet erişimi olan proje sahibi tarafından Claude çalışma alanına
yüklendi; analizler ve model eğitimi orada çalıştırıldı. PhysioNet'in [24 Eylül 2025 duyurusu](https://physionet.org/news/post/llm-responsible-use/)
çevrim içi yapay zekâ servisleriyle çalışırken verinin saklanmamasını, model eğitiminde kullanılmamasını ve insan incelemesine
açılmamasını ister, yerel çalışmayı önerir ve uyumun sorumluluğunu araştırmacıya verir. Bu koşulların sağlandığı bu çalışmada ayrıca
belgelenmedi; bunu bir sınırlılık olarak yazıyoruz ([`docs/bilimsel_iz.md`](docs/bilimsel_iz.md)). Aşağıdaki genel analiz hattı ise verinin
yalnız araştırmacının kendi bilgisayarında işlenmesi için tasarlanmıştır ve sonraki aşamada izlenecek yol budur.

**Canlı demo:** Site Firebase Hosting'de, model sunucusu proje sahibinin bilgisayarında çalışır ve siteye Cloudflare üzerinden bağlanır.
Demo yalnız uydurma hastalarla çalışır; siteye hasta verisi girilmez.

## Genel analiz hattı (MIMIC-IV 3.1): kurulum

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### Adımlar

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
| `scripts/figurler.py` | Poster figürlerini model kartındaki toplu sayılardan çizer |
| `scripts/tutarlilik_kontrolu.py` | Model kartındaki sayıları birbirine karşı sınar (ham veri gerekmez) |
| `docs/kirmizi_alan_olcutleri.md` | Kırmızı alan ölçütleri: kaynaklar, gerekçeler, veriyle betimsel kontrol (`triage/kurallar.py`) |
| `docs/bilimsel_iz.md` | Sekiz adım, plan sapmaları, karşılaştırmalar, özgünlük, sınırlılıklar |
| `docs/urun_triage_oncelik.md` | Ürün belgesi: ne yapar, sonuçlar, arayüz |
| `docs/model_card_triage_v1.json` | Model kartı: bütün toplu başarı ölçütleri |
| `docs/poster/`, `docs/sunum/` | Tek sayfa poster (PDF), tanıtım sunumu (PPTX ve PDF, 15 slayt) ve ayrıntılı bilimsel sunum (`triaige_sunum_bilimsel.pptx`) |
| `docs/figurler/` | Figür A (orman grafiği), Figür B (kalibrasyon) ve çizilen sayıların tablosu |
| `docs/analiz/` | Veri taraması ve hipotez sıralaması raporları |
| `docs/triage_model_plani.md` | Triage risk skoru modeli oluşturma planı |
| `docs/hipotez_yonleri.md` | İlk hipotez adayları ve test planları |
| `triage/`, `app/`, `tests/` | Triaj Öncelik Asistanı: veri hattı, eğitim, skorlama, sunucu ve arayüz, testler |
| `web/` | Tanıtım sitesi ve oturum açma (Firebase Hosting) |
| `SURUM_NOTLARI.md`, `LICENSE` | Sürüm notları; lisans (kod MIT, veri PhysioNet lisansında ve depoda yok) |
| `DEVIR.md` | 12 Aralık öğlen tarihli devir notu (tarihsel kayıt; güncel durum bu dosyadadır) |
| `outputs/shareable/` | Paylaşılabilir özet çıktılar (repoya yalnızca README girer) |
