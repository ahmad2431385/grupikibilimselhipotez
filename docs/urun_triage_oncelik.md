# Triaj Öncelik Asistanı (araştırma prototipi, v1.3)

> **Klinik kullanım için onaylı değildir.** Klinik karar destek amaçlı bir araştırma prototipidir. Demo yalnızca
> sentetik (uydurma) hastalarla çalışır. Son karar klinisyene aittir; düşük skor hiçbir hastanın aciliyetini düşürmek için kullanılmaz.

![Bekleme kuyruğu](../web/public/assets/img/kuyruk.webp)

> **ESI ve sarı alan:** Model, ABD'nin beş basamaklı triaj ölçeği ESI ile (1 en acil) triaj edilmiş hastaların verisiyle kuruldu ve sınandı.
> Bu belgede "sarı alan" dediğimiz yerde ölçülen grup ESI 3'tür; ESI 2 ise bir üst aciliyet basamağıdır (kırmızı alana yakın risk).
> Eşleştirme yaklaşıktır, bire bir değildir; Türkiye verisiyle doğrulanmadı ([bilimsel iz](bilimsel_iz.md), Sınırlılıklar).

## Ne yapar?

Sarı (veya yeşil) alanda bekleyen her hasta için triaj anındaki bilgilerden iki olasılık hesaplar ve kuyruğu canlı olarak sıralar:

| Çıktı | Anlamı |
|---|---|
| **Kritik sonuç riski** | Gelişten sonraki 12 saat içinde yoğun bakım yatışı, acil kalışı sırasında vazopresör/inotrop, entübasyon ilacı, resüsitasyon ilacı gerekmesi, ya da 24 saat içinde ölüm |
| **Yatış olasılığı** | Servis/YBÜ yatışı veya başka hastaneye sevk |
| **Öncelik puanı (0–100)** | Sarı alan referans popülasyonunda kritik riskin (ağırlık 0,7) ve yatış riskinin (0,3) yüzdelik sırası |
| **Öncelik düzeyi** | P1 Hemen (10 dk) · P2 Çok öncelikli (30 dk) · P3 Öncelikli (60 dk) · P4 Standart (120 dk) |
| **Gizli yüksek risk (P1)** | Hasta, ESI 2 hastaları kadar riskli görünüyor (kritik risk ≥ %22 veya yatış ≥ %84). Ekranda ayrı bir "Uyarılar" alanında gösterilir; hemşire alanı yükseltir ya da gerekçe seçerek geçer |
| **Gerekçeler** | İki modelin SHAP katkılarından en etkili 3 neden, klinik dille |

Kuyruk sırası: etkin düzey → öncelik puanı → bekleme süresi. Hedef süresini aşan P3/P4 hasta bir düzey yükselir (yaşlanma);
böylece düşük skorlu hasta süresiz bekletilmez. Model ESI'yi veya renk kodunu **kullanmaz** (Türkiye'de ESI yok).

## Kritik sonuç tanımı: neden bu seçildi?

Aciliyet için yalnızca yatışı hedef almak yetersiz: yatış, yatak durumu ve hekim alışkanlığından etkilenir ve "bu hasta ne kadar
çabuk görülmeli?" sorusunu doğrudan yanıtlamaz.
Şu adaylar değerlendirildi:

| Aday | Değerlendirme | Karar |
|---|---|---|
| **12 saat içinde YBÜ yatışı** (`icu/icustays`, aynı `hadm_id`) | Plandaki ikincil sonucun karşılığı. Acil başvurularının %6'sı; ESI ile güçlü gradyan. Acilden YBÜ'ye geçişin medyanı 5,6 saat | **Seçildi (v1.1)** |
| **Pyxis'te kritik ilaç + acilde ölüm** | Nesnel tedavi kaydı, triaj kararından bağımsız. ESI ile güçlü gradyan: ESI 1 %16, ESI 2 %3,7, ESI 3 %1,0, ESI 4 %0,1. İlk kritik ilacın medyan zamanı gelişten 1,5 saat sonra (%87'si ilk 6 saatte), yani zamana duyarlı | **Seçildi** |
| **24 saat içinde ölüm** (`hosp/admissions.deathtime`, v1.3) | En ağır sonuç. Başvuruların %0,14'ü; çoğu zaten YBÜ/ilaç bileşeniyle yakalanıyordu, yalnızca 67 başvuru yeni eklendi | **Seçildi (v1.3)** |
| ESI 1 | Hemşirenin triaj kararıdır; hedefe eklemek, modelin hemşireyi taklit etmesine yol açar (döngüsellik) ve ESI'siz modelin amacını bozar | Hedefe eklenmedi |
| Yatış | Ayrı bir çıktı olarak tutuldu (yatak planlaması, plan uyumu); öncelik puanında %30 ağırlık | İkincil çıktı |

Kritik ilaç listesi (`triage/outcomes.py`): norepinefrin, epinefrin, fenilefrin (IV), vazopressin, dopamin, dobutamin;
süksinilkolin, roküronyum, veküronyum, etomidat; adenozin, IV atropin, IV amiodaron, alteplaz, %50 dekstroz, IV nalokson,
sodyum bikarbonat, mannitol, %3 NaCl. Propofol (prosedürel sedasyonda da kullanılır) ve buprenorfin-nalokson dahil edilmedi.
Bileşenler birlikte: kritik sonuç oranı %7,5 (yalnız ilaç/acilde ölüm %3,0, yalnız YBÜ %6,0, 24 sa ölüm %0,14). ESI'ye göre oran: ESI 1 %39, ESI 2 %10,5,
ESI 3 %1,8, ESI 4 %0,1. Kritik AUROC sürümlere göre: v1 0,869 → v1.1 (YBÜ) 0,894 → v1.2 (önceki tanılar) 0,897 → v1.3 (yaş, tüm yatışlar) 0,899.

## Veri ve özellikler

- **Veri:** MIMIC-IV-ED v2.2, 413.222 başvuru (görülmeden ayrılan ve kaçanlar sonucu bilinmediği için çıkarıldı).
- **Bölme:** hasta bazlı; eğitim %65 (269.489), kalibrasyon %10 (41.485), test %25 (102.248).
  Ayar seçimi ve erken durdurma eğitim içindeki ayrı bir doğrulama parçasıyla yapıldı. Test seti dört sürümün (v1, v1.1, v1.2, v1.3)
  her birinde ölçüldü; yani "yalnız bir kez" açılmadı. Bunun anlamı ve diğer plan sapmaları: [`bilimsel_iz.md`](bilimsel_iz.md).
- **Özellikler (208):** **yaş** (v1.3), triaj vitalleri ve türetilmiş göstergeler (şok indeksi, nabız basıncı, OAB, SpO₂<92, eksik vital sayısı),
  ağrı ve "değerlendirilemedi" bayrağı, cinsiyet, geliş şekli, geliş saati, son 12 ay/30 gün başvuru-yatış-kritik olay,
  **triaj öncesi ilaç geçmişi**, **önceki tanılardan 18 kronik hastalık grubu** (v1.2) ve **150 maddelik yapılandırılmış şikâyet listesi** (CEDIS benzeri, Türkçe).
- **Sızıntı önlemi:** aynı başvurunun ilaç listesi (medrecon) kullanılmadı; yerine son 365 gündeki önceki başvurularda kayıtlı
  ilaçlar kullanıldı (canlıda e-Reçete geçmişinin karşılığı). Etiketi karıştırılmış veride eğitilen model test setinde AUROC 0,51 veriyor (anlamlı sinyal yok).
- **Kesin zamanlama (v1.3):** her geçmiş bilgi, triaj anında gerçekten bitmiş olaylardan hesaplanır. Önceki yatış = taburculuk saati
  bu başvurudan önce olan yatışlar (`admissions.dischtime`, acil dışı yatışlar dahil); önceki kritik olay = çıkışı ve 24 saatlik
  penceresi kapanmış başvurular; önceki tanı ve ilaç listesi = çıkışı bu başvurudan önce olan başvurular. Aynı anda açık iki başvuru
  birbirinden bilgi alamaz. Bu kurallar `tests/test_triage.py` içinde uydurma bir mini veri setiyle uçtan uca sınanıyor.
- **Şikâyet:** serbest İngilizce metin yerine yapılandırılmış liste. Sınamada 150 serbest terimle neredeyse aynı sonucu verdi
  (yatış 0,8445'e karşı 0,8451), bu yüzden Türkiye'ye taşınabilir liste seçildi. Arayüzde aranabilir açılır listedir.
- **Önceki tanılar (v1.2):** Önceki acil başvurularının tanıları ve `hosp/diagnoses_icd` içindeki önceki yatış tanıları
  ICD-9/10'dan 18 gruba eşlendi (kalp yetmezliği, KOAH, kronik böbrek, kanser, demans vb.; `triage/comorbidity.py`).
  Yatış tanıları taburculukta girildiği için yatışın taburculuk saatinden sonra bilinir sayılır (v1.3'te `admissions` ile tüm yatışlar
  zamanlanabildi; v1.2'de %53'ü dışarıda kalıyordu). Başvuruların %61'inde en az bir önceki tanı kaydı var.
- **Yaş (v1.3):** `patients.anchor_age + (başvuru yılı − anchor_year)`. MIMIC 89 yaş üstünü maskelediği için 90 ve üstü tek grup (90+).
  Medyan 54, aralık 18–90; 76 başvuruda yaş yok (model eksik değeri kendisi ele alır). Yaş grupları arasında kritik sonuç oranı
  %3,3 (18–44) → %13,7 (80+), yatış %30 → %74: beklenen klinik gradyan.

## Model ve sonuçlar (test seti, modelin görmediği hastalar)

LightGBM, klinik monotonluk kısıtıyla (SpO₂ düştükçe ve geçmiş yatış arttıkça risk azalmaz; iç doğrulamada maliyeti ≈0),
izotonik kalibrasyon. Ayrıntılı ölçütler: [`model_card_triage_v1.json`](model_card_triage_v1.json).

| | Kritik sonuç | Yatış |
|---|---|---|
| **Model (ESI'siz, ana)** | **0,899** (%95 GA 0,896–0,903) | **0,862** (0,860–0,864) |
| Yalnızca ESI (ESI kaydı olan başvurularda) | 0,797 | 0,709 |
| Model − ESI farkı, aynı başvurularda (eşleştirilmiş bootstrap, %95 GA) | +0,095 (0,090–0,100) | +0,153 (0,150–0,156) |
| Lojistik regresyon (ESI'siz) | 0,889 | 0,847 |
| LightGBM + ESI (karşılaştırma) | 0,907 | 0,868 |
| Kalibrasyon eğimi / B/G oranı | 0,99 / 0,99 | 1,00 / 1,00 |
| Yalnız ESI 3 içinde AUROC | 0,813 | 0,819 |
| **Zaman bazlı doğrulama** (≤2016 eğitim, ≥2018 test) | **0,893** (ESI 0,800), eğim 0,93 | **0,862** (ESI 0,715), eğim 0,96 |

Tablonun okunuşu: ESI kaydı olmayan başvurular (yaklaşık %1,6) ESI satırlarına giremez. Bu yüzden 0,899 ile 0,797 arasındaki düz fark (0,103)
değil, aynı başvurularda hesaplanan +0,095 doğru karşılaştırmadır; o başvurularda modelin kritik sonuç AUROC değeri yaklaşık 0,89'dur.
Güven aralıkları başvuru düzeyinde yeniden örneklemeyle hesaplandı (1.000 yineleme; fark için 500); aynı hastanın tekrar başvuruları
hesaba katılsa aralıklar biraz genişler. Lojistik regresyona göre kazanç küçüktür (kritik 0,010, yatış 0,015).

Figürler (toplu sayılardan `python scripts/figurler.py` ile yeniden üretilir):

| Figür A: alt gruplarda ayırt etme | Figür B: kalibrasyon |
|---|---|
| ![Figür A](figurler/figur_a_orman.png) | ![Figür B](figurler/figur_b_kalibrasyon.png) |

**Sarı alan (ESI 3) içinde öncelik düzeyleri (test):**

| Düzey | Hastaların payı | Kritik sonuç | Yatış |
|---|---|---|---|
| P1 gizli yüksek risk | %6,8 | %8,0 | %87 |
| P2 | %17,1 | %4,4 | %64 |
| P3 | %36,6 | %1,1 | %39 |
| P4 | %39,4 | %0,3 | %16 |
| *Karşılaştırma: ESI 2* | | *%10,6* | *%70* |

P1 uyarısı ESI 3'ün %6,8'ine çıkıyor (plan bütçesi ≤ %10). Bu hastalarda yatış ESI 2'nin üstünde (%87), kritik sonuç ESI 3
ortalamasının 4 katı (%8,0) ama ESI 2'nin (%10,6) biraz altında. Düzeyler arasında kritik sonuç ve yatış oranı düzenli azalıyor.

**Kaçırılanlar:** ESI 3'teki 969 kritik olayın yaklaşık %30'u P1'de, %72'si P1 ve P2'de (hastaların %24'ü) toplanıyor. Yaklaşık %7'si
(64 olay kadar) en düşük öncelik olan P4'e düşüyor. Düşük puan güvence değildir; bekleme süresi aşıldıkça önceliğin yükselmesi bu yüzden var.

**50 kişilik sarı alan simülasyonu (3.000 rastgele kuyruk, test hastaları):** kritik hastanın medyan sırası model ile **7.**,
rastgele sırada 25. (geliş sırasının riskten bağımsız olduğu varsayımıyla); kritik hastaların ilk 5'te olma oranı **%45**'e karşı %10; ilk 10 hastada yatış oranı %72'ye karşı %37.
Simülasyon 50 hastanın aynı anda beklediğini varsayar; gerçek akıştaki geliş zamanlarını ve hemşirenin yeniden değerlendirmesini içermez.

**Karar eğrisi (yatış):** %20–60 eşik aralığının tamamında model, "ESI 1–2'yi yatır" ve "herkesi yatır" stratejilerinden yüksek net fayda veriyor.

**Model neye dayanıyor? (blok permütasyon testi)** Bir bilgi grubu hastalar arasında karıştırılıp AUROC düşüşü ölçüldü (5 tekrar,
60.000 test hastası). Kritik sonuç: vitaller −0,064, şikâyet −0,061, cinsiyet/geliş/saat −0,020, kronik hastalık −0,010, yaş −0,009,
önceki başvuru/yatış −0,006, ağrı −0,005, ilaç geçmişi ≈0. Yatış: şikâyet −0,114, yaş −0,040, vitaller −0,028. Model klinik olarak
beklenen bilgilere dayanıyor; ilaç geçmişi diğer geçmiş bilgilerin üstüne katkı vermiyor (ileride sadeleştirme adayı).

**Adalet ve alt gruplar:** Kadın/erkek AUROC farkı ≤ 0,011. Irk modele girmez; ırk grupları arasında kritik sonuçta en düşük 0,877 (Hispanik),
yatışta 0,851. Planın ≤ 0,03 hedefi kritik sonuçta **birkaç karşılaştırmada aşılıyor**: yaş (18–44: 0,909, 80+: 0,851; fark 0,058),
ilaç geçmişi kaydı (yok 0,913, var 0,870; 0,043), son bir yılda başvuru (yok 0,913, var 0,876; 0,036), geliş şekli (0,035) ve
köken (Hispanik 0,877, Asyalı 0,911; 0,034. "Diğer ya da bilinmiyor" grubu 0,944 ile en yüksek). Tam tablo: [`bilimsel_iz.md`](bilimsel_iz.md), Figür A.
Yaşlılarda ve daha önce başvurusu olanlarda ayırt etme daha zor; kalibrasyon ise tüm yaş gruplarında iyi (B/G 0,98–1,01). Dış doğrulamada izlenmeli.

**Sarı alan kalibrasyonu (v1.3):** Model ESI'yi bilmediği için ESI 3 içinde kritik riski fazla tahmin ediyordu (B/G 1,56). Sarı alan
hastalarında ekranda gösterilen yüzdeler artık kalibrasyon setinin ESI 3 hastalarıyla kurulmuş 2 parametreli lojistik düzeltmeden
geçiyor: test setinde B/G 1,56 → 1,04, eğim 0,85 → 1,05. Düzeltme monoton olduğu için sıralama, öncelik puanı ve düzeyler değişmez
(testle doğrulandı); yalnızca gösterilen yüzdeler düzelir.

**Bilinen zayıflıklar:** Tek merkez, ABD, 2011–2019. Test seti dört sürümde de ölçüldü; plan depoya sonuçlardan sonra girdi; ham veriden
bağımsız ikinci bir yeniden hesaplama yapılmadı (ayrıntı: [`bilimsel_iz.md`](bilimsel_iz.md)). Gerçek yıl, `anchor_year_group`'tan ±1 yıl belirsizlikle tahmin edildi.
Türkiye'de dış doğrulama ve yeniden kalibrasyon yapılmadı. MIMIC'te tarihler hasta başına kaydırıldığı için acil doluluğu kullanılamadı.

## Arayüz

- **Bekleme kuyruğu (merkez):** sıra, düzey, öncelik puanı, kritik risk, yatış, canlı bekleme sayacı ve hedef süre çubuğu,
  gizli risk / eksik veri / gerekçeli geçildi bayrakları. Alan sekmeleri (kırmızı/sarı/yeşil), arama, KPI şeridi, "sıradaki önerilen hasta".
- **Hasta ayrıntısı:** risk kutuları ("benzer 10 hastadan 7'si yatırıldı" biçimi), sarı alan ve ESI 2 ortalamasıyla kıyas,
  riski artıran / azaltan nedenler, vitaller (anormal olanlar vurgulu), HBYS geçmişi, eylemler.
- **Yeni triaj kaydı:** aranabilir şikâyet listesi, vitaller, HBYS/e-Reçete'den gelen alanlar; **yazarken canlı skor önizlemesi**.
- **Gizli yüksek risk uyarısı:** ayrı "Uyarılar" alanında listelenir (akışı kesen pencere yok); "Alanı yükselt" veya "Geç (gerekçe seç)". Her tepki denetim kaydına yazılır.
- **Model kartı ve denetim kaydı** ekranları.
- Demo kuyruğu elle yazılmış klinik senaryolardan üretilir ve gerçek bir sarı alandan daha ağır hastalar içerir; bu yüzden ekranda P1 oranı (~%13) gerçek veride beklenenden (%7) yüksek görünür.
- Tasarım: öncelik düzeyleri renklidir (P1 kırmızı, P2 turuncu, P3 sarı, P4 gri); renk tek başına anlam taşımaz (her düzeyde kod ve yazı var).
  Bu, plandaki "risk için triaj renklerini kullanma" ilkesinden bilinçli bir sapmadır; alan renkleriyle (kırmızı/sarı/yeşil alan) karışma riski
  hemşirelerle henüz denenmedi. Aşağıdaki ekran görüntüleri güncel tasarımdandır.

| Triaj formu | Uyarılar alanı | Hasta ayrıntısı |
|---|---|---|
| ![Triaj formu](../web/public/assets/img/triaj_formu.webp) | ![Uyarılar](../web/public/assets/img/uyarilar.webp) | ![Hasta ayrıntısı](../web/public/assets/img/hasta_detayi.webp) |

Model kartı ekranı, bu belgedeki sonuç tablosunu uygulamanın içinde gösterir:

![Model kartı](../web/public/assets/img/model_karti.webp)

## Çalıştırma

```bash
pip install -r requirements.txt
# 1) Veri seti (yerelde, PhysioNet DUA kapsamında)
python -m triage.build_dataset --ed /yol/mimic-iv-ed-2.2/ed --icu /yol/mimiciv/3.1/icu/icustays.csv.gz \
    --dx /yol/mimiciv/3.1/hosp/diagnoses_icd.csv.gz --patients /yol/mimiciv/3.1/hosp/patients.csv.gz \
    --admissions /yol/mimiciv/3.1/hosp/admissions.csv.gz --out data/triage_dataset.parquet
# 2) Eğitim + doğrulama (~18 dk, 4 çekirdek)
python -m triage.train --data data/triage_dataset.parquet --out models/triage_v1 --version triage_v1_3
# 3) Arayüz
TRIAGE_MODEL=models/triage_v1 uvicorn app.server:app --port 8000   # http://localhost:8000
# Testler (gerçek veri gerekmez)
python -m pytest -q tests
```

Eğitilmiş model paketi MIMIC'ten türetildiği için depoya konmadı; proje klasöründe `urun/model_triage_v1_3/` altında duruyor (önceki sürümler `model_triage_v1/`, `model_triage_v1_1/`, `model_triage_v1_2/`).

## Plan ile uyum ve sonraki adımlar

Plandaki kararlar uygulandı: ESI'siz ana model, gizli yüksek risk tanımı ve ≤ %10 bütçe, SHAP gerekçeleri, monoton kısıtlı
gradient boosting, lojistik taban karşılaştırması, kalibrasyon, bootstrap GA, karar eğrisi, alt grup raporu, sızıntı testleri,
kapsam dışı hastalar (18 yaş altı, gebe, travma ekibi) için skor gösterilmemesi, güvenli arıza (skor hesaplanamazsa kayıt yine yapılır),
denetim kaydı. Yeni: kritik sonuç çıktısı, öncelik puanı/düzeyleri ve canlı bekleme kuyruğu.

v1.3'te tamamlananlar: yaş, 24 saatlik ölüm, tüm yatışların zamanı (`hosp/patients`, `hosp/admissions`), zaman bazlı doğrulama,
blok permütasyon testi, eşleştirilmiş bootstrap ile ESI karşılaştırması, sarı alan kalibrasyonu.

Sonraki adımlar: (1) MC-MED dış doğrulaması; (2) triaj hemşireleriyle kullanılabilirlik testi ve hedef sürelerin klinisyenlerle
kesinleştirilmesi; (3) Türkiye pilot verisiyle yeniden kalibrasyon; (4) ilaç geçmişinin modelden çıkarılmasının sınanması (katkısı ≈0).
