"""Model kartındaki sayıların kendi içinde tutarlı olup olmadığını denetler.

Bu betik, ham veriye ya da model dosyasına İHTİYAÇ DUYMAZ. Yalnızca
docs/model_card_triage_v1.json içindeki toplu sayıları okur ve onları birbirine
karşı sınar. Amaç: belgelerde yazan sayıların eğitim kodundan ayrı, ikinci bir
yoldan yeniden hesaplanması.

    python scripts/tutarlilik_kontrolu.py

Ne yapar:
  1. Eğitim + kalibrasyon + test başvuru sayıları toplamı tutuyor mu?
  2. Her satırda olay / başvuru = yazılan oran mı?
  3. Her alt grup kırılımında (cinsiyet, yaş, ...) başvuru ve olay toplamı
     tüm test setine eşit mi?
  4. Öncelik düzeylerinin (P1-P4) toplamı ESI 3 hastalarına eşit mi?
  5. Kalibrasyon eğrisindeki dilimlerden olay sayısı ve beklenen/gözlenen
     oranı yeniden hesaplanınca model kartındaki değer çıkıyor mu?
  6. Bootstrap güven aralığı, kapalı formüllü Hanley-McNeil (1982) aralığıyla
     uyumlu mu? (İki ayrı yöntem, aynı sonuca yakın olmalı.)
  7. Yayımlanmış çalışmadaki (Xie ve ark. 2022) sayılarla yan yana tablo.
     Bu bir geçti/kaldı sınaması değildir; tanımlar farklıdır, yalnız bilgi.

Ne YAPMAZ: ham veriden bağımsız bir yeniden hesaplama değildir. Model kartına
yanlış bir sayı tutarlı biçimde yazılmışsa bu betik onu yakalayamaz.

Bir sınama başarısızsa çıkış kodu 1 olur.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
KART = KOK / "docs" / "model_card_triage_v1.json"

# Yayımlanmış karşılaştırma sayıları. Kaynak (tam metni okundu):
# Xie F ve ark. Sci Data 2022;9:658. https://doi.org/10.1038/s41597-022-01782-9
XIE_2022 = {
    "kritik_oran": 0.0593,
    "yatis_oran": 0.4734,
    "kritik_auroc_gb": 0.880,
    "kritik_auroc_lr": 0.864,
    "kritik_auroc_esi": 0.804,
    "yatis_auroc_gb": 0.819,
    "yatis_auroc_lr": 0.806,
    "yatis_auroc_esi": 0.711,
}


NOTLAR: list[str] = []  # geçti/kaldı olmayan, okura bilgi veren satırlar


def hanley_mcneil(auc: float, n_olay: int, n_olaysiz: int) -> tuple[float, float]:
    """AUROC için yaklaşık %95 güven aralığı (Hanley ve McNeil, 1982)."""
    q1 = auc / (2 - auc)
    q2 = 2 * auc * auc / (1 + auc)
    varyans = (auc * (1 - auc) + (n_olay - 1) * (q1 - auc * auc)
               + (n_olaysiz - 1) * (q2 - auc * auc)) / (n_olay * n_olaysiz)
    ss = math.sqrt(varyans)
    return auc - 1.96 * ss, auc + 1.96 * ss


def kontroller(kart: dict) -> list[tuple[bool, str]]:
    """(geçti mi, açıklama) listesi döndürür."""
    sonuc: list[tuple[bool, str]] = []
    notlar = NOTLAR
    notlar.clear()

    def ekle(kosul: bool, metin: str) -> None:
        sonuc.append((bool(kosul), metin))

    toplam = kart["n_egitim"] + kart["n_kalibrasyon"] + kart["n_test"]
    ekle(toplam == 413_222,
         f"Eğitim + kalibrasyon + test = {toplam:,} (belgelerde 413.222)".replace(",", "."))
    pay_test = kart["n_test"] / toplam
    ekle(abs(pay_test - 0.25) < 0.01, f"Test payı %{100 * pay_test:.1f} (plan: %25)")

    for ad, model in kart["modeller"].items():
        test = model["test"]
        ekle(test["n"] == kart["n_test"], f"[{ad}] test satırındaki başvuru sayısı = n_test")
        ekle(abs(test["olay"] / test["n"] - test["oran"]) < 0.0005,
             f"[{ad}] olay/başvuru = {test['olay'] / test['n']:.4f}, yazılan oran {test['oran']}")

        # 3. Alt grup toplamları
        for kirilim, gruplar in model["alt_gruplar"].items():
            # 10'dan küçük hücreler gizlilik için "<10" diye yazılır; toplamda
            # hücre başına en çok 9 başvuruluk pay bırakılır.
            acik = {a: g for a, g in gruplar.items() if isinstance(g["n"], int)}
            pay = 9 * (len(gruplar) - len(acik))
            n_top = sum(g["n"] for g in acik.values())
            olay_top = sum(g["olay"] for g in acik.values())
            ekle(0 <= test["n"] - n_top <= pay and 0 <= test["olay"] - olay_top <= pay,
                 f"[{ad}] '{kirilim}' kırılımı: başvuru {n_top}, olay {olay_top} "
                 f"(beklenen {test['n']} ve {test['olay']}"
                 + (f"; {len(gruplar) - len(acik)} gizlenmiş küçük hücre" if pay else "") + ")")
            for g_ad, g in acik.items():
                if g["n"] and abs(g["olay"] / g["n"] - g["oran"]) >= 0.0005:
                    ekle(False, f"[{ad}] {kirilim}/{g_ad}: oran tutmuyor")

        # 5. Kalibrasyon eğrisinden yeniden hesap
        egri = model["kalibrasyon_egrisi"]
        n_egri = sum(d["n"] for d in egri)
        gozlenen = sum(d["n"] * d["gozlenen"] for d in egri)
        beklenen = sum(d["n"] * d["tahmin"] for d in egri)
        ekle(n_egri == test["n"], f"[{ad}] kalibrasyon dilimleri toplamı = {n_egri}")
        ekle(abs(gozlenen - test["olay"]) / test["olay"] < 0.01,
             f"[{ad}] dilimlerden olay sayısı {gozlenen:.0f}, model kartı {test['olay']}")
        ekle(abs(beklenen / gozlenen - test["beklenen_gozlenen"]) < 0.02,
             f"[{ad}] dilimlerden beklenen/gözlenen {beklenen / gozlenen:.3f}, "
             f"model kartı {test['beklenen_gozlenen']}")

        # 6. İki ayrı yöntemle güven aralığı
        alt, ust = hanley_mcneil(test["auroc"], test["olay"], test["n"] - test["olay"])
        b_alt, b_ust = test["auroc_ci95"]
        ekle(abs(alt - b_alt) < 0.003 and abs(ust - b_ust) < 0.003,
             f"[{ad}] AUROC {test['auroc']}: bootstrap [{b_alt}, {b_ust}], "
             f"Hanley-McNeil [{alt:.4f}, {ust:.4f}]")
        ekle(b_alt < test["auroc"] < b_ust, f"[{ad}] AUROC kendi güven aralığının içinde")

        # Karşılaştırma tablosu ile ana sonuç aynı sayı mı?
        ana = model["karsilastirma_auroc"]["LightGBM_ESIsiz (ANA)"]
        ekle(ana == test["auroc"], f"[{ad}] karşılaştırma tablosundaki ana model AUROC = test AUROC")
        # Model - ESI farkı yalnız ESI kaydı olan başvurularda hesaplanır
        # (triage/train.py, has_esi). Bu yüzden "tüm test AUROC - yalnız ESI"
        # çıkarmasıyla aynı sayı olmak zorunda değildir; ikisi de raporlanır.
        esi = model["karsilastirma_auroc"]["yalniz_ESI"]
        eslesmis = model["model_vs_ESI_eslestirilmis_bootstrap"]
        notlar.append(
            f"[{ad}] Yalnız ESI {esi} ve fark {eslesmis['fark']} {eslesmis['ga95']}, ESI kaydı olan "
            f"başvurularda hesaplandı. Aynı başvurularda modelin AUROC değeri yaklaşık "
            f"{esi + eslesmis['fark']:.3f}; tüm test setinde {ana}. "
            f"Düz çıkarma ({ana} - {esi} = {ana - esi:.3f}) farkı olduğundan büyük gösterir.")
        ekle(eslesmis["ga95"][0] > 0, f"[{ad}] model - ESI farkının %95 aralığı sıfırın üstünde")

    # 4. Öncelik düzeyleri
    duzeyler = kart["urun"]["oncelik_duzeyleri_ESI3_test"]
    esi3 = kart["modeller"]["kritik"]["ESI3_test"]
    n_duzey = sum(d["n"] for d in duzeyler.values())
    kritik_duzey = sum(d["n"] * d["kritik_oran"] for d in duzeyler.values())
    ekle(n_duzey == esi3["n"], f"P1-P4 hasta toplamı {n_duzey} = ESI 3 test hastası {esi3['n']}")
    ekle(abs(kritik_duzey - esi3["olay"]) < 15,
         f"P1-P4 içindeki kritik olay toplamı {kritik_duzey:.0f}, ESI 3 kritik olay {esi3['olay']}")
    for d_ad, d in duzeyler.items():
        ekle(abs(d["n"] / esi3["n"] - d["ESI3_icindeki_pay"]) < 0.001,
             f"{d_ad}: pay {d['n'] / esi3['n']:.3f}, yazılan {d['ESI3_icindeki_pay']}")
    uyari = kart["urun"]["gizli_risk_uyarisi_test"]
    p1 = duzeyler["P1 (gizli yüksek risk)"]
    yakalanan = p1["n"] * p1["kritik_oran"] / esi3["olay"]
    ekle(abs(yakalanan - uyari["ESI3_kritiklerin_yakalanma_orani"]) < 0.01,
         f"P1'in yakaladığı ESI 3 kritik payı {yakalanan:.3f}, "
         f"yazılan {uyari['ESI3_kritiklerin_yakalanma_orani']}")
    return sonuc


def ozet_sayilar(kart: dict) -> dict[str, float]:
    """Belgelerde anılan, model kartından türetilen sayılar."""
    duzeyler = kart["urun"]["oncelik_duzeyleri_ESI3_test"]
    olay = {ad: d["n"] * d["kritik_oran"] for ad, d in duzeyler.items()}
    toplam = sum(olay.values())
    adlar = list(duzeyler)
    return {
        "P1+P2'nin ESI 3 kritik olaylarındaki payı": (olay[adlar[0]] + olay[adlar[1]]) / toplam,
        "P4'e düşen ESI 3 kritik olay payı": olay[adlar[3]] / toplam,
        "P1+P2'nin ESI 3 hastaları içindeki payı":
            duzeyler[adlar[0]]["ESI3_icindeki_pay"] + duzeyler[adlar[1]]["ESI3_icindeki_pay"],
    }


def main() -> int:
    kart = json.loads(KART.read_text(encoding="utf-8"))
    sonuc = kontroller(kart)
    for gecti, metin in sonuc:
        print(("GEÇTİ  " if gecti else "KALDI  ") + metin)
    kalan = sum(1 for g, _ in sonuc if not g)
    for metin in NOTLAR:
        print("BİLGİ  " + metin)

    print("\nModel kartından türetilen sayılar (belgelerde anılır):")
    for ad, deger in ozet_sayilar(kart).items():
        print(f"  {ad}: %{100 * deger:.1f}")

    k = kart["modeller"]["kritik"]
    y = kart["modeller"]["yatis"]
    print("\nYayımlanmış çalışmayla yan yana (Xie ve ark. 2022; tanımlar farklı, sınama değil):")
    print(f"  {'':34}{'Bu çalışma':>12}{'Xie 2022':>12}")
    satirlar = [
        ("Kritik sonuç oranı", k["test"]["oran"], XIE_2022["kritik_oran"]),
        ("Yatış oranı", y["test"]["oran"], XIE_2022["yatis_oran"]),
        ("Kritik AUROC, gradient boosting", k["test"]["auroc"], XIE_2022["kritik_auroc_gb"]),
        ("Kritik AUROC, lojistik regresyon",
         k["karsilastirma_auroc"]["lojistik_regresyon_ESIsiz"], XIE_2022["kritik_auroc_lr"]),
        ("Kritik AUROC, yalnız ESI", k["karsilastirma_auroc"]["yalniz_ESI"], XIE_2022["kritik_auroc_esi"]),
        ("Yatış AUROC, gradient boosting", y["test"]["auroc"], XIE_2022["yatis_auroc_gb"]),
        ("Yatış AUROC, lojistik regresyon",
         y["karsilastirma_auroc"]["lojistik_regresyon_ESIsiz"], XIE_2022["yatis_auroc_lr"]),
        ("Yatış AUROC, yalnız ESI", y["karsilastirma_auroc"]["yalniz_ESI"], XIE_2022["yatis_auroc_esi"]),
    ]
    for ad, biz, xie in satirlar:
        print(f"  {ad:34}{biz:>12.4f}{xie:>12.3f}")

    print(f"\n{len(sonuc) - kalan} sınama geçti, {kalan} sınama kaldı.")
    return 1 if kalan else 0


if __name__ == "__main__":
    sys.exit(main())
