# Figürlerde çizilen sayılar

Bu dosyayı `python scripts/figurler.py` üretir; elle düzenlenmez. Kaynak: `docs/model_card_triage_v1.json`.

| Figür | Grup | Satır | Değer | Alt %95 | Üst %95 | Başvuru | Olay | Aralık yöntemi |
|---|---|---|---|---|---|---|---|---|
| A | Genel | Tüm test seti | 0.8993 | 0.8958 | 0.9030 | 102248 | 7736 | bootstrap |
| A | Genel | Zamana göre ayrım (≤2016 eğitim, ≥2018 test) | 0.8933 | 0.8892 | 0.8974 | 126053 | 10571 | Hanley-McNeil (yaklaşık) |
| A | Genel | Yalnız ESI 3 (sarı alan dengi grup) | 0.8130 | 0.7996 | 0.8266 | 53812 | 969 | bootstrap |
| A | Cinsiyet | Kadın | 0.9036 | 0.8969 | 0.9103 | 55170 | 3534 | Hanley-McNeil (yaklaşık) |
| A | Cinsiyet | Erkek | 0.8924 | 0.8859 | 0.8989 | 47078 | 4202 | Hanley-McNeil (yaklaşık) |
| A | Yaş | 18-44 | 0.9087 | 0.8976 | 0.9198 | 37247 | 1236 | Hanley-McNeil (yaklaşık) |
| A | Yaş | 45-64 | 0.8928 | 0.8844 | 0.9012 | 32875 | 2491 | Hanley-McNeil (yaklaşık) |
| A | Yaş | 65-79 | 0.8716 | 0.8619 | 0.8813 | 19634 | 2206 | Hanley-McNeil (yaklaşık) |
| A | Yaş | 80 ve üstü | 0.8506 | 0.8392 | 0.8620 | 12483 | 1803 | Hanley-McNeil (yaklaşık) |
| A | Geliş şekli | Ayakta | 0.8608 | 0.8497 | 0.8719 | 61340 | 1739 | Hanley-McNeil (yaklaşık) |
| A | Geliş şekli | Ambulans | 0.8657 | 0.8592 | 0.8722 | 38272 | 5028 | Hanley-McNeil (yaklaşık) |
| A | Geliş şekli | Diğer | 0.8953 | 0.8813 | 0.9093 | 2636 | 969 | Hanley-McNeil (yaklaşık) |
| A | Köken (veri setindeki kayıt) | Beyaz | 0.8869 | 0.8807 | 0.8931 | 60010 | 4866 | Hanley-McNeil (yaklaşık) |
| A | Köken (veri setindeki kayıt) | Siyah | 0.8885 | 0.8757 | 0.9013 | 21658 | 1102 | Hanley-McNeil (yaklaşık) |
| A | Köken (veri setindeki kayıt) | Hispanik | 0.8769 | 0.8528 | 0.9010 | 8134 | 338 | Hanley-McNeil (yaklaşık) |
| A | Köken (veri setindeki kayıt) | Asyalı | 0.9105 | 0.8860 | 0.9350 | 4497 | 251 | Hanley-McNeil (yaklaşık) |
| A | Köken (veri setindeki kayıt) | Diğer ya da bilinmiyor | 0.9438 | 0.9346 | 0.9530 | 7949 | 1179 | Hanley-McNeil (yaklaşık) |
| A | Son bir yılda başvuru | Yok | 0.9125 | 0.9069 | 0.9181 | 62929 | 4817 | Hanley-McNeil (yaklaşık) |
| A | Son bir yılda başvuru | Var | 0.8761 | 0.8679 | 0.8843 | 39319 | 2919 | Hanley-McNeil (yaklaşık) |
| A | İlaç geçmişi kaydı | Yok | 0.9129 | 0.9075 | 0.9183 | 68413 | 5067 | Hanley-McNeil (yaklaşık) |
| A | İlaç geçmişi kaydı | Var | 0.8698 | 0.8610 | 0.8786 | 33835 | 2669 | Hanley-McNeil (yaklaşık) |
| A | Referans | Yalnız triaj seviyesi (ESI), ESI kaydı olan başvurular | 0.7965 |  |  |  |  | model kartında aralık yok |
| B | Kritik olay | 1. grup (ortalama tahmin 0.0012) | 0.0026 | 0.0019 | 0.0036 | 14167 | 37 | Wilson |
| B | Kritik olay | 2. grup (ortalama tahmin 0.0033) | 0.0045 | 0.0032 | 0.0063 | 7159 | 32 | Wilson |
| B | Kritik olay | 3. grup (ortalama tahmin 0.0056) | 0.0064 | 0.0050 | 0.0082 | 9865 | 63 | Wilson |
| B | Kritik olay | 4. grup (ortalama tahmin 0.0089) | 0.0095 | 0.0081 | 0.0112 | 14635 | 139 | Wilson |
| B | Kritik olay | 5. grup (ortalama tahmin 0.0171) | 0.0169 | 0.0147 | 0.0195 | 11173 | 189 | Wilson |
| B | Kritik olay | 6. grup (ortalama tahmin 0.0280) | 0.0272 | 0.0232 | 0.0318 | 5584 | 152 | Wilson |
| B | Kritik olay | 7. grup (ortalama tahmin 0.0435) | 0.0416 | 0.0378 | 0.0458 | 9436 | 393 | Wilson |
| B | Kritik olay | 8. grup (ortalama tahmin 0.0683) | 0.0696 | 0.0651 | 0.0744 | 11524 | 802 | Wilson |
| B | Kritik olay | 9. grup (ortalama tahmin 0.1545) | 0.1468 | 0.1396 | 0.1543 | 8943 | 1313 | Wilson |
| B | Kritik olay | 10. grup (ortalama tahmin 0.4618) | 0.4729 | 0.4630 | 0.4828 | 9762 | 4616 | Wilson |
| B | Hastaneye yatış | 1. grup (ortalama tahmin 0.0504) | 0.0487 | 0.0453 | 0.0524 | 14288 | 696 | Wilson |
| B | Hastaneye yatış | 2. grup (ortalama tahmin 0.1151) | 0.1222 | 0.1143 | 0.1306 | 6189 | 756 | Wilson |
| B | Hastaneye yatış | 3. grup (ortalama tahmin 0.2011) | 0.1958 | 0.1887 | 0.2031 | 11560 | 2263 | Wilson |
| B | Hastaneye yatış | 4. grup (ortalama tahmin 0.3135) | 0.3105 | 0.3012 | 0.3200 | 9315 | 2892 | Wilson |
| B | Hastaneye yatış | 5. grup (ortalama tahmin 0.4498) | 0.4419 | 0.4329 | 0.4510 | 11516 | 5089 | Wilson |
| B | Hastaneye yatış | 6. grup (ortalama tahmin 0.5675) | 0.5672 | 0.5573 | 0.5771 | 9605 | 5448 | Wilson |
| B | Hastaneye yatış | 7. grup (ortalama tahmin 0.6928) | 0.7079 | 0.6993 | 0.7164 | 10893 | 7711 | Wilson |
| B | Hastaneye yatış | 8. grup (ortalama tahmin 0.8079) | 0.8070 | 0.7998 | 0.8140 | 11749 | 9481 | Wilson |
| B | Hastaneye yatış | 9. grup (ortalama tahmin 0.8905) | 0.8892 | 0.8816 | 0.8964 | 6975 | 6202 | Wilson |
| B | Hastaneye yatış | 10. grup (ortalama tahmin 0.9598) | 0.9552 | 0.9510 | 0.9591 | 10158 | 9703 | Wilson |
