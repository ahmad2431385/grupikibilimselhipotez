"""MIMIC-IV ham dosyalarını (CSV / CSV.GZ / ZIP) Parquet'e dönüştürür.

Kullanım:
    python scripts/01_convert.py --raw data/raw --out parquet [--sha data/raw/SHA256SUMS.txt]

- `--raw` altındaki tüm .zip dosyaları önce `staging/` içine açılır.
- Tüm .csv ve .csv.gz dosyaları bulunur; modül adı dosyanın üst klasörüdür
  (hosp, icu, ed, ...). Çıktı: <out>/<modul>/<tablo>.parquet
- Büyük tablolar (labevents, chartevents) DuckDB ile akış halinde dönüştürülür,
  belleğe sığması gerekmez. Zaten var olan çıktılar atlanır (--force ile yeniden).
- Tür tahmini başarısız olursa tablo tüm kolonlar metin olarak yazılır ve
  bu durum envantere not edilir.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
import zipfile
from pathlib import Path

import duckdb


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(raw: Path, sums_file: Path) -> list[dict]:
    rows = []
    for line in sums_file.read_text().splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        digest, rel = parts
        p = raw / rel.lstrip("*")
        status = "eksik" if not p.exists() else ("ok" if sha256(p) == digest else "HATALI")
        rows.append({"dosya": rel, "durum": status})
        print(f"[sha256] {status:6s} {rel}")
    return rows


def extract_zips(raw: Path, staging: Path) -> None:
    for z in sorted(raw.rglob("*.zip")):
        target = staging / z.stem
        if target.exists():
            print(f"[zip] zaten açılmış: {z.name}")
            continue
        print(f"[zip] açılıyor: {z.name}")
        with zipfile.ZipFile(z) as zf:
            for m in zf.infolist():
                # Zip-slip koruması
                dest = (target / m.filename).resolve()
                if not str(dest).startswith(str(target.resolve())):
                    raise RuntimeError(f"Güvensiz zip girdisi: {m.filename}")
            zf.extractall(target)


def table_name(f: Path) -> str:
    name = f.name
    for suf in (".csv.gz", ".csv"):
        if name.endswith(suf):
            return name[: -len(suf)]
    return f.stem


def convert(src: Path, dst: Path, con: duckdb.DuckDBPyConnection) -> dict:
    dst.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    note = ""
    q = f"read_csv('{src.as_posix()}', header=true, sample_size=500000)"
    try:
        con.execute(f"COPY (SELECT * FROM {q}) TO '{dst.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    except duckdb.Error as e:
        note = f"tür tahmini başarısız, tüm kolonlar metin: {str(e).splitlines()[0][:120]}"
        q = f"read_csv('{src.as_posix()}', header=true, all_varchar=true)"
        con.execute(f"COPY (SELECT * FROM {q}) TO '{dst.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    n = con.execute(f"SELECT count(*) FROM read_parquet('{dst.as_posix()}')").fetchone()[0]
    ncol = len(con.execute(f"DESCRIBE SELECT * FROM read_parquet('{dst.as_posix()}')").fetchall())
    return {"kaynak": str(src), "hedef": str(dst), "satir": n, "kolon": ncol,
            "sure_sn": round(time.time() - t0, 1), "not": note}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("data/raw"))
    ap.add_argument("--staging", type=Path, default=Path("staging"))
    ap.add_argument("--out", type=Path, default=Path("parquet"))
    ap.add_argument("--sha", type=Path, help="SHA256SUMS.txt yolu (isteğe bağlı doğrulama)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--memory-limit", default="8GB")
    args = ap.parse_args()

    if args.sha:
        verify(args.raw, args.sha)

    extract_zips(args.raw, args.staging)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{args.memory_limit}'")
    con.execute("SET preserve_insertion_order=false")

    files = [f for root in (args.raw, args.staging) if root.exists()
             for f in sorted(root.rglob("*")) if f.name.endswith((".csv", ".csv.gz"))]
    inventory = []
    for f in files:
        module = f.parent.name.lower().replace("-", "_")
        dst = args.out / module / f"{table_name(f)}.parquet"
        if dst.exists() and not args.force:
            print(f"[atla] {dst}")
            continue
        print(f"[çevir] {f} -> {dst}")
        inventory.append(convert(f, dst, con))
        print(f"        {inventory[-1]['satir']:,} satır, {inventory[-1]['sure_sn']} sn {inventory[-1]['not']}")

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "_inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2))
    print(f"Bitti: {len(inventory)} tablo dönüştürüldü.")


if __name__ == "__main__":
    main()
