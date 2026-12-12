"""Betikleri gerçek veriye dokunmadan test etmek için MIMIC-IV şemasında SAHTE veri üretir.

Kullanım:
    python scripts/make_synthetic.py --out synthetic/raw --n 3000
Üretilen veri tamamen rastgeledir; hiçbir bilimsel anlam taşımaz.
"""
from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("synthetic/raw"))
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    if a.out.exists():
        shutil.rmtree(a.out)
    for m in ("hosp", "icu"):
        (a.out / m).mkdir(parents=True)

    n = a.n
    sid = np.arange(10_000_000, 10_000_000 + n)
    pat = pd.DataFrame({"subject_id": sid, "gender": rng.choice(["M", "F"], n),
                        "anchor_age": rng.integers(18, 91, n), "anchor_year": rng.integers(2110, 2190, n),
                        "anchor_year_group": "2014 - 2016", "dod": pd.NaT})
    k = n * 2
    adm_sid = rng.choice(sid, k)
    base = pd.to_datetime(pat.set_index("subject_id").loc[adm_sid, "anchor_year"].astype(str).values + "-01-01")
    admit = base + pd.to_timedelta(rng.integers(0, 365 * 24 * 60, k), unit="m")
    los = pd.to_timedelta(rng.gamma(2, 2.5, k) * 24 * 60, unit="m")
    death = rng.random(k) < 0.04
    adm = pd.DataFrame({
        "subject_id": adm_sid, "hadm_id": np.arange(20_000_000, 20_000_000 + k), "admittime": admit,
        "dischtime": admit + los, "deathtime": np.where(death, admit + los, pd.NaT),
        "admission_type": rng.choice(["EW EMER.", "ELECTIVE", "URGENT", "OBSERVATION ADMIT"], k, p=[.5, .2, .2, .1]),
        "admit_provider_id": "P0", "admission_location": "EMERGENCY ROOM", "discharge_location": "HOME",
        "insurance": rng.choice(["Medicare", "Medicaid", "Private", "Other"], k),
        "language": "English", "marital_status": rng.choice(["MARRIED", "SINGLE", "WIDOWED"], k),
        "race": rng.choice(["WHITE", "BLACK/AFRICAN AMERICAN", "HISPANIC/LATINO - PUERTO RICAN", "ASIAN", "UNKNOWN", "OTHER"], k),
        "edregtime": admit - pd.to_timedelta(rng.integers(60, 1440, k), unit="m"), "edouttime": admit,
        "hospital_expire_flag": death.astype(int)})
    codes = pd.DataFrame({"icd_code": [f"I{c}" for c in range(10, 60)], "icd_version": 10,
                          "long_title": [f"Sahte tanı {c}" for c in range(10, 60)]})
    dx = adm[["subject_id", "hadm_id"]].loc[adm.index.repeat(rng.integers(1, 25, k))].copy()
    dx["seq_num"] = dx.groupby("hadm_id").cumcount() + 1
    dx["icd_code"] = rng.choice(codes.icd_code, len(dx))
    dx["icd_version"] = 10
    items = pd.DataFrame({"itemid": [50912, 50813, 50862, 51277, 50983], "label": ["Creatinine", "Lactate", "Albumin", "RDW", "Sodium"],
                          "fluid": "Blood", "category": "Chemistry"})
    lab = adm[["subject_id", "hadm_id", "admittime"]].loc[adm.index.repeat(5)].copy()
    lab["itemid"] = np.tile(items.itemid.values, k)
    lab["labevent_id"] = np.arange(len(lab))
    lab["specimen_id"] = lab["labevent_id"]
    lab["charttime"] = lab["admittime"] + pd.to_timedelta(rng.integers(0, 600, len(lab)), unit="m")
    lab["valuenum"] = rng.lognormal(0, 0.5, len(lab)).round(2)
    lab["value"] = lab["valuenum"].astype(str)
    lab["valueuom"] = "u"; lab["flag"] = None; lab["priority"] = "ROUTINE"; lab["comments"] = None
    lab = lab.drop(columns="admittime")
    icu_adm = adm.sample(frac=0.3, random_state=a.seed)
    icu = pd.DataFrame({"subject_id": icu_adm.subject_id, "hadm_id": icu_adm.hadm_id,
                        "stay_id": np.arange(30_000_000, 30_000_000 + len(icu_adm)),
                        "first_careunit": rng.choice(["Medical Intensive Care Unit (MICU)", "Surgical Intensive Care Unit (SICU)", "Cardiac Vascular Intensive Care Unit (CVICU)"], len(icu_adm)),
                        "intime": icu_adm.admittime + pd.Timedelta(hours=3)})
    icu["last_careunit"] = icu["first_careunit"]
    icu["los"] = rng.gamma(1.5, 2, len(icu)).round(2)
    icu["outtime"] = icu["intime"] + pd.to_timedelta(icu["los"], unit="D")
    ed_adm = adm[adm.admission_type.str.contains("EMER")]
    ed = pd.DataFrame({"subject_id": ed_adm.subject_id, "hadm_id": ed_adm.hadm_id,
                       "stay_id": np.arange(40_000_000, 40_000_000 + len(ed_adm)),
                       "intime": ed_adm.edregtime, "outtime": ed_adm.edouttime, "gender": "M", "race": ed_adm.race,
                       "arrival_transport": rng.choice(["WALK IN", "AMBULANCE"], len(ed_adm)), "disposition": "ADMITTED"})
    tri = pd.DataFrame({"subject_id": ed.subject_id, "stay_id": ed.stay_id, "temperature": rng.normal(98.6, 1, len(ed)).round(1),
                        "heartrate": rng.normal(90, 20, len(ed)).round(), "resprate": rng.normal(18, 3, len(ed)).round(),
                        "o2sat": rng.normal(97, 2, len(ed)).round(), "sbp": rng.normal(130, 25, len(ed)).round(),
                        "dbp": rng.normal(75, 12, len(ed)).round(), "pain": "0",
                        "acuity": rng.choice([1, 2, 3, 4, 5], len(ed), p=[.05, .35, .5, .08, .02]).astype(float),
                        "chiefcomplaint": "Sahte şikayet"})

    def w(df, rel):
        df.to_csv(a.out / rel, index=False, compression="gzip")
    w(pat, "hosp/patients.csv.gz"); w(adm, "hosp/admissions.csv.gz"); w(dx, "hosp/diagnoses_icd.csv.gz")
    w(codes, "hosp/d_icd_diagnoses.csv.gz"); w(items, "hosp/d_labitems.csv.gz"); w(lab, "hosp/labevents.csv.gz")
    w(icu, "icu/icustays.csv.gz")
    # ED modülünü gerçek dağıtım gibi zip içinde ver
    tmp = a.out / "_ed"; (tmp / "mimic-iv-ed-2.2" / "ed").mkdir(parents=True)
    ed.to_csv(tmp / "mimic-iv-ed-2.2/ed/edstays.csv.gz", index=False, compression="gzip")
    tri.to_csv(tmp / "mimic-iv-ed-2.2/ed/triage.csv.gz", index=False, compression="gzip")
    with zipfile.ZipFile(a.out / "mimic-iv-ed-2.2.zip", "w") as z:
        for f in tmp.rglob("*.csv.gz"):
            z.write(f, f.relative_to(tmp))
    shutil.rmtree(tmp)
    print(f"Sahte veri yazıldı: {a.out}")


if __name__ == "__main__":
    main()
