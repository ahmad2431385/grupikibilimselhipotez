"""Gerçek veri gerektirmeyen testler: özellik fonksiyonu, etiketler, skorlama ve API.

Model paketi burada sentetik hastalarla eğitilen küçük bir modelle taklit edilir.
"""
from __future__ import annotations

import os
import random

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
import pytest

from triage.features import COMPLAINT_IDS, FEATURES, make_features, map_complaint_text
from triage.outcomes import label_outcomes
from triage.synthetic import make_patient


# ---------- özellik fonksiyonu ----------
def test_complaint_mapping_basic():
    assert map_complaint_text("CHEST PAIN") == ["gogus_agrisi"]
    assert "stemi" in map_complaint_text("STEMI") and "stemi" not in map_complaint_text("NSTEMI")
    assert set(map_complaint_text("S/P FALL, HEAD INJURY")) >= {"dusme", "kafa_travmasi"}
    assert map_complaint_text("SYNCOPE") == ["senkop"]
    assert "senkop" not in map_complaint_text("PRESYNCOPE")
    assert map_complaint_text(None) == [] and map_complaint_text("") == []


def test_complaint_ids_unique():
    assert len(COMPLAINT_IDS) == len(set(COMPLAINT_IDS))


def test_make_features_columns_and_cleaning():
    recs = [
        {"temp_c": 39.0, "heart_rate": 120, "resp_rate": 24, "spo2": 90, "sbp": 100, "dbp": 60, "pain": 5,
         "sex": "E", "arrival": "ambulans", "arrival_hour": 3, "complaints": ["ates", "nefes_darligi"]},
        {"temp_c": 99.0, "heart_rate": 5000, "sbp": 151103, "pain": 13, "complaints": np.array(["gogus_agrisi"])},
        {},
    ]
    X = make_features(recs)
    assert list(X.columns) == FEATURES
    assert X.loc[0, "shock_index"] == pytest.approx(1.2)
    assert X.loc[0, "fever"] == 1 and X.loc[0, "spo2_lt92"] == 1 and X.loc[0, "night"] == 1
    assert X.loc[0, "cc_ates"] == 1 and X.loc[0, "cc_count"] == 2
    # fizyolojik aralık dışı değerler boş sayılır
    assert np.isnan(X.loc[1, "temp_c"]) and np.isnan(X.loc[1, "heart_rate"]) and np.isnan(X.loc[1, "sbp"])
    assert np.isnan(X.loc[1, "pain"])
    assert X.loc[1, "cc_gogus_agrisi"] == 1  # parquet'ten gelen numpy dizisi de çalışır
    assert X.loc[2, "cc_none"] == 1 and X.loc[2, "n_missing_vitals"] == 6


# ---------- etiketler ----------
def test_label_outcomes():
    stays = pd.DataFrame({"stay_id": [1, 2, 3, 4, 5], "hadm_id": [10, None, None, None, None],
                          "disposition": ["ADMITTED", "HOME", "TRANSFER", "EXPIRED", "LEFT WITHOUT BEING SEEN"]})
    pyxis = pd.DataFrame({"stay_id": [2, 2, 3], "name": ["NOREPINEPHRINE", "ACETAMINOPHEN", "BUPRENORPHINE-NALOXONE"]})
    y = label_outcomes(stays, pyxis)
    assert y.yatis.tolist() == [1, 0, 1, 0, 0]
    assert y.kritik.tolist() == [0, 1, 0, 1, 0]  # buprenorfin-nalokson kritik sayılmaz
    assert y.sonuc_bilinmiyor.tolist() == [0, 0, 0, 0, 1]


def test_icu_outcome():
    stays = pd.DataFrame({"stay_id": [1, 2, 3], "hadm_id": [10, 20, None], "disposition": ["ADMITTED"] * 3,
                          "intime": ["2150-01-01 10:00", "2150-01-01 10:00", "2150-01-01 10:00"]})
    icu = pd.DataFrame({"hadm_id": [10, 20], "intime": ["2150-01-01 18:00", "2150-01-03 10:00"]})
    y = label_outcomes(stays, pd.DataFrame({"stay_id": [], "name": []}), icu)
    assert y.ybu_12s.tolist() == [1, 0, 0] and y.kritik.tolist() == [1, 0, 0]


def test_prior_comorbidity_uses_only_past():
    from triage.comorbidity import prior_comorbidity
    stays = pd.DataFrame({"stay_id": [1, 2, 3], "subject_id": [7, 7, 7], "hadm_id": [100, None, 300],
                          "intime": ["2150-01-01", "2150-06-01", "2151-01-01"]})
    ed_dx = pd.DataFrame({"stay_id": [1], "subject_id": [7], "icd_code": ["I509"], "icd_version": [10]})
    hosp = pd.DataFrame({"subject_id": [7, 7], "hadm_id": [300, 999], "icd_code": ["C787", "F03"], "icd_version": [10, 10]})
    r = prior_comorbidity(stays, ed_dx, hosp, None)
    assert r.loc[1, "dx_kalp_yetmezligi"] == 0          # kendi başvurusunun tanısı kullanılmaz
    assert r.loc[2, "dx_kalp_yetmezligi"] == 1          # önceki başvurudan gelir
    assert r.loc[3, "dx_metastaz"] == 0                 # aynı (gelecekteki) yatışın tanısı sızmaz
    assert r[["dx_demans"]].sum().item() == 0           # zamanı bilinmeyen yatış kullanılmaz


def test_prior_comorbidity_admissions_timing():
    """admissions verilince yatış tanısı TABURCULUKTA bilinir; acil tanısı çıkışta bilinir."""
    from triage.comorbidity import prior_comorbidity
    stays = pd.DataFrame({"stay_id": [1, 2, 3], "subject_id": [7, 7, 7], "hadm_id": [None, None, None],
                          "intime": ["2150-01-01 10:00", "2150-01-01 12:00", "2150-03-01 10:00"],
                          "outtime": ["2150-01-01 14:00", "2150-01-01 16:00", "2150-03-01 12:00"]})
    ed_dx = pd.DataFrame({"stay_id": [1], "subject_id": [7], "icd_code": ["I509"], "icd_version": [10]})
    hosp = pd.DataFrame({"subject_id": [7], "hadm_id": [500], "icd_code": ["F03"], "icd_version": [10]})
    adm = pd.DataFrame({"subject_id": [7], "hadm_id": [500], "admittime": ["2150-01-20"], "dischtime": ["2150-02-20"]})
    r = prior_comorbidity(stays, ed_dx, hosp, None, adm)
    assert r.loc[2, "dx_kalp_yetmezligi"] == 0  # 1. başvuru henüz bitmemişken (çakışan) tanısı bilinmez
    assert r.loc[3, "dx_kalp_yetmezligi"] == 1
    assert r.loc[2, "dx_demans"] == 0 and r.loc[3, "dx_demans"] == 1  # taburculuktan sonra bilinir


def test_death_within_24h():
    stays = pd.DataFrame({"stay_id": [1, 2, 3], "subject_id": [1, 2, 3], "hadm_id": [10, 20, 30],
                          "disposition": ["ADMITTED"] * 3, "intime": ["2150-01-01 10:00"] * 3})
    adm = pd.DataFrame({"subject_id": [1, 2, 3], "hadm_id": [10, 20, 30],
                        "deathtime": ["2150-01-02 09:00", "2150-01-03 10:00", None]})
    y = label_outcomes(stays, pd.DataFrame({"stay_id": [], "name": []}), None, adm)
    assert y.olum_24s.tolist() == [1, 0, 0] and y.kritik.tolist() == [1, 0, 0]


def test_history_counts_are_strict(tmp_path):
    """Geçmiş sayımlar yalnızca bitmiş olayları sayar; yaş 90'da kesilir; ilaç geçmişi sızmaz."""
    from triage.build_dataset import _events_before, patient_age
    sid = np.array([1, 1, 1, 2])
    t = np.array([0, 100, 400 * 86400, 50])
    assert _events_before(sid, t, sid, t, 365).tolist() == [0, 1, 0, 0]  # 365 günü aşan sayılmaz, başka hasta karışmaz
    # olay zamanı tam olarak t ise sayılmaz (kesin önce)
    assert _events_before(np.array([1]), np.array([100]), np.array([1]), np.array([100]), 365).tolist() == [0]
    st = pd.DataFrame({"stay_id": [1, 2, 3], "subject_id": [1, 2, 3],
                       "intime": ["2150-05-01", "2152-05-01", "2150-05-01"]})
    pts = pd.DataFrame({"subject_id": [1, 2, 3], "anchor_age": [30, 89, 91], "anchor_year": [2150, 2150, 2150],
                        "anchor_year_group": ["2011 - 2013"] * 3})
    a = patient_age(st, pts)
    assert a.age.tolist() == [30, 90, 90]
    assert a.donem_yil.tolist() == [2012, 2014, 2012]


def test_age_feature():
    X = make_features([{"age": 95}, {"age": 40}, {"age": 5}, {}])
    assert X.age.tolist()[:2] == [90, 40] and np.isnan(X.age[2]) and np.isnan(X.age[3])


# ---------- sentetik model paketi ----------
@pytest.fixture(scope="session")
def bundle_dir(tmp_path_factory):
    rng = random.Random(0)
    recs = [make_patient(rng, i) for i in range(3000)]
    X = make_features(recs)
    sev = (np.nan_to_num(X.shock_index, nan=0.7) - 0.7) * 3 + (95 - np.nan_to_num(X.spo2, nan=97)) * 0.15 + X.arrival_ambulance
    nrng = np.random.default_rng(0)
    y_k = (sev + nrng.normal(0, 1, len(X)) > 2.2).astype(int)
    y_a = (sev + nrng.normal(0, 1, len(X)) > 0.6).astype(int)
    p = dict(objective="binary", verbose=-1, num_leaves=7, min_child_samples=20)
    models, calib = {}, {}
    for t, y in (("kritik", y_k), ("yatis", y_a)):
        m = lgb.train(p, lgb.Dataset(X.values, y), 40)
        models[t] = m.model_to_string()
        calib[t] = {"x": [0.0, 1.0], "y": [0.0, 1.0]}
    q = np.linspace(0, 1, 201)
    pk = lgb.Booster(model_str=models["kritik"]).predict(X.values)
    pa = lgb.Booster(model_str=models["yatis"]).predict(X.values)
    bundle = {"features": FEATURES, "models": models, "calibrators": calib, "version": "test",
              "thresholds": {"gizli_risk_kritik": float(np.quantile(pk, 0.95)), "gizli_risk_yatis": float(np.quantile(pa, 0.97)),
                             "oncelik_P2_puan": 75.0, "oncelik_P3_puan": 45.0, "agirlik_kritik": 0.7, "agirlik_yatis": 0.3,
                             "referans": {}},
              "reference_quantiles": {"kritik": np.quantile(pk, q).tolist(), "yatis": np.quantile(pa, q).tolist(), "q": q.tolist()}}
    d = tmp_path_factory.mktemp("model")
    joblib.dump(bundle, d / "bundle.joblib")
    return d


def test_scoring_and_reasons(bundle_dir):
    from triage.model import TriageModel
    m = TriageModel(bundle_dir / "bundle.joblib")
    sick = {"temp_c": 39.2, "heart_rate": 130, "resp_rate": 28, "spo2": 86, "sbp": 85, "dbp": 50, "pain": 3,
            "sex": "E", "arrival": "ambulans", "arrival_hour": 2, "complaints": ["ates", "bilinc_degisikligi"]}
    well = {"temp_c": 36.7, "heart_rate": 76, "resp_rate": 16, "spo2": 99, "sbp": 125, "dbp": 78, "pain": 4,
            "sex": "K", "arrival": "ayakta", "arrival_hour": 14, "complaints": ["ekstremite_yaralanma"]}
    s, w = m.score([sick, well])
    assert s.oncelik_puani > w.oncelik_puani
    assert s.p_kritik > w.p_kritik
    assert s.duzey in ("P1", "P2") and w.duzey in ("P3", "P4")
    assert any(g["yon"] == "artiriyor" for g in s.gerekceler)
    assert all(not g["ozellik"].startswith("cc_") or g["ozellik"][3:] in sick["complaints"] for g in s.gerekceler)
    # eksik veri görünür
    e = m.score([{"complaints": []}])[0]
    assert len(e.eksik_uyarilari) >= 5
    # kapsam dışı
    assert m.score([{**well, "age": 12}])[0].kapsam_disi


# ---------- API ----------
@pytest.fixture()
def client(bundle_dir, monkeypatch):
    monkeypatch.setenv("TRIAGE_MODEL", str(bundle_dir))
    import importlib

    import app.server as srv
    importlib.reload(srv)
    from fastapi.testclient import TestClient
    return TestClient(srv.app)


def test_api_flow(client):
    meta = client.get("/api/meta").json()
    assert "Kardiyovasküler" in meta["sikayetler"] and "P1" in meta["duzeyler"]
    q = client.get("/api/queue?alan=sari").json()
    assert len(q["hastalar"]) == 50
    order = [(r["etkin_duzey"], -r["skor"]["oncelik_puani"]) for r in q["hastalar"]]
    assert order == sorted(order, key=lambda t: (int(t[0][1]), t[1]))
    rec = {"age": 70, "sex": "E", "arrival": "ambulans", "complaints": ["nefes_darligi"], "temp_c": 38.6,
           "heart_rate": 125, "resp_rate": 28, "spo2": 87, "sbp": 92, "dbp": 55, "pain": 2}
    prev = client.post("/api/score", json=rec).json()
    assert 0 <= prev["p_kritik"] <= 1
    p = client.post("/api/patients", json=rec).json()
    assert p["id"].startswith("T-")
    assert client.post(f"/api/patients/{p['id']}/action", json={"eylem": "gec"}).status_code == 422
    assert client.post(f"/api/patients/{p['id']}/action", json={"eylem": "gec", "gerekce": "Ölçüm hatalı"}).json()["ok"]
    assert client.post(f"/api/patients/{p['id']}/action", json={"eylem": "muayeneye_al"}).json()["ok"]
    ids = [r["id"] for r in client.get("/api/queue?alan=sari").json()["hastalar"]]
    assert p["id"] not in ids
    log = client.get("/api/audit").json()
    assert any(a["olay"] == "kullanici_eylemi" and a["hasta"] == p["id"] for a in log)
    assert client.post("/api/demo/arrival").status_code == 200
    assert client.get("/").status_code == 200


def test_no_real_data_in_repo():
    """Depoda ham MIMIC dosyası veya model paketi bulunmamalı (PhysioNet DUA)."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bad = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in {".git", ".venv", "__pycache__", "node_modules", ".pytest_cache"}]
        for f in fn:
            if f.endswith((".csv.gz", ".parquet", ".joblib")) and "models" not in dp:
                bad.append(os.path.join(dp, f))
    assert not bad, bad


def test_build_dataset_end_to_end_no_leak(tmp_path):
    """Küçük uydurma MIMIC benzeri klasörde uçtan uca: geçmiş özellikler yalnızca bitmiş olaylardan gelir."""
    from triage.build_dataset import build
    ed = tmp_path / "ed"
    ed.mkdir()
    # hasta 7: A (yatış + kritik, 01-01 10:00–20:00), B (01-01 15:00, A bitmeden), C (01-03), D (ertesi yıl +400 gün)
    st = pd.DataFrame({
        "subject_id": [7, 7, 7, 7, 8], "hadm_id": [100, None, None, None, None], "stay_id": [1, 2, 3, 4, 5],
        "intime": ["2150-01-01 10:00", "2150-01-01 15:00", "2150-01-03 10:00", "2151-02-10 10:00", "2150-01-02 10:00"],
        "outtime": ["2150-01-01 20:00", "2150-01-01 18:00", "2150-01-03 12:00", "2151-02-10 12:00", "2150-01-02 11:00"],
        "gender": ["M"] * 4 + ["F"], "race": ["WHITE"] * 5, "arrival_transport": ["AMBULANCE"] * 5,
        "disposition": ["ADMITTED", "HOME", "HOME", "HOME", "HOME"]})
    tr = pd.DataFrame({"subject_id": st.subject_id, "stay_id": st.stay_id, "temperature": 98.6, "heartrate": 80,
                       "resprate": 16, "o2sat": 98, "sbp": 120, "dbp": 80, "pain": "3", "acuity": 3,
                       "chiefcomplaint": "CHEST PAIN"})
    px = pd.DataFrame({"subject_id": [7], "stay_id": [1], "name": ["NOREPINEPHRINE"]})
    mr = pd.DataFrame({"subject_id": [7, 7], "stay_id": [1, 1], "name": ["WARFARIN", "INSULIN"],
                       "etcdescription": ["Anticoagulants - Coumarin", "Insulins"]})
    dx = pd.DataFrame({"subject_id": [7], "stay_id": [1], "icd_code": ["I509"], "icd_version": [10]})
    for name, d in (("edstays", st), ("triage", tr), ("pyxis", px), ("medrecon", mr), ("diagnosis", dx)):
        d.to_csv(ed / f"{name}.csv.gz", index=False)
    adm = pd.DataFrame({"subject_id": [7], "hadm_id": [100], "admittime": ["2150-01-01 19:00"],
                        "dischtime": ["2150-01-02 12:00"], "deathtime": [None]})
    pts = pd.DataFrame({"subject_id": [7, 8], "anchor_age": [60, 40], "anchor_year": [2150, 2150],
                        "anchor_year_group": ["2014 - 2016"] * 2})
    adm.to_csv(tmp_path / "adm.csv.gz", index=False)
    pts.to_csv(tmp_path / "pts.csv.gz", index=False)
    out = build(ed, None, None, tmp_path / "pts.csv.gz", tmp_path / "adm.csv.gz").set_index("stay_id")
    assert out.loc[1, "kritik"] == 1 and out.loc[1, "yatis"] == 1
    # B: A henüz bitmedi → yatış/kritik/ilaç/tanı bilinmez; ama başvuru sayılır
    b = out.loc[2]
    assert b.prior_visits_365 == 1 and b.prior_admits_365 == 0 and b.prior_critical_365 == 0
    assert np.isnan(b.med_count) and b.dx_kalp_yetmezligi == 0
    # C: A'nın taburculuğu ve 24 sa penceresi geçti → hepsi bilinir
    c = out.loc[3]
    assert c.prior_visits_365 == 2 and c.prior_admits_365 == 1 and c.prior_critical_365 == 1
    assert c.med_count == 2 and c.med_anticoag == 1 and c.med_insulin == 1 and c.dx_kalp_yetmezligi == 1
    # D: 365 günü aşan olaylar sayılmaz, ilaç listesi bayat; kronik tanı kalıcıdır
    d = out.loc[4]
    assert d.prior_visits_365 == 0 and d.prior_admits_365 == 0 and d.prior_critical_365 == 0
    assert np.isnan(d.med_count) and d.dx_kalp_yetmezligi == 1
    assert out.loc[4, "age"] == 61 and out.loc[5, "prior_visits_365"] == 0  # hastalar arası karışma yok


def test_sari_recalibration_changes_display_not_ranking(bundle_dir, tmp_path):
    """Sarı alan yeniden kalibrasyonu yalnızca gösterilen olasılığı değiştirir; öncelik puanı ve düzey aynı kalır."""
    from triage.model import TriageModel
    b = joblib.load(bundle_dir / "bundle.joblib")
    b["recalibration_sari"] = {"kritik": {"a": -1.0, "b": 1.0}, "yatis": {"a": 0.0, "b": 1.0}}
    d = tmp_path / "m"
    d.mkdir()
    joblib.dump(b, d / "bundle.joblib")
    m0, m1 = TriageModel(bundle_dir / "bundle.joblib"), TriageModel(d / "bundle.joblib")
    rng = random.Random(3)
    recs = [make_patient(rng, i) for i in range(30)]
    for r in recs[:15]:
        r["alan"] = "sari"
    for r in recs[15:]:
        r["alan"] = "kirmizi"
    s0, s1 = m0.score(recs), m1.score(recs)
    for i, (a, c) in enumerate(zip(s0, s1)):
        assert a.oncelik_puani == c.oncelik_puani and a.duzey == c.duzey and a.p_yatis == pytest.approx(c.p_yatis)
        if i < 15 and 0.001 < a.p_kritik < 0.999:
            assert c.p_kritik < a.p_kritik
        if i >= 15:
            assert c.p_kritik == a.p_kritik


def test_api_requires_auth_and_isolates_users(client, monkeypatch):
    """Web sitesi modunda: belirteçsiz istek reddedilir; her kullanıcının kuyruğu ayrıdır."""
    import google.oauth2.id_token as idt
    import app.server as srv
    monkeypatch.setattr(srv, "REQUIRE_AUTH", True)

    def fake_verify(token, request, audience=None):
        if not token.startswith("ok-"):
            raise ValueError("geçersiz")
        return {"sub": token[3:]}
    monkeypatch.setattr(idt, "verify_firebase_token", fake_verify)
    assert client.get("/api/queue").status_code == 401
    assert client.get("/api/meta").status_code == 401
    assert client.get("/api/queue", headers={"Authorization": "Bearer kotu"}).status_code == 401
    assert client.get("/api/health").status_code == 200  # sağlık kontrolü açık
    ha, hb = {"Authorization": "Bearer ok-ayse"}, {"Authorization": "Bearer ok-mehmet"}
    rec = {"age": 50, "sex": "K", "arrival": "ayakta", "complaints": ["bas_agrisi"], "heart_rate": 80}
    p = client.post("/api/patients", json=rec, headers=ha).json()
    ids_a = {r["id"] for r in client.get("/api/queue", headers=ha).json()["hastalar"]}
    ids_b = {r["id"] for r in client.get("/api/queue", headers=hb).json()["hastalar"]}
    assert p["id"] in ids_a and p["id"] not in ids_b
    assert client.post(f"/api/patients/{p['id']}/action", json={"eylem": "muayeneye_al"}, headers=hb).status_code == 404
