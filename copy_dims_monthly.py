from pathlib import Path
import argparse, calendar, shutil, re


DIMS_DEFAULT = [
    "Cable_Via",
    "Densidades_Siembra",
    "Estaciones_Mete",
    "Grupos_Novedades_Nomina",
    "Lotes",
    "Maestro_trab",
    "Novedades_Nomina",
    "Predios",
    "Tipos_Cultivos",
    "Tipos_Fertilizantes",
    "Tipos_Riego",
    "Variedades",
]

def find_source_for_year(base: Path, company: str, dim: str, year: int) -> Path | None:
    """
    Busca el archivo anual fuente para una dimensión y año.
    Intenta el nombre canónico y luego hace un glob flexible.
    """
    root = base / company

    expected = root / f"BD_Exportada_1_1_{year}_A_31_12_{year}__{dim}.parquet"
    if expected.exists():
        return expected


    for pattern in [
        f"BD_Exportada_*_{year}*__{dim}.parquet",
        f"BD_Exportada_*_{year}*__{dim}.*",
    ]:
        candidates = sorted(root.glob(pattern))
        if candidates:
            return candidates[0]

    return None

def write_month_copies(src: Path, out_dir: Path, year: int, end_month: int = 12, overwrite: bool = False):
    """
    Crea 1 copia por mes (mismo contenido que src) en out_dir con el nombre mensual solicitado.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = src.suffix 
    dim = re.split(r"__", src.stem)[-1]

    for m in range(1, end_month + 1):
        last_day = calendar.monthrange(year, m)[1]
        dst_name = f"BD_Exportada_1_{m}_{year}_A_{last_day}_{m}_{year}__{dim}{ext}"
        dst = out_dir / dst_name

        if dst.exists() and not overwrite:
            print(f"saltado (ya existe): {dst.name}")
            continue

        shutil.copyfile(src, dst)
        print(f"copiado: {dst.name}")

def main():
    ap = argparse.ArgumentParser(description="Replica dimensiones anuales a copias mensuales por nombre.")
    ap.add_argument("-b", "--base", required=True, help="Carpeta base de 'landing' (p.ej. D:\\Access_database\\Ingesta\\landing)")
    ap.add_argument("-c", "--company", required=True, help="Empresa: avc | cucu | pdy")
    ap.add_argument("--start-year", type=int, default=2015)
    ap.add_argument("--end-year", type=int, default=2025)
    ap.add_argument("--end-month-final-year", type=int, default=9, help="Mes tope del último año (p.ej. 9 para 2025-09)")
    ap.add_argument("--overwrite", action="store_true", help="Sobrescribe si el archivo de salida ya existe.")
    ap.add_argument("--dims", nargs="*", default=DIMS_DEFAULT, help="Lista de dimensiones a procesar. Si no se indica, usa las de DIMS_DEFAULT.")
    args = ap.parse_args()

    base = Path(args.base)
    out_dir = base / args.company / "monthly_2"

    for dim in args.dims:
        print(f"\n== Dimensión: {dim} ==")
        for year in range(args.start_year, args.end_year + 1):
            end_month = args.end_month_final_year if year == args.end_year else 12
            src = find_source_for_year(base, args.company, dim, year)
            if not src:
                print(f"AVISO: no encontré archivo anual para {dim} {year} en {base / args.company}")
                continue
            write_month_copies(src, out_dir, year, end_month=end_month, overwrite=args.overwrite)

if __name__ == "__main__":
    main()
