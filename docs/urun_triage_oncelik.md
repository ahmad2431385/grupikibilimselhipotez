# Triaj Öncelik Asistanı (araştırma prototipi, v1.2)

> **Klinik kullanım için onaylı değildir.** Klinik karar destek amaçlı bir araştırma prototipidir. Demo yalnızca
> sentetik (uydurma) hastalarla çalışır. Son karar klinisyene aittir; düşük skor hiçbir hastanın aciliyetini düşürmek için kullanılmaz.

![Bekleme kuyruğu](img/kuyruk.png)

## Ne yapar?

Sarı (veya yeşil) alanda bekleyen her hasta için triaj anındaki bilgilerden iki olasılık hesaplar ve kuyruğu canlı olarak sıralar:

| Çıktı | Anlamı |
|---|---|
| **Kritik sonuç riski** | Gelişten sonraki 12 saat içinde yoğun bakım yatışı, ya da acil kalışı sırasında vazopresör/inotrop, entübasyon ilacı, resüsitasyon ilacı gerekmesi veya acilde ölüm |
| **Yatış olasılığı** | Servis/YBÜ yatışı veya başka hastaneye sevk |
| **Öncelik puanı (0–100)** | Sarı alan referans popülasyonunda kritik riskin (ağırlık 0,7) ve yatış riskinin (0,3) yüzdelik sırası |
| **Öncelik düzeyi** | P1 Hemen (10 dk) · P2 Çok öncelikli (30 dk) · P3 Öncelikli (60 dk) · P4 Standart (120 dk) |
| **Gizli yüksek risk (P1)** | Hasta, ESI 2 hastaları kadar riskli görünüyor (kritik risk ≥ %22 veya yatış ≥ %84). Akışı kesen tek uyarı |
| **Gerekçeler** | İki modelin SHAP katkılarından en etkili 3 neden, klinik dille |

Kuyruk sırası: etkin düzey → öncelik puanı → bekleme süresi. Hedef süresini aşan P3/P4 hasta bir düzey yükselir (yaşlanma);
böylece düşük skorlu hasta süresiz bekletilmez. Model ESI'yi veya renk kodunu **kullanmaz** (Türkiye'de ESI yok).

## Kritik sonuç tanımı: neden bu seçildi?

Aciliyet için yalnızca yatışı hedef almak yetersiz: yatış, yatak durumu ve hekim alışkanlığından etkilenir ve "bu hasta ne kadar
çabuk görülmeli?" sorusunu doğrudan yanıtlamaz. Hastane mortalitesi MIMIC-IV `hosp` modülünde, projede henüz yok.
Şu adaylar değerlendirildi:

| Aday | Değerlendirme | Karar |
|---|---|---|
| **12 saat içinde YBÜ yatışı** (`icu/icustays`, aynı `hadm_id`) | Plandaki ikincil sonucun karşılığı. Acil başvurularının %6'sı; ESI ile güçlü gradyan. Acilden YBÜ'ye geçişin medyanı 5,6 saat | **Seçildi (v1.1)** |
| **Pyxis'te kritik ilaç + acilde ölüm** | Nesnel tedavi kaydı, triaj kararından bağımsız. ESI ile güçlü gradyan: ESI 1 %16, ESI 2 %3,7, ESI 3 %1,0, ESI 4 %0,1. İlk kritik ilacın medyan zamanı gelişten 1,5 saat sonra (%87'si ilk 6 saatte), yani zamana duyarlı | **Seçildi** |
| ESI 1 | Hemşirenin triaj kararıdır; hedefe eklemek, modelin hemşireyi taklit etmesine yol açar (döngüsellik) ve ESI'siz modelin amacını bozar | Hedefe eklenmedi |
| Yatış | Ayrı bir çıktı olarak tutuldu (yatak planlaması, plan uyumu); öncelik puanında %30 ağırlık | İkincil çıktı |

Kritik ilaç listesi (`triage/outcomes.py`): norepinefrin, epinefrin, fenilefrin (IV), vazopressin, dopamin, dobutamin;
süksinilkolin, roküronyum, veküronyum, etomidat; adenozin, IV atropin, IV amiodaron, alteplaz, %50 dekstroz, IV nalokson,
sodyum bikarbonat, mannitol, %3 NaCl. Propofol (prosedürel sedasyonda da kullanılır) ve buprenorfin-nalokson dahil edilmedi.
İki bileşen birlikte: kritik sonuç oranı %7,5 (yalnız ilaç/ölüm %3,0, yalnız YBÜ %6,0). ESI'ye göre oran: ESI 1 %39, ESI 2 %10,5,
ESI 3 %1,8, ESI 4 %0,1. v1'de (yalnız ilaç + ölüm) kritik AUROC 0,869 idi; YBÜ eklenince 0,894'e, önceki tanılar da eklenince 0,897'ye çıktı.

## Veri ve özellikler

- **Veri:** MIMIC-IV-ED v2.2, 413.222 başvuru (görülmeden ayrılan ve kaçanlar sonucu bilinmediği için çıkarıldı).
- **Bölme:** hasta bazlı; eğitim %65 (269.489), kalibrasyon %10 (41.485), test %25 (102.248). Test yalnızca bir kez açıldı.
- **Özellikler (207):** triaj vitalleri ve türetilmiş göstergeler (şok indeksi, nabız basıncı, OAB, SpO₂<92, eksik vital sayısı),
  ağrı ve "değerlendirilemedi" bayrağı, cinsiyet, geliş şekli, geliş saati, son 12 ay/30 gün başvuru-yatış-kritik olay,
  **triaj öncesi ilaç geçmişi**, **önceki tanılardan 18 kronik hastalık grubu** (v1.2) ve **150 maddelik yapılandırılmış şikâyet listesi** (CEDIS benzeri, Türkçe).
- **Sızıntı önlemi:** aynı başvurunun ilaç listesi (medrecon) kullanılmadı; yerine son 365 gündeki önceki başvurularda kayıtlı
  ilaçlar kullanıldı (canlıda e-Reçete geçmişinin karşılığı). Etiketi karıştırılmış veride eğitilen model test setinde AUROC 0,52 veriyor (anlamlı sinyal yok).
- **Şikâyet:** serbest İngilizce metin yerine yapılandırılmış liste. Sınamada 150 serbest terimle neredeyse aynı sonucu verdi
  (yatış 0,8445'e karşı 0,8451), bu yüzden Türkiye'ye taşınabilir liste seçildi. Arayüzde aranabilir açılır listedir.
- **Önceki tanılar (v1.2):** Önceki acil başvurularının tanıları ve `hosp/diagnoses_icd` içindeki önceki yatış tanıları
  ICD-9/10'dan 18 gruba eşlendi (kalp yetmezliği, KOAH, kronik böbrek, kanser, demans vb.; `triage/comorbidity.py`).
  Yalnızca bu başvurudan kesin olarak önce zamanlanabilen kayıtlar kullanıldı. `admissions` tablosu olmadığı için yatış zamanı,
  o yatışa bağlı acil başvurusundan veya YBÜ girişinden alındı; zamanı bilinemeyen yatışlar (%53) dışarıda kaldı. Başvuruların %53'ünde
  en az bir önceki tanı kaydı var. Kazanç: kritik +0,003, yatış +0,004 AUROC.
- **Yaş yok:** MIMIC-IV-ED'de yaş bulunmuyor. Arayüzde gösterilir ama bu sürüm modele girmez. `hosp` modülü ilk iş.

## Model ve sonuçlar (test seti, modelin görmediği hastalar)

LightGBM, klinik monotonluk kısıtıyla (SpO₂ düştükçe ve geçmiş yatış arttıkça risk azalmaz; iç doğrulamada maliyeti 0,0002),
izotonik kalibrasyon. Ayrıntılı ölçütler: [`model_card_triage_v1.json`](model_card_triage_v1.json).

| | Kritik sonuç | Yatış |
|---|---|---|
| **Model (ESI'siz, ana)** | **0,897** (%95 GA 0,893–0,900) | **0,850** (0,848–0,853) |
| Yalnızca ESI | 0,796 | 0,709 |
| Lojistik regresyon (ESI'siz) | 0,886 | 0,833 |
| LightGBM + ESI (karşılaştırma) | 0,905 | 0,859 |
| Kalibrasyon eğimi / B/G oranı | 0,99 / 0,99 | 0,99 / 1,00 |
| Yalnız ESI 3 içinde AUROC | 0,805 | 0,802 |

**Sarı alan (ESI 3) içinde öncelik düzeyleri (test):**

| Düzey | Hastaların payı | Kritik sonuç | Yatış |
|---|---|---|---|
| P1 gizli yüksek risk | %6,9 | %7,7 | %85 |
| P2 | %17,6 | %4,2 | %61 |
| P3 | %35,6 | %1,1 | %39 |
| P4 | %40,0 | %0,3 | %18 |
| *Karşılaştırma: ESI 2* | | *%10,6* | *%70* |

P1 uyarısı ESI 3'ün %6,9'una çıkıyor (plan bütçesi ≤ %10). Bu hastalarda yatış ESI 2'nin üstünde (%85), kritik sonuç ESI 3
ortalamasının 4 katı (%7,7) ama ESI 2'nin (%10,6) biraz altında.

**50 kişilik sarı alan simülasyonu (3.000 rastgele kuyruk, test hastaları):** kritik hastanın medyan sırası model ile **7.**,
geliş sırasında 25.; kritik hastaların ilk 5'te olma oranı **%44**'e karşı %10; ilk 10 hastada yatış oranı %70'e karşı %37.

**Karar eğrisi (yatış):** %20–60 eşik aralığının tamamında model, "ESI 1–2'yi yatır" ve "herkesi yatır" stratejilerinden yüksek net fayda veriyor.

**Adalet:** Kadın/erkek AUROC farkı ≤ 0,013. Irk modele girmez; ırk grupları arasında kritik sonuçta en düşük 0,872 (Hispanik),
yatışta 0,840. Planın ≤ 0,03 hedefi bazı karşılaştırmalarda aşılıyor (ör. kritik: Hispanik 0,872, Asyalı 0,900); dış doğrulamada izlenmeli.

**Bilinen zayıflıklar:** Model ESI'yi bilmediği için ESI 3 içinde kritik riski bir miktar fazla tahmin ediyor (B/G 1,6); sıralama
etkilenmez ama yüzde değerleri sarı alanda temkinle okunmalı. Tek merkez, ABD, 2011–2019. Türkiye'de dış doğrulama ve yeniden kalibrasyon yapılmadı.

## Arayüz

- **Bekleme kuyruğu (merkez):** sıra, düzey, öncelik puanı, kritik risk, yatış, canlı bekleme sayacı ve hedef süre çubuğu,
  gizli risk / eksik veri / gerekçeli geçildi bayrakları. Alan sekmeleri (kırmızı/sarı/yeşil), arama, KPI şeridi, "sıradaki önerilen hasta".
- **Hasta ayrıntısı:** risk kutuları ("benzer 10 hastadan 7'si yatırıldı" biçimi), sarı alan ve ESI 2 ortalamasıyla kıyas,
  riski artıran / azaltan nedenler, vitaller (anormal olanlar vurgulu), HBYS geçmişi, eylemler.
- **Yeni triaj kaydı:** aranabilir şikâyet listesi, vitaller, HBYS/e-Reçete'den gelen alanlar; **yazarken canlı skor önizlemesi**.
- **Gizli yüksek risk uyarısı:** "Alanı yükselt" veya "Geç (gerekçe seç)". Her tepki denetim kaydına yazılır.
- **Model kartı ve denetim kaydı** ekranları.
- Demo kuyruğu elle yazılmış klinik senaryolardan üretilir ve gerçek bir sarı alandan daha ağır hastalar içerir; bu yüzden ekranda P1 oranı (~%15–20) gerçek veride beklenenden (%7) yüksek görünür.
- Tasarım ilkeleri plandaki gibi: risk için triaj renkleri (kırmızı/sarı/yeşil) kullanılmaz, mor tonlu ayrı bir görsel dil var;
  düşük risk sakin gri; renk tek başına anlam taşımaz (her düzeyde kod ve yazı var).

| Triaj formu | Gizli risk uyarısı | Model kartı |
|---|---|---|
| ![](img/triage_formu.png) | ![](img/gizli_risk_uyarisi.png) | ![](img/model_karti.png) |

## Çalıştırma

```bash
pip install -r requirements.txt
# 1) Veri seti (yerelde, PhysioNet DUA kapsamında)
python -m triage.build_dataset --ed /yol/mimic-iv-ed-2.2/ed --icu /yol/mimiciv/3.1/icu/icustays.csv.gz \
    --dx /yol/mimiciv/3.1/hosp/diagnoses_icd.csv.gz --out data/triage_dataset.parquet
# 2) Eğitim + doğrulama (~15 dk, 4 çekirdek)
python -m triage.train --data data/triage_dataset.parquet --out models/triage_v1
# 3) Arayüz
TRIAGE_MODEL=models/triage_v1 uvicorn app.server:app --port 8000   # http://localhost:8000
# Testler (gerçek veri gerekmez)
python -m pytest -q tests
```

Eğitilmiş model paketi MIMIC'ten türetildiği için depoya konmadı; proje klasöründe `urun/model_triage_v1_2/` altında duruyor (önceki sürümler `model_triage_v1/`, `model_triage_v1_1/`).

## Plan ile uyum ve sonraki adımlar

Plandaki kararlar uygulandı: ESI'siz ana model, gizli yüksek risk tanımı ve ≤ %10 bütçe, SHAP gerekçeleri, monoton kısıtlı
gradient boosting, lojistik taban karşılaştırması, kalibrasyon, bootstrap GA, karar eğrisi, alt grup raporu, sızıntı testleri,
kapsam dışı hastalar (18 yaş altı, gebe, travma ekibi) için skor gösterilmemesi, güvenli arıza (skor hesaplanamazsa kayıt yine yapılır),
denetim kaydı. Yeni: kritik sonuç çıktısı, öncelik puanı/düzeyleri ve canlı bekleme kuyruğu.

Sonraki adımlar: (1) MIMIC-IV `hosp/patients` ve `hosp/admissions` ile yaşı, hastane ölümünü ve tüm yatışların zamanını eklemek;
(2) `anchor_year_group` ile zaman bazlı doğrulama; (3) MC-MED dış doğrulaması; (4) triaj hemşireleriyle kullanılabilirlik testi
ve hedef sürelerin klinisyenlerle kesinleştirilmesi; (5) Türkiye pilot verisiyle yeniden kalibrasyon.
