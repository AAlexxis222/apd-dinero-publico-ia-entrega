-- =====================================================================
-- Checks of the loaded warehouse + one query per project question.
-- Run after JOB_INI_CARGA_COMPLETA. Shows that the design answers the
-- questions of Apartado 1 (and feeds the visualisations of Apartado 6).
-- =====================================================================
USE `apd_dw`;

-- 0. Row counts per table (same numbers the job writes in etl_log)
SELECT lote_carga, paso, filas, momento FROM etl_log ORDER BY id;

-- 0b. Referential integrity: facts whose province is unknown (row 99)
SELECT 'concesion' AS hecho, SUM(t.cod_provincia = '99') AS sin_provincia, COUNT(*) AS total
FROM hecho_concesion h JOIN dim_territorio t USING (id_territorio)
UNION ALL
SELECT 'participacion', SUM(t.cod_provincia = '99'), COUNT(*)
FROM hecho_participacion h JOIN dim_territorio t USING (id_territorio);

-- Q1. Public money for AI and digitalisation per year, national (BDNS) vs European (CORDIS)
SELECT f.anio, 'BDNS' AS fuente,
       SUM(CASE WHEN c.es_ia = 1 THEN h.importe ELSE 0 END)             AS euros_ia,
       SUM(CASE WHEN c.es_digitalizacion = 1 THEN h.importe ELSE 0 END) AS euros_digitalizacion,
       SUM(h.importe)                                                    AS euros_total
FROM hecho_concesion h
JOIN dim_fecha f USING (id_fecha)
JOIN dim_convocatoria c USING (id_convocatoria)
GROUP BY f.anio
UNION ALL
SELECT f.anio, 'CORDIS',
       SUM(CASE WHEN p.es_ia = 1 THEN h.contribucion_ue ELSE 0 END), NULL, SUM(h.contribucion_ue)
FROM hecho_participacion h
JOIN dim_fecha f USING (id_fecha)
JOIN dim_proyecto p USING (id_proyecto)
GROUP BY f.anio
ORDER BY anio, fuente;

-- Q2. AI money per inhabitant by autonomous community (drill-across through conformed dim_territorio)
SELECT t.ccaa,
       ROUND(SUM(COALESCE(x.euros_ia, 0)) / SUM(t.poblacion), 2) AS euros_ia_por_habitante
FROM dim_territorio t
LEFT JOIN (                       -- one row per province: national + European AI money
  SELECT id_territorio, SUM(euros) AS euros_ia FROM (
    SELECT h.id_territorio, h.importe AS euros
    FROM hecho_concesion h JOIN dim_convocatoria c USING (id_convocatoria) WHERE c.es_ia = 1
    UNION ALL
    SELECT h.id_territorio, h.contribucion_ue
    FROM hecho_participacion h JOIN dim_proyecto p USING (id_proyecto) WHERE p.es_ia = 1
  ) u GROUP BY id_territorio
) x USING (id_territorio)
WHERE t.cod_provincia <> '99'
GROUP BY t.ccaa
ORDER BY euros_ia_por_habitante DESC;

-- Q2b. Alicante: top organisations by AI money (national + European)
SELECT o.nombre, o.forma_juridica, SUM(x.euros) AS euros_ia
FROM (
  SELECT h.id_organizacion, h.importe AS euros
  FROM hecho_concesion h JOIN dim_convocatoria c USING (id_convocatoria)
  WHERE c.es_ia = 1
  UNION ALL
  SELECT h.id_organizacion, h.contribucion_ue
  FROM hecho_participacion h JOIN dim_proyecto p USING (id_proyecto)
  WHERE p.es_ia = 1
) x
JOIN dim_organizacion o USING (id_organizacion)
WHERE o.cod_provincia = '03'
GROUP BY o.id_organizacion, o.nombre, o.forma_juridica
ORDER BY euros_ia DESC
LIMIT 15;

-- Q3. Who receives European AI money: by organisation type and SME flag
SELECT o.tipo_cordis, o.es_pyme, COUNT(DISTINCT o.id_organizacion) AS organizaciones,
       ROUND(SUM(h.contribucion_ue) / 1e6, 1) AS millones_ue
FROM hecho_participacion h
JOIN dim_organizacion o USING (id_organizacion)
JOIN dim_proyecto p USING (id_proyecto)
WHERE p.es_ia = 1
GROUP BY o.tipo_cordis, o.es_pyme
ORDER BY millones_ue DESC;

-- Q4. Organisations funded by both sources (drill-across through conformed dim_organizacion)
SELECT o.nombre, o.nif,
       n.euros_nacionales, e.euros_europeos
FROM dim_organizacion o
JOIN (SELECT id_organizacion, SUM(importe) AS euros_nacionales FROM hecho_concesion GROUP BY id_organizacion) n
  USING (id_organizacion)
JOIN (SELECT id_organizacion, SUM(contribucion_ue) AS euros_europeos FROM hecho_participacion GROUP BY id_organizacion) e
  USING (id_organizacion)
ORDER BY n.euros_nacionales + e.euros_europeos DESC
LIMIT 20;

-- Data-quality figures for the report (Apartado 4)
SELECT 'organizaciones con NIF valido' AS metrica, ROUND(100 * AVG(nif_valido), 2) AS porcentaje FROM dim_organizacion
UNION ALL
SELECT 'concesiones marcadas outlier', ROUND(100 * AVG(es_outlier), 2) FROM hecho_concesion
UNION ALL
SELECT 'organizaciones con provincia conocida', ROUND(100 * AVG(cod_provincia <> '99'), 2) FROM dim_organizacion;

-- ---------------------------------------------------------------------
-- Queries added for Apartado 6 (visualisations). Notebook:
-- notebooks/apartado6_visualizaciones.ipynb reads them from here by tag.
-- ---------------------------------------------------------------------

-- Q2p. AI money per inhabitant BY PROVINCE (map of Apartado 6). Same logic as Q2 but one row per
-- province and with the national (BDNS) and European (CORDIS) layers kept apart. Province 99
-- (unknown) is kept on purpose: it has no population, so its per-inhabitant figures are NULL and
-- its euros are reported next to the map instead of being dropped silently.
SELECT t.cod_provincia, t.provincia, t.ccaa, t.poblacion, t.latitud, t.longitud,
       COALESCE(b.euros, 0)                      AS euros_ia_bdns,
       COALESCE(c.euros, 0)                      AS euros_ia_cordis,
       COALESCE(b.euros, 0) + COALESCE(c.euros, 0) AS euros_ia_total,
       ROUND(COALESCE(b.euros, 0) / t.poblacion, 2)                         AS eur_hab_bdns,
       ROUND(COALESCE(c.euros, 0) / t.poblacion, 2)                         AS eur_hab_cordis,
       ROUND((COALESCE(b.euros, 0) + COALESCE(c.euros, 0)) / t.poblacion, 2) AS eur_hab_total
FROM dim_territorio t
LEFT JOIN (SELECT h.id_territorio, SUM(h.importe) AS euros
           FROM hecho_concesion h JOIN dim_convocatoria cv USING (id_convocatoria)
           WHERE cv.es_ia = 1 GROUP BY h.id_territorio) b USING (id_territorio)
LEFT JOIN (SELECT h.id_territorio, SUM(h.contribucion_ue) AS euros
           FROM hecho_participacion h JOIN dim_proyecto p USING (id_proyecto)
           WHERE p.es_ia = 1 GROUP BY h.id_territorio) c USING (id_territorio)
ORDER BY t.cod_provincia;

-- Q5. Coverage of each source: first and last date of the facts and extraction dates (for the
-- methodological note and the mandatory BDNS citation of the figures)
SELECT 'BDNS' AS fuente, MIN(f.fecha) AS primer_dia, MAX(f.fecha) AS ultimo_dia,
       MIN(h.fecha_extraccion) AS extraccion_desde, MAX(h.fecha_extraccion) AS extraccion_hasta
FROM hecho_concesion h JOIN dim_fecha f USING (id_fecha)
UNION ALL
SELECT 'CORDIS', MIN(f.fecha), MAX(f.fecha), MIN(h.fecha_extraccion), MAX(h.fecha_extraccion)
FROM hecho_participacion h JOIN dim_fecha f USING (id_fecha);

-- Q6. Concentration of the national AI money: the five biggest AI calls and their share
SELECT c.numero_convocatoria, LEFT(c.titulo, 90) AS titulo, COUNT(*) AS concesiones,
       ROUND(SUM(h.importe) / 1e6, 1) AS millones,
       ROUND(100 * SUM(h.importe) / SUM(SUM(h.importe)) OVER (), 1) AS pct_del_total_ia
FROM hecho_concesion h JOIN dim_convocatoria c USING (id_convocatoria)
WHERE c.es_ia = 1
GROUP BY c.id_convocatoria, c.numero_convocatoria, c.titulo
ORDER BY SUM(h.importe) DESC
LIMIT 5;
