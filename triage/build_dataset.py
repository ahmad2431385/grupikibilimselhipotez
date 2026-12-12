"""MIMIC-IV-ED v2.2 → kanonik triage kaydı + etiketler.

YEREL çalışır (PhysioNet DUA). Çıktı parquet'i repoya girmez (.gitignore).

    python -m triage.build_dataset --ed /yol/mimic-iv-ed-2.2/ed --out data/triage_dataset.parquet

Sızıntı kuralı: her özellik yalnızca triage anında bilinen bilgiden üretilir.
- İlaç geçmişi: aynı başvurunun medrecon'u KULLANILMAZ (acil kalışı sırasında dolduruluyor ve yatanlarda
  daha sık dolu). Yerine, hastanın son 365 gündeki ÖNCEKİ başvurularında kaydedilen ilaç listesi kullanılır.
  Bu, canlıda "triage öncesi e-Reçete geçmişi"nin karşılığıdır.
- Geçmiş kullanım: yalnızca bu başvurudan ÖNCE KESİNLEŞMİŞ olaylar sayılır:
    * önceki başvuru sayısı: önceki başvurunun giriş saati < bu başvurunun giriş saati
    * önceki yatış: (admissions varsa) taburculuk saati < giriş saati; yoksa önceki acil başvurusunun çıkış saati
    * önceki kritik olay: önceki başvurunun çıkış saati VE giriş+24 sa (ölüm/YBÜ penceresi kapanmış) < giriş saati
    * ilaç geçmişi: çıkış saati bu başvurudan önce olan en son başvurunun ilaç listesi
- Yaş: patients.anchor_age + (başvuru yılı − anchor_year). MIMIC 89 yaş üstünü maskelediği için 90'da kesilir (90 = "90+").
- Dönem: anchor_year_group'tan tahmini gerçek yıl (zaman bazlı doğrulama için; modele girmez).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .comorbidity import prior_comorbidity
from .features import map_complaint_text
from .outcomes import label_outcomes

DAY = 86400

MED_CLASS_PATTERNS = {
    "med_anticoag": r"Anticoagulant",
    "med_insulin": r"^Insulin(?! Response)|Insulins|Insulin Analogs",
    "med_opioid": r"Opioid(?! Antagonist)",
    "med_benzo": r"Benzodiazepine",
    "med_antihypertensive": r"ACE Inhibitor|Angiotensin II Receptor|Beta Blocker|Calcium Channel Blocker|Alpha-Beta Blocker",
    "med_diuretic": r"Diuretic",
    "med_antiplatelet": r"Platelet Aggregation",
}


def _pain(raw: pd.Series) -> tuple[pd.Series, pd.Series]:
    s = raw.astype(str).str.strip().str.lower()
    rng = s.str.extract(r"^(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)$").astype(float)
    num = pd.to_numeric(s, errors="coerce")
    num = num.fillna(rng.mean(axis=1))
    num = num.where(num.between(0, 10))
    unassess = raw.notna() & num.isna() & ~s.isin(["nan", "", "none"])
    return num, unassess


AGE_CAP = 90


def _events_before(subj_q: np.ndarray, t_q: np.ndarray, subj_e: np.ndarray, t_e: np.ndarray, days: int) -> np.ndarray:
    """Her sorgu (hasta, t) için aynı hastanın [t - days, t) aralığındaki olay sayısı. Sınır: olay zamanı < t (kesin)."""
    ranks = pd.Index(np.unique(np.concatenate([subj_q, subj_e])))
    rq = ranks.get_indexer(subj_q).astype(np.int64)
    re_ = ranks.get_indexer(subj_e).astype(np.int64)
    ke = np.sort(re_ * 10**11 + t_e.astype(np.int64))
    kq = rq * 10**11 + t_q.astype(np.int64)
    right = np.searchsorted(ke, kq, side="left")
    left = np.searchsorted(ke, kq - days * DAY, side="left")
    return right - left


def patient_age(stays: pd.DataFrame, patients: pd.DataFrame) -> pd.DataFrame:
    """stay_id indeksli: age (18–90, 90 = 90+), donem_yil (tahmini gerçek yıl)."""
    p = patients.set_index("subject_id")[["anchor_age", "anchor_year", "anchor_year_group"]]
    m = stays[["stay_id", "subject_id", "intime"]].join(p, on="subject_id")
    yr = pd.to_datetime(m.intime).dt.year
    age = m.anchor_age + (yr - m.anchor_year)
    # anchor_age 91 = "89 üstü" maskesi: bu hastalar için yaş hesaplanamaz, 90+ kabul edilir
    age = age.where(m.anchor_age.isna() | (m.anchor_age <= 89), AGE_CAP).clip(upper=AGE_CAP)
    g0 = pd.to_numeric(m.anchor_year_group.str[:4], errors="coerce")
    donem = g0 + 1 + (yr - m.anchor_year)  # grup ortası ± 1 yıl belirsizlik
    return pd.DataFrame({"age": age.values, "donem_yil": donem.values,
                         "anchor_year_group": m.anchor_year_group.values}, index=m.stay_id.values)


def build(ed_dir: Path, icu_file: Path | None = None, dx_file: Path | None = None,
          patients_file: Path | None = None, admissions_file: Path | None = None) -> pd.DataFrame:
    r = lambda f: pd.read_csv(ed_dir / f, low_memory=False)
    st = r("edstays.csv.gz")
    tr = r("triage.csv.gz")
    px = r("pyxis.csv.gz")
    mr = r("medrecon.csv.gz")

    st["intime"] = pd.to_datetime(st.intime)
    st["outtime"] = pd.to_datetime(st.outtime)
    # çıkış saati eksik/hatalı ise (giriş öncesi) giriş saati kullanılır: olay en erken giriş anında bilinir sayılmaz,
    # aşağıdaki kritik olay penceresi (giriş+24 sa) zaten daha geç olduğundan güvenli taraftadır.
    st["outtime"] = st.outtime.where(st.outtime >= st.intime, st.intime)
    df = st.merge(tr, on=["subject_id", "stay_id"], how="inner")
    icu = pd.read_csv(icu_file) if icu_file else None
    adm = pd.read_csv(admissions_file) if admissions_file else None
    y = label_outcomes(st, px, icu, adm)
    hdx = pd.read_csv(dx_file) if dx_file else None
    como = prior_comorbidity(st, r("diagnosis.csv.gz"), hdx, icu, adm)
    df = df.join(y, on="stay_id")

    # --- kanonik alanlar ---
    out = pd.DataFrame({"stay_id": df.stay_id, "subject_id": df.subject_id})
    out["temp_c"] = (pd.to_numeric(df.temperature, errors="coerce") - 32) * 5 / 9
    out["heart_rate"] = df.heartrate
    out["resp_rate"] = df.resprate
    out["spo2"] = df.o2sat
    out["sbp"] = df.sbp
    out["dbp"] = df.dbp
    out["pain"], out["pain_unassessable"] = _pain(df.pain)
    out["sex"] = df.gender.map({"M": "E", "F": "K"})
    out["arrival"] = np.select([df.arrival_transport.isin(["AMBULANCE", "HELICOPTER"]),
                                df.arrival_transport.eq("WALK IN")], ["ambulans", "ayakta"], "diger")
    out["arrival_hour"] = df.intime.dt.hour
    out["complaints"] = df.chiefcomplaint.map(map_complaint_text)
    out["esi"] = df.acuity  # yalnızca karşılaştırma ve alt grup analizi için; ana model kullanmaz
    out["race"] = df.race   # yalnızca adalet denetimi için; model kullanmaz

    # --- geçmiş kullanım (hasta içinde zaman sırası; yalnızca kesinleşmiş olaylar) ---
    base = pd.Timestamp("2100-01-01")
    sec = lambda x: ((x - base).dt.total_seconds()).astype(np.int64)
    out["_t"] = sec(df.intime).values
    out["_tout"] = sec(df.outtime).values
    out = out.join(y, on="stay_id")
    out = out.sort_values(["subject_id", "_t", "stay_id"]).reset_index(drop=True)
    sid = out.subject_id.values
    t = out._t.values
    out["prior_visits_365"] = _events_before(sid, t, sid, t, 365)
    out["prior_visits_30"] = _events_before(sid, t, sid, t, 30)
    if adm is not None:
        a = adm.dropna(subset=["dischtime"])
        a = a[pd.to_datetime(a.dischtime) >= pd.to_datetime(a.admittime)]
        out["prior_admits_365"] = _events_before(sid, t, a.subject_id.values, sec(pd.to_datetime(a.dischtime)).values, 365)
    else:
        ya = out.yatis.values == 1
        out["prior_admits_365"] = _events_before(sid, t, sid[ya], out._tout.values[ya], 365)
    kr = out.kritik.values == 1
    t_known = np.maximum(out._tout.values, t + DAY)  # ölüm/YBÜ penceresi kapanmadan "kritik değil" bilinemez
    out["prior_critical_365"] = _events_before(sid, t, sid[kr], t_known[kr], 365)
    prev_t = out.groupby("subject_id")._t.shift(1)
    out["days_since_last_visit"] = (out._t - prev_t) / DAY

    # --- triage öncesi ilaç geçmişi: çıkışı bu başvurudan önce olan en son başvurunun medrecon'u (≤365 gün) ---
    etc = mr.etcdescription.fillna("")
    med = pd.DataFrame({"stay_id": mr.stay_id})
    for c, pat in MED_CLASS_PATTERNS.items():
        med[c] = etc.str.contains(pat, regex=True).astype(int)
    med_by_stay = med.groupby("stay_id").max()
    med_by_stay["med_count"] = mr.groupby("stay_id").name.nunique()
    mcols = ["med_count"] + list(MED_CLASS_PATTERNS)
    src = out[["subject_id", "stay_id", "_tout"]].join(med_by_stay, on="stay_id", how="inner")
    src = src.sort_values("_tout")[["subject_id", "_tout"] + mcols].rename(columns={"_tout": "_mt"})
    q = out[["subject_id", "_t"]].reset_index().sort_values("_t")
    hit = pd.merge_asof(q, src, left_on="_t", right_on="_mt", by="subject_id",
                        direction="backward", allow_exact_matches=False).set_index("index").sort_index()
    fresh = (hit._t - hit._mt) <= 365 * DAY
    for c in mcols:
        out[c] = hit[c].where(fresh).values
    out = out.join(como, on="stay_id")
    if patients_file:
        pa = patient_age(st, pd.read_csv(patients_file))
        out = out.join(pa, on="stay_id")
    else:
        out["age"] = np.nan
    out = out.drop(columns=["_t", "_tout"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ed", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("data/triage_dataset.parquet"))
    ap.add_argument("--dx", type=Path, default=None, help="MIMIC-IV hosp/diagnoses_icd.csv.gz (önceki yatış tanıları)")
    ap.add_argument("--icu", type=Path, default=None, help="MIMIC-IV icu/icustays.csv.gz (kritik sonuca 12 sa YBÜ ekler)")
    ap.add_argument("--patients", type=Path, default=None, help="MIMIC-IV hosp/patients.csv.gz (yaş, dönem)")
    ap.add_argument("--admissions", type=Path, default=None,
                    help="MIMIC-IV hosp/admissions.csv.gz (24 sa ölüm, tüm yatış geçmişi, tanı zamanlaması)")
    a = ap.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    df = build(a.ed, a.icu, a.dx, a.patients, a.admissions)
    df.to_parquet(a.out, index=False)
    print(f"{len(df):,} başvuru yazıldı → {a.out}")
    print("yatış oranı", round(df.yatis.mean(), 3), "kritik oranı", round(df.kritik.mean(), 4))


if __name__ == "__main__":
    main()
