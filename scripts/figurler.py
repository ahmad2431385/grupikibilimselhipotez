"""Poster ve belgeler için iki figür: (A) orman grafiği, (B) kalibrasyon grafiği.

Yalnızca docs/model_card_triage_v1.json içindeki TOPLU sayıları kullanır;
hasta verisine ya da model dosyasına ihtiyaç duymaz. Herkes yeniden üretebilir:

    pip install matplotlib
    python scripts/figurler.py

Çıktılar: docs/figurler/figur_a_orman.(png|svg), figur_b_kalibrasyon.(png|svg),
figur_b_kalibrasyon_dikey.(png|svg) (poster için alt alta biçim)
ve figürlerde çizilen her sayının tablosu: docs/figurler/figur_verisi.md

Güven aralıkları hakkında (figürlerin altında da yazar):
- Dolu işaretler: model kartındaki bootstrap %95 güven aralığı (triage/train.py,
  boot_ci; başvuru düzeyinde yeniden örnekleme, hasta düzeyinde değil).
- İçi boş işaretler: model kartında aralık bulunmayan satırlar. Aralık, AUROC ile
  olay ve olay-dışı sayılarından Hanley ve McNeil (1982) yaklaşık standart hata
  formülüyle hesaplanmıştır; yaklaşık değerdir.
- Kalibrasyon noktalarının dikey çizgileri: gözlenen oran için Wilson %95 aralığı.
"""
from __future__ import annotations

import json
import math
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

KOK = Path(__file__).resolve().parents[1]
KART = KOK / "docs" / "model_card_triage_v1.json"
CIKTI = KOK / "docs" / "figurler"

# Renkler: tek seri (mavi) + nötr referanslar. Metin her zaman metin renginde.
MAVI = "#257de0"
METIN = "#191919"
IKINCIL = "#666666"
IZGARA = "#e4e4e4"
REFERANS = "#8a8a8a"
YUZEY = "#ffffff"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": IKINCIL,
    "axes.labelcolor": METIN,
    "axes.linewidth": 0.6,
    "xtick.color": IKINCIL,
    "ytick.color": IKINCIL,
    "text.color": METIN,
    "figure.facecolor": YUZEY,
    "axes.facecolor": YUZEY,
    "savefig.facecolor": YUZEY,
    "svg.hashsalt": "triaige",  # SVG kimlikleri her çalıştırmada aynı kalsın
    "svg.fonttype": "none",
})


def tr(x: float, basamak: int = 3) -> str:
    """Türkçe ondalık virgülüyle sayı. Yarım değerler yukarı yuvarlanır (0,7965 -> 0,797),
    böylece figür, belgelerdeki yuvarlamayla aynı sayıyı gösterir."""
    adim = Decimal(1).scaleb(-basamak)
    return str(Decimal(str(x)).quantize(adim, rounding=ROUND_HALF_UP)).replace(".", ",")


def binlik(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def hanley_mcneil(auc: float, n_olay: int, n_olaysiz: int) -> tuple[float, float]:
    """AUROC için yaklaşık %95 güven aralığı (Hanley ve McNeil, 1982)."""
    q1 = auc / (2 - auc)
    q2 = 2 * auc * auc / (1 + auc)
    varyans = (auc * (1 - auc) + (n_olay - 1) * (q1 - auc * auc)
               + (n_olaysiz - 1) * (q2 - auc * auc)) / (n_olay * n_olaysiz)
    ss = math.sqrt(varyans)
    return auc - 1.96 * ss, min(1.0, auc + 1.96 * ss)


def wilson(p: float, n: int) -> tuple[float, float]:
    """Bir oran için Wilson %95 güven aralığı."""
    z = 1.96
    payda = 1 + z * z / n
    merkez = (p + z * z / (2 * n)) / payda
    yari = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / payda
    return max(0.0, merkez - yari), min(1.0, merkez + yari)


def orman_satirlari(kart: dict) -> list[dict]:
    k = kart["modeller"]["kritik"]
    satirlar: list[dict] = []

    def ekle(grup, ad, auc, n, olay, ga=None):
        if ga is None:
            alt, ust = hanley_mcneil(auc, olay, n - olay)
            yontem = "Hanley-McNeil (yaklaşık)"
        else:
            alt, ust = ga
            yontem = "bootstrap"
        satirlar.append(dict(grup=grup, ad=ad, auroc=auc, alt=alt, ust=ust,
                             n=n, olay=olay, yontem=yontem))

    t = k["test"]
    ekle("Genel", "Tüm test seti", t["auroc"], t["n"], t["olay"], t["auroc_ci95"])
    z = k["zaman_bazli_dogrulama"]["test"]
    ekle("Genel", "Zamana göre ayrım (≤2016 eğitim, ≥2018 test)", z["auroc"], z["n"], z["olay"])
    e3 = k["ESI3_test"]
    ekle("Genel", "Yalnız ESI 3 (sarı alan dengi grup)", e3["auroc"], e3["n"], e3["olay"],
         e3["auroc_ci95"])

    adlar = {
        "cinsiyet": ("Cinsiyet", {"K": "Kadın", "E": "Erkek"}),
        "yas": ("Yaş", {"18-44": "18-44", "45-64": "45-64", "65-79": "65-79", "80+": "80 ve üstü"}),
        "gelis": ("Geliş şekli", {"ayakta": "Ayakta", "ambulans": "Ambulans", "diger": "Diğer"}),
        "irk": ("Köken (veri setindeki kayıt)", {"Beyaz": "Beyaz", "Siyah": "Siyah",
                "Hispanik": "Hispanik", "Asyalı": "Asyalı",
                "Diğer/bilinmiyor": "Diğer ya da bilinmiyor"}),
        "onceki_basvuru": ("Son bir yılda başvuru", {"yok": "Yok", "var": "Var"}),
        "ilac_gecmisi": ("İlaç geçmişi kaydı", {"yok": "Yok", "var": "Var"}),
    }
    for anahtar, (grup_adi, duzeyler) in adlar.items():
        for duzey, etiket in duzeyler.items():
            d = k["alt_gruplar"][anahtar].get(duzey)
            if not d or d.get("auroc") is None or not isinstance(d.get("n"), int):
                continue  # <10 hücreler model kartında gizlidir, çizilmez
            ekle(grup_adi, etiket, d["auroc"], d["n"], d["olay"])
    return satirlar


def figur_a(kart: dict) -> list[dict]:
    satirlar = orman_satirlari(kart)
    k = kart["modeller"]["kritik"]
    esi = k["karsilastirma_auroc"]["yalniz_ESI"]
    genel = k["test"]["auroc"]

    # Satır yerleşimi: grup başlığı + satırlar, gruplar arasında boşluk.
    y, konum, basliklar = 0.0, [], []
    onceki = None
    for s in satirlar:
        if s["grup"] != onceki:
            y += 0.6 if onceki is not None else 0.0
            basliklar.append((y, s["grup"]))
            y += 1.0
            onceki = s["grup"]
        konum.append(y)
        y += 1.0
    toplam = y

    fig = plt.figure(figsize=(8.8, 7.9), dpi=300)
    ax = fig.add_axes([0.375, 0.115, 0.285, 0.765])
    ax.set_ylim(toplam - 0.4, -0.9)
    ax.set_xlim(0.77, 0.97)

    ax.axvline(genel, color=MAVI, lw=0.9, ls=(0, (4, 3)), alpha=0.75, zorder=1)
    ax.axvline(esi, color=REFERANS, lw=0.9, ls=(0, (1, 2)), zorder=1)
    ax.text(esi, -0.55, f"Yalnız triaj\nseviyesi (ESI): {tr(esi)}", ha="center", va="bottom",
            fontsize=7.5, color=IKINCIL, linespacing=1.15)
    ax.text(genel, -0.55, f"Model,\ntüm test: {tr(genel)}", ha="center", va="bottom",
            fontsize=7.5, color=IKINCIL, linespacing=1.15)

    for s, yy in zip(satirlar, konum):
        dolu = s["yontem"] == "bootstrap"
        ax.plot([s["alt"], s["ust"]], [yy, yy], color=MAVI, lw=1.4, solid_capstyle="butt",
                zorder=2)
        ax.plot(s["auroc"], yy, marker="o", ms=5.6, mew=1.4, mec=MAVI,
                mfc=MAVI if dolu else YUZEY, zorder=3)

    ax.set_yticks([])
    for kenar in ("left", "right", "top"):
        ax.spines[kenar].set_visible(False)
    ax.xaxis.grid(True, color=IZGARA, lw=0.6)
    ax.set_axisbelow(True)
    ax.set_xticks([0.80, 0.85, 0.90, 0.95])
    ax.set_xticklabels([tr(v, 2) for v in (0.80, 0.85, 0.90, 0.95)])
    ax.tick_params(axis="x", length=3, width=0.6)
    ax.set_xlabel("AUROC (kritik olayı ayırt etme başarısı) ve %95 güven aralığı", fontsize=8.5)

    # Sol sütun: adlar; sağ sütunlar: sayı ve n.
    donusum = ax.get_yaxis_transform()
    for yy, grup in basliklar:
        ax.text(-1.30, yy, grup, transform=donusum, ha="left", va="center",
                fontsize=8.6, fontweight="bold", clip_on=False)
    for s, yy in zip(satirlar, konum):
        ax.text(-1.26, yy, s["ad"], transform=donusum, ha="left", va="center",
                fontsize=8.2, clip_on=False)
        ax.text(1.04, yy, f"{tr(s['auroc'])} ({tr(s['alt'])} ile {tr(s['ust'])})",
                transform=donusum, ha="left", va="center", fontsize=7.8, clip_on=False)
        ax.text(2.16, yy, f"{binlik(s['olay'])} / {binlik(s['n'])}", transform=donusum,
                ha="right", va="center", fontsize=7.8, color=IKINCIL, clip_on=False)
    ax.text(1.04, -0.75, "AUROC (%95 GA)", transform=donusum, ha="left", va="bottom",
            fontsize=7.8, fontweight="bold", clip_on=False)
    ax.text(2.16, -0.75, "Kritik olay / başvuru", transform=donusum, ha="right", va="bottom",
            fontsize=7.8, fontweight="bold", clip_on=False)

    fig.text(0.02, 0.975, "Figür A. Model kritik olayı bütün alt gruplarda ayırt ediyor; en zor grup sarı alan dengi ESI 3 (0,813)",
             ha="left", va="top", fontsize=10.5, fontweight="bold")
    fig.text(0.02, 0.945, "Kritik olay: 12 saat içinde yoğun bakım yatışı, acilde kritik ilaç gereksinimi ya da 24 saat içinde ölüm. Test seti 102.248 başvuru.\n"
             "Noktalı çizgi: triaj seviyesi (ESI) tek başına, ESI kaydı olan başvurularda. Aynı başvurularda model yaklaşık 0,89; fark +0,095 (0,090 ile 0,100).",
             ha="left", va="top", fontsize=7.9, color=IKINCIL, linespacing=1.4)
    fig.text(0.02, 0.018,
             "● Bootstrap güven aralığı (model kartı).   ○ Yaklaşık aralık: Hanley ve McNeil (1982) formülü, toplu sayılardan.\n"
             "Kaynak: docs/model_card_triage_v1.json. Yeniden üretim: python scripts/figurler.py",
             ha="left", va="bottom", fontsize=7.2, color=IKINCIL, linespacing=1.4)

    for uzanti in ("png", "svg"):
        fig.savefig(CIKTI / f"figur_a_orman.{uzanti}", metadata={"Date": None} if uzanti == "svg" else None)
    plt.close(fig)
    return satirlar


def kalibrasyon_paneli(ax, noktalar, baslik, ozet, logaritmik):
    xs = [p["tahmin"] for p in noktalar]
    ys = [p["gozlenen"] for p in noktalar]
    if logaritmik:
        ax.set_xscale("log")
        ax.set_yscale("log")
        sinir = (0.0008, 0.8)
        isaretler = [0.001, 0.01, 0.1, 0.5]
        etiketler = ["%0,1", "%1", "%10", "%50"]
    else:
        sinir = (0.0, 1.0)
        isaretler = [0, 0.25, 0.5, 0.75, 1.0]
        etiketler = ["%0", "%25", "%50", "%75", "%100"]
    ax.plot(sinir, sinir, color=REFERANS, lw=0.9, ls=(0, (4, 3)), zorder=1)
    for p in noktalar:
        alt, ust = wilson(p["gozlenen"], p["n"])
        ax.plot([p["tahmin"]] * 2, [max(alt, sinir[0]), ust], color=MAVI, lw=1.2, zorder=2)
    ax.plot(xs, ys, ls="none", marker="o", ms=5.6, mfc=MAVI, mec=YUZEY, mew=1.0, zorder=3)
    ax.set_xlim(*sinir)
    ax.set_ylim(*sinir)
    ax.set_xticks(isaretler)
    ax.set_xticklabels(etiketler)
    ax.set_yticks(isaretler)
    ax.set_yticklabels(etiketler)
    ax.minorticks_off()
    ax.grid(True, color=IZGARA, lw=0.6)
    ax.set_axisbelow(True)
    for kenar in ("right", "top"):
        ax.spines[kenar].set_visible(False)
    ax.tick_params(length=3, width=0.6)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Modelin tahmin ettiği olasılık", fontsize=8.2)
    ax.set_ylabel("Gözlenen oran", fontsize=8.2)
    ax.set_title(baslik, fontsize=9.2, fontweight="bold", loc="left", pad=8)
    ax.text(0.04, 0.96, ozet, transform=ax.transAxes, ha="left", va="top", fontsize=7.8,
            color=METIN, linespacing=1.45)
    ax.text(0.97, 0.90 if not logaritmik else 0.93, "kusursuz uyum", transform=ax.transAxes,
            ha="right", va="top", fontsize=7.4, color=IKINCIL, rotation=45,
            rotation_mode="anchor")


def figur_b(kart: dict, dikey: bool = False) -> None:
    """Kalibrasyon figürü. dikey=True: paneller alt alta (poster sütunu için dar biçim)."""
    if dikey:
        fig, eksenler = plt.subplots(2, 1, figsize=(4.3, 7.6), dpi=300)
        fig.subplots_adjust(left=0.17, right=0.96, top=0.84, bottom=0.085, hspace=0.42)
        baslik = "Figür B. Modelin söylediği olasılık,\ngerçekte gözlenen oranla örtüşüyor"
        alt_baslik = ("Her nokta, tahmine göre sıralanmış test setinin bir dilimidir\n"
                      "(yaklaşık 5 bin ile 15 bin başvuru). Dikey çizgi: gözlenen\n"
                      "oranın Wilson %95 güven aralığı.")
        kaynak = "Kaynak: docs/model_card_triage_v1.json (test seti, n = 102.248)"
        y_baslik, y_alt, y_kaynak, ad = 0.988, 0.934, 0.012, "figur_b_kalibrasyon_dikey"
    else:
        fig, eksenler = plt.subplots(1, 2, figsize=(7.4, 4.45), dpi=300)
        fig.subplots_adjust(left=0.085, right=0.985, top=0.775, bottom=0.175, wspace=0.30)
        baslik = "Figür B. Modelin söylediği olasılık, gerçekte gözlenen oranla örtüşüyor"
        alt_baslik = ("Her nokta, tahmine göre sıralanmış test setinin bir dilimidir (yaklaşık 5 bin ile 15 bin başvuru).\n"
                      "Dikey çizgi: gözlenen oranın Wilson %95 güven aralığı.")
        kaynak = ("Kaynak: docs/model_card_triage_v1.json (test seti, n = 102.248). "
                  "Yeniden üretim: python scripts/figurler.py")
        y_baslik, y_alt, y_kaynak, ad = 0.975, 0.925, 0.025, "figur_b_kalibrasyon"
    for ax, anahtar, panel_adi, logaritmik in (
        (eksenler[0], "kritik", "Kritik olay (logaritmik eksen)" if dikey else "Kritik olay (seyrek sonuç, logaritmik eksen)", True),
        (eksenler[1], "yatis", "Hastaneye yatış", False),
    ):
        m = kart["modeller"][anahtar]
        t = m["test"]
        ozet = (f"Kalibrasyon eğimi {tr(t['kalibrasyon_egim'])}\n"
                f"Beklenen / gözlenen {tr(t['beklenen_gozlenen'])}\n"
                f"Olay oranı %{tr(100 * t['oran'], 1)}")
        kalibrasyon_paneli(ax, m["kalibrasyon_egrisi"], panel_adi, ozet, logaritmik)
    fig.text(0.02, y_baslik, baslik, ha="left", va="top", fontsize=10.5, fontweight="bold", linespacing=1.3)
    fig.text(0.02, y_alt, alt_baslik, ha="left", va="top", fontsize=7.9, color=IKINCIL, linespacing=1.4)
    fig.text(0.02, y_kaynak, kaynak, ha="left", va="bottom", fontsize=7.2, color=IKINCIL)
    for uzanti in ("png", "svg"):
        fig.savefig(CIKTI / f"{ad}.{uzanti}", metadata={"Date": None} if uzanti == "svg" else None)
    plt.close(fig)


def tablo_yaz(kart: dict, satirlar: list[dict]) -> None:
    """Figürlerde çizilen her sayıyı okunur bir tabloya yazar (Markdown).

    Depo, hasta verisi yanlışlıkla girmesin diye bütün .csv dosyalarını dışarıda
    bırakır; bu yüzden tablo .md olarak yazılır.
    """
    baslik = ["Figür", "Grup", "Satır", "Değer", "Alt %95", "Üst %95", "Başvuru", "Olay",
              "Aralık yöntemi"]
    tablo: list[list] = []
    for s in satirlar:
        tablo.append(["A", s["grup"], s["ad"], f"{s['auroc']:.4f}", f"{s['alt']:.4f}",
                      f"{s['ust']:.4f}", s["n"], s["olay"], s["yontem"]])
    esi = kart["modeller"]["kritik"]["karsilastirma_auroc"]["yalniz_ESI"]
    tablo.append(["A", "Referans", "Yalnız triaj seviyesi (ESI), ESI kaydı olan başvurular",
                  f"{esi:.4f}", "", "", "", "", "model kartında aralık yok"])
    for anahtar, ad in (("kritik", "Kritik olay"), ("yatis", "Hastaneye yatış")):
        for i, p in enumerate(kart["modeller"][anahtar]["kalibrasyon_egrisi"], 1):
            alt, ust = wilson(p["gozlenen"], p["n"])
            tablo.append(["B", ad, f"{i}. grup (ortalama tahmin {p['tahmin']:.4f})",
                          f"{p['gozlenen']:.4f}", f"{alt:.4f}", f"{ust:.4f}", p["n"],
                          round(p["gozlenen"] * p["n"]), "Wilson"])
    satir_metni = ["# Figürlerde çizilen sayılar", "",
                   "Bu dosyayı `python scripts/figurler.py` üretir; elle düzenlenmez. "
                   "Kaynak: `docs/model_card_triage_v1.json`.", "",
                   "| " + " | ".join(baslik) + " |", "|" + "---|" * len(baslik)]
    satir_metni += ["| " + " | ".join(str(h) for h in satir) + " |" for satir in tablo]
    (CIKTI / "figur_verisi.md").write_text("\n".join(satir_metni) + "\n", encoding="utf-8")


def main() -> None:
    CIKTI.mkdir(parents=True, exist_ok=True)
    kart = json.loads(KART.read_text(encoding="utf-8"))
    satirlar = figur_a(kart)
    figur_b(kart)
    figur_b(kart, dikey=True)
    tablo_yaz(kart, satirlar)
    print(f"Yazıldı: {CIKTI}")


if __name__ == "__main__":
    main()
