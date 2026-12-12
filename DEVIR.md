# Devir notu: "Açık Verilerden Bilimsel Hipoteze" projesi (2026-12-12)

> **Tarihsel kayıt.** Bu not 12 Aralık 2026 öğleden sonraki durumu anlatır; sonrasında değişenler (yayın biçimi, tasarım, dal adları)
> burada güncellenmedi. Güncel durum için `README.md` ve `docs/bilimsel_iz.md` dosyalarına bakın.

Bu not, çalışmayı başka bir Claude hesabında **kayıpsız** sürdürmek için yazıldı. Yeni oturum önce bunu okumalı.
Kullanıcıyla (Ahmad) **Türkçe**, sade ve anlaşılır dille konuşulur; teknik terimler kısaca açıklanır.

---

## 1. Projenin amacı
Elimizdeki sağlık verilerini taramak, analiz edip kategorilendirmek; bu veriler ve güvenilir açık verilerle **gerçekçi,
veriyle test edilebilir, doğrulanabilir ve pratikte ürünleştirilebilir** hipotezler kurmak, sonra bunları geliştirmek.

## 2. Şimdiye kadar yapılanlar (sırayla)
1. **Veri tarama** → `docs/analiz/mimic-iv-ed-veri-taramasi.md` (MIMIC-IV-ED 2.2: 425.087 başvuru, 205.504 hasta; 6 tablo;
   kalite sorunları: imkânsız vital değerleri, ateş °F, ağrı metin alanı, ICD-9/10 karışık, yatış tanımı tutarsızlığı). H1–H8 hipotez önerileri.
2. **Hipotez sıralaması** → `docs/analiz/hipotez-siralamasi.md`. Sıra: (1) triaj karar destek / yatış skoru, (2) 72 sa geri dönüş,
   (3) ESI 3 içinde gizli yüksek risk, (4) kritik sonuç, eşitlik hipotezleri. Benzodiazepin–düşme hipotezi desteklenmedi.
3. **Kullanıcı kararları:**
   - 72 saatlik geri dönüş modeli **çıkarıldı**.
   - **Tek model**: triaj yatış skoru (1. sıra) + ESI 3 gizli yüksek risk uyarısı (3. sıra) birleşik.
   - Türkiye'de ESI yok (kırmızı/sarı/yeşil 3 renkli triaj) → **ESI'siz model** ana sürüm. Sarı alan ≈ ESI 3.
   - Ürün yalnız gizli risk değil, **her hastanın aciliyetini** göstermeli: sarı alandaki ~50 hasta için **canlı öncelik kuyruğu** arayüzün merkezinde.
   - Hemşire triaj verisini girer; yaş, geçmiş başvurular, ilaçlar hastane bilgi sisteminden (HBYS) gelir. Gerekçeler SHAP ile, son karar klinisyende.
4. **Ürün geliştirildi** (bkz. bölüm 4) ve **web sitesi** hazırlandı (bölüm 5).

## 3. Model oluşturma planının özeti
(Asıl belge: https://claude.ai/artifact/JPv8fkTkikRLpNLwHvPbvZ — yeni hesaptan açılamayabilir.)
- **Birincil sonuç:** yatış (hadm_id dolu veya ADMITTED/TRANSFER). **İkincil:** kritik olay (aşağıda).
- **Gizli risk uyarısı:** ESI 3 hastası, ESI 2 ortalama riskinde ise. **Uyarı bütçesi:** ESI 3'ün ≤ %10'u.
- **Modele girmeyenler:** ırk, sigorta, acil doluluğu, aynı başvurunun ilaç listesi (sızıntı; canlıda yalnız triaj öncesi e-Reçete geçmişi).
- **Yöntem:** gradient boosting + monoton kısıtlar, lojistik regresyon tabanı, kalibrasyon, bootstrap güven aralıkları, karar eğrisi,
  alt grup/adalet raporu, sızıntı testleri, zaman bazlı doğrulama (`anchor_year_group`).
- **Kapsam dışı:** 18 yaş altı, gebe, doğrudan travma ekibine alınan hasta (skor gösterilmez). Güvenli arıza: skor hesaplanamazsa kayıt yine yapılır.
- **Yol haritası (tahmini ~15 ay):** Faz 0 hazırlık → 1 MIMIC modeli → 2 dış doğrulama (MC-MED, NHAMCS) → 3 Türkiye uyarlaması → 4 sessiz mod + canlı pilot.
- **Mevzuat:** AB AI Act tıbbi cihaz yükümlülükleri Omnibus ile 2 Ağustos 2028'e ertelendi. Klinik kullanım TİTCK/MDR, etik kurul ister.

## 4. Ürün: triAIge / Triaj Öncelik Asistanı (v1.3)
- **Çıktılar:** kritik olay riski (12 sa içinde YBÜ; acilde vazopresör/inotrop, RSI ilacı [süksinilkolin, roküronyum, veküronyum, etomidat],
  resüsitasyon ilacı; 24 sa içinde ölüm), yatış olasılığı, 0–100 öncelik puanı (kritik %70 + yatış %30 yüzdelik), P1–P4 (10/30/60/120 dk),
  gizli yüksek risk (P1), bekleme süresi aşılınca yaşlanma, SHAP gerekçeleri.
- **Sonuçlar (test, 102.248 başvuru, hasta bazlı ayrım):** AUROC kritik **0,899** (yalnız ESI 0,797), yatış **0,862** (ESI 0,709).
  Zaman bazlı (≤2016 eğitim, ≥2018 test): 0,893 / 0,862. Kalibrasyon eğimi 0,99 / 1,00. Sızıntı testi (karışık etiket) 0,51.
  50 kişilik sarı alanda kritik hastanın medyan sırası 25 → 7. P1 = ESI 3'ün %6,8'i (kritik %8,0, yatış %87).
- **Sürüm geçmişi:** v1 (ilaç+ölüm) 0,869 → v1.1 (+YBÜ) 0,894 → v1.2 (+18 kronik hastalık grubu) 0,897 → v1.3 (+yaş, 24 sa ölüm, tüm yatışlar, kesin zamanlama) 0,899.
- Ayrıntılı belge: `docs/urun_triage_oncelik.md`. Model kartı: `docs/model_card_triage_v1.json`.

## 5. Kod haritası
| Yer | İçerik |
|---|---|
| `triage/` | veri hattı (`build_dataset.py`), özellikler (`features.py`, 208 özellik, 150 maddelik Türkçe şikâyet listesi), etiketler (`outcomes.py`), kronik hastalık (`comorbidity.py`), eğitim/doğrulama (`train.py`), skorlama (`model.py`), sentetik hasta (`synthetic.py`) |
| `app/` | FastAPI sunucusu + demo arayüzü. `REQUIRE_AUTH=1` iken Firebase belirteci doğrulanır, her kullanıcıya ayrı bellek içi kuyruk |
| `web/` | Firebase Hosting sitesi. `npm install && npm run build` (oturum paketi + `/demo/` üretir). Yayın kılavuzu `web/YAYINLAMA.md` |
| `Dockerfile`, `.gcloudignore`, `requirements-api.txt` | Cloud Run model sunucusu (`triaj-api`, `europe-west1`) |
| `tests/` | `python -m pytest -q tests` → gerçek veri gerekmez |
| `docs/analiz/` | veri tarama raporu ve hipotez sıralaması |

- **Git:** dal `claude/project-thread-jvi30n` → **PR #1** (taban `claude/project-thread-y7nh6b`), henüz birleştirilmedi.

## 6. Veri ve gizlilik (KESİN KURALLAR)
- Veri: MIMIC-IV-ED 2.2 + MIMIC-IV 3.1 (`hosp`: patients, admissions, diagnoses_icd; `icu`: icustays). **PhysioNet DUA** altında.
- **Ham MIMIC satırı ve eğitilmiş model paketi (`*.joblib`) asla repoya, dış servise veya belgeye girmez.** Yalnız toplu istatistik raporlanır.
- Demo ve site yalnızca **sentetik** hastalarla çalışır.
- **Yeni hesaba ayrıca taşınması gerekenler** (eski hesabın proje dosyalarında; kullanıcı indirip yeni yere koymalı):
  - Model paketi: `urun/model_triage_v1_3/bundle.joblib` + `model_card.json` → depoda `models/triage_v1_3/` içine (gitignore'da).
  - Ham veri: `mimic-iv-ed-2.2.zip`, `diagnoses_icd.csv.gz` (+ `patients.csv.gz`, `admissions.csv.gz`, `icustays.csv.gz` kullanıcının Drive/PhysioNet kaynağında).
  - Yalnız yeniden eğitim gerekirse ham veri lazım; site yayını için yalnız model paketi yeter.

## 7. Firebase durumu ve açık adımlar
- Firebase projesi **triAIge**, kimlik `triaige-90244`, web uygulaması `triaige` (yapılandırma `web/public/assets/firebase-config.js`, gizli değil).
- Plan **Spark** (ücretsiz). Model sunucusu (Cloud Run) için **Blaze** gerekli; henüz geçilmedi.
- Kullanıcı adreste sayı istemiyor → ek site **`triaige`** → `https://triaige.web.app` (`web/firebase.json` → `"site": "triaige"`).
- Yayını kullanıcı kendi bilgisayarında (Windows, PowerShell) yapıyor; servis hesabı anahtarı paylaşılmadı.

**Açık adımlar:**
1. Konsol: *Authentication → Get started* → Email/Password ve Google'ı aç; *Settings → Authorized domains* → `triaige.web.app` ekle.
2. Tanıtım sitesini yayınla (Spark):
   ```
   npm install -g firebase-tools
   firebase login
   git clone https://github.com/ahmad2431385/grupikibilimselhipotez.git
   cd grupikibilimselhipotez
   git checkout claude/project-thread-jvi30n
   cd web
   npm install
   npm run build
   firebase hosting:sites:create triaige --project triaige-90244
   firebase deploy --only hosting --config firebase.spark.json
   ```
3. Blaze'e geç (bütçe uyarısı kur) → model paketini `models/triage_v1_3/` içine koy → depo kökünde:
   ```
   gcloud auth login
   gcloud config set project triaige-90244
   gcloud run deploy triaj-api --source . --region europe-west1 --allow-unauthenticated --max-instances 1 --memory 1Gi --set-env-vars REQUIRE_AUTH=1,FIREBASE_PROJECT=triaige-90244
   cd web && firebase deploy --only hosting
   ```
4. Yayından önce: yasal metinlerdeki köşeli parantezler (veri sorumlusu adı, adres, e-posta), taslak uyarısının kaldırılması,
   hukukçu kontrolü, `hakkinda.html` iletişim adresi, KVKK m.9 yurt dışı aktarım dayanağı, PhysioNet koşulları.
5. Canlıda dene: kayıt, giriş, şifre sıfırlama, Google girişi, girişsiz `/demo/` yönlendirmesi, girişsiz `/api/queue` → 401.

## 8. İleride
- Dış doğrulama: MC-MED (PhysioNet, ayrı erişim izni), NHAMCS 2022 (ücretsiz; eski ortamda ftp.cdc.gov ağda engelliydi).
- Triaj hemşireleriyle kullanılabilirlik testi; hedef sürelerin klinisyenlerle kesinleştirilmesi; Türkiye verisiyle yeniden kalibrasyon.
- İlaç geçmişinin modelden çıkarılmasının sınanması (permütasyon katkısı ≈0).
- Kullanıcı hipotez çalışmasından **Canva'da bilimsel poster** yapmak istiyor (henüz başlanmadı).
- MIMIC tarihleri hasta başına kaydırıldığı için acil doluluğu/takvim analizi yapılamaz.

## 9. Teknik tuzaklar
- Parquet'ten gelen şikâyet listeleri numpy dizisi; `make_features` ve `model.score` bunu kabul etmeli (bir kez sessizce boş kalmıştı).
- Geçmiş özellikler yalnızca triaj anında **bitmiş** olaylardan (çıkış/taburculuk saati) hesaplanır; `tests/` içinde uçtan uca test var.
- MIMIC 89 yaş üstünü maskeler (anchor_age 91) → yaş 90'da kesilir.
- Sarı alanda gösterilen yüzdeler `recalibration_sari` ile düzeltilir; sıralama/düzeyler genel olasılıkla hesaplanır.
- Ekranda uç olasılıklar ">%99" / "<%1" gösterilir.

---

## Yeni sohbete yapıştırılacak başlangıç mesajı

```
Merhaba. "Açık Verilerden Bilimsel Hipoteze" projesine başka bir Claude hesabından devam ediyorum.
GitHub deposu: ahmad2431385/grupikibilimselhipotez, dal: claude/project-thread-jvi30n (PR #1).
Lütfen önce depodaki DEVIR.md dosyasını baştan sona oku; projenin amacı, kararlarım, model sonuçları,
gizlilik kuralları (PhysioNet DUA) ve Firebase'deki açık adımlar orada. Benimle Türkçe ve sade konuş.
Şu an kaldığımız yer: triAIge sitesini Firebase'de (proje triaige-90244, adres triaige.web.app) yayınlamak.
DEVIR.md'yi okuduktan sonra bana durumu 3–4 cümleyle özetle ve sıradaki adımı söyle.
```
