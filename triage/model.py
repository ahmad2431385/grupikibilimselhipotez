"""Canlı skorlama: model paketi yükleme, kalibre olasılık, öncelik puanı/düzeyi, SHAP gerekçeleri.

Öncelik mantığı (docs/urun_triage_oncelik.md):
- p_kritik : 12 saat içinde YBÜ yatışı veya acil kalışında kritik sonuç (vazopresör, entübasyon, resüsitasyon ilacı) ya da ölüm olasılığı
- p_yatis  : yatış/sevk olasılığı
- Öncelik puanı (0-100): sarı alan referans popülasyonunda kritik riskin (ağırlık 0,7) ve yatış riskinin
  (ağırlık 0,3) yüzdelik sırası. 90 = bu hasta sarı alandaki hastaların ~%90'ından daha öncelikli.
- Gizli yüksek risk (P1): ESI 2 hastası kadar riskli (kritik VEYA yatış eşiği). Arayüzde ayrı "Uyarılar" alanında gösterilir.
- P2 / P3 / P4: öncelik puanının sarı alan dağılımındaki dilimleri.
- Bekleme süresi hedefi aşılırsa hasta bir düzey yükseltilir (yaşlanma): düşük skor hastayı süresiz bekletemez.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd

from .features import COMPLAINTS, FEATURE_GROUPS, FEATURE_LABELS_TR, FEATURES, make_features

LEVELS = {
    "P1": {"ad": "Hemen değerlendir", "hedef_dk": 10, "aciklama": "Kırmızı alana yakın risk taşıyor (gizli yüksek risk)"},
    "P2": {"ad": "Çok öncelikli", "hedef_dk": 30, "aciklama": "Sarı alandaki hastaların en riskli dörtte biri"},
    "P3": {"ad": "Öncelikli", "hedef_dk": 60, "aciklama": "Sarı alan ortalamasına yakın risk"},
    "P4": {"ad": "Standart sıra", "hedef_dk": 120, "aciklama": "Sarı alan içinde görece düşük risk"},
}
LEVEL_ORDER = ["P1", "P2", "P3", "P4"]

_COMPLAINT_TR = {c.id: c.tr for c in COMPLAINTS}


@dataclass
class Scored:
    p_kritik: float
    p_yatis: float
    oncelik_puani: float
    duzey: str
    gizli_risk: bool
    gerekceler: list[dict]
    eksik_uyarilari: list[str]
    kapsam_disi: str | None = None

    def as_dict(self) -> dict:
        return {
            "p_kritik": round(self.p_kritik, 4), "p_yatis": round(self.p_yatis, 4),
            "oncelik_puani": round(self.oncelik_puani, 1), "duzey": self.duzey,
            "duzey_ad": LEVELS[self.duzey]["ad"] if self.duzey in LEVELS else None,
            "hedef_dk": LEVELS[self.duzey]["hedef_dk"] if self.duzey in LEVELS else None,
            "gizli_risk": self.gizli_risk, "gerekceler": self.gerekceler,
            "eksik_uyarilari": self.eksik_uyarilari, "kapsam_disi": self.kapsam_disi,
        }


def _fmt_value(feat: str, v: float, rec: dict) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "girilmedi"
    f = {
        "temp_c": lambda x: f"{x:.1f} °C".replace(".", ","), "heart_rate": lambda x: f"{x:.0f}/dk", "resp_rate": lambda x: f"{x:.0f}/dk",
        "spo2": lambda x: f"%{x:.0f}", "sbp": lambda x: f"{x:.0f} mmHg", "dbp": lambda x: f"{x:.0f} mmHg",
        "pain": lambda x: f"{x:.0f}/10", "shock_index": lambda x: f"{x:.2f}".replace(".", ","),
        "pulse_pressure": lambda x: f"{x:.0f} mmHg", "map": lambda x: f"{x:.0f} mmHg",
        "prior_visits_365": lambda x: f"{x:.0f}", "prior_visits_30": lambda x: f"{x:.0f}",
        "prior_admits_365": lambda x: f"{x:.0f}", "prior_critical_365": lambda x: f"{x:.0f}",
        "days_since_last_visit": lambda x: f"{x:.0f} gün", "med_count": lambda x: f"{x:.0f}",
        "n_missing_vitals": lambda x: f"{x:.0f}", "dx_grup_sayisi": lambda x: f"{x:.0f}",
        "age": lambda x: "90+" if x >= 90 else f"{x:.0f}",
    }.get(feat)
    if f:
        return f(v)
    if feat.startswith("cc_") or feat.startswith("med_") or feat.startswith("dx_") or feat in ("fever", "hypothermia", "tachypnea", "spo2_lt92",
                                                                      "pain_unassessable", "arrival_ambulance", "night"):
        return "var" if v >= 0.5 else "yok"
    if feat == "male":
        return "erkek" if v >= 0.5 else "kadın"
    if feat == "arrival_other":
        return "diğer" if v >= 0.5 else "-"
    return f"{v:.2f}"


class TriageModel:
    def __init__(self, bundle_path: str | Path):
        b = joblib.load(bundle_path)
        if b["features"] != FEATURES:
            raise ValueError("Model paketi ile özellik listesi uyuşmuyor; modeli yeniden eğitin.")
        self.version = b.get("version", "?")
        self.boosters = {k: lgb.Booster(model_str=s) for k, s in b["models"].items()}
        self.calib = {k: (np.asarray(v["x"]), np.asarray(v["y"])) for k, v in b["calibrators"].items()}
        self.thr = b["thresholds"]
        self.refq = b["reference_quantiles"]
        self.recal_sari = b.get("recalibration_sari")

    # --- olasılıklar ---
    def _prob(self, tgt: str, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        raw = self.boosters[tgt].predict(X)
        cx, cy = self.calib[tgt]
        contrib = self.boosters[tgt].predict(X, pred_contrib=True)
        return np.interp(raw, cx, cy), contrib

    def priority_score(self, pk: np.ndarray, pa: np.ndarray) -> np.ndarray:
        q = np.asarray(self.refq["q"])
        rk = np.interp(pk, self.refq["kritik"], q)
        ra = np.interp(pa, self.refq["yatis"], q)
        return 100 * (self.thr["agirlik_kritik"] * rk + self.thr["agirlik_yatis"] * ra)

    def level(self, score: float, pk: float, pa: float) -> tuple[str, bool]:
        hidden = pk >= self.thr["gizli_risk_kritik"] or pa >= self.thr["gizli_risk_yatis"]
        if hidden:
            return "P1", True
        if score >= self.thr["oncelik_P2_puan"]:
            return "P2", False
        if score >= self.thr["oncelik_P3_puan"]:
            return "P3", False
        return "P4", False

    def _reasons(self, ck: np.ndarray, ca: np.ndarray, x: pd.Series, rec: dict, n: int = 3) -> list[dict]:
        """İki modelin SHAP katkıları öncelik ağırlıklarıyla birleştirilir, klinik cümlelere çevrilir."""
        wk, wa = self.thr["agirlik_kritik"], self.thr["agirlik_yatis"]
        c = wk * ck[:-1] + wa * ca[:-1]  # log-odds ölçeğinde birleşik katkı
        s = pd.Series(c, index=FEATURES)
        # aynı kavramın parçalarını topla (ör. geliş saati sin/cos)
        grouped = s.groupby(lambda f: FEATURE_GROUPS.get(f, f)).sum()
        # seçilmemiş şikâyetlerin "yok" katkısı klinik gerekçe değildir
        drop = [f for f in grouped.index if (f.startswith("cc_") or (f.startswith("dx_") and f != "dx_grup_sayisi"))
                and f in x.index and x[f] < 0.5]
        grouped = grouped.drop(drop, errors="ignore").drop(["cc_none", "cc_count"], errors="ignore")
        out = []
        for direction in ("artiriyor", "azaltiyor"):
            g = grouped[grouped > 0] if direction == "artiriyor" else grouped[grouped < 0]
            g = g.reindex(g.abs().sort_values(ascending=False).index).head(n)
            for f, v in g.items():
                if abs(v) < 0.02:
                    continue
                if f == "geliş_saati":
                    h = rec.get("arrival_hour")
                    label, val = "Geliş saati", f"{int(h):02d}:00" if h is not None else "girilmedi"
                elif f.startswith("cc_"):
                    label, val = "Şikâyet", _COMPLAINT_TR.get(f[3:], f)
                else:
                    label, val = FEATURE_LABELS_TR.get(f, f), _fmt_value(f, x.get(f, np.nan), rec)
                out.append({"ozellik": f, "etiket": label, "deger": val, "yon": direction, "katki": round(float(v), 3)})
        return out

    def score(self, records: list[dict]) -> list[Scored]:
        if len(records) == 0:
            return []
        X = make_features(records)
        pk, ck = self._prob("kritik", X.values)
        pa, ca = self._prob("yatis", X.values)
        pr = self.priority_score(pk, pa)
        # Ekranda gösterilen olasılık: sarı alan hastasında sarı alana özgü kalibrasyon (sıralama/düzey genel olasılıkla)
        pk_show, pa_show = pk.copy(), pa.copy()
        if self.recal_sari:
            sari = np.array([r.get("alan", "sari") == "sari" for r in records])
            for arr, t in ((pk_show, "kritik"), (pa_show, "yatis")):
                rc = self.recal_sari[t]
                p = np.clip(arr[sari], 1e-6, 1 - 1e-6)
                arr[sari] = 1 / (1 + np.exp(-(rc["a"] + rc["b"] * np.log(p / (1 - p)))))
        res = []
        for i, rec in enumerate(records):
            excl = out_of_scope(rec)
            lvl, hidden = self.level(pr[i], pk[i], pa[i])
            warn = []
            for f, lab in [("temp_c", "Ateş"), ("heart_rate", "Nabız"), ("resp_rate", "Solunum sayısı"),
                           ("spo2", "SpO₂"), ("sbp", "Tansiyon")]:
                if np.isnan(X.iloc[i][f]):
                    warn.append(f"{lab} girilmedi veya fizyolojik aralık dışında; skor daha az güvenilir.")
            cc = rec.get("complaints")
            if cc is None or len(cc) == 0:
                warn.append("Şikâyet seçilmedi; skor daha az güvenilir.")
            res.append(Scored(float(pk_show[i]), float(pa_show[i]), float(pr[i]), lvl, bool(hidden),
                              self._reasons(ck[i], ca[i], X.iloc[i], rec), warn, excl))
        return res


def out_of_scope(rec: dict) -> str | None:
    """Plan: 18 yaş altı, gebe ve doğrudan travma alanına alınan hastalarda skor gösterilmez."""
    age = rec.get("age")
    if age is not None and age < 18:
        return "18 yaş altı: model çocuk hastalarda doğrulanmadı."
    if rec.get("pregnant"):
        return "Gebe hasta: model bu grupta doğrulanmadı."
    if rec.get("trauma_team"):
        return "Travma ekibine doğrudan alınan hasta: kapsam dışı."
    return None
