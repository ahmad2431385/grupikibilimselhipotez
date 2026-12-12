/* Triaj Öncelik Asistanı — istemci. Çerçevesiz, tek dosya. */
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (p, d = 0) => (p * 100).toLocaleString("tr-TR", { maximumFractionDigits: d, minimumFractionDigits: d });
// Model olasılıkları için: %0 ve %100 kesinlik ima eder, bu yüzden uçlar "<1" / ">99" gösterilir.
const pctR = (p, d = 0) => (p >= 0.995 ? ">99" : p < 0.01 && d === 0 ? "<1" : pct(p, d));
const fmtNum = (x, d = 3) => (x == null ? "–" : Number(x).toLocaleString("tr-TR", { maximumFractionDigits: d, minimumFractionDigits: d }));

const state = {
  meta: null, area: "sari", rows: [], selected: null, serverOffset: 0, search: "",
  seen: new Set(), firstLoad: true, cc: [], ccFlat: [], alerts: [], alertsDone: [], liveTimer: null, editId: null, fails: 0,
};

// Web sitesi modunda (Firebase) sayfa, kimlik belirtecini veren bir söz (promise) tanımlar: window.TRIAGE_AUTH_READY
async function api(path, opts = {}) {
  const headers = { "Content-Type": "application/json" };
  if (window.TRIAGE_AUTH_READY) {
    const getToken = await window.TRIAGE_AUTH_READY;
    const tok = getToken && (await getToken());
    if (tok) headers.Authorization = "Bearer " + tok;
  }
  const r = await fetch(path, { ...opts, headers });
  if (r.status === 401 && window.TRIAGE_ON_UNAUTHORIZED) window.TRIAGE_ON_UNAUTHORIZED();
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    const err = new Error((body && body.detail) || r.statusText || "HTTP " + r.status);
    err.status = r.status;
    // Yanıt JSON değilse (ör. barındırmanın 404 sayfası) istek model sunucusuna hiç ulaşmamıştır.
    err.noServer = body === null || [502, 503, 504].includes(r.status);
    throw err;
  }
  return r.json();
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), 2600);
}

const ccName = (id) => (state.ccFlat.find((c) => c.id === id) || { ad: id }).ad;

function fmtWait(min) {
  const m = Math.max(0, min);
  const h = Math.floor(m / 60), mm = Math.floor(m % 60);
  return h ? `${h} sa ${String(mm).padStart(2, "0")} dk` : `${mm} dk`;
}

function redSince(r) { return (r.kirmizi_dk ?? 0) + (Date.now() / 1000 + state.serverOffset - state.loadedAt) / 60; }

function redHow(r) {
  if (r.kirmizi_kaynak === "kural") return "Kırmızı alan ölçütü: " + (r.kirmizi_nedenler || []).join(", ");
  return r.kirmizi_kaynak === "yukseltildi" ? "Sarı alandan yükseltildi" : "Triajda kırmızı alana alındı";
}

function liveWait(r) {
  const now = Date.now() / 1000 + state.serverOffset;
  return r.bekleme_dk + (now - state.loadedAt) / 60;
}

/* ---------------- Kuyruk ---------------- */
async function loadQueue() {
  const t0 = Date.now() / 1000;
  const area = state.area;
  // Açık olan hasta bildirilir: servis akışı benzetimi o hastayı muayeneye almaz.
  const d = await api(`/api/queue?alan=${area}` + (state.selected ? "&secili=" + encodeURIComponent(state.selected) : ""));
  if (area !== state.area) return; // bu sırada sekme değişti; yeni sekmenin yanıtı gelecek
  if (typeof d.akis === "boolean") $("#liveToggle").checked = d.akis;
  state.serverOffset = d.sunucu_zamani - t0;
  state.loadedAt = t0 + state.serverOffset;
  state.rows = d.hastalar;
  for (const a of ["kirmizi", "sari", "yesil"]) $(`#cnt-${a}`).textContent = d.alan_sayilari[a] ?? 0;
  const fresh = state.rows.filter((r) => !state.seen.has(r.id));
  fresh.forEach((r) => state.seen.add(r.id));
  const wasFirst = state.firstLoad;
  // Uyarılar her zaman sarı alandan hesaplanır; başka sekmedeyken sarı kuyruk ayrıca okunur.
  let sari = state.rows;
  if (area !== "sari") {
    try { sari = (await api("/api/queue?alan=sari")).hastalar; } catch { sari = null; } // liste yine de çizilsin
    if (area !== state.area) return;
  }
  if (sari) {
  const risky = sari.filter((r) => r.skor.gizli_risk);
  state.alerts = risky.filter((r) => !r.geri_bildirim);
  state.alertsDone = risky.filter((r) => r.geri_bildirim?.eylem === "gec");
  renderAlerts();
  }
  if (!wasFirst && state.area === "sari") {
    // Yeni gizli risk: akışı kesen pencere yerine kısa bildirim; ayrıntı "Uyarılar" alanında.
    const hot = fresh.filter((r) => r.skor.gizli_risk && !r.geri_bildirim);
    if (hot.length) { toast(`Yeni gizli risk uyarısı: ${hot.map((r) => r.ad).join(", ")}`); pulseAlerts(); }
  }
  state.firstLoad = false;
  renderQueue(new Set(wasFirst ? [] : fresh.map((r) => r.id)));
  renderKpis();
  if (state.selected) {
    const s = state.rows.find((r) => r.id === state.selected);
    if (s) renderDetail(s); else clearDetail();
  }
}

const HEAD_QUEUE = `<tr><th class="c-rank">Sıra</th><th>Düzey</th><th>Hasta</th><th>Şikâyet</th>
  <th class="c-score">Öncelik puanı</th><th class="num">Kritik risk</th><th class="num">Yatış</th><th class="c-wait">Bekleme / hedef</th></tr>`;
const HEAD_RED = `<tr><th>Hasta</th><th>Şikâyet</th><th class="num">Kritik risk</th><th class="num">Yatış</th><th>Kırmızıya nasıl geldi</th><th>Kırmızı alanda</th></tr>`;

function renderQueue(fresh = new Set()) {
  const q = state.search.trim().toLocaleLowerCase("tr");
  const rows = state.rows.filter((r) => !q || [r.ad, r.id, ...r.complaints.map(ccName)].join(" ").toLocaleLowerCase("tr").includes(q));
  const red = state.area === "kirmizi";
  $("#emptyState").hidden = rows.length > 0;
  $("#emptyState").textContent = red ? "Kırmızı alana alınmış hasta yok. Sarı alandaki bir hastada “Alanı yükselt”e basınca burada görünür." : "Bu alanda bekleyen hasta yok.";
  $("#redNote").hidden = !red;
  $(".kpis").hidden = red; $(".legend").hidden = red;
  $("#queueHead").innerHTML = red ? HEAD_RED : HEAD_QUEUE;
  if (red) {
    $("#queueBody").innerHTML = rows.map((r) => {
      const s = r.skor;
      const extra = r.complaints.length > 2 ? `<span class="chip more-chip" title="${esc(r.complaints.slice(2).map(ccName).join(", "))}">+${r.complaints.length - 2}</span>` : "";
      return `<tr data-id="${esc(r.id)}" class="${r.id === state.selected ? "sel" : ""} ${fresh.has(r.id) ? "new" : ""}">
        <td class="c-pt"><div class="pline"><i class="dot red"></i><span class="pname" title="${esc(r.id)}">${esc(r.ad)}</span></div><div class="pmeta">${r.age ?? "?"} yaş · ${r.sex === "E" ? "E" : "K"} · ${r.arrival === "ambulans" ? "Ambulans" : "Ayakta"}</div></td>
        <td class="c-cc"><div class="chips">${r.complaints.slice(0, 2).map((c) => `<span class="chip">${esc(ccName(c))}</span>`).join("")}${extra}</div></td>
        <td class="num risk">${s.kapsam_disi ? "–" : "%" + pctR(s.p_kritik, 1)}</td>
        <td class="num risk">${s.kapsam_disi ? "–" : "%" + pctR(s.p_yatis)}</td>
        <td>${esc(redHow(r))}</td>
        <td class="wait">${fmtWait(redSince(r))}<small> önce</small></td>
      </tr>`;
    }).join("");
    return;
  }
  $("#queueBody").innerHTML = rows.map((r) => {
    const s = r.skor, wait = liveWait(r), over = wait > r.hedef_dk;
    const frac = Math.min(1, wait / r.hedef_dk);
    const top = (s.gerekceler.find((g) => g.yon === "artiriyor") || {});
    const flags = [
      s.gizli_risk ? `<span class="flag hidden" title="Sarı alanda bekliyor ama kırmızı alana yakın risk taşıyor">Gizli risk</span>` : "",
      s.eksik_uyarilari.length ? `<span class="flag miss" title="${esc(s.eksik_uyarilari.join(" "))}">Eksik veri</span>` : "",
      r.geri_bildirim?.eylem === "gec" ? `<span class="flag ack" title="${esc(r.geri_bildirim.gerekce)}">Gerekçeli geçildi</span>` : "",
    ].join("");
    const lv = r.etkin_duzey;
    const bumped = lv !== s.duzey ? `<span class="bump" title="Bekleme hedefi aşıldığı için ${s.duzey} düzeyinden yükseltildi">↑</span>` : "";
    const extra = r.complaints.length > 2 ? `<span class="chip more-chip" title="${esc(r.complaints.slice(2).map(ccName).join(", "))}">+${r.complaints.length - 2}</span>` : "";
    return `<tr data-id="${esc(r.id)}" class="${r.id === state.selected ? "sel" : ""} ${s.gizli_risk ? "p1row" : ""} ${fresh.has(r.id) ? "new" : ""}">
      <td class="c-rank"><span class="rank">${r.sira}</span></td>
      <td class="c-lv"><span class="lv ${lv}">${lv}</span>${bumped}</td>
      <td class="c-pt"><div class="pline"><span class="pname" title="${esc(r.id)}">${esc(r.ad)}</span>${flags}</div><div class="pmeta">${r.age ?? "?"} yaş · ${r.sex === "E" ? "E" : "K"} · ${r.arrival === "ambulans" ? "Ambulans" : "Ayakta"}</div></td>
      <td class="c-cc"><div class="chips">${r.complaints.slice(0, 2).map((c) => `<span class="chip">${esc(ccName(c))}</span>`).join("")}${extra}</div>
          ${top.etiket ? `<div class="pmeta why">▲ ${esc(top.etiket === "Şikâyet" ? top.deger : `${top.etiket}: ${top.deger}`)}</div>` : ""}</td>
      <td class="c-score"><div class="scorebar"><div class="track"><div class="fill" style="width:${s.oncelik_puani}%"></div></div><b>${Math.round(s.oncelik_puani)}</b></div></td>
      <td class="num risk">%${pctR(s.p_kritik, 1)}</td>
      <td class="num risk">%${pctR(s.p_yatis)}</td>
      <td class="c-wait"><div class="wait ${over ? "over" : ""}" data-wait="${esc(r.id)}">${fmtWait(wait)} <small>/ ${r.hedef_dk} dk</small><div class="wtrack"><div class="wfill" style="width:${frac * 100}%"></div></div></div></td>
    </tr>`;
  }).join("");
}

function renderKpis() {
  if (state.area === "kirmizi") return;
  const rows = state.rows;
  $("#kpiWaiting").textContent = rows.length;
  $("#kpiP1").textContent = rows.filter((r) => r.skor.gizli_risk).length;
  $("#kpiOver").textContent = rows.filter((r) => liveWait(r) > r.hedef_dk).length;
  const w = rows.map(liveWait).sort((a, b) => a - b);
  $("#kpiMedian").textContent = w.length ? fmtWait(w[Math.floor(w.length / 2)]) : "–";
  const n = rows[0];
  $("#kpiNext").innerHTML = n
    ? `<span class="lv ${n.etkin_duzey}">${n.etkin_duzey}</span> ${esc(n.ad)} <span class="sub">${esc(n.complaints.map(ccName).slice(0, 2).join(", "))} · ${fmtWait(liveWait(n))} bekliyor</span>`
    : "–";
  $("#kpiNext").onclick = () => n && select(n.id);
}

function tick() {
  $("#clock").textContent = new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  for (const el of $$("[data-wait]")) {
    const r = state.rows.find((x) => x.id === el.dataset.wait);
    if (!r) continue;
    const w = liveWait(r), over = w > r.hedef_dk;
    el.classList.toggle("over", over);
    el.firstChild.textContent = fmtWait(w) + " ";
    el.querySelector(".wfill").style.width = Math.min(100, (w / r.hedef_dk) * 100) + "%";
  }
}

/* ---------------- Ayrıntı ---------------- */
function select(id) {
  state.selected = id;
  $$("#queueBody tr").forEach((tr) => tr.classList.toggle("sel", tr.dataset.id === id));
  const r = state.rows.find((x) => x.id === id);
  if (r) renderDetail(r);
}

function clearDetail() {
  state.selected = null;
  $("#detail").innerHTML = `<div class="detail-empty"><p>Ayrıntı ve skor gerekçeleri için kuyruktan bir hasta seçin.</p></div>`;
}

function pictos(n10) {
  return `<div class="pictos" aria-hidden="true">${Array.from({ length: 10 }, (_, i) => `<i class="${i < n10 ? "on" : ""}"></i>`).join("")}</div>`;
}

function vital(k, v, unit, abn) {
  const miss = v == null || v === "";
  return `<div class="vital ${miss ? "miss" : abn ? "abn" : ""}"><div class="k">${k}</div><div class="v">${miss ? "girilmedi" : `${String(v).replace(".", ",")}${unit}`}</div></div>`;
}

function renderDetail(r) {
  const s = r.skor, L = state.meta.duzeyler[r.etkin_duzey], red = r.alan === "kirmizi";
  const ref = state.meta.model?.urun?.referans_oranlar_kalibrasyon || {};
  const k100 = Math.round(s.p_kritik * 100), y10 = Math.round(s.p_yatis * 10);
  const up = s.gerekceler.filter((g) => g.yon === "artiriyor");
  const down = s.gerekceler.filter((g) => g.yon === "azaltiyor");
  const li = (g, cls) => `<li class="${cls}"><span class="arrow">${cls === "up" ? "▲" : "▼"}</span>${esc(g.etiket === "Şikâyet" ? "Şikâyet: " + g.deger : g.etiket)}<span class="val">${g.etiket === "Şikâyet" ? "" : esc(g.deger)}</span></li>`;
  const wait = liveWait(r);
  const si = r.heart_rate && r.sbp ? (r.heart_rate / r.sbp).toFixed(2) : null;
  const meds = [["med_anticoag", "Antikoagülan"], ["med_antiplatelet", "Antiagregan"], ["med_insulin", "İnsülin"], ["med_antihypertensive", "Antihipertansif"], ["med_diuretic", "Diüretik"], ["med_opioid", "Opioid"], ["med_benzo", "Benzodiazepin"]]
    .filter(([k]) => r[k]).map(([, v]) => v);
  $("#detail").innerHTML = `
    <div class="d-head">
      <div class="d-title"><div><h2>${esc(r.ad)}</h2><div class="d-sub">${r.age ?? "?"} yaş · ${r.sex === "E" ? "Erkek" : "Kadın"} · ${r.arrival === "ambulans" ? "Ambulansla geldi" : "Ayakta geldi"} · ${esc(r.id)}</div></div>${red ? "" : `<span class="rank">#${r.sira}</span>`}</div>
      ${red ? `<div class="d-level P1"><i class="dot red"></i><div><div class="t">Kırmızı alanda · ${fmtWait(redSince(r))} önce alındı</div><div class="s">${esc(redHow(r))} · bu hasta sıra beklemez</div></div></div>` : `<div class="d-level ${r.etkin_duzey}"><span class="lv ${r.etkin_duzey}">${r.etkin_duzey}</span>
        <div><div class="t">${esc(L.ad)} · hedef ${L.hedef_dk} dk içinde</div><div class="s">${esc(L.aciklama)}${r.etkin_duzey !== s.duzey ? ` · Bekleme hedefi aşıldığı için ${s.duzey}'den yükseltildi` : ""}</div></div></div>`}
      <div class="d-sub" style="margin-top:8px" ${red ? "hidden" : ""}>${fmtWait(wait)} bekliyor · öncelik puanı <b>${Math.round(s.oncelik_puani)}</b>/100 · sarı alandaki hastaların yaklaşık %${Math.min(99, Math.round(s.oncelik_puani))}'inden daha öncelikli</div>
    </div>
    ${s.kapsam_disi ? `<div class="d-section"><ul class="warnlist"><li>${esc(s.kapsam_disi)}</li></ul></div>` : ""}
    <div class="d-section">
      <h3>Risk</h3>
      <div class="tiles">
        <div class="tile"><div class="lbl">Kritik sonuç riski</div><div class="big">%${pctR(s.p_kritik, 1)}</div>
          <div class="freq">Benzer 100 hastadan yaklaşık <b>${k100 < 1 ? "1'den az" : k100}</b> hastada yoğun bakım (12 sa), vazopresör, entübasyon, resüsitasyon gerekti ya da hasta 24 saat içinde öldü.</div>
          <div class="cmp">Sarı alan ortalaması %${pct(ref.kritik_ESI3_ort || 0, 1)} · bir üst triaj seviyesi %${pct(ref.kritik_ESI2_ort || 0, 1)}</div></div>
        <div class="tile"><div class="lbl">Yatış olasılığı</div><div class="big">%${pctR(s.p_yatis)}</div>
          <div class="freq">Benzer 10 hastadan <b>${y10}</b>'${y10 === 1 ? "i" : "u"} yatırıldı veya sevk edildi.</div>${pictos(y10)}
          <div class="cmp">Sarı alan ort. %${pct(ref.yatis_ESI3_ort || 0)} · bir üst triaj seviyesi %${pct(ref.yatis_ESI2_ort || 0)}</div></div>
      </div>
    </div>
    <div class="d-section">
      <h3>Önceliği belirleyen nedenler</h3>
      <ul class="reasons">${up.map((g) => li(g, "up")).join("") || `<li class="muted">Riski belirgin artıran bulgu yok.</li>`}</ul>
      ${down.length ? `<button class="more" id="toggleDown">Riski azaltan faktörleri göster (${down.length})</button><ul class="reasons" id="downList" hidden style="margin-top:6px">${down.map((g) => li(g, "down")).join("")}</ul>` : ""}
      ${s.eksik_uyarilari.length ? `<ul class="warnlist" style="margin-top:10px">${s.eksik_uyarilari.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}
    </div>
    <div class="d-section">
      <h3>Triaj vitalleri</h3>
      <div class="vitals">
        ${vital("Ateş", r.temp_c, " °C", r.temp_c >= 38 || r.temp_c < 35.5)}
        ${vital("Nabız", r.heart_rate, "/dk", r.heart_rate > 110 || r.heart_rate < 50)}
        ${vital("Solunum", r.resp_rate, "/dk", r.resp_rate >= 22)}
        ${vital("SpO₂", r.spo2 != null ? "%" + r.spo2 : null, "", r.spo2 < 92)}
        ${vital("Tansiyon", r.sbp != null ? `${r.sbp}/${r.dbp ?? "?"}` : null, "", r.sbp < 100 || r.sbp > 180)}
        ${vital("Şok indeksi", si, "", si >= 1)}
        ${vital("Ağrı", r.pain_unassessable ? "değerlendirilemedi" : r.pain != null ? `${r.pain}/10` : null, "", r.pain_unassessable)}
        ${vital("Geliş", r.arrival === "ambulans" ? "Ambulans" : "Ayakta", "", false)}
      </div>
    </div>
    <div class="d-section">
      <h3>Şikâyet ve geçmiş (HBYS)</h3>
      <div class="chips" style="max-width:none;margin-bottom:10px">${r.complaints.map((c) => `<span class="chip">${esc(ccName(c))}</span>`).join("") || '<span class="muted">Seçilmedi</span>'}</div>
      <div class="kv">
        <span>Son 12 ayda acil başvuru</span><span>${r.prior_visits_365 ?? 0}</span>
        <span>Son 12 ayda hastane yatışı</span><span>${r.prior_admits_365 ?? 0}</span>
        <span>Son 30 günde başvuru</span><span>${r.prior_visits_30 ?? 0}</span>
        <span>Önceki tanılar</span><span>${r.onceki_tanilar?.length ? esc(r.onceki_tanilar.join(", ")) : "kayıt yok"}</span>
        <span>Kullandığı ilaçlar</span><span>${r.med_count == null ? "bilinmiyor" : `${r.med_count} ilaç${meds.length ? " · " + meds.join(", ") : ""}`}</span>
      </div>
    </div>
    ${r.duzeltmeler?.length ? `<div class="d-section" id="editHistory">
      <h3>Kayıt düzeltmeleri (${r.duzeltmeler.length})</h3>
      <ul class="edits">${[...r.duzeltmeler].reverse().map((d) => `<li><div class="edit-when">${esc(d.zaman.slice(11, 16))} · ${esc(scoreChange(d))}</div>
        <div class="edit-what">${changeLines(d.degisen).map((x) => `<span>${esc(x)}</span>`).join("")}</div></li>`).join("")}</ul>
      <div class="note" style="padding:6px 0 0">Eski ve yeni değerler denetim kaydında da durur.</div>
    </div>` : ""}
    <div class="d-actions">
      ${red ? "" : `<button class="btn primary" data-act="muayeneye_al">Muayeneye al</button>
      <button class="btn ghost" data-act="alan_yukselt">Alanı yükselt</button>`}
      ${!red && s.gizli_risk && !r.geri_bildirim ? `<button class="btn ghost" data-act="gec_ac">Uyarıyı geç…</button>` : ""}
      <button class="btn ghost" data-act="duzelt" title="Yanlış girilen triaj bilgisini düzelt; skor yeniden hesaplanır">Kaydı düzelt</button>
    </div>
    <div class="note">Model ${esc(state.meta.model_surum)} · Gerekçeler SHAP katkılarından üretilir; nedensellik ifade etmez.</div>`;
  $("#toggleDown")?.addEventListener("click", (e) => { $("#downList").hidden = !$("#downList").hidden; e.target.remove(); });
  $$("#detail [data-act]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.act === "gec_ac") return openAlerts(r.id);
    if (b.dataset.act === "duzelt") return openEdit(r.id);
    doAction(r.id, b.dataset.act);
  }));
}

/* ---------------- Kayıt düzeltme ---------------- */
const FIELD_TR = { ad: "Ad", age: "Yaş", sex: "Cinsiyet", arrival: "Geliş şekli", complaints: "Şikâyet", temp_c: "Ateş", heart_rate: "Nabız",
  resp_rate: "Solunum", spo2: "SpO₂", sbp: "Sistolik KB", dbp: "Diyastolik KB", pain: "Ağrı", pain_unassessable: "Ağrı değerlendirilemedi",
  pregnant: "Gebe", trauma_team: "Travma ekibine", prior_visits_365: "12 ayda acil başvuru", prior_visits_30: "30 günde acil başvuru",
  prior_admits_365: "12 ayda yatış", prior_critical_365: "12 ayda kritik olay", days_since_last_visit: "Son başvurudan gün",
  med_count: "İlaç sayısı", med_anticoag: "Antikoagülan", med_antiplatelet: "Antiagregan", med_insulin: "İnsülin",
  med_antihypertensive: "Antihipertansif", med_diuretic: "Diüretik", med_opioid: "Opioid", med_benzo: "Benzodiazepin" };
const fieldName = (k) => FIELD_TR[k] || state.meta?.kronik?.[k] || k;
function fieldVal(k, v) {
  if (k === "complaints") return (v || []).map(ccName).join(", ") || "yok";
  if (k === "sex") return v === "E" ? "Erkek" : v === "K" ? "Kadın" : "boş";
  if (k === "arrival") return { ayakta: "Ayakta", ambulans: "Ambulans", diger: "Diğer" }[v] || "boş";
  const flag = k.startsWith("dx_") || (k.startsWith("med_") && k !== "med_count") || ["pregnant", "trauma_team", "pain_unassessable"].includes(k);
  if (flag) return v == null ? "bilinmiyor" : v ? "var" : "yok";
  if (v == null || v === "") return "boş";
  return String(v).replace(".", ",");
}
// "Nabız: 88 → 120" satırları. İlaç bilgisi ilk kez girildiğinde oluşan "bilinmiyor → yok" satırları gösterilmez.
function changeLines(degisen) {
  return Object.entries(degisen || {})
    .filter(([k, d]) => !(k.startsWith("med_") && k !== "med_count" && d.eski == null && !d.yeni))
    .map(([k, d]) => `${fieldName(k)}: ${fieldVal(k, d.eski)} → ${fieldVal(k, d.yeni)}`);
}
function scoreChange(d) {
  const a = d.eski_skor || {}, b = d.yeni_skor || {};
  const lv = a.duzey === b.duzey ? `düzey ${b.duzey} (değişmedi)` : `düzey ${a.duzey} → ${b.duzey}`;
  return `${lv} · öncelik puanı ${Math.round(a.oncelik_puani)} → ${Math.round(b.oncelik_puani)}`;
}
function fillForm(kayit) {
  const f = $("#triageForm");
  for (const el of f.elements) {
    if (!el.name || !(el.name in kayit)) continue;
    const v = kayit[el.name];
    if (el.type === "checkbox") el.checked = !!v;
    else el.value = v == null ? "" : v;
  }
  state.cc = (kayit.complaints || []).filter((id) => state.ccFlat.some((c) => c.id === id));
  renderCcSelected();
}
function setDrawerMode(edit, name) {
  $("#drawerTitle").textContent = edit ? `Kaydı düzelt: ${name}` : "Yeni triaj kaydı";
  $("#drawerSub").textContent = edit
    ? "Yanlış girilen değeri düzeltin. Skor yeniden hesaplanır; eski ve yeni değerler denetim kaydına yazılır. Bekleme süresi ve alan değişmez."
    : "Skor siz yazarken hesaplanır. Kayıt, skor hesaplanamasa da yapılır.";
  $("#triageForm .presets").hidden = edit;
  $("#triageForm").elements.alan.disabled = edit;
  $("#saveBtn").textContent = edit ? "Düzeltmeyi kaydet" : "Kaydet ve kuyruğa ekle";
}
async function openEdit(id) {
  try {
    const d = await api(`/api/patients/${encodeURIComponent(id)}`);
    const row = state.rows.find((x) => x.id === id);
    state.editId = id;
    $("#triageForm").reset();
    fillForm(d.kayit);
    setDrawerMode(true, d.kayit.ad || row?.ad || id);
    $("#drawer").classList.add("open"); $("#drawerBackdrop").hidden = false; $("#drawer").setAttribute("aria-hidden", "false");
    schedulePreview();
  } catch (e) { toast("Kayıt açılamadı: " + e.message); }
}
async function saveEdit() {
  const id = state.editId, rec = formRecord();
  $("#saveBtn").disabled = true;
  try {
    const d = await api(`/api/patients/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify(rec) });
    closeDrawer();
    const moved = d.hasta.kirmizi_kaynak === "kural" && state.area !== "kirmizi";
    toast(moved ? `Kayıt düzeltildi · kırmızı alan ölçütü karşılandı (${d.hasta.kirmizi_nedenler.join(", ")}): hasta kırmızı alana alındı`
      : d.degisti ? `Kayıt düzeltildi · ${scoreChange(d)}` : "Değişiklik yok; kayıt aynı kaldı");
    if (moved) clearDetail(); else state.selected = id;
    await loadQueue();
  } catch (e) { toast("Düzeltme kaydedilemedi: " + e.message); }
  finally { $("#saveBtn").disabled = false; }
}

async function doAction(id, eylem, gerekce) {
  try {
    await api(`/api/patients/${encodeURIComponent(id)}/action`, { method: "POST", body: JSON.stringify({ eylem, gerekce }) });
    toast({ muayeneye_al: "Hasta muayeneye alındı", alan_yukselt: "Hasta üst alana alındı", gec: "Uyarı gerekçeyle geçildi" }[eylem] || "Kaydedildi");
    if (eylem !== "gec" && id === state.selected) clearDetail();
    await loadQueue();
  } catch (e) { toast("Hata: " + e.message); }
}

/* ---------------- Gizli risk uyarıları (ayrı alan) ---------------- */
const GEC_GEREKCELERI = ["Kronik durum, bazal değeri bu", "Ölçüm hatalı, tekrarlanacak", "Hekim zaten değerlendirdi", "Diğer"];
function renderAlerts() {
  const n = state.alerts.length;
  const badge = $("#alertsCount");
  badge.textContent = n; badge.hidden = n === 0;
  $("#alertsBtn").classList.toggle("has", n > 0);
  const card = (r) => {
    const s = r.skor, wait = liveWait(r);
    return `<article class="acard" data-alert="${esc(r.id)}">
      <div class="acard-head"><span class="lv P1">P1</span><div><b>${esc(r.ad)}</b><div class="pmeta">${r.age ?? "?"} yaş · ${r.sex === "E" ? "Erkek" : "Kadın"} · ${esc(r.complaints.map(ccName).slice(0, 2).join(", "))}</div></div>
        <div class="acard-wait ${wait > r.hedef_dk ? "over" : ""}">${fmtWait(wait)}<small> / ${r.hedef_dk} dk</small></div></div>
      <div class="acard-risk">Kritik sonuç riski <b>%${pctR(s.p_kritik, 1)}</b> · yatış olasılığı <b>%${pctR(s.p_yatis)}</b></div>
      <ul class="reasons">${s.gerekceler.filter((g) => g.yon === "artiriyor").map((g) =>
        `<li class="up"><span class="arrow">▲</span>${esc(g.etiket === "Şikâyet" ? "Şikâyet: " + g.deger : g.etiket)}<span class="val">${g.etiket === "Şikâyet" ? "" : esc(g.deger)}</span></li>`).join("")}</ul>
      <div class="acard-actions">
        <button class="btn primary small" data-a="yukselt">Alanı yükselt</button>
        <select aria-label="Geçme gerekçesi"><option value="">Geç: gerekçe seçin…</option>${GEC_GEREKCELERI.map((g) => `<option>${esc(g)}</option>`).join("")}</select>
        <button class="btn ghost small" data-a="gec">Geç</button>
        <button class="btn ghost small" data-a="goster">Hastayı aç</button>
      </div></article>`;
  };
  // Yenilemede kullanıcının seçtiği "geç" gerekçesi ve odak kaybolmasın.
  const picked = Object.fromEntries($$("#alertsBody [data-alert]").map((el) => [el.dataset.alert, el.querySelector("select").value]));
  const focused = $("#alertsBody [data-alert].focus")?.dataset.alert;
  const done = state.alertsDone.map((r) => `<li><b>${esc(r.ad)}</b> <span class="muted">· ${esc(r.geri_bildirim.gerekce || "")}</span></li>`).join("");
  $("#alertsBody").innerHTML =
    (n ? state.alerts.map(card).join("") : `<div class="empty">Bekleyen uyarı yok.</div>`) +
    (done ? `<h3 class="alerts-h">Gerekçeyle geçilenler</h3><ul class="alerts-done">${done}</ul>` : "");
  for (const el of $$("#alertsBody [data-alert]")) {
    if (picked[el.dataset.alert]) el.querySelector("select").value = picked[el.dataset.alert];
    if (el.dataset.alert === focused) el.classList.add("focus");
  }
}
function pulseAlerts() { const b = $("#alertsBtn"); b.classList.remove("pulse"); void b.offsetWidth; b.classList.add("pulse"); }
function openAlerts(focusId) {
  $$("#alertsBody .focus").forEach((x) => x.classList.remove("focus"));
  renderAlerts();
  $("#alertsDrawer").classList.add("open"); $("#alertsBackdrop").hidden = false; $("#alertsDrawer").setAttribute("aria-hidden", "false");
  if (typeof focusId === "string") {
    const el = $$("#alertsBody [data-alert]").find((x) => x.dataset.alert === focusId);
    if (el) { el.classList.add("focus"); el.scrollIntoView({ block: "center" }); }
  }
}
function closeAlerts() { $("#alertsDrawer").classList.remove("open"); $("#alertsBackdrop").hidden = true; $("#alertsDrawer").setAttribute("aria-hidden", "true"); }
async function onAlertClick(e) {
  const b = e.target.closest("[data-a]"); if (!b) return;
  const cardEl = b.closest("[data-alert]"), id = cardEl.dataset.alert;
  if (b.dataset.a === "goster") {
    closeAlerts();
    if (state.area !== "sari") await setArea("sari"); // uyarılar sarı alandaki hastalara aittir
    select(id); $(`#queueBody tr[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: "center" }); return;
  }
  if (b.dataset.a === "yukselt") return doAction(id, "alan_yukselt");
  const g = cardEl.querySelector("select").value;
  if (!g) { toast("Uyarıyı geçmek için bir gerekçe seçin"); return; }
  await doAction(id, "gec", g);
}

/* ---------------- Örnek hastalar (form) ---------------- */
const PRESETS = {
  gogus: { cc: ["gogus_agrisi"], f: { ad: "Kemal D.", age: 67, sex: "E", arrival: "ambulans", temp_c: 36.7, heart_rate: 108, resp_rate: 22, spo2: 94, sbp: 102, dbp: 64, pain: 8,
    prior_visits_365: 2, prior_visits_30: 0, prior_admits_365: 1, prior_critical_365: 0, days_since_last_visit: 120, med_count: 5 }, on: ["med_antiplatelet", "med_antihypertensive", "dx_koroner", "dx_hipertansiyon"] },
  nefes: { cc: ["ates", "nefes_darligi"], f: { ad: "Hatice A.", age: 78, sex: "K", arrival: "ambulans", temp_c: 38.9, heart_rate: 118, resp_rate: 28, spo2: 89, sbp: 96, dbp: 58, pain: 3,
    prior_visits_365: 3, prior_visits_30: 1, prior_admits_365: 2, prior_critical_365: 0, days_since_last_visit: 21, med_count: 7 }, on: ["med_diuretic", "med_antihypertensive", "dx_koah_astim", "dx_kalp_yetmezligi"] },
  burkulma: { cc: ["ekstremite_yaralanma"], f: { ad: "Elif T.", age: 27, sex: "K", arrival: "ayakta", temp_c: 36.6, heart_rate: 78, resp_rate: 16, spo2: 99, sbp: 118, dbp: 76, pain: 6,
    prior_visits_365: 0, prior_visits_30: 0, prior_admits_365: 0, prior_critical_365: 0, days_since_last_visit: "", med_count: 0 }, on: [] },
};
function applyPreset(key) {
  const p = PRESETS[key], f = $("#triageForm");
  if (!p) return;
  for (const el of f.elements) if (el.type === "checkbox") el.checked = p.on.includes(el.name);
  for (const [k, v] of Object.entries(p.f)) if (f.elements[k]) f.elements[k].value = v;
  f.elements.alan.value = "sari";
  state.cc = p.cc.filter((id) => state.ccFlat.some((c) => c.id === id));
  renderCcSelected(); schedulePreview();
}

const BLOK_TR = { vitaller: "Vital bulgular", agri: "Ağrı", sikayet: "Başvuru şikâyeti", yas: "Yaş", cinsiyet_gelis_saat: "Cinsiyet, geliş şekli, saat",
  basvuru_yatis_gecmisi: "Önceki başvuru / yatış", ilac_gecmisi: "İlaç geçmişi", kronik_hastalik: "Kronik hastalıklar" };
function zamanBlock(m) {
  const zk = m.kritik.zaman, zy = m.yatis.zaman;
  if (!zk || !zk.test) return "";
  const row = (lbl, z) => `<tr><td>${lbl}</td><td class="num">${fmtNum(z.test.auroc)}</td><td class="num">${fmtNum(z.yalniz_ESI_auroc)}</td><td class="num">${fmtNum(z.test.kalibrasyon_egim, 2)}</td></tr>`;
  return `<h3 class="card-h">Zaman bazlı doğrulama · ${esc(zk.egitim_donemi)} ile eğitildi, ${esc(zk.test_donemi)} yıllarında test edildi</h3>
    <table class="simple"><thead><tr><th></th><th class="num">Model AUROC</th><th class="num">ESI AUROC</th><th class="num">Kalibrasyon eğimi</th></tr></thead><tbody>
      ${row("Kritik sonuç", zk)}${row("Yatış", zy)}</tbody></table>
    <div class="note">Gelecek yıllardaki, modelin hiç görmediği hastalarda ölçüldü. Gerçek kullanımda performansın zamanla korunup korunmadığının en yakın göstergesidir.</div>`;
}
function permBlock(m) {
  const p = m.kritik.permutasyon;
  if (!p) return "";
  const rows = Object.entries(p).filter(([k]) => k !== "temel_auroc").sort((a, b) => b[1].auroc_dususu - a[1].auroc_dususu);
  const mx = Math.max(...rows.map(([, v]) => v.auroc_dususu), 0.001);
  return `<h3 class="card-h">Model neye dayanıyor? (permütasyon testi, kritik sonuç)</h3>
    <div class="bars wide">${rows.map(([k, v]) => `<div class="row"><span>${esc(BLOK_TR[k] || k)}</span><div class="track"><div class="fill" style="width:${Math.max(0, v.auroc_dususu) / mx * 100}%"></div></div><b>${v.auroc_dususu < 0.0005 ? "≈0" : "−" + fmtNum(v.auroc_dususu, 3)}</b></div>`).join("")}</div>
    <div class="note">Her bilgi grubu hastalar arasında karıştırılınca AUROC'nin ne kadar düştüğü. Büyük düşüş, modelin o bilgiye dayandığını gösterir.</div>`;
}

/* ---------------- Yeni triaj çekmecesi ---------------- */
function openDrawer() {
  if (state.editId) { state.editId = null; $("#triageForm").reset(); } // düzeltmeden kalan değerler yeni kayda taşınmasın
  setDrawerMode(false);
  $("#drawer").classList.add("open"); $("#drawerBackdrop").hidden = false; $("#drawer").setAttribute("aria-hidden", "false");
  state.cc = []; renderCcSelected(); schedulePreview();
  setTimeout(() => $("#ccSearch").focus(), 200);
}
function closeDrawer() { $("#drawer").classList.remove("open"); $("#drawerBackdrop").hidden = true; $("#drawer").setAttribute("aria-hidden", "true"); }

function formRecord() {
  const f = $("#triageForm"), rec = { complaints: [...state.cc] };
  for (const el of f.elements) {
    if (!el.name) continue;
    if (el.type === "checkbox") rec[el.name] = (el.name.startsWith("med_") || el.name.startsWith("dx_")) ? (el.checked ? 1 : 0) : el.checked;
    else if (el.type === "number") rec[el.name] = el.value === "" ? null : Number(el.value);
    else rec[el.name] = el.value || null;
  }
  if (rec.med_count == null) for (const k of Object.keys(rec)) if (k.startsWith("med_") && k !== "med_count" && !rec[k]) rec[k] = null;
  return rec;
}

let previewT = null;
function schedulePreview() { clearTimeout(previewT); previewT = setTimeout(preview, 250); }
async function preview() {
  try {
    const s = await api("/api/score" + (state.editId ? "?pid=" + encodeURIComponent(state.editId) : ""), { method: "POST", body: JSON.stringify(formRecord()) });
    const top = s.gerekceler.filter((g) => g.yon === "artiriyor").slice(0, 2).map((g) => g.etiket === "Şikâyet" ? g.deger : `${g.etiket} ${g.deger}`).join(" · ");
    const kural = s.kirmizi_nedenler || [];
    $("#preview").className = "preview" + (s.gizli_risk || kural.length ? " hidden-risk" : "");
    const kaynak = [...new Set((s.kirmizi_olcutler || []).map((o) => o.kaynak).filter(Boolean))].join("; ");
    const taban = s.alan_tabani && $("#triageForm").elements.alan.value === "yesil" ? `<div class="pv-floor">${esc(s.alan_tabani.gerekce)}: hasta sarı alana kaydedilir.</div>` : "";
    $("#preview").innerHTML = kural.length ? `<span class="lv P1">Kırmızı</span>
      <div class="pv-reason" style="text-align:left"><b>Kırmızı alan ölçütü karşılandı:</b> ${esc(kural.join(", "))}<br>Kayıtta hasta doğrudan kırmızı alana alınır; sıra beklemez.${kaynak ? `<br><span class="muted">Kaynak: ${esc(kaynak)}</span>` : ""}</div>` : s.kapsam_disi ? `<span class="muted">${esc(s.kapsam_disi)} Skor gösterilmez.</span>` : `
      <span class="lv ${s.duzey}">${s.duzey}</span>
      <div><div class="pv-lbl">Öncelik</div><div class="pv-num">${Math.round(s.oncelik_puani)}</div></div>
      <div><div class="pv-lbl">Kritik</div><div class="pv-num">%${pctR(s.p_kritik, 1)}</div></div>
      <div><div class="pv-lbl">Yatış</div><div class="pv-num">%${pctR(s.p_yatis)}</div></div>
      <div class="pv-reason">${s.gizli_risk ? "<b>Gizli yüksek risk</b><br>" : ""}${esc(top)}${taban}</div>`;
  } catch { $("#preview").innerHTML = `<span class="muted">Skor hesaplanamadı. Kayıt yine de yapılabilir.</span>`; }
}

function renderCcSelected() {
  $("#ccSelected").innerHTML = state.cc.map((id) => `<span class="cc-tag">${esc(ccName(id))}<button type="button" data-rm="${id}" aria-label="Kaldır">✕</button></span>`).join("")
    || `<span class="muted" style="font-size:12.5px">En az bir şikâyet seçin (birden çok seçilebilir).</span>`;
  $$("#ccSelected [data-rm]").forEach((b) => b.onclick = () => { state.cc = state.cc.filter((x) => x !== b.dataset.rm); renderCcSelected(); schedulePreview(); });
}

function norm(s) { return s.toLocaleLowerCase("tr").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/ı/g, "i"); }
function renderCcResults() {
  const q = norm($("#ccSearch").value.trim());
  const box = $("#ccResults");
  if (!q) { box.hidden = true; return; }
  let html = "", n = 0;
  for (const [grp, items] of Object.entries(state.meta.sikayetler)) {
    const hits = items.filter((c) => norm(c.ad).includes(q) && !state.cc.includes(c.id));
    if (!hits.length) continue;
    html += `<div class="grp">${esc(grp)}</div>` + hits.map((c) => `<button type="button" data-cc="${c.id}" class="${n++ === 0 ? "hl" : ""}">${esc(c.ad)}</button>`).join("");
  }
  box.innerHTML = html || `<div class="grp">Sonuç yok</div>`;
  box.hidden = false;
  $$("#ccResults [data-cc]").forEach((b) => b.onmousedown = (e) => { e.preventDefault(); addCc(b.dataset.cc); });
}
function addCc(id) { if (!state.cc.includes(id)) state.cc.push(id); $("#ccSearch").value = ""; $("#ccResults").hidden = true; renderCcSelected(); schedulePreview(); }

async function save() {
  if (state.editId) return saveEdit();
  const rec = formRecord();
  if (!rec.complaints.length && !confirmNoCc()) return;
  $("#saveBtn").disabled = true;
  try {
    const p = await api("/api/patients", { method: "POST", body: JSON.stringify(rec) });
    closeDrawer();
    toast(p.alan_notu ? `${p.alan_notu}: hasta sarı alana kaydedildi` : p.kirmizi_kaynak === "kural" ? `Kırmızı alan ölçütü karşılandı (${p.kirmizi_nedenler.join(", ")}): hasta kırmızı alana alındı` : p.alan === "kirmizi" ? "Hasta kırmızı alana kaydedildi" : `Kuyruğa eklendi · ${p.etkin_duzey} · sıra ${p.alan === state.area ? "güncellendi" : "diğer alanda"}`);
    state.selected = p.id;
    await loadQueue();
  } catch (e) { toast("Kaydedilemedi: " + e.message); }
  finally { $("#saveBtn").disabled = false; }
}
function confirmNoCc() { toast("Şikâyet seçilmeden kayıt yapıldı; skor daha az güvenilir."); return true; }

/* ---------------- Model kartı & denetim ---------------- */
function bar(label, v, max, base) {
  return `<div class="row"><span>${esc(label)}</span><div class="track"><div class="fill ${base ? "base" : ""}" style="width:${(v / max) * 100}%"></div></div><b>${fmtNum(v, 3)}</b></div>`;
}
function olcutBlock() {
  const o = state.meta.kirmizi_olcutleri || [];
  if (!o.length) return "";
  return ` <b>Kırmızı alan ölçütleri</b> (yetişkin hastada biri karşılanırsa hasta kayıt anında kırmızı alana alınır):<ul class="olcut">${o.map((x) => `<li>${esc(x.gerekce)}${x.kaynak ? ` <span class="muted">· ${esc(x.kaynak)}</span>` : ""}</li>`).join("")}</ul>`;
}
function renderCard() {
  const m = state.meta.model;
  if (!m || !m.kritik) { $("#cardBody").innerHTML = "<p>Model kartı bulunamadı.</p>"; return; }
  const u = m.urun, g = u.gizli_risk_uyarisi_test, qs = u.kuyruk_simulasyonu_ESI3, lv = u.oncelik_duzeyleri_ESI3_test;
  $("#cardSub").textContent = `${m.surum} · ${m.veri} · eğitim ${m.n_egitim?.toLocaleString("tr-TR")} başvuru · test ${m.n_test?.toLocaleString("tr-TR")} başvuru (hasta bazlı ayrılmış, modelin hiç görmediği hastalar)`;
  const ci = (c) => (c ? `%95 GA ${fmtNum(c[0])}–${fmtNum(c[1])}` : "");
  $("#cardBody").innerHTML = `
    <div class="callout"><b>Ne tahmin ediyor?</b> (1) <b>Kritik sonuç</b>: gelişten sonraki 12 saat içinde yoğun bakım yatışı, ya da acil kalışı sırasında vazopresör/inotrop, entübasyon ilacı, resüsitasyon ilacı (adenozin, IV atropin/amiodaron, alteplaz, %50 dekstroz, IV nalokson, bikarbonat, mannitol) verilmesi, ya da gelişten sonraki 24 saat içinde ölüm. Aciliyetin göstergesidir: bu ilaçların yarısı ilk 1,5 saatte verilir, YBÜ yatışlarının yarısı ilk 6 saatte gerçekleşir. (2) <b>Yatış</b>: servis/YBÜ yatışı veya başka hastaneye sevk. Model ESI veya renk kodunu <b>kullanmaz</b>. <b>ESI nedir?</b> Modelin geliştirildiği ABD hastanesinde kullanılan beş basamaklı triaj ölçeğidir (1 en acil). Bu ekranda “sarı alan” denen grup o verideki ESI 3 hastalarıdır; ESI 2 bir üst aciliyet seviyesidir. Eşleşme yaklaşıktır, birebir değildir.</div>
    <div class="callout"><b>Alanı kim belirler?</b> Kırmızı, sarı ve yeşil alan kararını model vermez; triaj hemşiresi ve kırmızı alan ölçütleri verir. Model yalnızca aynı alandaki hastaların sırasını önerir ve sarı alanda gözden kaçabilecek yüksek riski “gizli risk” olarak işaretler.${olcutBlock()}</div>
    <div class="metric-grid">
      <div class="mcard"><div class="lbl">Kritik sonuç · AUROC</div><div class="big">${fmtNum(m.kritik.auroc)}</div><div class="sub">${ci(m.kritik.ci)}</div></div>
      <div class="mcard"><div class="lbl">Yatış · AUROC</div><div class="big">${fmtNum(m.yatis.auroc)}</div><div class="sub">${ci(m.yatis.ci)}</div></div>
      <div class="mcard"><div class="lbl">Kalibrasyon eğimi</div><div class="big">${fmtNum(m.kritik.kalibrasyon_egim, 2)} / ${fmtNum(m.yatis.kalibrasyon_egim, 2)}</div><div class="sub">kritik / yatış (ideal 1,00)</div></div>
      <div class="mcard"><div class="lbl">Kuyrukta kritik hastanın sırası</div><div class="big">${fmtNum(qs.kritik_hastanin_medyan_sirasi.model, 0)}. <span class="muted" style="font-size:14px">vs ${fmtNum(qs.kritik_hastanin_medyan_sirasi.rastgele, 0)}.</span></div><div class="sub">50 kişilik sarı alan, medyan</div></div>
    </div>
    <h3 class="card-h">Hemşirenin verdiği triaj seviyesiyle (ESI) karşılaştırma · test seti AUROC</h3>
    <div class="bars">
      ${bar("Kritik · yalnız ESI", m.kritik.karsilastirma.yalniz_ESI, 1, true)}
      ${bar("Kritik · model", m.kritik.auroc, 1)}
      ${bar("Yatış · yalnız ESI", m.yatis.karsilastirma.yalniz_ESI, 1, true)}
      ${bar("Yatış · model", m.yatis.auroc, 1)}
    </div>
    <h3 class="card-h">Sarı alan (ESI 3) içinde öncelik düzeyleri · test seti</h3>
    <table class="simple"><thead><tr><th>Düzey</th><th class="num">Hastaların payı</th><th class="num">Kritik sonuç</th><th class="num">Yatış</th></tr></thead><tbody>
      ${Object.entries(lv).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">%${pct(v.ESI3_icindeki_pay, 1)}</td><td class="num">${v.kritik_oran == null ? "–" : "%" + pct(v.kritik_oran, 2)}</td><td class="num">${v.yatis_oran == null ? "–" : "%" + pct(v.yatis_oran)}</td></tr>`).join("")}
      <tr class="muted"><td>Karşılaştırma: bir üst seviye (ESI 2)</td><td></td><td class="num">%${pct(g.ESI2_kritik, 2)}</td><td class="num">%${pct(g.ESI2_yatis)}</td></tr>
    </tbody></table>
    <h3 class="card-h">50 kişilik sarı alan kuyruğu simülasyonu (${qs.kuyruk_sayisi.toLocaleString("tr-TR")} kuyruk)</h3>
    <table class="simple"><thead><tr><th></th><th class="num">Model sırası</th><th class="num">Geliş sırası (rastgele)</th></tr></thead><tbody>
      <tr><td>Kritik hastanın medyan sırası</td><td class="num">${qs.kritik_hastanin_medyan_sirasi.model}</td><td class="num">${qs.kritik_hastanin_medyan_sirasi.rastgele}</td></tr>
      <tr><td>Kritik hastaların ilk 5'te olma oranı</td><td class="num">%${pct(qs.kritik_hastalarin_ilk5te_olma_orani.model)}</td><td class="num">%${pct(qs.kritik_hastalarin_ilk5te_olma_orani.rastgele)}</td></tr>
      <tr><td>İlk 10 hastada yatış oranı</td><td class="num">%${pct(qs.ilk10_yatis_orani.model)}</td><td class="num">%${pct(qs.ilk10_yatis_orani.rastgele)}</td></tr>
    </tbody></table>
    ${zamanBlock(m)}
    ${permBlock(m)}
    <div class="callout"><b>Sınırlamalar.</b> Tek merkez (ABD, MIMIC-IV-ED 2011–2019). Laboratuvar değerleri modele girmez (triaj anında yok). Yaş 89 üstünde maskeli olduğu için 90 ve üstü tek grup sayılır. Türkiye'de dış doğrulama ve yeniden kalibrasyon yapılmadı. Sarı alanda kritik olay seyrek (yaklaşık %${pct(u.referans_oranlar_kalibrasyon.kritik_ESI3_ort, 1)}), bu yüzden P1 uyarısı alan her hastanın gerçekten kritik olmasını beklemeyin; uyarı, bir üst aciliyet seviyesindeki (ESI 2) hasta kadar dikkat gerektiğini söyler.</div>`;
}

function auditDetail(a) {
  if (a.olay === "kayit_duzeltildi")
    return [...changeLines(a.degisen), scoreChange(a), a.uyari_yeniden_acildi ? "uyarı yeniden açıldı" : "", `model_surum=${a.model_surum}`].filter(Boolean).join(" · ");
  return Object.entries(a).filter(([k]) => !["zaman", "olay", "hasta"].includes(k)).map(([k, v]) => `${k}=${v}`).join(" · ");
}
async function openAudit() {
  const rows = await api("/api/audit?limit=150");
  $("#auditBody").innerHTML = rows.map((a) => `<tr><td>${esc(a.zaman.replace("T", " "))}</td><td>${esc(a.olay)}</td><td>${esc(a.hasta ?? "")}</td><td class="muted">${esc(auditDetail(a))}</td></tr>`).join("");
  $("#auditBackdrop").hidden = false;
}

/* ---------------- Başlat ---------------- */
function setArea(area) {
  $$(".area-tab").forEach((x) => x.classList.toggle("active", x.dataset.area === area));
  state.area = area; clearDetail();
  return loadQueue();
}

async function init() {
  state.meta = await api("/api/meta");
  state.ccFlat = Object.values(state.meta.sikayetler).flat();
  $("#dxChecks").innerHTML = Object.entries(state.meta.kronik).map(([k, v]) => `<label class="chk"><input type="checkbox" name="${k}"> ${esc(v)}</label>`).join("");
  renderCard();
  await loadQueue();
  tick(); setInterval(tick, 1000);
  setInterval(() => loadQueue().then(() => connLost(false)).catch((e) => { if (!e || e.status !== 401) connLost(true); }), 10000);

  $("#queueBody").addEventListener("click", (e) => { const tr = e.target.closest("tr[data-id]"); if (tr) select(tr.dataset.id); });
  $$(".area-tab").forEach((b) => b.addEventListener("click", () => { if (!b.disabled) setArea(b.dataset.area); }));
  $("#search").addEventListener("input", (e) => { state.search = e.target.value; renderQueue(); });
  $("#newBtn").addEventListener("click", openDrawer);
  $("#drawerClose").addEventListener("click", closeDrawer);
  $("#drawerBackdrop").addEventListener("click", closeDrawer);
  $("#triageForm").addEventListener("input", schedulePreview);
  $("#ccSearch").addEventListener("input", renderCcResults);
  $("#ccSearch").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); const b = $("#ccResults button.hl"); if (b) addCc(b.dataset.cc); }
    if (e.key === "Escape") $("#ccResults").hidden = true;
  });
  $("#ccSearch").addEventListener("blur", () => setTimeout(() => ($("#ccResults").hidden = true), 150));
  $("#saveBtn").addEventListener("click", save);
  $("#cardBtn").addEventListener("click", () => ($("#cardBackdrop").hidden = false));
  $("#auditBtn").addEventListener("click", openAudit);
  $$("[data-close]").forEach((b) => b.addEventListener("click", () => ($("#" + b.dataset.close).hidden = true)));
  $$(".modal-backdrop").forEach((m) => m.addEventListener("click", (e) => { if (e.target === m) m.hidden = true; }));
  $("#alertsBtn").addEventListener("click", openAlerts);
  $("#kpiP1Box").addEventListener("click", openAlerts);
  $("#alertsClose").addEventListener("click", closeAlerts);
  $("#alertsBackdrop").addEventListener("click", closeAlerts);
  $("#alertsBody").addEventListener("click", onAlertClick);
  $$("[data-preset]").forEach((b) => b.addEventListener("click", () => applyPreset(b.dataset.preset)));
  $("#resetBtn").addEventListener("click", async () => { await api("/api/demo/reset", { method: "POST" }); state.seen.clear(); state.firstLoad = true; clearDetail(); $("#alertsBody").innerHTML = ""; await loadQueue(); toast("Yeni sentetik kuyruk üretildi"); });
  $("#liveToggle").addEventListener("change", async (e) => {
    const acik = e.target.checked;
    try {
      await api("/api/demo/flow", { method: "POST", body: JSON.stringify({ acik }) });
      toast(acik ? "Canlı akış açık: hekim sıradaki hastayı alır, yeni hastalar gelir" : "Canlı akış durdu: kuyruk sabit kalır, bekleme süreleri işlemeye devam eder");
    } catch (err) { e.target.checked = !acik; toast("Hata: " + err.message); }
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeDrawer(); closeAlerts(); $("#cardBackdrop").hidden = true; $("#auditBackdrop").hidden = true; } });
}
// Demo açıkken sunucuya ulaşılamazsa (ör. bilgisayar uykuya geçti) üstte sade bir şerit görünür; bağlantı gelince kalkar.
function connLost(lost) {
  state.fails = lost ? state.fails + 1 : 0;
  let bar = $("#connBar");
  if (state.fails >= 2 && !bar) {
    document.body.insertAdjacentHTML("afterbegin", `<div id="connBar" role="status">Model sunucusuna ulaşılamıyor. Ekrandaki liste son alınan durumdur; bağlantı yeniden deneniyor…</div>`);
  } else if (!state.fails && bar) { bar.remove(); toast("Bağlantı yeniden kuruldu"); }
}

// Model sunucusu kapalıysa bozuk sayfa yerine: sade bir açıklama ve ekran görüntüleriyle kısa tur.
const TOUR = [
  ["kuyruk", "Bekleme kuyruğu", "Sarı alandaki hastalar öncelik düzeyine göre sıralanır. Her satırda öncelik puanı, kritik risk, yatış olasılığı ve bekleme süresi görünür."],
  ["hasta_detayi", "Hasta ayrıntısı", "Seçilen hastanın riskleri, önceliği belirleyen nedenler ve vital bulguları tek panelde."],
  ["uyarilar", "Gizli yüksek risk uyarıları", "Sarı alanda bekleyen ama riski yüksek hastalar ayrı bir alanda toplanır. Alan yükseltilir ya da gerekçe seçilerek geçilir."],
  ["triaj_formu", "Yeni triaj kaydı", "Form doldurulurken skor anında hesaplanır."],
  ["model_karti", "Model kartı", "Modelin ne tahmin ettiği, ne kadar iyi çalıştığı ve sınırları."],
];
function showTour() {
  const site = !!window.TRIAGE_AUTH_READY; // ekran görüntüleri yalnızca web sitesinde bulunur
  document.body.insertAdjacentHTML("beforeend", `<div id="tour" role="alert">
    <div class="tour-in">
      <div class="tour-head">
        <div class="tour-badge">Canlı demo şu anda kapalı</div>
        <h2>Demoyu çalıştıran sunucuya ulaşılamadı</h2>
        <p>Sorun sizin tarafınızda değil; girişiniz çalışıyor. Model sunucusu kısa süreliğine kapalı olabilir. Bu sayfa sunucuyu yarım dakikada bir yoklar ve sunucu açılınca demoyu kendiliğinden başlatır.${site ? " Beklerken demonun ekranlarına aşağıdan göz atabilirsiniz." : ""}</p>
        <div class="tour-actions"><button class="btn primary" id="tourRetry">Şimdi yeniden dene</button><a class="btn ghost" href="/">Siteye dön</a><span class="muted" id="tourState"></span></div>
      </div>
      ${site ? TOUR.map(([img, t, d], i) => `<figure class="tour-step"><figcaption><span>${i + 1}</span><div><b>${esc(t)}</b><p>${esc(d)}</p></div></figcaption>
        <img src="/assets/img/${img}.webp" alt="${esc(t)} ekran görüntüsü" loading="${i ? "lazy" : "eager"}"></figure>`).join("") + `<p class="tour-note">Ekran görüntülerindeki hastaların tümü uydurmadır.</p>` : ""}
    </div></div>`);
  const check = async () => {
    $("#tourState").textContent = "Sunucu yoklanıyor…";
    try {
      const r = await fetch("/api/health", { cache: "no-store" });
      const j = r.ok ? await r.json().catch(() => null) : null;
      if (j && j.durum === "ok") { location.reload(); return; }
    } catch { /* hâlâ kapalı */ }
    $("#tourState").textContent = "Sunucu hâlâ kapalı · son deneme " + new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
  };
  $("#tourRetry").addEventListener("click", check);
  setInterval(check, 30000);
}

init().catch((e) => {
  if (e && e.status === 401) return; // giriş sayfasına yönlendiriliyor
  // TypeError: tarayıcı sunucuya hiç bağlanamadı (ağ hatası). Yanıt JSON değilse istek model sunucusuna ulaşmamıştır.
  const down = !e || e.noServer || e instanceof TypeError || !e.message;
  if (down) return showTour();
  document.body.insertAdjacentHTML("beforeend", `<div id="startError" role="alert" style="position:fixed;inset:0;z-index:1000;display:flex;align-items:center;justify-content:center;padding:24px;background:rgba(15,23,42,.72)">
    <div style="max-width:460px;background:#fff;color:#0f172a;border-radius:14px;padding:28px;text-align:center;box-shadow:0 20px 60px rgba(0,0,0,.35);font:16px/1.5 system-ui,sans-serif">
      <h2 style="margin:0 0 10px;font-size:20px">Demo başlatılamadı</h2>
      <p style="margin:0 0 20px">${esc("Beklenmeyen bir hata oluştu: " + e.message)}</p>
      <a href="/" style="display:inline-block;margin:0 6px;padding:10px 18px;border-radius:8px;background:#0f172a;color:#fff;text-decoration:none">Siteye dön</a>
      <a href="" onclick="location.reload();return false" style="display:inline-block;margin:0 6px;padding:10px 18px;border-radius:8px;border:1px solid #cbd5e1;color:#0f172a;text-decoration:none">Yeniden dene</a>
    </div></div>`);
});
