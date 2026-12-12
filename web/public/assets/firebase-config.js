// Firebase web uygulaması yapılandırması.
// Firebase konsolu → Project settings → Your apps → Web (</>) → "firebaseConfig" değerlerini buraya yapıştırın.
// Bu değerler gizli değildir (her web sitesinde tarayıcıya gönderilir); güvenlik, Firebase Authentication
// ve sunucudaki belirteç doğrulamasıyla sağlanır.
// apiKey "BURAYA" ile başladığı sürece site "önizleme modunda" çalışır: oturum kapalı, demo herkese açık (yalnız yerel deneme için).
window.FIREBASE_CONFIG = {
  apiKey: "AIzaSyDTTOijyny1CSq96WRRxqQqboAcBAB63Vw",
  authDomain: "triaige-90244.firebaseapp.com",
  projectId: "triaige-90244",
  appId: "1:817662161941:web:fba516fc7874e3e2674a1c",
  // Google ile giriş yalnızca Firebase konsolunda "Authorized domains" listesine eklenmiş adreslerde çalışır.
  // Listede olmayan adreste düğme hata verir; bu yüzden düğme yalnızca burada sayılan adreslerde gösterilir.
  googleHosts: ["localhost", "127.0.0.1"],
  // Kayıtsız giriş ("Kayıt olmadan dene"): Firebase konsolunda Authentication → Sign-in method → Anonymous açık olmalı.
  // Kapalıyken bunu false yapın; düğme ve ilgili yazılar sitede görünmez.
  guest: true,
};
