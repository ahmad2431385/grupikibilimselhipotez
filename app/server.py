"""Triaj Öncelik Asistanı: demo sunucusu (FastAPI).

    TRIAGE_MODEL=/yol/triage_v1 uvicorn app.server:app --port 8000

ARAŞTIRMA PROTOTİPİDİR, klinik kullanım için onaylı değildir. Demo yalnızca sentetik hastalarla çalışır.
Hasta durumu bellek içindedir; her tahmin ve kullanıcı tepkisi denetim günlüğüne yazılır.
"""
from __future__ import annotations

import json
import os
import random
import threading
import time
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from triage.features import COMORB_LABELS_TR, COMPLAINTS
from triage.model import LEVEL_ORDER, LEVELS, TriageModel
from triage.synthetic import make_patient, make_queue

ROOT = Path(__file__).resolve().parent
MODEL_DIR = Path(os.environ.get("TRIAGE_MODEL", ROOT.parent / "models" / "triage_v1"))
STATIC = ROOT / "static"

app = FastAPI(title="Triaj Öncelik Asistanı", version="0.1.0")
_lock = threading.Lock()


class State:
    def __init__(self):
        self.model = TriageModel(MODEL_DIR / "bundle.joblib")
        card = MODEL_DIR / "model_card.json"
        self.card = json.loads(card.read_text()) if card.exists() else {}
        self.patients: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.rng = random.Random(42)
        self.counter = 0

    def log(self, event: str, pid: str | None, **kw):
        self.audit.append({"zaman": datetime.now().isoformat(timespec="seconds"), "olay": event, "hasta": pid,
                           "model_surum": self.model.version, **kw})
        self.audit = self.audit[-2000:]


S: State | None = None


def state() -> State:
    global S
    if S is None:
        S = State()
        reset_demo()
    return S


def _score_and_store(rec: dict, source: str, sc: dict | None = None) -> dict:
    st = S
    sc = sc or st.model.score([rec])[0].as_dict()
    rec["skor"] = sc
    st.patients[rec["id"]] = rec
    st.log("tahmin", rec["id"], kaynak=source, p_kritik=sc["p_kritik"], p_yatis=sc["p_yatis"],
           oncelik_puani=sc["oncelik_puani"], duzey=sc["duzey"], gizli_risk=sc["gizli_risk"])
    return rec


def reset_demo(n: int = 50, seed: int = 7):
    st = S
    st.patients.clear()
    now = time.time()
    recs = make_queue(n, seed=seed, area="sari") + make_queue(14, seed=seed + 1, area="yesil")
    for rec in recs:
        if rec["alan"] == "yesil":
            rec["id"] = rec["id"].replace("S-", "Y-")
        rec["giris_ts"] = now - rec.pop("bekleme_dk") * 60
        rec["arrival_hour"] = datetime.fromtimestamp(rec["giris_ts"]).hour
        rec["durum"] = "bekliyor"
    for rec, sc in zip(recs, st.model.score(recs)):  # toplu skorlama
        _score_and_store(rec, "demo_baslangic", sc.as_dict())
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
def meta():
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
def queue(alan: str = "sari"):
    st = state()
    now = time.time()
    with _lock:
        rows = [_public(r, now) for r in st.patients.values() if r["alan"] == alan and r["durum"] == "bekliyor"]
    rows.sort(key=lambda r: (LEVEL_ORDER.index(r["etkin_duzey"]), -r["skor"]["oncelik_puani"], -r["bekleme_dk"]))
    for i, r in enumerate(rows, 1):
        r["sira"] = i
    counts = {a: sum(1 for r in st.patients.values() if r["alan"] == a and r["durum"] == "bekliyor") for a in ("kirmizi", "sari", "yesil")}
    return {"hastalar": rows, "alan_sayilari": counts, "sunucu_zamani": now}


@app.post("/api/score")
def score_preview(t: TriageIn):
    st = state()
    rec = t.model_dump()
    rec["arrival_hour"] = datetime.now().hour
    return st.model.score([rec])[0].as_dict()


@app.post("/api/patients")
def add_patient(t: TriageIn):
    st = state()
    with _lock:
        st.counter += 1
        rec = t.model_dump()
        rec["id"] = f"T-{st.counter}"
        rec["ad"] = rec.get("ad") or f"Yeni hasta {st.counter}"
        rec["giris_ts"] = time.time()
        rec["arrival_hour"] = datetime.now().hour
        rec["durum"] = "bekliyor" if rec["alan"] != "kirmizi" else "kirmizi_alanda"
        _score_and_store(rec, "triage_formu")
        return _public(rec, time.time())


@app.post("/api/patients/{pid}/action")
def action(pid: str, a: ActionIn):
    st = state()
    with _lock:
        rec = st.patients.get(pid)
        if not rec:
            raise HTTPException(404, "Hasta bulunamadı")
        if a.eylem == "alan_yukselt":
            new = {"yesil": "sari", "sari": "kirmizi"}.get(rec["alan"], rec["alan"])
            rec["alan"] = new
            if new == "kirmizi":
                rec["durum"] = "kirmizi_alanda"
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
def demo_arrival():
    """Bekleme salonuna yeni bir sentetik hasta gelir (canlı akış simülasyonu)."""
    st = state()
    with _lock:
        st.counter += 1
        rec = make_patient(st.rng, st.counter, wait_min=0, area="sari")
        rec.pop("bekleme_dk")
        rec["id"] = f"S-{st.counter}"
        rec["giris_ts"] = time.time()
        rec["arrival_hour"] = datetime.now().hour
        rec["durum"] = "bekliyor"
        _score_and_store(rec, "demo_gelis")
        return _public(rec, time.time())


@app.post("/api/demo/reset")
def demo_reset():
    state()
    with _lock:
        reset_demo(seed=random.randint(1, 10_000))
        S.log("demo_sifirlandi", None)
    return {"ok": True}


@app.get("/api/audit")
def audit(limit: int = 100):
    return list(reversed(state().audit[-limit:]))


@app.get("/api/health")
def health():
    st = state()
    return {"durum": "ok", "model_surum": st.model.version}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
