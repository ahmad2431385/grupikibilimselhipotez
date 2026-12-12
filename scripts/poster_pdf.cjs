// docs/poster/poster.html dosyasından tek sayfa PDF ve önizleme PNG üretir.
// Kullanım: node scripts/poster_pdf.cjs   (Playwright ve Chromium kurulu olmalı: npm i -g playwright)
const { chromium } = require("playwright");
const { pathToFileURL } = require("node:url");
const path = require("node:path");

(async () => {
  const kok = path.resolve(__dirname, "..");
  const kaynak = path.join(kok, "docs", "poster", "poster.html");
  const tarayici = await chromium.launch();
  const sayfa = await tarayici.newPage({ viewport: { width: 1587, height: 1123 }, deviceScaleFactor: 2 });
  await sayfa.goto(pathToFileURL(kaynak).href);
  await sayfa.evaluate(() => document.fonts.ready);
  await sayfa.pdf({ path: path.join(kok, "docs", "poster", "poster.pdf"), width: "420mm", height: "297mm", printBackground: true });
  await sayfa.screenshot({ path: path.join(kok, "docs", "poster", "poster.png") });
  await tarayici.close();
  console.log("Yazıldı: docs/poster/poster.pdf ve poster.png");
})();
