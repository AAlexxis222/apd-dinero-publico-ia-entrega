# El dinero público para la IA: de Bruselas a Alicante

Proyecto de Adquisición y Preparación de Datos (33671), Grado en Ingeniería en IA, Universidad de Alicante, curso 2026-27. Autores: Alejandro Paco García, Alexis Angulo Polan, Hugo López de la Rosa y Juan Carlos Valentín Pérez.

## Introducción

Integramos en un almacén de datos las **ayudas públicas españolas (BDNS)** y la **financiación europea de I+D (CORDIS)** para responder cuánto dinero público llega a la IA y a la digitalización, a quién y dónde. El almacén se carga con un ETL en Pentaho, se enriquece con el INE y con Wikidata, se publica una parte como **tripletas schema.org** enlazadas a Wikidata y se explora con **dos visualizaciones**.

> Para tenerlo todo en marcha basta el comando de instalación de abajo. La documentación de cada apartado está en `docs/` (ver la tabla de Estado).

## Fuentes

| Fuente | Qué aporta | Cómo entra |
|---|---|---|
| [BDNS](https://www.infosubvenciones.es/bdnstrans/api) (IGAE) | 4,94 M concesiones de ayudas españolas 2022-2026 | API REST → JSON → staging MySQL (Python) → Pentaho |
| [CORDIS](https://cordis.europa.eu/data/cordis-h2020projects-csv.zip) H2020 y [Horizon Europe](https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip) | Proyectos europeos de I+D y participaciones de organizaciones españolas | CSV → Pentaho |
| [INE, tabla 2852](https://www.ine.es/jaxiT3/Tabla.htm?t=2852) | Población por provincia | Servicio web JSON → Pentaho (con caché) |
| [Wikidata](https://query.wikidata.org/) | Coordenadas y QID de las provincias; PIC de organizaciones | Servicio SPARQL → Pentaho (con caché) y notebook del apartado 5 |

## Modelo del almacén

Dos esquemas en estrella en **arquitectura en bus** con dimensiones comunes (*conformed*) (Tema 3, diap. 90-92): `hecho_concesion` (BDNS) y `hecho_participacion` (CORDIS) con dimensiones conformadas de fecha, organización y territorio. Detalle en [`docs/apartado3_almacen.md`](docs/apartado3_almacen.md).

![Diseño lógico del almacén](almacen/diseno_logico.png)

## Pipeline

```
BDNS API ──► scripts/descargar.py ──► datos/ ──► scripts/cargar_staging_bdns.py ──► apd_staging
CORDIS CSV, INE (REST), Wikidata (SPARQL) ─────────────────────────────────────────┐
                                                                                     ▼
            etl/JOB_INI_CARGA_COMPLETA.kjb (Pentaho): dimensiones → hechos → outliers (z-score, IQR)
                                                   → validación → apd_dw (MySQL)
                                                                                     │
          ┌──────────────────────────────────────────────────────────────────────────┤
          ▼                                                                          ▼
 notebooks/apartado5_tripletas.ipynb → tripletas/*.ttl          notebooks/apartado6_visualizaciones.ipynb → docs/figuras/
 (schema.org + owl:sameAs Wikidata, ShEx, SPARQL)               (mapa por provincia, evolución temporal)
```

| Apartado | Documentación | Código |
|---|---|---|
| 1. Proyecto | [`propuesta_BDNS_CORDIS.md`](propuesta_BDNS_CORDIS.md) |, |
| 2. Necesidades de datos | [`docs/apartado2_necesidades_datos.md`](docs/apartado2_necesidades_datos.md) | [`scripts/`](scripts/) |
| 3. Almacén | [`docs/apartado3_almacen.md`](docs/apartado3_almacen.md) | [`almacen/`](almacen/) |
| 4. ETL con Pentaho | [`docs/apartado4_etl_pentaho.md`](docs/apartado4_etl_pentaho.md) | [`etl/`](etl/) |
| 5. Tripletas schema.org | [`docs/apartado5_tripletas.md`](docs/apartado5_tripletas.md) | [`notebooks/apartado5_tripletas.ipynb`](notebooks/apartado5_tripletas.ipynb), [`tripletas/`](tripletas/) |
| 6. Visualizaciones | [`docs/apartado6_visualizaciones.md`](docs/apartado6_visualizaciones.md) | [`notebooks/apartado6_visualizaciones.ipynb`](notebooks/apartado6_visualizaciones.ipynb), [`docs/figuras/`](docs/figuras/) |
| Calidad de datos antes/después | [`docs/calidad_datos.md`](docs/calidad_datos.md) | [`notebooks/calidad_datos.ipynb`](notebooks/calidad_datos.ipynb) |

## Notebooks

Se ejecutan de principio a fin con el entorno de Python del proyecto (el que tenga `requirements.txt`), con MySQL arrancado y `apd_dw` cargado:

```powershell
python -m jupyter nbconvert --to notebook --execute --inplace notebooks\apartado5_tripletas.ipynb
```

Si usas conda, activa antes el entorno (`conda activate apd`): el kernel `python3` de Jupyter usa el `python` del PATH.

## Tripletas y SPARQL

[`tripletas/dinero_publico_ia_cv.ttl`](tripletas/dinero_publico_ia_cv.ttl): las ayudas de IA de la Comunitat Valenciana (BDNS y CORDIS) como `schema:MonetaryGrant`, con sus organizaciones, proyectos y provincias, un `schema:Dataset` por fuente y `owl:sameAs` a Wikidata solo cuando hay un identificador que lo respalde. Se comprueban con la forma ShEx [`tripletas/forma.shex`](tripletas/forma.shex) sobre todos los nodos, con conteos SPARQL cuadrados contra MySQL y con el validador de schema.org. Consultas de ejemplo en [`tripletas/*.rq`](tripletas/), entre ellas una federada con Wikidata:

```sparql
PREFIX schema: <https://schema.org/>
PREFIX owl:    <http://www.w3.org/2002/07/owl#>
PREFIX wdt:    <http://www.wikidata.org/prop/direct/>
SELECT ?provincia ?euros ?poblacion ((?euros / ?poblacion) AS ?euros_por_habitante) WHERE {
  { SELECT ?provincia ?wd (SUM(?v) AS ?euros) WHERE {
      ?ayuda a schema:MonetaryGrant ; schema:amount/schema:value ?v ;
             schema:fundedItem/schema:location ?prov .
      ?prov schema:name ?provincia ; owl:sameAs ?wd .
    } GROUP BY ?provincia ?wd }
  SERVICE <https://query.wikidata.org/sparql> { ?wd wdt:P1082 ?poblacion . }
} ORDER BY DESC(?euros_por_habitante)
```

## Visualizaciones

| Evolución temporal BDNS frente a CORDIS | Euros de IA por habitante y provincia |
|---|---|
| ![Evolución temporal](docs/figuras/a6_evolucion_temporal.png) | ![Mapa](docs/figuras/a6_mapa_ia_por_habitante_total.png) |

Versiones interactivas: [`a6_evolucion_temporal.html`](docs/figuras/a6_evolucion_temporal.html) y [`a6_mapa_ia_por_habitante.html`](docs/figuras/a6_mapa_ia_por_habitante.html) (con selector nacional / europeo / total). Origen de los datos de la BDNS: Intervención General de la Administración del Estado; extracción del 16/10 al 04/11/2026 (concesiones hasta el 15/10/2026).

## Calidad de los datos

El ETL corrige errores, rellena valores que faltan, quita redundancia, marca outliers con dos criterios (z-score e IQR sobre ln(importe)) y valida con el paso *Data validator* de Pentaho las dimensiones y los hechos, con los rechazos registrados en `etl/logs/`. La medida antes/después de cada regla está en [`docs/calidad_datos.md`](docs/calidad_datos.md).

## Datos de muestra

[`datos_muestra/`](datos_muestra/) contiene una muestra pequeña del almacén en CSV (el mismo subconjunto de las tripletas). Los datos completos están en el release [`datos-2026-11-26`](https://github.com/AAlexxis222/apd-dinero-publico-ia-entrega/releases/tag/datos-2026-11-26) y los baja `instalar.ps1`.

## Instalar (Windows, un solo comando)

Abre PowerShell en la carpeta donde quieras el proyecto y pega:

```powershell
git clone https://github.com/AAlexxis222/apd-dinero-publico-ia-entrega.git; cd apd-dinero-publico-ia; powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

Qué hace `instalar.ps1` (se puede relanzar: cada paso se salta si ya está hecho):

1. **Python:** crea `.venv` e instala `requirements.txt`. Si no tienes Python, lo instala con `winget`.
2. **MySQL:** busca MySQL Server, arranca el servicio si está parado, te pide usuario y contraseña y los guarda en `.env` (no se sube).
3. **Pentaho:** si no lo tienes en `C:\Pentaho\data-integration`, descarga PDI CE 9.4, el driver de MySQL y Java 17 si hace falta. Escribe las variables `APD_*` en `~\.kettle\kettle.properties`.
4. **Datos:** baja del release [`datos-2026-11-26`](https://github.com/AAlexxis222/apd-dinero-publico-ia-entrega/releases/tag/datos-2026-11-26) la instantánea de la BDNS (259 MB) y de CORDIS (93 MB), sin personas físicas, y el almacén ya cargado (97 MB).
5. **Almacén:** carga `apd_staging` (unos 15 min) e importa `apd_dw` ya construido por el job de Pentaho.
6. **Comprobación:** cuenta las filas de cada tabla contra la carga de referencia del 04/11/2026.

| Opción | Para qué |
|---|---|
| `-ConPentaho` | En vez de importar `apd_dw`, lo reconstruye ejecutando `etl/JOB_INI_CARGA_COMPLETA.kjb` con Kitchen (unos 30 min). Es la prueba de que el ETL es reproducible |
| `-PentahoDir D:\pentaho\data-integration` | Si ya tienes Pentaho en otra carpeta |

**Lo único que no instala es MySQL Server**: si no lo tienes, instala MySQL 8.4 con el [MySQL Installer](https://dev.mysql.com/downloads/installer/) (usuario `root`, puerto 3306) y relanza.

## Estado (11/12/2026)

| Apartado | Peso | Estado | Dónde |
|---|---|---|---|
| 1. Definir el proyecto | 10% | ✅ Propuesta aprobada | [`propuesta_BDNS_CORDIS.md`](propuesta_BDNS_CORDIS.md) |
| 2. Necesidades de datos | 10% | ✅ Datos descargados y analizados | [`docs/apartado2_necesidades_datos.md`](docs/apartado2_necesidades_datos.md), [`datos/INVENTARIO.md`](datos/INVENTARIO.md) |
| 3. Almacén de datos | 15% | ✅ Diseñado, creado en MySQL y cargado | [`docs/apartado3_almacen.md`](docs/apartado3_almacen.md), [`almacen/`](almacen/) |
| 4. ETL con Pentaho | 20% | ✅ Reforzado el 26/11: coordenadas de Wikidata, outliers IQR, validación de dimensiones y participaciones, exclusión de personas físicas de CORDIS | [`docs/apartado4_etl_pentaho.md`](docs/apartado4_etl_pentaho.md), [`etl/`](etl/) |
| 5. Tripletas schema.org | 15% | ✅ Hecho: IA de la Comunitat Valenciana, ShEx, SPARQL, Wikidata | [`docs/apartado5_tripletas.md`](docs/apartado5_tripletas.md), [`tripletas/`](tripletas/) |
| 6. Visualizaciones | 10% | ✅ Hecho: mapa por provincia y evolución temporal | [`docs/apartado6_visualizaciones.md`](docs/apartado6_visualizaciones.md), [`docs/figuras/`](docs/figuras/) |
| 7. Memoria | 5% | ✅ Entregada por UACloud | [`memoria.pdf`](memoria.pdf) |
| 8. Repositorio GitHub | 5% | ✅ Este repositorio; datos en el release `datos-2026-11-26` | este repo |
Entregado por UACloud y expuesto el **viernes 11/12/2026**.

## ¿Qué se podría predecir con estos datos?

No entrenamos modelos: el proyecto deja los datos **preparados para la IA** (Tema 4). Encima del almacén se podría entrenar, por ejemplo:

| Modelo | Qué predice | De dónde sale |
|---|---|---|
| Clasificación | Si una organización con ayudas nacionales conseguirá fondos europeos (4.364 de 778.315: muy desequilibrado) | `dim_organizacion.en_cordis` + agregados de `hecho_concesion` |
| Anomalías | Concesiones raras para priorizar auditorías | `hecho_concesion` (línea base: `es_outlier`, 1,24%) |
| Regresión | El importe de una concesión | `hecho_concesion.importe` + dimensiones |
| Texto | Si una convocatoria es de IA | títulos de `dim_convocatoria`, con la regex `es_ia` como etiquetado débil |
| Series temporales | Dinero para IA por provincia o mes (débil: BDNS solo 2022-2026) | `hecho_concesion` + `dim_fecha` |


## Estructura

```
├── instalar.ps1                 instalador
├── memoria.pdf                  memoria de la práctica
├── propuesta_BDNS_CORDIS.md     apartado 1 y base de los demás
├── docs/
│   ├── apartado2..6_*.md             documentación de cada apartado, para la memoria
│   ├── calidad_datos.md              calidad de los datos antes y después del ETL
│   └── figuras/                      figuras listas (PNG y HTML interactivo)
├── datos/                       datos en bruto (NO van en git: los baja instalar.ps1 del release)
├── datos_muestra/               muestra pequeña del almacén en CSV
├── scripts/                     Python: descarga, carga del staging, instalación (ver scripts/README.md)
├── almacen/                     SQL del staging y del almacén, consultas y diagramas
├── etl/                         Pentaho: JOB_INI_CARGA_COMPLETA.kjb + transformaciones ETL_INI_*.ktr
│   ├── ref/                     tablas de referencia (provincias, NUTS3, prefijos de CIF)
│   ├── cache/                   última respuesta de los servicios web del INE y de Wikidata
│   └── logs/                    logs de Pentaho de la última ejecución (los rechazos .csv no se suben)
├── notebooks/                   apartado 5 (tripletas), apartado 6 (visualizaciones), calidad de datos
└── tripletas/                   Turtle generado, forma ShEx y consultas SPARQL
```

**Los `.ktr` y el `.kjb` se editan en Spoon.**

## Uso de herramientas de IA

En el proyecto hemos usado Claude (Anthropic) como asistente de programación: para escribir una primera versión de parte de los scripts y de las transformaciones de Pentaho, depurar errores y revisar la redacción de la documentación. Las decisiones (preguntas de negocio, fuentes, modelo del almacén, vocabulario de las tripletas) son del equipo, y todo lo que se ha incluido lo hemos revisado, editado y comprobado contra los datos.

## Licencias y origen de los datos

- **Código** (scripts, SQL, `.ktr`/`.kjb`): licencia MIT, ver [`LICENSE`](LICENSE).
- **Documentación, figuras y tripletas** de este repositorio: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es).
- **BDNS:** Origen de los datos: Intervención General de la Administración del Estado. Extracción del 16/10 al 04/11/2026 (instantánea hasta el 15/10/2026). Las concesiones a personas físicas se han disociado (descartado) en la extracción; la disociación la han hecho los autores del proyecto. La IGAE no patrocina este proyecto. [Aviso legal](https://www.infosubvenciones.es/bdnstrans/GE/es/avisolegal).
- **CORDIS:** © Unión Europea, Oficina de Publicaciones. Descarga del 05/10/2026. Licencia: aviso de reutilización de la Comisión Europea, [Decisión 2011/833/UE](http://data.europa.eu/eli/dec/2011/833/oj) (reutilización permitida citando la fuente), comprobada el 26/11/2026 en la API de data.europa.eu para los dos datasets (H2020 y Horizon Europe).
- **Wikidata:** coordenadas y QID de provincias, PIC de organizaciones. CC0.
- **INE:** padrón municipal, tabla 2852. Reutilización libre citando la fuente.

## Cómo citar

Paco García, A., Angulo Polan, A., López de la Rosa, H. y Valentín Pérez, J. C. (2026). *El dinero público para la IA: de Bruselas a Alicante*. Proyecto de Adquisición y Preparación de Datos, Universidad de Alicante. Repositorio de GitHub y release de datos `datos-2026-11-26`.

## Referencias

- Fuentes: [BDNS en datos.gob.es](https://datos.gob.es/en/catalogo/e05250001-base-de-datos-nacional-de-subvenciones), [API de la BDNS](https://www.infosubvenciones.es/bdnstrans/api), [CORDIS H2020](https://cordis.europa.eu/data/cordis-h2020projects-csv.zip), [CORDIS Horizon Europe](https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip), [INE, tabla 2852](https://www.ine.es/jaxiT3/Tabla.htm?t=2852).
- Kimball, R. y Ross, M. (2013). *The Data Warehouse Toolkit* (3.ª ed.). Wiley.
- Kimball, R. y Caserta, J. (2004). *The Data Warehouse ETL Toolkit*. Wiley.
- Trujillo, J., Mazón, J. N. y Pardillo, J. (2011). *Diseño y explotación de almacenes de datos*. Club Universitario.
- Wikidata (CC0), [schema.org](https://schema.org/) y [ShEx](https://shex.io/); validador de [schema.org](https://validator.schema.org/).
- Candela, G. Repositorios de ejemplo del Tema 8 ([chile-fellowship](https://github.com/hibernator11/chile-fellowship), [Spanish-Civil-War-KGs](https://github.com/hibernator11/Spanish-Civil-War-KGs)).
- Temas 1 a 9 de la asignatura (UACloud), incluidos Tema 6 (partes 3 y 4: ingeniería de características, outliers y validación), Tema 8 (web semántica, schema.org, Wikidata) y visualización.
