# TriAIge: kırmızı alan ölçütleri (kural katmanı)

Durum: **Onaylandı** (12 Aralık 2026, seçenek a: SpO₂ 92 altı). Uygulama: `triage/kurallar.py`, test: `tests/test_akis.py::test_onayli_olcutler`.
Kapsam: yalnız 18 yaş ve üzeri. Çocuk hastada bu erişkin eşikleri uygulanmaz, alanı hemşire seçer.

## 1. Kısa sonuç

- Ölçütler veriden "avlanmadı". Her eşik, açıp okuduğum yayımlanmış bir kaynaktan alındı. Veri yalnızca sonradan, betimsel bir kontrol için kullanıldı (bölüm 6).
- Ana kaynak Sağlık Bakanlığı'nın yürürlükteki tebliği ve onun Ek-4 "Renk Kodlaması ve Triyaj Uygulaması" tablosudur. Tebliğin sayı vermediği yerlerde ESI El Kitabı (5. baskı) ve NEWS2 eşikleri kullanıldı.
- Kural katmanı bariz olanı yakalar, modelin yerini almaz. Veride kurallar acil içi kritik olayların yaklaşık %41'ini yakalıyor. Geri kalanı için hemşire kararı ve model sıralaması gerekir.

## 2. Ölçüt satırları

Bir satır karşılanırsa hasta kayıt anında kırmızı alana alınır ve gerekçe ekranda gösterilir.
Grup: **A** = Tebliğ Ek-4'te aynen yazıyor. **B** = Tebliğ sözle söylüyor ya da daha gevşek, eşik uluslararası kaynaktan. **C** = benim eşlemem (yorum).

| No | Alan (form) | Karşılaştırma | Değer | Hemşireye gösterilecek gerekçe | Kaynak | Grup |
|---|---|---|---|---|---|---|
| K01 | `spo2` | < | 90 | SpO₂ %90'ın altında | Tebliğ Ek-4, Kırmızı Kategori 2 ("pulseoksimetri değerinin %90'ın altında olduğu ciddi nefes darlığı"); ESI v5 düzey 1 örneği; CTAS <%90 = düzey 1 | A |
| K02 | `spo2` | < | 92 | SpO₂ %92'nin altında (tehlike bölgesi) | ESI v5 karar noktası D (SpO₂ <%92); NEWS2 (≤91 = 3 puan); CTAS <%92 = düzey 2 | B |
| K03 | `resp_rate` | < | 10 | Solunum sayısı 10/dk'nın altında | Tebliğ Ek-4, Kırmızı Kategori 1 ("Solunum sayısı < 10/dakika") | A |
| K04 | `resp_rate` | >= | 25 | Solunum sayısı 25/dk ve üzeri | NEWS2 (≥25 = 3 puan). Tebliğ bunu sayıyla değil "ciddi nefes darlığı" diye söyler | B |
| K05 | `heart_rate` | < | 50 | Nabız 50/dk'nın altında | Tebliğ Ek-4, Kırmızı Kategori 2 ("Kalp hızı <50 veya >150") | A |
| K06 | `heart_rate` | > | 150 | Nabız 150/dk'nın üzerinde | Tebliğ Ek-4, Kırmızı Kategori 2 (aynı madde) | A |
| K07 | `heart_rate` | >= | 131 | Nabız 131/dk ve üzeri | NEWS2 (≥131 = 3 puan) | B |
| K08 | `sbp` | <= | 90 | Sistolik tansiyon 90 mmHg ve altında | NEWS2 (≤90 = 3 puan). Tebliğ Ek-4 Kırmızı Kategori 2 "hipotansiyon" der, sayı vermez | B |
| K09 | `complaints` | içerir | `kardiyak_arrest` | Kardiyak arrest sonrası | Tebliğ Ek-4, Kırmızı Kategori 1 | A |
| K10 | `complaints` | içerir | `yanitsiz` | Yanıtsız hasta | Tebliğ Ek-4, Kırmızı Kategori 1 ("Sadece ağrıya yanıt veren veya yanıtsız") | A |
| K11 | `complaints` | içerir | `solunum_sikintisi` | Ciddi solunum sıkıntısı | Tebliğ Ek-4, Kırmızı Kategori 2 | A |
| K12 | `complaints` | herhangi biri | `gogus_agrisi_kardiyak`, `stemi`, `nstemi_troponin` | Kardiyak özellikli göğüs ağrısı | Tebliğ Ek-4, Kırmızı Kategori 2 ("Kardiyak ağrıya benzer göğüs ağrısı"); ESI v5 düzey 2 örneği | A |
| K13 | `complaints` | herhangi biri | `inme`, `tek_tarafli_gucsuzluk`, `konusma_bozuklugu`, `yuz_felci` | Akut inme belirtisi | Tebliğ Ek-4, Kırmızı Kategori 2 ("Akut hemiparazi/disfazi"); ESI v5 düzey 2 örneği. `yuz_felci` benim eklemem | A |
| K14 | `complaints` | herhangi biri | `bilinc_degisikligi`, `konfuzyon`, `letarji` | Yeni bilinç değişikliği | ESI v5 karar noktası B (yeni konfüzyon, letarji, oryantasyon bozukluğu = düzey 2); NEWS2 (yeni konfüzyon = 3 puan); Tebliğ Ek-4 Kırmızı Kategori 2 tanımı ve "Letarji ile birlikte ateş" | B |
| K15 | `complaints` | içerir | `zehirlenme` | Zehirlenme / aşırı doz | Tebliğ Ek-4, Kırmızı Kategori 2 ("Önemli sedatif veya diğer toksik maddelerin oral alımı") | A |
| K16 | `complaints` | içerir | `delici_yaralanma` | Bıçak / ateşli silah yaralanması | Tebliğ Ek-4, Kırmızı Kategori 1-2 (major travma). Eşleme benim | C |
| K17 | `trauma_team` | = | true | Travma ekibine alınan hasta | Tebliğ Ek-4, Kırmızı Kategori 1 ("Major çoklu travma") | A |
| K18 | `complaints` | içerir | `ajitasyon` | Şiddet içeren ajite davranış | Tebliğ Ek-4, Kırmızı Kategori 2 ("Şiddet içeren agresif davranışlar") | A |
| K19 | `complaints` | herhangi biri | `aort`, `kafa_ici_kanama` | Aort diseksiyonu / kafa içi kanama şüphesi | Tebliğ Ek-4 Kırmızı Kategori 2 tanımı (hayatı tehdit olasılığı yüksek, 10 dk içinde değerlendirme); ESI v5 "yüksek riskli durum". Listede örnek olarak geçmez, benim eklemem | C |

Uygulama notları:
- K01 ve K02 birlikte "SpO₂ < 92" demektir. İki satır ayrı tutuldu ki ekranda doğru kaynak görünsün (90'ın altı Tebliğ, 90-91 uluslararası eşik).
- K06 ve K07 birlikte "nabız ≥ 131" demektir. Aynı nedenle ayrı.
- Bir hasta birden çok satırı karşılarsa hepsi gösterilir, en üstte A grubundaki satır.
- Vital girilmemişse o satır çalışmaz. Mevcut "eksik veri" uyarısı yeterlidir.

## 3. Alan tabanı kuralı (ambulans)

| No | Koşul | Sonuç | Kaynak |
|---|---|---|---|
| A01 | `arrival` = `ambulans` | Hasta yeşil alana alınamaz. Kırmızı ölçütlerinden birini karşılıyorsa kırmızı, karşılamıyorsa sarı | Tebliğ madde 8, fıkra 5: "112 acil ambulanslarıyla sağlık tesisine getirilen hastalara ayrıca triyaj uygulaması yapılmaz. Yapılan değerlendirme neticesinde hasta, ihtiyacına göre kırmızı veya sarı alana alınır." |

## 4. Bilerek kural yapılmayanlar (sarıda kalır, model sıralar)

| Durum | Neden kural değil |
|---|---|
| Ambulansla geliş (tek başına) | Tebliğ "kırmızı veya sarı" diyor, "hepsi kırmızı" demiyor. ESI v5 de düzeyi geliş şekline değil hastanın durumuna bağlıyor (geliş şekli doğru düzeyi vermeye engel sayılmamalı, s. 10) |
| SpO₂ 92-95 | Tebliğ'de anormal satürasyon Sarı Kategori 2'dir. NEWS2'de 92-93 = 2 puan, 94-95 = 1 puan (kırmızı puan değil) |
| Yüksek tansiyon (sistolik >180, diyastolik >110) | Tebliğ Ek-4 bunu açıkça Sarı Kategori 1'e koyuyor |
| Nöbet öyküsü, hasta uyanık | Tebliğ Ek-4 Sarı Kategori 1. Bilinç değişikliği eşlik ederse K14 zaten kırmızıya alır |
| Ağrı skoru (tek başına) | Tebliğ "ciddi ağrı"yı kırmızıda sayar ama sayı vermez. ESI v5 ağrı ≥7 için "düşün" der, zorunlu tutmaz. Sayısal kural kırmızıyı doldurur (bölüm 6) |
| Düz göğüs ağrısı | Tebliğ Ek-4 Sarı Kategori 1 ("Kardiyak öykü ile uyumlu olmayan göğüs ağrısı") |
| İntihar düşüncesi | Tebliğ: kendine zarar verme riski Sarı Kategori 1, zarar veren davranış Kırmızı Kategori 2. Formdaki tek seçenek ikisini ayırmıyor, karar hemşirede |
| Yüz / dudak / dil şişliği | Tebliğ "şiddetli stridor veya yutkunma güçlüğü" arar, formda bu ayrıntı yok |
| Düşük vücut ısısı, yüksek ateş (tek başına) | Tebliğ'de anormal vücut sıcaklığı Sarı Kategori 2 |
| 65 yaş üstü karın ağrısı, orta kan kaybı, şiddetli karın ağrısı | Tebliğ Ek-4 Sarı Kategori 1 |

## 5. Ahmad'ın iki örneği için kaynaklar ne diyor

1. **"Ambulansla gelen hasta doğrudan kırmızıya alınır."** Kaynaklar bunu desteklemiyor. Tebliğ madde 8/5: ihtiyacına göre kırmızı veya sarı. Desteklenen kural: ambulansla gelen yeşile alınmaz (A01).
2. **"Satürasyonu 92 çıkan hasta doğrudan kırmızıya alınır."** Tebliğ'in sayısı %90'ın altıdır. Uluslararası üç kaynağın sınırı %92'nin altıdır (yani 91 ve aşağısı). Tam 92, okuduğum hiçbir kaynakta kırmızı sınırın içinde değil. Bir kurum daha sıkı davranıp 92-93'ü de kırmızıya alabilir. Bu bir kurum tercihi olur ve öyle etiketlenmelidir.

## 6. Veriyle kontrol (betimsel, ölçütler seçildikten sonra yapıldı)

Veri: MIMIC-IV-ED 2.2, yetişkin 425.011 başvuru (sonucu bilinen 413.149). ABD'de tek merkez, beş düzeyli ESI. Yalnız toplu sayılar. Hasta satırı hiçbir yere yazılmadı.
"Hemşire ESI 1-2 vermiş" = o hastanedeki hemşirenin hastayı en acil iki düzeye koyması (bizdeki kırmızının yaklaşık karşılığı).
"Acil içi kritik olay" = acilde vazopresör, entübasyon ilacı, resüsitasyon ilacı ya da acilde ölüm. Ürünün tanımından dardır (yoğun bakım ve 24 saat ölüm tabloları bu oturumda yoktu). Genel oran %3,0.

SpO₂ bandına göre:

| SpO₂ | Başvuru | Hemşire ESI 1-2 vermiş | Acil içi kritik olay |
|---|---|---|---|
| 89 ve altı | 1.546 | %97 | %11,2 |
| 90-91 | 1.473 | %77 | %8,3 |
| 92-93 | 5.357 | %62 | %6,1 |
| 94-95 | 26.464 | %50 | %3,7 |
| 96 ve üzeri | 369.441 | %36 | %2,0 |

Geliş şekline göre:

| Geliş | Başvuru (pay) | ESI 1 | ESI 1-2 | ESI 3 | Eve taburcu | Acil içi kritik olay |
|---|---|---|---|---|---|---|
| Ambulans | 156.594 (%36,8) | %8,5 | %54 | %44 | %42 | %5,0 |
| Ayakta | 251.805 (%59,3) | %3,2 | %29 | %61 | %70 | %1,4 |

Satır bazında (şikâyet eşlemesi depodaki İngilizce metin kalıplarıyla yapıldı, yaklaşık):

| Satır | Başvuru | Tüm başvurulardaki pay | Hemşire ESI 1-2 vermiş | Acil içi kritik olay |
|---|---|---|---|---|
| K01 SpO₂ < 90 | 1.546 | %0,36 | %97 | %11,2 |
| K02 SpO₂ 90-91 | 1.473 | %0,35 | %77 | %8,3 |
| K03 solunum < 10 | 102 | %0,02 | %71 | %25,5 |
| K04 solunum ≥ 25 | 4.833 | %1,14 | %90 | %9,4 |
| K05 nabız < 50 | 2.270 | %0,53 | %71 | %12,6 |
| K06 nabız > 150 | 822 | %0,19 | %99 | %26,4 |
| K07 nabız 131-150 | 4.013 | %0,94 | %97 | %9,0 |
| K08 sistolik ≤ 90 | 3.955 | %0,93 | %91 | %22,2 |
| K09 kardiyak arrest | 751 | %0,18 | %99,7 | %73,8 |
| K10 yanıtsız | 1.264 | %0,30 | %89 | %27,2 |
| K11 solunum sıkıntısı | 770 | %0,18 | %98 | %23,7 |
| K12 kardiyak göğüs ağrısı | 2.246 | %0,53 | %85 | %4,1 |
| K13 inme belirtisi | 5.549 | %1,31 | %87 | %8,7 |
| K14 bilinç değişikliği | 10.443 | %2,46 | %81 | %10,1 |
| K15 zehirlenme | 2.399 | %0,56 | %68 | %11,9 |
| K16 delici yaralanma | 497 | %0,12 | %87 | %6,7 |
| K18 ajitasyon | 1.153 | %0,27 | %74 | %1,8 |
| K19 aort / kafa içi kanama | 3.956 | %0,93 | %98 | %9,8 |

(K17 için veride karşılık yok.)

Kural setinin tamamı:
- Yetişkin başvuruların %10,4'ü en az bir kurala takılıyor. Bunların %85'ine hemşire zaten ESI 1-2 vermiş (takılmayanlarda %34).
- ESI 3 (bizdeki sarının karşılığı) hastaların yalnız %2,6'sı kurala takılıyor. Yani kurallar sarı alanı boşaltmıyor.
- Acil içi kritik olay oranı: kurala takılanlarda %11,7, takılmayanlarda %2,0.
- Kurallar ESI 1 hastaların %60'ını, ESI 2 hastaların %15'ini, acil içi kritik olayların %41'ini yakalıyor. Formda olmayan bulgular (görünüm, stridor, deri, öykü) hemşire kararında kalıyor.
- Ambulansla gelenlerin %17'si, ayakta gelenlerin %6'sı bir kurala takılıyor.

Kural yapılmayanların verideki görünümü:
- Ağrı 9-10/10: başvuruların %14,4'ü (61.337). Bunların yalnız %27'sine ESI 1-2 verilmiş, acil içi kritik olay %1,4.
- Ambulans: yukarıdaki tablo. Tümü kırmızı olsaydı kırmızı alan tüm başvuruların üçte birinden fazlasını alırdı.
- Aday olup çıkarılan iki satır: yüz/dudak/dil şişliği (ESI 1-2 oranı %45) ve vücut ısısı ≤35,0 °C (%59). İkisi de kaynak düzeyinde zaten zayıftı (bölüm 4), veri bunu doğruladı. Bu çıkarma veriye bakıldıktan sonra yapıldı, açıkça belirtiyorum.

## 7. Demo nasıl davranmalı (site iş parçacığı için öneri)

1. Tek kural fonksiyonu. Yeni triaj formu, canlı akışla gelen hasta ve başlangıç senaryosu aynı fonksiyondan geçer.
2. Formda: ölçüt karşılandığı anda alan seçimi "Kırmızı" olur ve kırmızı bir şerit çıkar. Örnek: "Kırmızı alan ölçütü: SpO₂ %89 (%90'ın altında). Kaynak: Sağlık Bakanlığı tebliği Ek-4". Hemşire kuralı geçebilir ama gerekçe yazmak zorundadır, bu da denetim kaydına düşer (son karar klinisyende).
3. Kırmızı alan sekmesinde her hastanın yanında neden orada olduğu yazar: "Kural: ...", "Hemşire seçimi" ya da "Model uyarısından sonra yükseltildi".
4. Ambulansla gelen hasta için yeşil alan seçilemez (A01).
5. Başlangıç senaryosu:
   - Sarı kuyrukta hiçbir hasta bir kırmızı ölçütü karşılamaz. Karşılayanlar açılışta kırmızı sekmede, gerekçeleriyle görünür. Mevcut senaryolardan "Kardiyak özellikli göğüs ağrısı", "İnme belirtisi" ve "Sepsis tablosu" Tebliğ'e göre doğrudan kırmızıdır. "KOAH alevlenmesi", "Atriyal fibrilasyon" ve "Pnömoni" hastalarının bir kısmı da eşiklere takılır.
   - Gizli risk örnekleri az ve ince olmalı: en çok 2-3 hasta, uyarı yeni düşmüş gibi (bekleme 0-12 dk). Bir saat bekleyen yedi gizli risk hastası, uyarıları dikkate almayan bir servis gibi görünür.
   - Hedef süresini aşan hasta sayısı küçük kalmalı. Demo uzun süre açık kalınca herkes hedefi aşıyor. Canlı akışta muayeneye alınan hasta da canlandırılmalı.
6. Ekrana kısa açıklama: "Alanı klinisyen ve kırmızı alan ölçütleri belirler. Model sarı alan içinde sıralar ve ölçütlerin yakalamadığı riski gösterir."

İnce gizli risk örnekleri (uydurma hastalar). Hepsinde her vital kural sınırlarının içinde. v1.3 modeliyle skorladım:

| Uydurma hasta | Bulgular | Model sonucu |
|---|---|---|
| 82 K, ambulans, halsizlik + genel durum bozukluğu | SpO₂ 94, nabız 104, TA 104/58, solunum 22, ateş 37,4; son yıl 2 yatış; diüretik, antikoagülan; kalp yetmezliği, böbrek hastalığı | P1, gizli risk |
| 74 E, ayakta, melena + halsizlik | nabız 108, TA 102/60, SpO₂ 97; antikoagülan; ritim bozukluğu | P1, gizli risk |
| 68 K, ayakta, ateş + öksürük + nefes darlığı | SpO₂ 93, solunum 23, nabız 112, ateş 38,7; diyabet, KOAH | P1, gizli risk |
| 79 K, ayakta, hiperglisemi + halsizlik + bulantı | nabız 110, TA 106/60, solunum 24, SpO₂ 96; insülin; diyabet, böbrek hastalığı | P1, gizli risk |
| 77 K, ayakta, nefes darlığı + bacak şişliği | SpO₂ 93, solunum 22, nabız 98, TA 142/84; son yıl 2 yatış; kalp yetmezliği | P1, gizli risk |
| 66 E, ayakta, karın ağrısı + bulantı | nabız 106, TA 110/64, ateş 37,9, ağrı 8 | P1, gizli risk |
| 71 E, ambulans, senkop | nabız 54, TA 108/62; kalp yetmezliği | P2 (gizli risk değil) |
| 45 K, ayakta, düz göğüs ağrısı (karşılaştırma) | vitaller normal | P4 |

Gözlem (ürün ekibi için): bu örneklerde gizli risk bayrağı çoğunlukla kritik olay riskinden değil yatış olasılığından (eşik 0,845) tetikleniyor. Kritik risk %4-15 arasında. "Alanı yükselt" önerisinin metni buna göre düşünülmeli: "yatış olasılığı çok yüksek, öncelikli değerlendir" ile "kırmızıya al" aynı şey değil.

## 8. Sınırlar

- Tebliğ Ek-4'teki liste "örnek durumlar"dır, tüketici değildir. Nemli-soğuk deri, stridor, yardımcı solunum kası kullanımı, devam eden nöbet gibi bulgular formda yok. Bunlar hemşire kararında kalır.
- B ve C grubundaki satırlar Tebliğ'den daha sıkıdır. Fazla hasta kırmızıya gidebilir (güvenli yön). Örnek: bilinen KOAH hastasında SpO₂ 90-91 hedef aralıkta olabilir (NEWS2 Ölçek 2: 88-92 = 0 puan). Hemşire gerekçe yazarak kuralı geçebilir.
- Veri kontrolü ABD'de tek merkezden. "ESI 1-2 = kırmızı" yaklaşık bir eşlemedir. Türkiye verisiyle doğrulama gerekir.
- NEWS2 serviste yatan hastanın izlemi için geliştirildi, acil triyajı için değil. Burada yalnız "tek parametrede 3 puan" eşiklerinin kaynağı olarak kullanıldı.
- Bu ölçütler klinik bir seçimdir. Bir acil tıp uzmanının gözden geçirmesi gerekir. Ürün araştırma prototipidir.

## 9. Kaynaklar (hepsi açılıp okundu)

1. Sağlık Bakanlığı. Yataklı Sağlık Tesislerinde Acil Servis Hizmetlerinin Uygulama Usul ve Esasları Hakkında Tebliğ. Resmî Gazete, 13 Eylül 2022, sayı 31952. Okunan: madde 4 (triyaj tanımı), madde 8'in tamamı, Ek-4 tablosunun tamamı (ek dosyasında iki sayfa: yeşil, sarı kategori 1-2, kırmızı kategori 1-2). https://www.resmigazete.gov.tr/eskiler/2022/09/20220913-5.htm ve ekler https://www.resmigazete.gov.tr/eskiler/2022/09/20220913-5-1.pdf
2. Aynı tebliğde değişiklik. Resmî Gazete, 11 Ekim 2024, sayı 32689. Tamamı okundu. Triyaj ölçütlerini değiştirmiyor (madde 8/6'nın ilk cümlesi: ambulans girişi için ayrı banko). https://www.resmigazete.gov.tr/eskiler/2024/10/20241011-3.htm
3. Emergency Nurses Association. Emergency Severity Index Handbook, Fifth Edition, 2023. Okunan: bölüm 2 (algoritma), bölüm 3 (düzey 1), bölüm 4 (düzey 2, karar noktası B), bölüm 6 (vital bulgular, karar noktası D). PDF'in metin dökümünden okundu, şekillerin metni dökümde bozuk çıkıyor. https://media.emscimprovement.center/documents/Emergency_Severity_Index_Handbook.pdf
4. Royal College of Physicians. National Early Warning Score (NEWS) 2, 2017. Okunan: Chart 1 (puan tablosu, tamamı), Chart 2 (eşikler ve tetikleyiciler), nihai raporda tek kırmızı puan, toplam puan yanıtları ve SpO₂ Ölçek 2 bölümleri. https://www.rcp.ac.uk/resources/national-early-warning-score-news-2/
5. Ontario Ministry of Health and Long-Term Care. Prehospital CTAS Field Reference Guide, v1.0. Okunan: yetişkin birinci derece düzenleyiciler (SpO₂, hemodinami, bilinç, ateş). https://lhsc.on.ca/media/2905/download
6. MIMIC-IV-ED v2.2 (PhysioNet). Yalnız bölüm 6'daki toplu sayılar için.
