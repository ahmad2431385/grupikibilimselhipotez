// Demo sayfasında çıkış düğmesi (site oturumu varsa görünür).
(function () {
  var btn = document.getElementById("signOutBtn");
  if (!btn || !window.TriajAuth || TriajAuth.preview) return;
  TriajAuth.onUser(function (u) { btn.hidden = !u; });
  btn.addEventListener("click", function () {
    TriajAuth.signOut().then(function () { location.href = "/"; });
  });
})();
