# Bilimsel iz: veriden bulguya, adım adım

Bu belge, çalışmanın sekiz adımını ve her adımın kanıtının depoda nerede durduğunu gösterir.
İyi giden şeyler kadar, planımızdan saptığımız ve zayıf kaldığımız yerleri de yazar.
Buradaki her sayı `docs/model_card_triage_v1.json` dosyasından gelir ve
`python scripts/tutarlilik_kontrolu.py` komutuyla yeniden sınanabilir.

Kısaltmalar: **ESI**, ABD'de kullanılan beş basamaklı triaj seviyesidir (1 en acil). ESI 3, Türkiye'deki sarı alana
en yakın gruptur. **AUROC**, modelin olay yaşayan hastayı yaşamayandan ayırt etme başarısıdır (0,5 yazı tura, 1,0 kusursuz).
**GA**, %95 güven aralığıdır.

## Tek cümleyle hipotez

> Triaj anında bilinen bilgilerle, triaj seviyesini (ESI) hiç kullanmadan kurulan bir model, **aynı triaj seviyesindeki**
> (ESI 3, sarı alan) hastaları kritik olay riskine göre sıralayabilir; böylece sırada bekleyen "gizli yüksek riskli" hasta öne alınabilir.

Hipotez yanlışlanabilir: ESI 3 içinde AUROC 0,5'e yakın çıksaydı ya da uyarı alan hastalarla almayanların kritik olay oranı
aynı olsaydı hipotez çürümüş olurdu.

**Üç ana sayı (test seti, modelin eğitimde görmediği 102.248 başvuru):**

| # | Bulgu | Sayı |
|---|---|---|
| 1 | Yalnız ESI 3 hastaları içinde kritik olayı ayırt etme (bu grupta ESI herkes için aynı olduğundan tek başına 0,5 verir) | AUROC **0,813** (GA 0,800 ile 0,827; 53.812 başvuru, 969 kritik olay) |
| 2 | Gizli yüksek risk uyarısı ESI 3 hastalarının %6,8'ine çıkar; bu hastalarda kritik olay oranı uyarı almayanların yaklaşık 6 katıdır | **%8,0**'a karşı %1,35; ESI 3'teki kritik olayların %30'u bu küçük grupta |
| 3 | 50 kişilik sarı alan kuyruğu benzetiminde kritik hastanın ortanca sırası | rastgele sırada 25., model sırasında **7.** |

Tüm test setinde kritik olay AUROC 0,899 (GA 0,896 ile 0,903), yatış AUROC 0,862 (GA 0,860 ile 0,864).

## Sekiz adım ve kanıtları

| Adım | Ne yaptık | Kanıt nerede |
|---|---|---|
| 1. Veriyi tanı | 6 tablo, 425.087 başvuru, 205.504 hasta tarandı; eksik oranları, imkânsız değerler, tanım tutarsızlıkları not edildi | `docs/analiz/mimic-iv-ed-veri-taramasi.md`, `scripts/pilot_ed/01_sema_eksik.py`, `02_dagilimlar.py` |
| 2. Literatüre katkı yapan hipotez | Sekiz yön listelendi, dört ölçütle puanlandı, ikisi birleştirilerek tek hipotez seçildi | `docs/hipotez_yonleri.md` (H2), `docs/analiz/hipotez-siralamasi.md` (H-A, H-C, H-D) |
| 3. Makul ve yapılabilir mi | Pilot denemeler, karıştırıcılar ve sızıntı denetimi; örneklem büyüklüğü | `scripts/pilot_ed/03_pilot_testler.py`, `04_sizinti_kontrolu.py`; aşağıda "Makul mü, yapılabilir mi" |
| 4. Plan, resmî sayılarla karşılaştırma, bağımsız yeniden hesap | Model planı; plandan sapmalar; yayımlanmış sayılarla karşılaştırma; toplu sayılardan ikinci yoldan hesap | `docs/triage_model_plani.md`; aşağıda "Plan ve yapılan", "Resmî ve yayımlanmış sayılarla karşılaştırma"; `scripts/tutarlilik_kontrolu.py` |
| 5. Yorum | Bulgunun ne anlama geldiği ve ne anlama gelmediği | Aşağıda "Yorum" ve "Kendi itirazlarımız" |
| 6. Emsal ve özgünlük | Aynı veriyle yapılmış çalışmalar okundu; neyin yeni olmadığı açıkça yazıldı | Aşağıda "Emsal ve özgünlük", "Kaynakça" |
| 7. Tek sayfa poster | Hocanın biçimine göre | `docs/poster/triaige_poster.pdf`; sunum: `docs/sunum/triaige_sunum.pptx` |
| 8. Alana uygun figürler | Orman grafiği ve kalibrasyon grafiği, toplu sayılardan kodla çizilir | `docs/figurler/`, `scripts/figurler.py` |

## Makul mü, yapılabilir mi

- **Örneklem:** Test setinde 7.736 kritik olay ve 50.241 yatış var. En dar ana analizde (yalnız ESI 3) 969 kritik olay bulunuyor.
- **Sonuç tanımı döngüsel değil:** Kritik olay, hemşirenin triaj kararından bağımsız kayıtlarla tanımlandı: gelişten sonraki 12 saat içinde
  yoğun bakım yatışı, acildeki kalış sırasında vazopresör/inotrop, entübasyon ilacı ya da resüsitasyon ilacı verilmesi, ya da 24 saat içinde ölüm.
  ESI 1 olmak hedefe bilerek eklenmedi; eklenseydi model hemşireyi taklit etmeyi öğrenirdi. Seçeneklerin tartışması: `docs/urun_triage_oncelik.md`.
- **Karıştırıcılar:** Bu bir tahmin çalışmasıdır, nedensellik iddiası yoktur. Yine de yanıltabilecek iki şey denetlendi.
  (a) Evde kullanılan ilaç listesi yatan hastalarda daha sık doldurulmuş (%83'e karşı %66); bu, sonucu bilen bir kaydın modele sızması demektir.
  Model, başvuru sırasındaki ilaç listesini kullanmaz; yalnız önceki başvurulardan bilinen geçmişi kullanır.
  (b) Irk, sigorta ve acil doluluğu modele girmez.
- **Sızıntı denetimi:** Etiketler karıştırılıp model yeniden eğitildiğinde AUROC 0,51'e düşer (beklenen 0,5).
- **Aynı hasta iki tarafta yok:** Eğitim, kalibrasyon ve test hasta bazında ayrıldı (269.489 / 41.485 / 102.248 başvuru).
- **Zamana dayanıklılık:** 2016 ve öncesiyle eğitilip 2018 ve sonrasında sınandığında kritik olay AUROC 0,893, yatış 0,862.

## Plan ve yapılan: nerede saptık

Plan belgesi `docs/triage_model_plani.md` dosyasıdır. Dürüst zaman çizelgesi şöyle (12 Aralık 2026, İstanbul saati):

| Saat | Ne oldu | Kayıt |
|---|---|---|
| 12:01 | İlk hipotez yönleri depoya girdi (H2: ESI 3'te şok indeksi yüksek hastalar ESI 2'ye yakın mı) | `5e48c98` |
| 13:47 | Ürün ve modelin ilk sürümü (v1) | `30f483e` |
| 14:23, 14:47, 15:29 | v1.1, v1.2, v1.3 | `1340292`, `f821211`, `e0f4de8` |
| 16:10 | Veri taraması ve hipotez sıralaması raporları depoya girdi | `29a47e4` |
| 20:11 | Model planı ve pilot betikleri depoya girdi | `f884184` |

**Plan belgesi depoya sonuçlardan sonra girdi.** Plan, modelden önce başka bir çalışma alanında yazıldı (belgenin kendi tarihi 12 Aralık 2026),
ama bunun depoda zaman damgalı bir kanıtı yok. Bu yüzden çalışmayı "ön kayıtlı" diye sunmuyoruz. Pilot ile son model de aynı gün içinde yapıldı.

| # | Planda yazan | Yapılan | Sonuca etkisi |
|---|---|---|---|
| 1 | Birincil sonuç yatış, ikincil sonuç kritik olay | Üründe öncelik puanı kritik olaya %70, yatışa %30 ağırlık verir; ana anlatı kritik olaya kaydı | İki sonucun sayıları da eksiksiz raporlanır. Yatış için hedef (AUROC en az 0,82) tutuldu: 0,862 |
| 2 | Ayar seçimi: hasta gruplu 5 katlı çapraz doğrulama | Tek bir iç doğrulama ayrımı (eğitim hastalarının %12'si) ve 3 seçenekli küçük bir ayar listesi | Ayar seçimi daha az kararlı olabilir; test setine dokunmadan yapıldı |
| 3 | Test seti yalnız bir kez, en sonda açılır | Test seti dört sürümde de ölçüldü (kritik AUROC 0,869, 0,894, 0,897, 0,899) | Son iki adımın kazancı (0,005) test setine bakılarak seçilmiş olabilir; iyimser sapma riski küçük ama sıfır değil. "Bir kez açıldı" ifadesi belgelerden kaldırıldı |
| 4 | ESI ile karşılaştırma DeLong sınamasıyla | Eşleştirilmiş bootstrap (500 yineleme) | Aynı soruya yanıt veren başka bir yöntem; fark +0,095 (GA 0,090 ile 0,100) |
| 5 | Güven aralıkları 1.000 yinelemeli bootstrap | Yapıldı; ancak yeniden örnekleme başvuru düzeyinde, hasta düzeyinde değil | Aynı hastanın tekrar başvuruları nedeniyle aralıklar biraz dar olabilir |
| 6 | Ana model lojistik regresyondan en az 0,01 iyi değilse basit olan seçilir | Kazanç: kritik olayda 0,0102, yatışta 0,0153 | Kritik olayda sınırın tam üstünde. Lojistik regresyon ciddi bir seçenek olarak duruyor |
| 7 | Adalet: alt gruplar arasında AUROC farkı en çok 0,03 | Birkaç karşılaştırmada aşılıyor (aşağıdaki tablo) | Önceki belgede "bir karşılaştırmada" yazıyordu; düzeltildi |
| 8 | Kalibrasyon: beklenen/gözlenen oranı 0,9 ile 1,1 arası, her alt grupta | Tüm testte 0,99. Yalnız ESI 3 içinde 1,56 çıktı (model riski fazla tahmin ediyordu) | Kalibrasyon setinin ESI 3 hastalarıyla iki parametreli düzeltme eklendi; sonrası 1,04. Bu düzeltme plandan sonra eklendi |
| 9 | Pilot ile son test ayrı | Pilot, bütün veriyi kendi %75/%25 ayrımıyla kullandı | Son test setindeki hastaların bir kısmı pilot sırasında görülmüştü; özellik seçimi bundan etkilenmiş olabilir |
| 10 | Ekranda triaj renkleri kullanılmaz; yalnız gizli risk uyarısı akışı keser | Yeni tasarımda P1 ile P4 düzeyleri renklidir; uyarılar akışı kesmeyen ayrı bir "Uyarılar" alanındadır | Tasarım kararı; hemşirelerle kullanılabilirlik denemesi yapılmadı |
| 11 | Triaj süresine en çok 10 saniye ek yük | Ölçülmedi | Açık soru |
| 12 | Pilotta yatış tanımı | Üründe yatış tanımı genişletildi (servis ya da yoğun bakıma yatış veya sevk) | ESI 3'te yatış oranı pilotta %27, üründe %37; pilot ve ürün sayıları doğrudan karşılaştırılamaz |

**Alt gruplarda kritik olay AUROC (test seti).** Planın 0,03 hedefini aşan farklar:

| Kırılım | En düşük | En yüksek | Fark |
|---|---|---|---|
| Köken (veri setindeki kayıt) | Hispanik 0,877 | Diğer ya da bilinmiyor 0,944 | 0,067 |
| Köken, "diğer ya da bilinmiyor" hariç | Hispanik 0,877 | Asyalı 0,911 | 0,034 |
| Yaş | 80 ve üstü 0,851 | 18 ile 44 arası 0,909 | 0,058 |
| İlaç geçmişi kaydı | Var 0,870 | Yok 0,913 | 0,043 |
| Son bir yılda başvuru | Var 0,876 | Yok 0,913 | 0,036 |
| Geliş şekli | Ayakta 0,861 | Diğer 0,895 | 0,035 |
| Cinsiyet | Erkek 0,892 | Kadın 0,904 | 0,011 (hedef içinde) |

Model, yaşlı hastalarda ve daha önce başvurusu olan hastalarda belirgin biçimde daha zayıf ayırt ediyor. Bu grupların tamamı Figür A'da görülür.

## Resmî ve yayımlanmış sayılarla karşılaştırma

Kendi sayılarımızı iki dış kaynakla yan yana koyduk: veri setinin PhysioNet'teki resmî sayfası ve aynı veriyle yapılmış en bilinen
karşılaştırma çalışması (Xie ve ark. 2022, tam metni okundu).

| Ölçü | Bu çalışma | Dış kaynak | Değerlendirme |
|---|---|---|---|
| Başvuru sayısı | 425.087 | PhysioNet sayfası: "yaklaşık 425.000" (sürüm 2.2) | Uyumlu |
| ESI dağılımı (1, 2, 3, 4, 5) | %5,7, %33,3, %53,8, %6,8, %0,3 | Xie 2022: %5,7, %33,3, %53,8, %6,8, %0,3 | Aynı |
| Kadın oranı | %54,1 | Xie 2022: %54,3 | Uyumlu |
| Yatış oranı | %49,1 | Xie 2022: %47,3 | Yakın; tanımımız sevki de sayar |
| 12 saatte yoğun bakım (bizde kritik olayın bir bileşeni) | %6,0 | Xie 2022: %5,9 (12 saatte yoğun bakım ya da hastanede ölüm) | Yakın |
| Kritik olay oranı (bizim tanım) | %7,6 | Xie 2022: %5,9 | Farklı tanım: bizimki acildeki kritik ilaçları ve 24 saatte ölümü de sayar |
| Yalnız ESI ile kritik olay AUROC | 0,797 | Xie 2022: 0,804 | Yakın |
| Yalnız ESI ile yatış AUROC | 0,709 | Xie 2022: 0,711 | Yakın |
| Model, kritik olay AUROC | 0,899 | Xie 2022: 0,880 (gradient boosting) | **Doğrudan karşılaştırılamaz**, aşağıya bakınız |
| Model, yatış AUROC | 0,862 | Xie 2022: 0,819 (gradient boosting) | **Doğrudan karşılaştırılamaz** |

Taban sayılarının (başvuru sayısı, ESI dağılımı, yalnız ESI'nin başarısı) yayımlanmış değerlerle örtüşmesi, veri hattımızın veriyi doğru
okuduğunu gösterir. Model AUROC değerlerimizin Xie 2022'den yüksek olması ise "daha iyi model" diye okunmamalıdır: sonuç tanımı,
veri sürümü, kullanılan değişkenler (biz önceki tanıları ve yaşı da kullanıyoruz; onlar ESI'yi de kullanıyor) ve ayırma biçimi
(biz hasta bazlı, onlar başvuru bazlı) farklıdır.

## Bağımsız yeniden hesap: ne yapıldı, ne yapılmadı

**Yapılan.** `scripts/tutarlilik_kontrolu.py`, eğitim kodunu kullanmadan, yalnız model kartındaki toplu sayılardan 39 sınama yapar:
alt grup toplamları tüm teste eşit mi, kalibrasyon dilimlerinden olay sayısı ve beklenen/gözlenen oranı yeniden çıkıyor mu,
P1 ile P4 düzeyleri ESI 3 hastalarına toplanıyor mu, bootstrap güven aralığı kapalı formüllü Hanley ve McNeil (1982) aralığıyla uyuşuyor mu.
Hepsi geçti. Örnek: kritik olay AUROC için bootstrap aralığı 0,8958 ile 0,9030; formülle 0,8946 ile 0,9040.

**Bu denetimin yakaladığı bir şey.** Belgelerde "model 0,899, yalnız ESI 0,797" yan yana yazıyordu ve fark 0,103 gibi görünüyordu.
Oysa bildirilen fark +0,095. Nedeni: ESI kaydı olmayan başvurular (triaj tablosunun yaklaşık %1,6'sı) ESI hesabına giremez;
0,797 ve +0,095 yalnız ESI kaydı olan başvurularda hesaplanmıştır. Aynı başvurularda modelin AUROC değeri yaklaşık 0,89'dur.
Doğru karşılaştırma budur: **aynı hastalarda model yaklaşık 0,89, ESI 0,797, fark +0,095 (GA 0,090 ile 0,100).**
Belgeler ve Figür A buna göre düzeltildi.

**Servis yolu (12 Aralık, gerçek model v1.3 ile).** `scripts/servis_yolu_kontrolu.py`, sitenin kullandığı API ile modelin doğrudan skorlamasını 300 uydurma hastada karşılaştırır: farklı sonuç 0. Ortalama kritik risk düzeylere göre sıralı (P1 %11,1, P2 %4,5, P3 %1,1, P4 %0,35); vitaller kötüleşince risk artıyor (%0,6'dan %15,5'e). Bu, eğitimde ölçülen modelin canlıda aynı biçimde çalıştığını gösterir; başarı ölçümü değildir.

**Yapılmayan.** Ham veriden, başka bir kişi ya da başka bir yazılımla ikinci bir yeniden hesaplama yapılmadı.
Model kartına bir sayı baştan yanlış yazıldıysa bu denetim onu yakalayamaz. Ham veriye erişimi olan biri
`triage/build_dataset.py` ve `triage/train.py` ile bütün sayıları yeniden üretebilir (yaklaşık 18 dakika); bu, yapılması gereken bir sonraki adımdır.
Teslimden önceki son gece yeni bir ham veri analizi bilerek yapılmadı: sonuçları gördükten sonra eklenen analiz, seçerek raporlama riskini artırır.

## Yorum

- **Ne gösterdik:** Triaj anındaki bilgiler, hemşirenin verdiği triaj seviyesinin taşımadığı ek bilgi taşıyor. Aynı seviyedeki (ESI 3)
  hastalar arasında bile kritik olay riski yaklaşık 25 kat ayrışıyor (P4'te %0,3, P1'de %8,0).
- **Ne göstermedik:** Modelin kullanılmasının hasta sonuçlarını iyileştirdiğini göstermedik. Kuyruk benzetimi 50 hastanın aynı anda
  beklediğini ve sıranın yalnız modele göre kurulduğunu varsayar; gerçek acil serviste hastalar farklı zamanlarda gelir ve hemşire zaten yeniden değerlendirir.
- **Kaçırılanlar:** ESI 3'teki kritik olayların yaklaşık %72'si P1 ve P2 düzeylerindedir (hastaların %24'ü). Yaklaşık %7'si en düşük
  öncelik olan P4'e düşer (969 olayın yaklaşık 64'ü). Düşük puan, hastanın güvende olduğu anlamına gelmez; bu yüzden üründe bekleme süresi
  aşıldıkça öncelik yükselir ve model hiçbir hastanın triaj seviyesini düşürmez.
- **Uyarı kesinliği:** Gizli risk uyarısı alan 100 hastanın yaklaşık 8'i kritik olay yaşar, 87'si yatırılır. Uyarı "bu hasta kritik" demez,
  "bu hasta ESI 2 hastaları kadar riskli görünüyor" der.
- **Kalibrasyon:** Tüm testte tahmin edilen ile gözlenen oran örtüşür (Figür B). ESI 3 içinde ek düzeltme gerekti (yukarıda 8. satır).

## Emsal ve özgünlük

Aşağıdaki kaynakların hepsi bu çalışma sırasında açılıp okundu. Her birinin yanında tam metnin mi özetin mi okunduğu yazar.
Arama PubMed'de iki sorguyla yapıldı ("MIMIC-IV-ED triage machine learning", "Emergency Severity Index level 3 machine learning risk stratification").

**Yeni olmayanlar:**

- Aynı veri setinde yatış ve kritik sonucu makine öğrenmesiyle tahmin etmek yeni değildir (Xie ve ark. 2022).
- Triaj bilgileriyle kritik bakım ve yatış tahmini, başka bir ABD verisinde (NHAMCS) daha önce yapılmıştır (Raita ve ark. 2019).
- ESI kullanmayan triaj modeli de yeni değildir (Jung ve ark. 2026). Bu çalışma ayrıca önemli bir uyarı yapar: AUROC 0,80 dolayında olan
  varsayılan modeller yüksek riskli hastaların %1'inden azını yakalayabiliyor. Biz de bu yüzden yalnız AUROC değil, uyarı bütçesi içinde yakalama oranını raporluyoruz.
- Aynı veride zamana göre ayrılmış doğrulama da yapılmıştır (Şakiroğlu ve Çolak 2026).

**Bu çalışmanın eklediği (taradığımız kadarıyla):**

1. Soru "hastanın triaj seviyesi ne olmalı" değil, "aynı seviyedeki hastalardan hangisine önce bakılmalı" sorusudur. Sonuçlar yalnız ESI 3 içinde ayrıca raporlanır.
2. Gizli yüksek risk uyarısı bir uyarı bütçesiyle (ESI 3 hastalarının en çok %10'u) tanımlanır ve bu bütçe içinde ne kadar olay yakaladığı verilir.
3. Sonuç tanımı, triaj kararından bağımsız nesnel kayıtlara (acilde verilen kritik ilaçlar) dayanan bir bileşen içerir.
4. Kalibre edilmiş olasılıklar, bekleme süresiyle yükselen öncelik ve gerekçeleri gösteren, çalışan bir kuyruk ekranı.

**Özgünlük iddiasının sınırı:** Tarama iki PubMed sorgusuyla sınırlıdır. Ön baskı sunucularında (medRxiv, arXiv) anahtar sözcükle arama
yapılamadı. ESI 3 içinde yeniden sıralamayı aynı veride yapan bir çalışmaya rastlamadık, ama "ilk" olduğumuzu ileri sürmüyoruz.

## Kırmızı alan kural katmanı (modelden ayrı)

Hastanın alanını model seçmez. Kırmızı alan ölçütleri (19 satır ve "ambulansla gelen yeşile alınamaz" kuralı) yayımlanmış kaynaklardan
alındı: Sağlık Bakanlığı acil servis tebliği (2022) Ek-4, ESI El Kitabı 5. baskı, NEWS2 ve CTAS. Eşikler veriden seçilmedi; veri yalnız
ölçütler seçildikten sonra betimsel kontrol için kullanıldı. Ayrıntı, her satırın kaynağı ve veri kontrolü: [`kirmizi_alan_olcutleri.md`](kirmizi_alan_olcutleri.md).

- Kurallara takılan yetişkin başvurular %10,4; bunların %85'ine hemşire zaten ESI 1-2 vermiş. ESI 3 hastalarının yalnız %2,6'sı kurala takılıyor, yani kurallar sarı alanı boşaltmıyor.
- Kurallar acil içi kritik olayların yaklaşık %41'ini yakalıyor. Geri kalanı hemşire kararı ve modelin sarı alan içindeki sıralaması içindir.
- Tek bir eşik veriye bakıldıktan sonra değişti: iki aday satır (yüz/dudak/dil şişliği, vücut ısısı 35 °C ve altı) çıkarıldı. Bunu açıkça yazıyoruz.

## Kendi itirazlarımız

Çalışmaya en sert bakan bir hakemin soracağını düşündüğümüz sorular ve dürüst yanıtlarımız:

| İtiraz | Yanıt |
|---|---|
| Tek merkez, ABD verisi. Türkiye'de çalışır mı? | Bilmiyoruz. Dış doğrulama yapılmadı. Sarı alan ile ESI 3 eşleştirmesi bir varsayımdır. Türkiye verisiyle yeniden kalibrasyon şarttır |
| Test setine dört kez baktınız | Evet. Yukarıda 3. satırda yazılı. Zamana göre ayrılmış doğrulama (0,893) bu riski azaltır ama o da aynı gün yapıldı |
| Plan sonuçlardan önce yazıldı mı? | Depoda bunun kanıtı yok; plan dosyası depoya sonuçlardan sonra girdi |
| Lojistik regresyon neredeyse aynı (0,889). Neden karmaşık model? | Kazanç küçük (0,010). Kendi kuralımızın sınırında. Daha basit model savunulabilir bir seçimdir |
| Yaşlılarda ve sık başvuranlarda model daha zayıf | Doğru (0,851 ve 0,876). Bunlar tam da gizli riskin önemli olduğu gruplar; ürünün en zayıf yanı bu |
| Kritik olay tanımı ilaç kaydına dayanıyor; ilaç başka nedenle verilmiş olabilir | Olabilir. Veri setinin resmî sayfası da girişimlerin açık biçimde belgelenmediğini söyler. Tanımın bileşenleri ayrı ayrı raporlandı |
| Güven aralıklarınız dar | Yeniden örnekleme başvuru düzeyindedir; hasta düzeyinde yapılsa biraz genişler |
| Klinik fayda kanıtı yok | Yok. Bu bir araştırma prototipidir; klinik kullanım için onaylı değildir |

## Sınırlılıklar

- Kırmızı alan ölçütleri klinik bir seçimdir ve bir acil tıp uzmanınca gözden geçirilmedi. B ve C grubu satırlar tebliğden daha sıkıdır (fazla hasta kırmızıya gidebilir; güvenli yön). Veri kontrolündeki "ESI 1-2 = kırmızı" eşlemesi yaklaşıktır.
- Tek merkez (Boston, 2011 ile 2019 arası), geriye dönük, yalnız yetişkin.
- Dış doğrulama, ileriye dönük deneme ve hemşirelerle kullanılabilirlik denemesi yapılmadı.
- Bütün çalışma (veri taraması, pilot, plan, dört model sürümü) tek bir günde yapıldı.
- Ham veriden bağımsız ikinci bir yeniden hesaplama yapılmadı.
- Veri setinde hastane dışı ölümler ve bilinç düzeyi (GKS) yok.
- **Verinin işlendiği yer:** Analizler ve model eğitimi, PhysioNet erişimi olan proje sahibinin veri dosyalarını yüklediği Claude çalışma alanında
  çalıştırıldı. Depoya, siteye ve belgelere hasta satırı ya da eğitilmiş model girmedi; yalnız toplu sayılar paylaşıldı ve 10'dan küçük hücreler gizlendi.
  PhysioNet'in 24 Eylül 2025 tarihli duyurusu, çevrim içi yapay zekâ servisleriyle çalışırken verinin saklanmamasını, model eğitiminde
  kullanılmamasını ve insan incelemesine açılmamasını ister, yerel çalışmayı önerir ve uyumun sorumluluğunu araştırmacıya verir.
  Bu koşulların sağlandığı bu çalışmada ayrıca belgelenmedi. Sonraki aşamada analiz hattının araştırmacının kendi bilgisayarında çalıştırılması gerekir.

## Yapay zekâ kullanımı ve yazarlık

- **Ekip (HSV Grup 2):** Ahmad Omar MUKHTAR, Zekeriyya Esad GEZEN, Muhammed KANAL, Abdullah KARA, İbrahim Talha KELEŞ.
- Kod, analizler, belgeler, figürler ve web sitesi Claude (Anthropic) ile birlikte üretildi. Bu, yarışmanın çalışma biçimidir.
- **İnsan kararları:** Hangi hipotezin seçileceği, 72 saatlik geri dönüş modelinin çıkarılması, modelin ESI kullanmaması
  (Türkiye'de ESI olmadığı için), ürünün merkezine canlı öncelik kuyruğunun konması ve verinin kullanımına ilişkin kararlar proje sahibine aittir (`DEVIR.md`, bölüm 2).
- **Sorumluluk:** İçeriğin doğruluğundan proje ekibi sorumludur. Claude yazar olarak gösterilmez.
- Yukarıdaki kaynakların okunması ve özetlenmesi Claude ile yapıldı; kaynakçaya yalnız açılıp okunan kaynaklar alındı.

## Kaynakça

Yalnız bu çalışma sırasında açılıp okunan kaynaklar. Makale bilgileri PubMed kayıtlarına göredir.

1. Xie F, Zhou J, Lee JW, Tan M, Li S, Rajnthern LS, Chee ML, Chakraborty B, Wong AI, Dagan A, Ong MEH, Gao F, Liu N.
   Benchmarking emergency department prediction models with machine learning and public electronic health records.
   Sci Data. 2022;9(1):658. https://doi.org/10.1038/s41597-022-01782-9 (tam metin okundu)
2. Raita Y, Goto T, Faridi MK, Brown DFM, Camargo CA, Hasegawa K. Emergency department triage prediction of clinical outcomes
   using machine learning models. Crit Care. 2019;23(1):64. https://doi.org/10.1186/s13054-019-2351-7 (özet okundu)
3. Jung JW, Souihi S, Heidet M, In HP. Exposing and addressing the clinical safety gap in ESI-free emergency department triage:
   Imbalance-aware, interpretable deep learning. Int J Med Inform. 2026;222:106682. https://doi.org/10.1016/j.ijmedinf.2026.106682 (özet okundu)
4. Şakiroğlu F, Çolak C. Dynamic Prediction of Emergency Department Admissions Using Explainable Artificial Intelligence:
   A Large-Scale Temporal Validation Study. J Clin Med. 2026;15(21). https://doi.org/10.3390/jcm15218694 (özet okundu)
5. Hanley JA, McNeil BJ. The meaning and use of the area under a receiver operating characteristic (ROC) curve.
   Radiology. 1982;143(1):29-36. https://doi.org/10.1148/radiology.143.1.7063747 (özet okundu; Figür A'daki yaklaşık aralıkların formülü)
6. Johnson A, Bulgarelli L, Pollard T, Celi LA, Mark R, Horng S. MIMIC-IV-ED (version 2.2). PhysioNet. 2023.
   https://doi.org/10.13026/5ntk-km72 (veri setinin resmî sayfası okundu)
7. PhysioNet. Use of MIMIC Data with Large Language Models and Online Services. 24 Eylül 2025.
   https://physionet.org/news/post/llm-responsible-use/ (duyuru okundu)

Plan belgesinde (`docs/triage_model_plani.md`) ve hipotez sıralamasında geçen diğer bağlantılar o belgeler yazılırken kullanılmıştır;
bu çalışma sırasında yeniden açılmadıkları için buradaki kaynakçaya alınmadılar.
