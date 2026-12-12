"""Servis yolu kontrolü: gerçek model paketiyle, sitenin kullandığı API (/api/score) ile modelin doğrudan skorlaması aynı sonucu veriyor mu?

Kullanım (model paketi depoda yoktur; PhysioNet erişimi olan kişide bulunur):
    python scripts/servis_yolu_kontrolu.py models/triage_v1_3
Yalnız uydurma hastalar kullanır. Çıktı: farklı sonuç sayısı (0 olmalı), düzeylere göre ortalama kritik risk
(P1 > P2 > P3 > P4 olmalı), olasılıkların 0-1 aralığında olması ve vitaller kötüleşince riskin artması.
"""
import sys, os, json, math
sys.path.insert(0, os.getcwd())
os.environ["TRIAGE_MODEL"] = sys.argv[1]
from fastapi.testclient import TestClient
import app.server as srv
from triage.synthetic import make_queue
from triage import kurallar
c = TestClient(srv.app)
recs = make_queue(300, seed=123, area="sari")
# 1) API yolu ile doğrudan model yolu aynı mı
from triage.model import TriageModel
m = TriageModel(sys.argv[1] + "/bundle.joblib")
from datetime import datetime
for r in recs: r["arrival_hour"] = datetime.now().hour
direct = m.score([dict(r) for r in recs])
farklar, n = 0, 0
for r, d in zip(recs, direct or [None]*len(recs)):
    body = {k: v for k, v in r.items() if k not in ("bekleme_dk", "senaryo", "id", "ad")}
    out = c.post("/api/score", json=body).json()
    if d is None: continue
    d = d.as_dict(); n += 1
    for k in ("p_kritik", "p_yatis", "oncelik_puani", "duzey", "gizli_risk"):
        a, b = out.get(k), d.get(k)
        if isinstance(a, float) and isinstance(b, float):
            if abs(a - b) > (0.051 if k=="oncelik_puani" else 5.1e-5): farklar += 1
        elif a != b: farklar += 1
print("karşılaştırılan hasta", n, "fark", farklar)
# 2) düzey dağılımı ve monotonluk: kritik risk düzeyle artıyor mu
import collections
d = [x.as_dict() for x in direct]
by = collections.defaultdict(list)
for x in d: by[x["duzey"]].append(x["p_kritik"])
print({k: (len(v), round(sum(v)/len(v), 4)) for k, v in sorted(by.items())})
# 3) uç değerler ve geçerlilik
print("olasılıklar 0-1:", all(0 <= x["p_kritik"] <= 1 and 0 <= x["p_yatis"] <= 1 for x in d))
# 4) vital kötüleşince risk artıyor mu (monoton kısıt)
base = {k: v for k, v in recs[0].items() if k not in ("bekleme_dk", "senaryo")}
lo = m.score([{**base, "spo2": 98, "heart_rate": 80, "sbp": 125}])[0].as_dict()["p_kritik"]
hi = m.score([{**base, "spo2": 86, "heart_rate": 130, "sbp": 85}])[0].as_dict()["p_kritik"]
print("kötüleşen vital riski artırıyor:", hi > lo, round(lo, 4), round(hi, 4))
