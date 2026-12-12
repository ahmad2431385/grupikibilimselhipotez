"""Servis akışı benzetimi ve kırmızı alan kural katmanı (app/server.py, triage/kurallar.py)."""
import time

from test_triage import bundle_dir, client  # noqa: F401  (pytest fixture'ları)


def _session(client):
    import app.server as srv
    client.get("/api/queue?alan=sari")  # oturumu oluşturur
    return srv, srv.S.sessions["yerel"]


def _waiting(srv, st, t, area="sari"):
    rows = [r for r in st.patients.values() if r["alan"] == area and r["durum"] == "bekliyor"]
    return rows, [srv._effective(r, t) for r in rows]


def test_flow_keeps_queue_alive_and_within_targets(client):
    srv, st = _session(client)
    rows, _ = _waiting(srv, st, st.flow_ts)
    assert len(rows) == 50
    # Başlangıçta gizli riskli hasta hedef süresinin (10 dk) içinde olmalı.
    assert all(e["bekleme_dk"] < 10 for r, e in zip(*_waiting(srv, st, st.flow_ts)) if r["skor"]["gizli_risk"])
    secili = rows[0]["id"]
    t = st.flow_ts
    for _ in range(80):  # 60 dakika
        t += srv.FLOW_TICK_S
        srv._flow_tick(st, t, secili)
    rows, eff = _waiting(srv, st, t)
    assert 45 <= len(rows) <= 51
    assert sum(e["sure_asildi"] for r, e in zip(rows, eff) if r["id"] != secili) <= 3
    assert st.patients[secili]["durum"] == "bekliyor"  # kullanıcının açtığı hasta alınmaz
    assert 13 <= len(_waiting(srv, st, t, "yesil")[0]) <= 15
    assert any(a["olay"] == "akis_muayeneye_alindi" for a in st.audit)
    assert len({r["id"] for r in st.patients.values()}) == len(st.patients)


def test_flow_pauses_when_nobody_watches_and_can_be_switched_off(client):
    srv, st = _session(client)
    pid = next(r["id"] for r in st.patients.values() if r["alan"] == "yesil")
    before = srv._effective(st.patients[pid], time.time())["bekleme_dk"]
    later = time.time() + 3 * 3600  # üç saat sonra geri dönülür
    srv._flow(st, later, secili=pid)
    after = srv._effective(st.patients[pid], later)["bekleme_dk"]
    assert after - before <= srv.FLOW_MAX_TICKS * srv.FLOW_TICK_S / 60 + 0.2  # saat durmuş: en çok 6 dk yaşlanır

    assert client.post("/api/demo/flow", json={"acik": False}).json() == {"akis": False}
    n = len(st.audit)
    srv._flow(st, time.time() + 200)
    assert not any(a["olay"].startswith("akis_muayene") for a in st.audit[n:])
    assert client.get("/api/queue?alan=sari").json()["akis"] is False
    assert client.post("/api/demo/flow", json={"acik": True}).json() == {"akis": True}


def test_rule_layer_routes_to_red_with_reason(client, monkeypatch):
    srv, st = _session(client)
    from triage import kurallar
    rec = {"age": 60, "sex": "E", "arrival": "ayakta", "alan": "sari", "complaints": ["nefes_darligi"], "temp_c": 36.8,
           "heart_rate": 96, "resp_rate": 20, "spo2": 80, "sbp": 120, "dbp": 70, "pain": 2}
    # Ölçüt listesi boşken kural katmanı kimseyi taşımaz.
    monkeypatch.setattr(kurallar, "KIRMIZI_OLCUTLERI", [])
    monkeypatch.setattr(kurallar, "ALAN_TABANI", [])
    assert kurallar.kirmizi_nedenleri(rec) == []
    assert client.post("/api/patients", json=rec).json()["alan"] == "sari"

    # Yalnızca bu test için uydurma bir ölçüt (klinik eşik değildir).
    monkeypatch.setattr(kurallar, "KIRMIZI_OLCUTLERI", [
        {"alan": "spo2", "islem": "<", "deger": 85, "gerekce": "TEST: SpO₂ 85'in altında", "kaynak": "test"},
        {"alan": "sok_indeksi", "islem": ">=", "deger": 1.5, "gerekce": "TEST: şok indeksi", "kaynak": "test",
         "kosul": [{"alan": "age", "islem": ">=", "deger": 18}]},
    ])
    assert client.post("/api/score", json=rec).json()["kirmizi_nedenler"] == ["TEST: SpO₂ 85'in altında"]
    p = client.post("/api/patients", json=rec).json()
    assert p["alan"] == "kirmizi" and p["kirmizi_kaynak"] == "kural" and p["kirmizi_nedenler"] == ["TEST: SpO₂ 85'in altında"]
    red = client.get("/api/queue?alan=kirmizi").json()["hastalar"]
    assert p["id"] in [r["id"] for r in red]
    assert any(a["olay"] == "kural_kirmizi_alan" and a["hasta"] == p["id"] for a in client.get("/api/audit").json())
    assert kurallar.kirmizi_nedenleri({"heart_rate": 150, "sbp": 90, "age": 40}) == ["TEST: şok indeksi"]
    assert kurallar.kirmizi_nedenleri({"heart_rate": 150, "sbp": 90, "age": 12}) == []
    assert kurallar.kirmizi_nedenleri({"spo2": None}) == []  # girilmemiş değer ölçütü karşılamaz
    assert client.get("/api/meta").json()["kirmizi_olcutleri"][0]["kaynak"] == "test"

    # Başlangıç senaryosu: ölçütü karşılayan hasta sarı/yeşil kuyrukta beklemez.
    srv.reset_demo(st, seed=11)
    for area in ("sari", "yesil"):
        assert all(not kurallar.kirmizi_nedenleri(r) for r in _waiting(srv, st, time.time(), area)[0])
    assert len(_waiting(srv, st, time.time())[0]) == 50

    # Kayıt düzeltmesi ölçütü karşılar hale getirirse hasta kırmızıya alınır.
    pid = _waiting(srv, st, time.time())[0][0]["id"]
    kayit = client.get(f"/api/patients/{pid}").json()["kayit"]
    out = client.put(f"/api/patients/{pid}", json={**kayit, "spo2": 79}).json()
    assert out["hasta"]["alan"] == "kirmizi" and out["hasta"]["kirmizi_kaynak"] == "kural"


def test_area_floor_rule_scope_and_dedupe(client, monkeypatch):
    srv, st = _session(client)
    from triage import kurallar
    rec = {"age": 50, "sex": "K", "arrival": "ambulans", "alan": "yesil", "complaints": ["ekstremite_yaralanma"], "temp_c": 36.7,
           "heart_rate": 80, "resp_rate": 16, "spo2": 98, "sbp": 124, "dbp": 78, "pain": 3}
    monkeypatch.setattr(kurallar, "ALAN_TABANI", [])
    assert client.post("/api/patients", json=rec).json()["alan"] == "yesil"  # taban kuralı tanımlı değilken dokunulmaz
    # Yalnızca bu test için uydurma kurallar (klinik eşik değildir).
    monkeypatch.setattr(kurallar, "ALAN_TABANI", [
        {"alan": "arrival", "islem": "==", "deger": "ambulans", "gerekce": "TEST: yeşile alınamaz", "kaynak": "test"}])
    monkeypatch.setattr(kurallar, "KIRMIZI_OLCUTLERI", [
        {"no": "T1", "alan": "spo2", "islem": "<", "deger": 80, "gerekce": "TEST: çok düşük", "kaynak": "a", "grup": "B"},
        {"no": "T2", "alan": "spo2", "islem": "<", "deger": 85, "gerekce": "TEST: düşük", "kaynak": "b", "grup": "B"},
        {"no": "T3", "alan": "complaints", "islem": "icerir", "deger": ["ates"], "gerekce": "TEST: şikâyet", "kaynak": "c", "grup": "A"}])
    assert client.post("/api/score", json=rec).json()["alan_tabani"]["gerekce"] == "TEST: yeşile alınamaz"
    p = client.post("/api/patients", json=rec).json()
    assert p["alan"] == "sari" and p["alan_notu"] == "TEST: yeşile alınamaz"
    # Aynı alanda aynı yönde iki ölçüt: yalnız ilki; en güçlü kaynak (A) üstte.
    m = kurallar.eslesen_olcutler({"age": 40, "spo2": 70, "complaints": ["ates"]})
    assert [o["no"] for o in m] == ["T3", "T1"]
    assert kurallar.eslesen_olcutler({"age": 40, "spo2": 82}) == [{"no": "T2", "gerekce": "TEST: düşük", "kaynak": "b", "grup": "B"}]
    # Ölçütler yalnız yetişkin içindir; yaş girilmemişse yetişkin sayılır.
    assert kurallar.eslesen_olcutler({"age": 10, "spo2": 70}) == []
    assert kurallar.kirmizi_nedenleri({"spo2": 70}) == ["TEST: çok düşük"]
    # Akış: kırmızıya alınan hasta bir süre sonra listeden çıkar; yeşil kuyruğa taban kuralına takılan hasta girmez.
    srv.reset_demo(st, seed=5)
    t = st.flow_ts
    for _ in range(60):
        t += srv.FLOW_TICK_S
        srv._flow_tick(st, t, None)
    assert all((t - r["kirmizi_ts"]) / 60 <= srv.RED_STAY_MIN + 1 for r in st.patients.values() if r["durum"] == "kirmizi_alanda")
    assert all(r["arrival"] != "ambulans" for r in _waiting(srv, st, t, "yesil")[0])
    assert 45 <= len(_waiting(srv, st, t)[0]) <= 51


def test_onayli_olcutler():
    """Onaylı liste (seçenek a): SpO₂ 92'nin altı kırmızı, tam 92 değil; ambulansla gelen yeşile alınamaz; çocukta uygulanmaz."""
    from triage import kurallar
    base = {"age": 50, "spo2": 98, "heart_rate": 80, "resp_rate": 16, "sbp": 120, "complaints": []}
    assert kurallar.kirmizi_nedenleri(base) == []
    assert kurallar.eslesen_olcutler({**base, "spo2": 89})[0]["no"] == "K01"
    assert [o["no"] for o in kurallar.eslesen_olcutler({**base, "spo2": 91})] == ["K02"]
    assert kurallar.kirmizi_nedenleri({**base, "spo2": 92}) == []
    assert [o["no"] for o in kurallar.eslesen_olcutler({**base, "heart_rate": 140})] == ["K07"]
    assert kurallar.eslesen_olcutler({**base, "complaints": ["inme"]})[0]["no"] == "K13"
    assert kurallar.eslesen_olcutler({**base, "trauma_team": True})[0]["no"] == "K17"
    assert kurallar.kirmizi_nedenleri({**base, "spo2": 85, "age": 10}) == []
    assert kurallar.alan_tabani({**base, "arrival": "ambulans"})["gerekce"].startswith("Ambulans")
    assert kurallar.alan_tabani({**base, "arrival": "ayakta"}) is None
