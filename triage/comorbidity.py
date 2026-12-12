"""Önceki tanılardan kronik hastalık yükü (triaj anında HBYS'de bilinen geçmiş).

Kaynaklar (yalnızca bu başvurudan ÖNCE kesinleşmiş kayıtlar; sızıntı yok):
  1) Önceki acil başvurularının taburculuk tanıları: tanı, o başvurunun ÇIKIŞ saatinde (edstays.outtime) bilinir sayılır.
  2) Önceki hastane yatışlarının tanıları (hosp/diagnoses_icd): tanı kodları taburculukta girildiği için yatışın
     TABURCULUK saatinde (admissions.dischtime) bilinir sayılır. admissions yoksa yedek olarak bağlı acil başvurusu /
     YBÜ giriş saati kullanılır (daha az kapsayıcı).
ICD-9 ve ICD-10 kodları aynı gruplara eşlenir (Elixhauser/Charlson'dan sadeleştirilmiş).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# grup: (ICD-10 önekleri, ICD-9 önekleri)
GROUPS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "dx_kalp_yetmezligi": (("I50", "I110", "I130", "I132", "I420", "I425", "I426", "I427", "I428", "I429"), ("428", "40201", "40211", "40291", "4254")),
    "dx_aritmi": (("I47", "I48", "I49", "I44", "I45"), ("4273", "4260", "4261", "4271", "4272", "4274", "4276", "4278", "4279")),
    "dx_koroner": (("I20", "I21", "I22", "I23", "I24", "I25"), ("410", "411", "412", "413", "414")),
    "dx_serebrovaskuler": (("I60", "I61", "I62", "I63", "I64", "I65", "I66", "I67", "I68", "I69", "G45"), ("430", "431", "432", "433", "434", "435", "436", "437", "438")),
    "dx_hipertansiyon": (("I10", "I11", "I12", "I13", "I15", "I16"), ("401", "402", "403", "404", "405")),
    "dx_diyabet": (("E08", "E09", "E10", "E11", "E13"), ("250",)),
    "dx_kronik_bobrek": (("N18", "N19", "Z992"), ("585", "586", "V451")),
    "dx_koah_astim": (("J40", "J41", "J42", "J43", "J44", "J45", "J46", "J47", "J96"), ("490", "491", "492", "493", "494", "495", "496", "5181", "5188")),
    "dx_karaciger": (("K70", "K71", "K72", "K73", "K74", "K76", "I85"), ("570", "571", "572", "4560", "4561", "4562")),
    "dx_kanser": (("C",), tuple(str(i) for i in range(140, 209))),
    "dx_metastaz": (("C77", "C78", "C79", "C80"), ("196", "197", "198", "199")),
    "dx_demans": (("F01", "F02", "F03", "G30", "G31"), ("290", "2941", "3310", "3311", "3312")),
    "dx_tromboemboli": (("I26", "I80", "I81", "I82"), ("4151", "451", "452", "453")),
    "dx_anemi": (("D50", "D51", "D52", "D53", "D55", "D56", "D57", "D58", "D59", "D60", "D61", "D62", "D63", "D64"), ("280", "281", "282", "283", "284", "285")),
    "dx_alkol_madde": (("F10", "F11", "F12", "F13", "F14", "F15", "F16", "F18", "F19"), ("291", "292", "303", "304", "305")),
    "dx_psikoz_duygudurum": (("F20", "F21", "F22", "F23", "F25", "F28", "F29", "F30", "F31", "F32", "F33"), ("295", "296", "297", "298", "311")),
    "dx_sepsis": (("A40", "A41", "R652"), ("038", "99591", "99592", "78552")),
    "dx_immun": (("B20", "D80", "D81", "D82", "D83", "D84", "D89", "Z94"), ("042", "279", "V42")),
}
DX_FIELDS = list(GROUPS)


def flag_codes(codes: pd.Series, versions: pd.Series) -> pd.DataFrame:
    c = codes.astype(str).str.upper().str.replace(".", "", regex=False).str.strip()
    v = versions.astype(int).values
    out = {}
    for g, (p10, p9) in GROUPS.items():
        out[g] = np.where(v == 10, c.str.startswith(p10), c.str.startswith(p9)).astype(np.int8)
    return pd.DataFrame(out, index=codes.index)


def prior_comorbidity(stays: pd.DataFrame, ed_dx: pd.DataFrame, hosp_dx: pd.DataFrame | None,
                      icustays: pd.DataFrame | None, admissions: pd.DataFrame | None = None) -> pd.DataFrame:
    """stays: stay_id, subject_id, hadm_id, intime[, outtime]. Dönüş: stay_id indeksli dx_* (0/1) + dx_grup_sayisi + dx_gecmis_var."""
    cols = ["stay_id", "subject_id", "hadm_id", "intime"] + (["outtime"] if "outtime" in stays else [])
    st = stays[cols].copy()
    st["intime"] = pd.to_datetime(st.intime)
    st["outtime"] = pd.to_datetime(st.outtime) if "outtime" in st else st.intime
    ev = []
    e = ed_dx.merge(st[["stay_id", "subject_id", "outtime"]], on=["stay_id", "subject_id"])
    ev.append(pd.concat([e[["subject_id", "outtime"]].rename(columns={"outtime": "t"}), flag_codes(e.icd_code, e.icd_version)], axis=1))
    if hosp_dx is not None and admissions is not None:
        ht = admissions.assign(t=pd.to_datetime(admissions.dischtime)).set_index("hadm_id").t
        h = hosp_dx.merge(ht, left_on="hadm_id", right_index=True, how="inner")
        ev.append(pd.concat([h[["subject_id", "t"]], flag_codes(h.icd_code, h.icd_version)], axis=1))
    elif hosp_dx is not None:
        ht = st.dropna(subset=["hadm_id"]).groupby("hadm_id").intime.min().rename("t")
        if icustays is not None:
            it = icustays.assign(t=pd.to_datetime(icustays.intime)).groupby("hadm_id").t.min()
            ht = pd.concat([ht, it], axis=1).min(axis=1).rename("t")
        h = hosp_dx.merge(ht, left_on="hadm_id", right_index=True, how="inner")
        ev.append(pd.concat([h[["subject_id", "t"]], flag_codes(h.icd_code, h.icd_version)], axis=1))
    ev = pd.concat(ev, ignore_index=True)
    ev = ev.groupby(["subject_id", "t"], as_index=False)[DX_FIELDS].max().sort_values(["subject_id", "t"])
    ev[DX_FIELDS] = ev.groupby("subject_id")[DX_FIELDS].cummax()
    ev["dx_gecmis_var"] = 1
    left = st.sort_values("intime")
    res = pd.merge_asof(left, ev.sort_values("t"), left_on="intime", right_on="t", by="subject_id",
                        allow_exact_matches=False, direction="backward")  # yalnızca kesin olarak ÖNCEKİ kayıtlar
    res[DX_FIELDS + ["dx_gecmis_var"]] = res[DX_FIELDS + ["dx_gecmis_var"]].fillna(0).astype(np.int8)
    res["dx_grup_sayisi"] = res[DX_FIELDS].drop(columns=["dx_metastaz"]).sum(axis=1)
    return res.set_index("stay_id")[DX_FIELDS + ["dx_grup_sayisi", "dx_gecmis_var"]]
