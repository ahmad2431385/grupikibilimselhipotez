# Triaj Öncelik Asistanı (araştırma prototipi, v1)

> **Klinik kullanım için onaylı değildir.** Klinik karar destek amaçlı bir araştırma prototipidir. Demo yalnızca
> sentetik (uydurma) hastalarla çalışır. Son karar klinisyene aittir; düşük skor hiçbir hastanın aciliyetini düşürmek için kullanılmaz.

![Bekleme kuyruğu](img/kuyruk.png)

## Ne yapar?

Sarı (veya yeşil) alanda bekleyen her hasta için triaj anındaki bilgilerden iki olasılık hesaplar ve kuyruğu canlı olarak sıralar:

| Çıktı | Anlamı |
|---|---|
| **Kritik müdahale riski** | Acil kalışı sırasında vazopresör/inotrop, entübasyon ilacı, resüsitasyon ilacı gerekmesi veya acilde ölüm |
| **Yatış olasılığı** | Servis/YBÜ yatışı veya başka hastaneye sevk |
| **Öncelik puanı (0–100)** | Sarı alan referans popülasyonunda kritik riskin (ağırlık 0,7) ve yatış riskinin (0,3) yüzdelik sırası |
| **Öncelik düzeyi** | P1 Hemen (10 dk) · P2 Çok öncelikli (30 dk) · P3 Öncelikli (60 dk) · P4 Standart (120 dk) |
| **Gizli yüksek risk (P1)** | Hasta, ESI 2 hastaları kadar riskli görünüyor (kritik risk ≥ %7,9 veya yatış ≥ %84). Akışı kesen tek uyarı |
| **Gerekçeler** | İki modelin SHAP katkılarından en etkili 3 neden, klinik dille |

Kuyruk sırası: etkin düzey → öncelik puanı → bekleme süresi. Hedef süresini aşan P3/P4 hasta bir düzey yükselir (yaşlanma);
böylece düşük skorlu hasta süresiz bekletilmez. Model ESI'yi veya renk kodunu **kullanmaz** (Türkiye'de ESI yok).

## Kritik sonuç tanımı: neden bu seçildi?

Aciliyet için yalnızca yatışı hedef almak yetersiz: yatış, yatak durumu ve hekim alışkanlığından etkilenir ve "bu hasta ne kadar
çabuk görülmeli?" sorusunu doğrudan yanıtlamaz. YBÜ yatışı ve ölüm MIMIC-IV `hosp`/`icu` modülünde, projede henüz yok.
Bu yüzden MIMIC-IV-ED içinden türetilebilen üç vekil gösterge değerlendirildi:

| Aday | Değerlendirme | Karar |
|---|---|---|
| **Pyxis'te kritik ilaç + acilde ölüm** | Nesnel tedavi kaydı, triaj kararından bağımsız. ESI ile güçlü gradyan: ESI 1 %16, ESI 2 %3,7, ESI 3 %1,0, ESI 4 %0,1. İlk kritik ilacın medyan zamanı gelişten 1,5 saat sonra (%87'si ilk 6 saatte), yani zamana duyarlı | **Seçildi** |
| ESI 1 | Hemşirenin triaj kararıdır; hedefe eklemek, modelin hemşireyi taklit etmesine yol açar (döngüsellik) ve ESI'siz modelin amacını bozar | Hedefe eklenmedi |
| Yatış | Ayrı bir çıktı olarak tutuldu (yatak planlaması, plan uyumu); öncelik puanında %30 ağırlık | İkincil çıktı |

Kritik ilaç listesi (`triage/outcomes.py`): norepinefrin, epinefrin, fenilefrin (IV), vazopressin, dopamin, dobutamin;
süksinilkolin, roküronyum, veküronyum, etomidat; adenozin, IV atropin, IV amiodaron, alteplaz, %50 dekstroz, IV nalokson,
sodyum bikarbonat, mannitol, %3 NaCl. Propofol (prosedürel sedasyonda da kullanılır) ve buprenorfin-nalokson dahil edilmedi.
Kritik sonuç oranı %3,0; bunların %87'si yatırıldı.

## Veri ve özellikler

- **Veri:** MIMIC-IV-ED v2.2, 413.222 başvuru (görülmeden ayrılan ve kaçanlar sonucu bilinmediği için çıkarıldı).
- **Bölme:** hasta bazlı; eğitim %65 (269.489), kalibrasyon %10 (41.485), test %25 (102.248). Test yalnızca bir kez açıldı.
- **Özellikler (187):** triaj vitalleri ve türetilmiş göstergeler (şok indeksi, nabız basıncı, OAB, SpO₂<92, eksik vital sayısı),
  ağrı ve "değerlendirilemedi" bayrağı, cinsiyet, geliş şekli, geliş saati, son 12 ay/30 gün başvuru-yatış-kritik olay,
  **triaj öncesi ilaç geçmişi** ve **150 maddelik yapılandırılmış şikâyet listesi** (CEDIS benzeri, Türkçe).
- **Sızıntı önlemi:** aynı başvurunun ilaç listesi (medrecon) kullanılmadı; yerine son 365 gündeki önceki başvurularda kayıtlı
  ilaçlar kullanıldı (canlıda e-Reçete geçmişinin karşılığı). Etiketi karıştırılmış veride AUROC 0,503.
- **Şikâyet:** serbest İngilizce metin yerine yapılandırılmış liste. Sınamada 150 serbest terimle neredeyse aynı sonucu verdi
  (yatış 0,8445'e karşı 0,8451), bu yüzden Türkiye'ye taşınabilir liste seçildi. Arayüzde aranabilir açılır listedir.
- **Yaş yok:** MIMIC-IV-ED'de yaş bulunmuyor. Arayüzde gösterilir ama bu sürüm modele girmez. `hosp` modülü ilk iş.

## Model ve sonuçlar (test seti, modelin görmediği hastalar)

LightGBM, klinik monotonluk kısıtıyla (SpO₂ düştükçe ve geçmiş yatış arttıkça risk azalmaz; iç doğrulamada maliyeti 0,0002),
izotonik kalibrasyon. Ayrıntılı ölçütler: [`model_card_triage_v1.json`](model_card_triage_v1.json).

| | Kritik müdahale | Yatış |
|---|---|---|
| **Model (ESI'siz, ana)** | **0,869** (%95 GA 0,862–0,875) | **0,846** (0,843–0,848) |
| Yalnızca ESI | 0,767 | 0,709 |
| Lojistik regresyon (ESI'siz) | 0,857 | 0,828 |
| LightGBM + ESI (karşılaştırma) | 0,877 | 0,855 |
| Kalibrasyon eğimi / B/G oranı | 0,98 / 1,03 | 0,99 / 1,01 |
| Yalnız ESI 3 içinde AUROC | 0,775 | 0,796 |

**Sarı alan (ESI 3) içinde öncelik düzeyleri (test):**

| Düzey | Hastaların payı | Kritik müdahale | Yatış |
|---|---|---|---|
| P1 gizli yüksek risk | %7,8 | %3,78 | %79 |
| P2 | %17,1 | %1,79 | %61 |
| P3 | %34,9 | %0,71 | %39 |
| P4 | %40,2 | %0,22 | %18 |
| *Karşılaştırma: ESI 2* | | *%3,63* | *%70* |

P1 uyarısı ESI 3'ün %7,8'ine çıkıyor (plan bütçesi ≤ %10) ve bu hastalar ESI 2 düzeyinde kritik müdahale ve yatış gösteriyor.

**50 kişilik sarı alan simülasyonu (3.000 rastgele kuyruk, test hastaları):** kritik hastanın medyan sırası model ile **8.**,
geliş sırasında 27.; kritik hastaların ilk 5'te olma oranı **%40**'a karşı %9; ilk 10 hastada yatış oranı %68'e karşı %37.

**Karar eğrisi (yatış):** %20–60 eşik aralığının tamamında model, "ESI 1–2'yi yatır" ve "herkesi yatır" stratejilerinden yüksek net fayda veriyor.

**Adalet:** Kadın/erkek AUROC farkı ≤ 0,011. Irk modele girmez; ırk grupları arasında kritik sonuçta en düşük 0,833 (Hispanik),
yatışta 0,834. Planın ≤ 0,03 hedefi bazı karşılaştırmalarda aşılıyor (ör. kritik: Hispanik 0,833, Asyalı 0,903); dış doğrulamada izlenmeli.

**Bilinen zayıflıklar:** Model ESI'yi bilmediği için ESI 3 içinde kritik riski bir miktar fazla tahmin ediyor (B/G 1,5); sıralama
etkilenmez ama yüzde değerleri sarı alanda temkinle okunmalı. Tek merkez, ABD, 2011–2019. Türkiye'de dış doğrulama ve yeniden kalibrasyon yapılmadı.

## Arayüz

- **Bekleme kuyruğu (merkez):** sıra, düzey, öncelik puanı, kritik risk, yatış, canlı bekleme sayacı ve hedef süre çubuğu,
  gizli risk / eksik veri / gerekçeli geçildi bayrakları. Alan sekmeleri (kırmızı/sarı/yeşil), arama, KPI şeridi, "sıradaki önerilen hasta".
- **Hasta ayrıntısı:** risk kutuları ("benzer 10 hastadan 7'si yatırıldı" biçimi), sarı alan ve ESI 2 ortalamasıyla kıyas,
  riski artıran / azaltan nedenler, vitaller (anormal olanlar vurgulu), HBYS geçmişi, eylemler.
- **Yeni triaj kaydı:** aranabilir şikâyet listesi, vitaller, HBYS/e-Reçete'den gelen alanlar; **yazarken canlı skor önizlemesi**.
- **Gizli yüksek risk uyarısı:** "Alanı yükselt" veya "Geç (gerekçe seç)". Her tepki denetim kaydına yazılır.
- **Model kartı ve denetim kaydı** ekranları.
- Tasarım ilkeleri plandaki gibi: risk için triaj renkleri (kırmızı/sarı/yeşil) kullanılmaz, mor tonlu ayrı bir görsel dil var;
  düşük risk sakin gri; renk tek başına anlam taşımaz (her düzeyde kod ve yazı var).

| Triaj formu | Gizli risk uyarısı | Model kartı |
|---|---|---|
| ![](img/triage_formu.png) | ![](img/gizli_risk_uyarisi.png) | ![](img/model_karti.png) |

## Çalıştırma

```bash
pip install -r requirements.txt
# 1) Veri seti (yerelde, PhysioNet DUA kapsamında)
python -m triage.build_dataset --ed /yol/mimic-iv-ed-2.2/ed --out data/triage_dataset.parquet
# 2) Eğitim + doğrulama (~15 dk, 4 çekirdek)
python -m triage.train --data data/triage_dataset.parquet --out models/triage_v1
# 3) Arayüz
TRIAGE_MODEL=models/triage_v1 uvicorn app.server:app --port 8000   # http://localhost:8000
# Testler (gerçek veri gerekmez)
python -m pytest -q tests
```

Eğitilmiş model paketi MIMIC'ten türetildiği için depoya konmadı; proje klasöründe `urun/model_triage_v1/` altında duruyor.

## Plan ile uyum ve sonraki adımlar

Plandaki kararlar uygulandı: ESI'siz ana model, gizli yüksek risk tanımı ve ≤ %10 bütçe, SHAP gerekçeleri, monoton kısıtlı
gradient boosting, lojistik taban karşılaştırması, kalibrasyon, bootstrap GA, karar eğrisi, alt grup raporu, sızıntı testleri,
kapsam dışı hastalar (18 yaş altı, gebe, travma ekibi) için skor gösterilmemesi, güvenli arıza (skor hesaplanamazsa kayıt yine yapılır),
denetim kaydı. Yeni: kritik müdahale çıktısı, öncelik puanı/düzeyleri ve canlı bekleme kuyruğu.

Sonraki adımlar: (1) MIMIC-IV `hosp`/`icu` ile yaş, YBÜ ve 24 saatlik ölüm eklemek ve kritik sonucu genişletmek;
(2) `anchor_year_group` ile zaman bazlı doğrulama; (3) MC-MED dış doğrulaması; (4) triaj hemşireleriyle kullanılabilirlik testi
ve hedef sürelerin klinisyenlerle kesinleştirilmesi; (5) Türkiye pilot verisiyle yeniden kalibrasyon.
