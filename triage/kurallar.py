"""Kırmızı alan ölçütleri (kural katmanı).

Hastanın ALANINI (kırmızı / sarı / yeşil) model seçmez; triaj hemşiresi ve bu dosyadaki ölçütler belirler.
Model yalnızca alan içindeki sırayı önerir ve gözden kaçabilecek yüksek riski işaretler.

Bir ölçüt karşılanırsa hasta, kayıt anında doğrudan kırmızı alana alınır ve nedeni kayda yazılır.
Ölçütler klinik bir karardır: buraya yalnızca kaynağı gösterilen ve proje sahibinin onayladığı ölçütler girer.
Liste boşken kural katmanı hiçbir hastanın alanını değiştirmez.

Her ölçüt bir sözlüktür:
    alan      : hasta kaydındaki alan adı (ör. "spo2") ya da türetilmiş alan ("sok_indeksi" = nabız / sistolik KB)
    islem     : "<", "<=", ">", ">=", "==" ya da "icerir" (şikâyet listesi, verilen kimliklerden birini içeriyor mu)
    deger     : eşik (sayı), "==" için değer, "icerir" için şikâyet kimlikleri listesi
    gerekce   : ekranda gösterilecek kısa Türkçe neden (ör. "SpO₂ %90'ın altında")
    kaynak    : ölçütün dayandığı kaynak (ekranda gösterilecek kısa ad)
    grup      : (isteğe bağlı) kaynağın gücü; ör. "A" = yönetmelikte aynen yazıyor, "B" = uluslararası eşik, "C" = yorum
    no        : (isteğe bağlı) ölçüt numarası (ör. "K01")
    kosul     : (isteğe bağlı) aynı biçimde ek ölçütler listesi; hepsi birlikte sağlanmalıdır

Aynı sayısal alanda aynı yönde birden çok ölçüt karşılanırsa (ör. SpO₂ < 90 ve SpO₂ < 92) yalnızca listede önce
gelen gösterilir. Ölçütler yalnızca yetişkinler içindir (EN_AZ_YAS); çocuk hastada alanı hemşire seçer.

ALAN_TABANI: "bu hasta şu alandan daha düşüğe alınamaz" kuralları (ör. belirli bir geliş şekli yeşil alana alınamaz).
Aynı biçimde alan/islem/deger/gerekce/kaynak taşır; karşılanırsa yeşil alan seçimi sarıya çevrilir.
"""
from __future__ import annotations

# Onay: Ahmad, 12 Aralık 2026 (seçenek a: SpO₂ 92'nin altı). Kaynaklar ve veri kontrolü: docs/kirmizi_alan_olcutleri.md
_TEB = "Sağlık Bakanlığı acil servis tebliği (2022), Ek-4"
KIRMIZI_OLCUTLERI: list[dict] = [
    dict(no="K01", alan="spo2", islem="<", deger=90, gerekce="SpO₂ %90'ın altında", kaynak=_TEB, grup="A"),
    dict(no="K02", alan="spo2", islem="<", deger=92, gerekce="SpO₂ %92'nin altında (tehlike bölgesi)", kaynak="ESI El Kitabı v5 (karar noktası D); NEWS2", grup="B"),
    dict(no="K03", alan="resp_rate", islem="<", deger=10, gerekce="Solunum sayısı 10/dk'nın altında", kaynak=_TEB, grup="A"),
    dict(no="K04", alan="resp_rate", islem=">=", deger=25, gerekce="Solunum sayısı 25/dk ve üzeri", kaynak="NEWS2 (tek parametrede 3 puan)", grup="B"),
    dict(no="K05", alan="heart_rate", islem="<", deger=50, gerekce="Nabız 50/dk'nın altında", kaynak=_TEB, grup="A"),
    dict(no="K06", alan="heart_rate", islem=">", deger=150, gerekce="Nabız 150/dk'nın üzerinde", kaynak=_TEB, grup="A"),
    dict(no="K07", alan="heart_rate", islem=">=", deger=131, gerekce="Nabız 131/dk ve üzeri", kaynak="NEWS2 (tek parametrede 3 puan)", grup="B"),
    dict(no="K08", alan="sbp", islem="<=", deger=90, gerekce="Sistolik tansiyon 90 mmHg ve altında", kaynak="NEWS2 (tek parametrede 3 puan); Tebliğ Ek-4 'hipotansiyon'", grup="B"),
    dict(no="K09", alan="complaints", islem="icerir", deger=["kardiyak_arrest"], gerekce="Kardiyak arrest sonrası", kaynak=_TEB, grup="A"),
    dict(no="K10", alan="complaints", islem="icerir", deger=["yanitsiz"], gerekce="Yanıtsız hasta", kaynak=_TEB, grup="A"),
    dict(no="K11", alan="complaints", islem="icerir", deger=["solunum_sikintisi"], gerekce="Ciddi solunum sıkıntısı", kaynak=_TEB, grup="A"),
    dict(no="K12", alan="complaints", islem="icerir", deger=["gogus_agrisi_kardiyak", "stemi", "nstemi_troponin"], gerekce="Kardiyak özellikli göğüs ağrısı", kaynak=_TEB, grup="A"),
    dict(no="K13", alan="complaints", islem="icerir", deger=["inme", "tek_tarafli_gucsuzluk", "konusma_bozuklugu", "yuz_felci"], gerekce="Akut inme belirtisi", kaynak=_TEB, grup="A"),
    dict(no="K14", alan="complaints", islem="icerir", deger=["bilinc_degisikligi", "konfuzyon", "letarji"], gerekce="Yeni bilinç değişikliği", kaynak="ESI El Kitabı v5 (karar noktası B); NEWS2", grup="B"),
    dict(no="K15", alan="complaints", islem="icerir", deger=["zehirlenme"], gerekce="Zehirlenme / aşırı doz", kaynak=_TEB, grup="A"),
    dict(no="K16", alan="complaints", islem="icerir", deger=["delici_yaralanma"], gerekce="Bıçak / ateşli silah yaralanması", kaynak="Tebliğ Ek-4 (major travma), eşleme yorumdur", grup="C"),
    dict(no="K17", alan="trauma_team", islem="==", deger=True, gerekce="Travma ekibine alınan hasta", kaynak=_TEB, grup="A"),
    dict(no="K18", alan="complaints", islem="icerir", deger=["ajitasyon"], gerekce="Şiddet içeren ajite davranış", kaynak=_TEB, grup="A"),
    dict(no="K19", alan="complaints", islem="icerir", deger=["aort", "kafa_ici_kanama"], gerekce="Aort diseksiyonu / kafa içi kanama şüphesi", kaynak="Tebliğ Ek-4 tanımı; ESI v5 yüksek riskli durum (yorum)", grup="C"),
]
ALAN_TABANI: list[dict] = [
    dict(no="A01", alan="arrival", islem="==", deger="ambulans", gerekce="Ambulansla gelen hasta yeşil alana alınamaz",
         kaynak="Sağlık Bakanlığı acil servis tebliği (2022), madde 8/5", grup="A"),
]
EN_AZ_YAS = 18


def _deger(rec: dict, alan: str):
    if alan == "sok_indeksi":
        hr, sbp = rec.get("heart_rate"), rec.get("sbp")
        return (hr / sbp) if hr and sbp else None
    return rec.get(alan)


def _saglar(rec: dict, o: dict) -> bool:
    v, islem, d = _deger(rec, o["alan"]), o["islem"], o["deger"]
    if islem == "icerir":
        return bool(set(v or []) & set(d if isinstance(d, (list, tuple, set)) else [d]))
    if v is None or v == "":
        return False  # girilmemiş değer ölçütü karşılamaz; eksik veri ayrıca uyarılır
    if islem == "==":
        return v == d or (isinstance(d, bool) and bool(v) == d)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return False
    return {"<": v < d, "<=": v <= d, ">": v > d, ">=": v >= d}[islem]


def _kapsamda(rec: dict) -> bool:
    age = rec.get("age")
    return age is None or age >= EN_AZ_YAS


def eslesen_olcutler(rec: dict, olcutler: list[dict] | None = None) -> list[dict]:
    """Hastanın karşıladığı kırmızı alan ölçütleri: [{no, gerekce, kaynak, grup}] (hiçbiri yoksa boş liste)."""
    if not _kapsamda(rec):
        return []
    out: list[dict] = []
    seen_dir: set[tuple[str, str]] = set()
    seen_text: set[str] = set()
    for o in KIRMIZI_OLCUTLERI if olcutler is None else olcutler:
        if not (_saglar(rec, o) and all(_saglar(rec, k) for k in o.get("kosul", []))):
            continue
        yon = (o["alan"], "alt" if o["islem"] in ("<", "<=") else "ust" if o["islem"] in (">", ">=") else "")
        if yon[1] and yon in seen_dir:
            continue  # aynı alanda aynı yönde daha önce gelen (daha sıkı) ölçüt zaten gösteriliyor
        if o["gerekce"] in seen_text:
            continue
        seen_dir.add(yon)
        seen_text.add(o["gerekce"])
        out.append({"no": o.get("no", ""), "gerekce": o["gerekce"], "kaynak": o.get("kaynak", ""), "grup": o.get("grup", "")})
    out.sort(key=lambda x: x["grup"] or "Z")  # en güçlü kaynak (A) üstte; sıralama kararlıdır
    return out


def kirmizi_nedenleri(rec: dict, olcutler: list[dict] | None = None) -> list[str]:
    """Hastanın karşıladığı kırmızı alan ölçütlerinin gerekçeleri (hiçbiri karşılanmıyorsa boş liste)."""
    return [o["gerekce"] for o in eslesen_olcutler(rec, olcutler)]


def alan_tabani(rec: dict) -> dict | None:
    """Yeşil alana alınamayacak hasta için taban kuralı: {gerekce, kaynak} ya da None."""
    if not _kapsamda(rec):
        return None
    for o in ALAN_TABANI:
        if _saglar(rec, o):
            return {"gerekce": o["gerekce"], "kaynak": o.get("kaynak", "")}
    return None


def olcut_listesi() -> list[dict]:
    """Ekranda (model kartı) göstermek için: gerekçe, kaynak, grup."""
    return [{"no": o.get("no", ""), "gerekce": o["gerekce"], "kaynak": o.get("kaynak", ""), "grup": o.get("grup", "")}
            for o in KIRMIZI_OLCUTLERI + ALAN_TABANI]
