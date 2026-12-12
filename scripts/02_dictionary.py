"""Parquet tablolarından veri sözlüğü üretir (yalnızca özet, hasta düzeyi değer yok).

Kullanım:
    python scripts/02_dictionary.py [--sample-over 20000000]

Çıktı: outputs/shareable/data_dictionary.csv ve data_dictionary.md
- Min/max hiç gösterilmez (tek hastaya ait olabilir); sayısal kolonlarda çeyrekler verilir.
- Kimlik kolonlarında (…_id) yalnızca sayım ve benzersiz sayısı verilir.
- Düşük kardinaliteli kategorik kolonlarda en sık 10 değer, sayımı >=10 ise gösterilir.
"""
from __future__ import annotations

import argparse

import pandas as pd

from common import FREE_TEXT_COLUMNS, ID_COLUMNS_SUFFIX, MIN_CELL, connect, out_dir


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample-over", type=int, default=20_000_000,
                    help="Bu satır sayısını aşan tablolarda %%5 örneklemle özetle")
    args = ap.parse_args()

    con, tables = connect()
    if not tables:
        raise SystemExit("Parquet bulunamadı. Önce 01_convert.py çalıştırın veya MIMIC_PARQUET ayarlayın.")

    rows = []
    md = ["# Veri sözlüğü (otomatik)\n",
          f"Küçük hücre eşiği: {MIN_CELL}. Min/max gösterilmez; sayısal kolonlarda çeyrekler verilir.\n"]
    for t in tables:
        n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        src = t if n <= args.sample_over else f"(SELECT * FROM {t} USING SAMPLE 5 PERCENT (system))"
        summ = con.execute(f"SUMMARIZE SELECT * FROM {src}").df()
        md.append(f"\n## `{t}` — {n:,} satır{' (özet %5 örneklemden)' if src != t else ''}\n")
        md.append("| kolon | tür | boş % | ~benzersiz | Ç1 (q25) | medyan | Ç3 (q75) | sık değerler |")
        md.append("|---|---|---|---|---|---|---|---|")
        for _, r in summ.iterrows():
            col, typ = r["column_name"], str(r["column_type"])
            is_id = col.endswith(ID_COLUMNS_SUFFIX)
            is_text = typ.startswith("VARCHAR")
            mn = mx = med = ""
            is_time = typ.startswith(("TIMESTAMP", "DATE", "TIME"))
            # Tek bir hastaya ait olabilecek min/max yerine çeyrekler gösterilir
            if not is_id and not is_text and not is_time:
                mn, med, mx = r["q25"], r["q50"], r["q75"]
            top = ""
            if (is_text and not is_id and col.lower() not in FREE_TEXT_COLUMNS
                    and pd.notna(r["approx_unique"]) and r["approx_unique"] <= 60):
                tv = con.execute(
                    f'SELECT "{col}" v, count(*) c FROM {t} WHERE "{col}" IS NOT NULL '
                    f"GROUP BY 1 HAVING count(*) >= {MIN_CELL} ORDER BY 2 DESC LIMIT 10").fetchall()
                top = "; ".join(f"{v} ({c:,})" for v, c in tv)
            rec = {"tablo": t, "satir": n, "kolon": col, "tur": typ,
                   "bos_yuzde": r["null_percentage"], "yaklasik_benzersiz": r["approx_unique"],
                   "q25": mn, "medyan": med, "q75": mx, "sik_degerler": top}
            rows.append(rec)
            md.append(f"| {col} | {typ} | {r['null_percentage']} | {r['approx_unique']} | {mn} | {med} | {mx} | {top} |")
        print(f"[sözlük] {t}: {n:,} satır")

    pd.DataFrame(rows).to_csv(out_dir() / "data_dictionary.csv", index=False)
    (out_dir() / "data_dictionary.md").write_text("\n".join(md))
    print(f"Yazıldı: {out_dir() / 'data_dictionary.md'}")


if __name__ == "__main__":
    main()
