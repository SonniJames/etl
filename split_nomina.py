from pathlib import Path
import re, calendar, argparse, pandas as pd

def read_any(path: Path) -> pd.DataFrame:
    ext = path.suffix.lower()
    if ext == ".parquet":
        return pd.read_parquet(path)
    if ext in (".csv", ".txt"):
        return pd.read_csv(path)
    if ext in (".xls", ".xlsx"):
        return pd.read_excel(path)
    raise ValueError(f"Extensión no soportada: {ext}")

def infer_year_from_filename(p: Path) -> int | None:
   
    m = re.search(r'_(\d{4})_', p.stem)
    return int(m.group(1)) if m else None

def write_monthlies_mes_only(df: pd.DataFrame, base: Path, company: str,
                             year: int, month_col="mes", overwrite=False):
    d = df.copy()

    d[month_col] = pd.to_numeric(d[month_col], errors="coerce")
    d = d[d[month_col].between(1,12)]

    out_dir = base / company / "monthly"
    out_dir.mkdir(parents=True, exist_ok=True)

    counts = d.groupby(d[month_col].astype(int)).size().sort_index()
    print("conteo por mes:", dict(counts))

    for m in range(1,13):
        df_mes = d[d[month_col].astype(int) == m]
        if df_mes.empty:
            continue
        last_day = calendar.monthrange(year, m)[1]
        fname = f"BD_Exportada_1_{m}_{year}_A_{last_day}_{m}_{year}__Nomina_Liquidada.parquet"
        path = out_dir / fname
        if path.exists() and not overwrite:
            print("saltado (ya existe):", path.name)
            continue
        df_mes.to_parquet(path, index=False, engine="pyarrow")
        print("escrito:", path.name, "| filas:", len(df_mes))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("-c", "--company", required=True)   
    ap.add_argument("-b", "--base", required=True)      
    ap.add_argument("--year", type=int, default=None)   
    ap.add_argument("--month-col", default="mes")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    src = Path(args.input)
    df = read_any(src)

    year = args.year or infer_year_from_filename(src)
    if year is None:

        if "Año" in df.columns and pd.Series(df["Año"]).nunique(dropna=True) == 1:
            year = int(pd.to_numeric(df["Año"], errors="coerce").dropna().iloc[0])
        else:
            raise ValueError("No pude inferir el año. Pásalo con --year.")

    write_monthlies_mes_only(df, Path(args.base), args.company,
                             year=year, month_col=args.month_col,
                             overwrite=args.overwrite)

if __name__ == "__main__":
    main()

