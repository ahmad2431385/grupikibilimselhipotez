"""Gerçek model olmadan kurulumu denemek için SENTETİK bir model paketi üretir.

Gerçek model paketi (bundle.joblib) MIMIC verisinden türetildiği için depoda
ve teslim dosyasında yoktur (PhysioNet veri kullanım sözleşmesi). Bu betik,
kodun uçtan uca çalıştığını görebilmeniz için uydurma hastalarla küçük bir
model eğitir ve arayüzü onunla açar:

    python -m triage.demo_bundle --serve

sonra tarayıcıda http://127.0.0.1:8000 adresini açın.

ÖNEMLİ: Bu yalnız bir KURULUM DENEMESİDİR, başarı ölçümü değildir.
- Hastalar uydurmadır (triage/synthetic.py); etiketler basit bir kuraldan
  ve rastgele gürültüden üretilir.
- Ekrandaki riskler ve sıralama gerçek modelin vereceği sonuçlar değildir.
- Belgelerdeki sayılar (AUROC 0,899 vb.) bu modelden değil, gerçek veriyle
  eğitilen modelden gelir: docs/model_card_triage_v1.json.
Gerçek modelle çalışan demo web sitesindedir.
"""
from __future__ import annotations

import argparse
import os
import random
from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np

from triage.features import FEATURES, make_features
from triage.synthetic import make_patient

VARSAYILAN_KLASOR = Path(__file__).resolve().parents[1] / "models" / "deneme_sentetik"
SURUM = "deneme-sentetik (gerçek model değil)"


def build_demo_bundle(out_dir: str | Path, n: int = 3000, seed: int = 0, version: str = SURUM) -> Path:
    """Uydurma hastalarla küçük bir model paketi yazar; bundle.joblib yolunu döndürür.

    Model kartı (model_card.json) bilerek yazılmaz: arayüzde gerçek başarı
    sayıları sentetik modelin yanında görünmesin.
    """
    rng = random.Random(seed)
    recs = [make_patient(rng, i) for i in range(n)]
    X = make_features(recs)
    # Etiket kuralı: şok indeksi, düşük oksijen ve ambulansla geliş riski artırır + gürültü.
    sev = ((np.nan_to_num(X.shock_index, nan=0.7) - 0.7) * 3
           + (95 - np.nan_to_num(X.spo2, nan=97)) * 0.15 + X.arrival_ambulance)
    nrng = np.random.default_rng(seed)
    y_k = (sev + nrng.normal(0, 1, len(X)) > 2.2).astype(int)
    y_a = (sev + nrng.normal(0, 1, len(X)) > 0.6).astype(int)
    params = dict(objective="binary", verbose=-1, num_leaves=7, min_child_samples=20)
    models, calib = {}, {}
    for hedef, y in (("kritik", y_k), ("yatis", y_a)):
        m = lgb.train(params, lgb.Dataset(X.values, y), 40)
        models[hedef] = m.model_to_string()
        calib[hedef] = {"x": [0.0, 1.0], "y": [0.0, 1.0]}
    q = np.linspace(0, 1, 201)
    pk = lgb.Booster(model_str=models["kritik"]).predict(X.values)
    pa = lgb.Booster(model_str=models["yatis"]).predict(X.values)
    bundle = {
        "features": FEATURES, "models": models, "calibrators": calib, "version": version,
        "thresholds": {"gizli_risk_kritik": float(np.quantile(pk, 0.95)),
                       "gizli_risk_yatis": float(np.quantile(pa, 0.97)),
                       "oncelik_P2_puan": 75.0, "oncelik_P3_puan": 45.0,
                       "agirlik_kritik": 0.7, "agirlik_yatis": 0.3, "referans": {}},
        "reference_quantiles": {"kritik": np.quantile(pk, q).tolist(),
                                "yatis": np.quantile(pa, q).tolist(), "q": q.tolist()},
    }
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    yol = out / "bundle.joblib"
    joblib.dump(bundle, yol)
    return yol


def main() -> None:
    ap = argparse.ArgumentParser(description="Sentetik deneme modeli üretir (başarı ölçümü değildir).")
    ap.add_argument("--out", default=str(VARSAYILAN_KLASOR), help="paketin yazılacağı klasör")
    ap.add_argument("--serve", action="store_true", help="paketi ürettikten sonra arayüzü başlat")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()

    yol = build_demo_bundle(a.out)
    print(f"Sentetik deneme paketi yazıldı: {yol}")
    print("UYARI: Bu model uydurma hastalarla eğitildi. Yalnız kurulum denemesidir, başarı ölçümü değildir.")
    if a.serve:
        import uvicorn

        os.environ["TRIAGE_MODEL"] = str(Path(a.out))
        print(f"Arayüz: http://127.0.0.1:{a.port}  (durdurmak için Ctrl+C)")
        uvicorn.run("app.server:app", host="127.0.0.1", port=a.port)


if __name__ == "__main__":
    main()
