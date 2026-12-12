// Üst menü ve alt bilginin davranışı. HTML'in kendisi derleme sırasında (web/build.mjs, web/src/layout.mjs)
// her sayfanın içine sabit olarak yazılır; burada yalnızca menü düğmesi ve giriş/çıkış bağlantısı yönetilir.
(function () {
  var mb = document.getElementById("menuBtn");
  if (mb) {
    mb.addEventListener("click", function () {
      var l = document.getElementById("links");
      l.classList.toggle("open");
      mb.setAttribute("aria-expanded", l.classList.contains("open"));
    });
  }

  // Kayıtsız giriş açıksa ilgili yazılar görünür (data-guest), kapalıysa hesap gerektiren yazılar (data-noguest).
  var guest = !!(window.TriajAuth && TriajAuth.guestEnabled);
  [].forEach.call(document.querySelectorAll("[data-guest]"), function (el) { el.hidden = !guest; });
  [].forEach.call(document.querySelectorAll("[data-noguest]"), function (el) { el.hidden = guest; });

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
