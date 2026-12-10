# Propuesta definitiva: el dinero público para la IA, de Bruselas a Alicante

> Grupo: Hugo, Alex, Juanca y Alexis · Adquisición y Preparación de Datos (33671) · Versión del 02/10/2026.
> **Todo lo que aparece con cifras se ha comprobado contra los datos reales** (API de la BDNS, CSV de CORDIS y SPARQL de Wikidata) el 02/10/2026. Lo que no se pudo comprobar entonces se indica en su sitio.
> Está alineada con el enunciado del proyecto y con el **Tema 4** (ciclo de vida de un proyecto de IA, FAIR-R/CARE y procesos ETL).

## En una frase

Integrar en un almacén de datos **todas las ayudas públicas españolas (BDNS)** y **toda la financiación europea de I+D (CORDIS)** para responder **cuánto dinero público llega a la IA y a la digitalización, a quién y dónde**. El resultado es un dataset preparado para IA, que es exactamente la etapa 2 del ciclo de vida que explica el Tema 4.

**Sin recortes:** se carga la BDNS completa (todas las concesiones a personas jurídicas que publica) y CORDIS completo (H2020 y Horizon Europe, todos los temas). La IA no es un filtro: es una **etiqueta** calculada en el ETL. Lo único que no entra son las concesiones a personas físicas, y no es un recorte sino una **obligación legal** (sección 0.3).

---

## 0. ¿Es un buen proyecto? Veredicto y pruebas

### 0.1 Veredicto

**Sí. Es un proyecto fuerte para esta asignatura**, por tres razones que se pueden defender ante el tribunal:

1. **Está en el centro del temario.** El Tema 4 define la preparación de datos como pasar de datos en bruto a datos aptos para IA. Aquí hay dos fuentes en bruto, heterogéneas y sucias, que hay que integrar. Encaja con los criterios de "datos preparados para la IA" del tema: completos, válidos, consistentes y relevantes.
2. **Los problemas de calidad son reales, no inventados.** Ya los hemos visto en los datos (sección 4). El apartado 4, que vale el 20%, se rellena con ejemplos auténticos.
3. **La integración es de verdad.** El 84% de las organizaciones de CORDIS aparece en la BDNS por el CIF. No son dos datasets puestos uno al lado del otro.

**Puntos débiles.** Lo honesto es contarlos ya; cómo se cubren está en la sección 8:
- El volumen es grande: unos 8 millones de concesiones a personas jurídicas (estimación).
- La BDNS no trae la ubicación del beneficiario.
- La ventana común de las dos fuentes es solo 2022-2026.
- Solo el 6% de las organizaciones enlaza directamente con Wikidata.

### 0.2 Pruebas de factibilidad (02/10/2026)

| Qué | Cómo se ha probado | Resultado |
|---|---|---|
| API de la BDNS | `GET /concesiones/busqueda`, sin registro | ✅ JSON. **30.020.597 concesiones** en la instantánea de hoy |
| Tamaño de página | `pageSize` de 1.000, 5.000 y 10.000 | ✅ Hasta **10.000 filas por petición** (14 s, 7,3 MB) |
| Paginación profunda | Página 500 de 2023 | ✅ Funciona (21 s). ⚠️ Haciendo ráfagas de peticiones la API respondió `ERR_MANTENIMIENTO_BBDD`. Tras una pausa volvió a responder. Hay que descargar despacio |
| Descarga por días | 15/03/2023 (1.753 filas): 2,7 s | ✅ Partir por días mantiene las peticiones rápidas |
| Concesiones por año | Filtro `fechaDesde`/`fechaHasta` | 2016-2021: **0** · 2022: 1.129.153 · 2023: 1.151.195 · 2024: 1.204.094 · 2025: 19.689.610 · 2026 (hasta hoy): 6.846.545 |
| Peso de las personas físicas | NIF enmascarado (`****6859*`), en páginas de muestra | 2022-2024: ~0%. 2025: ~87%. 2026: ~72%. **Estimación con pocas páginas**: unos **8 millones de concesiones a personas jurídicas** |
| Búsqueda por texto | `descripcion=inteligencia artificial` / `Kit Digital` | ✅ 1.128 concesiones de IA y 112 convocatorias / 548.868 concesiones del Kit Digital |
| Búsqueda por beneficiario | Parámetro `nifCif` | ✅ Universidad de Alicante (`Q0332001G`): 791 concesiones |
| Detalle de una convocatoria | `GET /convocatorias?numConv=` | ✅ Trae `sectores`, `regiones`, `tiposBeneficiarios`, `mrr`, `fondos` y `presupuestoTotal` |
| CORDIS Horizon Europe | ZIP de CSV (37 MB) | ✅ 23.420 proyectos, 145.909 participaciones, 1.187 proyectos de IA |
| CORDIS H2020 | ZIP de CSV (55 MB) | ✅ **Mismas columnas.** 35.104 proyectos, 179.028 participaciones, 2.089 proyectos de IA |
| **Cruce BDNS ↔ CORDIS** | 400 organizaciones españolas de CORDIS al azar, buscadas por `nifCif` | ✅ **El 84,2% está en la BDNS.** Por tipo: universidades 100%, centros de investigación 94%, empresas 81%, organismos públicos 71%, pymes 84% |
| Cruce en Alicante | Todas las organizaciones alicantinas de CORDIS Horizon Europe | ✅ **38 de 43.** UA 791 · UMH 583 · Ayuntamiento de Novelda 250 · Baleària 209 · INESCOP 90 · AIJU 74 · AITEX 71… |
| Wikidata: municipios | Propiedad P772 ("INE code") | ✅ 38.064 entidades con código INE |
| Wikidata: organizaciones | Propiedad P5785 ("EU Participant Identification Code", que es el `organisationID` de CORDIS) | ✅ 3.967 entidades con PIC. Enlazan directamente **213 de 3.371** organizaciones españolas (6%), entre ellas la UA (Q2037040) y la UMH (Q24676) |
| Wikidata: proyectos | Propiedad P3400 ("CORDIS Project ID") | ✅ 1.904 entidades |
| Wikidata: regiones | Propiedad P605 ("NUTS code") | ✅ Existe |
| schema.org | `MonetaryGrant` | ✅ Tiene `amount` y `funder`. `ResearchProject` está en el núcleo, no en *pending* (comprobado el 26/11/2026 en la definición oficial; ver apartado 5) |

### 0.3 Aviso legal de la BDNS (leído completo el 02/10/2026)

- ✅ **Permite la reutilización**, también con fines comerciales: copia, difusión, modificación, extracción, reordenación y combinación de los datos.
- **Datos personales:** solo se pueden reutilizar con fines estadísticos o científicos **y después de disociarlos**. Las concesiones a personas físicas se descartan **en el momento de extraerlas** (no llegan a guardarse) y eso se documenta.
- **Obligaciones que hay que cumplir en el README y la memoria:**
  - Citar *"Origen de los datos: Intervención General de la Administración del Estado"*.
  - Indicar la fecha de la última actualización (la de extracción).
  - Decir que hemos disociado los datos y quién lo ha hecho.
  - No desnaturalizar la información.
  - No sugerir que la IGAE patrocina el proyecto.
- **Plazo de publicación:** las concesiones se retiran a los **4 años** (las de personas físicas, al año siguiente). Por eso no hay nada anterior a 2022.
- **Los datos son dinámicos:** se corrigen y se borran. Hay que guardar una **instantánea fechada**.
- **Uso razonable:** pueden restringir el acceso si se abusa de la API. Descargaremos con pausas y reanudación.

---

## 1. Definir el proyecto (apartado 1 · Tema 4, etapa 1)

**Temática:** finanzas públicas, emprendimiento e innovación en IA.

**Problema:** España reparte y recibe miles de millones en ayudas para IA y digitalización: Kit Digital, fondos MRR (Next Generation) y Horizon Europe. La información existe, pero está **dispersa en dos sistemas que no se hablan**: la BDNS (nacional) y CORDIS (europeo). Tienen formatos, identificadores y calidad distintos, y no hay forma sencilla de saber si el dinero llega a pymes y startups o se queda en las grandes instituciones, ni si llega a territorios como Alicante. Es un problema de **integración y preparación de datos**.

**Preguntas:**
1. ¿Cuánto dinero público se destina a IA y digitalización, y cómo evoluciona? La serie europea va de 2014 a 2026. La comparación entre nacional y europeo va de 2022 a 2026, porque la BDNS solo publica 4 años.
2. ¿Cómo se reparte por territorio? ¿Qué posición ocupan la Comunitat Valenciana y Alicante?
3. ¿Quién lo recibe: universidades, centros de investigación, grandes empresas o pymes?
4. ¿Qué organizaciones consiguen a la vez financiación nacional y europea?

**Lienzo 4W:**
- **Who (partes interesadas):**
  - Emprendedores y pymes que buscan financiación.
  - Administraciones que diseñan las ayudas (Red.es, la Generalitat, los ministerios, la Comisión Europea).
  - Periodistas y ciudadanía (transparencia).
  - Universidades y centros tecnológicos (la UA, la UMH, AITEX, AIJU…).
  - Científicos de datos que reutilizan el dataset.
- **What (problema):** la información sobre la financiación pública de la IA está fragmentada, no se puede comparar entre fuentes y tiene errores de calidad (duplicados, formatos distintos, campos vacíos, nombres con varias grafías).
- **Where (contexto):** España y la UE, con el foco en la Comunitat Valenciana y Alicante. Es el periodo del Plan de Recuperación, del Kit Digital y de Horizon Europe (2021-2027). La serie de H2020 permite mirar atrás hasta 2014.
- **Why (beneficio):**
  - Transparencia en el gasto público.
  - Detectar desequilibrios territoriales y por tipo de organización.
  - Orientar a las startups.
  - Dejar un dataset **FAIR-R**, es decir, preparado para la IA.

**Objetivos:**
- **O1.** Integrar BDNS y CORDIS en un almacén de datos con las organizaciones identificadas de forma única por su CIF.
- **O2.** Limpiar y normalizar los datos con Pentaho.
- **O3.** Etiquetar las ayudas de IA y digitalización.
- **O4.** Publicar una parte como datos enlazados (schema.org y Wikidata).
- **O5.** Responder a las preguntas con dos visualizaciones.
- **O6.** Dejar el dataset listo para un modelo, con particiones de entrenamiento y prueba.

**Casos de uso:**
- **CU1.** Una emprendedora alicantina consulta qué ayudas de IA o digitalización han recibido empresas de su tamaño y provincia.
- **CU2.** Un analista público compara la financiación de IA por habitante en cada comunidad autónoma.
- **CU3.** Un periodista localiza las organizaciones que más dinero acumulan entre las dos fuentes.
- **CU4.** Un científico de datos entrena un modelo que **recomiende ayudas** o **detecte concesiones anómalas** con el dataset preparado.

**Métricas clave.** Siguen los tres grupos del Tema 4 (diapositiva 11). La columna "Resultado" se añadió al cerrar el proyecto (09/12/2026), con consultas sobre `apd_dw` y los documentos de cada apartado:

| Grupo | Métrica | Objetivo | Resultado |
|---|---|---|---|
| **Expectativas de los casos de uso** | Porcentaje de organizaciones de CORDIS emparejadas con la BDNS | ≥ 80% (en la muestra salió un 84%) | **No se alcanza: 72,5 %** (4.364 de 6.021 organizaciones de CORDIS están en la BDNS; 74,7 % sin contar las 179 que solo tienen PIC) |
| | Porcentaje de concesiones con provincia asignada | ≥ 95% | ✅ 97,6 % (4.823.352 de 4.939.676) |
| | Porcentaje de territorios con lat/long y enlace a Wikidata (**redefinida**: se trabaja por provincia, ver apartado 2) | 100% | ✅ 52 de 52 provincias |
| | Euros de IA por habitante y por comunidad autónoma | Calculado para las 17 comunidades | ✅ Calculado para las 19 comunidades y ciudades autónomas (Q2) y para las 52 provincias (Q2p) |
| **Requisitos de confianza** | Porcentaje de nulos antes y después, por columna | Que bajen y quede documentado | ✅ `docs/calidad_datos.md` |
| | Duplicados eliminados | Medidos | ✅ 48 filas duplicadas a 0 (`docs/calidad_datos.md`) |
| | Porcentaje de CIF con dígito de control válido | ≥ 99% | ✅ 99,5 % (776.165 de 779.793) |
| | Outliers detectados y tratados | Medidos | ✅ Marcados, no borrados: 61.168 (z-score) y 115.888 (IQR) concesiones; 1.144 participaciones (IQR) |
| | Tiempo del job completo | Medido | ✅ 29 min 49 s (última carga, 09/12/2026, tras guardar el ETL en Spoon); la del 26/11 tardó 20 min 46 s |
| | Tripletas generadas y validadas | Con conteos por clase y propiedad | ✅ 9.465 tripletas, 13 clases, 30 propiedades; ShEx 941 de 941 |
| **Requisitos de gobernanza de datos** | Personas físicas almacenadas | 0 | ✅ 0 |
| | Fuente y fecha de extracción en cada registro (linaje) | 100% | ✅ 100 % (`fecha_extraccion` y `lote_carga` son NOT NULL en los dos hechos) |
| | Condiciones del aviso legal cumplidas | Las 5 | ✅ Ver §0.3 (cita y fecha en cada salida, disociación de personas físicas) |

---

## 2. Necesidades de datos y fuentes (apartado 2)

| # | Fuente | Organismo | Acceso | Formato | Tipo según el Tema 4 | Volumen | Para qué sirve |
|---|---|---|---|---|---|---|---|
| 1 | **BDNS**: concesiones y convocatorias | Ministerio de Hacienda (IGAE) | **API REST** (servicio web) | JSON | Semiestructurado | ~30 millones en total; ~8 millones a personas jurídicas (estimación) | Hecho 1: ayudas nacionales |
| 2 | **CORDIS H2020 y Horizon Europe** | Oficina de Publicaciones de la UE (**infraestructura europea**) | **Fichero** ZIP | CSV con `;` | Estructurado | 58.524 proyectos y 324.937 participaciones | Hecho 2: financiación europea y coordenadas de las organizaciones |
| 3 | **EuroSciVoc** (dentro de CORDIS) | UE | Fichero | CSV | Vocabulario controlado | — | Áreas científicas y etiqueta de IA |
| 4 | **INE**: padrón | INE | API JSON | JSON | Semiestructurado | ~8.100 municipios | Población, para calcular euros por habitante |
| 5 | **Wikidata** | Wikimedia | **SPARQL** | JSON/RDF | Datos abiertos enlazados | — | Coordenadas, NUTS, `sameAs` |
| 6 | **Staging en MySQL** | Propia | **BD** | SQL | — | — | Entrada de Pentaho, para cumplir el requisito "conectar con una BD" |

**Requisitos de calidad:**
- Importe numérico y mayor que 0.
- Fecha dentro del rango.
- CIF válido.
- Una sola organización por CIF.
- Municipio contrastado con el nomenclátor del INE.
- Codificación UTF-8.

**Redefinición de las preguntas** (el enunciado pide documentar los cambios):
- La serie temporal nacional empieza en 2022 por la retirada legal de las concesiones a los 4 años.
- Se excluyen las personas físicas porque el aviso legal obliga a disociar sus datos.

**Datos ficticios:** no hacen falta.

**FAIR-R y CARE (Tema 4):**
- Las fuentes son **encontrables** (datos.gob.es y data.europa.eu), **accesibles** (API y descarga), **interoperables** (CIF, NUTS, EuroSciVoc) y **reutilizables** (licencias abiertas).
- Las preparamos para la IA (**Readiness**) con etiquetado, linaje y metadatos.
- Por CARE (responsabilidad y ética) dejamos fuera los datos personales.

---

## 3. Almacén de datos (apartado 3): arquitectura en bus

> **Nota (09/12/2026):** esta sección es la propuesta del 02/10/2026. Lo que se construyó está en `docs/apartado3_almacen.md`, con cada cambio y su porqué.
>
> Cambios: dimensión de tipo 1 en lugar de tipo 2 (ninguna fuente trae histórico), sin tabla puente de áreas científicas y sin hecho agregado mensual (los agregados salen con `GROUP BY`).

Hay **dos tablas de hechos con dimensiones conformadas** (Tema 3: dimensiones conformadas y arquitectura en bus, diap. 90-92).

```
                 DIM_TIEMPO (día → mes → trimestre → año)
                 /                                \
HECHO_CONCESION_NACIONAL                  HECHO_PARTICIPACION_EUROPEA
 grano: 1 concesión de la BDNS             grano: 1 organización en 1 proyecto de CORDIS
 medidas: importe, ayuda_equivalente       medidas: contribucion_ue, contribucion_neta, coste_total
 degenerada: cod_concesion                 degenerada: rol (coordinador/socio)
       |        \                          /        |
       |     DIM_ORGANIZACION (conformada: CIF, PIC, nombre normalizado, forma jurídica, ¿pyme?, tipo, wikidata_id)
       |                 \                /
       |           DIM_TERRITORIO (municipio → provincia → CCAA → país; INE, NUTS, lat/long, wikidata_id)
       |                                            |
 DIM_ORGANO_CONCEDENTE                        DIM_PROYECTO (acrónimo, título, programa H2020/HE, esquema)
 (nivel1 → nivel2 → nivel3)                         |
 DIM_CONVOCATORIA (¿MRR?, finalidad,          PUENTE_PROYECTO_AREA ── DIM_AREA_CIENTIFICA
   es_ia, es_digitalizacion)                   (EuroSciVoc: ciencias naturales → informática → IA → ML …)
 DIM_INSTRUMENTO (subvención, préstamo…)
```

Las decisiones que hay que justificar:
- **Dimensiones conformadas** (Organización, Territorio y Tiempo): permiten hacer *drill-across* y comparar dinero nacional frente a europeo de la misma organización.
- **Tabla puente:** un proyecto tiene varias áreas de EuroSciVoc (relación muchos a muchos), y se reparte con un factor de ponderación.
- **Jerarquías:**
  - Territorio y EuroSciVoc tienen jerarquías **simples y estrictas**.
  - El órgano concedente tiene una jerarquía **asimétrica**: no todos los organismos tienen nivel 3.
- **Aditividad:** `importe` y `contribucion_ue` son aditivas. Los porcentajes, como la cuota de pymes, se calculan en la consulta.
- **Dimensión que cambia lentamente** (Organización, porque puede dejar de ser pyme): solución de **tipo 2**.
- **Claves subrogadas en todas las dimensiones**, también en Tiempo (Tema 3).
- **Metadatos de linaje en los hechos:** `fuente`, `fecha_extraccion` y `lote_carga`. Cumplen FAIR-R y el aviso legal.
- **Un hecho agregado mensual** (opcional), para que las visualizaciones respondan rápido (Tema 3).
- **SGBD:** MySQL 8.4, que ya está instalado. Scripts `.sql` con PK, FK, CHECK e índices en las claves ajenas y en la fecha.

---

## 4. ETL en Pentaho (apartado 4 · Tema 4, procesos ETL)

> **Nota (09/12/2026):** esta sección es la propuesta del 02/10/2026. Lo que se construyó está en `docs/apartado4_etl_pentaho.md`, con cada cambio y su porqué.
>
> Cambios: carga inicial completa que recrea el almacén en cada ejecución, sin actualización incremental (la entrega es una instantánea), y dimensiones de tipo 1.

**Nombres** (los del caso práctico del Tema 4): `ETL_INI_{DIM_x | HECHO_x | función}` para las transformaciones y `JOB_INI_{proceso}` para los jobs.

**Estrategia de carga:**
- **Carga inicial completa**, y después **actualización incremental** por fecha de alta de la BDNS (`fechaAlta`), porque la fuente cambia.
- Acumulación simple.
- Histórico de organizaciones con dimensión de tipo 2.

Cada tarea obligatoria con un **caso real que hemos encontrado**:

| Tarea obligatoria | Paso de Pentaho | Caso real |
|---|---|---|
| Conectar con BD, fichero y servicio web | REST Client, CSV file input, Table input | API de la BDNS, CSV de CORDIS y staging en MySQL |
| **Fusionar fuentes** | Stream lookup / Merge join (como en el caso de Barcelona) | CIF de la BDNS frente a `vatNumber` de CORDIS sin el prefijo `ES` (`ESB98896137` → `B98896137`). Coinciden el 84% |
| Seleccionar, filtrar y ordenar | Select values, Filter rows, Sort rows | Quitar personas físicas (`****6859*`) y ordenar por fecha |
| **Corregir errores** | Replace in string, Select values (cambio de tipo) | Coma decimal en CORDIS: `"2073781,25"` |
| | Normalización contra el nomenclátor del INE | Ciudades: `"IBI (ALICANTE)"`, `"Ibi Alicante"`, `"ALCOY ALICANTE"`, `"DENIA (ALICANTE)"`, `"Denia-Alicante"`. Al buscar "IBI" por texto también salía **"Hondarribia"**, así que no basta con buscar texto |
| **Valores que faltan** | If field value is null, Filter rows | `ecContribution` vacío en el **17%** de las participaciones de Horizon Europe |
| **Redundancia** | Unique rows, Group by | 15.889 participaciones españolas que son solo 3.371 organizaciones. El CIF `Q0332001G` aparece como `"UNIVERSITAT D'ALACANT"` y como `"UNIVERSIDAD DE ALICANTE"` |
| **Feature engineering: splitting** | Split fields | `"B95640553 VIAVANCE BIENESTAR Y DESARROLLO SL"` → CIF y nombre |
| **Feature engineering: derivar** | Formula, Value mapper | Letra del CIF → **forma jurídica** (A sociedad anónima, B sociedad limitada, G asociación, Q organismo público). Dígitos 2-3 → **provincia de registro** (03, 53 y 54 son Alicante). Euros por habitante |
| **Feature engineering: one-hot** | Formula, o un Row denormaliser | Forma jurídica, `activityType` (PRC/HES/REC/PUB/OTH) y `nivel1` (Estado/CCAA/Local) |
| **Feature engineering: binning** | Number range | Importe por tramos: <3.000, 3.000-12.000, 12.000-100.000, 100.000-1M y >1M |
| **Etiquetado** (paso 5 del Tema 4) | Regex evaluation | `es_ia`: por texto de la convocatoria en la BDNS y por EuroSciVoc en CORDIS. `es_digitalizacion`: Kit Digital y similares |
| **Enriquecer** | Stream lookup, REST/SPARQL | Lat/long desde `geolocation` de CORDIS (99% completo) y desde Wikidata para los municipios. Población del INE. `sameAs` a Wikidata |
| **Outliers** | Univariate statistics, Formula | Rango intercuartílico o z-score **por convocatoria**: en el Kit Digital, un importe fuera de 2.000-12.000 € es sospechoso. En la misma página aparecen importes de 132 € y de 486.216 € |
| **Validar** | Data validator | Dígito de control del CIF, fechas en rango, importe > 0, integridad referencial |
| **Equilibrar el conjunto** (paso 7) | Se documenta, no se modifica | La IA es una clase minoritaria: 1.128 concesiones de 30 millones. Se mide el desequilibrio y se deja para el modelo |
| **Particionar** (paso 9) | Formula | Columna `particion`: *train* hasta 2024, *test* desde 2025. Es una partición temporal |
| **Flujo de trabajo** | `JOB_INI_CARGA_COMPLETA` | Extraer → staging → dimensiones → hechos → validación → registro (log) |

**Python, justificado** (el enunciado lo permite si se explica por qué):
1. **Extraer la BDNS:** son unos 30 millones de registros por API, partiendo por días, con pausas, reintentos y reanudación si se corta. Hay que descartar las personas físicas en el momento de recibirlas, para no guardarlas nunca. Pentaho no lleva bien la paginación con reanudación a esta escala.
2. **Generar las tripletas del apartado 5** con rdflib, que ya está en el entorno `apd`.

---

## 5. Tripletas con schema.org y Wikidata (apartado 5)

| Entidad | Clase de schema.org | Propiedades | Enlace externo |
|---|---|---|---|
| Concesión de la BDNS | **`MonetaryGrant`** | `amount` (`MonetaryAmount` en EUR), `funder`, `startDate`, `identifier` | — |
| Proyecto de CORDIS | **`ResearchProject`** (si está en *pending*, `Project`) | `name`, `alternateName`, `funding`, `keywords`, `about` → área | **Wikidata P3400** (1.904 proyectos enlazados) |
| Organización | `Organization` / `CollegeOrUniversity` / `GovernmentOrganization` | `taxID`, `legalName`, `address`, `geo` (`GeoCoordinates`) | **Wikidata P5785** (PIC): 213 directos. El resto se intenta con la reconciliación de **OpenRefine**, que el enunciado menciona |
| Órgano concedente | `GovernmentOrganization` | `parentOrganization` (niveles 1 → 3) | — |
| Municipio y provincia | `City` / `AdministrativeArea` | `containedInPlace`, `geo` | **Wikidata P772** (código INE) y **P605** (NUTS) |
| Área científica | `DefinedTerm` dentro de un `DefinedTermSet` (EuroSciVoc) | `name`, `termCode`, `inDefinedTermSet` | Vocabulario controlado de la UE |

**Validación:**
- Contar las tripletas por clase y por propiedad con SPARQL (rdflib).
- Comprobar que cada `MonetaryGrant` tiene `amount` y `funder`.
- Pasar el validador de schema.org con una muestra.

---

## 6. Visualizaciones (apartado 6)

> **Nota (09/12/2026):** esta sección es la propuesta del 02/10/2026. Lo que se construyó está en `docs/apartado6_visualizaciones.md`, con cada cambio y su porqué.
>
> Cambios: Plotly para las dos figuras en lugar de Folium, el mapa sin puntos de organizaciones y el eje hasta 2027.

1. **Mapa** de euros de IA por habitante y por provincia, con un selector "nacional / europeo / total" y puntos con las organizaciones. Responde a la pregunta 2.
2. **Línea temporal** de 2014 a 2026:
   - La serie europea cubre todo el periodo. Proyectos de IA de H2020 por año de inicio: 7 en 2014, 228 en 2015, 247 en 2016, 285 en 2017, 333 en 2018, 406 en 2019 y 267 en 2020.
   - Desde 2022 se superpone la serie nacional (Kit Digital y MRR).
   - Responde a la pregunta 1.

**Herramientas:** Folium o Kepler.gl para el mapa y Plotly o Flourish para la línea temporal. Las dos se alimentan de las consultas al almacén.

---

## 7. Enfoque de IA (para la exposición)

El proyecto cubre las **etapas 1 y 2** del ciclo de vida del Tema 4 (definir el proyecto, y adquirir y preparar los datos). Las etapas 3 a 5 (modelizar, evaluar y desplegar) quedan para el modelo futuro.

El almacén funciona como **feature store**:
- variables codificadas (one-hot) y discretizadas (binning),
- etiquetas `es_ia` y `es_digitalizacion`,
- outliers marcados,
- partición *train/test*.

**Modelos posibles** (no se entrenan): un **recomendador de ayudas** para startups o un **detector de concesiones anómalas** (no supervisado).

---

## 8. Riesgos y cómo los cubrimos

| Riesgo | Cómo lo cubrimos |
|---|---|
| **Volumen sin recortes**: unos 30 millones de registros que hay que recorrer y unos 8 millones que se guardan | Descarga partida por días con `pageSize=10000` (un día típico tarda 3 s), con pausas y reanudación. **Estimación de tiempo (no medida a escala):** unas 3.000 o más peticiones, entre 2 y 6 horas, una sola vez y de noche. Carga en MySQL por lotes |
| La API corta las ráfagas (`ERR_MANTENIMIENTO_BBDD`) | Lo hemos visto. Se cubre con pausas de unos segundos entre peticiones, reintentos con espera creciente y reanudación por día |
| **GitHub no admite los datos completos**: el límite es 100 MB por fichero, y solo la BDNS cruda pesaría varios GB | En el repositorio van el código, los `.ktr`/`.kjb` de Pentaho, los scripts SQL, una **muestra**, los agregados y las tripletas. Los datos completos se regeneran con el script de extracción (reproducibilidad). Como opción, se publica el volcado limpio en Zenodo |
| Las personas físicas no se pueden filtrar en la API (no hemos encontrado parámetro) | Se descartan en memoria al recibirlas y no se guardan nunca. Se cuenta en la memoria como disociación |
| La BDNS no trae la ubicación del beneficiario | Provincia sacada del CIF y, si la organización está en CORDIS, su `geolocation` |
| La ventana común es solo 2022-2026 | La serie larga sale de CORDIS. Se documenta como redefinición de las preguntas |
| Solo el 6% de las organizaciones enlaza directamente con Wikidata | Los municipios enlazan al 100% por el código INE. Las organizaciones se intentan con la reconciliación de OpenRefine. Se reporta el porcentaje final como métrica |
| Pentaho todavía no estaba instalado (02/10) | Resuelto: Pentaho 9.4 instalado y usado en todo el apartado 4 |
| Al profesorado podría no convencerle el tema | El enunciado dice "etc." y se consensúa en clase. Llevamos este documento con las pruebas |

---

## 9. Reparto orientativo (4 personas)

Todos tienen que entender todo de cara a la defensa, pero cada uno lleva una parte:
- **Persona 1:** apartados 1 y 2, la memoria y la coordinación.
- **Persona 2:** apartado 3 (diseño del almacén y scripts SQL).
- **Persona 3:** apartado 4 (los flujos de Pentaho y la extracción de la BDNS).
- **Persona 4:** apartados 5 y 6 (tripletas, Wikidata, OpenRefine y visualizaciones).
- **Entre todos:** el apartado 8 (el repositorio).

## 10. Próximos pasos

1. **Decidir en el grupo** y **proponérselo al profesorado** en clase.
2. Instalar Pentaho.
3. Escribir el extractor de la BDNS (con reanudación) y lanzar la descarga completa una noche.
4. Diseño conceptual con los 4 pasos de Kimball, como en la Práctica 1.

## Fuentes

- BDNS: [catálogo en datos.gob.es](https://datos.gob.es/en/catalogo/e05250001-base-de-datos-nacional-de-subvenciones), [API](https://www.infosubvenciones.es/bdnstrans/api) y [aviso legal](https://www.infosubvenciones.es/bdnstrans/GE/es/avisolegal)
- CORDIS: [Horizon Europe en data.europa.eu](https://data.europa.eu/data/datasets/cordis-eu-research-projects-under-horizon-europe-2021-2027?locale=en), [CSV de H2020](https://cordis.europa.eu/data/cordis-h2020projects-csv.zip) y [CSV de Horizon Europe](https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip)
- Wikidata: [P772 (código INE)](https://www.wikidata.org/wiki/Property:P772), [P5785 (PIC)](https://www.wikidata.org/wiki/Property:P5785), [P3400 (CORDIS Project ID)](https://www.wikidata.org/wiki/Property:P3400) y [P605 (NUTS)](https://www.wikidata.org/wiki/Property:P605)
- schema.org: [MonetaryGrant](https://schema.org/MonetaryGrant), [ResearchProject](https://schema.org/ResearchProject) y [DefinedTerm](https://schema.org/DefinedTerm)
- Temario: Temas 3 y 4 de la asignatura (`TEORIA/`)
