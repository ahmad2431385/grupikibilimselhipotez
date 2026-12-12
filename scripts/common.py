"""Ortak yardımcılar: yollar, DuckDB bağlantısı, küçük hücre gizleme."""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import pandas as pd

# PhysioNet / HIPAA uygulamasıyla uyumlu: 10'dan küçük sayımlar yayınlanmaz.
MIN_CELL = 10

# Serbest metin içerebilen kolonlar: veri sözlüğünde örnek değerleri gösterilmez.
FREE_TEXT_COLUMNS = {
    "comments", "value", "chiefcomplaint", "text", "note", "long_title_free",
    "medication", "name", "drug", "prod_strength", "etc_description",
}

# Kimliğe yakın kolonlar: örnek/üst değerleri hiçbir zaman gösterilmez.
ID_COLUMNS_SUFFIX = ("_id", "subject_id", "hadm_id", "stay_id")


def parquet_root() -> Path:
    return Path(os.environ.get("MIMIC_PARQUET", "parquet")).resolve()


def out_dir() -> Path:
    p = Path(os.environ.get("MIMIC_OUT", "outputs/shareable")).resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


def connect(root: Path | None = None) -> tuple[duckdb.DuckDBPyConnection, dict[str, Path]]:
    """Her parquet dosyasını `modul_tablo` adıyla (ör. hosp_admissions) view olarak tanımlar."""
    root = root or parquet_root()
    con = duckdb.connect()
    tables: dict[str, Path] = {}
    for f in sorted(root.rglob("*.parquet")):
        name = f"{f.parent.name}_{f.stem}".replace("-", "_").lower()
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{f.as_posix()}')")
        tables[name] = f
    return con, tables


def suppress(df: pd.DataFrame, count_cols: list[str], rate_pairs: dict[str, str] | None = None) -> pd.DataFrame:
    """Sayımı MIN_CELL altında olan hücreleri '<10' yapar.

    rate_pairs: {oran_kolonu: pay_sayim_kolonu}. Payı veya paydası gizlenen oranlar da gizlenir.
    """
    df = df.copy()
    masks = {c: df[c].notna() & (df[c] < MIN_CELL) for c in count_cols if c in df}
    for rate_col, num_col in (rate_pairs or {}).items():
        if rate_col in df:
            m = masks.get(num_col, pd.Series(False, index=df.index))
            for c, cm in masks.items():
                if c != num_col and c in ("n", "n_total"):
                    m = m | cm
            df[rate_col] = df[rate_col].astype(object).where(~m, None)
    for c, m in masks.items():
        df[c] = df[c].astype("Int64").astype(object).where(~m, f"<{MIN_CELL}")
    return df


def save(df: pd.DataFrame, name: str, title: str, lines: list[str]) -> None:
    """CSV'ye yazar ve rapor satırlarına markdown tablo ekler."""
    df.to_csv(out_dir() / f"{name}.csv", index=False)
    lines.append(f"\n### {title}\n")
    lines.append(df.to_markdown(index=False) if len(df) else "_(boş)_")
