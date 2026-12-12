# Sürüm notları

Tarihler 2026, İstanbul saati. Ayrıntılı zaman çizelgesi ve plandan sapmalar: `docs/bilimsel_iz.md`.

## 12 Aralık: yarışma teslim sürümü
- **Kırmızı alan kural katmanı:** 19 ölçüt ve ambulans taban kuralı (Sağlık Bakanlığı tebliği Ek-4, ESI v5, NEWS2). `triage/kurallar.py`, kaynaklar `docs/kirmizi_alan_olcutleri.md`.
- **Demo:** canlı servis akışı benzetimi, kayıtlı hastayı düzeltme (eski ve yeni değer denetim kaydında), kayıt olmadan deneme, sunucu kapalıyken ekran görüntülü tur.
- **Site:** SEO ve erişilebilirlik düzeltmeleri, iletişim bilgileri, ürün adı TriAIge.
- **Belgeler:** bilimsel iz (sekiz adım, plandan sapmalar, okunan kaynaklar), poster (`docs/poster/`), sunum (`docs/sunum/`), figürler, tutarlılık sınamaları.
- **Otomatik testler:** her değişiklikte GitHub Actions üzerinde testler ve tutarlılık sınamaları.

## Model sürümleri (test seti, kritik olay AUROC / yatış AUROC)
| Sürüm | Ne eklendi | Kritik | Yatış |
|---|---|---|---|
| v1 | ESI'siz model; kritik olay = acilde kritik ilaç ya da ölüm | 0,869 | 0,846 |
| v1.1 | 12 saat içinde yoğun bakım yatışı kritik olaya eklendi | 0,894 | (kayıtlı değil) |
| v1.2 | 18 kronik hastalık grubu (önceki tanılar) | 0,897 | 0,850 |
| v1.3 | yaş, 24 saatte ölüm, tüm yatışlar, kesin zamanlama, zamana göre doğrulama | 0,899 | 0,862 |

Sonuç tanımı v1.1'de değiştiği için v1 ile sonraki sürümlerin kritik olay sayıları doğrudan karşılaştırılamaz.
