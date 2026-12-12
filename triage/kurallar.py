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
    kaynak    : ölçütün dayandığı kaynak (kısa ad)
    kosul     : (isteğe bağlı) aynı biçimde ek ölçütler listesi; hepsi birlikte sağlanmalıdır
"""
from __future__ import annotations

KIRMIZI_OLCUTLERI: list[dict] = []


def _deger(rec: dict, alan: str):
    if alan == "sok_indeksi":
        hr, sbp = rec.get("heart_rate"), rec.get("sbp")
        return (hr / sbp) if hr and sbp else None
    return rec.get(alan)


def _saglar(rec: dict, o: dict) -> bool:
    v, islem, d = _deger(rec, o["alan"]), o["islem"], o["deger"]
    if islem == "icerir":
        return bool(set(v or []) & set(d))
    if v is None or v == "":
        return False  # girilmemiş değer ölçütü karşılamaz; eksik veri ayrıca uyarılır
    if islem == "==":
        return v == d or (isinstance(d, bool) and bool(v) == d)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return False
    return {"<": v < d, "<=": v <= d, ">": v > d, ">=": v >= d}[islem]


def kirmizi_nedenleri(rec: dict, olcutler: list[dict] | None = None) -> list[str]:
    """Hastanın karşıladığı kırmızı alan ölçütlerinin gerekçeleri (hiçbiri karşılanmıyorsa boş liste)."""
    out: list[str] = []
    for o in KIRMIZI_OLCUTLERI if olcutler is None else olcutler:
        if _saglar(rec, o) and all(_saglar(rec, k) for k in o.get("kosul", [])):
            if o["gerekce"] not in out:
                out.append(o["gerekce"])
    return out


def olcut_listesi() -> list[dict]:
    """Ekranda göstermek için: gerekçe ve kaynak."""
    return [{"gerekce": o["gerekce"], "kaynak": o.get("kaynak", "")} for o in KIRMIZI_OLCUTLERI]
