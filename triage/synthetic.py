"""Demo için UYDURMA (sentetik) hasta üretici.

Hiçbir MIMIC satırı kullanılmaz: hastalar elle yazılmış klinik senaryolardan ve rastgele sayılardan üretilir.
İsimler kurgusaldır (ad + soyadı baş harfi), gerçek kişilerle ilgisi yoktur.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

FIRST_K = ["Ayşe", "Fatma", "Emine", "Hatice", "Zeynep", "Elif", "Meryem", "Şerife", "Sultan", "Hacer", "Derya",
           "Gül", "Selin", "Esra", "Merve", "Büşra", "Nurten", "Songül", "Leyla", "Aylin", "Sevgi", "Hülya"]
FIRST_E = ["Mehmet", "Mustafa", "Ahmet", "Ali", "Hüseyin", "Hasan", "İbrahim", "İsmail", "Osman", "Yusuf", "Murat",
           "Ömer", "Ramazan", "Halil", "Süleyman", "Emre", "Kemal", "Burak", "Serkan", "Cengiz", "Erkan", "Tuncay"]
SURNAME_INITIALS = list("ABCDEGHKMÖSTUYZ")


@dataclass
class Scenario:
    name: str
    weight: float
    complaints: list[str]
    age: tuple[int, int]
    vit: dict  # alan: (ortalama, std)
    arrival_amb: float = 0.2
    prior: tuple[float, float] = (0.6, 0.15)  # (ortalama önceki başvuru, yatış oranı)
    meds: dict = field(default_factory=dict)  # ilaç sınıfı olasılıkları
    unassess: float = 0.0


N = {"temp_c": (36.8, 0.3), "heart_rate": (82, 10), "resp_rate": (17, 2), "spo2": (98, 1.2), "sbp": (132, 15), "dbp": (78, 9), "pain": (4, 2.5)}


def v(**kw):
    d = dict(N)
    d.update(kw)
    return d


SCENARIOS = [
    Scenario("Stabil göğüs ağrısı", 9, ["gogus_agrisi"], (35, 80), v(pain=(5, 2)), 0.25, (1, .3), {"med_antihypertensive": .5, "med_antiplatelet": .4}),
    Scenario("Kardiyak özellikli göğüs ağrısı", 2, ["gogus_agrisi", "gogus_agrisi_kardiyak"], (55, 88), v(heart_rate=(92, 14), pain=(6, 2)), 0.5, (1.5, .4), {"med_antihypertensive": .7, "med_antiplatelet": .6, "med_diuretic": .3}),
    Scenario("Sepsis tablosu", 0.6, ["ates", "bilinc_degisikligi"], (65, 90), v(temp_c=(38.9, .5), heart_rate=(118, 12), resp_rate=(24, 3), sbp=(96, 12), dbp=(55, 8), spo2=(93, 2), pain=(2, 2)), 0.7, (2, .5), {"med_insulin": .3, "med_diuretic": .3}, unassess=.3),
    Scenario("Pnömoni", 2.2, ["ates", "oksuruk", "nefes_darligi"], (50, 92), v(temp_c=(38.4, .5), heart_rate=(102, 12), resp_rate=(22, 3), spo2=(92, 2.5), pain=(2, 2)), 0.45, (1.2, .35)),
    Scenario("KOAH alevlenmesi", 1.2, ["koah", "nefes_darligi"], (55, 88), v(resp_rate=(25, 3), spo2=(89, 3), heart_rate=(100, 10), pain=(1, 1.5)), 0.5, (2.5, .45), {"med_diuretic": .3, "med_antihypertensive": .5}),
    Scenario("Melena / GİS kanama", 1, ["melena", "halsizlik"], (50, 90), v(heart_rate=(108, 14), sbp=(104, 14), dbp=(62, 8), pain=(2, 2)), 0.4, (1.5, .4), {"med_anticoag": .4, "med_antiplatelet": .4}),
    Scenario("İnme belirtisi", 2, ["tek_tarafli_gucsuzluk", "konusma_bozuklugu"], (55, 92), v(sbp=(168, 22), dbp=(92, 12), pain=(0, 1)), 0.6, (1, .35), {"med_antihypertensive": .7, "med_anticoag": .3}),
    Scenario("Senkop (yaşlı)", 4, ["senkop"], (60, 92), v(heart_rate=(70, 16), sbp=(118, 20), pain=(1, 1.5)), 0.5, (1.2, .35), {"med_antihypertensive": .7, "med_diuretic": .4}),
    Scenario("Karın ağrısı", 12, ["karin_agrisi"], (20, 80), v(pain=(7, 2)), 0.15, (0.8, .2)),
    Scenario("Sağ alt kadran ağrısı", 3, ["sag_alt_kadran", "bulanti_kusma"], (18, 45), v(temp_c=(37.6, .5), pain=(7, 1.5)), 0.05, (0.3, .05)),
    Scenario("Böbrek taşı", 4, ["yan_agrisi", "bobrek_tasi"], (25, 65), v(pain=(9, 1), heart_rate=(90, 10), sbp=(145, 15)), 0.05, (0.5, .05)),
    Scenario("Bel ağrısı", 7, ["sirt_agrisi"], (25, 70), v(pain=(7, 2)), 0.05, (0.4, .05)),
    Scenario("Baş ağrısı", 6, ["bas_agrisi"], (20, 65), v(pain=(7, 2), sbp=(138, 18)), 0.05, (0.5, .05)),
    Scenario("Baş dönmesi", 5, ["bas_donmesi"], (30, 85), v(pain=(1, 1.5)), 0.15, (0.7, .15)),
    Scenario("Yaşlı düşme, kafa travması", 4, ["dusme", "kafa_travmasi"], (70, 92), v(pain=(4, 2)), 0.6, (1.2, .3), {"med_anticoag": .35, "med_antihypertensive": .6, "med_benzo": .2}),
    Scenario("Ekstremite yaralanması", 8, ["ekstremite_yaralanma"], (18, 60), v(pain=(6, 2)), 0.05, (0.2, .02)),
    Scenario("Hiperglisemi", 1.5, ["hiperglisemi", "halsizlik"], (25, 75), v(heart_rate=(104, 12), resp_rate=(22, 4), pain=(2, 2)), 0.3, (1.5, .3), {"med_insulin": .8}),
    Scenario("Alkol entoksikasyonu", 3, ["alkol"], (22, 65), v(heart_rate=(96, 12), pain=(0, 1)), 0.75, (3, .1), unassess=.4),
    Scenario("Psikiyatrik başvuru", 1.5, ["intihar", "depresyon"], (18, 55), v(pain=(0, 1)), 0.25, (1.5, .1)),
    Scenario("Atriyal fibrilasyon", 2, ["carpinti", "atriyal_fibrilasyon"], (55, 90), v(heart_rate=(138, 15), sbp=(124, 16), pain=(1, 1.5)), 0.35, (1, .3), {"med_anticoag": .6, "med_antihypertensive": .6}),
    Scenario("Anormal lab ile sevk", 1, ["anormal_lab", "transfer"], (45, 90), v(pain=(1, 1.5)), 0.4, (2, .5), {"med_diuretic": .4}),
    Scenario("Halsizlik, genel durum bozukluğu", 1, ["halsizlik", "genel_durum_bozuklugu"], (70, 92), v(heart_rate=(92, 14), sbp=(118, 20), pain=(1, 1.5)), 0.6, (1.8, .45), {"med_diuretic": .4, "med_antihypertensive": .6}),
    Scenario("Grip benzeri", 4, ["grip_ust_solunum", "ates"], (18, 60), v(temp_c=(38.1, .4), heart_rate=(96, 10), pain=(3, 2)), 0.03, (0.3, .02)),
]


def _clip(name, x):
    lo, hi = {"temp_c": (34, 41.5), "heart_rate": (35, 190), "resp_rate": (8, 40), "spo2": (75, 100),
              "sbp": (70, 230), "dbp": (35, 130), "pain": (0, 10)}[name]
    return max(lo, min(hi, x))


def make_patient(rng: random.Random, pid: int, wait_min: float | None = None, area: str = "sari") -> dict:
    sc = rng.choices(SCENARIOS, weights=[s.weight for s in SCENARIOS])[0]
    sex = rng.choice(["E", "K"])
    rec: dict = {
        "id": f"S-{pid:04d}",
        "ad": f"{rng.choice(FIRST_E if sex == 'E' else FIRST_K)} {rng.choice(SURNAME_INITIALS)}.",
        "senaryo": sc.name, "sex": sex, "age": int(round(rng.triangular(sc.age[0], sc.age[1], sc.age[0] + 0.4 * (sc.age[1] - sc.age[0])))), "complaints": list(sc.complaints),
        "arrival": "ambulans" if rng.random() < sc.arrival_amb * 0.6 else "ayakta", "alan": area,
        "bekleme_dk": wait_min if wait_min is not None else round(rng.triangular(0, 100, 25), 1),
    }
    for k, (m, s) in sc.vit.items():
        val = _clip(k, rng.gauss(m, s))
        rec[k] = round(val, 1) if k == "temp_c" else int(round(val))
    if rng.random() < sc.unassess:
        rec["pain"], rec["pain_unassessable"] = None, True
    if rng.random() < 0.06:  # bazen bir vital girilmemiş olur
        rec[rng.choice(["temp_c", "resp_rate"])] = None
    pv = max(0, int(rng.expovariate(1 / sc.prior[0]))) if sc.prior[0] > 0 else 0
    rec["prior_visits_365"] = pv
    rec["prior_visits_30"] = sum(rng.random() < 0.15 for _ in range(pv))
    rec["prior_admits_365"] = sum(rng.random() < sc.prior[1] * 1.6 for _ in range(pv))
    rec["prior_critical_365"] = 1 if rec["prior_admits_365"] and rng.random() < 0.08 else 0
    rec["days_since_last_visit"] = round(rng.uniform(3, 360)) if pv else None
    if pv and rng.random() < 0.7:  # reçete geçmişi biliniyor
        for k in ["med_anticoag", "med_insulin", "med_opioid", "med_benzo", "med_antihypertensive", "med_diuretic", "med_antiplatelet"]:
            rec[k] = int(rng.random() < sc.meds.get(k, 0.05))
        rec["med_count"] = max(1, int(rng.gauss(3 + 2 * sum(rec[k] for k in rec if k.startswith("med_")), 2)))
    _add_dx(rng, rec)
    return rec


SCENARIO_DX = {
    "KOAH alevlenmesi": {"dx_koah_astim": .9}, "Psikiyatrik başvuru": {"dx_psikoz_duygudurum": .6},
    "Alkol entoksikasyonu": {"dx_alkol_madde": .85}, "Sepsis tablosu": {"dx_kanser": .25, "dx_kronik_bobrek": .3, "dx_sepsis": .2},
    "Melena / GİS kanama": {"dx_karaciger": .3, "dx_anemi": .4}, "Atriyal fibrilasyon": {"dx_aritmi": .8},
    "Kardiyak özellikli göğüs ağrısı": {"dx_koroner": .6}, "İnme belirtisi": {"dx_serebrovaskuler": .3},
    "Anormal lab ile sevk": {"dx_kronik_bobrek": .4, "dx_anemi": .4, "dx_kanser": .2},
    "Halsizlik, genel durum bozukluğu": {"dx_demans": .25, "dx_kalp_yetmezligi": .3, "dx_kronik_bobrek": .3},
}
MED_DX = {"med_antihypertensive": ("dx_hipertansiyon", .85), "med_insulin": ("dx_diyabet", .95),
          "med_anticoag": ("dx_aritmi", .6), "med_diuretic": ("dx_kalp_yetmezligi", .45), "med_antiplatelet": ("dx_koroner", .5)}


def _add_dx(rng: random.Random, rec: dict) -> None:
    """Önceki tanılar (HBYS): yalnızca daha önce başvurusu olan hastalarda bilinir."""
    if not rec.get("prior_visits_365") and rng.random() < 0.7:
        return
    probs = dict(SCENARIO_DX.get(rec["senaryo"], {}))
    for med, (dx, p) in MED_DX.items():
        if rec.get(med):
            probs[dx] = max(probs.get(dx, 0), p)
    if rec["age"] >= 75:
        probs["dx_demans"] = max(probs.get("dx_demans", 0), .1)
    for dx in ["dx_hipertansiyon", "dx_diyabet", "dx_anemi"]:
        probs.setdefault(dx, .12 if rec["age"] > 50 else .03)
    for dx, p in probs.items():
        if rng.random() < p:
            rec[dx] = 1


def make_queue(n: int = 50, seed: int = 7, area: str = "sari") -> list[dict]:
    rng = random.Random(seed)
    return [make_patient(rng, i + 1, area=area) for i in range(n)]


# İnce gizli risk örnekleri (uydurma): tek tek bakıldığında hiçbir vitali alarm vermeyen, ama model skorunun
# yüksek çıktığı hastalar. Demoda "gizli risk" uyarısının neye yaradığını göstermek için kullanılır.
INCE_RISK_ORNEKLERI = [
    dict(senaryo="İnce gizli risk: genel durum bozukluğu", sex="K", age=82, arrival="ambulans", complaints=["halsizlik", "genel_durum_bozuklugu"],
         temp_c=37.4, heart_rate=104, resp_rate=22, spo2=94, sbp=104, dbp=58, pain=2, prior_visits_365=3, prior_visits_30=1, prior_admits_365=2,
         prior_critical_365=0, days_since_last_visit=24, med_count=7, med_diuretic=1, med_anticoag=1, dx_kalp_yetmezligi=1, dx_kronik_bobrek=1),
    dict(senaryo="İnce gizli risk: melena", sex="E", age=74, arrival="ayakta", complaints=["melena", "halsizlik"],
         temp_c=36.7, heart_rate=108, resp_rate=18, spo2=97, sbp=102, dbp=60, pain=2, prior_visits_365=1, prior_visits_30=0, prior_admits_365=0,
         prior_critical_365=0, days_since_last_visit=140, med_count=4, med_anticoag=1, dx_aritmi=1),
    dict(senaryo="İnce gizli risk: ateş ve nefes darlığı", sex="K", age=68, arrival="ayakta", complaints=["ates", "oksuruk", "nefes_darligi"],
         temp_c=38.7, heart_rate=112, resp_rate=23, spo2=93, sbp=124, dbp=72, pain=3, prior_visits_365=2, prior_visits_30=0, prior_admits_365=1,
         prior_critical_365=0, days_since_last_visit=75, med_count=5, med_insulin=0, dx_diyabet=1, dx_koah_astim=1),
    dict(senaryo="İnce gizli risk: hiperglisemi", sex="K", age=79, arrival="ayakta", complaints=["hiperglisemi", "halsizlik", "bulanti_kusma"],
         temp_c=36.9, heart_rate=110, resp_rate=24, spo2=96, sbp=106, dbp=60, pain=2, prior_visits_365=2, prior_visits_30=0, prior_admits_365=1,
         prior_critical_365=0, days_since_last_visit=60, med_count=6, med_insulin=1, dx_diyabet=1, dx_kronik_bobrek=1),
    dict(senaryo="İnce gizli risk: nefes darlığı ve ödem", sex="K", age=77, arrival="ayakta", complaints=["nefes_darligi", "bacak_sisligi"],
         temp_c=36.6, heart_rate=98, resp_rate=22, spo2=93, sbp=142, dbp=84, pain=1, prior_visits_365=3, prior_visits_30=1, prior_admits_365=2,
         prior_critical_365=0, days_since_last_visit=30, med_count=6, med_diuretic=1, med_antihypertensive=1, dx_kalp_yetmezligi=1),
    dict(senaryo="İnce gizli risk: karın ağrısı", sex="E", age=66, arrival="ayakta", complaints=["karin_agrisi", "bulanti_kusma"],
         temp_c=37.9, heart_rate=106, resp_rate=20, spo2=97, sbp=110, dbp=64, pain=8, prior_visits_365=0, prior_visits_30=0, prior_admits_365=0,
         prior_critical_365=0, days_since_last_visit=None, med_count=None),
]


def make_subtle(rng: random.Random, pid: int, area: str = "sari") -> dict:
    """İnce gizli risk örneklerinden birini, yaşı ve adı biraz değiştirerek üretir (vitaller aynen kalır)."""
    t = dict(rng.choice(INCE_RISK_ORNEKLERI))
    t["complaints"] = list(t["complaints"])
    t["age"] += rng.randint(-2, 2)
    sex = t["sex"]
    return {"id": f"S-{pid:04d}", "ad": f"{rng.choice(FIRST_E if sex == 'E' else FIRST_K)} {rng.choice(SURNAME_INITIALS)}.",
            "alan": area, "bekleme_dk": 0, **t}
