# İlk hipotez yönleri (sürüm 0)

Bu liste veriye bakmadan, MIMIC-IV'ün yapısına ve bilinen literatüre göre hazırlandı.
`03_eda.py` çıktıları geldiğinde her birinin "ham sinyali" kontrol edilip elenecek ya da keskinleştirilecek.
Hiçbiri henüz test edilmedi. Özgünlük iddiası için her biri ayrıca literatür taramasından geçmeli.

Değerlendirme ölçütü: **(Ö)** özgünlük tahmini, **(V)** MIMIC'te test edilebilirlik, **(E)** etki.

---

## H1. Kişisel bazale göre "normal içinde kayma" (en özgün aday)

**Hipotez:** Yatıştaki ilk kreatinin (veya sodyum, hemoglobin) referans aralığında olsa bile,
aynı hastanın önceki yatışlarındaki kişisel bazaline göre ≥%30 sapma; hastane ölümü ve
akut böbrek hasarını, mutlak değerden daha iyi öngörür.

- Neden umut verici: MIMIC-IV'te hastaların önemli kısmı birden çok kez yatıyor, bu da kişisel bazal hesaplamayı mümkün kılıyor. Klinikte referans aralığı nüfus ortalamasına göre; kişiselleştirilmiş eşik az çalışılmış.
- Tablolar: `hosp_labevents`, `hosp_d_labitems`, `hosp_admissions`, `hosp_diagnoses_icd`
- İlk test: ≥2 yatışı olan hastalarda, ilk değer normal aralıkta olanlar arasında "kişisel sapma" dilimlerine göre ölüm oranı; mutlak değer modeline göre AUROC artışı.
- (Ö) yüksek, (V) yüksek, (E) yüksek

## H2. Yetersiz triyaj: şok indeksi ve geliş şekli

**Hipotez:** ESI 3 ile triyajlanan ama şok indeksi (KH/SKB) ≥1.0 olan hastaların 24 saat içinde YBÜ'ye
geçiş oranı ESI 2 hastalarına yakındır; bu fark yürüyerek gelenlerde (ambulansla gelenlere göre) daha büyüktür.

- Tablolar: `ed_edstays`, `ed_triage`, `icu_icustays`, `hosp_admissions`
- Ham sinyal: `eda_11_triyaj_sok.csv`
- İlk test: ESI × şok indeksi × geliş şekli tablosu, ardından lojistik regresyon (yaş, cinsiyet ayarlı).
- (Ö) orta (şok indeksi bilinir, geliş şekli etkileşimi az çalışılmış), (V) yüksek, (E) yüksek

## H3. Acilde bekleme (boarding) süresinin doz-yanıt etkisi

**Hipotez:** Yatış kararı verilmiş hastalarda acilde geçen her ek 4 saat, hastane ölümünü artırır;
etki sonradan YBÜ'ye geçen hastalarda en güçlüdür.

- Tablolar: `ed_edstays`, `hosp_admissions`, `icu_icustays`
- Ham sinyal: `eda_12_as_bekleme.csv`
- Dikkat: ağır hastalar daha hızlı yatırılır (ters nedensellik). Triyaj düzeyi ve ilk vitallerle ayarlama şart.
- (Ö) orta, (V) yüksek, (E) yüksek

## H4. Albumin × RDW etkileşimi

**Hipotez:** Düşük albumin ve yüksek RDW birlikte olduğunda ölüm riski, ikisinin tek tek etkilerinin
toplamından büyüktür (sinerjik inflamasyon/beslenme yükü).

- Tablolar: `hosp_labevents`, `hosp_d_labitems`, `hosp_admissions`
- Ham sinyal: `eda_13_ilk_lab.csv` (tek tek dilimler); etkileşim için 2×2 tablo eklenecek.
- (Ö) orta, (V) yüksek, (E) orta

## H5. Tanı yükü paradoksu

**Hipotez:** Yaşlı hastalarda kodlanan tanı sayısı arttıkça ölüm oranı belli bir noktadan sonra düşer,
çünkü kod sayısı hastalık yükünden çok bakım yoğunluğunu ve yatış süresini yansıtır.

- Tablolar: `hosp_diagnoses_icd`, `hosp_admissions`, `hosp_patients`
- Ham sinyal: `eda_07_tani_yuku.csv` (yaşa göre katmanlama eklenecek)
- Önemi: çoklu hastalık skorlarını (Charlson, Elixhauser) kullanan modellerin yanlılığını gösterebilir.
- (Ö) orta-yüksek, (V) yüksek, (E) orta

## H6. Hafta sonu etkisinin aracısı: YBÜ'den erken çıkış ve geri dönüş

**Hipotez:** Hafta sonu YBÜ'den çıkarılan hastaların ≤48 saatte geri dönüş oranı daha yüksektir ve
hafta sonu ölüm farkının bir kısmı bu yolla açıklanır.

- Tablolar: `icu_icustays`, `hosp_admissions`
- Ham sinyal: `eda_04_haftasonu_gece.csv`, `eda_09_ybu_geri_donus.csv`
- Dikkat: MIMIC'te tarihler kaydırılmıştır; hafta gününün korunup korunmadığı belgelerden doğrulanmalı.
- (Ö) orta, (V) orta, (E) orta

## H7. Dil engeli ve kritik bakıma erişim süresi

**Hipotez:** İngilizce dışında dil konuşan hastalarda, aynı triyaj düzeyinde acilden YBÜ'ye geçiş süresi daha uzundur.

- Tablolar: `hosp_admissions.language`, `ed_edstays`, `ed_triage`, `icu_icustays`
- (Ö) orta, (V) orta, (E) yüksek (sağlık eşitsizliği)

---

## Birleştirilebilecek açık veriler

- **MIMIC-IV Demo** (100 hasta, ODbL, açık): kodun herkesçe tekrar üretilebilir örneği için.
- **eICU-CRD Demo** (açık): bulguların farklı hastanelerde dış doğrulaması için.
- **NHANES (CDC)**: laboratuvar değerlerinin genel nüfus dağılımı; H1 ve H4'te "normal" tanımı için.
- Not: MIMIC tarihleri kaydırıldığı için hava durumu, salgın gibi takvime bağlı dış verilerle birebir eşleştirme yapılamaz (yalnızca `anchor_year_group` gerçek dönemi verir).

## Sonraki döngü

1. `03_eda.py` gerçek veride çalışır, `outputs/shareable/` paylaşılır.
2. Ham sinyali zayıf olan hipotezler elenir, güçlüler için ayarlı modeller (`04_...py`) yazılır.
3. Her hipotez için literatür taraması ile özgünlük kontrolü yapılır.
