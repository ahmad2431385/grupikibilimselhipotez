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
    name = pyxis["name"].fillna("").str.upper().str.strip()
    out = []
    for g, pat in CRITICAL_MED_GROUPS.items():
        m = name.str.contains(pat, regex=True)
        out.append(pd.Series(1, index=pd.Index(pyxis.loc[m, "stay_id"].unique(), name="stay_id"), name=g))
    return pd.concat(out, axis=1).fillna(0).astype(int)


def label_outcomes(stays: pd.DataFrame, pyxis: pd.DataFrame) -> pd.DataFrame:
    """stays: edstays (stay_id, hadm_id, disposition). Dönüş: stay_id indeksli etiket tablosu."""
    s = stays.set_index("stay_id")
    y = pd.DataFrame(index=s.index)
    y["yatis"] = (s.hadm_id.notna() | s.disposition.isin(["ADMITTED", "TRANSFER"])).astype(int)
    flags = critical_med_flags(pyxis).reindex(s.index).fillna(0).astype(int)
    y = y.join(flags)
    y["olum_acil"] = (s.disposition == "EXPIRED").astype(int)
    y["kritik"] = (y[["vazopresor", "entubasyon", "resusitasyon", "olum_acil"]].max(axis=1)).astype(int)
    # Sonucu gözlenemeyen başvurular (görülmeden ayrılan / kaçan) eğitim ve testten çıkarılır.
    y["sonuc_bilinmiyor"] = s.disposition.isin(["LEFT WITHOUT BEING SEEN", "ELOPED"]).astype(int)
    return y


__all__ = ["label_outcomes", "critical_med_flags", "CRITICAL_MED_GROUPS"]
