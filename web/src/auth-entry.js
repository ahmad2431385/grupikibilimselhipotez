// Firebase Authentication sarmalayıcısı. esbuild ile public/assets/auth.js olarak paketlenir (CDN yok).
// Sayfalar window.TriajAuth üzerinden kullanır. Yapılandırma: public/assets/firebase-config.js
import { initializeApp } from "firebase/app";
import {
  browserLocalPersistence,
  createUserWithEmailAndPassword,
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  sendEmailVerification,
  sendPasswordResetEmail,
  setPersistence,
  signInAnonymously,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
  updateProfile,
} from "firebase/auth";

const cfg = window.FIREBASE_CONFIG || {};
// Yapılandırma girilmediyse "önizleme modu": oturum devre dışı, demo yerelde açılır.
const preview = !cfg.apiKey || String(cfg.apiKey).startsWith("BURAYA");

let auth = null;
if (!preview) {
  const app = initializeApp(cfg);
  auth = getAuth(app);
  auth.languageCode = "tr";
  setPersistence(auth, browserLocalPersistence).catch(() => {});
}

const ERR = {
  "auth/invalid-email": "E-posta adresi geçersiz.",
  "auth/missing-password": "Şifre girin.",
  "auth/weak-password": "Şifre en az 8 karakter olmalı.",
  "auth/email-already-in-use": "Bu e-posta ile zaten bir hesap var. Giriş yapmayı deneyin.",
  "auth/invalid-credential": "E-posta veya şifre hatalı.",
  "auth/wrong-password": "E-posta veya şifre hatalı.",
  "auth/user-not-found": "E-posta veya şifre hatalı.",
  "auth/too-many-requests": "Çok fazla deneme yapıldı. Biraz bekleyip yeniden deneyin.",
  "auth/popup-closed-by-user": "Google penceresi kapatıldı.",
  "auth/cancelled-popup-request": "Google penceresi zaten açık. O pencereden devam edin.",
  "auth/popup-blocked": "Tarayıcınız Google penceresini engelledi. Açılır pencerelere izin verin ya da e-posta ve şifre ile devam edin.",
  "auth/operation-not-supported-in-this-environment": "Bu tarayıcıda Google ile giriş yapılamıyor. Sayfayı Chrome veya Safari'de açın ya da e-posta ve şifre ile devam edin.",
  "auth/web-storage-unsupported": "Tarayıcınız oturum bilgisini saklamaya izin vermiyor. Gizli sekmeyi kapatıp veya çerezlere izin verip yeniden deneyin.",
  "auth/unauthorized-domain": "Bu adresten giriş henüz etkinleştirilmedi. Lütfen site yöneticisine bildirin.",
  "auth/user-disabled": "Bu hesap devre dışı bırakılmış.",
  "auth/missing-email": "E-posta adresinizi yazın.",
  "auth/network-request-failed": "Ağ bağlantısı kurulamadı.",
  "auth/admin-restricted-operation": "Kayıtsız giriş şu an kapalı. Lütfen hesap oluşturun ya da giriş yapın.",
  "auth/operation-not-allowed": "Kayıtsız giriş şu an kapalı. Lütfen hesap oluşturun ya da giriş yapın.",
};
// Uygulama içi tarayıcılar (Instagram, WhatsApp, Facebook vb.) Google penceresini açamaz.
const inApp = /FBAN|FBAV|Instagram|Line\/|WhatsApp|; wv\)/i.test(navigator.userAgent || "");
const msg = (e) => {
  const code = e && e.code;
  if (ERR[code]) return ERR[code];
  if (inApp) return ERR["auth/operation-not-supported-in-this-environment"];
  return "İşlem tamamlanamadı. Lütfen yeniden deneyin.";
};

function onUser(cb) {
  if (preview) { cb(null); return () => {}; }
  return onAuthStateChanged(auth, cb);
}

// Giriş sonrası yalnızca bu sitenin içindeki bir sayfaya gidilir. Ters eğik çizgi ve denetim karakterleri
// tarayıcıda "//" gibi yorumlanıp başka siteye götürebildiği için reddedilir; sonuç ayrıca köken ile doğrulanır.
const safeNext = (n) => {
  const fallback = "/demo/";
  if (typeof n !== "string" || !n.startsWith("/") || n.startsWith("//")) return fallback;
  if (/[\\\u0000-\u001f\u007f]/.test(n)) return fallback;
  try {
    const u = new URL(n, location.origin);
    if (u.origin !== location.origin) return fallback;
    return u.pathname + u.search + u.hash;
  } catch (_) {
    return fallback;
  }
};

// Kayıt sürerken (ad kaydı, doğrulama e-postası) sayfa yönlendirmesi bekletilir.
let pending = Promise.resolve();
let googleBusy = false;

window.TriajAuth = {
  preview,
  // Kayıtsız (misafir) giriş: Firebase "Anonymous" sağlayıcısı açıksa firebase-config.js içinde guest: true yapılır.
  guestEnabled: !preview && cfg.guest === true,
  async guest() {
    return signInAnonymously(auth);
  },
  onUser,
  message: msg,
  safeNext,
  async signIn(email, password) {
    return signInWithEmailAndPassword(auth, email, password);
  },
  async signUp(name, email, password) {
    if (!email) throw { code: "auth/missing-email" };
    if (String(password).length < 8) throw { code: "auth/weak-password" };
    let done;
    pending = new Promise((r) => (done = r));
    try {
      const c = await createUserWithEmailAndPassword(auth, email, password);
      if (name) await updateProfile(c.user, { displayName: name }).catch(() => {});
      await sendEmailVerification(c.user).catch(() => {});
      return c;
    } finally {
      done();
    }
  },
  // Yönlendirmeden önce süren kayıt işlemlerinin bitmesini bekler.
  whenIdle() {
    return pending;
  },
  async google() {
    if (googleBusy) throw { code: "auth/cancelled-popup-request" };
    googleBusy = true;
    try {
      return await signInWithPopup(auth, new GoogleAuthProvider());
    } finally {
      googleBusy = false;
    }
  },
  async reset(email) {
    if (!email) throw { code: "auth/missing-email" };
    return sendPasswordResetEmail(auth, email);
  },
  async signOut() {
    if (!preview) await signOut(auth);
  },
  // Demo sayfası: oturum yoksa giriş sayfasına yönlendirir; varsa app.js'e belirteç veren işlevi iletir.
  guardDemo() {
    const resolve = window.__authResolve || (() => {});
    if (preview) { resolve(null); return; }
    const toLogin = () => location.replace("/giris.html?next=" + encodeURIComponent(location.pathname));
    window.TRIAGE_ON_UNAUTHORIZED = toLogin;
    let first = true, wait = null;
    onAuthStateChanged(auth, (u) => {
      clearTimeout(wait);
      if (u) {
        if (first) resolve(() => u.getIdToken());
        first = false;
        document.documentElement.dataset.user = u.isAnonymous ? "misafir" : u.email || "";
      } else {
        // Yeni açılan sekmede oturum bir an boş görünebilir; giriş sayfasına göndermeden önce kısa süre beklenir.
        wait = setTimeout(() => { if (!auth.currentUser) toLogin(); }, 600);
      }
    });
  },
};
