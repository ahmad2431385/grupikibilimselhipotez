---
baslik: MIMIC-IV-ED v2.2 veri taraması ve kategorilendirme
tarih: 2026-12-12
not: Yalnızca toplu (özet) istatistik içerir; ham hasta satırı yoktur.
---

# MIMIC-IV-ED v2.2: Veri taraması ve kategorilendirme

**Kaynak:** `mimic-iv-ed-2.2.zip` (tam sürüm, demo değil). Boston'daki Beth Israel Deaconess Medical Center acil servisi, tarihleri anonimleştirmek için 2110–2212 aralığına kaydırılmış.
**Kapsam:** 425.087 acil servis başvurusu (stay), 205.504 hasta.
**Betikler:** `scripts/pilot_ed/01_sema_eksik.py`, `scripts/pilot_ed/02_dagilimlar.py`

## 1. Tablolar ve bağlantılar

| Tablo | Satır | Birim | İçerik | Önemli eksiklik |
|---|---|---|---|---|
| edstays | 425.087 | 1 satır / başvuru | giriş-çıkış zamanı, cinsiyet, ırk, geliş şekli, sonuç (disposition), hadm_id | hadm_id %52 boş (yatmayanlar) |
| triage | 425.087 | 1 satır / başvuru | ilk vitaller, ağrı, ESI aciliyet (1–5), başvuru şikâyeti (serbest metin) | vitaller %4–6, aciliyet %1,6 |
| vitalsign | 1.564.610 | zaman serisi | tekrarlı vitaller, ritim, ağrı (başvuru başına medyan 3 ölçüm) | ateş %36, ritim %96, ağrı %28 |
| diagnosis | 899.050 | 1–9 tanı / başvuru | ICD-9 (%49) ve ICD-10 (%51) kodları | yok |
| medrecon | 2.987.342 | ilaç / başvuru | evde kullanılan ilaçlar, ETC ilaç sınıfı | ETC %0,4 |
| pyxis | 1.586.053 | ilaç / başvuru | acilde verilen ilaçlar (otomatik dolap kaydı) | gsn %2 |

Ortak anahtarlar: `subject_id` (hasta), `stay_id` (başvuru). `hadm_id` ana MIMIC-IV hastane modülüne (yatış, lab, mortalite) bağlanır.

**Eksik değişken uyarısı:** Bu modülde **yaş yok**. Yaş, ölüm tarihi ve lab sonuçları için MIMIC-IV `hosp` modülü (`patients`, `admissions`, `labevents`) gerekir. Aynı PhysioNet erişimiyle indirilebilir.

## 2. Veri kalitesi bulguları

- **Fizyolojik olarak imkânsız değerler var:** ateşte 986 (virgül hatası), nabızda 1228, SKB'de 151.103, SpO₂'de 9322 gibi değerler. Triage'da ateş <90°F veya >110°F olan 622, DKB >250 olan 435 kayıt. Analizden önce aralık filtresi şart.
- **Ateş birimi °F.** Medyan 98,0°F.
- **Ağrı alanı metin:** %91'i 0–10 sayı, kalanı "unable", "UTA", "critical", "6-7" gibi. Temizlik kuralı gerekir.
- **Kalış süresi:** 6 başvuruda çıkış girişten önce, 1.249 başvuru 48 saatten uzun.
- **Yatış tanımı tutarsız:** disposition = ADMITTED %37,2, ama hadm_id dolu oranı %47,8. Fark büyük olasılıkla gözlem/transfer kayıtlarından geliyor. Sonuç değişkeni seçilirken hangisinin kullanılacağına karar verilmeli.
- **ICD sürüm karışımı:** tanıların yarısı ICD-9, yarısı ICD-10. Karşılaştırma için ortak gruplama (aşağıdaki bölüm ya da CCSR eşlemesi) gerekir.
- **Başvuru şikâyeti serbest metin:** 60.406 farklı değer, kısaltmalı ("ABD PAIN", "SI", "ETOH", "S/P FALL"). NLP/sözlük tabanlı normalleştirme gerekir.

## 3. Temel dağılımlar

**Demografi:** %54,1 kadın. Irk (gruplanmış): Beyaz %57,9, Siyah %21,9, Hispanik %8,1, Diğer %5,9, Asyalı %4,4, Bilinmiyor %1,9.

**Geliş şekli:** Yürüyerek %59,2, ambulans %36,6, bilinmiyor %3,6, helikopter %0,2.

**Sonuç (disposition):** Eve %56,8, yatış %37,2, transfer %1,7, görülmeden ayrılma %1,5, kaçma %1,3, tıbbi öneriye karşı ayrılma %0,4, exitus %0,09.

**Kalış süresi (saat):** medyan 5,5 (ÇAA 3,5–8,3), %95'lik dilim 19,9. Transferlerde medyan 15,4 saat.

**Tekrar başvuru:** Hasta başına ortalama 2,1 başvuru (en fazla 321). Hastaların %7,9'u 5+ kez gelmiş. Eve taburcu edilenlerin %4,8'i 72 saat içinde, %14,2'si 30 gün içinde geri dönmüş.

**Zaman:** Başvurular saat 11'de zirve, 05'te dip. Haftanın günlerine eşit dağılmış (tarih kaydırması gün etkisini bozmuş olabilir, dikkat).

**Triage aciliyeti (ESI):** 1: %5,7, 2: %33,3, 3: %53,8, 4: %6,8, 5: %0,3.

| ESI | Yatış oranı | Medyan kalış (sa) |
|---|---|---|
| 1 | %78,9 | 4,9 |
| 2 | %69,1 | 6,4 |
| 3 | %36,0 | 5,5 |
| 4 | %4,7 | 2,7 |
| 5 | %3,5 | 1,8 |

**En sık başvuru şikâyetleri:** karın ağrısı, göğüs ağrısı, transfer, düşme sonrası, nefes darlığı, baş ağrısı, ateş, alkol (ETOH), sırt ağrısı, baş dönmesi, halsizlik, bulantı-kusma, intihar düşüncesi (SI).

**Birincil tanı kategorileri (ICD bölümü):**

| Kategori | Pay | Yatış oranı |
|---|---|---|
| Semptom/bulgular (R / 780–799) | %33,9 | %47,7 |
| Yaralanma/zehirlenme | %15,5 | %32,7 |
| Kas-iskelet | %8,3 | %24,8 |
| Sindirim | %6,6 | %69,8 |
| Dolaşım | %6,0 | %81,3 |
| Mental/davranışsal | %5,8 | %64,1 |
| Solunum | %5,3 | %55,0 |
| Genitoüriner | %4,7 | %48,7 |
| Endokrin/metabolik | %2,2 | %67,8 |

En sık birincil tanılar: göğüs ağrısı, baş ağrısı, senkop, karın ağrısı, ateş, bilinç değişikliği, alkol intoksikasyonu, majör depresyon, pnömoni, idrar yolu enfeksiyonu, akut böbrek hasarı.

**Evde kullanılan ilaçlar (medrecon):** başvuru başına medyan 7 ilaç. %64'ü 5+ ilaç (polifarmasi), %36'sı 10+ ilaç. En sık sınıflar: statin, PPI, aspirin, D vitamini, beta bloker, benzodiazepin, opioid, SSRI.

| Evde ilaç sayısı | Yatış oranı |
|---|---|
| 0 (kayıt yok) | %35,0 |
| 1–4 | %36,8 |
| 5–9 | %55,9 |
| 10+ | %66,0 |

**Acilde verilen ilaçlar (pyxis):** başvuru başına medyan 4. En sık: ondansetron, lorazepam, parasetamol, morfin, hidromorfon, vankomisin, tetanoz aşısı, ibuprofen, ketorolak.

## 4. Önerilen analiz kategorileri

1. **Triage ve aciliyet doğruluğu:** ESI, ilk vitaller, şikâyet → yatış, YBÜ, exitus.
2. **Akış ve kapasite:** kalış süresi, saat/gün yükü, görülmeden ayrılma, kaçma.
3. **Tekrar başvuru:** 72 saat / 30 gün dönüş, sık başvuranlar (5+).
4. **Eşitlik ve yanlılık:** ırk ve cinsiyete göre aciliyet, ağrı tedavisi, yatış, bekleme.
5. **Polifarmasi ve ilaç sınıfları:** evde ilaç yükü ve belirli sınıflar (benzodiazepin, opioid, antikoagülan) ile sonuçlar.
6. **Acil tedavi örüntüleri:** analjezik/opioid seçimi, antibiyotik kullanımı, tanıya göre ilaç.
7. **Hastalık kümeleri:** mental sağlık/madde kullanımı, düşme/yaralanma, kardiyopulmoner, enfeksiyon.
8. **Fizyolojik zaman serileri:** vital trendleri (ör. şok indeksi değişimi) ile kötüleşme.

## 5. Hipoteze uygun yönler (ilk öneriler)

Her biri bu veriyle doğrudan test edilebilir. Yaş ve mortalite gerektirenler `hosp` modülüyle güçlenir.

- **H1 (eşitlik, ağrı):** Aynı ağrı skoru ve tanıdaki hastalarda Siyah ve Hispanik hastalara acilde opioid analjezik verilme olasılığı Beyaz hastalara göre daha düşüktür. (triage.pain + pyxis + diagnosis)
- **H2 (eşitlik, triage):** Aynı vital bulgulara sahip hastalarda kadınlara ve beyaz olmayan hastalara daha düşük aciliyet (daha yüksek ESI) atanır. İlk bulgu: ortalama ESI kadınlarda 2,65, erkeklerde 2,59; Beyaz hastalarda 2,56, Siyah hastalarda 2,74. Karıştırıcılar (şikâyet, yaş) ayarlanmadan yorumlanamaz.
- **H3 (polifarmasi):** Evde 10+ ilaç kullanımı, ESI ve vitallerden bağımsız olarak yatış ve 72 saatlik dönüş riskini artırır. (Ham fark: %35 → %66 yatış.)
- **H4 (ilk vitaller):** Triage şok indeksi (nabız/SKB) ≥1, ESI 3 hastalarda yatışı ESI'nin kendisinden daha iyi ayırt eder ("eksik triage" tespiti).
- **H5 (dönüş):** Eve taburcu edilen, görülmeden ayrılan veya kaçan hastalarda 72 saatlik dönüş oranı yüksektir. Belirli şikâyetler (karın ağrısı, baş dönmesi, senkop) dönüşle ilişkilidir.
- **H6 (benzodiazepin + düşme):** Evde benzodiazepin kullanan hastalarda "düşme sonrası" başvuru ve yaralanma tanısı oranı daha yüksektir. Açık veriyle desteklenebilir (ör. CDC STEADI, Beers kriterleri).
- **H7 (saat etkisi):** Gece (00–06) gelen hastalarda kalış süresi ve görülmeden ayrılma oranı farklıdır. (Tarih kaydırması saatleri korur.)
- **H8 (mevsimsellik, açık veri):** ILI/ateş başvuruları ile dış kaynaklı grip sürveyansı (CDC FluView) birbirini izler. Not: yıl kaydırıldığı için yalnızca mevsim düzeyinde eşleştirme mümkün, kesin tarih eşleştirmesi mümkün değil.

### Ürünleştirme ölçütüne göre sıralama

Ölçüt: gerçekçi, bu veriyle test edilebilir, dış veride doğrulanabilir, pratikte ürüne dönüşebilir.

| Sıra | Hipotez | Olası ürün | Not |
|---|---|---|---|
| 1 | H4 + H3: ilk vitaller, şok indeksi ve ilaç yükü ESI'ye ek bilgi taşır | **Triage karar destek skoru** (yatış/kötüleşme olasılığı) | Girdiler triage anında mevcut. AUROC ile ESI'ye karşı ölçülür. Zaman bazlı ayırma ile iç doğrulama yapılır. Dış doğrulama için uyumlu başka bir acil servis verisi gerekir. |
| 2 | H5: taburcu sonrası 72 saatlik dönüş öngörülebilir | **Geri dönüş riski skoru** (taburcu öncesi uyarı) | Sonuç tanımı net. Taburcu anındaki veriyle sınırlandırılmalı. Yalnızca aynı hastaneye dönüş görülür, gerçek oran olduğundan düşük kalır. |
| 3 | H6: benzodiazepin ve düşme | Polifarmasi/düşme risk uyarısı | Test edilebilir, ama yaş olmadan ciddi karıştırıcılık var (hosp modülü gerekli). |
| 4 | H1, H2: eşitlik | Kalite denetim paneli | Bilimsel değeri yüksek, doğrudan ürünleşmesi sınırlı. |
| 5 | H7, H8 | Kapasite/sürveyans paneli | Tarih kaydırması nedeniyle zayıf. H8 yalnızca mevsim düzeyinde eşleşebilir. |

## 6. Sonraki adım önerisi

1. Temizlik katmanı: vital aralık filtresi, ağrı sayısallaştırma, ICD-9/10 → CCSR eşlemesi, şikâyet normalleştirme.
2. Mümkünse MIMIC-IV `hosp` modülünden yaş ve mortaliteyi eklemek.
3. Hipotezlerden 1–2 tanesini seçip ön kayıtlı (pre-specified) analiz planı ile çok değişkenli modelle test etmek.

**Gizlilik notu:** MIMIC verisi PhysioNet veri kullanım sözleşmesine tabidir. Ham satırlar bu belgeye ve dış servislere aktarılmadı. Yalnızca toplu sayılar raporlandı.
