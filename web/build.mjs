// Siteyi derler: Firebase Auth paketini üretir ve demo arayüzünü (app/static) public/demo altına kopyalar.
//   cd web && npm install && npm run build
import { build } from "esbuild";
import { mkdirSync, readFileSync, writeFileSync, copyFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const pub = join(here, "public");
const appStatic = join(here, "..", "app", "static");

await build({
  entryPoints: [join(here, "src", "auth-entry.js")],
  bundle: true,
  minify: true,
  format: "iife",
  target: ["es2020"],
  outfile: join(pub, "assets", "auth.js"),
  legalComments: "linked",
});

// Demo: aynı arayüz, site oturumuyla korunur. API istekleri Hosting üzerinden Cloud Run'a gider (/api/**).
const demo = join(pub, "demo");
mkdirSync(demo, { recursive: true });
copyFileSync(join(appStatic, "app.js"), join(demo, "app.js"));
copyFileSync(join(appStatic, "styles.css"), join(demo, "styles.css"));
let html = readFileSync(join(appStatic, "index.html"), "utf8");
const must = (cond, what) => { if (!cond) throw new Error("Demo dönüştürülemedi: " + what); };

must(html.includes('href="/static/styles.css"'), "stil bağlantısı");
html = html.replace('href="/static/styles.css"', 'href="/demo/styles.css"');
must(html.includes('<script src="/static/app.js"></script>'), "betik bağlantısı");
html = html.replace(
  '<script src="/static/app.js"></script>',
  [
    "<script>window.TRIAGE_AUTH_READY = new Promise((r) => (window.__authResolve = r));</script>",
    '<script src="/assets/firebase-config.js"></script>',
    '<script src="/assets/auth.js"></script>',
    "<script>TriajAuth.guardDemo();</script>",
    '<script src="/demo/app.js"></script>',
    '<script src="/assets/demo-shell.js"></script>',
  ].join("\n"),
);
must(html.includes('<div class="top-actions">'), "üst çubuk");
html = html.replace(
  '<div class="top-actions">',
  '<div class="top-actions">\n    <a class="btn ghost" href="/" title="Tanıtım sitesine dön">Site</a>\n    <button class="btn ghost" id="signOutBtn" hidden>Çıkış</button>',
);
must(html.includes("<title>triAIge · Triaj Öncelik Asistanı</title>"), "sayfa başlığı");
html = html.replace("<title>triAIge · Triaj Öncelik Asistanı</title>", '<title>Demo · triAIge</title>\n<meta name="robots" content="noindex">\n<link rel="icon" href="/assets/favicon.svg">');
writeFileSync(join(demo, "index.html"), html);
console.log("Site derlendi →", pub);
