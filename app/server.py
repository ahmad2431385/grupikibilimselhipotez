"""Triaj Öncelik Asistanı: demo sunucusu (FastAPI).

    TRIAGE_MODEL=/yol/triage_v1 uvicorn app.server:app --port 8000

ARAŞTIRMA PROTOTİPİDİR, klinik kullanım için onaylı değildir. Demo yalnızca sentetik hastalarla çalışır.
Hasta durumu bellek içindedir; her tahmin ve kullanıcı tepkisi denetim günlüğüne yazılır.

Web sitesi modu (Cloud Run):
    REQUIRE_AUTH=1 FIREBASE_PROJECT=<proje-kimliği>
Her istek Firebase kimlik belirteci (Authorization: Bearer <idToken>) taşımalıdır. Her kullanıcının kendi demo
kuyruğu vardır (bellekte, en fazla MAX_SESSIONS oturum, 2 saat hareketsizlikte silinir). Kalıcı veri tutulmaz.
"""
from __future__ import annotations

import json
import os
import random
import threading
import time
from datetime import datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from triage.features import COMORB_LABELS_TR, COMPLAINTS
from triage import kurallar
from triage.model import LEVEL_ORDER, LEVELS, TriageModel
from triage.synthetic import make_patient, make_queue, make_subtle

ROOT = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("TRIAGE_MODEL", ROOT.parent / "models" / "triage_v1"))
STATIC = ROOT / "static"

REQUIRE_AUTH = os.environ.get("REQUIRE_AUTH", "0") == "1"
FIREBASE_PROJECT = os.environ.get("FIREBASE_PROJECT", "")
MAX_SESSIONS = int(os.environ.get("MAX_SESSIONS", "200"))
SESSION_TTL_S = 2 * 3600
# Servis akışı benzetimi: demo açık kaldıkça hastalar saatlerce beklemiş görünmesin diye "hekim" sıradaki hastayı alır,
# yeni hastalar gelir. Kuyruk yaklaşık aynı büyüklükte kalır.
FLOW_TICK_S = 45            # sarı alanda bir hasta alınır, bir hasta gelir
FLOW_RANK_EVERY = 3         # her 3 adımda bir kuyruğun başındaki hasta alınır; diğer adımlarda hedefine en yakın olan
FLOW_YESIL_EVERY = 4        # yeşil alan daha yavaş akar (her 4 adımda bir)
FLOW_MAX_TICKS = 8          # kimse bakmazken demo durur: geri dönüldüğünde en çok bu kadar adım işletilir
ALERT_GRACE_MIN = 8         # açık gizli risk uyarısı olan hasta bu süre dolmadan benzetimce alınmaz (kullanıcı karar versin)
AREA_N = {"sari": 50, "yesil": 14}
RED_STAY_MIN = 20           # kırmızı alana alınan hasta bu süre sonunda listeden çıkar (müdahaleye / servise devredildi)
ALERT_KEEP = 2              # akış açıkken sarı alanda açık gizli risk uyarısı bunun altına düşerse ince bir örnek hasta gelir

app = FastAPI(title="Triaj Öncelik Asistanı", version="0.2.0",
              docs_url=None if REQUIRE_AUTH else "/docs", redoc_url=None, openapi_url=None if REQUIRE_AUTH else "/openapi.json")
_lock = threading.RLock()


class Session:
    """Bir kullanıcının demo kuyruğu ve denetim kaydı (yalnızca bellekte)."""

    def __init__(self, model: TriageModel):
        self.model = model
        self.patients: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.rng = random.Random(42)
        self.counter = 0
        self.last_seen = time.time()
        self.flow_on = True
        self.flow_ts = time.time()
        self.flow_n = 0

    def log(self, event: str, pid: str | None, **kw):
        self.audit.append({"zaman": datetime.now().isoformat(timespec="seconds"), "olay": event, "hasta": pid,
                           "model_surum": self.model.version, **kw})
        self.audit = self.audit[-2000:]


class State:
    def __init__(self):
        self.model = TriageModel(MODEL_DIR / "bundle.joblib")
        card = MODEL_DIR / "model_card.json"
        self.card = json.loads(card.read_text(encoding="utf-8")) if card.exists() else {}
        self.sessions: dict[str, Session] = {}


S: State | None = None


def state() -> State:
    global S
    if S is None:
        S = State()
    return S


def _verify(request: Request) -> str:
    """Oturum anahtarı: kimlik doğrulama açıksa Firebase kullanıcı kimliği (uid), değilse 'yerel'."""
    if not REQUIRE_AUTH:
        return "yerel"
    h = request.headers.get("authorization", "")
    if not h.lower().startswith("bearer "):
        raise HTTPException(401, "Oturum açmanız gerekiyor")
    try:
        from google.auth.transport import requests as g_requests
        from google.oauth2 import id_token
        claims = id_token.verify_firebase_token(h[7:].strip(), g_requests.Request(), audience=FIREBASE_PROJECT)
    except Exception:
        raise HTTPException(401, "Oturum geçersiz veya süresi dolmuş; lütfen yeniden giriş yapın")
    if not claims or not claims.get("sub"):
        raise HTTPException(401, "Oturum geçersiz")
    return claims["sub"]


def session(request: Request) -> Session:
    key = _verify(request)
    st = state()
    now = time.time()
    with _lock:
        for k in [k for k, v in st.sessions.items() if now - v.last_seen > SESSION_TTL_S]:
            del st.sessions[k]
        sess = st.sessions.get(key)
        if sess is None:
            if len(st.sessions) >= MAX_SESSIONS:
                oldest = min(st.sessions, key=lambda k: st.sessions[k].last_seen)
                del st.sessions[oldest]
            sess = Session(st.model)
            st.sessions[key] = sess
            reset_demo(sess)
        sess.last_seen = now
        return sess


def _score_and_store(st: Session, rec: dict, source: str, sc: dict | None = None) -> dict:
    sc = sc or st.model.score([rec])[0].as_dict()
    rec["skor"] = sc
    st.patients[rec["id"]] = rec
    st.log("tahmin", rec["id"], kaynak=source, p_kritik=sc["p_kritik"], p_yatis=sc["p_yatis"],
           oncelik_puani=sc["oncelik_puani"], duzey=sc["duzey"], gizli_risk=sc["gizli_risk"])
    return rec


def _apply_rules(st: Session, rec: dict, ts: float, source: str) -> list[str]:
    """Kural katmanı: kırmızı alan ölçütü karşılanıyorsa hasta doğrudan kırmızı alana alınır, nedeni kayda yazılır."""
    if rec.get("alan") == "kirmizi":
        return []
    olcutler = kurallar.eslesen_olcutler(rec)
    nedenler = [o["gerekce"] for o in olcutler]
    if nedenler:
        eski = rec.get("alan")
        rec["alan"], rec["durum"] = "kirmizi", "kirmizi_alanda"
        rec["kirmizi_ts"], rec["kirmizi_kaynak"], rec["kirmizi_nedenler"] = ts, "kural", nedenler
        rec["kirmizi_olcutler"] = olcutler
        st.log("kural_kirmizi_alan", rec.get("id"), kaynak=source, onceki_alan=eski, nedenler=nedenler,
               olcut_no=[o["no"] for o in olcutler])
    elif rec.get("alan") == "yesil":
        taban = kurallar.alan_tabani(rec)
        if taban:  # ör. ambulansla gelen hasta yeşil alana alınamaz
            rec["alan"], rec["alan_notu"] = "sari", taban["gerekce"]
            st.log("kural_alan_tabani", rec.get("id"), kaynak=source, onceki_alan="yesil", neden=taban["gerekce"])
    return nedenler


def reset_demo(st: Session, n: int = 50, seed: int = 7):
    st.patients.clear()
    now = time.time()
    # Kırmızı alan ölçütünü karşılayan uydurma hastalar sarı/yeşil kuyruğa girmez; yerlerine yenisi üretilir.
    recs, kirmizi = [], []
    for area, want, sd in (("sari", n, seed), ("yesil", AREA_N["yesil"], seed + 1)):
        got, tur = 0, 0
        while got < want and tur < 8:
            for rec in make_queue(want, seed=sd + 97 * tur, area=area):
                if got >= want:
                    break
                rec["id"] = f"{'S' if area == 'sari' else 'Y'}-{len(recs) + len(kirmizi) + 1:04d}"
                if kurallar.kirmizi_nedenleri(rec):
                    kirmizi.append(rec)
                elif area == "yesil" and kurallar.alan_tabani(rec):
                    continue  # yeşil alana alınamayacak hasta yeşil kuyruğa konmaz
                else:
                    recs.append(rec)
                    got += 1
            tur += 1
    kirmizi = kirmizi[:6]  # kırmızı alanda birkaç örnek yeter
    kirmizi_ids = {id(r) for r in kirmizi}
    for rec in recs + kirmizi:
        rec["giris_ts"] = now - rec.pop("bekleme_dk") * 60
        rec["arrival_hour"] = datetime.fromtimestamp(rec["giris_ts"]).hour
        rec["durum"] = "bekliyor"
    rng = random.Random(seed)
    for rec, sc in zip(recs + kirmizi, st.model.score(recs + kirmizi)):  # toplu skorlama
        sc = sc.as_dict()
        # Gerçekçi başlangıç: işleyen bir serviste hastaların çoğu hedef süresi içindedir.
        target = LEVELS[sc["duzey"]]["hedef_dk"]
        wait = (now - rec["giris_ts"]) / 60
        if sc["gizli_risk"]:
            # Gizli riskli hasta az önce kaydedilmiştir: uyarı yeni çıkmıştır, hasta dakikalardır bekliyor değildir.
            rec["giris_ts"] = now - rng.uniform(0.5, 5) * 60
        elif wait > target * 0.9:
            # Birkaç hasta hedefi az farkla aşmış olabilir (gerçekçi), ama kimse saatlerce beklemiş görünmez.
            rec["giris_ts"] = now - (rng.uniform(1.02, 1.2) if rng.random() < 0.06 else rng.uniform(0.1, 0.9)) * target * 60
        _score_and_store(st, rec, "demo_baslangic", sc)
        if id(rec) in kirmizi_ids:
            rec["giris_ts"] = now - rng.uniform(1, RED_STAY_MIN - 4) * 60
            _apply_rules(st, rec, rec["giris_ts"], "demo_baslangic")
    st.counter = 1000
    st.flow_ts, st.flow_n = now, 0


def _arrive(st: Session, area: str, ts: float, source: str, subtle: bool = False) -> dict:
    """Bekleme salonuna yeni bir uydurma hasta gelir (kural katmanından geçer)."""
    st.counter += 1
    rec = make_subtle(st.rng, st.counter, area=area) if subtle else make_patient(st.rng, st.counter, wait_min=0, area=area)
    rec.pop("bekleme_dk")
    rec["id"] = f"{'S' if area == 'sari' else 'Y'}-{st.counter}"
    rec["giris_ts"] = ts
    rec["arrival_hour"] = datetime.fromtimestamp(ts).hour
    rec["durum"] = "bekliyor"
    _score_and_store(st, rec, source)
    _apply_rules(st, rec, ts, source)
    return rec


def _rank_key(rec: dict, eff: dict):
    return (LEVEL_ORDER.index(eff["etkin_duzey"]), -rec["skor"]["oncelik_puani"], -eff["bekleme_dk"])


def _flow_tick(st: Session, t: float, secili: str | None):
    st.flow_n += 1
    for area in ("sari", "yesil"):
        if area == "yesil" and st.flow_n % FLOW_YESIL_EVERY:
            continue
        waiting = [r for r in st.patients.values() if r["alan"] == area and r["durum"] == "bekliyor"]
        eff = {r["id"]: _effective(r, t) for r in waiting}
        # Kullanıcının açtığı hasta ve henüz karar verilmemiş taze uyarılar alınmaz.
        cand = [r for r in waiting if r["id"] != secili and not (
            r["skor"]["gizli_risk"] and not r.get("geri_bildirim") and eff[r["id"]]["bekleme_dk"] < ALERT_GRACE_MIN)]
        if cand:
            # Hekim sırayla çalışır: bir adımda kuyruğun başındaki (önerilen) hastayı, bir adımda hedef süresine
            # oranla en uzun beklemiş hastayı alır; hedefi dolmak üzere olan hasta her zaman öne geçer. Böylece
            # kuyrukta her düzeyden hasta kalır ve bekleme süreleri hedefin içinde tutulur.
            urgent = [r for r in cand if eff[r["id"]]["kalan_dk"] < 2]
            if urgent:
                pick = min(urgent, key=lambda r: eff[r["id"]]["kalan_dk"])
            elif st.flow_n % FLOW_RANK_EVERY == 0:
                pick = min(cand, key=lambda r: _rank_key(r, eff[r["id"]]))
            else:
                pick = min(cand, key=lambda r: eff[r["id"]]["kalan_dk"] / eff[r["id"]]["hedef_dk"])
            pick["durum"] = "muayenede"
            st.log("akis_muayeneye_alindi", pick["id"], duzey=pick["skor"]["duzey"], bekleme_dk=eff[pick["id"]]["bekleme_dk"])
        if len(waiting) <= AREA_N[area]:
            # Kural katmanı gelen hastayı başka alana alabilir (ör. doğrudan kırmızıya); o zaman sıradaki hasta gelir.
            alerts = sum(1 for r in waiting if r["skor"]["gizli_risk"] and not r.get("geri_bildirim") and r["durum"] == "bekliyor")
            subtle = area == "sari" and alerts < ALERT_KEEP and st.rng.random() < 0.3
            for _ in range(3):
                if _arrive(st, area, t, "akis_gelis", subtle=subtle)["alan"] == area:
                    break
                subtle = False
    # Kırmızı alan hastası beklemez: bir süre sonra müdahaleye / servise devredilmiş sayılır ve listeden çıkar.
    for r in st.patients.values():
        if r["durum"] == "kirmizi_alanda" and (t - (r.get("kirmizi_ts") or t)) / 60 > RED_STAY_MIN:
            r["durum"] = "muayenede"
            st.log("akis_kirmizi_devredildi", r["id"])
    # Muayeneye alınan eski kayıtlar bellekte birikmesin.
    done = [k for k, r in st.patients.items() if r["durum"] == "muayenede"]
    for k in done[:-150]:
        del st.patients[k]


def _flow(st: Session, now: float, secili: str | None = None):
    """Geçen süre kadar akış adımı işletir. Ekran kapalıyken (uzun ara) demo saati durur: hastalar yaşlanmaz."""
    gap = now - st.flow_ts
    limit = FLOW_MAX_TICKS * FLOW_TICK_S
    if gap > limit:
        shift = gap - limit
        for r in st.patients.values():
            r["giris_ts"] += shift
            if r.get("kirmizi_ts"):
                r["kirmizi_ts"] += shift
        st.flow_ts += shift
    if not st.flow_on:
        st.flow_ts = now
        return
    while now - st.flow_ts >= FLOW_TICK_S:
        st.flow_ts += FLOW_TICK_S
        _flow_tick(st, st.flow_ts, secili)


def _effective(rec: dict, now: float) -> dict:
    sc = rec["skor"]
    wait = (now - rec["giris_ts"]) / 60
    lvl = sc["duzey"]
    target = LEVELS[lvl]["hedef_dk"]
    overdue = wait > target
    eff = lvl
    if overdue and lvl in ("P3", "P4"):
        # yaşlanma: hedef süreyi aşan hasta bir düzey yükselir (en fazla P2'ye)
        eff = LEVEL_ORDER[LEVEL_ORDER.index(lvl) - 1]
    return {"bekleme_dk": round(wait, 1), "hedef_dk": target, "sure_asildi": overdue, "etkin_duzey": eff,
            "kalan_dk": round(target - wait, 1)}


def _public(rec: dict, now: float) -> dict:
    keep = {k: rec.get(k) for k in ["id", "ad", "sex", "age", "complaints", "arrival", "alan", "alan_notu", "temp_c", "heart_rate",
                                    "resp_rate", "spo2", "sbp", "dbp", "pain", "pain_unassessable", "prior_visits_365",
                                    "prior_visits_30", "prior_admits_365", "prior_critical_365", "days_since_last_visit",
                                    "med_count", "med_anticoag", "med_insulin", "med_opioid", "med_benzo",
                                    "med_antihypertensive", "med_diuretic", "med_antiplatelet", "durum", "geri_bildirim",
                                    "senaryo", "arrival_hour"]}
    keep["onceki_tanilar"] = [COMORB_LABELS_TR[k] for k in COMORB_LABELS_TR if rec.get(k)]
    keep["skor"] = rec["skor"]
    keep.update(_effective(rec, now))
    if rec.get("kirmizi_ts"):
        keep["kirmizi_ts"] = rec["kirmizi_ts"]
        keep["kirmizi_dk"] = round((now - rec["kirmizi_ts"]) / 60, 1)
        keep["kirmizi_kaynak"] = rec.get("kirmizi_kaynak")
        keep["kirmizi_nedenler"] = rec.get("kirmizi_nedenler") or []
        keep["kirmizi_olcutler"] = rec.get("kirmizi_olcutler") or []
    if rec.get("duzeltmeler"):
        keep["duzeltmeler"] = rec["duzeltmeler"]
    return keep


# ---------------- API ----------------
class TriageIn(BaseModel):
    ad: str | None = None
    age: int | None = Field(None, ge=0, le=120)
    sex: str | None = None
    arrival: str = "ayakta"
    alan: str = "sari"
    complaints: list[str] = []
    temp_c: float | None = None
    heart_rate: float | None = None
    resp_rate: float | None = None
    spo2: float | None = None
    sbp: float | None = None
    dbp: float | None = None
    pain: float | None = None
    pain_unassessable: bool = False
    pregnant: bool = False
    trauma_team: bool = False
    prior_visits_365: int | None = 0
    prior_visits_30: int | None = 0
    prior_admits_365: int | None = 0
    prior_critical_365: int | None = 0
    days_since_last_visit: float | None = None
    med_count: int | None = None
    med_anticoag: int | None = None
    med_insulin: int | None = None
    med_opioid: int | None = None
    med_benzo: int | None = None
    med_antihypertensive: int | None = None
    med_diuretic: int | None = None
    med_antiplatelet: int | None = None
    dx_kalp_yetmezligi: int | None = None
    dx_aritmi: int | None = None
    dx_koroner: int | None = None
    dx_serebrovaskuler: int | None = None
    dx_hipertansiyon: int | None = None
    dx_diyabet: int | None = None
    dx_kronik_bobrek: int | None = None
    dx_koah_astim: int | None = None
    dx_karaciger: int | None = None
    dx_kanser: int | None = None
    dx_metastaz: int | None = None
    dx_demans: int | None = None
    dx_tromboemboli: int | None = None
    dx_anemi: int | None = None
    dx_alkol_madde: int | None = None
    dx_psikoz_duygudurum: int | None = None
    dx_sepsis: int | None = None
    dx_immun: int | None = None


class ActionIn(BaseModel):
    eylem: str  # alan_yukselt | gec | muayeneye_al | geri_al
    gerekce: str | None = None


@app.get("/api/meta")
def meta(_uid: str = Depends(_verify)):
    st = state()
    groups: dict[str, list] = {}
    for c in COMPLAINTS:
        groups.setdefault(c.group, []).append({"id": c.id, "ad": c.tr})
    card = st.card
    summary = {}
    if card:
        mk = card["modeller"]
        summary = {
            "surum": card.get("surum"), "veri": card.get("veri"), "egitim_tarihi": card.get("egitim_tarihi"),
            "n_egitim": card.get("n_egitim"), "n_test": card.get("n_test"),
            "kritik": {"auroc": mk["kritik"]["test"]["auroc"], "ci": mk["kritik"]["test"].get("auroc_ci95"),
                       "esi3_auroc": mk["kritik"]["ESI3_test"].get("auroc"), "karsilastirma": mk["kritik"]["karsilastirma_auroc"],
                       "kalibrasyon_egim": mk["kritik"]["test"]["kalibrasyon_egim"], "oran": mk["kritik"]["test"]["oran"],
                       "zaman": mk["kritik"].get("zaman_bazli_dogrulama"), "permutasyon": mk["kritik"].get("permutasyon_onemi"),
                       "esi_farki": mk["kritik"].get("model_vs_ESI_eslestirilmis_bootstrap")},
            "yatis": {"auroc": mk["yatis"]["test"]["auroc"], "ci": mk["yatis"]["test"].get("auroc_ci95"),
                      "esi3_auroc": mk["yatis"]["ESI3_test"].get("auroc"), "karsilastirma": mk["yatis"]["karsilastirma_auroc"],
                      "kalibrasyon_egim": mk["yatis"]["test"]["kalibrasyon_egim"], "oran": mk["yatis"]["test"]["oran"],
                       "zaman": mk["yatis"].get("zaman_bazli_dogrulama"), "permutasyon": mk["yatis"].get("permutasyon_onemi"),
                       "esi_farki": mk["yatis"].get("model_vs_ESI_eslestirilmis_bootstrap")},
            "urun": card.get("urun", {}),
        }
    return {"sikayetler": groups, "duzeyler": LEVELS, "kronik": COMORB_LABELS_TR, "model": summary, "model_surum": st.model.version,
            "kirmizi_olcutleri": kurallar.olcut_listesi()}


@app.get("/api/queue")
def queue(alan: str = "sari", secili: str | None = None, st: Session = Depends(session)):
    now = time.time()
    with _lock:
        _flow(st, now, secili)
        # Kırmızı alan hastası beklemez: öncelik kuyruğu yoktur, alınan hastalar sırasız listelenir (en yeni üstte).
        active = "kirmizi_alanda" if alan == "kirmizi" else "bekliyor"
        rows = [_public(r, now) for r in st.patients.values() if r["alan"] == alan and r["durum"] == active]
        counts = {a: sum(1 for r in st.patients.values()
                         if r["alan"] == a and r["durum"] == ("kirmizi_alanda" if a == "kirmizi" else "bekliyor"))
                  for a in ("kirmizi", "sari", "yesil")}
    if alan == "kirmizi":
        rows.sort(key=lambda r: -(r.get("kirmizi_ts") or 0))
    else:
        rows.sort(key=lambda r: (LEVEL_ORDER.index(r["etkin_duzey"]), -r["skor"]["oncelik_puani"], -r["bekleme_dk"]))
        for i, r in enumerate(rows, 1):
            r["sira"] = i
    return {"hastalar": rows, "alan_sayilari": counts, "sunucu_zamani": now, "akis": st.flow_on}


@app.post("/api/score")
def score_preview(t: TriageIn, pid: str | None = None, st: Session = Depends(session)):
    rec = t.model_dump()
    old = st.patients.get(pid) if pid else None
    # Kayıt düzeltmesinde önizleme, hastanın kendi geliş saatiyle hesaplanır (kaydedilecek skorla aynı olsun).
    rec["arrival_hour"] = old["arrival_hour"] if old else datetime.now().hour
    out = st.model.score([rec])[0].as_dict()
    # Kural katmanı: ölçüt karşılanıyorsa form bunu kayıttan önce gösterir.
    olcutler = [] if (old or rec).get("alan") == "kirmizi" else kurallar.eslesen_olcutler(rec)
    out["kirmizi_nedenler"] = [o["gerekce"] for o in olcutler]
    out["kirmizi_olcutler"] = olcutler
    out["alan_tabani"] = None if olcutler else kurallar.alan_tabani(rec)
    return out


@app.post("/api/patients")
def add_patient(t: TriageIn, st: Session = Depends(session)):
    with _lock:
        st.counter += 1
        rec = t.model_dump()
        rec["id"] = f"T-{st.counter}"
        rec["ad"] = rec.get("ad") or f"Yeni hasta {st.counter}"
        rec["giris_ts"] = time.time()
        rec["arrival_hour"] = datetime.now().hour
        rec["durum"] = "bekliyor" if rec["alan"] != "kirmizi" else "kirmizi_alanda"
        if rec["alan"] == "kirmizi":
            rec["kirmizi_ts"], rec["kirmizi_kaynak"] = rec["giris_ts"], "triaj"
        _score_and_store(st, rec, "triage_formu")
        _apply_rules(st, rec, rec["giris_ts"], "triage_formu")
        return _public(rec, time.time())


def _same(a, b) -> bool:
    """Düzeltmede 'değişti mi' karşılaştırması: boş/0/False aynı sayılmaz, ama 88 ile 88.0 aynıdır."""
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, list) and isinstance(b, list):
        return sorted(a) == sorted(b)
    return a == b


# Formda işaret kutusu olan alanlar: işaretsiz kutu "yok" demektir; kayıtta hiç bulunmaması ile aynıdır.
_FLAG_FIELDS = {"pregnant", "trauma_team", "pain_unassessable"} | {k for k in TriageIn.model_fields if k.startswith("dx_")}
_SCORE_KEYS = ("duzey", "oncelik_puani", "p_kritik", "p_yatis", "gizli_risk")


@app.get("/api/patients/{pid}")
def get_patient(pid: str, st: Session = Depends(session)):
    """Kayıt düzeltme formunu doldurmak için hastanın triaj kaydı (formdaki alanlar)."""
    with _lock:
        rec = st.patients.get(pid)
        if not rec:
            raise HTTPException(404, "Hasta bulunamadı")
        kayit = {k: rec.get(k) for k in TriageIn.model_fields}
        for k in ("pregnant", "trauma_team", "pain_unassessable"):  # uydurma hastalarda bu alanlar hiç olmayabilir
            kayit[k] = bool(kayit[k])
        return {"id": pid, "kayit": kayit, "duzeltmeler": rec.get("duzeltmeler", [])}


@app.put("/api/patients/{pid}")
def edit_patient(pid: str, t: TriageIn, st: Session = Depends(session)):
    """Kayıtlı hastanın triaj bilgisini düzeltir: skor yeniden hesaplanır, eski ve yeni değerler kayda geçer.

    Geliş zamanı (bekleme süresi), triaj alanı ve hastanın durumu değişmez; alan değişikliği ayrı bir eylemdir.
    """
    with _lock:
        rec = st.patients.get(pid)
        if not rec:
            raise HTTPException(404, "Hasta bulunamadı")
        sent = t.model_dump(exclude_unset=True)
        sent.pop("alan", None)
        if not sent.get("ad"):
            sent.pop("ad", None)
        degisen = {}
        for k, v in sent.items():
            old = rec.get(k)
            same = (bool(old) == bool(v)) if k in _FLAG_FIELDS else _same(old, v)
            if not same:
                degisen[k] = {"eski": old, "yeni": v}
        if not degisen:
            return {"degisti": False, "degisen": {}, "hasta": _public(rec, time.time())}
        eski = {k: rec["skor"].get(k) for k in _SCORE_KEYS}
        for k, d in degisen.items():
            rec[k] = d["yeni"]
        sc = st.model.score([rec])[0].as_dict()
        rec["skor"] = sc
        yeni = {k: sc.get(k) for k in _SCORE_KEYS}
        # Uyarı eski değerlerle geçildiyse, değerler değişince yeniden değerlendirmeye açılır.
        reopened = bool(rec.get("geri_bildirim") and rec["geri_bildirim"].get("eylem") == "gec")
        if reopened:
            rec.pop("geri_bildirim")
        entry = {"zaman": datetime.now().isoformat(timespec="seconds"), "degisen": degisen, "eski_skor": eski, "yeni_skor": yeni}
        rec.setdefault("duzeltmeler", []).append(entry)
        rec["duzeltmeler"] = rec["duzeltmeler"][-20:]
        st.log("kayit_duzeltildi", pid, degisen=degisen, eski_skor=eski, yeni_skor=yeni, uyari_yeniden_acildi=reopened)
        if rec["durum"] == "bekliyor":  # düzeltilen değer kırmızı alan ölçütünü karşılıyorsa hasta kırmızıya alınır
            _apply_rules(st, rec, time.time(), "kayit_duzeltme")
        return {"degisti": True, "degisen": degisen, "eski_skor": eski, "yeni_skor": yeni, "hasta": _public(rec, time.time())}


@app.post("/api/patients/{pid}/action")
def action(pid: str, a: ActionIn, st: Session = Depends(session)):
    with _lock:
        rec = st.patients.get(pid)
        if not rec:
            raise HTTPException(404, "Hasta bulunamadı")
        if a.eylem == "alan_yukselt":
            new = {"yesil": "sari", "sari": "kirmizi"}.get(rec["alan"], rec["alan"])
            rec["alan"] = new
            if new == "kirmizi":
                rec["durum"] = "kirmizi_alanda"
                rec["kirmizi_ts"], rec["kirmizi_kaynak"] = time.time(), "yukseltildi"
            rec["geri_bildirim"] = {"eylem": a.eylem, "zaman": time.time()}
        elif a.eylem == "gec":
            if not a.gerekce:
                raise HTTPException(422, "Uyarıyı geçmek için gerekçe seçilmeli")
            rec["geri_bildirim"] = {"eylem": a.eylem, "gerekce": a.gerekce, "zaman": time.time()}
        elif a.eylem == "muayeneye_al":
            rec["durum"] = "muayenede"
        elif a.eylem == "geri_al":
            rec["durum"] = "bekliyor"
        else:
            raise HTTPException(422, "Bilinmeyen eylem")
        st.log("kullanici_eylemi", pid, eylem=a.eylem, gerekce=a.gerekce, duzey=rec["skor"]["duzey"],
               gizli_risk=rec["skor"]["gizli_risk"])
    return {"ok": True}


@app.post("/api/demo/arrival")
def demo_arrival(st: Session = Depends(session)):
    """Bekleme salonuna yeni bir sentetik hasta gelir (canlı akış simülasyonu)."""
    with _lock:
        return _public(_arrive(st, "sari", time.time(), "demo_gelis"), time.time())


class FlowIn(BaseModel):
    acik: bool


@app.post("/api/demo/flow")
def demo_flow(f: FlowIn, st: Session = Depends(session)):
    """Servis akışı benzetimini açar/kapatır (hekim sıradaki hastayı alır, yeni hasta gelir)."""
    with _lock:
        st.flow_on, st.flow_ts = f.acik, time.time()
        st.log("akis_" + ("acildi" if f.acik else "kapatildi"), None)
    return {"akis": st.flow_on}


@app.post("/api/demo/reset")
def demo_reset(st: Session = Depends(session)):
    with _lock:
        reset_demo(st, seed=random.randint(1, 10_000))
        st.log("demo_sifirlandi", None)
    return {"ok": True}


@app.get("/api/audit")
def audit(limit: int = 100, st: Session = Depends(session)):
    return list(reversed(st.audit[-limit:]))


@app.get("/api/health")
def health():
    st = state()
    return {"durum": "ok", "model_surum": st.model.version}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
