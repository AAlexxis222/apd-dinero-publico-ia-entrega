"""Figure for the Apartado 4 defence: amount distribution and outliers (z-score vs IQR).

Reads apd_dw (credentials from .env through cargar_staging_bdns.read_env) and writes
docs/figuras/a4_outliers_boxplot.png. Boxes and whiskers are drawn on log10(amount),
the same scale ETL_INI_OUTLIERS_IQR uses, so the whiskers (1.5 IQR) match the rule.

    python scripts/a4_outliers_boxplot.py
"""
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pymysql
from matplotlib.lines import Line2D

from cargar_staging_bdns import ROOT, read_env

OUT = ROOT / "docs" / "figuras" / "a4_outliers_boxplot.png"
TOP_GROUPS = 6
# Validated categorical slots (dataviz reference palette, light mode) + distinct markers,
# so the class never depends on colour alone.
CLASSES = {"solo IQR": ("#257de0", "o"), "solo z-score": ("#f47230", "^"), "z-score e IQR": ("#00b894", "s")}

CONCESION_SQL = """
SELECT h.id_convocatoria AS grupo, c.id_conv_bdns, c.titulo, h.importe, h.es_outlier, h.es_outlier_iqr
FROM hecho_concesion h
JOIN dim_convocatoria c ON c.id_convocatoria = h.id_convocatoria
WHERE h.id_convocatoria IN (
  SELECT id_convocatoria FROM (SELECT id_convocatoria FROM aux_iqr_concesion ORDER BY n DESC LIMIT %s) t)
"""
PARTICIPACION_SQL = """
SELECT d.esquema AS grupo, p.contribucion_ue AS importe, 0 AS es_outlier, p.es_outlier_iqr
FROM hecho_participacion p
JOIN dim_proyecto d ON d.id_proyecto = p.id_proyecto
WHERE p.contribucion_ue > 0 AND d.esquema IN (
  SELECT esquema FROM (SELECT esquema FROM aux_iqr_participacion ORDER BY n DESC LIMIT %s) t)
"""


def query(sql, *args):
    env = read_env()
    con = pymysql.connect(host=env["MYSQL_HOST"], port=int(env["MYSQL_PORT"]), user=env["MYSQL_USER"],
                          password=env["MYSQL_PASSWORD"], database="apd_dw", autocommit=True)
    try:
        with con.cursor() as cur:
            cur.execute(sql, args)
            cols = [d[0] for d in cur.description]
            return pd.DataFrame(cur.fetchall(), columns=cols)
    finally:
        con.close()


def outlier_class(df):
    z, iqr = df.es_outlier == 1, df.es_outlier_iqr == 1
    return np.select([z & iqr, iqr, z], ["z-score e IQR", "solo IQR", "solo z-score"], default="")


def euro_ticks(ax):
    ax.set_yticks(list(range(-2, 9)))
    ax.set_yticklabels(["0,01 €", "0,1 €", "1 €", "10 €", "100 €", "1 k€", "10 k€", "100 k€", "1 M€", "10 M€", "100 M€"])


def panel(ax, df, labels, title):
    df = df.assign(log=np.log10(df.importe.astype(float)), clase=outlier_class(df))
    order = df.groupby("grupo").size().sort_values(ascending=False).index
    data = [df.loc[df.grupo == g, "log"] for g in order]
    ax.boxplot(data, whis=1.5, showfliers=False, widths=0.5, patch_artist=True,
               boxprops={"facecolor": "#eeeeee", "edgecolor": "#555555"},
               medianprops={"color": "#222222", "linewidth": 2},
               whiskerprops={"color": "#555555"}, capprops={"color": "#555555"})
    rng = np.random.default_rng(0)
    for i, g in enumerate(order, start=1):
        sub = df[(df.grupo == g) & (df.clase != "")]
        for name, (color, marker) in CLASSES.items():
            pts = sub[sub.clase == name]
            ax.scatter(i + rng.uniform(-0.18, 0.18, len(pts)), pts.log, s=10, c=color, marker=marker,
                       alpha=0.55, linewidths=0)
    ax.set_xticks(range(1, len(order) + 1))
    ax.set_xticklabels([f"{labels[g]}\n(n = {len(d):,})".replace(",", ".") for g, d in zip(order, data)], fontsize=8)
    euro_ticks(ax)
    ax.set_title(title, loc="left", fontsize=11)
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def main():
    conc = query(CONCESION_SQL, TOP_GROUPS)
    part = query(PARTICIPACION_SQL, TOP_GROUPS)
    extraction = query("SELECT MIN(fecha_extraccion) AS ini, MAX(fecha_extraccion) AS fin FROM hecho_concesion").iloc[0]
    conc_labels = {r.grupo: f"BDNS {r.id_conv_bdns}\n" + "\n".join(textwrap.wrap(textwrap.shorten(r.titulo, 44, placeholder="…"), 24)) for r in conc.drop_duplicates("grupo").itertuples()}
    part_labels = {g: g for g in part.grupo.unique()}

    fig, axes = plt.subplots(2, 1, figsize=(12, 10))
    panel(axes[0], conc, conc_labels, "Concesiones BDNS: importe por convocatoria (las 6 con más concesiones)")
    panel(axes[1], part, part_labels, "Participaciones CORDIS: contribución UE por esquema de financiación (en CORDIS solo se aplica IQR)")
    axes[0].set_ylabel("Importe (escala log)")
    axes[1].set_ylabel("Contribución UE (escala log)")
    handles = [Line2D([], [], linestyle="", marker=m, color=c, markersize=7, label=n) for n, (c, m) in CLASSES.items()]
    handles.append(Line2D([], [], color="#555555", label="caja Q1–Q3, bigotes 1,5·IQR sobre log(importe)"))
    fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False, fontsize=9)
    fig.text(0.01, 0.005,
             "Origen de los datos: Intervención General de la Administración del Estado (BDNS), extracción "
             f"{extraction.ini:%d/%m/%Y}-{extraction.fin:%d/%m/%Y}; CORDIS, Comisión Europea.\n"
             "Outliers marcados por ETL_INI_OUTLIERS_IQR (IQR) y ETL_INI_HECHO_CONCESION (z-score) en apd_dw.",
             fontsize=7.5, color="#444444")
    fig.tight_layout(rect=(0, 0.035, 1, 0.96))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=150)
    print(f"{OUT}: {len(conc)} concesiones y {len(part)} participaciones")


if __name__ == "__main__":
    main()
