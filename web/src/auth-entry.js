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
  "auth/network-request-failed": "Ağ bağlantısı kurulamadı.",
};
const msg = (e) => ERR[e && e.code] || "İşlem tamamlanamadı. Lütfen yeniden deneyin.";

function onUser(cb) {
  if (preview) { cb(null); return () => {}; }
  return onAuthStateChanged(auth, cb);
}

const safeNext = (n) => (typeof n === "string" && n.startsWith("/") && !n.startsWith("//") ? n : "/demo/");

window.TriajAuth = {
  preview,
  onUser,
  message: msg,
  safeNext,
  async signIn(email, password) {
    return signInWithEmailAndPassword(auth, email, password);
  },
  async signUp(name, email, password) {
    if (String(password).length < 8) throw { code: "auth/weak-password" };
    const c = await createUserWithEmailAndPassword(auth, email, password);
    if (name) await updateProfile(c.user, { displayName: name });
    sendEmailVerification(c.user).catch(() => {});
    return c;
  },
  async google() {
    return signInWithPopup(auth, new GoogleAuthProvider());
  },
  async reset(email) {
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
    let first = true;
    onAuthStateChanged(auth, (u) => {
      if (u) {
        if (first) resolve(() => u.getIdToken());
        first = false;
        document.documentElement.dataset.user = u.email || "";
      } else {
        toLogin();
      }
    });
  },
};
