// Firebase web uygulaması yapılandırması.
// Firebase konsolu → Project settings → Your apps → Web (</>) → "firebaseConfig" değerlerini buraya yapıştırın.
// Bu değerler gizli değildir (her web sitesinde tarayıcıya gönderilir); güvenlik, Firebase Authentication
// ve sunucudaki belirteç doğrulamasıyla sağlanır.
// apiKey "BURAYA" ile başladığı sürece site "önizleme modunda" çalışır: oturum kapalı, demo herkese açık (yalnız yerel deneme için).
window.FIREBASE_CONFIG = {
  apiKey: "BURAYA_API_KEY",
  authDomain: "PROJE-KIMLIGI.firebaseapp.com",
  projectId: "PROJE-KIMLIGI",
  appId: "BURAYA_APP_ID",
};
