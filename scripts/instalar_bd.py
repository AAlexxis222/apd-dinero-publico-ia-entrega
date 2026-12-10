"""Database steps of instalar.ps1 (run from the repo root, needs .env).

    python scripts/instalar_bd.py staging     # apd_staging from datos/bdns (skips if already loaded)
    python scripts/instalar_bd.py almacen     # apd_dw from datos/apd_dw.sql.gz (skips if already loaded)
    python scripts/instalar_bd.py comprobar   # row counts against the reference load of 04/11/2026

Add --forzar to staging/almacen to reload even if the counts already match.
"""
import gzip
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pymysql

import cargar_staging_bdns
from cargar_staging_bdns import ROOT, read_env
from empaquetar_datos import find_mysql_tool

# Reference full load (JOB_INI_CARGA_COMPLETA, 04/11/2026). A different count means a broken install.
EXPECTED = {
    "apd_staging.stg_bdns_concesion": 4_939_686,
    "apd_dw.hecho_concesion": 4_939_676,
    # Full load of 26/11/2026: the natural-person filter in CORDIS removed 23 participations
    # and 8 organisations (35_045 -> 35_022, 779_980 -> 779_972).
    "apd_dw.hecho_participacion": 35_022,
    "apd_dw.dim_organizacion": 779_972,
    "apd_dw.dim_convocatoria": 215_882,
    "apd_dw.dim_proyecto": 59_343,
    "apd_dw.dim_territorio": 53,
}
# Apartado 4 enrichment and outlier marks: (query, expected value) on the same reference data.
CHECKS = {
    "provincias con latitud/longitud y QID de Wikidata": (
        "SELECT COUNT(*) FROM apd_dw.dim_territorio"
        " WHERE latitud IS NOT NULL AND longitud IS NOT NULL AND wikidata_qid IS NOT NULL", 52),
    "concesiones marcadas como outlier IQR": ("SELECT SUM(es_outlier_iqr) FROM apd_dw.hecho_concesion", 115_888),
    # 1_145 -> 1_144 on 26/11/2026: one of the 23 excluded rows was an IQR outlier.
    "participaciones marcadas como outlier IQR": ("SELECT SUM(es_outlier_iqr) FROM apd_dw.hecho_participacion", 1_144),
}
DUMP = ROOT / "datos" / "apd_dw.sql.gz"


def scalar(sql):
    env = read_env()
    con = pymysql.connect(host=env["MYSQL_HOST"], port=int(env["MYSQL_PORT"]),
                          user=env["MYSQL_USER"], password=env["MYSQL_PASSWORD"])
    try:
        with con.cursor() as cur:
            cur.execute(sql)
            return cur.fetchone()[0]
    except pymysql.err.MySQLError as exc:
        if exc.args[0] in (1049, 1146, 1054):        # unknown schema / table / column: not loaded yet
            return None
        raise
    finally:
        con.close()


def count(table):
    return scalar(f"SELECT COUNT(*) FROM {table}")


def loaded(tables):
    return all(count(t) == EXPECTED[t] for t in tables)


def staging(force):
    if not force and loaded(["apd_staging.stg_bdns_concesion"]):
        print("apd_staging ya cargado, se salta (usa --forzar para recargar)")
        return 0
    return cargar_staging_bdns.main()


def almacen(force):
    dw = [t for t in EXPECTED if t.startswith("apd_dw.")]
    if not force and loaded(dw):
        print("apd_dw ya cargado, se salta (usa --forzar para recargar)")
        return 0
    env = read_env()
    with tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False) as cnf:
        cnf.write(f"[client]\nhost={env['MYSQL_HOST']}\nport={env['MYSQL_PORT']}\n"
                  f"user={env['MYSQL_USER']}\npassword={env['MYSQL_PASSWORD']}\n")
    try:
        print(f"Importando {DUMP.name} en MySQL (unos minutos)...", flush=True)
        p = subprocess.Popen([find_mysql_tool("mysql"), f"--defaults-extra-file={cnf.name}",
                              "--default-character-set=utf8mb4"], stdin=subprocess.PIPE)
        with gzip.open(DUMP, "rb") as gz:
            shutil.copyfileobj(gz, p.stdin)
        p.stdin.close()
        return p.wait()
    finally:
        Path(cnf.name).unlink()


def comprobar():
    results = [(table, count(table), want) for table, want in EXPECTED.items()]
    results += [(name, scalar(sql), want) for name, (sql, want) in CHECKS.items()]
    bad = 0
    for name, got, want in results:
        ok = got == want
        bad += not ok
        print(f"{'OK   ' if ok else 'FALLO'} {name}: {got if got is not None else 'no existe'}"
              f" (esperado {want:,})".replace(",", "."))
    return 1 if bad else 0


def main():
    args = sys.argv[1:]
    force = "--forzar" in args
    cmd = next((a for a in args if not a.startswith("--")), None)
    steps = {"staging": lambda: staging(force), "almacen": lambda: almacen(force), "comprobar": comprobar}
    if cmd not in steps:
        sys.exit(__doc__)
    return steps[cmd]()


if __name__ == "__main__":
    sys.exit(main())
