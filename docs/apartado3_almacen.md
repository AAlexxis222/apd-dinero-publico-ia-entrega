# Apartado 3 · Diseño e implementación del almacén de datos

> Proyecto APD 2026-27 · "El dinero público para la IA: de Bruselas a Alicante" · Grupo: Hugo, Alex, Juanca y Alexis.
> Estado a 04/11/2026: **implementado en MySQL 8.4 y cargado con Pentaho**. Las cifras de este documento salen de consultas al almacén cargado (ver `almacen/03_consultas_comprobacion.sql`).

Ficheros:

| Fichero | Qué es |
|---|---|
| `almacen/diseno_conceptual.drawio` + `.png` | Diseño conceptual (UML de clases, como en la Práctica 1) |
| `almacen/diseno_logico.drawio` + `.png` | Diseño lógico: dos estrellas en arquitectura en bus, con tablas, claves y tipos |
| `almacen/01_staging.sql` | Zona de staging (datos en bruto de la BDNS) |
| `almacen/02_almacen.sql` | **Script de creación del almacén** (diseño físico): PK, FK, CHECK e índices |
| `almacen/diseno_eer_workbench.mwb` + `.png` | Diagrama EER del almacén físico, obtenido con *Reverse Engineer* de MySQL Workbench sobre `apd_dw` (12 tablas): comprueba que el esquema creado es el del diseño lógico |
| `almacen/03_consultas_comprobacion.sql` | Consultas que responden a las preguntas del proyecto (prueba de que el almacén sirve) |

## 1. Diseño conceptual

Seguimos los **4 pasos de Kimball** (Taller 1), una vez por cada proceso de negocio.

| Paso | Ayudas nacionales (BDNS) | Financiación europea (CORDIS) |
|---|---|---|
| 1. Proceso de negocio | Conceder una ayuda pública española a una persona jurídica | Que una organización española participe en un proyecto europeo de I+D (H2020 o Horizon Europe) |
| 2. Granularidad (alta: desglosada, *fine grain*; Taller 1 diap. 6, Tema 3 diap. 10) | Cada fila es **una concesión** de la BDNS | Cada fila es **una organización en un proyecto con un rol** |
| 3. Dimensiones | Fecha de concesión, Organización beneficiaria, Territorio, Órgano concedente, Instrumento, Convocatoria | Fecha de inicio del proyecto, Organización participante, Territorio, Proyecto |
| 4. Medidas | importe, ayuda_equivalente | contribucion_ue, contribucion_neta_ue, coste_total |

**Dimensiones conformadas** (las comparten los dos hechos): **Fecha, Organización y Territorio**. Gracias a ellas se puede hacer *drill-across* (Tema 2): comparar, para la misma organización o provincia, el dinero nacional con el europeo. Es la pregunta 4 del proyecto.

**Jerarquías** (Tema 2):

| Dimensión | Jerarquía | Tipo |
|---|---|---|
| Fecha | día → mes → trimestre → semestre → año | Simple y estricta |
| Territorio | provincia → comunidad autónoma → país | Simple y estricta |
| Órgano concedente | nivel3 → nivel2 → nivel1 (Estado / Autonómica / Local / Otros) | **Asimétrica**: los órganos de nivel1 = OTROS no tienen nivel3 (15.024 concesiones en el staging completo, `docs/calidad_datos.md`) |
| Proyecto | proyecto → programa (H2020 / Horizon Europe) | Simple |

**Aditividad** (Tema 2): todas las medidas son **aditivas**. Se pueden sumar por cualquier dimensión. Los porcentajes (cuota de pymes, euros por habitante) **no se guardan**: se calculan en la consulta.

**Parte dinámica: requerimientos sobre las jerarquías y operaciones OLAP** (Tema 2, diap. 4 y 28-35). Cada pregunta del apartado 1 se expresa sobre los niveles de las dimensiones; la consulta que la responde está en `almacen/03_consultas_comprobacion.sql`:

| Pregunta | Requerimiento | Operaciones | Consulta |
|---|---|---|---|
| P1. ¿Cuánto dinero va a IA y digitalización y cómo evoluciona? | SUM(importe) y SUM(contribucion_ue) por Fecha.año, solo IA o digitalización | *Roll-up* día → año; *slice* `es_ia = 1` o `es_digitalizacion = 1` | Q1 |
| P2. ¿Cómo se reparte por territorio? ¿Qué posición ocupan la Comunitat Valenciana y Alicante? | Euros de IA / población por Territorio | *Roll-up* provincia → comunidad; *dice* Comunitat Valenciana; *drill-down* a provincia (Alicante) | Q2, Q2p y Q2b |
| P3. ¿Quién recibe el dinero europeo de IA? | SUM(contribucion_ue) por Organización.tipo_cordis y es_pyme | *Slice* `es_ia = 1`; *pivoting* tipo × pyme | Q3 |
| P4. ¿Qué organizaciones reciben de las dos fuentes? | La misma Organización en los dos hechos | *Drill-across* por la dimensión común Organización | Q4 |

## 2. Diseño lógico: dos estrellas en arquitectura en bus

ROLAP con **esquema en estrella** (Tema 3): las dimensiones están desnormalizadas y no hay copo de nieve. Hay dos procesos de negocio (conceder una ayuda nacional; participar en un proyecto europeo), cada uno con su estrella (dos *data marts*), integrados en una **arquitectura en bus** mediante **dimensiones comunes (*conformed*)**: Fecha, Organización y Territorio (Tema 3, diap. 90-92). Por tener más de una tabla de hechos también se llama *Multi Fact Tables* (diap. 50). No es una constelación en el sentido del Tema 3 (diap. 50-54: un hecho base más hechos **agregados** por nivel), porque no guardamos tablas de hechos resumidas: los agregados salen con `GROUP BY`.

| Tabla | Tipo | Clave primaria | Contenido |
|---|---|---|---|
| `hecho_concesion` | Hecho | `cod_concesion` (dimensión degenerada) | **Grano:** una concesión. **Medidas:** `importe`, `ayuda_equivalente`. FK a las 6 dimensiones. Atributos que no son medida: `tramo_importe` (*binning*), `es_outlier` (z-score), `es_outlier_iqr`, linaje (`fecha_extraccion`, `lote_carga`) |
| `hecho_participacion` | Hecho | (`id_proyecto`, `id_organizacion`, `rol`) | **Grano:** una organización en un proyecto con un rol. **Medidas:** `contribucion_ue`, `contribucion_neta_ue`, `coste_total`. FK a 4 dimensiones. Atributos que no son medida: `tramo_contribucion`, `es_outlier_iqr`, linaje |
| `dim_fecha` | Dimensión conformada | `id_fecha` (subrogada) | 2014-01-01 a 2027-12-31 |
| `dim_organizacion` | Dimensión conformada | `id_organizacion` (subrogada) | NIF, PIC, nombre, forma jurídica, ¿pyme?, tipo CORDIS, provincia, lat/long |
| `dim_territorio` | Dimensión conformada | `id_territorio` (subrogada) | 52 provincias + "desconocida", CCAA, NUTS2, población del INE; latitud, longitud y QID de Wikidata |
| `dim_organo` | Dimensión | `id_organo` | nivel1-2-3 + *one-hot* de nivel1 |
| `dim_instrumento` | Dimensión | `id_instrumento` | Subvención, préstamo, garantía… |
| `dim_convocatoria` | Dimensión | `id_convocatoria` | Título, `es_ia`, `es_digitalizacion` |
| `dim_proyecto` | Dimensión | `id_proyecto` | Acrónimo, título, programa, esquema, fechas, área EuroSciVoc, `es_ia` |
| `aux_iqr_concesion`, `aux_iqr_participacion` | Tablas auxiliares del ETL (no forman parte del modelo multidimensional) | convocatoria / esquema | n, cuartiles 1 y 3 y límites IQR con que el job marca `es_outlier_iqr` |
| `etl_log` | Metadatos administrativos (Tema 1, diap. 82-84) | `id` | Filas cargadas por tabla en cada lote |

## 3. Diseño físico (MySQL 8.4)

- **SGBD: MySQL 8.4**, el que ya usamos en la Práctica 1 y el Taller 2.
- Codificación `utf8mb4`: los títulos de las convocatorias traen catalán, euskera y gallego.
- **Claves subrogadas** `AUTO_INCREMENT` en todas las dimensiones, incluida la de tiempo (Tema 3). La clave del sistema de origen se guarda aparte con un `UNIQUE` (por ejemplo `id_cordis` o `clave_org`), que es la que usa el ETL para buscar.
- **Claves ajenas** de los hechos a todas sus dimensiones, con un **índice** por cada una para que los *joins* vayan rápido.
- **CHECK** de dominio: importe > 0, contribuciones ≥ 0, que el *one-hot* sume 1, mes y trimestre coherentes, latitud y longitud en rango.
- **Importes en `DECIMAL(15,2)`**, no en `FLOAT`: son euros y no queremos errores de redondeo.

## 4. Decisiones justificadas

1. **Dos hechos en bus y no un único hecho.** Las dos fuentes tienen granularidades distintas: una concesión frente a una participación en un proyecto. Mezclarlas en una sola tabla obligaría a llenar de nulos la mitad de las columnas.
2. **Grano lo más fino posible** (una concesión, una participación), como recomienda Kimball. Los agregados (por año, por provincia) se calculan con `GROUP BY` y no se pierde detalle.
3. **Organización conformada por el NIF.** CORDIS trae el NIF dentro del `vatNumber` con el prefijo `ES` (`ESB98896137` → `B98896137`). Las organizaciones de CORDIS sin NIF (564 participaciones) se identifican por su PIC (`PIC:999…`).
4. **Territorio a nivel de provincia, no de municipio.** La BDNS no trae la dirección del beneficiario. La provincia sale de dos sitios:
   - del código NUTS3 de CORDIS (ver `etl/ref/ref_nuts3_provincia.csv`);
   - de los dígitos 2-3 del CIF, que indican la provincia donde se registró la entidad (ver `etl/ref/ref_cif_provincia.csv`).

   Bajar a municipio exigiría geocodificar 700.000 nombres y sería poco fiable.
5. **Cambio respecto a la propuesta: dimensión que cambia lentamente de tipo 1, no de tipo 2.** La propuesta decía tipo 2 para Organización (puede dejar de ser pyme). Al mirar los datos, ninguna fuente trae histórico: son instantáneas. Una solución de tipo 2 tendría siempre una sola versión por organización, así que nos quedamos con la de tipo 1 (sobrescribir).
6. **Cambio respecto a la propuesta: sin tabla puente de áreas científicas.** Para las preguntas basta con la etiqueta `es_ia` y el área principal del proyecto. La tabla puente con factor de ponderación (Tema 3) añadía una tabla y un ETL más sin responder a ninguna pregunta nueva.
7. **Solo organizaciones españolas de CORDIS** (35.083 de 327.201 filas). Las cuatro preguntas son sobre España.
8. **Fila "provincia desconocida" (código 99)** en vez de nulos en la clave ajena. Es el criterio de valores que faltan del Tema 6 parte 2 (diap. 10, normalizar a "Desconocido") y lo que recomienda Kimball: así ningún hecho se queda sin dimensión.
9. **Linaje en cada hecho** (`fecha_extraccion`, `lote_carga`). Lo exige el aviso legal de la BDNS (fecha de la última actualización) y forma parte de FAIR-R (Tema 4).
10. **Staging separado del almacén** (`apd_staging`). Los datos en bruto no se mezclan con los limpios, y así Pentaho cumple el requisito de leer de una base de datos.
