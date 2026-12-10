# Apartado 4 · Limpiar, transformar y normalizar con Pentaho

> Proyecto APD 2026-27 · Estado a 04/11/2026 (21:11), con Pentaho PDI 9.4 (Kitchen) contra MySQL 8.4:
> ✅ **El job `JOB_INI_CARGA_COMPLETA` se ha ejecutado de principio a fin** con todos los datos, en **42 min 38 s** (staging 15 min, dimensiones 7 min, hechos 20 min):
>
> | Tabla | Filas |
> |---|---:|
> | `apd_staging.stg_bdns_concesion` | 4.939.686 (se descartan 78 personas físicas) |
> | `hecho_concesion` | **4.939.676** (se quitan 10 duplicados, **0 rechazos**) |
> | `hecho_participacion` | **35.045** |
> | `dim_organizacion` | 779.980 |
>
> El resto de conteos se registra en la tabla `etl_log` en cada carga.
>
> **Actualización 26/11/2026:** enriquecimiento con latitud, longitud y QID de **Wikidata**, outliers con **IQR** además del z-score y **Data validator** también en `HECHO_PARTICIPACION` y en las dimensiones. Todo está explicado en la sección [Ampliación del 26/11/2026](#ampliación-del-26112026-wikidata-iqr-y-validación). Las piezas nuevas se probaron primero con Pan y con un job de prueba que contiene solo las entradas nuevas. Después se ejecutó el **job completo** con Kitchen el 26/11/2026 (20 min 46 s y 0 líneas ERROR, `etl/logs/JOB_INI_CARGA_COMPLETA_entrega.log`) y `python scripts/instalar_bd.py comprobar` dio OK en sus 10 comprobaciones. El 09/12/2026 las 14 transformaciones y el job se abrieron en Spoon, se recolocaron, se les añadió una nota que explica cada una y se guardaron; después se repitió el job completo (29 min 49 s, 0 errores, `etl/logs/JOB_INI_CARGA_COMPLETA_spoon.log`) y `comprobar` volvió a dar 10 de 10 con los mismos conteos.

## Cómo se ejecuta

1. **Una sola vez** (lo hace `instalar.ps1`): crear `C:\Users\<usuario>\.kettle\kettle.properties` con estas variables. Los valores salen del `.env` del repo; ninguno de los dos ficheros se sube a GitHub:
   ```
   APD_DB_HOST=127.0.0.1
   APD_DB_PORT=3306
   APD_DB_USER=root
   APD_DB_PASSWORD=...
   APD_PYTHON=C:/Users/<usuario>/miniconda3/envs/apd/python.exe
   ```
   Las conexiones de Pentaho usan `${APD_DB_...}`, así que **ningún `.ktr` lleva la contraseña**.
2. **En Spoon:** abrir `etl/JOB_INI_CARGA_COMPLETA.kjb` y ejecutar. Para recargar también el staging desde los ficheros de la BDNS, se pone el parámetro `CARGAR_STAGING = S`.
3. **Desde la consola:**
   ```
   Kitchen.bat "-file:...\PROYECTO\etl\JOB_INI_CARGA_COMPLETA.kjb" "-param:CARGAR_STAGING=S" "-param:LOTE_CARGA=CARGA_INICIAL"
   ```
   Hay que poner **entre comillas** cada `-param:X=Y`: en `cmd` el signo `=` separa argumentos.

Requisitos: Pentaho PDI CE 9.4 con `mysql-connector-j-8.4.0.jar` copiado en `data-integration/lib/`.

## El flujo de trabajo (job)

`JOB_INI_CARGA_COMPLETA.kjb`:

```
START → Crear almacen (02_almacen.sql) → ¿Recargar staging? ─S→ Cargar staging BDNS (Python) ─┐
                                              └─N──────────────────────────────────────────────┤
        ┌───────────────────────────────────────────────────────────────────────────────────────┘
        └→ Servicio web INE ─(si falla: aviso y se usa la caché)→ Servicio web Wikidata ─(si falla: aviso y se usa la caché)
           → DIM_FECHA → DIM_TERRITORIO → DIM_TERRITORIO_GEO (latitud, longitud, QID) → DIM_ORGANO
           → DIM_INSTRUMENTO → DIM_CONVOCATORIA → DIM_PROYECTO → DIM_ORGANIZACION
           → HECHO_CONCESION → HECHO_PARTICIPACION → OUTLIERS_IQR (límites) → Marcar outliers IQR (SQL)
           → VALIDAR_DIMENSIONES → Registrar conteos en etl_log → Validar (hay hechos) → Carga correcta
   Si falla cualquier paso → Abortar carga
```

- Primero las **dimensiones** y después los **hechos**, porque los hechos buscan las claves subrogadas en las dimensiones.
- **Estrategia de carga** (Tema 4/5): carga inicial completa (el almacén se recrea en cada ejecución) y acumulación simple.
- Cada fila de hecho lleva el `lote_carga` (parámetro del job) y la `fecha_extraccion`. Así se cumple el **linaje** que piden el aviso legal de la BDNS y FAIR-R.
- Los nombres siguen el caso práctico del Tema 4: `ETL_INI_{DIM_x|HECHO_x|función}` y `JOB_INI_{proceso}`.

## Fuentes conectadas (tarea 1)

| Tipo de fuente | Paso de Pentaho | Dónde |
|---|---|---|
| **Base de datos** | Table input (MySQL `apd_staging`) | Concesiones de la BDNS en bruto |
| **Ficheros** | CSV file input (×2, una por programa) | `project.csv`, `organization.csv` y `euroSciVoc.csv` de CORDIS H2020 y Horizon Europe |
| **Ficheros de referencia** | CSV file input | `ref/ref_provincias.csv`, `ref/ref_nuts3_provincia.csv`, `ref/ref_cif_provincia.csv` |
| **Servicio web** | REST client + JSON input | API del INE, tabla 2852: población por provincia → `ETL_INI_WS_INE_POBLACION` |
| **Servicio web (repositorio externo)** | REST client (SPARQL) + JSON input | Wikidata: coordenadas e ítem de cada provincia → `ETL_INI_WS_WIKIDATA_TERRITORIO` |
| **Fusión de fuentes** | Merge join (FULL OUTER) por NIF | Beneficiarios de la BDNS + participantes de CORDIS → `dim_organizacion` |

## Tareas obligatorias: paso de Pentaho y caso real

| Tarea | Transformación · paso | Caso real de nuestros datos |
|---|---|---|
| **Seleccionar campos** | Select values (7 de las 14 transformaciones) | Solo se cargan las columnas del diseño lógico |
| **Filtrar filas** | Filter rows · *Solo organizaciones de España* | CORDIS: de 327.201 participaciones, 35.083 son españolas |
| **Ordenar** | Sort rows | Por NIF y frecuencia antes de agrupar; por proyecto antes del Group by |
| **Corregir errores** | Replace in string · *Coma decimal a punto* | Importes de CORDIS con coma decimal (`"2073781,25"`) |
| | Replace in string (regex `\s+`) · *Saltos de línea y espacios* | Nombres de beneficiarios con saltos de línea dentro (`"GB607606448 \n UNIVERSITY OF SAINT ANDREWS"`) |
| | String operations (trim) | `instrumento` con un espacio al final en 4,73 M concesiones (4.728.238; `docs/calidad_datos.md`) (`"SUBVENCIÓN y ENTREGA DINERARIA SIN CONTRAPRESTACIÓN "`) |
| **Valores que faltan** | If field value is null · *Importes vacíos = 0* | `ecContribution` vacío en 1.767 participaciones de Horizon Europe: son exactamente los **associatedPartner**, que no reciben fondos UE, así que 0 es el valor correcto |
| | Formula · *nivel3 vacío = nivel2* | 15.024 concesiones sin nivel3 (`docs/calidad_datos.md`): todas tienen nivel1 = OTROS (jerarquía asimétrica) |
| | Formula · *Fecha inicio vacía = fecha de firma* | 12 proyectos de H2020 sin `startDate`: se usa `ecSignatureDate` |
| | Fila "provincia desconocida" (99) | Organizaciones sin NUTS3 y sin un CIF válido |
| **Redundancia** | Group by · *Un nombre por NIF* | Un mismo NIF con varias grafías: se queda la más frecuente (`Q0332001G`: "UNIVERSIDAD DE ALICANTE" / "UNIVERSITAT D'ALACANT") |
| | Unique rows | Órganos e instrumentos repetidos tras limpiar los espacios |
| | Table input `ORDER BY id, fecha_extraccion DESC` + Unique rows · *Quitar concesiones duplicadas* | **10 concesiones aparecen dos veces** con datos distintos: la BDNS las corrigió entre las dos sesiones de descarga (p. ej. una de 30/03/2023 por 34.899,06 € reaparece el 07/10/2026 con 1.542,73 € y fecha de alta 16/10/2026). Se queda la de la extracción más reciente, que es la versión corregida. El staging guarda las dos (datos en bruto) |
| | Memory group by · *Duplicados: sumar por proyecto, organización y rol* | 38 participaciones duplicadas en CORDIS → 35.045 hechos |
| **Feature engineering: splitting** | Regex evaluation · *Separar NIF y nombre* | `"B95640553 VIAVANCE BIENESTAR Y DESARROLLO SL"` → NIF + nombre |
| | Split fields | `geolocation "39.50,-0.40"` → latitud y longitud · serie del INE `"Alicante/Alacant. Total. Total habitantes. Personas."` → provincia y sexo |
| **Feature engineering: derivar** | Value mapper | Letra del NIF → **forma jurídica** (A sociedad anónima, B limitada, G asociación, Q organismo público…) |
| | Stream lookup con `ref_cif_provincia.csv` | Dígitos 2-3 del CIF → **provincia de registro**. La tabla oficial se ha ampliado con prefijos comprobados contra CORDIS: 53 y 54 → Alicante (89-93% de coincidencia) |
| **One-hot encoding** | Formula · *One-hot de nivel1* | `es_estado`, `es_autonomica`, `es_local` y `es_otros` en `dim_organo` (un CHECK garantiza que suman 1). Es la técnica del Tema 6 parte 3 (p.9); el profesor la enseña con *Row denormaliser* (p.20), que gira **varias filas por clave** a columnas. Aquí ya hay una fila por órgano y solo 4 categorías fijas, así que un `IF` por categoría da las mismas columnas (0/1 en lugar de Y/N) sin ordenar ni agrupar |
| **Binning** | Number range | `tramo_importe` (<3k, 3k-12k, 12k-100k, 100k-1M, ≥1M) y `tramo_contribucion` |
| **Etiquetado (Tema 4)** | Regex evaluation | `es_ia` y `es_digitalizacion` en las convocatorias por su título (castellano, catalán y euskera). En CORDIS, `es_ia` sale de EuroSciVoc ("artificial intelligence") |
| **Enriquecer** | REST client + Stream lookup | Población del INE por provincia → euros por habitante (pregunta 2) |
| | Stream lookup + Split fields | Latitud y longitud de las organizaciones a partir de CORDIS |
| | REST client (SPARQL) + Regex evaluation + Update | Latitud, longitud y QID de Wikidata de las 52 provincias en `dim_territorio` (ver la ampliación) |
| **Outliers** | Table input (media y desviación por convocatoria) + Formula | `es_outlier = 1` si \|z\| > 3 **dentro de su convocatoria** (con al menos 30 concesiones). Se marca y no se borra, porque es dinero real. Carga completa: **61.168 outliers (1,24%)** |
| | Group by (Percentil) + Formula + SQL del job | `es_outlier_iqr` con la regla Q1 − 1,5·IQR / Q3 + 1,5·IQR en concesiones (115.888) y participaciones (1.144 tras la recarga del 26/11). Ver la ampliación |
| **Validar** | Modified JavaScript | **Dígito de control del CIF** → `nif_valido` |
| | Data validator + manejo de errores del paso | Importe > 0 y todas las claves encontradas. Lo que no cumple va a `logs/rechazos_concesion.csv` con el motivo |
| | Data validator (×6) | También en `HECHO_PARTICIPACION` y en cinco dimensiones (`ETL_INI_VALIDAR_DIMENSIONES`). Ver la ampliación |
| **Disociación (aviso legal)** | Python (staging) | Se descartan los NIF personales sin enmascarar que se colaron en la BDNS (78 casos en la carga completa) |
| | Filter rows · *Excluir personas fisicas (NIF personal)* | En CORDIS, 8 participantes con NIF de persona (23 participaciones). Corrección del 26/11/2026, ver la ampliación |

## Uso de Python, justificado

El enunciado permite Python si se explica por qué. Lo usamos en dos sitios:

1. **Extracción de la BDNS** (`scripts/descargar.py`):
   - Son 30,2 M de concesiones repartidas en 4.266 páginas de una API que corta las ráfagas (`ERR_MANTENIMIENTO_BBDD`, HTTP 429).
   - Hacen falta reintentos con espera creciente y poder reanudar si se corta (en octubre se cortó al 33% y siguió por donde iba).
   - Las personas físicas se descartan en memoria, antes de escribir nada en disco.
2. **Carga del staging** (`scripts/cargar_staging_bdns.py`):
   - Vuelca los 4,9 M de líneas JSON (en 4.266 ficheros gzip) **sin transformarlas** a `apd_staging`. Toda la limpieza se hace después en Pentaho.
   - El paso JSON input de Pentaho evalúa JSONPath fila a fila y a este volumen es muy lento.
   - El job lo lanza con un paso *Shell*, así que forma parte del mismo flujo de trabajo.

## Errores encontrados al probar (y cómo se resolvieron)

Para contarlo en la memoria y en la defensa:

- **Colación de MySQL frente a Java.**
  - `SELECT DISTINCT` en MySQL (`utf8mb4_0900_ai_ci`) no distingue mayúsculas ni tildes, pero el Stream lookup de Pentaho sí.
  - Por eso 2.268 concesiones de ayuntamientos valencianos no encontraban su órgano.
  - Solución: buscar el órgano con un **Database lookup con caché**, que compara con la misma regla que MySQL.
- **Concesiones duplicadas en la fuente.** La primera ejecución completa del job abortó (por la ruta *Abortar carga*, como está diseñado) por `Duplicate entry '88585117'` en el staging. Solución: el staging admite duplicados y Pentaho los elimina (ver la tabla).
- **El paso SQL del job no hacía nada.** El paso *Crear almacen* daba éxito sin crear ninguna tabla, y en `etl_log` aparecía el texto `${LOTE_CARGA}` en vez de su valor. **Causa:** el paso *SQL* guarda sus opciones como `T`/`F`, y no como `Y`/`N` como el resto de pasos. Con `Y`, Pentaho entendía "no leer el fichero" y "no sustituir variables", así que ejecutaba una SQL vacía. Se encontró con un job mínimo de prueba y se corrigió a `T`. Ahora el paso lee `almacen/02_almacen.sql` (un único original).
- **Separador decimal del validador.** Con la configuración regional española, "0.01" se leía como 1 y se rechazaban importes de 0,01 a 0,99 € que eran válidos. Se fija el símbolo decimal a ".".


## Ampliación del 26/11/2026: Wikidata, IQR y validación

Origen de los datos de la BDNS: Intervención General de la Administración del Estado, extracción del 16/10/2026 al 04/11/2026 (`MIN`/`MAX` de `hecho_concesion.fecha_extraccion`). CORDIS: Comisión Europea.

### Requisitos de Moodle → dónde se cumplen

| Requisito (Moodle, 22/10) | Transformación · paso | Evidencia | Teoría |
|---|---|---|---|
| Conectar con un **servicio web** | `ETL_INI_WS_WIKIDATA_TERRITORIO` · *SPARQL Wikidata provincias* (REST client con cabeceras `User-Agent` y `Accept`) | 52 filas leídas, `logs/ETL_INI_WS_WIKIDATA_TERRITORIO.log` | Tema 8 p.19-24 (SPARQL sobre Wikidata, `VALUES` en p.24) |
| **Enriquecer** con un repositorio externo (latitud y longitud) | `ETL_INI_DIM_TERRITORIO_GEO` · *Actualizar dim_territorio* (paso Update por `cod_provincia`) | 52 de 53 provincias con latitud, longitud y QID (la 99 "desconocida" queda en NULL); `U=52` en `logs/ETL_INI_DIM_TERRITORIO_GEO.log` | Tema 6 p4 p.24 (tablas de referencia tomadas de Wikidata o Geonames) |
| **Filtrar filas** | *HTTP 200*, *Solo filas bien formadas*, *Grupos con 30 filas e IQR mayor que 0* | 13.356 de 215.882 convocatorias pasan el filtro del IQR (`logs/ETL_INI_OUTLIERS_IQR.log`) | Tema 5 |
| **Ordenar** | *Ordenar por provincia* (Sort rows); `ORDER BY` en el Table input antes del Group by | logs de las dos transformaciones | Tema 5 |
| **Seleccionar campos** | *Campos y tipos* (Select values) | caché con 4 columnas | Tema 5 |
| **Redundancia** | *Un item por provincia (redundancia)* (Unique rows con rechazo de duplicados a `logs/rechazos_wikidata.csv`) | 0 duplicados: 52 códigos INE distintos, 52 ítems | Tema 6 p2 |
| **Nuevas características: splitting** | *Separar coordenadas (splitting)*: `Point(-0.5 38.5)` → longitud y latitud; *QID desde la URI (splitting)*: `http://www.wikidata.org/entity/Q54936` → `Q54936` | caché `cache/wikidata_provincias.csv` | Tema 6 p3 p.9 |
| **Outliers** | `ETL_INI_OUTLIERS_IQR` (Formula *Logaritmo*, Group by *Percentil 25 y 75*, Formula *Limites*) + entrada SQL del job *Outliers: marcar IQR en los hechos* | 115.888 concesiones y 1.144 participaciones marcadas (tabla `etl_log`, lote `CARGA_INICIAL`, job completo del 26/11) | Tema 6 p4 p.7-14 |
| **Validar** | *Validar datos* en `ETL_INI_HECHO_PARTICIPACION`; `ETL_INI_VALIDAR_DIMENSIONES` (5 Data validator) | 0 rechazos en participaciones (35.045 filas cargadas), 218 en `dim_organizacion`, 0 en el resto | Tema 6 p4 p.21-32 |
| **Job** que gestiona transformaciones y carga | `JOB_INI_CARGA_COMPLETA`: 6 entradas nuevas | job de prueba con solo las entradas nuevas: correcto en 108 s (`logs/JOB_INI_CARGA_COMPLETA_prueba_apartado4.log`) | Tema 7 p1 |

### 1. Enriquecimiento con latitud y longitud (Wikidata)

```
URL servicio Wikidata → SPARQL Wikidata provincias → HTTP 200 ─no→ Abortar si el servicio falla
  → Leer JSON → Separar coordenadas (splitting) → QID desde la URI (splitting) → Solo filas bien formadas
  → Ordenar por provincia → Un item por provincia (redundancia) → Campos y tipos → cache/wikidata_provincias.csv
cache/wikidata_provincias.csv → Actualizar dim_territorio (Update por cod_provincia)
```

- **La consulta** busca cada provincia por su código INE (propiedad P772, 2 cifras) y toma su coordenada (P625). Baleares, Ceuta y Melilla no tienen P772 de 2 cifras en Wikidata y se añaden con `VALUES` (Q5765 = 07, Q5823 = 51, Q5831 = 52). Devuelve 52 códigos distintos, ninguno con dos ítems.
- **Por qué enlazar por el código INE y no por el nombre:** el nombre cambia según la lengua ("Alicante/Alacant", "Illes Balears"); el código es único y es la clave natural de `dim_territorio` (requisito de tabla de referencia: cada valor de origen tiene un único valor normalizado, Tema 6 p4 p.27).
- **Por qué un paso Update y no recargar la dimensión:** `dim_territorio` ya existe y los hechos apuntan a su clave subrogada. Actualizar 52 filas por `cod_provincia` no cambia ninguna clave, así que no hay que recargar los 4,9 M de hechos ni tocar `ETL_INI_DIM_TERRITORIO`. Si una provincia de la caché no existiera en la tabla, el Update falla (no la inserta a medias).
- **Si Wikidata no responde:** el paso REST falla o el filtro *HTTP 200* manda la fila al paso *Abortar*, la transformación termina con error, el job escribe *Aviso: se usa la cache de Wikidata* y sigue con la caché anterior. Se ha probado con una URL inválida: el aviso sale, la caché queda idéntica (mismo MD5) y la dimensión se actualiza igual.
- **La caché solo se reescribe cuando llegan filas** (*Do not create file at start* = sí en la Salida de fichero). Con el valor por defecto, Pentaho vacía el fichero al arrancar y un fallo del servicio borraría la caché. **El mismo fallo estaba en `ETL_INI_WS_INE_POBLACION`** y se ha corregido igual (una sola opción; la caché del INE sale idéntica tras ejecutarla).
- **Plausibilidad comprobada con SQL:** latitud de 28,17 (Santa Cruz de Tenerife) a 43,37 (A Coruña), longitud de -17,33 a 3,00 (Baleares). Las 50 provincias no canarias (incluidas Baleares, Ceuta y Melilla) caen en lat 35-44 / lon -9,5 a 4,5; las dos canarias en lat 27,5-29,5 / lon -18,5 a -13. Ninguna fuera.
- **Limitación honesta:** P625 es un punto representativo de la provincia (en Alicante, 38,5 / -0,5), no su centroide geométrico exacto. Para un mapa de burbujas por provincia basta; para geometría haría falta el polígono (fuera del alcance).
- El QID (`wikidata_qid`) lo usa el Apartado 5 para `owl:sameAs` y las coordenadas el Apartado 6 para el mapa.

### 2. Outliers con IQR además del z-score

**Cómo se calcula (en Pentaho, `ETL_INI_OUTLIERS_IQR`, 31 s):**

1. *Importes de concesiones* (Table input, `ORDER BY id_convocatoria`): el Group by de Pentaho necesita la entrada ordenada y ordenar 4,9 M de filas lo hace mejor MySQL.
2. *Logaritmo (transformar)*: `ln(importe)`.
3. *Cuartiles por convocatoria* (Group by con agregación **Percentil** 25 y 75, y número de filas).
4. *Rango intercuartílico*: IQR = Q3 − Q1.
5. *Grupos con 30 filas e IQR mayor que 0* (Filter rows).
6. *Límites*: límite inferior = e^(Q1 − 1,5·IQR) y superior = e^(Q3 + 1,5·IQR), guardados en euros en `aux_iqr_concesion`.
7. La misma rama para CORDIS, con `contribucion_ue > 0` agrupada por **esquema de financiación** (`fundingScheme`), a `aux_iqr_participacion`.

Después, la entrada SQL del job *Outliers: marcar IQR en los hechos* hace un `UPDATE … LEFT JOIN` que pone `es_outlier_iqr` a 1 o 0 en las dos tablas de hechos (39 s) y escribe los conteos en `etl_log`.

**Decisiones y por qué:**

| Decisión | Por qué | Teoría |
|---|---|---|
| Regla IQR de clase: Q1 − 1,5·IQR y Q3 + 1,5·IQR | Es el método estadístico robusto del tema: los cuartiles no se mueven por los propios valores extremos, a diferencia de la media y la desviación del z-score | Tema 6 p4 p.11-12 y p.14 |
| Calcular los cuartiles sobre **ln(importe)** y no sobre el importe | Los importes tienen una cola muy larga a la derecha (de 0,01 € a decenas de millones). En escala lineal el límite inferior sale negativo en 10.297 de las 13.356 convocatorias evaluadas (77%, calculado con los cuartiles de `aux_iqr_concesion`), así que ahí nunca se detectan importes anormalmente bajos, y la cola alta se marca en masa: en la exploración con pandas la regla en euros marcaba 336.418 concesiones (6,8%) [cifra exploratoria, cuantiles lineales de pandas]. Con el logaritmo se marcan 115.888 (2,3%) y aparecen los dos lados. "Transformar" es una de las cuatro decisiones que da el tema | Tema 6 p4 p.7 (mantener, corregir, **transformar** o eliminar) |
| Por convocatoria (BDNS) y por esquema de financiación (CORDIS) | Un importe solo es raro comparado con su grupo: 6.000 € es normal en el Kit Digital y bajísimo en un proyecto europeo. En CORDIS el esquema (RIA, IA, CSA, MSCA…) fija el tamaño típico de la ayuda; por rol habría mezclado una beca individual con un gran consorcio | Tema 6 p4 p.8 ("grupo con patrón distinto") |
| Mínimo de **30 filas** por grupo | Con menos de 30 valores cada cuartil se estima con 7 u 8 datos y el límite baila mucho. 30 es el mismo umbral que ya usa el z-score, así que los dos métodos evalúan las mismas convocatorias y se pueden comparar | convención estadística (no hay una cifra en los PDFs) |
| **IQR > 0** | En convocatorias de cuantía fija (más de la mitad de las ayudas con el mismo importe) Q1 = Q3 y cualquier otro importe saldría atípico. Equivale a la condición `desv > 0` del z-score |, |
| Participaciones con contribución 0 fuera del cálculo | Los 0 son estructurales (socios asociados y entidades sin fondos UE, ver "Valores que faltan"), no un importe pequeño, y su logaritmo no existe. Se quedan con `es_outlier_iqr = 0` |, |
| **Límites en una tabla auxiliar y marca con SQL (ELT)** | Un paso Update de Pentaho mandaría 4,9 M de sentencias `UPDATE`, una por fila. Pentaho calcula lo que requiere lógica (cuartiles, límites) y la comparación masiva se hace dentro de MySQL en una sentencia (39 s). Las tablas `aux_iqr_*` además dejan los límites a la vista para la defensa | ELT: empujar el cálculo a la base de datos (término estándar; no figura con ese nombre en los PDFs del curso) |
| Estimador de percentil | El Group by de PDI 9.4 usa `Percentile` de Apache Commons Math 1.1 (posición p·(n+1)), distinto del lineal de pandas, por eso las cifras de la exploración difieren un poco. Las cifras oficiales son las de Pentaho |, |

**Resultados (carga del 04/11/2026, marcados el 26/11/2026; consulta sobre `apd_dw` y `etl_log`):**

| Concesiones BDNS (4.939.676) | Filas | % |
|---|---:|---:|
| Evaluadas por IQR (13.356 convocatorias con ≥ 30 concesiones e IQR > 0) | 4.293.623 | 86,9% |
| Marcadas por z-score (`es_outlier`) | 61.168 | 1,24% |
| Marcadas por IQR (`es_outlier_iqr`) | 115.888 | 2,35% |
| · por debajo del límite inferior | 80.203 | |
| · por encima del límite superior | 35.685 | |
| Marcadas por los dos métodos | 19.357 | |
| Solo z-score | 41.811 | |
| Solo IQR | 96.531 | |

Importe que representan: las concesiones marcadas por IQR suman el 9,8% del dinero y las marcadas por z-score el 12,6%.

Participaciones CORDIS (35.045, antes de quitar las 23 de personas físicas): 28.424 evaluadas (contribución > 0 en uno de los 43 esquemas con ≥ 30 participaciones); **1.145 marcadas** (785 por abajo, 360 por arriba). Tras quitar esas 23 quedan 35.022 participaciones y **1.144 marcadas**, que es la cifra del almacén entregado (ver la corrección de personas físicas más abajo).

**Qué dice la comparación:** el z-score mira casi solo la cola alta y se deja engañar por ella (la media y la desviación las arrastran los propios extremos). El IQR en escala logarítmica encuentra además los importes anormalmente **bajos**, que es donde aparecen los casos dudosos: pagos de 2,28 € o 3,79 € en convocatorias de la PAC cuyo cuartil 1 está en 316-658 €, o 1.753,80 € en el Kit Digital (bono de 6.000 €), que parecen pagos parciales o regularizaciones.

**Decisión por tipo (Tema 6 p4 p.8: mantener, corregir, transformar o eliminar):**

| Tipo | Ejemplo | Decisión | Filas |
|---|---|---|---:|
| Error de recogida o procesamiento | importe ≤ 0, clave de dimensión no encontrada | **Excluir** del hecho: el Data validator lo manda a `logs/rechazos_*.csv` con el motivo | 0 concesiones, 0 participaciones |
| Error de la fuente corregido por ella | concesión publicada dos veces con importes distintos | **Corregir**: se queda la versión más reciente (ya existía) | 10 |
| Marcado por los dos métodos | ayudas de seguros agrarios de más de 1 M€ en convocatorias cuya mediana ronda los 600 € (figura) | **Mantener y marcar**: es dinero público real; las sumas lo incluyen y las medias pueden excluirlo con `WHERE es_outlier_iqr = 0` | 19.357 |
| Importe anormalmente bajo (solo IQR) | 0,01 €, 2,28 € en la PAC | **Mantener y marcar**: puede ser un pago parcial o un error, pero no hay un valor correcto con el que sustituirlo (corregirlo sería inventar). Queda identificado para revisarlo | 80.203 (parte de las 115.888) |
| Marcado por un solo método | | **Mantener y marcar** en su columna: el análisis elige el criterio y la memoria lo dice | 41.811 / 96.531 |
| Grupo con patrón distinto o sin datos suficientes | convocatorias de cuantía fija o con menos de 30 concesiones | **No se evalúa**: se deja `es_outlier_iqr = 0` | 646.053 |

Figura para la defensa: `docs/figuras/a4_outliers_boxplot.png` (script `scripts/a4_outliers_boxplot.py`). Cajas y bigotes sobre log(importe), las mismas escalas que la regla; las 6 convocatorias con más concesiones y los 6 esquemas con más participaciones; colores validados para daltonismo y una forma de marcador distinta por clase (círculo solo IQR, triángulo solo z-score, cuadrado ambos). Se ve muy bien la diferencia: en la convocatoria 880128 el z-score marca en naranja un bloque de 20-100 k€ que para el IQR es normal, y el IQR marca en azul los pagos de céntimos que el z-score no ve.

### 3. Validación con el Data validator

El tema pide validar en la extracción, la transformación y la carga (Tema 6 p4 p.21). Ya se validaba `HECHO_CONCESION` en la transformación; ahora también:

- **`ETL_INI_HECHO_PARTICIPACION` (transformación):** paso *Validar datos* justo antes de la Salida de tabla, con salto de error a `logs/rechazos_participacion.csv`.
- **`ETL_INI_VALIDAR_DIMENSIONES` (carga):** una transformación nueva que lee las dimensiones ya cargadas y no cambia nada; las filas que incumplen una regla van a `logs/rechazos_dim_<dimension>.csv` con la regla que fallan. Se hace después de cargar para no tocar los `.ktr` de las dimensiones, que funcionan y ya se defendieron. Los rechazos solo llevan la clave subrogada (`id_…`), **nunca un NIF** (regla de no publicar datos personales).

| Regla del tema (p.22-23) | Dónde | Regla concreta |
|---|---|---|
| Rango de valores | participación; `dim_territorio`, `dim_organizacion`, `dim_proyecto`, `dim_convocatoria` | contribuciones y coste ≥ 0; latitud 27,5-44 y longitud -18,5 a 4,5 (España, Canarias incluida); población ≥ 1; contribución máxima ≥ 0; id BDNS ≥ 1 |
| Consistencia | `dim_proyecto` | fecha de fin no anterior a la de inicio (el Table input calcula `DATEDIFF` y el validador exige ≥ 0: el Data validator no compara dos campos) |
| Integridad referencial | participación; `dim_organizacion` | las cuatro claves de dimensión encontradas; `cod_provincia` de la organización existe en `dim_territorio` (opción *Read allowed values from another step*, p.30-32) |
| Identidad única | todas | la garantizan las `UNIQUE KEY` del esquema (`uq_territorio_cod`, `uq_org_clave`…): la base de datos rechaza el duplicado en la carga, no hace falta repetirlo en Pentaho |
| Datos esenciales presentes | todas | `NULL` no permitido en nombre de provincia, clave de organización, títulos, niveles del órgano |
| Tipo y tamaño | `dim_proyecto`, `dim_convocatoria` | título ≤ 600 y ≤ 300 caracteres |
| Formato | `dim_territorio`, `dim_organizacion`, `dim_convocatoria` | código INE `[0-9]{2}`; QID `Q[1-9][0-9]*`; identificador fiscal `[A-Z0-9][A-Z0-9-]{3,29}` y que no sea solo ceros; número de convocatoria `[0-9]{1,18}[A-Z]?` (las 41 convocatorias antiguas acaban en letra, p. ej. `2006200569930H`) |
| Vocabulario controlado | participación; `dim_organizacion`, `dim_proyecto`, `dim_organo` | rol de CORDIS (5 valores), tipo de actividad (HES, PRC, REC, PUB, OTH), origen de la provincia, programa (H2020, HORIZON), estado del proyecto, nivel de administración |

**Resultados:**

- `hecho_participacion`: **0 rechazos, 35.045 filas** cargadas (como antes).
- `dim_organizacion`: **218 rechazos**, todos por *identificador fiscal bien formado*: son beneficiarios de la BDNS con forma jurídica "Otra o extranjera" cuyo NIF publicado es basura (`.......`, `"NO`, `000000000`). Se mantienen en la dimensión (la concesión es real y no hay otro identificador) y quedan listados. La cifra coincide con la misma regla escrita en SQL (218).
- `dim_territorio`, `dim_proyecto`, `dim_convocatoria`, `dim_organo`: 0 rechazos.

**Cómo se comprobó que las reglas funcionan (y no solo que no rechazan nada):** en copias temporales se rompió una regla cada vez y se contó lo rechazado contra SQL: quitar `thirdParty` del vocabulario rechazó exactamente las 2.874 participaciones con ese rol; un máximo de 1 M€ en la contribución rechazó exactamente 2.295 (las que lo superan); quitar Alicante de la tabla de referencia rechazó exactamente las 20.313 organizaciones de la provincia 03. Al probar se descubrió que la lista de valores permitidos del validador se guarda en el XML como `<allowed_value>` (sin la ese final); con el nombre en plural Pentaho la ignoraba sin avisar.

**Cambio mínimo en `ETL_INI_HECHO_PARTICIPACION`:** además del validador, su Salida de tabla pasa a **vaciar la tabla al empezar** (*Truncate table*). En el job no cambia nada (el esquema se acaba de crear vacío), pero así la transformación se puede volver a ejecutar sola con Pan sin chocar con la clave primaria. Comprobado: re-ejecutada deja exactamente 35.045 filas.

### 4. Escalado y binning de igual frecuencia: por qué no van al almacén

No se han añadido columnas escaladas (Min-Max o Z-score, Tema 6 p3 p.27-29). El escalado es parte del **modelo**, no del almacén:

- Los parámetros (mínimo, máximo, media, desviación) se tienen que calcular **solo con los datos de entrenamiento** y aplicarse después a validación y test; si se calculan sobre todo el almacén, el modelo "ve" el test (fuga de datos).
- El almacén guarda medidas **aditivas en euros** para sumar por cualquier dimensión (Tema 3); un importe escalado no se puede sumar ni leer.
- Min-Max es muy sensible a los outliers (p.27), y aquí hay importes de 0,01 € a decenas de millones: escalaría casi todo a 0.

Lo que el almacén sí deja preparado para la IA: el binning por tramos (`tramo_importe`, `tramo_contribucion`), el one-hot de `nivel1` y las dos marcas de outlier, que un modelo puede usar para filtrar o como variable. El binning de igual frecuencia no se ha añadido por falta de tiempo: con `NTILE(5) OVER (ORDER BY importe)` en MySQL sería una línea si hiciera falta.

### Python en esta ampliación

Solo `scripts/a4_outliers_boxplot.py`, para dibujar la figura: Pentaho no genera gráficos. Lee `apd_dw` con las credenciales del `.env` y no transforma ningún dato.

### Corrección de un fallo encontrado en la revisión: personas físicas en CORDIS

**El fallo.** Al preparar el Apartado 5 se vio que `dim_organizacion` tenía **8 organizaciones con NIF de persona física** (8 cifras y letra, o NIE), todas solo de CORDIS (`en_cordis = 1`, `en_bdns = 0`). Son participantes de proyectos europeos que son personas y cuyo NIF sale del `vatNumber` de CORDIS. La disociación del aviso legal solo se aplicaba a la BDNS (en el staging, `scripts/cargar_staging_bdns.py`), no a la rama CORDIS. Afectaba a **23 participaciones** (1.245.530,78 € de contribución UE) y a ninguna concesión (consulta sobre `apd_dw` con un JOIN a esas 8 organizaciones).

**Decisión: excluirlas**, igual que se hace en la BDNS. No se enmascaran porque la regla del proyecto es que no haya personas físicas en ninguna salida, y el almacén estudia el dinero que llega a organizaciones. Se excluyen a propósito y antes de buscar claves: no se rechazan, porque un rechazo es un error de datos y esto es una regla legal.

**El cambio.** Un paso Filter rows nuevo, *Excluir personas fisicas (NIF personal)*, justo después de *NIF desde vatNumber* en `ETL_INI_DIM_ORGANIZACION` y en `ETL_INI_HECHO_PARTICIPACION`. Deja pasar la fila si `nif_cordis` **no** cumple `(?s)\s*([0-9]{8}[A-Z]|[XYZ][0-9]{7}[A-Z])\b.*`, que es el mismo patrón `PERSONAL_NIF` del script de Python escrito para la función REGEXP de Pentaho (esa función exige que encaje la cadena entera, y Python solo mira el principio). Las filas sin `vatNumber` (NULL) pasan, porque se identifican por su PIC. Las que cumplen el patrón se descartan.

**Cómo se comprobó, sin tocar la base viva** (recargar la dimensión cambia las claves subrogadas y rompería los hechos):

- Una transformación de prueba con 11 valores dio el mismo resultado que `PERSONAL_NIF.match`: excluye `12345678Z`, `X1234567L`, `Y7654321K` y `" 12345678Z ABC"`, y deja pasar `B12345678`, `Q0332001G`, `123456789`, `DE123456789`, minúsculas y NULL.
- Copias de las dos `.ktr` con las Salidas de tabla cambiadas por un paso Dummy (leen la base, no escriben). El filtro deja pasar 35.060 de las 35.083 participaciones españolas de CORDIS. **`dim_organizacion` saldría con 779.972 filas (−8) y `hecho_participacion` con 35.022 (−23), con 0 rechazos.**
- Las 23 participaciones excluidas incluyen 1 outlier IQR. Con una reimplementación en Python del percentil de Pentaho, que reproduce exactamente las 1.145 marcas actuales, la marca IQR de participaciones pasaría a **1.144**.

Comprobado tras el job completo del 26/11 (28 min, "Carga correcta"): `scripts/instalar_bd.py comprobar` da hecho_participacion 35.022, dim_organizacion 779.972 y 1.144 participaciones IQR, y ya son los valores esperados.

**Segundo hallazgo, al empaquetar el release de datos (26/11).**
- Buscando con regex patrones de NIF/NIE en el volcado `apd_dw.sql.gz` aparecieron **2 personas jurídicas de la BDNS (S.L.) cuyo nombre publicado es un NIF personal**: la BDNS da el DNI de una persona como nombre de la empresa.
- Corrección: un paso *Replace in string* nuevo en `ETL_INI_DIM_ORGANIZACION`, *Disociar nombre que es un NIF personal*, entre *Separar NIF y nombre (splitting)* y *NIF en mayusculas*. Si `nombre_bdns` es entero un NIF/NIE (`^\s*([0-9]{8}[A-Za-z]|[XYZxyz][0-9]{7}[A-Za-z])\s*$`), lo sustituye por `(nombre disociado: NIF personal)`. La organización se mantiene, porque su NIF (CIF) es de persona jurídica.
- Además, `scripts/empaquetar_datos.py` quita del `organization.csv` de los zip de CORDIS del release las filas españolas cuyo `vatNumber` es un NIF personal: 4 en H2020 y 19 en Horizon Europe, las mismas 23 participaciones. Así ningún fichero publicado contiene esas personas.

### Cierre (26/11)

- Job completo ejecutado con Kitchen, conteos esperados de `scripts/instalar_bd.py` cambiados a 35.022, 779.972 y 1.144, y `python scripts/instalar_bd.py comprobar` OK (comprueba también las 52 provincias con coordenadas y los dos conteos de outliers IQR).
- Volcado `datos/apd_dw.sql.gz` regenerado tras esa carga y publicado en el release `datos-2026-11-26`.
- Las 4 filas del lote de prueba `PRUEBA_A4` de `etl_log` se borran porque el job completo recrea `apd_dw` desde cero.
