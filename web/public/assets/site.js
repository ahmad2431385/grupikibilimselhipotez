// Ortak üst menü ve alt bilgi. Her sayfa <div id="nav"></div> ve <div id="footer"></div> içerir.
(function () {
  var LOGO = '<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="2" y="2" width="28" height="28" rx="8" fill="#5B21B6"/><path d="M9 17h4l2-6 3 11 2-5h3" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  var path = location.pathname.replace(/\/index\.html$/, "/");
  var cur = function (href) { return path === href ? ' aria-current="page"' : ""; };

  var nav = document.getElementById("nav");
  if (nav) {
    nav.outerHTML =
      '<div class="ribbon" role="note"><b>Araştırma prototipi.</b> Klinik kullanım için onaylı değildir. Demo yalnızca uydurma (sentetik) hastalarla çalışır.</div>' +
      '<header class="nav"><div class="wrap">' +
      '<a class="brand" href="/">' + LOGO + '<span class="brand-name">tri<i>AI</i>ge</span><span class="brand-desc">Triaj Öncelik Asistanı</span></a>' +
      '<button class="menu-btn" id="menuBtn" aria-label="Menü" aria-expanded="false"><svg width="24" height="24" viewBox="0 0 24 24"><path d="M4 7h16M4 12h16M4 17h16" stroke="#0F172A" stroke-width="2" stroke-linecap="round"/></svg></button>' +
      '<nav class="links" id="links">' +
      '<a href="/#nasil">Nasıl çalışır</a>' +
      '<a href="/#ekranlar">Ekranlar</a>' +
      '<a href="/#sonuclar">Sonuçlar</a>' +
      '<a href="/hakkinda.html"' + cur("/hakkinda.html") + ">Ürün hakkında</a>" +
      '<a href="/kvkk.html"' + cur("/kvkk.html") + ">KVKK</a>" +
      '<a href="/giris.html" id="navLogin"' + cur("/giris.html") + ">Giriş yap</a>" +
      '<button class="linkbtn" id="navLogout" hidden>Çıkış yap</button>' +
      '<a class="btn primary" href="/demo/">Demoyu dene</a>' +
      "</nav></div></header>";
    var mb = document.getElementById("menuBtn");
    mb.addEventListener("click", function () {
      var l = document.getElementById("links");
      l.classList.toggle("open");
      mb.setAttribute("aria-expanded", l.classList.contains("open"));
    });
  }

  var footer = document.getElementById("footer");
  if (footer) {
    var y = new Date().getFullYear();
    footer.outerHTML =
      '<footer><div class="wrap">' +
      '<div><a class="brand" href="/" style="color:#fff">' + LOGO + '<span class="brand-name">tri<i>AI</i>ge</span><span class="brand-desc">Triaj Öncelik Asistanı</span></a>' +
      '<p style="margin-top:14px">Acil serviste bekleyen hastaların aciliyetini triaj anındaki bilgilerle sıralayan, açıklanabilir bir klinik karar destek prototipi.</p></div>' +
      '<div><h4>Ürün</h4><ul><li><a href="/#nasil">Nasıl çalışır</a></li><li><a href="/#sonuclar">Sonuçlar</a></li><li><a href="/hakkinda.html">Ürün hakkında</a></li><li><a href="/demo/">Demo</a></li></ul></div>' +
      '<div><h4>Yasal</h4><ul><li><a href="/kvkk.html">KVKK aydınlatma metni</a></li><li><a href="/gizlilik.html">Gizlilik politikası</a></li><li><a href="/cerez.html">Çerez politikası</a></li><li><a href="/kosullar.html">Kullanım koşulları</a></li></ul></div>' +
      '<div class="fine">© ' + y + " triAIge · Triaj Öncelik Asistanı. Araştırma prototipidir; tıbbi cihaz değildir, klinik kullanım için onaylı değildir ve tanı ya da tedavi önerisi vermez. " +
      "Model, PhysioNet üzerinden erişilen MIMIC-IV verisiyle geliştirilmiştir; sitede hiçbir gerçek hasta verisi bulunmaz.</div>" +
      "</div></footer>";
  }

  // Oturum durumuna göre menü
  if (window.TriajAuth && !TriajAuth.preview) {
    TriajAuth.onUser(function (u) {
      var li = document.getElementById("navLogin"), lo = document.getElementById("navLogout");
      if (li) li.hidden = !!u;
      if (lo) lo.hidden = !u;
    });
    document.addEventListener("click", function (e) {
      if (e.target && e.target.id === "navLogout") TriajAuth.signOut().then(function () { location.href = "/"; });
    });
  }
})();
