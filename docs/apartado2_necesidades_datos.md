# Apartado 2 · Análisis y evaluación de las necesidades de datos

> Proyecto APD 2026-27 · "El dinero público para la IA: de Bruselas a Alicante" · Actualizado el 04/11/2026 con los datos ya descargados.
> Parte de la propuesta aprobada (`../propuesta_BDNS_CORDIS.md`, secciones 0.2, 0.3 y 2). Aquí se recoge **lo que finalmente se ha usado** y las cifras medidas.

## 1. Qué datos hacen falta para cada pregunta

| Pregunta | Datos necesarios | Fuente |
|---|---|---|
| P1. ¿Cuánto dinero va a IA y digitalización y cómo evoluciona? | Importe, fecha y etiqueta IA/digital de cada ayuda | BDNS (concesiones y título de la convocatoria) + CORDIS (contribución UE, fecha de inicio, EuroSciVoc) |
| P2. ¿Cómo se reparte por territorio? ¿Qué posición tienen la Comunitat Valenciana y Alicante? | Provincia del beneficiario y población | CIF (BDNS), NUTS3 (CORDIS), padrón del INE |
| P3. ¿Quién lo recibe? | Tipo de organización, si es pyme, forma jurídica | `activityType` y `SME` (CORDIS), letra del NIF |
| P4. ¿Quién recibe a la vez dinero nacional y europeo? | Un identificador común | NIF (BDNS) = `vatNumber` sin "ES" (CORDIS) |

## 2. Fuentes usadas: tipo, formato y volumen real

| # | Fuente | Acceso | Formato | Tipo (Tema 4) | Volumen real (04/11/2026) |
|---|---|---|---|---|---|
| 1 | **BDNS**, concesiones (IGAE) | API REST, servicio web | JSON | Semiestructurado | 30.231.656 concesiones en la API (2022 a 15/10/2026). **4.939.764 a personas jurídicas** guardadas; 25,46 M a personas físicas descartadas |
| 2 | **CORDIS H2020 + Horizon Europe** | Fichero ZIP | CSV con `;` | Estructurado | 59.343 proyectos, 327.201 participaciones (35.083 españolas), 164.829 etiquetas EuroSciVoc |
| 3 | **INE**, padrón por provincia (tabla 2852) | API REST, servicio web | JSON | Semiestructurado (JSON, Tema 4 diap. 21) | 52 provincias, año 2021 |
| 5 | **Wikidata** | SPARQL, servicio web | JSON | Semiestructurado (datos abiertos enlazados) | Coordenadas (P625) y QID de 52 provincias; enlaces `owl:sameAs` del apartado 5 |
| 4 | **Tablas de referencia** propias | Fichero | CSV | Datos de referencia (Tema 3) | 53 provincias, 62 códigos NUTS3 y 93 prefijos de CIF |

**Diferencia con la propuesta.** Wikidata (SPARQL) estaba prevista para las coordenadas de los municipios, pero el 04/11/2026 respondía `HTTP 429 – Aggressively rate-limiting during active WDQS outage`. Por eso:
- las coordenadas salen de `geolocation` de CORDIS,
- la población sale del INE,
- Wikidata se reintentó el 26/11/2026 y ya respondía: se incorporó al ETL del apartado 4 (coordenadas y QID de las provincias) y se usa en el apartado 5 (`owl:sameAs` y consulta federada).

## 3. Requisitos de calidad y cómo se miden

| Requisito | Regla | Dónde se comprueba |
|---|---|---|
| Importe válido | numérico y > 0 | Data validator + `CHECK` en MySQL |
| Fecha válida | dentro de 2014-2027 | Búsqueda en `dim_fecha` (si no la encuentra, va a rechazos) |
| Identificador válido | dígito de control del CIF | JavaScript en `ETL_INI_DIM_ORGANIZACION` (`nif_valido`) |
| Una organización por NIF | sin duplicados | Group by + `UNIQUE (clave_org)` |
| Territorio conocido | provincia de las 52 | Fila 99 = desconocida, y se mide su porcentaje |
| Codificación | UTF-8 | `utf8mb4`; comprobado que "Resolución" se guarda como `C3 B3` |
| Sin datos personales | 0 personas físicas | Descarte en la descarga y en la carga del staging |

## 4. Problemas de calidad encontrados en los datos reales

Todos están medidos sobre los datos descargados; el tratamiento está en el apartado 4.

- **BDNS** (4,23 M concesiones perfiladas):
  - Personas físicas con el NIF **sin enmascarar**, que se colaron al filtro de la API: 67 en los primeros 4,23 M perfilados y **78 en total** (las descarta el cargador del staging).
  - Beneficiarios extranjeros con saltos de línea dentro del nombre (en el staging, 82 concesiones con salto de línea en el beneficiario y 119.129 con espacios o saltos irregulares; ver `docs/calidad_datos.md`).
  - Un espacio al final de `instrumento`.
  - 13.922 filas sin `nivel3` en las 4,23 M filas perfiladas entonces; sobre el staging completo (4,94 M) son 15.024 (`docs/calidad_datos.md`, 26/11).
  - Varias grafías para un mismo NIF.
  - **10 concesiones duplicadas con importe distinto**: la BDNS las corrigió entre las dos sesiones de descarga (16/10 y 04/11). Los datos son dinámicos, como avisa la BDNS.
- **CORDIS**:
  - Importes con coma decimal.
  - `ecContribution` vacío en 1.767 participaciones (todas *associatedPartner*) y en 338 de H2020.
  - 12 proyectos sin fecha de inicio.
  - 564 participaciones de organizaciones españolas sin NIF.
  - 38 participaciones duplicadas.
  - La geolocalización viene en un solo campo (`"lat,long"`).
- **Integración** (carga completa del 04/11):
  - 4.364 organizaciones aparecen en las dos fuentes por el NIF.
  - 1.665 solo están en CORDIS, y 773.951 solo en la BDNS.
  - 776.165 de 779.980 tienen un NIF con dígito de control válido (99,5%).
  - 36.221 se quedan con provincia desconocida (4,6%).
  - 113 de las 215.882 convocatorias se etiquetan como de IA y 1.742 como de digitalización.

## 5. Redefinición de las preguntas

1. **Ventana temporal nacional: 2022-2026.** La BDNS retira las concesiones a los 4 años. La serie larga (2014-2027) sale de CORDIS.
2. **Solo personas jurídicas.** El aviso legal obliga a disociar los datos personales. Ni se guardan ni se analizan.
3. **Territorio a nivel de provincia**, no de municipio. La BDNS no trae la dirección del beneficiario.
4. **"Dinero para IA"** se aproxima con etiquetas: un título de convocatoria que menciona la IA (BDNS) o un área EuroSciVoc de IA (CORDIS). Es una aproximación y se documenta como tal.

## 6. Datos ficticios

No se usan.

## 7. Cumplimiento del aviso legal de la BDNS

- Origen de los datos: **Intervención General de la Administración del Estado**.
- Fecha de extracción: está en cada página descargada (`extraido`) y en cada hecho (`fecha_extraccion`).
- Disociación: la han hecho los autores del proyecto, en el momento de la extracción.
- No se sugiere ningún patrocinio de la IGAE.
