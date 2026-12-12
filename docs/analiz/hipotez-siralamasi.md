---
baslik: Hipotez sıralaması (MIMIC-IV-ED + açık veriler)
tarih: 2026-12-12
not: Yalnızca toplu istatistik ve model performansı içerir; ham hasta satırı yoktur.
---

# Hipotez sıralaması: gerçekçi, test edilebilir, doğrulanabilir, ürünleştirilebilir

## Özet

İlk iki sırada iki ürün adayı var:
1. **Triage karar destek skoru (yatış riski).** Pilot testte ESI tek başına AUROC 0,70 verirken, triage anında mevcut bilgilerle 0,84–0,85'e çıkıyor.
2. **Taburcu anında 72 saatlik geri dönüş risk skoru.** AUROC 0,70. En riskli %10'luk dilimde dönüş oranı %15,7, en düşük dilimde %1,5.

Her ikisi de ulusal açık veri (NHAMCS 2022) ve başka bir merkezin verisi (MC-MED, Stanford) ile dışarıda doğrulanabilir.
Eşitlik hipotezinin (ağrı tedavisi) bilimsel sinyali güçlü, ama yaş eklenmeden yorumlanamaz. Benzodiazepin-düşme hipotezi pilotta desteklenmedi.

## 1. Yöntem

- **Veri:** MIMIC-IV-ED v2.2, 425.087 başvuru.
- **Ayırma:** Eğitim %75, test %25. Aynı hasta iki tarafa düşmeyecek şekilde hasta bazlı ayırma yapıldı.
- **Model:** Gradient boosting (HistGradientBoosting). Eşitlik ve düşme analizlerinde lojistik regresyon kullanıldı.
- **Temizlik:** Vitaller fizyolojik aralıkla filtrelendi, ağrı sayıya çevrildi. Başvuru şikâyetinden en sık 80 terim çıkarıldı. Son 365 gündeki başvuru ve yatış sayısı hesaplandı.
- **Sızıntı kontrolü:** Evde kullanılan ilaç listesi yatanlarda daha sık doldurulmuş (%83'e karşı %66). Bu yüzden modeller ilaç listesi olmadan tekrar çalıştırıldı (aşağıda "ilaçsız" sütunu).
- **Betikler:** `scripts/pilot_ed/03_pilot_testler.py`, `scripts/pilot_ed/04_sizinti_kontrolu.py`

**Önemli sınırlama:** Bu modülde yaş yok. MIMIC tarihleri her hasta için ayrı kaydırdığından, aynı anda acilde kaç hasta olduğu (kalabalık) hesaplanamaz.

## 2. Puanlama

Her ölçüt 1–5 arası puanlandı:
- **G:** gerçekçilik
- **T:** elimizdeki veriyle test edilebilirlik
- **D:** dış veriyle doğrulanabilirlik
- **Ü:** ürünleştirme potansiyeli

| Sıra | Hipotez | G | T | D | Ü | Toplam | Pilot sonuç |
|---|---|---|---|---|---|---|---|
| 1 | Triage anı yatış riski skoru ESI'den daha iyi ayırt eder | 5 | 5 | 5 | 5 | **20** | AUROC 0,70 → 0,85 (ilaçsız 0,84) |
| 2 | 72 saatlik geri dönüş taburcu anında öngörülebilir | 5 | 5 | 4 | 5 | **19** | AUROC 0,70, en üst ondalık dilim %15,7 |
| 3 | ESI 3 içinde gizli yüksek riskli grup (under-triage) ayırt edilebilir | 5 | 5 | 4 | 4 | **18** | ESI 3'te AUROC 0,81. Şok indeksi ≥1 olanlarda yatış %40, diğerlerinde %27 |
| 4 | Kritik sonuç (12 saatte YBÜ/ölüm) triage anında öngörülebilir | 5 | 2* | 5 | 5 | **17** | *MIMIC-IV hosp modülü gerekli. Literatürde AUROC 0,88 |
| 5 | Irk, aynı ağrı ve tanıda opioid analjezi olasılığını etkiler | 4 | 4 | 5 | 2 | **15** | Beyaz hastalara göre OR: Siyah 0,57, Hispanik 0,63, Asyalı 0,64 (yaş ayarı yok) |
| 6 | Irk ve cinsiyet, aynı vitallerde verilen ESI düzeyini etkiler | 4 | 4 | 5 | 2 | **15** | ESI 1–2 alma OR: Siyah 0,74, Hispanik 0,77, erkek 1,21 (yaş ayarı yok) |
| 7 | Sık başvuru (yılda 4+) ilk ziyarette öngörülebilir | 4 | 4 | 3 | 3 | **14** | AUROC 0,70, ama olay oranı düşük (%1,8, AUPRC 0,05) |
| 8 | Antikoagülan kullanan düşme hastalarında yatış daha sıktır | 5 | 4 | 3 | 2 | **14** | Yatış %53'e karşı %39. Bilinen bir bulgu, yenilik düşük |
| 9 | Benzodiazepin kullanımı düşme başvurusunu artırır | 3 | 2 | 3 | 2 | **10** | Desteklenmedi (OR 0,74). Yaş olmadan karıştırıcı etki ağır |
| 10 | Mevsimsel ILI başvuruları CDC sürveyansını izler / kalabalık görülmeden ayrılmayı artırır | 2 | 1 | 2 | 3 | **8** | Tarih kaydırması nedeniyle bu veriyle test edilemez |

## 3. Öne çıkan hipotezlerin ayrıntısı

### H-A (1. sıra): Triage karar destek skoru

- **Hipotez:** Triage anında mevcut ilk vitaller, şok indeksi, geliş şekli, son bir yıldaki başvuru ve yatış sayısı ile başvuru şikâyeti, ESI'ye kıyasla yatışı anlamlı ölçüde daha iyi öngörür.
- **Pilot sonuç:** ESI tek başına 0,697. ESI ve vitaller 0,757. Bağlam eklenince 0,822, şikâyet de eklenince 0,852. İlaç listesi çıkarılınca 0,842. ESI hiç kullanılmasa bile 0,827. Literatürdeki MIMIC-IV-ED benchmark'ı da benzer: en iyi model 0,822, ESI 0,711.
- **Doğrulama planı:**
  - (a) Zamana göre ayrılmış iç doğrulama ve kalibrasyon eğrisi.
  - (b) **NHAMCS 2022** ile dış doğrulama. Bu ABD ulusal örneklemi ücretsiz indirilebiliyor ve triage düzeyi, vitaller, ağrı, yaş, sonuç ve verilen ilaçları içeriyor. Geçmiş başvuru sayısı yok, bu yüzden azaltılmış model kullanılmalı.
  - (c) **MC-MED** (Stanford, 118.385 başvuru) ile başka bir merkezde doğrulama. Erişim MIMIC gibi PhysioNet kimlik doğrulamasıyla.
  - (d) Az sayıda açık kayıt içeren Kore KTAS veri seti (Moon ve ark. 2019) ile farklı triage sisteminde dayanıklılık testi.
- **Ürün:** Elektronik sağlık kaydına gömülü triage asistanı. Hemşire ESI verirken yatış olasılığını gösterir ve ESI 3'te yüksek riskli hastaları işaretler. Erken yatak planlamasında da kullanılabilir.
- **Engeller:** Tıbbi cihaz yazılımı düzenlemesi (FDA/AB MDR). Şikâyet metni merkezden merkeze farklı yazılıyor. Kalibrasyon kayabilir. Mevcut veride yaş yok.

### H-B (2. sıra): 72 saatlik geri dönüş risk skoru

- **Hipotez:** Eve taburcu edilen hastalarda, taburcu anındaki bilgiler 72 saat içinde geri dönüşü öngörür. Dönüş riskini en çok artıran unsurlar geçmiş sık kullanım ve belirli şikâyetlerdir.
- **Pilot sonuç:** AUROC 0,697, ilaçsız 0,696. Literatürdeki benchmark 0,700. Temel dönüş oranı %4,8. Modelin en riskli %10'unda oran %15,7, yani yaklaşık 3,3 kat.
- **Doğrulama:** NHAMCS'de "son 72 saatte bu acile geldi mi" sorusu var, bu da ters yönden dış doğrulamaya izin verir. MC-MED'de sonraki ziyaret verisi bulunuyor.
- **Ürün:** Taburcu kontrol listesi uyarısı. Yüksek riskli hastalar telefonla aranır, randevuya yönlendirilir veya gözlemde tutulur. Ölçülebilir hedef olarak dönüş oranında azalma kullanılabilir.
- **Engeller:** Hasta başka hastaneye dönerse görülmez, gerçek oran olduğundan düşük kalır. AUROC orta düzeyde, bu yüzden ürün değeri yüksek riskli küçük grubu doğru hedeflemeye dayanır.

### H-C (3. sıra): ESI 3 içinde gizli yüksek risk

ESI 3, başvuruların %54'ünü oluşturuyor ve yatış oranı %27. Vitaller, geçmiş kullanım ve şikâyetle ESI 3 içinde AUROC 0,81 elde edildi. Bu, H-A ürününün en somut klinik kullanım senaryosu. Ayrı bir modül olarak ya da H-A'nın parçası olarak geliştirilebilir.

### H-D (4. sıra): Kritik sonuç

Literatürde AUROC 0,88, ESI tek başına 0,80. Ürün değeri en yüksek hipotez bu, ama YBÜ yatışı ve ölüm bilgisi için MIMIC-IV `hosp` ve `icu` modülleri gerekiyor. Bu modüller aynı PhysioNet erişimiyle indirilebilir. Eklenirse H-A ile birleşip 1. sıraya çıkar.

### H-E ve H-F: Eşitlik

Ham sinyal güçlü: ağrısı 7 ve üstü olanlarda opioid verilme oranı Beyaz hastalarda %50, Siyah hastalarda %36. Ancak yaş ve ağrının türü ayarlanmadan sonuç çıkarılamaz. Literatürde Pletcher ve ark. (JAMA 2008) bu soruyu NHAMCS ile çalışmış, bu da dış doğrulamayı kolaylaştırıyor. Ürün olarak acil servis kalite ve eşitlik denetim paneli önerilebilir. Ancak doğrudan satılabilir ürün potansiyeli sınırlı.

## 4. Açık veri kaynakları

| Kaynak | Ne sağlar | Erişim |
|---|---|---|
| MIMIC-IV hosp/icu | Yaş, ölüm, YBÜ, lab. H-A, H-D, H-E ve H-F'yi güçlendirir | PhysioNet, mevcut erişimle |
| MC-MED (Stanford, 2020–2022) | 118 bin acil başvurusu, vital ve dalga formu, ilaç, sonraki ziyaret. Dış merkez doğrulaması | PhysioNet, kimlik doğrulamalı |
| NHAMCS 2022 ED | ABD ulusal örneklemi: triage, vitaller, ağrı, yaş, ırk, 72 saatte dönüş, ilaçlar | CDC, ücretsiz. 2022 son veri yılı |
| KTAS veri seti (Moon 2019) | Kore'de farklı triage sistemi, küçük açık örneklem | Makale eki, açık |
| MIMIC-IV-ED benchmark (Xie 2022) | Karşılaştırma için referans AUROC değerleri | Açık makale ve kod |

## 5. Önerilen sonraki adım

1. MIMIC-IV `hosp` modülünü indirip yaş, YBÜ ve ölüm bilgisini eklemek.
2. H-A ve H-B için analiz planını önceden yazmak (sonuç tanımları, özellikler, kalibrasyon, alt grup adaleti).
3. NHAMCS 2022 dosyasını indirip ortak değişkenlerle dış doğrulama yapmak. Not: bu çalışma ortamının ağ ayarları ftp.cdc.gov'a izin vermiyor, dosyanın elle yüklenmesi veya izin verilmesi gerekiyor.

## Kaynaklar

- Xie F ve ark. Benchmarking ED triage prediction models with MIMIC-IV-ED. Sci Data 2022: https://pmc.ncbi.nlm.nih.gov/articles/PMC9610299
- MC-MED, PhysioNet: https://physionet.org/content/mc-med/1.0.0/
- NHAMCS dokümantasyonu: https://cdc.gov/nchs/nhamcs/documentation
- NHAMCS 2022 ED hasta kayıt formu: https://www.cdc.gov/nchs/data/nhamcs/2022-NHAMCS-ED-PRF-sample-card-508.pdf
- Moon SH ve ark. KTAS triage doğruluğu, PLoS One 2019: https://pmc.ncbi.nlm.nih.gov/articles/PMC6730846/
