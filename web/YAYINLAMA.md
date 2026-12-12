# Siteyi Firebase'de yayınlama

Site iki parçadan oluşur:

| Parça | Nerede çalışır | İçerik |
|---|---|---|
| Tanıtım sitesi + demo arayüzü | **Firebase Hosting** | `web/public/` (ana sayfa, ürün hakkında, giriş, yasal sayfalar, `/demo/`) |
| Model sunucusu (API) | **Cloud Run** (`triaj-api`, `europe-west1`) | `app/server.py` + model paketi. Hosting, `/api/**` isteklerini buraya yönlendirir |

Oturum **Firebase Authentication** (e-posta/şifre ve Google) ile açılır. Demo sayfası girişsiz açılmaz, API de her istekte
Firebase kimlik belirtecini doğrular. Her kullanıcının demo kuyruğu ayrıdır, yalnızca bellekte tutulur ve 2 saat sonra silinir.
Veritabanına hiçbir şey yazılmaz.

## 0. Bir kez: hazırlık

1. Firebase konsolunda proje açın, **Blaze** planına geçin ve bütçe uyarısı kurun.
2. *Authentication → Sign-in method*: **Email/Password** ve **Google**'ı açın.
   *Authentication → Settings → Authorized domains* listesine **`triaige.web.app`** ekleyin (proje kimlikli adresler varsayılan olarak vardır).
3. *Project settings → Your apps → Web (</>)* ile bir web uygulaması ekleyin. Çıkan değerleri
   `web/public/assets/firebase-config.js` dosyasına yapıştırın.
4. `web/.firebaserc` içindeki `triaige-90244` yerine proje kimliğinizi yazın.
5. Bilgisayarınıza kurun: [Node.js](https://nodejs.org), [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), sonra:

```bash
npm install -g firebase-tools
firebase login
gcloud auth login
gcloud config set project triaige-90244
```

## 1. Model sunucusunu yayınla (Cloud Run)

Model paketi depoda yoktur (PhysioNet lisansı). Proje klasöründeki `urun/model_triage_v1_3/` içindeki
`bundle.joblib` ve `model_card.json` dosyalarını deponun içinde `models/triage_v1_3/` klasörüne kopyalayın. Sonra deponun kök klasöründe:

```bash
gcloud run deploy triaj-api \
  --source . \
  --region europe-west1 \
  --allow-unauthenticated \
  --max-instances 1 --min-instances 0 \
  --memory 1Gi --cpu 1 \
  --set-env-vars REQUIRE_AUTH=1,FIREBASE_PROJECT=triaige-90244
```

- `--allow-unauthenticated`: Cloud Run'ın kendi kapısı açık kalır; kimlik denetimini uygulama Firebase belirteciyle yapar.
- `--max-instances 1`: demo kuyrukları bellekte tutulduğu için tek kopya çalışmalı. Bu, maliyeti de sınırlar.
- `.gcloudignore` yalnızca gerekli dosyaları yükler; ham veri veya başka dosya gitmez. Model paketi yalnızca sizin projenizdeki
  gizli derleme deposunda ve imajda bulunur, dışarıdan indirilemez.
- İlk derleme 5–10 dakika sürebilir. Bittiğinde `.../api/health` adresi `{"durum":"ok"}` döner.

## 2. Siteyi yayınla (Hosting)

```bash
cd web
npm install
npm run build        # Firebase oturum paketini ve /demo sayfasını üretir
firebase deploy --only hosting
```

Komut bittiğinde site `https://triaige-90244.web.app` adresinde açılır.

## Spark (ücretsiz) planda yalnızca tanıtım sitesi

Cloud Run, Blaze planı ister. Blaze'e geçmeden önce siteyi `/api` yönlendirmesi olmadan yayınlamak için:

```bash
firebase hosting:sites:create triaige --project triaige-90244   # bir kez
firebase deploy --only hosting --config firebase.spark.json
```

Bu durumda demo sayfası açılır ama "Demo sunucusu henüz yayında değil" mesajı gösterir. Blaze'e geçip 1. adımı yaptıktan
sonra normal `firebase deploy --only hosting` komutuyla yeniden yayınlayın.

## 3. Yayından önce kontrol listesi

- [ ] `kvkk.html`, `gizlilik.html`, `cerez.html`, `kosullar.html` içindeki köşeli parantezli alanlar dolduruldu, metinler hukukçuya gösterildi
- [ ] Taslak uyarısı (`<div class="draft">`) yasal sayfalardan kaldırıldı
- [ ] `hakkinda.html` içindeki iletişim adresi gerçek adresle değiştirildi
- [ ] Yurt dışına aktarım dayanağı (KVKK m.9) teyit edildi
- [ ] PhysioNet lisans koşulları, MIMIC'ten türetilmiş bir modelin sunucuda çalıştırılması açısından bir kez daha kontrol edildi
- [ ] Yeni hesapla kayıt, giriş, şifre sıfırlama, Google girişi ve çıkış denendi
- [ ] Girişsiz `/demo/` açılınca giriş sayfasına yönlendirdiği, girişsiz `/api/queue` isteğinin 401 döndüğü görüldü

## Yerelde önizleme (oturum kapalı)

```bash
cd web && npm install && npm run build
TRIAGE_MODEL=/yol/model_triage_v1_3 python3 dev_server.py   # http://localhost:8080
```

`firebase-config.js` doldurulmadığı sürece site "önizleme modunda" çalışır: oturum kapalıdır ve demo girişsiz açılır.

## Maliyet

Hosting ve Authentication bu ölçekte ücretsiz kotada kalır. Cloud Run, istek yokken sıfıra iner; küçük bir demo için aylık
maliyet genellikle birkaç dolardır. Derleme imajları Artifact Registry'de az miktarda depolama ücreti doğurabilir.
