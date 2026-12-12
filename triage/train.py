"""İki modeli eğitir, kalibre eder, doğrular ve model paketini yazar.

    python -m triage.train --data data/triage_dataset.parquet --out models/triage_v1

Modeller (ana sürüm ESI KULLANMAZ; Türkiye'de ESI yok):
    yatis  : P(yatış veya sevk)
    kritik : P(acil kalışında kritik müdahale veya ölüm)

Bölme (hasta bazlı, aynı hasta iki tarafa düşmez): eğitim %65, kalibrasyon %10, test %25.
Hiperparametre seçimi ve erken durdurma eğitim içindeki iç doğrulamayla yapılır; test seti seçimde kullanılmaz.
(Not: test seti v1, v1.1, v1.2 ve v1.3 sürümlerinin her birinde ölçüldü; bkz. docs/bilimsel_iz.md.)

Çıktılar:
    <out>/bundle.joblib  : modeller + kalibratörler + eşikler + referans dağılımlar (hasta satırı İÇERMEZ)
    <out>/model_card.json: yalnızca toplu performans ölçütleri (10'dan küçük hücreler gizlenir)
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURES, make_features

TARGETS = ["yatis", "kritik"]
MIN_CELL = 10
SEED = 20261212

PARAM_GRID = [
    dict(num_leaves=31, min_child_samples=200, learning_rate=0.05, feature_fraction=0.8, bagging_fraction=0.8,
         bagging_freq=1, lambda_l2=1.0),
    dict(num_leaves=63, min_child_samples=100, learning_rate=0.05, feature_fraction=0.7, bagging_fraction=0.8,
         bagging_freq=1, lambda_l2=3.0),
    dict(num_leaves=127, min_child_samples=100, learning_rate=0.03, feature_fraction=0.6, bagging_fraction=0.8,
         bagging_freq=1, lambda_l2=5.0),
]
# Klinik mantık kısıtları: SpO2 düştükçe risk azalmaz; geçmiş yatış/kritik olay arttıkça risk azalmaz.
MONOTONE = {"spo2": -1, "prior_admits_365": 1, "prior_critical_365": 1}


def split(df: pd.DataFrame):
    g = df.subject_id.values
    a, test = next(GroupShuffleSplit(1, test_size=0.25, random_state=SEED).split(df, groups=g))
    b, cal = next(GroupShuffleSplit(1, test_size=0.10 / 0.75, random_state=SEED).split(a, groups=g[a]))
    return a[b], a[cal], test


def fit_lgb(X, y, Xv, yv, params, monotone=True, feats=FEATURES):
    p = dict(objective="binary", metric="binary_logloss", verbose=-1, seed=SEED, num_threads=4, **params)
    if monotone:
        p["monotone_constraints"] = [MONOTONE.get(f, 0) for f in feats]
        p["monotone_constraints_method"] = "advanced"
    dtr = lgb.Dataset(X, y, free_raw_data=False)
    dva = lgb.Dataset(Xv, yv, reference=dtr)
    m = lgb.train(p, dtr, num_boost_round=4000, valid_sets=[dva],
                  callbacks=[lgb.early_stopping(150, verbose=False)])
    return m


def calib_slope_intercept(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    lo = np.log(p / (1 - p)).reshape(-1, 1)
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(lo, y)
    return float(lr.coef_[0, 0]), float(lr.intercept_[0])


def boot_ci(y, p, fn, n=1000, seed=SEED):
    rng = np.random.default_rng(seed)
    idx = np.arange(len(y))
    vals = []
    for _ in range(n):
        s = rng.choice(idx, len(idx))
        if y[s].min() == y[s].max():
            continue
        vals.append(fn(y[s], p[s]))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def metrics(y, p, boot=0):
    y = np.asarray(y)
    p = np.asarray(p)
    n_pos = int(y.sum())
    if len(y) < MIN_CELL or n_pos < MIN_CELL or (len(y) - n_pos) < MIN_CELL:
        return {"n": len(y) if len(y) >= MIN_CELL else f"<{MIN_CELL}", "olay": "<10", "auroc": None}
    s, i = calib_slope_intercept(y, p)
    out = {"n": int(len(y)), "olay": n_pos, "oran": round(float(y.mean()), 4),
           "auroc": round(float(roc_auc_score(y, p)), 4), "auprc": round(float(average_precision_score(y, p)), 4),
           "brier": round(float(brier_score_loss(y, p)), 5), "kalibrasyon_egim": round(s, 3),
           "kalibrasyon_kesisim": round(i, 3), "beklenen_gozlenen": round(float(p.mean() / max(y.mean(), 1e-9)), 3)}
    if boot:
        out["auroc_ci95"] = [round(v, 4) for v in boot_ci(y, p, roc_auc_score, boot)]
    return out


def calib_curve(y, p, bins=10):
    q = pd.qcut(p, bins, labels=False, duplicates="drop")
    d = pd.DataFrame({"y": y, "p": p, "q": q}).groupby("q").agg(tahmin=("p", "mean"), gozlenen=("y", "mean"), n=("y", "size"))
    d = d[d.n >= MIN_CELL]
    return [{k: (round(float(v), 4) if k != "n" else int(v)) for k, v in r.items()} for r in d.to_dict("records")]


def net_benefit(y, decide, pt):
    n = len(y)
    tp = np.sum((decide == 1) & (y == 1))
    fp = np.sum((decide == 1) & (y == 0))
    return tp / n - fp / n * pt / (1 - pt)


def shuffled_label_auc(X, y, tr, te, rounds=100):
    """Sızıntı testi: karıştırılmış etiketle sabit sayıda ağaç eğitilir, gerçek test etiketinde AUROC ~0,5 olmalı.
    (Karıştırılmış iç doğrulamayla erken durdurma seyrek sonuçlarda yanlı düşük AUROC verebildiği için kullanılmaz.)"""
    yp = np.random.default_rng(SEED).permutation(y[tr])
    m = lgb.train(dict(objective="binary", verbose=-1, num_leaves=31, min_child_samples=200, learning_rate=0.05,
                       seed=SEED, num_threads=4), lgb.Dataset(X[tr], yp), rounds)
    return round(float(roc_auc_score(y[te], m.predict(X[te]))), 4)


class Calibrator:
    """İzotonik kalibrasyon; parça parça doğrusal interpolasyon (sıralamayı korur)."""

    def __init__(self, p, y):
        ir = IsotonicRegression(out_of_bounds="clip", y_min=1e-4, y_max=1 - 1e-4).fit(p, y)
        self.x = ir.X_thresholds_.astype(float)
        self.y = ir.y_thresholds_.astype(float)

    def __call__(self, p):
        return np.interp(p, self.x, self.y)


def queue_simulation(y_k, y_a, score, n_queues=3000, size=50, seed=SEED):
    """Sarı alanı (ESI 3) taklit eden 50 kişilik rastgele kuyruklar: kritik hastalar kaçıncı sırada?"""
    rng = np.random.default_rng(seed)
    n = len(y_k)
    res = {"model": [], "rastgele": []}
    top5_crit = {"model": 0, "rastgele": 0}
    tot_crit = 0
    top10_adm = {"model": [], "rastgele": []}
    for _ in range(n_queues):
        s = rng.choice(n, size, replace=False)
        order_m = s[np.argsort(-score[s], kind="stable")]
        order_r = rng.permutation(s)
        for name, order in (("model", order_m), ("rastgele", order_r)):
            ranks = np.where(y_k[order] == 1)[0] + 1
            res[name].extend(ranks.tolist())
            top5_crit[name] += int((ranks <= 5).sum())
            top10_adm[name].append(float(y_a[order[:10]].mean()))
        tot_crit += int(y_k[s].sum())
    return {
        "kuyruk_sayisi": n_queues, "kuyruk_buyuklugu": size, "kritik_hasta_toplam": tot_crit,
        "kritik_hastanin_medyan_sirasi": {k: float(np.median(v)) for k, v in res.items()},
        "kritik_hastalarin_ilk5te_olma_orani": {k: round(v / max(tot_crit, 1), 3) for k, v in top5_crit.items()},
        "ilk10_yatis_orani": {k: round(float(np.mean(v)), 3) for k, v in top10_adm.items()},
    }


FEATURE_BLOCKS = {
    "vitaller": ["temp_c", "heart_rate", "resp_rate", "spo2", "sbp", "dbp", "shock_index", "pulse_pressure", "map",
                 "spo2_lt92", "n_missing_vitals", "fever", "hypothermia", "tachypnea"],
    "agri": ["pain", "pain_unassessable"],
    "sikayet": None,  # cc_*
    "yas": ["age"],
    "cinsiyet_gelis_saat": ["male", "arrival_ambulance", "arrival_other", "hour_sin", "hour_cos", "night"],
    "basvuru_yatis_gecmisi": ["prior_visits_365", "prior_visits_30", "prior_admits_365", "prior_critical_365",
                              "days_since_last_visit"],
    "ilac_gecmisi": None,  # med_*
    "kronik_hastalik": None,  # dx_*
}


def _block_cols(name: str, feats: list[str]) -> list[int]:
    pref = {"sikayet": "cc_", "ilac_gecmisi": "med_", "kronik_hastalik": "dx_"}.get(name)
    cols = [f for f in feats if f.startswith(pref)] if pref else FEATURE_BLOCKS[name]
    return [feats.index(c) for c in cols if c in feats]


def logit_recalibration(p, y) -> dict:
    """Alt popülasyon için logistik yeniden kalibrasyon: p' = σ(a + b·logit p). 2 parametre (az olayda kararlı)."""
    p = np.clip(np.asarray(p), 1e-6, 1 - 1e-6)
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(np.log(p / (1 - p)).reshape(-1, 1), np.asarray(y))
    return {"a": float(lr.intercept_[0]), "b": float(lr.coef_[0][0])}


def apply_recalibration(p, rc: dict) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-(rc["a"] + rc["b"] * np.log(p / (1 - p)))))


def permutation_importance(predict, X: np.ndarray, y: np.ndarray, feats: list[str], repeats=5, seed=SEED) -> dict:
    """Blok permütasyon önemi: bir özellik bloğunun satırları BİRLİKTE karıştırılır (blok içi ilişki korunur,
    hedefle bağ koparılır). Değer = AUROC düşüşü (ortalama ± SS). Modelin hangi bilgiye dayandığını SHAP'tan
    bağımsız doğrular."""
    rng = np.random.default_rng(seed)
    base = roc_auc_score(y, predict(X))
    out = {"temel_auroc": round(float(base), 4)}
    for name in FEATURE_BLOCKS:
        idx = _block_cols(name, feats)
        if not idx:
            continue
        drops = []
        for _ in range(repeats):
            Xp = X.copy()
            perm = rng.permutation(len(X))
            Xp[:, idx] = X[perm][:, idx]
            drops.append(base - roc_auc_score(y, predict(Xp)))
        out[name] = {"auroc_dususu": round(float(np.mean(drops)), 4), "ss": round(float(np.std(drops)), 4)}
    return out


def paired_delta_ci(y, p_a, p_b, n=500, seed=SEED) -> dict:
    """Aynı bootstrap örneklemlerinde AUROC(a) − AUROC(b); %95 GA ve farkın ≤0 olduğu örneklem oranı."""
    rng = np.random.default_rng(seed)
    y, p_a, p_b = map(np.asarray, (y, p_a, p_b))
    d = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() == y[i].max():
            continue
        d.append(roc_auc_score(y[i], p_a[i]) - roc_auc_score(y[i], p_b[i]))
    d = np.array(d)
    return {"fark": round(float(roc_auc_score(y, p_a) - roc_auc_score(y, p_b)), 4),
            "ga95": [round(float(np.quantile(d, 0.025)), 4), round(float(np.quantile(d, 0.975)), 4)],
            "fark_le_0_orani": round(float((d <= 0).mean()), 4)}


def temporal_validation(df: pd.DataFrame, X: pd.DataFrame, params: dict, tgt: str, cut_train=2016, cut_test=2018) -> dict:
    """Zaman bazlı dış geçerlilik: tahmini yılı ≤ cut_train olan başvurularla eğit + kalibre et,
    ≥ cut_test olanlarda test et (arada 1 yıl boşluk: anchor_year_group ±1 yıl belirsizliği).
    Test dönemine başvurusu olan hastalar eğitimden tamamen çıkarılır (hasta sızıntısı yok)."""
    if "donem_yil" not in df or df.donem_yil.isna().all():
        return {"durum": "dönem bilgisi yok"}
    yr = df.donem_yil.values
    te = np.where(yr >= cut_test)[0]
    te_pat = set(df.subject_id.values[te])
    pool = np.where((yr <= cut_train) & ~df.subject_id.isin(te_pat).values)[0]
    g = df.subject_id.values[pool]
    a_, c_ = next(GroupShuffleSplit(1, test_size=0.15, random_state=SEED + 2).split(pool, groups=g))
    fit_i, cal_i = pool[a_], pool[c_]
    b_, v_ = next(GroupShuffleSplit(1, test_size=0.12, random_state=SEED + 3).split(fit_i, groups=df.subject_id.values[fit_i]))
    itr, iva = fit_i[b_], fit_i[v_]
    y = df[tgt].values
    m = fit_lgb(X.values[itr], y[itr], X.values[iva], y[iva], params)
    cal = Calibrator(m.predict(X.values[cal_i], num_iteration=m.best_iteration), y[cal_i])
    p = cal(m.predict(X.values[te], num_iteration=m.best_iteration))
    res = {"egitim_donemi": f"≤{cut_train}", "test_donemi": f"≥{cut_test}", "n_egitim": int(len(fit_i)),
           "n_test": int(len(te)), "test": metrics(y[te], p)}
    esi = df.esi.values[te]
    hv = ~np.isnan(esi)
    res["yalniz_ESI_auroc"] = round(float(roc_auc_score(y[te][hv], -esi[hv])), 4)
    e3 = esi == 3
    res["ESI3_auroc"] = round(float(roc_auc_score(y[te][e3], p[e3])), 4)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("models/triage_v1"))
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--quick", action="store_true", help="tek parametre seti, bootstrap yok (test için)")
    ap.add_argument("--version", default="triage_v1")
    a = ap.parse_args()
    t0 = time.time()
    a.out.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(a.data)
    df = df[df.sonuc_bilinmiyor == 0].reset_index(drop=True)
    X = make_features(df)
    tr, cal, te = split(df)
    print(f"eğitim {len(tr):,} | kalibrasyon {len(cal):,} | test {len(te):,}")
    # iç doğrulama (erken durdurma + hiperparametre) eğitimin içinden, hasta bazlı
    gi = df.subject_id.values[tr]
    itr, iva = next(GroupShuffleSplit(1, test_size=0.12, random_state=SEED + 1).split(tr, groups=gi))
    itr, iva = tr[itr], tr[iva]

    grid = PARAM_GRID[:1] if a.quick else PARAM_GRID
    card: dict = {"surum": a.version, "egitim_tarihi": time.strftime("%Y-%m-%d"),
                  "veri": "MIMIC-IV-ED v2.2", "n_egitim": int(len(tr)), "n_kalibrasyon": int(len(cal)),
                  "n_test": int(len(te)), "ozellikler": FEATURES, "modeller": {}}
    bundle: dict = {"features": FEATURES, "models": {}, "calibrators": {}, "version": a.version}
    preds_test: dict[str, np.ndarray] = {}
    preds_cal: dict[str, np.ndarray] = {}

    for tgt in TARGETS:
        y = df[tgt].values
        best = None
        for i, prm in enumerate(grid):
            m = fit_lgb(X.values[itr], y[itr], X.values[iva], y[iva], prm)
            auc = roc_auc_score(y[iva], m.predict(X.values[iva], num_iteration=m.best_iteration))
            print(f"  {tgt} grid{i}: iç AUROC {auc:.4f}, ağaç {m.best_iteration}")
            if best is None or auc > best[0]:
                best = (auc, i, m)
        _, bi, m = best
        # monotonluk kısıtının bedeli (iç doğrulamada)
        m_free = fit_lgb(X.values[itr], y[itr], X.values[iva], y[iva], grid[bi], monotone=False)
        auc_free = roc_auc_score(y[iva], m_free.predict(X.values[iva], num_iteration=m_free.best_iteration))
        raw_cal = m.predict(X.values[cal], num_iteration=m.best_iteration)
        calib = Calibrator(raw_cal, y[cal])
        p_te = calib(m.predict(X.values[te], num_iteration=m.best_iteration))
        p_raw_te = m.predict(X.values[te], num_iteration=m.best_iteration)
        preds_test[tgt] = p_te
        preds_cal[tgt] = calib(raw_cal)
        bundle["models"][tgt] = m.model_to_string(num_iteration=m.best_iteration)
        bundle["calibrators"][tgt] = {"x": calib.x.tolist(), "y": calib.y.tolist()}

        # karşılaştırmalar
        esi = df.esi.values
        has_esi = ~np.isnan(esi[te])
        Xe = X.assign(esi=df.esi.values)
        feats_e = FEATURES + ["esi"]
        m_esi = fit_lgb(Xe.values[itr], y[itr], Xe.values[iva], y[iva], grid[bi], feats=feats_e)
        p_esi_model = m_esi.predict(Xe.values[te], num_iteration=m_esi.best_iteration)
        lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))
        Xl = X.copy()
        for c in X.columns:
            if Xl[c].isna().any():
                Xl[c + "_eksik"] = Xl[c].isna().astype(float)
                Xl[c] = Xl[c].fillna(X[c].iloc[tr].median())
        lr.fit(Xl.values[tr], y[tr])
        p_lr = lr.predict_proba(Xl.values[te])[:, 1]

        yt = y[te]
        entry = {
            "secilen_parametre": grid[bi], "agac_sayisi": int(m.best_iteration),
            "ic_dogrulama_auroc_monoton": round(float(best[0]), 4), "ic_dogrulama_auroc_kisitsiz": round(float(auc_free), 4),
            "test": metrics(yt, p_te, boot=0 if a.quick else a.boot),
            "test_kalibrasyonsuz": metrics(yt, p_raw_te),
            "kalibrasyon_egrisi": calib_curve(yt, p_te),
            "karsilastirma_auroc": {
                "yalniz_ESI": round(float(roc_auc_score(yt[has_esi], -esi[te][has_esi])), 4),
                "lojistik_regresyon_ESIsiz": round(float(roc_auc_score(yt, p_lr)), 4),
                "LightGBM_ESIsiz (ANA)": round(float(roc_auc_score(yt, p_te)), 4),
                "LightGBM_ESI_dahil": round(float(roc_auc_score(yt, p_esi_model)), 4),
            },
        }
        e3 = esi[te] == 3
        entry["ESI3_test"] = metrics(yt[e3], p_te[e3], boot=0 if a.quick else a.boot)
        e23 = np.isin(esi[te], [2, 3])
        entry["ESI2_3_test"] = metrics(yt[e23], p_te[e23])
        # alt gruplar (adalet denetimi; ırk modele girmez)
        sub = {}
        dte = df.iloc[te]
        groups = {
            "cinsiyet": dte.sex.fillna("bilinmiyor").values,
            "gelis": dte.arrival.values,
            "irk": dte.race.fillna("").str.upper().map(
                lambda r: "Beyaz" if "WHITE" in r else "Siyah" if "BLACK" in r else "Hispanik" if ("HISPANIC" in r or "LATINO" in r)
                else "Asyalı" if "ASIAN" in r else "Diğer/bilinmiyor").values,
            "ilac_gecmisi": np.where(dte.med_count.notna(), "var", "yok"),
            "yas": pd.cut(dte.age, [0, 44, 64, 79, 200], labels=["18-44", "45-64", "65-79", "80+"]).astype(str).values
            if "age" in dte else np.array(["bilinmiyor"] * len(dte)),
            "onceki_basvuru": np.where(dte.prior_visits_365 > 0, "var", "yok"),
        }
        for gname, gv in groups.items():
            sub[gname] = {str(k): metrics(yt[gv == k], p_te[gv == k]) for k in pd.unique(gv)}
        entry["alt_gruplar"] = sub
        # SHAP tabanlı küresel önem
        contrib = m.predict(X.values[te][:20000], pred_contrib=True)[:, :-1]
        imp = pd.Series(np.abs(contrib).mean(0), index=FEATURES).sort_values(ascending=False)
        entry["ozellik_onemi_shap"] = {k: round(float(v), 4) for k, v in imp.head(20).items()}
        # blok permütasyon önemi (test alt örneklemi) ve ESI'ye karşı eşleştirilmiş bootstrap farkı
        sub_i = np.random.default_rng(SEED).choice(len(te), min(60000, len(te)), replace=False)
        entry["permutasyon_onemi"] = permutation_importance(
            lambda Z: m.predict(Z, num_iteration=m.best_iteration), X.values[te][sub_i], yt[sub_i], FEATURES,
            repeats=2 if a.quick else 5)
        entry["model_vs_ESI_eslestirilmis_bootstrap"] = paired_delta_ci(
            yt[has_esi], p_te[has_esi], -esi[te][has_esi], n=50 if a.quick else 500)
        entry["zaman_bazli_dogrulama"] = temporal_validation(df, X, grid[bi], tgt)
        print(f"  {tgt}: zaman bazlı {entry['zaman_bazli_dogrulama']}")
        card["modeller"][tgt] = entry
        print(f"  {tgt}: test AUROC {entry['test']['auroc']}, ESI3 {entry['ESI3_test'].get('auroc')}, "
              f"karşılaştırma {entry['karsilastirma_auroc']}")

    # ---- eşikler (kalibrasyon setinden; test görülmeden) ----
    dcal = df.iloc[cal]
    esi_c = dcal.esi.values
    ref = {
        "kritik_ESI2_ort": float(dcal.kritik[esi_c == 2].mean()), "kritik_ESI3_ort": float(dcal.kritik[esi_c == 3].mean()),
        "yatis_ESI2_ort": float(dcal.yatis[esi_c == 2].mean()), "yatis_ESI3_ort": float(dcal.yatis[esi_c == 3].mean()),
    }
    pk_c, pa_c = preds_cal["kritik"], preds_cal["yatis"]
    e3c = esi_c == 3
    # Öncelik puanı: sarı alan (ESI 3) referans popülasyonunda kritik ve yatış riskinin yüzdelik sıraları
    qs = np.linspace(0, 1, 201)
    ref_q = {"kritik": np.quantile(pk_c[e3c], qs).tolist(), "yatis": np.quantile(pa_c[e3c], qs).tolist(), "q": qs.tolist()}
    W_K, W_A = 0.7, 0.3

    def prio(pk, pa):
        rk = np.interp(pk, ref_q["kritik"], qs)
        ra = np.interp(pa, ref_q["yatis"], qs)
        return 100 * (W_K * rk + W_A * ra)

    # Gizli yüksek risk: ESI 2 hastası kadar riskli (kritik VEYA yatış); bütçe ESI 3'ün en fazla %10'u
    k_thr = ref["kritik_ESI2_ort"]
    a_thr = ref["yatis_ESI2_ort"]
    alert_c = (pk_c[e3c] >= k_thr) | (pa_c[e3c] >= a_thr)
    if alert_c.mean() > 0.10:  # bütçeyi aşarsa eşikleri birlikte yükselt
        for f in np.linspace(1.0, 3.0, 81):
            alert_c = (pk_c[e3c] >= k_thr * f) | (pa_c[e3c] >= min(a_thr * f ** 0.25, 0.99))
            if alert_c.mean() <= 0.10:
                k_thr, a_thr = k_thr * f, min(a_thr * f ** 0.25, 0.99)
                break
    # Öncelik düzeyleri: öncelik puanının ESI 3 içindeki dağılımına göre
    pr_c = prio(pk_c, pa_c)
    levels = {"P1": None, "P2": float(np.quantile(pr_c[e3c], 0.75)), "P3": float(np.quantile(pr_c[e3c], 0.40))}
    thresholds = {"gizli_risk_kritik": float(k_thr), "gizli_risk_yatis": float(a_thr),
                  "oncelik_P2_puan": levels["P2"], "oncelik_P3_puan": levels["P3"],
                  "agirlik_kritik": W_K, "agirlik_yatis": W_A, "referans": ref}
    bundle["thresholds"] = thresholds
    bundle["reference_quantiles"] = ref_q
    # Sarı alan için GÖSTERİLEN olasılıkların yeniden kalibrasyonu (ESI 3 ≈ sarı alan). Model ESI'yi görmediği için
    # ESI 3 içinde riski genel kalibrasyona göre fazla tahmin eder. Sıralama, düzeyler ve eşikler GENEL olasılıkla
    # hesaplanır (yeniden kalibrasyon monoton olduğundan sarı alan içi sıralama değişmez); yalnızca ekranda gösterilen
    # "%" değerleri bu düzeltmeyi kullanır.
    bundle["recalibration_sari"] = {"kritik": logit_recalibration(pk_c[e3c], dcal.kritik.values[e3c]),
                                    "yatis": logit_recalibration(pa_c[e3c], dcal.yatis.values[e3c])}

    # ---- test setinde ürün ölçütleri ----
    dte = df.iloc[te]
    esi_t = dte.esi.values
    pk, pa = preds_test["kritik"], preds_test["yatis"]
    yk, ya = dte.kritik.values, dte.yatis.values
    e3 = esi_t == 3
    alert = e3 & ((pk >= k_thr) | (pa >= a_thr))
    pr = prio(pk, pa)
    p1 = alert
    p2 = ~p1 & (pr >= levels["P2"])
    p3 = ~p1 & ~p2 & (pr >= levels["P3"])
    p4 = ~p1 & ~p2 & ~p3
    lvl_tab = {}
    for name, msk in (("P1 (gizli yüksek risk)", p1), ("P2", p2), ("P3", p3), ("P4", p4)):
        mm = msk & e3
        lvl_tab[name] = {"ESI3_icindeki_pay": round(float(mm.sum() / e3.sum()), 3),
                         "kritik_oran": round(float(yk[mm].mean()), 4) if mm.sum() >= MIN_CELL else None,
                         "yatis_oran": round(float(ya[mm].mean()), 3) if mm.sum() >= MIN_CELL else None,
                         "n": int(mm.sum()) if mm.sum() >= MIN_CELL else "<10"}
    card["urun"] = {
        "referans_oranlar_kalibrasyon": {k: round(v, 4) for k, v in ref.items()},
        "esikler": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in thresholds.items() if k != "referans"},
        "gizli_risk_uyarisi_test": {
            "ESI3_icinde_uyari_orani": round(float(alert[e3].mean()), 4),
            "uyari_alanlarda_yatis": round(float(ya[alert].mean()), 3),
            "uyari_alanlarda_kritik": round(float(yk[alert].mean()), 4),
            "uyari_almayan_ESI3_yatis": round(float(ya[e3 & ~alert].mean()), 3),
            "uyari_almayan_ESI3_kritik": round(float(yk[e3 & ~alert].mean()), 4),
            "ESI2_yatis": round(float(ya[esi_t == 2].mean()), 3), "ESI2_kritik": round(float(yk[esi_t == 2].mean()), 4),
            "ESI3_kritiklerin_yakalanma_orani": round(float(alert[e3 & (yk == 1)].mean()), 3),
        },
        "oncelik_duzeyleri_ESI3_test": lvl_tab,
        "oncelik_puani_auroc_ESI3": {"kritik": round(float(roc_auc_score(yk[e3], pr[e3])), 4),
                                     "yatis": round(float(roc_auc_score(ya[e3], pr[e3])), 4)},
        "kuyruk_simulasyonu_ESI3": queue_simulation(yk[e3], ya[e3], pr[e3], n_queues=500 if a.quick else 3000),
    }
    # karar eğrisi (yatış): model vs ESI≤2 vs herkes
    dca = []
    for pt in [0.2, 0.3, 0.4, 0.5, 0.6]:
        hv = ~np.isnan(esi_t)
        dca.append({"esik": pt,
                    "model": round(float(net_benefit(ya[hv], (pa[hv] >= pt).astype(int), pt)), 4),
                    "ESI_1_2": round(float(net_benefit(ya[hv], (esi_t[hv] <= 2).astype(int), pt)), 4),
                    "herkes": round(float(net_benefit(ya[hv], np.ones(hv.sum(), int), pt)), 4)})
    card["urun"]["karar_egrisi_yatis"] = dca
    card["urun"]["sari_alan_yeniden_kalibrasyon_ESI3_test"] = {
        t: {"once": {k: metrics(dte[t].values[e3], pp[e3])[k] for k in ("beklenen_gozlenen", "kalibrasyon_egim")},
            "sonra": {k: metrics(dte[t].values[e3], apply_recalibration(pp[e3], bundle["recalibration_sari"][t]))[k]
                      for k in ("beklenen_gozlenen", "kalibrasyon_egim", "auroc")}}
        for t, pp in (("kritik", pk), ("yatis", pa))}
    # sızıntı testi: etiketi karıştırılmış veride AUROC ~0,5 olmalı
    card["sizinti_testi_karisik_etiket_auroc"] = shuffled_label_auc(X.values, df.kritik.values, tr, te)
    card["sure_sn"] = round(time.time() - t0, 1)

    joblib.dump(bundle, a.out / "bundle.joblib", compress=3)
    (a.out / "model_card.json").write_text(json.dumps(card, ensure_ascii=False, indent=2))
    print(json.dumps(card["urun"], ensure_ascii=False, indent=1))
    print("sızıntı testi", card["sizinti_testi_karisik_etiket_auroc"], "süre", card["sure_sn"])


if __name__ == "__main__":
    main()
