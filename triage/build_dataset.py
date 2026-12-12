"""MIMIC-IV-ED v2.2 → kanonik triage kaydı + etiketler.

YEREL çalışır (PhysioNet DUA). Çıktı parquet'i repoya girmez (.gitignore).

    python -m triage.build_dataset --ed /yol/mimic-iv-ed-2.2/ed --out data/triage_dataset.parquet

Sızıntı kuralı: her özellik yalnızca triage anında bilinen bilgiden üretilir.
- İlaç geçmişi: aynı başvurunun medrecon'u KULLANILMAZ (acil kalışı sırasında dolduruluyor ve yatanlarda
  daha sık dolu). Yerine, hastanın son 365 gündeki ÖNCEKİ başvurularında kaydedilen ilaç listesi kullanılır.
  Bu, canlıda "triage öncesi e-Reçete geçmişi"nin karşılığıdır.
- Geçmiş kullanım: yalnızca bu başvurudan önceki başvurular ve onların sonuçları.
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


def _window_counts(key: np.ndarray, t: np.ndarray, sid: np.ndarray, days: int, cum: np.ndarray | None = None):
    """Aynı hastanın [t-days, t) aralığındaki önceki başvuru sayısı (veya cum dizisinin toplamı)."""
    left = np.searchsorted(key, key - days * DAY, side="left")
    idx = np.arange(len(key))
    if cum is None:
        return idx - left
    c = np.concatenate([[0], np.cumsum(cum)])
    return c[idx] - c[left]


def build(ed_dir: Path, icu_file: Path | None = None, dx_file: Path | None = None) -> pd.DataFrame:
    r = lambda f: pd.read_csv(ed_dir / f, low_memory=False)
    st = r("edstays.csv.gz")
    tr = r("triage.csv.gz")
    px = r("pyxis.csv.gz")
    mr = r("medrecon.csv.gz")

    st["intime"] = pd.to_datetime(st.intime)
    df = st.merge(tr, on=["subject_id", "stay_id"], how="inner")
    icu = pd.read_csv(icu_file) if icu_file else None
    y = label_outcomes(st, px, icu)
    hdx = pd.read_csv(dx_file) if dx_file else None
    como = prior_comorbidity(st, r("diagnosis.csv.gz"), hdx, icu)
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

    # --- geçmiş kullanım (hasta içinde zaman sırası) ---
    out["_t"] = (df.intime - pd.Timestamp("2100-01-01")).dt.total_seconds().astype(np.int64)
    out = out.join(y, on="stay_id")
    out = out.sort_values(["subject_id", "_t"]).reset_index(drop=True)
    sid_rank = out.subject_id.rank(method="dense").astype(np.int64).values
    key = sid_rank * 10**11 + out._t.values  # hastalar arası karışmaz
    t = out._t.values
    out["prior_visits_365"] = _window_counts(key, t, sid_rank, 365)
    out["prior_visits_30"] = _window_counts(key, t, sid_rank, 30)
    out["prior_admits_365"] = _window_counts(key, t, sid_rank, 365, out.yatis.values)
    out["prior_critical_365"] = _window_counts(key, t, sid_rank, 365, out.kritik.values)
    prev_t = out.groupby("subject_id")._t.shift(1)
    out["days_since_last_visit"] = (out._t - prev_t) / DAY

    # --- triage öncesi ilaç geçmişi: önceki başvurulardaki medrecon (son 365 gün) ---
    etc = mr.etcdescription.fillna("")
    med = pd.DataFrame({"stay_id": mr.stay_id})
    for c, pat in MED_CLASS_PATTERNS.items():
        med[c] = etc.str.contains(pat, regex=True).astype(int)
    med_by_stay = med.groupby("stay_id").max()
    med_by_stay["med_count"] = mr.groupby("stay_id").name.nunique()
    mcols = ["med_count"] + list(MED_CLASS_PATTERNS)
    cur = out[["stay_id"]].join(med_by_stay, on="stay_id")
    cur["_mt"] = np.where(cur.med_count.notna(), out._t, np.nan)
    g = out.subject_id
    shifted = cur[mcols + ["_mt"]].groupby(g).shift(1)
    filled = shifted.groupby(g).ffill()
    stale = (out._t - filled._mt) > 365 * DAY
    for c in mcols:
        out[c] = filled[c].where(~stale & filled._mt.notna())
    out = out.join(como, on="stay_id")
    out = out.drop(columns=["_t"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ed", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("data/triage_dataset.parquet"))
    ap.add_argument("--dx", type=Path, default=None, help="MIMIC-IV hosp/diagnoses_icd.csv.gz (önceki yatış tanıları)")
    ap.add_argument("--icu", type=Path, default=None, help="MIMIC-IV icu/icustays.csv.gz (kritik sonuca 12 sa YBÜ ekler)")
    a = ap.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    df = build(a.ed, a.icu, a.dx)
    df.to_parquet(a.out, index=False)
    print(f"{len(df):,} başvuru yazıldı → {a.out}")
    print("yatış oranı", round(df.yatis.mean(), 3), "kritik oranı", round(df.kritik.mean(), 4))


if __name__ == "__main__":
    main()
