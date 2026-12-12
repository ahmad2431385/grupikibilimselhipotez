# MIMIC-IV-ED pilot betikleri

Triage risk modeli planından önce yapılan hızlı pilot analizler. Hepsi tek argüman alır: MIMIC-IV-ED 2.2'nin `ed/` klasörü (sıkıştırılmış `*.csv.gz` dosyaları). Veri bu depoya girmez; betikleri PhysioNet erişimi olan kişi kendi bilgisayarında çalıştırır.

| Betik | Ne yapar |
|---|---|
| `01_sema_eksik.py` | Her tablo için kolon tipleri, eksik oranları ve tekil değer sayıları |
| `02_dagilimlar.py` | Kalış süresi, cinsiyet, geliş şekli, sonuç, ırk dağılımları; 72 sa / 30 gün geri dönüş |
| `03_pilot_testler.py` | Hipotez pilotları: triage bilgileriyle yatış modeli ve ESI kıyası, 72 sa geri dönüş, opioid/ESI eşitlik analizi, benzodiazepin-düşme ilişkisi |
| `04_sizinti_kontrolu.py` | Aynı modellerin sızıntı kontrolü (ör. medrecon triage sonrası kaydedilebilir) |

```bash
python scripts/pilot_ed/01_sema_eksik.py /yol/mimic-iv-ed-2.2/ed
```

Gerekenler: pandas, numpy, scikit-learn, statsmodels. Çıktılar ekrana yazılır; paylaşmadan önce 10'dan küçük hücreleri gizleyin.
