"""MIMIC-IV keşifsel analiz: yalnızca özet tablolar, küçük hücreler gizli.

Kullanım:
    python scripts/03_eda.py

Çıktı: outputs/shareable/eda_*.csv ve outputs/shareable/eda_report.md
Bu klasördeki dosyalar hasta düzeyi veri içermez ve paylaşılabilecek şekilde
tasarlanmıştır; yine de paylaşmadan önce gözle kontrol edin.
Her bölüm, gereken tablolar yoksa atlanır.
"""
from __future__ import annotations

from datetime import datetime

from common import MIN_CELL, connect, out_dir, save, suppress

con, T = connect()
lines: list[str] = [f"# MIMIC-IV keşifsel analiz raporu\n\nÜretildi: {datetime.now():%Y-%m-%d %H:%M}. "
                    f"{MIN_CELL}'dan küçük sayımlar `<{MIN_CELL}` olarak gizlendi.\n"]


def has(*names: str) -> bool:
    missing = [n for n in names if n not in T]
    if missing:
        lines.append(f"\n> Atlandı: {', '.join(missing)} tablosu yok.\n")
    return not missing


def q(sql: str):
    return con.execute(sql).df()


# Ortak türetilmiş view: yatış + hasta + süre + ölüm
if has("hosp_admissions", "hosp_patients"):
    con.execute("""
    CREATE VIEW adm AS
    SELECT a.*, p.gender, p.anchor_age, p.anchor_year,
           p.anchor_age + (year(a.admittime) - p.anchor_year) AS age_at_adm,
           date_diff('hour', a.admittime, a.dischtime) / 24.0 AS los_days,
           CASE WHEN dayofweek(a.admittime) IN (0, 6) THEN 'hafta sonu' ELSE 'hafta içi' END AS wk,
           CASE WHEN hour(a.admittime) BETWEEN 8 AND 19 THEN 'gündüz (08-19)' ELSE 'gece (20-07)' END AS shift,
           CASE
             WHEN upper(a.race) LIKE 'WHITE%' THEN 'White'
             WHEN upper(a.race) LIKE 'BLACK%' THEN 'Black'
             WHEN upper(a.race) LIKE 'HISPANIC%' OR upper(a.race) LIKE 'SOUTH AMERICAN%' THEN 'Hispanic'
             WHEN upper(a.race) LIKE 'ASIAN%' THEN 'Asian'
             WHEN upper(a.race) IN ('UNKNOWN', 'UNABLE TO OBTAIN', 'PATIENT DECLINED TO ANSWER') THEN 'Bilinmiyor'
             ELSE 'Diğer' END AS race_grp
    FROM hosp_admissions a JOIN hosp_patients p USING (subject_id)
    """)

    lines.append("\n## 1. Kohort özeti")
    df = q("""SELECT count(DISTINCT subject_id) AS hasta, count(*) AS yatis,
                     round(avg(hospital_expire_flag) * 100, 2) AS hastane_olum_yuzde,
                     round(median(los_days), 2) AS medyan_yatis_gun,
                     min(year(admittime)) AS ilk_yil_kaydirilmis, max(year(admittime)) AS son_yil_kaydirilmis
              FROM adm""")
    save(df, "eda_01_kohort", "Genel sayılar (tarihler MIMIC'te kaydırılmıştır)", lines)

    df = q("""SELECT CASE WHEN age_at_adm < 30 THEN '18-29' WHEN age_at_adm < 45 THEN '30-44'
                          WHEN age_at_adm < 65 THEN '45-64' WHEN age_at_adm < 80 THEN '65-79' ELSE '80+' END AS yas,
                     gender AS cinsiyet, count(*) AS n, sum(hospital_expire_flag) AS olum,
                     round(avg(hospital_expire_flag) * 100, 2) AS olum_yuzde,
                     round(median(los_days), 2) AS medyan_gun
              FROM adm GROUP BY 1, 2 ORDER BY 1, 2""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_02_yas_cinsiyet",
         "Yaş grubu × cinsiyet: yatış, ölüm, süre", lines)

    lines.append("\n## 2. Yatış türü ve zamanlama")
    df = q("""SELECT admission_type AS yatis_turu, count(*) AS n, sum(hospital_expire_flag) AS olum,
                     round(avg(hospital_expire_flag) * 100, 2) AS olum_yuzde, round(median(los_days), 2) AS medyan_gun
              FROM adm GROUP BY 1 ORDER BY n DESC""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_03_yatis_turu", "Yatış türüne göre", lines)

    df = q("""SELECT wk AS gun, shift AS vardiya, count(*) AS n, sum(hospital_expire_flag) AS olum,
                     round(avg(hospital_expire_flag) * 100, 2) AS olum_yuzde,
                     round(avg(age_at_adm), 1) AS ort_yas
              FROM adm WHERE admission_type ILIKE '%EMER%' OR admission_type ILIKE '%URGENT%'
              GROUP BY 1, 2 ORDER BY 1, 2""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_04_haftasonu_gece",
         "Acil/ivedi yatışlarda hafta sonu ve gece etkisi (ham, düzeltilmemiş)", lines)

    lines.append("\n## 3. Eşitsizlik sinyalleri (ham oranlar, düzeltilmemiş)")
    df = q("""SELECT race_grp AS irk_grubu, insurance AS sigorta, count(*) AS n, sum(hospital_expire_flag) AS olum,
                     round(avg(hospital_expire_flag) * 100, 2) AS olum_yuzde, round(avg(age_at_adm), 1) AS ort_yas,
                     round(median(los_days), 2) AS medyan_gun
              FROM adm GROUP BY 1, 2 ORDER BY 1, n DESC""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_05_irk_sigorta", "Irk grubu × sigorta", lines)

if has("hosp_diagnoses_icd", "hosp_d_icd_diagnoses") and "adm" in [r[0] for r in con.execute("SELECT view_name FROM duckdb_views()").fetchall()]:
    lines.append("\n## 4. Birincil tanılar")
    df = q("""SELECT d.icd_version AS surum, d.icd_code AS kod, any_value(t.long_title) AS tani,
                     count(*) AS n, sum(a.hospital_expire_flag) AS olum,
                     round(avg(a.hospital_expire_flag) * 100, 2) AS olum_yuzde, round(median(a.los_days), 2) AS medyan_gun
              FROM hosp_diagnoses_icd d JOIN adm a USING (hadm_id)
              LEFT JOIN hosp_d_icd_diagnoses t ON t.icd_code = d.icd_code AND t.icd_version = d.icd_version
              WHERE d.seq_num = 1 GROUP BY 1, 2 ORDER BY n DESC LIMIT 30""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_06_birincil_tani", "En sık 30 birincil tanı", lines)

    df = q("""SELECT n_tani, count(*) AS n, sum(hospital_expire_flag) AS olum,
                     round(avg(hospital_expire_flag) * 100, 2) AS olum_yuzde
              FROM (SELECT a.hadm_id, a.hospital_expire_flag,
                           CASE WHEN count(d.icd_code) >= 20 THEN '20+' ELSE lpad(CAST(count(d.icd_code) / 5 * 5 AS VARCHAR), 2, '0') || '-' || CAST(count(d.icd_code) / 5 * 5 + 4 AS VARCHAR) END AS n_tani
                    FROM adm a LEFT JOIN hosp_diagnoses_icd d USING (hadm_id) GROUP BY 1, 2)
              GROUP BY 1 ORDER BY 1""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_07_tani_yuku", "Tanı sayısı (çoklu hastalık yükü) ve ölüm", lines)

if has("icu_icustays", "hosp_admissions"):
    lines.append("\n## 5. Yoğun bakım")
    df = q("""SELECT i.first_careunit AS birim, count(*) AS n, round(median(i.los), 2) AS medyan_ybu_gun,
                     sum(a.hospital_expire_flag) AS olum, round(avg(a.hospital_expire_flag) * 100, 2) AS olum_yuzde,
                     round(avg(CASE WHEN i.first_careunit <> i.last_careunit THEN 1 ELSE 0 END) * 100, 1) AS birim_degisim_yuzde
              FROM icu_icustays i JOIN hosp_admissions a USING (hadm_id) GROUP BY 1 ORDER BY n DESC""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_08_ybu_birim", "YBÜ birimine göre", lines)

    df = q("""WITH s AS (SELECT subject_id, hadm_id, intime, outtime,
                     lead(intime) OVER (PARTITION BY hadm_id ORDER BY intime) AS next_in FROM icu_icustays)
              SELECT CASE WHEN next_in IS NULL THEN 'geri dönüş yok'
                          WHEN date_diff('hour', outtime, next_in) <= 48 THEN '≤48 saatte geri dönüş'
                          ELSE '>48 saatte geri dönüş' END AS durum,
                     count(*) AS n FROM s GROUP BY 1 ORDER BY 1""")
    save(suppress(df, ["n"]), "eda_09_ybu_geri_donus", "Aynı yatışta YBÜ'ye geri dönüş", lines)

if has("ed_edstays", "ed_triage"):
    lines.append("\n## 6. Acil servis triyajı")
    con.execute("""
    CREATE VIEW edx AS
    SELECT e.subject_id, e.stay_id, e.hadm_id, e.intime, e.outtime, e.disposition, e.arrival_transport,
           t.acuity, t.heartrate, t.sbp, t.resprate, t.o2sat, t.temperature,
           CASE WHEN t.sbp > 0 THEN t.heartrate / t.sbp END AS shock_index,
           date_diff('minute', e.intime, e.outtime) / 60.0 AS ed_saat
    FROM ed_edstays e LEFT JOIN ed_triage t USING (subject_id, stay_id)
    """)
    df = q("""SELECT acuity AS triyaj, disposition AS sonuc, count(*) AS n FROM edx GROUP BY 1, 2 ORDER BY 1, n DESC""")
    save(suppress(df, ["n"]), "eda_10_triyaj_sonuc", "Triyaj düzeyi (1=en acil) × AS çıkış durumu", lines)

    if "icu_icustays" in T and "hosp_admissions" in T:
        con.execute("""
        CREATE VIEW edo AS
        SELECT x.*, a.hospital_expire_flag,
               (SELECT min(i.intime) FROM icu_icustays i WHERE i.hadm_id = x.hadm_id) AS icu_in
        FROM edx x LEFT JOIN hosp_admissions a USING (hadm_id)
        """)
        df = q("""SELECT acuity AS triyaj,
                         CASE WHEN shock_index IS NULL THEN 'eksik' WHEN shock_index < 0.7 THEN '<0.7'
                              WHEN shock_index < 1.0 THEN '0.7-0.99' ELSE '≥1.0' END AS sok_indeksi,
                         count(*) AS n,
                         sum(CASE WHEN icu_in IS NOT NULL AND date_diff('hour', intime, icu_in) <= 24 THEN 1 ELSE 0 END) AS ybu_24s,
                         round(avg(CASE WHEN icu_in IS NOT NULL AND date_diff('hour', intime, icu_in) <= 24 THEN 1.0 ELSE 0 END) * 100, 2) AS ybu_24s_yuzde,
                         sum(coalesce(hospital_expire_flag, 0)) AS olum,
                         round(avg(coalesce(hospital_expire_flag, 0)) * 100, 2) AS olum_yuzde
                  FROM edo GROUP BY 1, 2 ORDER BY 1, 2""")
        save(suppress(df, ["n", "ybu_24s", "olum"], {"ybu_24s_yuzde": "ybu_24s", "olum_yuzde": "olum"}),
             "eda_11_triyaj_sok", "Triyaj × şok indeksi (KH/SKB): 24 saatte YBÜ ve ölüm. Düşük öncelikli triyajda yüksek risk = olası yetersiz triyaj", lines)

        df = q("""SELECT CASE WHEN ed_saat < 4 THEN '<4' WHEN ed_saat < 8 THEN '4-8' WHEN ed_saat < 12 THEN '8-12'
                              WHEN ed_saat < 24 THEN '12-24' ELSE '≥24' END AS as_sure_saat,
                         count(*) AS n, sum(hospital_expire_flag) AS olum,
                         round(avg(hospital_expire_flag) * 100, 2) AS olum_yuzde, round(avg(acuity), 2) AS ort_triyaj
                  FROM edo WHERE hadm_id IS NOT NULL GROUP BY 1 ORDER BY min(ed_saat)""")
        save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_12_as_bekleme",
             "Yatırılan hastalarda acilde kalış süresi (boarding) ve ölüm", lines)

if has("hosp_labevents", "hosp_d_labitems", "hosp_admissions"):
    lines.append("\n## 7. Yatıştaki ilk laboratuvar değerleri ve ölüm (beşte birlik dilimler)")
    labs = ["Creatinine", "Lactate", "Albumin", "RDW", "Sodium", "Potassium", "Hemoglobin", "Platelet Count", "Urea Nitrogen", "Bicarbonate"]
    in_list = ", ".join(f"'{l}'" for l in labs)
    con.execute(f"""
    CREATE TEMP TABLE first_lab AS
    SELECT l.hadm_id, d.label, arg_min(l.valuenum, l.charttime) AS v
    FROM hosp_labevents l JOIN hosp_d_labitems d USING (itemid)
    WHERE l.hadm_id IS NOT NULL AND l.valuenum IS NOT NULL AND d.label IN ({in_list}) AND d.fluid ILIKE 'blood'
    GROUP BY 1, 2
    """)
    df = q("""SELECT label AS test, dilim, count(*) AS n, round(quantile_cont(v, 0.1), 2) AS dilim_p10, round(quantile_cont(v, 0.9), 2) AS dilim_p90,
                     sum(a.hospital_expire_flag) AS olum, round(avg(a.hospital_expire_flag) * 100, 2) AS olum_yuzde
              FROM (SELECT *, ntile(5) OVER (PARTITION BY label ORDER BY v) AS dilim FROM first_lab) f
              JOIN hosp_admissions a USING (hadm_id)
              GROUP BY 1, 2 ORDER BY 1, 2""")
    save(suppress(df, ["n", "olum"], {"olum_yuzde": "olum"}), "eda_13_ilk_lab",
         "İlk laboratuvar değeri dilimleri × hastane ölümü (U veya J şekilli ilişkilere bakın)", lines)

(out_dir() / "eda_report.md").write_text("\n".join(lines) + "\n")
print(f"Yazıldı: {out_dir() / 'eda_report.md'}")
