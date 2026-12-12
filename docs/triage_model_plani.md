# Triage risk skoru modeli: oluşturma planı

12 Aralık 2026 · Ahmad

> Bu dosya, model kurulmadan önce yazılan plan belgesinin 12 Aralık 2026 tarihli kopyasıdır. Aslı özel bir çalışma alanında durduğu için
> dışarıdan açılamaz; içerik buradaki metinle aynıdır, yalnız iki görsel aktarılamadı. Dosya depoya model sonuçlarından sonra eklendi.
> Planla yapılan arasındaki farklar: [`bilimsel_iz.md`](bilimsel_iz.md), "Plan ve yapılan" bölümü.

## Özet

Tek bir model kuruyoruz: triage anındaki bilgilerle yatış olasılığını hesaplıyor ve ESI 3 (Türkiye'de sarı alan) hastalar içinde "gizli yüksek risk" taşıyanları işaretliyor. Pilotta ESI tek başına AUROC 0,70 verirken model 0,85'e çıktı. ESI 3 içinde ise 0,81 elde edildi. Bu plan, pilotu klinikte güvenle kullanılabilecek, Türkiye'deki hastanelere taşınabilecek bir ürüne dönüştürmek için gereken adımları beş bakış açısıyla birleştiriyor.

**Modelin iki çıktısı:**

1. **Yatış riski (%0–100):** Her hasta için triage kaydı tamamlanınca hesaplanır. Üç risk bandında ve en etkili üç gerekçeyle gösterilir.
2. **Gizli yüksek risk uyarısı:** ESI 3 hastasının riski, ESI 2 hastalarının ortalama riskine (pilot veride yatış %69) ulaşıyorsa verilir. Yalnızca bu uyarı hemşirenin akışını keser.

**Kapsam dışı:** 72 saatlik geri dönüş, çocuk hastalar (MIMIC yalnızca yetişkin), ESI'yi düşürmek (skor düşük diye aciliyet azaltılmaz).

**Başarı ölçütleri (önerilen hedefler, ön kayıtta kesinleşecek):**

| Ölçüt | Hedef | Nerede ölçülür |
| --- | --- | --- |
| Ayırt edicilik (AUROC) | İç zaman-ayrık testte ≥ 0,82; dış veride yeniden kalibrasyon sonrası ≥ 0,78 | MIMIC, MC-MED, Türkiye pilotu |
| Kalibrasyon | Eğim 0,9–1,1; beklenen/gözlenen oranı 0,9–1,1 | Her veri seti, her alt grup |
| Gizli risk uyarısı | ESI 3 hastalarının en fazla %10'una uyarı; uyarı alanlarda yatış ≥ %60 | ESI 3 alt kümesi |
| Klinik net fayda | Karar eğrisi analizinde %20–60 eşik aralığında "herkesi yatır" ve "ESI" stratejilerinden üstün | Test setleri |
| Adalet | Alt gruplar arasında AUROC farkı ≤ 0,03, kalibrasyon farkı raporlanır | Cinsiyet, yaş, geliş şekli, uyruk |
| İş yükü | Triage süresine en fazla 10 saniye ek yük | Sessiz mod ve kullanılabilirlik testi |

## Klinik çerçeve (acil uzmanı)

Model triage hemşiresinin kararını değiştirmez, ona ikinci bir göz verir. En değerli kullanım, ESI 3 gibi görünüp kısa sürede kötüleşecek hastayı bekleme salonunda kaybetmemektir. ESI 3 tüm başvuruların %54'ü, bu grupta yatış %36 ve hekim görene kadar bekleme en uzun burada.

**Kullanım anı:**

1. Hemşire vitalleri, başvuru şikâyetini, geliş şeklini ve triage düzeyini girer.
2. Yaş, son 12 aydaki başvuru ve yatış sayısı ile ilaç listesi HBYS'den kendiliğinden gelir.
3. Kayıt kaydedildiği anda skor hesaplanır. Uyarı çıkarsa hemşire ya hastayı üst alana alır ya da bir cümleyle gerekçe yazıp geçer.
4. Son karar hemşire ve hekimde kalır. Skor hasta dosyasına "karar destek bilgisi" olarak yazılır.

**Hedef değişkenin tanımı:** Birincil sonuç "yatış kararı" olmalı (servis veya YBÜ, gözlem dahil, başka hastaneye sevk dahil). MIMIC'te bu, `disposition = ADMITTED` (%37) ile `hadm_id` dolu olma (%48) arasındaki farkın açıkça çözülmesini gerektirir. Önerim: ana analizde `hadm_id` ve sevk birlikte, duyarlılık analizinde yalnızca `ADMITTED`. Türkiye'de yer olmadığı için yapılan sevkler gerçek yatış ihtiyacıdır, bunlar pozitif sayılmalı.

**İkincil sonuç (MIMIC hosp/icu gelince):** 12 saat içinde YBÜ yatışı, vazopresör, entübasyon veya ölüm. Bu sonuç "yatak var mıydı" gibi örgütsel etkilerden daha az etkilenir ve modelin gerçekten hastanın ağırlığını öğrendiğini gösterir.

**Gizli yüksek risk tanımı:** ESI 3 alıp modelce ESI 2 ortalamasında risk taşıyan hasta. Klinisyen için anlamı açık: "Bu hasta ESI 2 hastaları kadar riskli görünüyor."

**Klinisyenin modelden bekleyeceği ama modelde olmayanlar:** bilinç durumu (GKS veya AVPU), gebelik, travma mekanizması, hemşirenin "bu hasta iyi görünmüyor" sezgisi. Türkiye pilotunda bu alanlar triage formuna eklenebiliyorsa en az bilinç durumu eklenmeli.

**Kırmızı çizgiler:**

- Düşük skor ESI'yi düşürmek veya hastayı bekletmek için kullanılmaz. Ekranda düşük skor sakin gri tonla, uyarısız gösterilir.
- ESI 1 (resüsitasyon) hastalarında skor gösterilmez, çünkü karar zaten verilmiştir.
- Model 18 yaş altı, gebe ve travma alanına doğrudan alınan hastalar için kullanılmaz.

## Veri hattı ve özellikler (veri işlemci)

Modelin kalitesini en çok belirleyen kural şudur: bir özellik yalnızca triage kaydının kaydedildiği anda gerçekten bilinen bilgiden üretilebilir. Pilot betikler bunu büyük ölçüde sağlıyor, ama evde kullanılan ilaç listesi (medrecon) acil kalış sırasında dolduruluyor ve yatanlarda daha sık dolu (%83'e karşı %66). Bu yüzden ilaç listesi ancak HBYS'de triage öncesinde var olan reçete geçmişinden gelirse kullanılmalı.

**Hat aşamaları:**

1. **Ham katman:** Kaynak tablolar değiştirilmeden, sürüm numarasıyla saklanır (MIMIC zip'i, sonra HBYS dökümleri).
2. **Doğrulama:** Her alan için tip, birim ve fizyolojik aralık kuralı. Aralık dışı değerler boş sayılır ve ayrıca sayılır. Örnek: ateş 90–110 °F dışı, SKB 50–300 dışı. Ateş °C'ye çevrilir.
3. **Normalleştirme:** Ağrı sayıya çevrilir ("6-7" ortalamaya, "unable" ayrı bir "değerlendirilemedi" bayrağına). Başvuru şikâyeti kontrollü bir listeye eşlenir. ICD-9 ve ICD-10 kodları CCSR gruplarına, ilaçlar ATC sınıflarına eşlenir.
4. **Özellik üretimi:** Tek bir zaman kesiti fonksiyonu tüm özellikleri "triage anı itibarıyla" üretir. Eğitimde ve canlı sistemde aynı kod çalışır.
5. **Özellik deposu:** Hasta bazlı özetler (son 12 ay başvuru, yatış, kronik ilaç sınıfları) önceden hesaplanır. Böylece skor 1 saniyenin altında çıkar.

**Özellik seti v1:**

| Grup | Özellikler | Kaynak (canlıda) |
| --- | --- | --- |
| Vitaller | Ateş, nabız, solunum sayısı, SpO₂, SKB, DKB, ağrı | Triage formu |
| Türetilmiş | Şok indeksi, nabız basıncı, SpO₂ < 92 bayrağı, eksik vital sayısı | Hesaplanır |
| Triage | Triage düzeyi (ESI veya renk), geliş şekli, geliş saati | Triage formu |
| Hasta | Yaş, cinsiyet | HBYS kimlik |
| Geçmiş kullanım | Son 12 ayda acil başvuru ve yatış, son 30 günde başvuru | HBYS |
| Kronik yük | İlaç sayısı, antikoagülan, insülin, opioid, benzodiazepin, kronik tanı grupları | e-Reçete geçmişi, önceki tanılar |
| Şikâyet | Standart şikâyet kodu ve serbest metinden çıkarılan kavramlar | Triage formu |

**Şikâyet metni en zor alan.** MIMIC'te 60.406 farklı yazım var ve İngilizce kısaltmalarla dolu. Önerim, şikâyeti iki katmanlı tutmak: (a) uluslararası bir şikâyet listesine (CEDIS benzeri, yaklaşık 170 kod) eşlenen yapılandırılmış kod, (b) serbest metinden çıkarılan kavramlar. Türkiye'de triage formuna açılır listeden şikâyet seçimi eklenirse model ülkeler arasında taşınabilir hâle gelir.

**Eksik veri:** Eksiklik bilgi taşır (ör. ağrı "değerlendirilemedi" ise bilinç bozuk olabilir). Bu yüzden atama yerine "eksik" bayrağı kullanılır. Gradient boosting eksik değeri kendisi işler. Lojistik karşılaştırma modelinde ise medyan ve bayrak kullanılır.

**Irk değişkeni modele girmez.** Yalnızca adalet denetiminde kullanılır.

**Ortak veri modeli:** MIMIC, MC-MED, NHAMCS ve Türkiye HBYS verisini aynı sözlüğe çevirmek için OMOP CDM veya en azından projeye özel bir veri sözlüğü yazılmalı. Her kaynak için bir eşleme dosyası ve otomatik veri sözleşmesi testi tutulur.

## Eğitim ve doğrulama (istatistikçi)

Modeli eğitmeden önce analiz planını yazıp tarihleyerek dondurmak gerekiyor. Pilot birçok varyant denedi, bundan sonraki her sayı önceden tanımlanmış bir plana göre raporlanmalı. Raporlama TRIPOD+AI kontrol listesine göre yapılır.

**Veri bölme:**

- **Hasta bazlı:** Aynı hasta hem eğitimde hem testte olmaz (pilotta yapıldı).
- **Zaman bazlı:** MIMIC tarihleri hasta başına kaydırıldığı için gerçek takvim yok. Ancak MIMIC-IV `hosp` modülündeki `anchor_year_group` alanı her hastayı 3 yıllık gerçek bir döneme yerleştiriyor. Son dönem (2017–2019) dış test gibi ayrılır. Bu, "geçmişte eğit, gelecekte test et" durumuna en yakın kurgudur.
- **Merkez bazlı:** MC-MED ve Türkiye verisi hiç eğitimde kullanılmadan önce test edilir.

**Modeller:**

| Model | Neden | Rolü |
| --- | --- | --- |
| Yalnızca triage düzeyi | Mevcut pratik | Karşılaştırma tabanı |
| Lojistik regresyon (spline ile) | Şeffaf, küçük veride kararlı | Güçlü taban, kâğıt üstünde skor sürümü |
| Gradient boosting (LightGBM veya XGBoost) | Pilotta en iyi, eksik veriyi doğal işler | Ana model |
| Monoton kısıtlı gradient boosting | SpO₂ düştükçe risk azalmaz gibi klinik mantığı zorlar | Ana modelin güvenli sürümü |

Ana model, lojistik regresyondan anlamlı biçimde iyi değilse (AUROC farkı < 0,01) daha basit olan seçilir.

**Hiperparametre seçimi:** Eğitim setinde hasta gruplu 5 katlı çapraz doğrulama. Test seti yalnızca bir kez, en sonda açılır.

**Raporlanacak metrikler:** AUROC ve AUPRC, Brier skoru, kalibrasyon eğimi ve kesişimi, kalibrasyon eğrisi, karar eğrisi analizi (net fayda). Hepsine 1.000 tekrarlı bootstrap ile %95 güven aralığı. ESI ile karşılaştırma DeLong testiyle ve karar eğrisiyle yapılır. NRI tek başına kullanılmaz, çünkü yanıltıcı olabiliyor.

**Eşik seçimi:** İki ayrı eşik var.

- **Risk bantları:** Düşük, orta, yüksek. Kesme noktaları klinisyenlerle birlikte, yatış olasılığı olarak belirlenir (örneğin %20 ve %60).
- **Gizli risk uyarısı:** ESI 3 içinde, uyarı alanlarda yatış oranı ESI 2 ortalamasına ulaşacak eşik. Uyarı bütçesi ESI 3 hastalarının en fazla %10'u.

**Örneklem büyüklüğü (dış doğrulama):** Kalibrasyonu güvenle ölçmek için en az 200 olay (yatış) öneriliyor. Türkiye'de yatış oranı %20 ise bu en az 1.000 başvuru eder. Alt grup analizleri için 5.000 ve üzeri başvuru hedeflenmeli.

**Taşıma ve yeniden kalibrasyon:** Yeni bir hastanede sırayla: (1) olduğu gibi test et, (2) yalnızca kesişimi güncelle, (3) kesişim ve eğimi güncelle, (4) gerekirse yeniden eğit. Hangi adımda durulduğu raporlanır.

**Adalet denetimi:** Cinsiyet, yaş grubu, geliş şekli ve (MIMIC'te) ırk; Türkiye'de ayrıca yabancı uyruk ve dil engeli. Her alt grupta AUROC, kalibrasyon ve uyarı oranı ayrı ayrı raporlanır.

**Sızıntı testleri:** (a) İlaç listesi çıkarılınca performansın değişmesi, (b) etiketi karıştırılmış veride AUROC'nin 0,5'e düşmesi, (c) en önemli özelliklerin klinik olarak makul olması.

## Yazılım mimarisi ve işletme (yazılımcı)

Sistem hastanenin kendi sunucusunda çalışmalı ve hasta verisi hastane dışına çıkmamalı. KVKK'da sağlık verisi özel nitelikli kişisel veri sayılıyor. Yurt dışı bulut ve dış API hem hukuki hem satış açısından engel olur.

**Bileşenler (soldan sağa veri akışı):**

1. **HBYS entegrasyonu:** Triage kaydı kaydedilince HL7 v2 mesajı veya FHIR `Observation`/`Encounter` olayı yayımlanır. Türkiye'de HBYS satıcıları farklı olduğu için her satıcıya ince bir bağlayıcı yazılır.
2. **Özellik servisi:** Eğitimdekiyle aynı Python paketini kullanır. Ham kaydı doğrular, eksik alanları işaretler, geçmiş özetleri depodan okur.
3. **Model servisi:** Model ONNX biçiminde, küçük bir REST servisi (ör. FastAPI) içinde. Hedef yanıt süresi 300 ms'nin altı. SHAP değerleri aynı istekte hesaplanır (TreeSHAP hızlıdır).
4. **Açıklama katmanı:** SHAP katkılarını klinik cümlelere çevirir ("Şok indeksi 1,1: riski artırıyor").
5. **Kayıt ve denetim:** Her tahmin için girdi, model sürümü, skor, gösterilen uyarı ve kullanıcının tepkisi (kabul, gerekçeli geçme) değiştirilemez bir günlüğe yazılır.
6. **İzleme paneli:** Girdi dağılımı kayması (PSI), uyarı oranı, aylık kalibrasyon (sonuçlar geldikçe), sistem hataları.

**Güvenli arıza:** Servis yanıt vermezse triage ekranı skor olmadan normal çalışır ve "skor hesaplanamadı" yazar. Skor hiçbir zaman triage kaydını bloklamaz.

**MLOps:**

- Kod Git'te, veri ve model sürümleri DVC veya MLflow ile izlenir. Her model bir veri sürümüne, koda ve analiz planına bağlıdır.
- CI testleri: veri sözleşmesi testleri, özellik fonksiyonu birim testleri, sabit bir "altın set" üzerinde tahminlerin değişmediğinin kontrolü.
- Yeni model sürümü canlıya geçmeden önce en az 4 hafta sessiz modda eski modelle yan yana çalışır.
- Kayma alarmı çalışırsa önce yeniden kalibrasyon, sonra yeniden eğitim değerlendirilir. Otomatik yeniden eğitim yapılmaz, her sürüm insan onayından geçer.

**Düzenleme ve kalite:** Yazılım, karar destek amaçlı tıbbi cihaz yazılımı (SaMD) sayılır. AB MDR kural 11'e göre büyük olasılıkla sınıf IIa. Türkiye'de TİTCK'nın MDR ile uyumlu Tıbbi Cihaz Yönetmeliği uygulanır. Baştan ISO 13485 (kalite yönetimi), IEC 62304 (yazılım yaşam döngüsü) ve ISO 14971 (risk yönetimi) düzeninde çalışmak sonradan belge üretmekten çok daha ucuzdur. AB Yapay Zekâ Yasası'nın tıbbi cihazlardaki yapay zekâ için yükümlülükleri Dijital Omnibus ile 2 Ağustos 2028'e ertelendi ([Orrick](https://www.orrick.com/en/Insights/2026/07/EU-AI-Act-Update-Digital-Omnibus-Finalizes-8-Compliance-Changes)). Avrupa pazarı hedefleniyorsa bu tarih planlamaya alınmalı.

## Triage ekranı tasarımı (tasarımcı)

Ekranın tek görevi, yoğun bir triage anında hemşirenin 3 saniyede "bu hastada gözden kaçan bir şey var mı?" sorusuna cevap almasıdır. Bu yüzden skor triage formunun içinde, kaydet düğmesinin hemen yanında, tek bir kart olarak durur.

> Görsel (triage ekranı skor kartı taslağı) bu kopyaya aktarılamadı. Ürünün güncel ekranları: [`urun_triage_oncelik.md`](urun_triage_oncelik.md).

Kartın üst kısmı her hastada görünür. Vurgulu uyarı bantı ve iki düğme yalnızca gizli yüksek risk durumunda çıkar.

**Tasarım ilkeleri:**

- **Triage renklerini kullanma.** Türkiye'de acil alanları kırmızı, sarı ve yeşil. Risk skoru aynı renkleri kullanırsa "model hastayı kırmızı alana aldı" gibi okunur. Risk bantları için farklı bir görsel dil (ör. mor tonlu doluluk çubuğu ve bant adı) kullanılmalı.
- **Renk tek başına anlam taşımaz.** Her bantta yazı ve simge de olur. Renk körlüğü ve gece modu monitörleri için kontrast test edilir.
- **Sessiz varsayılan.** Düşük ve orta risk yalnızca kartta görünür. Akışı kesen tek şey gizli yüksek risk uyarısıdır. Uyarı yorgunluğu, karar destek sistemlerinin terk edilmesinin en sık nedenlerinden biridir.
- **Gerekçe klinik dille.** SHAP değerleri sayı olarak değil, en fazla üç cümle olarak gösterilir. Örnek: "Son 12 ayda 3 yatış", "SpO₂ %91". Riski düşüren faktörler ancak istenirse açılır.
- **Eksik veri görünür.** "Ateş girilmedi, skor daha az güvenilir" yazar. Bu aynı zamanda veri kalitesini artırır.
- **Tek tıkla geri bildirim.** Uyarıda iki seçenek var: "Alanı yükselt" ve "Geç (gerekçe seç)". Gerekçe listesi kısa tutulur (ör. "kronik durum, bazal değeri bu", "ölçüm hatalı"). Bu kayıtlar modelin geliştirilmesinde en değerli veridir.
- **Sayı ve dil.** Yüzde yerine "10 benzer hastadan 7'si yatırıldı" biçimi kullanılabilirlik testinde denenir.

**Kullanılabilirlik testi:** 6–8 triage hemşiresiyle sesli düşünme oturumları, gerçekçi 20 vaka senaryosu. Ölçümler: görev süresi, doğru yorumlama oranı, SUS puanı (hedef ≥ 75). İkinci turda gece vardiyası ve kalabalık koşulunda tekrar.

## Modeli geliştirme yolları

En büyük kazanç yeni algoritmadan değil, eksik bilgiyi eklemekten gelecek. Yaş ve kritik sonuç tanımı eklenmeden yapılan algoritma iyileştirmeleri küçük kalır.

| Sıra | Geliştirme | Beklenen kazanç | Gereken |
| --- | --- | --- | --- |
| 1 | Yaş ve kronik hastalık yükü (önceki yatış tanılarından Charlson/Elixhauser) | Literatürde yaş, triage modellerinin en güçlü 2–3 değişkeni arasında | MIMIC-IV `hosp` |
| 2 | Kritik sonuç (YBÜ, ölüm, girişim) için ikinci çıktı | Yatak durumundan bağımsız, klinik olarak daha anlamlı hedef | MIMIC-IV `hosp` ve `icu` |
| 3 | Şikâyet için Türkçe dil modeli (BERTurk gibi) veya yapılandırılmış şikâyet listesi | Ülkeler arası taşınabilirlik; serbest metindeki bilginin kaybolmaması | Etiketli Türkçe triage notları |
| 4 | 1. saat güncellemesi: ilk laboratuvar (laktat, troponin, kreatinin) ve tekrar vitaller gelince skorun yenilenmesi | Triage sonrası kötüleşen hastayı yakalar, ikinci ürün modülü | MIMIC `hosp` lab, `vitalsign` |
| 5 | Belirsizlik gösterimi (konformal tahmin) | "Bu hasta için model emin değil" demek, yanlış güveni azaltır | Ek veri gerekmez |
| 6 | Hemşire geri bildirimleriyle hata analizi | Gerekçeli geçişler modelin kör noktalarını gösterir | Sessiz mod ve pilot kayıtları |
| 7 | Çok merkezli federe öğrenme | Veri hastaneden çıkmadan Türkiye genelinde model | 3+ hastane, ortak veri modeli |

**Bilinçli olarak eklenmeyecekler:** Irk (adalet riski), anlık acil doluluğu (yatış kararını değil kapasiteyi öğrenir), ödeme veya sigorta türü (sosyal yanlılığı öğrenir).

## Ek veri kaynakları

Öncelik sırası net: önce MIMIC-IV `hosp` modülü (yaş ve kritik sonuç için), sonra MC-MED (başka merkezde doğrulama), sonra bir Türkiye hastanesinin geçmişe dönük HBYS verisi. Diğerleri destekleyici.

| Kaynak | Ne ekler | Rolü | Erişim |
| --- | --- | --- | --- |
| MIMIC-IV `hosp` ve `icu` | Yaş, ölüm tarihi, YBÜ yatışı, laboratuvar, önceki yatış tanıları, gerçek dönem (`anchor_year_group`) | Eğitim, kritik sonuç, zaman bazlı doğrulama | PhysioNet, mevcut MIMIC erişimiyle |
| [MC-MED](https://physionet.org/content/mc-med/1.0.0/) (Stanford, 2020–2022) | 118.385 yetişkin başvuru; yaş, ESI, triage vitalleri, şikâyet, lab, YBÜ dahil sonuç, sonraki başvuru, sürekli vitaller | Dış merkez ve COVID dönemi doğrulaması | PhysioNet kimlik doğrulamalı, CITI eğitimi |
| NHAMCS 2022 ED | ABD ulusal örneklemi; triage düzeyi, vitaller, ağrı, yaş, sonuç | Az değişkenli model için ulusal dış doğrulama | CDC, ücretsiz. Bu ortamdan indirilemiyor, dosyanın elle yüklenmesi gerekiyor |
| KTAS veri seti (Moon ve ark. 2019) | Kore'de 5 düzeyli başka bir triage sistemi | ESI dışı sistemde dayanıklılık testi | Makale eki, açık |
| Türkiye pilot hastane HBYS (2–3 yıl, geçmişe dönük) | Renk kodlu triage, Türkçe şikâyet, yaş, e-Reçete geçmişi, yatış ve sevk | Yeniden kalibrasyon ve Türkiye dış doğrulaması | Etik kurul onayı, KVKK uyumlu anonimleştirme, hastane içi analiz |
| Kodlama sözlükleri (AHRQ CCSR, WHO ATC, ICD-10-TR) | Tanı ve ilaçların ortak gruplanması | Veri hattı, taşınabilirlik | Açık |

**Türkiye verisi için bilinmesi gereken:** Türkiye'de triage 2009 tarihli tebliğle kırmızı, sarı ve yeşil alanlardan oluşan 3 düzeyli bir sistemle yapılıyor ([tebliğ](https://www.lexpera.com.tr/mevzuat/tebligler/yatakli-saglik-tesislerinde-acil-servis-hizmetlerinin-uygulama-usul-ve-esaslari-hakkinda-teblig), [NTV](https://www.ntv.com.tr/saglik/acil-serviste-uc-renk-donemi,G_ShHPEWxkWOBg2qt9wkqw)). Bu yüzden ESI'yi girdi olarak kullanmayan model sürümü (pilotta AUROC 0,83) Türkiye için ana aday. Sarı alan, ESI 3'ün yaklaşık karşılığı olarak gizli risk uyarısının hedefi olur. Hastanelerin uygulaması farklılaşabilir, pilot hastanenin kullandığı ölçek ilk görüşmede sorulmalı.

## Zayıf noktalar ve önlemler

En ciddi zayıflık, modelin "hastanın neye ihtiyacı var" yerine "bu hastanede neye karar verildi" sorusunu öğrenmesi. İkincisi, tek bir ABD hastanesinden Türkiye'ye taşınma. Aşağıdaki tablo, önem sırasına göre zayıflıkları ve her biri için plandaki önlemi gösteriyor.

| Zayıflık | Neden önemli | Önlem |
| --- | --- | --- |
| Etiket = klinisyen kararı | Yatış, yatak durumu ve hekim alışkanlığından etkilenir. Model mevcut pratikteki hataları da öğrenir | Kritik sonuç (YBÜ, ölüm) ikinci hedef olarak; sevkler pozitif sayılır |
| Tek merkez, ABD, 2011–2019 | Hasta profili, triage sistemi ve yatış eşiği Türkiye'den farklı | MC-MED ve Türkiye dış doğrulaması, yeniden kalibrasyon sırası |
| Triage sistemi uyumsuzluğu | Türkiye'de ESI yok, 3 renkli sistem var | ESI'siz model ana sürüm; renk düzeyi isteğe bağlı girdi |
| Yaş, lab ve mortalite eksik | Yaş triage riskinin en güçlü belirleyicilerinden | MIMIC-IV `hosp` modülü ilk iş |
| Geri besleme döngüsü | Model kullanılmaya başlayınca klinisyen davranışı değişir, gelecekteki etiketler modelin kendi etkisini taşır | Sessiz mod verisi referans olarak saklanır; yeniden eğitimde uyarı alan hastalar ayrı analiz edilir |
| Otomasyon yanlılığı | Düşük skor yanlış güven verebilir, hemşire kendi gözlemini geri plana atabilir | Düşük skor vurgusuz; skor asla aciliyeti düşürmek için kullanılmaz; eğitimde vaka örnekleri |
| Şikâyet metninin taşınması | İngilizce kısaltmalarla öğrenilen bilgi Türkçe metne geçmez | Yapılandırılmış şikâyet listesi ve Türkçe dil modeli |
| İlaç listesi sızıntısı | MIMIC'te liste triage sonrası dolduruluyor, yatanlarda daha dolu | Yalnızca triage öncesi reçete geçmişi; ilaçsız model karşılaştırması (pilotta fark 0,01) |
| Çocuk, gebe, travma hastaları | Eğitim verisinde yok veya ayrı akışta | Kullanım dışı olarak tanımlanır, ekranda gösterilmez |
| Zamanla kayma | Salgın, mevsim, yeni HBYS sürümü girdi dağılımını değiştirir | Aylık kalibrasyon izleme, kayma alarmı |
| Alt grup adaleti | Bazı gruplarda daha kötü kalibrasyon eşitsizliği büyütebilir | Irk modele girmez; alt grup raporu her sürümde zorunlu |
| Tarih kaydırması | MIMIC'te aynı andaki hasta sayısı hesaplanamaz | Bu özellik bilinçli olarak dışarıda |
| Sorumluluk ve düzenleme | Hatalı uyarının hukuki sorumluluğu, tıbbi cihaz onayı | Kalite yönetimi baştan; son karar klinisyende, bu ekranda ve sözleşmede yazılı |

## Yol haritası ve ilk adımlar

Model yaklaşık 9 ayda Türkiye'de geçmişe dönük doğrulamaya, 15 ayda tek bir acil serviste canlı pilota ulaşabilir. Her faz, bir önceki kapının ölçütü karşılanmadan başlamaz.

> Görsel (yol haritası: 5 faz, 4 kapı) bu kopyaya aktarılamadı. Fazlar: 0 hazırlık, 1 MIMIC modeli, 2 dış doğrulama (MC-MED, NHAMCS), 3 Türkiye uyarlaması, 4 sessiz mod ve canlı pilot.

En uzun ve en belirsiz adım Faz 3'teki etik kurul ve veri erişimi. Bu yüzden pilot hastane görüşmesi Faz 0'da, model daha hazır olmadan başlatılmalı.

**İlk iki hafta:**

- [ ] Analiz planını (hedef tanımı, özellikler, metrikler, eşikler, alt gruplar) yazıp tarihlemek
- [ ] MIMIC-IV `hosp` ve `icu` modüllerini PhysioNet'ten indirip projeye eklemek
- [ ] MC-MED için PhysioNet erişim başvurusu yapmak
- [ ] NHAMCS 2022 ED dosyasını elle indirip proje klasörüne yüklemek
- [ ] Pilot betikleri tek bir pakette (veri hattı, özellik fonksiyonu, testler) GitHub deposuna taşımak
- [ ] Bir acil uzmanı ve bir triage hemşiresiyle ilk görüşme: triage formu, HBYS satıcısı, veri erişimi

## Kaynaklar

- Proje içi: `docs/analiz/hipotez-siralamasi.md`, `docs/analiz/mimic-iv-ed-veri-taramasi.md`, `scripts/pilot_ed/03_pilot_testler.py`, `scripts/pilot_ed/04_sizinti_kontrolu.py`
- Xie F ve ark. MIMIC-IV-ED triage tahmin modelleri benchmark'ı, Sci Data 2022: [makale](https://pmc.ncbi.nlm.nih.gov/articles/PMC9610299)
- Collins GS ve ark. TRIPOD+AI, BMJ 2024: [makale](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11025451/)
- MC-MED, PhysioNet: [veri sayfası](https://physionet.org/content/mc-med/1.0.0/)
- AB Yapay Zekâ Yasası Dijital Omnibus: [Orrick](https://www.orrick.com/en/Insights/2026/07/EU-AI-Act-Update-Digital-Omnibus-Finalizes-8-Compliance-Changes), [Gibson Dunn](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/)
- Yataklı Sağlık Tesislerinde Acil Servis Hizmetlerinin Uygulama Usul ve Esasları Hakkında Tebliğ: [Lexpera](https://www.lexpera.com.tr/mevzuat/tebligler/yatakli-saglik-tesislerinde-acil-servis-hizmetlerinin-uygulama-usul-ve-esaslari-hakkinda-teblig)
- Acil serviste üç renk dönemi, NTV: [haber](https://www.ntv.com.tr/saglik/acil-serviste-uc-renk-donemi,G_ShHPEWxkWOBg2qt9wkqw)
- Moon SH ve ark. KTAS, PLoS One 2019: [makale](https://pmc.ncbi.nlm.nih.gov/articles/PMC6730846/)
