// Ortak üst menü, alt bilgi ve <head> ekleri. build.mjs bunları her sayfanın içine SABİT olarak yazar
// (arama motorları ve denetleyiciler betik çalıştırmadan görür; menü sonradan gelip sayfayı kaydırmaz).
// Davranış (menü düğmesi, giriş/çıkış bağlantısı) public/assets/site.js içindedir.

export const SITE = "https://triaige.hemsefer.com";
export const REPO = "https://github.com/ahmad2431385/grupikibilimselhipotez";
export const DATASET = "https://physionet.org/content/mimic-iv-ed/2.2/";
const SHARE_TEXT = "TriAIge: acil servis için triaj öncelik asistanı";

const LOGO = '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="2" y="2" width="28" height="28" rx="8" fill="#5B21B6"/><path d="M9 17h4l2-6 3 11 2-5h3" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const BRAND = '<span class="brand-name">Tri<i>AI</i>ge</span><span class="brand-desc">Triaj Öncelik Asistanı</span>';

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

export function nav(path) {
  const cur = (href) => (path === href ? ' aria-current="page"' : "");
  return `<div class="ribbon" role="note"><b>Araştırma prototipi.</b> Klinik kullanım için onaylı değildir. Demo yalnızca uydurma (sentetik) hastalarla çalışır.</div>
<header class="nav"><div class="wrap">
  <a class="brand" href="/" aria-label="TriAIge ana sayfa">${LOGO}${BRAND}</a>
  <button class="menu-btn" id="menuBtn" aria-label="Menü" aria-expanded="false" aria-controls="links"><svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" stroke="#0F172A" stroke-width="2" stroke-linecap="round"/></svg></button>
  <nav class="links" id="links" aria-label="Ana menü">
    <a href="/#nasil">Nasıl çalışır</a>
    <a href="/#ekranlar">Ekranlar</a>
    <a href="/#sonuclar">Sonuçlar</a>
    <a href="/hakkinda.html"${cur("/hakkinda.html")}>Ürün hakkında</a>
    <a href="/kvkk.html"${cur("/kvkk.html")}>KVKK</a>
    <a href="/giris.html" id="navLogin"${cur("/giris.html")}>Giriş yap</a>
    <button class="linkbtn" id="navLogout" hidden>Çıkış yap</button>
    <a class="btn primary" href="/demo/">Demoyu dene</a>
  </nav>
</div></header>`;
}

export function footer(path) {
  const url = encodeURIComponent(SITE + path);
  const text = encodeURIComponent(SHARE_TEXT);
  return `<footer><div class="wrap">
  <div><a class="brand" href="/" style="color:#fff" aria-label="TriAIge ana sayfa">${LOGO}${BRAND}</a>
    <p style="margin-top:14px">Acil serviste bekleyen hastaların aciliyetini triaj anındaki bilgilerle sıralayan, açıklanabilir bir klinik karar destek prototipi.</p>
    <p class="share"><span>Paylaş:</span>
      <a href="https://twitter.com/intent/tweet?url=${url}&amp;text=${text}" target="_blank" rel="noopener">X</a>
      <a href="https://www.linkedin.com/sharing/share-offsite/?url=${url}" target="_blank" rel="noopener">LinkedIn</a>
      <a href="https://wa.me/?text=${text}%20${url}" target="_blank" rel="noopener">WhatsApp</a>
      <a href="mailto:?subject=${text}&amp;body=${url}">E-posta</a></p></div>
  <div><h2 class="fh">Ürün</h2><ul><li><a href="/#nasil">Nasıl çalışır</a></li><li><a href="/#ekranlar">Ekranlar</a></li><li><a href="/#sonuclar">Sonuçlar</a></li><li><a href="/hakkinda.html">Ürün hakkında</a></li><li><a href="/demo/">Demo</a></li></ul></div>
  <div><h2 class="fh">Kaynaklar</h2><ul><li><a href="${REPO}" target="_blank" rel="noopener">Kaynak kod (GitHub)</a></li><li><a href="${DATASET}" target="_blank" rel="noopener">Veri seti: MIMIC-IV-ED (PhysioNet)</a></li></ul>
    <h2 class="fh" style="margin-top:18px">Yasal</h2><ul><li><a href="/kvkk.html">KVKK aydınlatma metni</a></li><li><a href="/gizlilik.html">Gizlilik politikası</a></li><li><a href="/cerez.html">Çerez politikası</a></li><li><a href="/kosullar.html">Kullanım koşulları</a></li></ul></div>
  <div><h2 class="fh">İletişim</h2><ul><li>HSV Grup 2</li><li><a href="mailto:triaige@hsvgrup2.com.tr">triaige@hsvgrup2.com.tr</a></li><li><a href="tel:+905518929758">0551 892 97 58</a></li><li><a href="tel:+905511349656">0551 134 96 56</a></li></ul></div>
  <div class="fine">© 2026 TriAIge · Triaj Öncelik Asistanı. Araştırma prototipidir; tıbbi cihaz değildir, klinik kullanım için onaylı değildir ve tanı ya da tedavi önerisi vermez. Model, PhysioNet üzerinden erişilen MIMIC-IV verisiyle geliştirilmiştir; sitede hiçbir gerçek hasta verisi bulunmaz.</div>
</div></footer>`;
}

// Eski Firebase adresi (triaige-90244.web.app) yeni adrese yönlenir: orada demo çalışmaz.
export const HOST_REDIRECT = `<script>if(/\\.(web\\.app|firebaseapp\\.com)$/.test(location.hostname))location.replace("${SITE}"+location.pathname+location.search+location.hash)</script>`;

export function head({ path, title, description, index }) {
  const url = SITE + path;
  const lines = [
    HOST_REDIRECT,
    `<link rel="canonical" href="${url}">`,
    '<link rel="apple-touch-icon" sizes="180x180" href="/assets/apple-touch-icon.png">',
    '<meta name="theme-color" content="#5B21B6">',
  ];
  if (index) {
    lines.push(
      '<meta property="og:type" content="website">',
      '<meta property="og:site_name" content="TriAIge">',
      '<meta property="og:locale" content="tr_TR">',
      `<meta property="og:url" content="${url}">`,
      `<meta property="og:title" content="${esc(title)}">`,
      `<meta property="og:description" content="${esc(description)}">`,
      `<meta property="og:image" content="${SITE}/assets/og.jpg">`,
      '<meta property="og:image:width" content="1200">',
      '<meta property="og:image:height" content="630">',
      '<meta name="twitter:card" content="summary_large_image">',
      `<meta name="twitter:title" content="${esc(title)}">`,
      `<meta name="twitter:description" content="${esc(description)}">`,
      `<meta name="twitter:image" content="${SITE}/assets/og.jpg">`,
    );
    if (path === "/") {
      const ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        name: "TriAIge",
        alternateName: "Triaj Öncelik Asistanı",
        applicationCategory: "HealthApplication",
        operatingSystem: "Web",
        inLanguage: "tr",
        url: SITE + "/",
        image: SITE + "/assets/og.jpg",
        description,
        isAccessibleForFree: true,
        codeRepository: REPO,
        offers: { "@type": "Offer", price: "0", priceCurrency: "TRY" },
      };
      lines.push(`<script type="application/ld+json">${JSON.stringify(ld).replace(/</g, "\\u003c")}</script>`);
    }
  }
  return lines.join("\n");
}
