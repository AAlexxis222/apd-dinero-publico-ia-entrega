"""Load the downloaded BDNS pages (datos/bdns/concesiones/*/p*.jsonl.gz) into
MySQL staging (apd_staging.stg_bdns_concesion), untouched.

Why Python and not Pentaho (Apartado 4 allows it if justified):
  * ~5 M JSON lines in ~4,000 gzip files; the Pentaho JSON Input step evaluates
    JSONPath per row and is very slow at this volume.
  * Legal notice of BDNS: natural persons must never be stored. The downloader
    drops masked NIFs; this loader also drops the few unmasked personal NIFs
    (8 digits + letter, or X/Y/Z + 7 digits + letter) that slip through.
All cleaning and transformation is done afterwards in Pentaho.

Usage (from the repo root, with the repo's .env):
    python scripts/cargar_staging_bdns.py
"""
import gzip
import json
import re
import sys
import time
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]          # repo root (holds .env)
PAGES = ROOT / "datos" / "bdns" / "concesiones"
SQL_STAGING = ROOT / "almacen" / "01_staging.sql"
BATCH = 5000
PERSONAL_NIF = re.compile(r"^\s*(\d{8}[A-Z]|[XYZ]\d{7}[A-Z])\b")
COLS = ("id", "cod_concesion", "fecha_concesion", "beneficiario", "instrumento", "importe",
        "ayuda_equivalente", "numero_convocatoria", "id_convocatoria", "convocatoria",
        "nivel1", "nivel2", "nivel3", "fecha_alta", "fecha_extraccion", "fichero_origen")
INSERT = (f"INSERT INTO stg_bdns_concesion ({', '.join(COLS)}) "
          f"VALUES ({', '.join(['%s'] * len(COLS))})")


def read_env():
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def run_script(cur, path):
    """Execute a .sql file statement by statement (no stored procedures in it)."""
    sql = "\n".join(l for l in path.read_text(encoding="utf-8").splitlines()
                    if not l.lstrip().startswith("--"))
    for stmt in sql.split(";"):
        if stmt.strip():
            cur.execute(stmt)


def rows():
    """Yield (row tuple, dropped_flag) for every saved grant."""
    for marker in sorted(PAGES.glob("*/p*.json")):          # page finished = marker exists
        data = marker.with_suffix(".jsonl.gz")
        meta = json.loads(marker.read_text(encoding="utf-8"))
        extracted = meta["extraido"][:10]
        origin = f"{marker.parent.name}/{marker.stem}"
        if not data.exists():                                # page with 0 legal persons
            continue
        with gzip.open(data, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                if PERSONAL_NIF.match(r.get("beneficiario") or ""):
                    yield None, True
                    continue
                yield (r["id"], r["codConcesion"], r.get("fechaConcesion"), r.get("beneficiario"),
                       r.get("instrumento"), r.get("importe"), r.get("ayudaEquivalente"),
                       r.get("numeroConvocatoria"), r.get("idConvocatoria"), r.get("convocatoria"),
                       r.get("nivel1"), r.get("nivel2"), r.get("nivel3"), r.get("fechaAlta"),
                       extracted, origin), False


def main():
    env = read_env()
    con = pymysql.connect(host=env["MYSQL_HOST"], port=int(env["MYSQL_PORT"]),
                          user=env["MYSQL_USER"], password=env["MYSQL_PASSWORD"],
                          charset="utf8mb4", autocommit=False)
    cur = con.cursor()
    run_script(cur, SQL_STAGING)
    cur.execute("USE apd_staging")
    t0, loaded, dropped, batch = time.time(), 0, 0, []
    for row, is_person in rows():
        if is_person:
            dropped += 1
            continue
        batch.append(row)
        if len(batch) == BATCH:
            cur.executemany(INSERT, batch)
            con.commit()
            loaded += len(batch)
            batch.clear()
            if loaded % 500_000 == 0:
                print(f"  {loaded:,} rows ({time.time() - t0:.0f} s)", flush=True)
    if batch:
        cur.executemany(INSERT, batch)
        con.commit()
        loaded += len(batch)
    cur.execute("SELECT COUNT(*) FROM stg_bdns_concesion")
    in_db = cur.fetchone()[0]
    con.close()
    print(f"Staging loaded: {loaded:,} grants, {dropped} natural persons dropped, "
          f"{in_db:,} rows in apd_staging.stg_bdns_concesion ({time.time() - t0:.0f} s)")
    return 0 if in_db == loaded else 1


if __name__ == "__main__":
    sys.exit(main())
