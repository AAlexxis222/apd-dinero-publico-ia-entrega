"""Export a small sample of apd_dw to datos_muestra/ (CSV), so the repo ships some data.

Sample = the same subset as the Apartado 5 triples: AI grants (BDNS) and AI participations
(CORDIS) of the Comunitat Valenciana, with their organisations, projects and provinces.
Natural persons never leave the warehouse: any personal NIF/NIE aborts the export.

Usage (from the repo root, MySQL running): python scripts/exportar_muestra.py
"""
from pathlib import Path

import pandas as pd
import pymysql

from cargar_staging_bdns import PERSONAL_NIF, read_env

OUT = Path(__file__).resolve().parent.parent / "datos_muestra"
PROVINCES = "('03', '12', '46')"  # Alicante, Castellon, Valencia

QUERIES = {
    "concesiones_ia_cv": f"""
        SELECT h.cod_concesion, f.fecha, o.clave_org, o.nombre AS organizacion, t.provincia,
               g.nivel1, g.nivel2, g.nivel3, c.titulo AS convocatoria, i.instrumento,
               h.importe, h.tramo_importe, h.es_outlier, h.es_outlier_iqr, h.fecha_extraccion
        FROM hecho_concesion h
        JOIN dim_convocatoria c USING (id_convocatoria) JOIN dim_territorio t USING (id_territorio)
        JOIN dim_fecha f USING (id_fecha) JOIN dim_organizacion o USING (id_organizacion)
        JOIN dim_organo g USING (id_organo) JOIN dim_instrumento i USING (id_instrumento)
        WHERE c.es_ia = 1 AND t.cod_provincia IN {PROVINCES} ORDER BY h.cod_concesion""",
    "participaciones_ia_cv": f"""
        SELECT p.id_cordis, p.acronimo, o.clave_org, o.nombre AS organizacion, t.provincia, h.rol,
               f.fecha AS fecha_inicio, h.contribucion_ue, h.contribucion_neta_ue, h.coste_total,
               h.tramo_contribucion, h.es_outlier_iqr, h.fecha_extraccion
        FROM hecho_participacion h
        JOIN dim_proyecto p USING (id_proyecto) JOIN dim_territorio t USING (id_territorio)
        JOIN dim_fecha f USING (id_fecha) JOIN dim_organizacion o USING (id_organizacion)
        WHERE p.es_ia = 1 AND t.cod_provincia IN {PROVINCES} ORDER BY p.id_cordis, o.clave_org""",
    "provincias_cv": f"SELECT * FROM dim_territorio WHERE cod_provincia IN {PROVINCES}",
}


def main():
    env = read_env()
    con = pymysql.connect(host=env["MYSQL_HOST"], port=int(env["MYSQL_PORT"]), user=env["MYSQL_USER"],
                          password=env["MYSQL_PASSWORD"], database="apd_dw")
    OUT.mkdir(exist_ok=True)
    with con, con.cursor() as cur:
        for name, sql in QUERIES.items():
            cur.execute(sql)
            df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
            text = df.to_csv(index=False, sep=";")
            if any(PERSONAL_NIF.match(tok) for tok in text.replace("\n", ";").split(";")):
                raise SystemExit(f"{name}: personal NIF/NIE found, export aborted")
            (OUT / f"{name}.csv").write_text(text, encoding="utf-8")
            print(f"{name}.csv: {len(df)} rows")


if __name__ == "__main__":
    main()
