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
from triage.model import LEVEL_ORDER, LEVELS, TriageModel
from triage.synthetic import make_patient, make_queue

ROOT = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("TRIAGE_MODEL", ROOT.parent / "models" / "triage_v1"))
STATIC = ROOT / "static"

REQUIRE_AUTH = os.environ.get("REQUIRE_AUTH", "0") == "1"
FIREBASE_PROJECT = os.environ.get("FIREBASE_PROJECT", "")
MAX_SESSIONS = int(os.environ.get("MAX_SESSIONS", "200"))
SESSION_TTL_S = 2 * 3600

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


def reset_demo(st: Session, n: int = 50, seed: int = 7):
    st.patients.clear()
    now = time.time()
    recs = make_queue(n, seed=seed, area="sari") + make_queue(14, seed=seed + 1, area="yesil")
    for rec in recs:
        if rec["alan"] == "yesil":
            rec["id"] = rec["id"].replace("S-", "Y-")
        rec["giris_ts"] = now - rec.pop("bekleme_dk") * 60
        rec["arrival_hour"] = datetime.fromtimestamp(rec["giris_ts"]).hour
        rec["durum"] = "bekliyor"
    rng = random.Random(seed)
    for rec, sc in zip(recs, st.model.score(recs)):  # toplu skorlama
        sc = sc.as_dict()
        # Gerçekçi başlangıç: işleyen bir serviste çoğu hasta hedef süresi içindedir.
        # Hedefi aşan bekleme, hastaların yaklaşık yedide biri dışında hedefin içine çekilir.
        target = LEVELS[sc["duzey"]]["hedef_dk"]
        wait = (now - rec["giris_ts"]) / 60
        if wait > target * 0.9 and rng.random() > 0.15:
            rec["giris_ts"] = now - rng.uniform(0.1, 0.9) * target * 60
        _score_and_store(st, rec, "demo_baslangic", sc)
    st.counter = 1000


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
    keep = {k: rec.get(k) for k in ["id", "ad", "sex", "age", "complaints", "arrival", "alan", "temp_c", "heart_rate",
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
    return {"sikayetler": groups, "duzeyler": LEVELS, "kronik": COMORB_LABELS_TR, "model": summary, "model_surum": st.model.version}


@app.get("/api/queue")
def queue(alan: str = "sari", st: Session = Depends(session)):
    now = time.time()
    with _lock:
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
    return {"hastalar": rows, "alan_sayilari": counts, "sunucu_zamani": now}


@app.post("/api/score")
def score_preview(t: TriageIn, pid: str | None = None, st: Session = Depends(session)):
    rec = t.model_dump()
    old = st.patients.get(pid) if pid else None
    # Kayıt düzeltmesinde önizleme, hastanın kendi geliş saatiyle hesaplanır (kaydedilecek skorla aynı olsun).
    rec["arrival_hour"] = old["arrival_hour"] if old else datetime.now().hour
    return st.model.score([rec])[0].as_dict()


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
        st.counter += 1
        rec = make_patient(st.rng, st.counter, wait_min=0, area="sari")
        rec.pop("bekleme_dk")
        rec["id"] = f"S-{st.counter}"
        rec["giris_ts"] = time.time()
        rec["arrival_hour"] = datetime.now().hour
        rec["durum"] = "bekliyor"
        _score_and_store(st, rec, "demo_gelis")
        return _public(rec, time.time())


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
