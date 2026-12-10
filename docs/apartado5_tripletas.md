# Apartado 5 · Tripletas con schema.org, enlaces a Wikidata y su comprobación

> Proyecto APD 2026-27 · Estado a 26/11/2026, generado y comprobado con el notebook `notebooks/apartado5_tripletas.ipynb` (ejecutado de principio a fin con `nbconvert`, 84 s) contra el almacén `apd_dw` (MySQL 8.4):
>
> | Qué | Resultado |
> |---|---:|
> | Tripletas generadas (`tripletas/dinero_publico_ia_cv.ttl`, 448 KB) | **9.465** |
> | Clases y propiedades distintas | **13** y **30** |
> | Ayudas: concesiones BDNS + participaciones CORDIS (de IA, Comunitat Valenciana) | 282 + 222 = **504** |
> | Euros: BDNS + CORDIS | 39.685.231,87 + 76.899.997,71 |
> | Nodos que cumplen la forma ShEx (evaluados **todos**) | **941 de 941** |
> | Conteos SPARQL que cuadran con MySQL | **10 de 10** |
> | Errores del validador de schema.org en la muestra | **0** (el control negativo sí da 1) |
> | Enlaces `owl:sameAs` a Wikidata | **22** |
> | NIF de personas físicas en el Turtle | **0** |
>
> Origen de los datos de la BDNS: Intervención General de la Administración del Estado. Fecha de extracción: 16/10/2026 a 04/11/2026. CORDIS: © Unión Europea, descarga del 05/10/2026.

## Cómo se ejecuta

Desde la raíz del repo, con el entorno `apd` activado (`conda activate apd`) y MySQL arrancado:

```
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/apartado5_tripletas.ipynb
```

O abrir el notebook en Jupyter y ejecutar todo. Lee de `apd_dw` con `pd.read_sql` (credenciales del `.env`, con el mismo lector que `scripts/cargar_staging_bdns.py`), consulta Wikidata y escribe en `tripletas/`:

| Fichero | Qué es |
|---|---|
| `dinero_publico_ia_cv.ttl` | Las tripletas (Turtle) |
| `forma.shex` | La forma ShEx escrita a mano con la que se valida |
| `q1…q5_*.rq` | Las consultas SPARQL de ejemplo (la 5 es federada con Wikidata) |
| `wikidata_enlaces.csv` | Los QID obtenidos de Wikidata (y caché si el servicio no responde) |
| `muestra_validador.jsonld` | La muestra en JSON-LD que se pasa al validador de schema.org |

Si Wikidata no responde (HTTP 429 o caída), el notebook reintenta con espera y, si sigue sin responder, usa `wikidata_enlaces.csv`: el Turtle sale igual. Probado apuntando el servicio a un host inexistente.

**Ojo con el kernel:** `nbconvert` lanza el kernel `python3`, que ejecuta el `python` que haya en el PATH. Si el entorno `apd` no está activado, arranca otro Python sin las librerías y falla con `No module named 'sqlalchemy'`.

## Qué parte de los datos se transforma y por qué

El enunciado permite transformar "todos los datos o una parte". Elegimos **las ayudas de IA de la Comunitat Valenciana** porque responde a las mismas cuatro preguntas del proyecto a una escala que se puede revisar a mano, y porque es la parte que más nos interesa (Alicante).

- **IA** = la misma etiqueta del almacén: `dim_convocatoria.es_ia` (expresión regular sobre el título, BDNS) y `dim_proyecto.es_ia` (área EuroSciVoc "artificial intelligence", CORDIS).
- **Comunitat Valenciana** = provincia del hecho (`dim_territorio.cod_provincia` 03, 12 y 46).
- **Volumen:** 282 concesiones (31 convocatorias, 11 órganos), 222 participaciones en 164 proyectos, 239 organizaciones distintas y 3 provincias. 9.465 tripletas, 448 KB: cabe en git sin problema. El almacén completo (4,9 millones de concesiones) daría del orden de cien millones de tripletas, que no aportan nada nuevo al método.

## El modelo

Una ayuda = un nodo `schema:MonetaryGrant`, **con el mismo grano que los hechos del almacén** (una concesión de la BDNS; una organización en un proyecto con un rol en CORDIS). Así las dos fuentes se suman con la misma consulta (el *drill-across* del almacén, hecho en RDF) y cada cifra se puede cuadrar fila a fila con MySQL.

| Entidad (origen en `apd_dw`) | Clase schema.org | Propiedades | URI (identificador natural) | Wikidata |
|---|---|---|---|---|
| Concesión (`hecho_concesion`) | `MonetaryGrant` | `identifier`, `name` (título de la convocatoria), `amount`, `funder` → órgano, `fundedItem` → beneficiario, `subjectOf` → Dataset BDNS | `concesion/{cod_concesion}` |, |
| Participación (`hecho_participacion`) | `MonetaryGrant` | `identifier`, `name`, `amount`, `funder` → Comisión Europea, `fundedItem` → organización, `subjectOf` → Dataset CORDIS | `participacion/{id_cordis}-{NIF o pic-PIC}-{rol}` |, |
| Importe y fecha | `MonetaryAmount` (nodo en blanco) | `value` (xsd:decimal), `currency` "EUR", `validFrom` (fecha de concesión o de inicio del proyecto) |, |, |
| Proyecto (`dim_proyecto`) | `ResearchProject` | `identifier`, `name`, `alternateName` (acrónimo), `url` (ficha CORDIS), `keywords` → áreas, `funding` → participaciones, `member` → rol, `subjectOf` | `proyecto/{id_cordis}` | P3400 (*CORDIS Project ID*) |
| Rol en el proyecto | `OrganizationRole` (nodo en blanco) | `roleName` (coordinator, participant…), `member` → organización |, |, |
| Organización (`dim_organizacion`) | `CollegeOrUniversity` (CORDIS HES con "UNIVERSI" en el nombre), `EducationalOrganization` (resto de HES: institutos y centros de formación), `GovernmentOrganization` (PUB, organismo público, órgano de la Administración, corporación local) u `Organization` | `name`, `taxID` (NIF de persona jurídica), `identifier` "PIC:…", `location` → provincia, `subjectOf` → Dataset(s) | `organizacion/{NIF}` o `organizacion/pic-{PIC}` | P5785 (PIC) |
| Órgano concedente BDNS (`dim_organo`) | `GovernmentOrganization` | `name` (nivel3), `parentOrganization` → nivel2, `keywords` (nivel1: ESTADO, AUTONOMICA…) | `organo/{SHA-1 de nivel1¦nivel2¦nivel3}` |, |
| Comisión Europea | `GovernmentOrganization` | `name` | `organo/comision-europea` | Q8880 |
| Provincia (`dim_territorio`) | `AdministrativeArea` | `identifier` (código INE), `name`, `containedInPlace` → comunidad, `geo` | `provincia/{cod INE}` | QID de `dim_territorio` (P772) |
| Comunidad autónoma | `AdministrativeArea` | `identifier` (NUTS2), `name` | `ccaa/ES52` | P605 (NUTS) |
| Área científica | `DefinedTerm` en un `DefinedTermSet` (EuroSciVoc) | `name`, `termCode` (código EuroSciVoc), `inDefinedTermSet` | `euroscivoc/{código}` | IA → Q11660 |
| Fuente | `Dataset` | `name`, `url`, `license`, `creditText` (la cita), `dateModified` (extracción), `publisher` | `dataset/bdns`, `dataset/cordis` |, |

Figura del modelo en la notación del Tema 8 (p.12 y p.31): [`tripletas/modelo_rdf.png`](../tripletas/modelo_rdf.png) (se regenera con `python tripletas/diagrama_modelo.py`).

En total, **13 clases y 30 propiedades distintas** (28 de schema.org, `rdf:type` y `owl:sameAs`). Nodos por clase (consulta SPARQL del notebook): 504 `MonetaryGrant`, 504 `MonetaryAmount`, 222 `OrganizationRole`, 207 `Organization`, 164 `ResearchProject`, 46 `GovernmentOrganization` (25 beneficiarias, 19 órganos, 2 editores), 6 `DefinedTerm`, 5 `CollegeOrUniversity`, 4 `AdministrativeArea`, 3 `GeoCoordinates`, 2 `Dataset`, 2 `EducationalOrganization`, 1 `DefinedTermSet`.

**Corrección del 09/12/2026:** el tipo `HES` de CORDIS incluye institutos de secundaria y centros de formación profesional (IES Álvaro Falomir, Florida Centre de Formació), que salían como `CollegeOrUniversity`. Ahora solo es `CollegeOrUniversity` si el nombre contiene "UNIVERSI"; el resto de `HES` va como `EducationalOrganization`, su superclase (núcleo de schema.org, comprobado en `schemaorg-current-https.jsonld`). Además, todas las formas ShEx son `CLOSED`: un nodo con un predicado no declarado (una errata, por ejemplo) falla. Con los dos cambios siguen cumpliendo los 941 nodos.

## Decisiones (y en qué se apoyan)

1. **rdflib en un notebook, no OpenRefine + RDF Transform.** El Tema 8 enseña las dos (OpenRefine con la extensión RDF Transform, p.43-52; RDFLib y Jupyter entre las tecnologías de transformación, p.35; flujo de notebooks del proyecto ATRIUM, p.60). Elegimos rdflib porque: (a) lee **directamente del almacén** con SQL, sin exportar un CSV intermedio que se desincronice; (b) es **reproducible**: un comando regenera todo y las comprobaciones van en el mismo notebook; (c) el mapeo tiene lógica (clase según el tipo de organización, nodos en blanco para importe y rol, enlaces solo si hay QID) que en RDF Transform habría que hacer a mano en la interfaz y no queda versionada. OpenRefine sería la opción si hubiera que reconciliar por **nombre**, cosa que aquí evitamos a propósito (decisión 8).
2. **Espacio `https://schema.org/`** declarado con el prefijo `schema:` (Tema 8 p.9-10; es también el que usan los repositorios de ejemplo del profesor). Las diapositivas de OpenRefine muestran `http://`; la definición oficial que descargamos (`schemaorg-current-https.jsonld`) usa `https://`.
3. **Tipos y propiedades comprobados contra la definición oficial**, no supuestos: se descargó `schemaorg-current-https.jsonld` el 26/11/2026 y se miró cada término. `MonetaryGrant`, `Grant`, `ResearchProject`, `Project`, `Organization`, `EducationalOrganization`, `CollegeOrUniversity`, `GovernmentOrganization`, `AdministrativeArea`, `DefinedTerm`, `DefinedTermSet`, `Dataset`, `MonetaryAmount` y `OrganizationRole` están en el **núcleo**. Esto resuelve la duda que dejó abierta la propuesta (apartado 1): `ResearchProject` está en el núcleo, no en *pending*. `ResearchOrganization` **sí está en pending**, por eso los centros de investigación (CORDIS REC) van como `Organization`. Tres consecuencias del dominio de las propiedades:
   - `isPartOf` solo vale para `CreativeWork`, y una ayuda no lo es: cada registro enlaza su fuente con `subjectOf` (dominio `Thing`, rango `CreativeWork`).
   - `Grant` no tiene ninguna propiedad de fecha (`startDate` es de eventos, roles, series…): la fecha va en el importe, `MonetaryAmount.validFrom`.
   - `Grant` no tiene "beneficiario": se usa `fundedItem` (rango `Organization`), que es lo que la ayuda financia.
4. **URIs a partir de identificadores naturales, nunca del texto** (Tema 8 p.7: cada recurso, una URI): `cod_concesion`, id de proyecto CORDIS, NIF de persona jurídica o PIC, código INE, NUTS2 y código EuroSciVoc. Las claves subrogadas del almacén no sirven porque el almacén se recrea en cada carga y podrían cambiar. El órgano concedente es la excepción: la BDNS no le da código, así que su clave natural es la terna `nivel1|nivel2|nivel3` (la `UNIQUE uq_organo` del almacén) y la URI usa su huella SHA-1 (estable entre cargas y sin espacios ni tildes). El dominio es `https://example.org/apd/`, un marcador como en los repositorios de ejemplo del profesor: no publicamos un servidor que resuelva las URIs. Está en una sola variable (`BASE`).
5. **Mismo grano que los hechos** (Tema 3 p.9-10, granularidad): cada ayuda es un nodo, sin agregar. Las consultas agregan con `GROUP BY` igual que en SQL y los conteos se cuadran fila a fila.
6. **El rol de CORDIS con el patrón `Role` de schema.org**: proyecto → `member` → `OrganizationRole` (`roleName`) → `member` → organización. Así "quién coordina" se puede consultar sin inventar propiedades.
7. **Licencia y cita en las propias tripletas**, en un `schema:Dataset` por fuente al que apunta cada registro (patrón de los tres repositorios de ejemplo). BDNS: `license` = su aviso legal y `creditText` = "Origen de los datos: Intervención General de la Administración del Estado. Fecha de extracción: 16/10/2026 a 04/11/2026", más la disociación de personas físicas. CORDIS: `license` = Decisión 2011/833/UE de reutilización de documentos de la Comisión (`http://data.europa.eu/eli/dec/2011/833/oj`). **Comprobado** el 26/11/2026 en la API de data.europa.eu: es la licencia ("European Commission reuse notice") de las distribuciones de los dos datasets, Horizon 2020 (`cordish2020projects`) y Horizon Europe.
8. **`owl:sameAs` a Wikidata solo por identificador, nunca por nombre** (Tema 8 p.12 y p.15-18). Un enlace por nombre puede ser falso (dos "Asociación Valenciana…" distintas); por identificador es exacto. Se consulta por lotes con `VALUES` y reintento ante HTTP 429, y si un identificador devuelve más de un elemento no se enlaza (0 casos). Los QID fijos (Comisión Europea Q8880, inteligencia artificial Q11660) se comprueban por su etiqueta en la misma consulta. Resultado: 22 enlaces = 3 provincias + 1 comunidad (por NUTS ES52 → Q5720) + 16 organizaciones (por PIC) + Comisión Europea + término IA.
   - **Proyectos: 0 enlaces, y es un dato, no un fallo.** Wikidata solo tiene 1.906 elementos con P3400 (consulta del 09/12/2026); de los 59.343 proyectos del almacén están 1.795 (84 de IA), pero **ninguno** de los 164 del subconjunto.
   - **Organizaciones:** 120 de las 239 tienen PIC; 16 están en Wikidata con P5785: las cinco universidades públicas, institutos tecnológicos (AIDIMME, AIMPLAS, AITEX, INESCOP, IBV…), IVIA, la Fundación La Fe, FISABIO y ELLIS Alicante (lista en `tripletas/wikidata_enlaces.csv`).
   - **Provincias:** se usa el QID que el Apartado 4 guardó en `dim_territorio.wikidata_qid` (emparejado por código INE, P772). El notebook lo comprueba al revés (el P772 de cada QID es el código de la provincia): 3 de 3 cuadran.
9. **Personas físicas: tres barreras.** (a) Al leer, se descartan las organizaciones cuyo NIF cumple `PERSONAL_NIF` (la misma regla del cargador del staging; 0 en este subconjunto). (b) La forma ShEx exige que `taxID` sea un **CIF** (letra de persona jurídica): un DNI o NIE no la cumple. (c) Sobre el Turtle final se buscan DNI (`^[0-9]{8}[A-Z]$`) y NIE (`^[XYZ][0-9]{7}[A-Z]$`) en cada literal y cada URI, y en el texto entero: **0**. Antes se prueba que el detector caza un DNI inventado.
10. **Forma ShEx escrita a mano y evaluada sobre todos los nodos** (Tema 8 p.60 y p.71; reglas de validación de tipo, formato y vocabulario controlado del Tema 6 parte 4, p.21-23). En los repositorios de ejemplo la forma se **mina** de los propios datos con sheXer, que describe lo que los datos ya tienen; la nuestra se escribe a mano a partir del modelo de arriba, como contrato de lo que deben tener. Sale de ese modelo y PyShEx la evalúa sobre los 941 nodos con URI, forma a forma; los nodos en blanco se validan a través de su padre. Además se rompe a propósito una copia del grafo y la forma tiene que fallar.
11. **Validador de schema.org de verdad, no solo SHACL.** validator.schema.org tiene un servicio HTTP (el que usa su página) que devuelve los errores en JSON, así que el notebook le envía la muestra y cuenta errores y avisos. No hizo falta el plan B (las formas SHACL de schema.org con pyshacl).
12. **Consulta federada** con `SERVICE <https://query.wikidata.org/sparql>` (Tema 8 p.24 y p.66-67): rdflib la resolvió en una sola consulta. El notebook tiene preparado el plan B (por partes y unión con pandas) por si el servicio la rechaza.

## Comprobaciones (salida del notebook)

**Conteos SPARQL contra MySQL** (cada cifra de MySQL sale de una consulta SQL con los mismos filtros):

| Concepto | MySQL | RDF | ¿Cuadra? |
|---|---:|---:|:-:|
| Ayudas BDNS (filas del hecho) | 282 | 282 | Sí |
| Euros BDNS | 39.685.231,87 | 39.685.231,87 | Sí |
| Ayudas CORDIS (filas del hecho) | 222 | 222 | Sí |
| Euros CORDIS | 76.899.997,71 | 76.899.997,71 | Sí |
| Organizaciones beneficiarias | 239 | 239 | Sí |
| Proyectos CORDIS | 164 | 164 | Sí |
| Órganos concedentes BDNS | 11 | 11 | Sí |
| Provincias | 3 | 3 | Sí |
| Organizaciones con ayudas de las dos fuentes (q4) | 23 | 23 | Sí |
| Ayudas sin importe, financiador o beneficiario | 0 | 0 | Sí |

Los importes se leen como `DECIMAL` exacto (`coerce_float=False`) y se escriben como `xsd:decimal`: las sumas cuadran al céntimo.

**ShEx** (`tripletas/forma.shex`, PyShEx):

| Forma | Nodos | Cumplen |
|---|---:|---:|
| Concesion | 282 | 282 |
| Participacion | 222 | 222 |
| Proyecto | 164 | 164 |
| Organizacion | 239 | 239 |
| OrganoPublico | 19 | 19 |
| Provincia / Comunidad | 3 / 1 | 3 / 1 |
| Termino / Vocabulario | 6 / 1 | 6 / 1 |
| Dataset / Editor | 2 / 2 | 2 / 2 |

Nodos con URI sin evaluar: 0. **Control negativo:** al quitar el importe de una concesión y poner un DNI inventado como NIF de una organización, las dos fallan.

**La forma encontró un error real** en la primera versión: la única organización sin NIF (solo PIC) salía con `taxID "nan"^^xsd:double`, porque en Python un `NaN` cuenta como verdadero. Corregido (`pd.notna`) antes de generar el Turtle final. Es el ejemplo de por qué se valida.

**Validador de schema.org** (muestra de 65 tripletas: una concesión, una participación con su proyecto, una organización, una provincia y los dos datasets): **0 errores y 0 avisos**. Control negativo: con una propiedad mal escrita (`currencyy`) devuelve 1 error. Para repetirlo a mano: pegar `tripletas/muestra_validador.jsonld` dentro de `<script type="application/ld+json">…</script>` en https://validator.schema.org/ (pestaña "Código").

## Consultas SPARQL de ejemplo

Están en `tripletas/` y el notebook las ejecuta y muestra el resultado. Cada una responde a una pregunta del proyecto (`propuesta_BDNS_CORDIS.md`, apartado 1) para este subconjunto:

| Consulta | Pregunta | Resultado destacado |
|---|---|---|
| `q1_dinero_por_anio_y_fuente.rq` | 1. Evolución | CORDIS de 2014 a 2027; la BDNS de 2022 a 2026, con el máximo en 2025 (122 concesiones, 16,0 M€) |
| `q2_dinero_por_provincia.rq` | 2. Territorio | Valencia 90,9 M€ (25,2 nacional + 65,7 europeo), Alicante 18,4 M€ (10,8 + 7,6), Castellón 7,3 M€ (3,7 + 3,6) |
| `q3_quien_recibe.rq` | 3. Quién | 207 `Organization` 76,9 M€; 5 `CollegeOrUniversity` 38,5 M€; 25 `GovernmentOrganization` 1,2 M€; 2 `EducationalOrganization` 0 € |
| `q4_financiadas_por_ambas.rq` | 4. Las dos fuentes | 23 organizaciones; encabeza la UPV (2,4 M€ nacional + 18,1 M€ europeo) |
| `q5_federada_wikidata.rq` | 2. Por habitante (federada) | Valencia 33,55 €/hab., Castellón 11,83, Alicante 9,24 (población de Wikidata, P1082) |

La población de la q5 es la que Wikidata da hoy (P1082), no la del padrón del INE que usa el almacén: las cifras por habitante pueden diferir algo de las del Apartado 6.

## Limitaciones y lo que queda

- **URIs no resolubles:** el dominio `example.org` es un marcador. Si se publicaran los datos (por ejemplo con w3id.org), basta cambiar `BASE`.
- **Cobertura de Wikidata baja en proyectos (0 de 164) y organizaciones (16 de 239):** es lo que hay en Wikidata hoy. Una reconciliación por nombre con OpenRefine daría más enlaces, pero con riesgo de enlaces falsos; no la hemos hecho.
- **Concesiones sin área temática:** la BDNS no clasifica sus convocatorias; la marca de IA es la del almacén (regex sobre el título) y no se representa como `DefinedTerm`.
- La muestra se ha validado con el servicio HTTP de validator.schema.org; no se ha repetido pegándola en la web, que usa el mismo validador.

## Teoría en que se apoya

Tema 8 (Transformación y enriquecimiento): tripletas S-P-O (p.6), URIs (p.7), schema.org y prefijos (p.9-10), `owl:sameAs` (p.12), Wikidata (p.15-18), SPARQL y `SERVICE` (p.19-24), tecnologías de transformación (p.35), OpenRefine + RDF Transform (p.43-52), flujo de notebooks y ShEx (p.60), consulta federada (p.66-67), calidad ISO/IEC 25012 y marco reproducible con ShEx (p.70-71). Tema 3 (granularidad, p.9-10). Tema 6, parte 4 (reglas de validación, p.21-23).
