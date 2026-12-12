"""Kayıtlı hastanın triaj bilgisini düzeltme: skor yeniden hesaplanır, eski ve yeni değerler kayda geçer."""
from test_triage import bundle_dir, client  # noqa: F401  (pytest fixture'ları)


def test_edit_patient_rescored_and_logged(client, monkeypatch):
    from triage import kurallar  # düzeltme mekanizmasını sınar; kural katmanı ayrı testte (test_akis.py)
    monkeypatch.setattr(kurallar, "KIRMIZI_OLCUTLERI", [])
    rec = {"ad": "Deneme H.", "age": 45, "sex": "K", "arrival": "ayakta", "complaints": ["ekstremite_yaralanma"],
           "temp_c": 36.7, "heart_rate": 78, "resp_rate": 16, "spo2": 99, "sbp": 122, "dbp": 78, "pain": 4}
    p = client.post("/api/patients", json=rec).json()
    pid = p["id"]

    kayit = client.get(f"/api/patients/{pid}").json()["kayit"]
    assert kayit["heart_rate"] == 78 and kayit["complaints"] == ["ekstremite_yaralanma"]

    # Aynı kayıt gönderilirse hiçbir şey değişmez ve düzeltme kaydı oluşmaz.
    same = client.put(f"/api/patients/{pid}", json=kayit).json()
    assert same["degisti"] is False and "duzeltmeler" not in same["hasta"]

    # Ölçüm düzeltilir: belirgin kötü vitaller, yeni şikâyet.
    fix = {**kayit, "heart_rate": 132, "spo2": 86, "sbp": 88, "resp_rate": 28, "complaints": ["nefes_darligi"], "alan": "kirmizi"}
    out = client.put(f"/api/patients/{pid}", json=fix).json()
    assert out["degisti"] is True
    assert out["degisen"]["heart_rate"] == {"eski": 78, "yeni": 132}
    assert out["degisen"]["complaints"] == {"eski": ["ekstremite_yaralanma"], "yeni": ["nefes_darligi"]}
    assert "alan" not in out["degisen"] and out["hasta"]["alan"] == "sari"  # alan düzeltmeyle değişmez
    assert out["yeni_skor"]["p_kritik"] > out["eski_skor"]["p_kritik"]
    assert out["hasta"]["skor"]["p_kritik"] == out["yeni_skor"]["p_kritik"]
    assert out["hasta"]["ad"] == "Deneme H." and out["hasta"]["heart_rate"] == 132

    # Önizleme (pid ile) kaydedilen skorla aynıdır.
    prev = client.post(f"/api/score?pid={pid}", json=fix).json()
    assert prev["p_kritik"] == out["yeni_skor"]["p_kritik"]

    # Bekleme süresi sıfırlanmaz; kuyrukta düzeltme geçmişi görünür.
    row = next(r for r in client.get("/api/queue?alan=sari").json()["hastalar"] if r["id"] == pid)
    assert len(row["duzeltmeler"]) == 1 and row["duzeltmeler"][0]["degisen"]["spo2"] == {"eski": 99, "yeni": 86}

    # Denetim kaydında eski ve yeni değerler durur.
    log = [a for a in client.get("/api/audit").json() if a["olay"] == "kayit_duzeltildi" and a["hasta"] == pid]
    assert len(log) == 1 and log[0]["degisen"]["sbp"] == {"eski": 122, "yeni": 88}
    assert log[0]["eski_skor"]["duzey"] and log[0]["yeni_skor"]["duzey"]

    assert client.put("/api/patients/YOK-1", json=fix).status_code == 404
    assert client.put(f"/api/patients/{pid}", json={**fix, "age": 500}).status_code == 422


def test_edit_reopens_dismissed_alert_and_initial_patients_roundtrip(client):
    rows = client.get("/api/queue?alan=sari").json()["hastalar"]
    # Başlangıç hastaları: kayıt okunup aynen geri yazılınca değişiklik çıkmamalı.
    for r in rows[:15]:
        kayit = client.get(f"/api/patients/{r['id']}").json()["kayit"]
        assert client.put(f"/api/patients/{r['id']}", json=kayit).json()["degisti"] is False
    pid = rows[0]["id"]
    assert client.post(f"/api/patients/{pid}/action", json={"eylem": "gec", "gerekce": "Ölçüm hatalı, tekrarlanacak"}).json()["ok"]
    kayit = client.get(f"/api/patients/{pid}").json()["kayit"]
    out = client.put(f"/api/patients/{pid}", json={**kayit, "heart_rate": (kayit["heart_rate"] or 80) + 25}).json()
    assert out["degisti"] is True and out["hasta"]["geri_bildirim"] is None
    log = [a for a in client.get("/api/audit").json() if a["olay"] == "kayit_duzeltildi"]
    assert log[0]["uyari_yeniden_acildi"] is True
