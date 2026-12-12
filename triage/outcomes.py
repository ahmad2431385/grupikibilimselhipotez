"""Sonuç (etiket) tanımları: yalnızca MIMIC-IV-ED tablolarından türetilir.

1) YATIŞ (plan birincil sonuç): hadm_id dolu VEYA disposition ∈ {ADMITTED, TRANSFER}.
   Başka hastaneye sevk pozitif sayılır (Türkiye'de yer yokluğu sevki gerçek yatış ihtiyacıdır).

2) KRİTİK SONUÇ (aciliyet için vekil gösterge, "kritik müdahale ihtiyacı"):
   Acil kalışı sırasında aşağıdakilerden en az biri:
   a) Acilde ölüm (disposition = EXPIRED)
   b) Vazopresör / inotrop verilmesi (norepinefrin, epinefrin*, fenilefrin, vazopressin, dopamin, dobutamin)
   c) Hızlı ardışık entübasyon ilacı (süksinilkolin, roküronyum, veküronyum, etomidat)
   d) Resüsitasyon / zamana duyarlı acil ilaç: adenozin, IV atropin, IV amiodaron, alteplaz,
      %50 dekstroz, IV nalokson, sodyum bikarbonat, mannitol / %3 NaCl
   (*epinefrin oto-enjektörü dahil: anafilaksi zamana duyarlıdır.)
   e) (icustays verilirse) acile gelişten sonraki 12 saat içinde yoğun bakım yatışı (aynı hadm_id)
   f) (admissions verilirse) acile gelişten sonraki 24 saat içinde hastanede ölüm (admissions.deathtime)

   Neden bu tanım? Bkz. docs/urun_triage_oncelik.md "Kritik sonuç tanımı".
   YBÜ yatışı ve 24 saatlik ölüm MIMIC-IV hosp/icu modülünde; eklenince tanım genişletilecek.
"""
from __future__ import annotations

import pandas as pd

CRITICAL_MED_GROUPS: dict[str, str] = {
    "vazopresor": r"NOREPINEPH|^EPINEPH|PHENYLEPHRINE(?!.*(?:NASAL|OPHTH|SPRAY|DROP))|VASOPRESSIN|DOPAMINE|DOBUTAMINE",
    "entubasyon": r"SUCCINYLCHOLINE|ROCURONIUM|VECURONIUM|ETOMIDATE",
    "resusitasyon": (r"ADENOSINE|^ATROPINE SULFA|AMIODARONE(?!.*TAB)|ALTEPLASE|DEXTROSE 50|"
                     r"^NALOXONE|SODIUM BICARBONATE(?!.*TAB)|MANNITOL|SODIUM CHLORIDE 3%"),
}


def critical_med_flags(pyxis: pd.DataFrame) -> pd.DataFrame:
    """stay_id başına kritik ilaç grubu bayrakları (pyxis = acil kalışı sırasında verilen ilaçlar)."""
    name = pyxis["name"].fillna("").astype(str).str.upper().str.strip()
    out = []
    for g, pat in CRITICAL_MED_GROUPS.items():
        m = name.str.contains(pat, regex=True)
        out.append(pd.Series(1, index=pd.Index(pyxis.loc[m, "stay_id"].unique(), name="stay_id"), name=g))
    return pd.concat(out, axis=1).fillna(0).astype(int)


ICU_WINDOW_H = 12


def icu_within(stays: pd.DataFrame, icustays: pd.DataFrame, hours: float = ICU_WINDOW_H) -> pd.Series:
    """Acil gelişinden sonra `hours` saat içinde YBÜ yatışı (MIMIC-IV icu.icustays, hadm_id üzerinden)."""
    st = stays[["stay_id", "hadm_id", "intime"]].dropna(subset=["hadm_id"]).copy()
    st["intime"] = pd.to_datetime(st.intime)
    icu = icustays[["hadm_id", "intime"]].rename(columns={"intime": "icu_in"}).copy()
    icu["icu_in"] = pd.to_datetime(icu.icu_in)
    m = st.merge(icu, on="hadm_id")
    h = (m.icu_in - m.intime).dt.total_seconds() / 3600
    first = h.groupby(m.stay_id).min()
    out = (first <= hours).astype(int)
    return out.reindex(stays.stay_id.values).fillna(0).astype(int).set_axis(stays.stay_id.values)


DEATH_WINDOW_H = 24


def death_within(stays: pd.DataFrame, admissions: pd.DataFrame, hours: float = DEATH_WINDOW_H) -> pd.Series:
    """Acil gelişinden sonraki `hours` saat içinde hastanede ölüm (aynı hastanın herhangi bir yatışı)."""
    st = stays[["stay_id", "subject_id", "intime"]].copy()
    st["intime"] = pd.to_datetime(st.intime)
    d = admissions.loc[admissions.deathtime.notna(), ["subject_id", "deathtime"]].copy()
    d["deathtime"] = pd.to_datetime(d.deathtime)
    m = st.merge(d, on="subject_id")
    h = (m.deathtime - m.intime).dt.total_seconds() / 3600
    hit = m.loc[(h >= 0) & (h <= hours), "stay_id"].unique()
    return pd.Series(stays.stay_id.isin(hit).astype(int).values, index=stays.stay_id.values)


def label_outcomes(stays: pd.DataFrame, pyxis: pd.DataFrame, icustays: pd.DataFrame | None = None,
                   admissions: pd.DataFrame | None = None) -> pd.DataFrame:
    """stays: edstays (stay_id, hadm_id, disposition, intime). Dönüş: stay_id indeksli etiket tablosu."""
    s = stays.set_index("stay_id")
    y = pd.DataFrame(index=s.index)
    y["yatis"] = (s.hadm_id.notna() | s.disposition.isin(["ADMITTED", "TRANSFER"])).astype(int)
    flags = critical_med_flags(pyxis).reindex(s.index).fillna(0).astype(int)
    y = y.join(flags)
    y["olum_acil"] = (s.disposition == "EXPIRED").astype(int)
    parts = ["vazopresor", "entubasyon", "resusitasyon", "olum_acil"]
    if icustays is not None:
        y["ybu_12s"] = icu_within(stays, icustays).reindex(y.index).values
        parts.append("ybu_12s")
    if admissions is not None:
        y["olum_24s"] = death_within(stays, admissions).reindex(y.index).values
        parts.append("olum_24s")
    y["kritik"] = (y[parts].max(axis=1)).astype(int)
    # Sonucu gözlenemeyen başvurular (görülmeden ayrılan / kaçan) eğitim ve testten çıkarılır.
    y["sonuc_bilinmiyor"] = s.disposition.isin(["LEFT WITHOUT BEING SEEN", "ELOPED"]).astype(int)
    return y


__all__ = ["label_outcomes", "critical_med_flags", "CRITICAL_MED_GROUPS"]
