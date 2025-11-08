from pathlib import Path
import pyodbc
import pandas as pd
import re
import shutil
import hashlib
import json
import csv
from datetime import datetime, timezone


ROOT     = Path(r"D:\Access_database\Ingesta")
SRC_ROOT = ROOT / "access_in"
LANDING  = ROOT / "landing"
ARCHIVE  = ROOT / "archive"
LOG_DIR  = ROOT / "logs"
LOG_FILE = LOG_DIR / "ingesta_log.csv"

OUT_FORMAT = "parquet" 


def sanitize(name: str) -> str:
    """Limpia nombres de tabla para usarlos en archivos."""
    return re.sub(r'[^A-Za-z0-9._-]+', '_', name).strip('_')

def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)

def unique_path(p: Path) -> Path:
    """Devuelve una ruta disponible (agrega _1, _2, ...) si p ya existe."""
    if not p.exists():
        return p
    i = 1
    while True:
        candidate = p.with_stem(f"{p.stem}_{i}")
        if not candidate.exists():
            return candidate
        i += 1

def md5sum(path: Path, chunk_size: int = 2 * 1024 * 1024) -> str:
    h = hashlib.md5()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(chunk_size), b''):
            h.update(chunk)
    return h.hexdigest()

def guess_period(db_stem: str) -> str | None:
    """
    Intenta detectar periodo YYYYMM dentro del nombre del .accdb (opcional).
    Ej: 'SIP_YARIMA_202507_...' -> '202507'
    """
    m = re.search(r'(20\d{2})(0[1-9]|1[0-2])', db_stem)
    return m.group(0) if m else None

def plantacion_from_rel(rel: Path) -> str:
    """Usa el primer nivel de subcarpeta como nombre de plantación (si existe)."""
    return rel.parts[0].upper() if len(rel.parts) > 0 else "ROOT"

def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat()

def init_log():
    ensure_dir(LOG_DIR)
    if not LOG_FILE.exists():
        with LOG_FILE.open('w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                "timestamp","source_db","source_db_md5","tabla",
                "out_file","out_format","out_hash_md5","rows",
                "plantacion","periodo","status","message"
            ])

def append_log(**row):
    with LOG_FILE.open('a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            row.get("timestamp",""),
            row.get("source_db",""),
            row.get("source_db_md5",""),
            row.get("tabla",""),
            row.get("out_file",""),
            row.get("out_format",""),
            row.get("out_hash_md5",""),
            row.get("rows",""),
            row.get("plantacion",""),
            row.get("periodo",""),
            row.get("status",""),
            row.get("message","")
        ])

def already_processed(source_db_md5: str, tabla: str) -> bool:
    """Revisa en el log si ya existe una fila OK para (source_db_md5, tabla)."""
    if not LOG_FILE.exists():
        return False
    with LOG_FILE.open('r', encoding='utf-8') as f:
        rdr = csv.DictReader(f)
        for r in rdr:
            if (r.get("source_db_md5") == source_db_md5 and
                r.get("tabla") == tabla and
                r.get("status") == "OK"):
                return True
    return False

def write_metadata_json(out_path: Path, meta: dict):

    meta_path = out_path.with_suffix(out_path.suffix + ".json")
    with meta_path.open('w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def export_db(db_path: Path, out_dir: Path, rel: Path):
    """
    Exporta todas las tablas de un .accdb/.mdb a out_dir.
    Genera JSON por archivo y log CSV.
    """
    ensure_dir(out_dir)
    conn = pyodbc.connect(
        rf"Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={db_path};"
    )
    cur = conn.cursor()

    tables = [
        r.table_name
        for r in cur.tables()
        if r.table_type in ("TABLE", "VIEW") and not r.table_name.startswith("MSys")
    ]


    source_db_md5 = md5sum(db_path)
    plantacion = plantacion_from_rel(rel)
    periodo = guess_period(db_path.stem)

    for t in tables:
        try:
        
            if already_processed(source_db_md5, t):
                append_log(
                    timestamp=now_iso(), source_db=str(db_path),
                    source_db_md5=source_db_md5, tabla=t, out_file="",
                    out_format=OUT_FORMAT, out_hash_md5="", rows="",
                    plantacion=plantacion, periodo=periodo,
                    status="SKIP", message="Ya procesado (hash + tabla)"
                )
                continue

            df = pd.read_sql(f"SELECT * FROM [{t}]", conn)
            base = f"{db_path.stem}__{sanitize(t)}"

            if OUT_FORMAT == "parquet":
                out_path = out_dir / f"{base}.parquet"
                df.to_parquet(out_path, index=False)
            else:
                out_path = out_dir / f"{base}.csv"
                df.to_csv(out_path, index=False, encoding="utf-8", lineterminator="\n")

            out_hash = md5sum(out_path)

            meta = {
                "source": "SIP",
                "source_db": str(db_path),
                "source_db_md5": source_db_md5,
                "plantacion": plantacion,
                "tabla": t,
                "periodo": periodo,
                "extract_datetime": now_iso(),
                "row_count": int(len(df)),
                "columns": list(df.columns),
                "dtypes": {c: str(dt) for c, dt in df.dtypes.items()},
                "out_file": str(out_path),
                "out_format": OUT_FORMAT,
                "hash_md5": out_hash,
                "schema_version": "1.0"
            }
            write_metadata_json(out_path, meta)

            append_log(
                timestamp=meta["extract_datetime"], source_db=str(db_path),
                source_db_md5=source_db_md5, tabla=t, out_file=str(out_path),
                out_format=OUT_FORMAT, out_hash_md5=out_hash, rows=len(df),
                plantacion=plantacion, periodo=periodo,
                status="OK", message=""
            )

        except Exception as e:
            append_log(
                timestamp=now_iso(), source_db=str(db_path),
                source_db_md5=source_db_md5, tabla=t, out_file="",
                out_format=OUT_FORMAT, out_hash_md5="", rows="",
                plantacion=plantacion, periodo=periodo,
                status="ERROR", message=str(e)
            )
            print(f"ERROR exportando {db_path} [{t}]: {e}")

    conn.close()

def process_one(db: Path):
    """Procesa un Access respetando la subcarpeta de origen."""
    rel = db.parent.relative_to(SRC_ROOT)   # p.ej. 'yarima'/'avc'/'cucu'
    out_dir = LANDING / rel
    arc_dir = ARCHIVE / rel
    ensure_dir(out_dir); ensure_dir(arc_dir)

    if db.with_suffix(".laccdb").exists():
        print(f"SKIP (bloqueado): {db}")
        return

    export_db(db, out_dir, rel)

   
    target = unique_path(arc_dir / db.name)
    shutil.move(str(db), target)
    print(f"OK -> {db}  =>  {out_dir}  (archivado en {target})")

def main():
    init_log()
    files = list(SRC_ROOT.rglob("*.accdb")) + list(SRC_ROOT.rglob("*.mdb"))
    if not files:
        print(f"No hay .accdb/.mdb en {SRC_ROOT}")
        return

    for db in files:
        try:
            process_one(db)
        except Exception as e:
            print(f"ERROR {db}: {e}")

if __name__ == "__main__":
    main()
