# Muestra de los datos

Muestra pequeña del almacén `apd_dw` para que el repositorio incluya datos (los completos están en el release, ver el README principal). Es el mismo subconjunto que las tripletas del apartado 5: ayudas de **IA** de la **Comunitat Valenciana** (Alicante, Castellón y Valencia).

| Fichero | Qué es |
|---|---|
| `concesiones_ia_cv.csv` | Concesiones BDNS de convocatorias de IA, con su organización, órgano, convocatoria, importe, tramo (binning) y marcas de outlier (z-score e IQR) |
| `participaciones_ia_cv.csv` | Participaciones CORDIS en proyectos de IA, con su contribución de la UE |
| `provincias_cv.csv` | Las tres provincias con población (INE) y coordenadas y QID (Wikidata) |

CSV separado por `;`, UTF-8. Se regenera con `python scripts/exportar_muestra.py` (MySQL arrancado y `apd_dw` cargado); el script se niega a escribir si encuentra un NIF o NIE de persona física.

**Origen de los datos (BDNS):** Intervención General de la Administración del Estado. Extracción del 16/10 al 04/11/2026 (concesiones hasta el 15/10/2026). Las concesiones a personas físicas se han disociado (descartado).
**CORDIS:** © Unión Europea, reutilización según la Decisión 2011/833/UE. Descarga del 05/10/2026.
**INE:** padrón, tabla 2852. **Wikidata:** CC0.
