# Calidad de los datos antes y después del ETL

> Proyecto APD 2026-27 · Informe de calidad para la exposición. Todas las cifras salen de `notebooks/calidad_datos.ipynb` (ejecutado el 26/11/2026 contra el almacén cargado por el job completo del 26/11/2026, 17:31-17:59). Datos: staging `apd_staging` y CSV de CORDIS (antes) y `apd_dw` (después). La tabla completa está en `docs/figuras/calidad_metricas.csv`.
>
> Origen de los datos de la BDNS: Intervención General de la Administración del Estado, extracción del 16/10/2026 al 04/11/2026. CORDIS: Comisión Europea.

**Figura principal:** `docs/figuras/calidad_antes_despues.png` (una diapositiva). Un punto naranja (antes) y un rombo azul (después) por métrica; cuanto más a la izquierda, mejor. Escala logarítmica porque los problemas van del 0,001 % al 100 % de las filas.

## 1. Cómo se mide

- **Métrica = filas con el problema / filas examinadas**, medida dos veces con una consulta SQL o pandas del notebook. "Antes": en los datos tal como llegan (la BDNS en bruto en el staging, los CSV de CORDIS). "Después": en el almacén.
- **Por qué el staging es el "antes" de la BDNS:** el tema recomienda leer el dato en bruto y limpiar dentro del ETL (Tema 6 parte 2 p.24). El staging guarda la BDNS sin transformar, así que es exactamente lo que el ETL recibe.
- **Dimensiones de calidad:** se agrupan con los tipos de regla de validación del Tema 6 parte 4 p.22-23 (rango, consistencia, integridad referencial, identidad única, datos esenciales presentes, tipo y tamaño, formato, vocabulario controlado, dominio) y con la pregunta "¿qué medimos?" de calidad de datos (ISO/IEC 25012, Tema 8 p.70-71 y Tema 9 p.12). Las dimensiones usadas son completitud, unicidad, validez/formato, exactitud frente a referencia externa, integridad referencial, consistencia, dominio/privacidad y outliers.
- **Solo se cuentan filas.** Ningún NIF ni nombre de persona se imprime ni se guarda. En el notebook, "NIF de persona física" se detecta con la misma expresión regular que el cargador del staging (`PERSONAL_NIF`).

## 2. Tabla de métricas

Once métricas de corrección (las de la figura) con lo que el ETL cambia. La duodécima, el NIF sin dígito de control válido, se mide en la sección 3 porque el ETL la marca en vez de corregirla:

| # | Métrica | Dimensión | Antes | Después | Paso de Pentaho | Tema y página |
|---|---|---|---:|---:|---|---|
| U1 | Filas duplicadas (10 concesiones BDNS + 38 participaciones CORDIS) | Unicidad | 48 de 4.974.746 (0,0010 %) | 0 | *Table input* con `ORDER BY id, fecha_extraccion DESC` + *Unique rows* (BDNS); *Memory group by* (CORDIS) | T6p2 p.12-17; T6p4 p.22 (identidad única) |
| U2 | NIF con más de una grafía del nombre | Unicidad | 230.901 de 778.315 (29,67 %) | 0 | *Group by* (nombre más frecuente por NIF) + `UNIQUE (clave_org)` | T6p2 p.12-17 (registro maestro) |
| C1 | Concesiones sin `nivel3` | Completitud | 15.024 (0,30 %) | 0 (15.024 imputadas con nivel2) | *Formula* (nivel3 vacío = nivel2) | T6p2 p.10 (valores que faltan) |
| C2 | Proyectos sin fecha de inicio | Completitud | 12 de 59.343 (0,02 %) | 0 | *Formula* (inicio vacío = fecha de firma) | T6p2 p.10 |
| C3 | Concesiones sin provincia (la BDNS no trae dirección) | Completitud | 4.939.686 (100 %) | 116.324 (2,35 %, fila 99 "desconocida") | *Stream lookup* con `ref_cif_provincia.csv` | T6p4 p.24-29 (tablas de referencia); T6p3 p.25-26 (enriquecer) |
| C4 | Participaciones españolas sin identificador fiscal | Completitud | 564 de 35.083 (1,61 %) | 0 (las 564 se identifican por PIC) | *Merge join* FULL OUTER por clave (NIF, o PIC si falta) | T6p4 p.22 (datos esenciales presentes) |
| V1 | `instrumento` con espacio sobrante | Validez / formato | 4.728.238 (95,72 %) | 0 | *String operations* (trim) | T6p2 p.18 (limpieza de espacios) |
| V2 | Nombre del beneficiario con saltos de línea o espacios dobles | Validez / formato | 119.129 (2,41 %; 82 con salto de línea) | 0 | *Replace in string* (regex `\s+`) | T6p2 p.18 |
| V3 | Importe de proyecto (`ecMaxContribution`) con coma decimal | Validez / formato | 29.667 de 59.343 (49,99 %) | 0 (suma idéntica al céntimo) | *Replace in string* (coma decimal a punto) | T6p2 p.7-9 (corregir errores de formato) |
| P1 | Participaciones con NIF de persona física | Dominio / privacidad | 23 de 35.083 (8 personas; 0,07 %) | 0 | *Filter rows* sobre el NIF | T6p2 p.25-27 (filtrar); aviso legal de la BDNS |
| E1 | Provincias sin coordenadas | Exactitud frente a referencia externa | 52 de 52 (100 %) | 0 (52 con latitud, longitud y QID de Wikidata) | *REST client* (SPARQL) + *Update* de `dim_territorio` | T6p4 p.24; T8 p.19-24 |

**Controles que no encontraron problemas** (0 en origen y 0 en el almacén; las reglas siguen vigilándolos en cada carga):

| Control | Dimensión | Antes | Después | Paso | Tema y página |
|---|---|---:|---:|---|---|
| Participaciones sin proyecto en los CSV / filas de hechos con clave huérfana (10 claves foráneas comprobadas una a una) | Integridad referencial | 0 | 0 | *Database lookup* + *Data validator* + `FOREIGN KEY` | T6p4 p.22; p.30-32 |
| Importes nulos o ≤ 0 | Validez (rango) | 0 | 0 | *Data validator* + `CHECK` | T6p4 p.22 |
| Fechas de concesión mal formadas o fuera de 2014-2027 | Validez (formato) | 0 | 0 | *Database lookup* en `dim_fecha` | T6p4 p.23 |
| Proyectos que acaban antes de empezar | Consistencia | 0 | 0 | *Data validator* (`DATEDIFF` ≥ 0) | T6p4 p.22 |

## 3. Lo que el ETL no corrige, lo marca (outliers y validación)

Para estos casos no existe un valor correcto con el que sustituir, y borrar la fila sería perder dinero público real. El tema pide decidir entre mantener, corregir, transformar o eliminar (T6p4 p.7-8). La decisión aquí es **mantener y marcar**. En origen no existe ninguna de estas marcas: el staging no tiene columnas de outlier, validez ni provincia (comprobado con `information_schema` en el notebook).

| Marca | Filas marcadas | Sobre | Paso de Pentaho | Tema y página |
|---|---:|---:|---|---|
| `es_outlier_iqr` en concesiones | 115.888 (2,35 %) | 4.939.676 | *Group by* (percentil) + *Formula* + SQL del job | T6p4 p.12-14 |
| `es_outlier` (z-score por convocatoria) | 61.168 (1,24 %); 19.357 por los dos métodos | 4.939.676 | *Formula* tras *Table input* de media y desviación | T6p4 p.11 |
| `es_outlier_iqr` en participaciones | 1.144 (3,27 %) | 35.022 | igual que la de concesiones | T6p4 p.12-14 |
| `nif_valido = 0` (dígito de control del CIF) | 3.620 (0,47 %), de ellos 2.483 "Otra o extranjera" | 778.315 organizaciones de la BDNS | *Modified JavaScript* | T6p4 p.23 (formato) |
| Filas rechazadas por el *Data validator* | 218 (todas en `dim_organizacion`: identificador fiscal mal formado); 0 en concesiones, participaciones y las otras cuatro dimensiones |, | *Data validator* con salto de error a `etl/logs/rechazos_*.csv` | T6p4 p.21-32 |

Comprobación independiente de `nif_valido`: el notebook recalcula el dígito de control en pandas sobre el staging y lo cruza con el almacén: 0 discrepancias y 0 NIF presentes en un lado y no en el otro. Es el mismo algoritmo, así que prueba que el paso *Modified JavaScript* hace lo que dice, no que el algoritmo sea el correcto.

## 4. Cuadre de importes: el ETL no pierde ni inventa dinero

| Magnitud | Origen | Almacén | Diferencia |
|---|---:|---:|---:|
| BDNS: importe de concesiones (staging sin la versión descartada de las 10 duplicadas) | 205.282.385.281,23 € | 205.282.385.281,23 € | 0,00 € |
| CORDIS: contribución UE | 12.987.598.141,51 € | 12.987.598.141,51 € | 0,00 € |
| CORDIS: contribución neta UE | 12.972.821.322,92 € | 12.972.821.322,92 € | 0,00 € |
| CORDIS: coste total | 13.806.237.950,88 € | 13.806.237.950,88 € | 0,00 € |

Las filas también cuadran: 4.939.686 en el staging − 10 repetidas = 4.939.676 concesiones; 35.083 participaciones españolas − 23 de personas físicas − 38 duplicadas = 35.022.

En CORDIS el origen se compara con cada valor redondeado a céntimos, que es lo que guarda `DECIMAL(15,2)`: 32 valores de `netEcContribution` y 17 de `totalCost` traen más de 2 decimales (hasta 10). Sin ese redondeo la diferencia sale de 0,04 € y 0,03 €. La causa (redondeo por fila) se comprobó viendo que el cuadre pasa a 0,00 € al redondear; no se ha comparado fila a fila.

## 5. Decisiones tomadas y por qué

1. **"Antes" = staging y CSV, no una limpieza hipotética.** Son exactamente las entradas del ETL; así cada cifra se puede reproducir. Tema 6 parte 2 p.24 (leer en bruto y limpiar en el ETL).
2. **Una métrica es "filas con el problema / filas examinadas", y el problema baja o se marca.** Permite comparar métricas muy distintas en un mismo gráfico. Para las que el ETL no puede corregir, la calidad se mide por lo que queda identificado (sección 3). Tema 6 parte 4 p.7-8.
3. **Gráfico de puntos unidos (antes → después) con eje logarítmico.** Los problemas van de 48 filas (0,001 %) a 4,7 M (95,7 %); en un eje lineal las pequeñas serían invisibles. El 0 % tiene su propia columna. Cada cifra va escrita al lado, así que el color no es la única codificación (naranja y azul, forma distinta: círculo y rombo). Tema 9 p.25-29 (selección de la visualización, color y daltonismo).
4. **NIF con varias grafías: se normalizan espacios, mayúsculas y tildes** (como la colación `utf8mb4_0900_ai_ci`) pero no la puntuación, así "SL" y "S.L." cuentan como grafías distintas. Con la puntuación ignorada la cifra baja a 120.840 (15,53 %). La cifra de la tabla es la más amplia; la otra es el mínimo seguro. Tema 6 parte 2 p.12-17.
5. **Coordenadas de Wikidata: se comprueba que son correctas, no solo que existen.** Las 52 caen dentro del rectángulo de España (rango de valores) y la mediana de la distancia a las organizaciones de CORDIS de la provincia es de 21 km (percentil 90: 61 km; máximo: 110 km; 50 provincias con 5 o más organizaciones). La coordenada de Wikidata es la de la provincia (normalmente su capital) y la de CORDIS la de las organizaciones, así que no se espera 0 km: sirve para detectar errores gruesos (otra provincia, otro país), no para medir precisión. Tema 6 parte 4 p.24.
6. **Controles con 0 → 0 se publican.** Que no hubiera fechas rotas ni claves huérfanas en origen es información, y las reglas del *Data validator* se probaron rompiéndolas a propósito (ver `docs/apartado4_etl_pentaho.md`). Tema 6 parte 4 p.21 (validar en extracción, transformación y carga).

## 6. Guion de 2 minutos para la exposición

*(Diapositiva: `calidad_antes_despues.png`. Unas 290 palabras.)*

**0:00-0:15. La pregunta.** "¿Cómo sabemos que nuestros datos están bien? No lo decimos: lo medimos. Hemos definido doce métricas de calidad y las hemos medido dos veces, con una consulta cada una: en los datos tal como llegan y en el almacén ya cargado."

**0:15-0:45. Cómo leer la figura.** "Cada fila es un problema. El punto naranja es el porcentaje de filas afectadas antes del ETL; el rombo azul, después. Cuanto más a la izquierda, mejor, y el eje es logarítmico porque los problemas van de 48 filas a casi cinco millones. Las métricas cubren las dimensiones del Tema 6: unicidad, completitud, validez, exactitud y privacidad."

**0:45-1:30. Tres ejemplos.**
- "El 95,7 % de las concesiones traían un espacio de más en el instrumento; 4,7 millones de filas. Con un *String operations* quedan cero."
- "Casi el 30 % de los NIF aparecían con más de un nombre. Tras el *Group by* hay un nombre por NIF, y la base de datos lo impide con un `UNIQUE`."
- "Los 52 territorios no tenían coordenadas. Las traemos de Wikidata con una consulta SPARQL, y comprobamos que están dentro de España y cerca de donde CORDIS sitúa a sus organizaciones. Y dos cifras de seguridad: cero personas físicas y el total de euros cuadra al céntimo con el origen."

**1:30-1:50. Lo que no borramos.** "Hay cosas que no se pueden corregir sin inventar: importes muy altos o muy bajos, o NIF con el dígito de control mal. No se borran, porque es dinero público real. Se marcan: 115.888 concesiones por IQR, 61.168 por z-score, 3.620 NIF no válidos y 218 filas rechazadas por el validador. Antes no había ninguna marca."

**1:50-2:00. Cierre.** "Todo sale de un notebook que se ejecuta de principio a fin y se puede repetir. Datos de la BDNS: Intervención General de la Administración del Estado."

### Preguntas probables en la defensa

- **¿Por qué no eliminasteis los outliers?** Son importes reales de dinero público; el tema pide decidir por tipo (T6p4 p.8) y aquí no hay un valor correcto con el que sustituirlos. Se marcan y cada análisis elige el criterio.
- **¿Por qué 100 % de concesiones sin provincia antes?** La BDNS no publica la dirección del beneficiario; el ETL la deduce del CIF y del NUTS3. El 2,35 % que no se puede asignar va a la fila 99 "desconocida", que se mide.
- **¿Las métricas no son circulares?** Parte del "después" se garantiza por diseño (`UNIQUE`, `FOREIGN KEY`, `CHECK`). Por eso se publican también cifras que no dependen de una restricción: el cuadre de euros, el cruce de `nif_valido` con pandas y la distancia a CORDIS.

## 7. Cifras de otros documentos que hay que corregir

Medidas ahora sobre las 4.939.686 filas completas del staging (los docs se perfilaron con las primeras 4,23 M):

| Dónde | Dice | Debe decir | Origen de la cifra |
|---|---|---|---|
| `docs/apartado2_necesidades_datos.md` §4; `docs/apartado3_almacen.md` línea 35; `docs/apartado4_etl_pentaho.md` tabla de valores que faltan; comentario de `almacen/02_almacen.sql` línea 106 | 13.922 concesiones sin `nivel3` | **15.024** (todas con nivel1 = OTROS) | notebook §3.3: `n3_vacio` sobre `stg_bdns_concesion` |
| `docs/apartado4_etl_pentaho.md` tabla de redundancia/errores | `instrumento` con espacio al final en 4,04 M concesiones | **4,73 M (4.728.238; 95,7 %)** | notebook §3.4: `CHAR_LENGTH`/`TRIM` equivalente sobre `instrumento` |
| `docs/apartado4_etl_pentaho.md` (resultados IQR en participaciones) | 1.145 participaciones marcadas | **1.144** tras excluir a las 8 personas físicas (35.022 participaciones) | notebook §3.8 (`SUM(es_outlier_iqr)` sobre `hecho_participacion`) |

Además, la cifra "15.033 beneficiarios extranjeros con saltos de línea" de `docs/apartado2_necesidades_datos.md` no se ha podido reproducir: en el staging hay 82 concesiones con salto de línea en el beneficiario y 119.129 con espacios o saltos irregulares. No se sabe qué contó la cifra original, así que este informe usa las del staging y el apartado 2 ya da estas.

## 8. Cómo reproducirlo y qué no cubre

```
PATH="/c/Users/<usuario>/miniconda3/envs/apd:/c/Users/<usuario>/miniconda3/envs/apd/Scripts:/c/Users/<usuario>/miniconda3/envs/apd/Library/bin:$PATH" python -m jupyter nbconvert --to notebook --execute --inplace notebooks/calidad_datos.ipynb
```

Necesita MySQL arrancado con `apd_staging` y `apd_dw` cargados. Tarda unos 13 minutos (medido en la ejecución final): recorre las 4,9 M de filas del staging dos veces y agrupa 1,1 M de textos de beneficiario. Genera `docs/figuras/calidad_antes_despues.png` y `docs/figuras/calidad_metricas.csv`. No hay dependencias nuevas (pandas, matplotlib, PyMySQL, ya en `requirements.txt`).

Límites, para no sobrevender:
- Las 78 personas físicas que el cargador descarta de la BDNS **no se recalcula**: el descarte ocurre antes de escribir en el staging. El notebook solo comprueba que hay 0 en el staging y en el almacén. Para el "antes" de la BDNS habría que recorrer los 4.266 ficheros de `datos/bdns/concesiones/`.
- Las lecturas de los CSV de CORDIS usan solo las primeras 14 columnas de `project.csv`: hay unos cientos de proyectos con comillas sin cerrar en `objective`, que desplazan las columnas posteriores.
- El "después = 0" de la unicidad (U1, U2) lo garantiza también el esquema (`PRIMARY KEY`, `UNIQUE (clave_org)`), no solo el paso de Pentaho; por eso se añaden las comprobaciones que no dependen de una restricción (sección 5, decisión 6 y preguntas de defensa).
