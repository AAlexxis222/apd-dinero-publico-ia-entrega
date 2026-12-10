# Apartado 6 · Visualizaciones (10 %)

> Proyecto APD 2026-27 · Estado a 26/11/2026: ✅ dos figuras hechas y generadas desde el almacén recargado el 26/11 tras excluir 23 participaciones CORDIS de personas físicas (`apd_dw`, MySQL 8.4).
>
> | Figura | Responde a | Consulta | Salidas |
> |---|---|---|---|
> | 1. Evolución temporal BDNS frente a CORDIS | Pregunta 1 (¿cuánto dinero público va a IA y digitalización y cómo evoluciona?) | Q1 y Q5 | `docs/figuras/a6_evolucion_temporal.html` y `.png` |
> | 2. Mapa de euros de IA por habitante y provincia | Pregunta 2 (¿cómo se reparte por territorio? ¿qué posición ocupan la Comunitat Valenciana y Alicante?) | Q2p (nueva) y Q5 | `docs/figuras/a6_mapa_ia_por_habitante.html` (selector de capa) y un `.png` por capa (`_total`, `_nacional`, `_europeo`) |
>
> Código: `notebooks/apartado6_visualizaciones.ipynb`. Las consultas viven en `almacen/03_consultas_comprobacion.sql` (Q1 y Q2 son las de siempre; **Q2p, Q5 y Q6 se han añadido al final**) y el cuaderno las lee de ahí por su etiqueta: una sola fuente para las cifras.

**Dónde se responde cada pregunta del apartado 1.** Las dos figuras responden a P1 y P2. P3 y P4 se responden con consultas: Q3 y Q4 de `almacen/03_consultas_comprobacion.sql` sobre el almacén, y `tripletas/q3_quien_recibe.rq` y `tripletas/q4_financiadas_por_ambas.rq` sobre las tripletas (apartado 5).

| Pregunta | Dónde se responde |
|---|---|
| P1. Cuánto dinero va a IA y digitalización y cómo evoluciona | Figura 1 (Q1) |
| P2. Reparto territorial; posición de la Comunitat Valenciana y de Alicante | Figura 2 (Q2p). Alicante, puesto 35 de 52 provincias (9,8 €/hab.); Valencia, 7.ª (35,1); Castellón, 27.ª (12,4); la Comunitat Valenciana, 6.ª de 19 comunidades (23,05 €/hab., Q2) |
| P3. Quién recibe el dinero europeo de IA | Q3 (SQL) y `q3_quien_recibe.rq` (SPARQL) |
| P4. Qué organizaciones reciben de las dos fuentes | Q4 (SQL) y `q4_financiadas_por_ambas.rq` (SPARQL) |

**Cambios respecto a la propuesta** (`propuesta_BDNS_CORDIS.md` §6):
- **Plotly en lugar de Folium o Kepler.gl** (el Tema 9 enseña Folium, p.33 y p.40): con el mismo código salen el PNG estático para la memoria y el HTML interactivo con selector de capa, y las dos figuras usan la misma herramienta. El enunciado permite código propio o de terceros.
- **Sin puntos de organizaciones en el mapa:** solo las de CORDIS traen coordenadas (la BDNS no trae la ubicación del beneficiario), y cientos de miles de puntos caerían en el problema del volumen (Tema 9, p.26).
- **Eje hasta 2027:** CORDIS tiene proyectos que empiezan en 2027.

## Cómo se ejecuta

1. MySQL arrancado y el almacén cargado (`python scripts/instalar_bd.py comprobar` debe dar OK).
2. Con el entorno conda `apd` **activado** (`conda activate apd`), desde la raíz del repo:
   `python -m jupyter nbconvert --to notebook --execute --inplace notebooks/apartado6_visualizaciones.ipynb`
3. El cuaderno lee las credenciales del `.env` en tiempo de ejecución (con `read_env` de `scripts/cargar_staging_bdns.py`) y no las imprime. Escribe los HTML y PNG en `docs/figuras/`.

Aviso práctico: si se lanza `python -m jupyter` con la ruta completa del intérprete conda **sin activar el entorno**, el kernel `python3` de usuario ejecuta el `python` que haya en el PATH (aquí era un Python 3.11 de la Store sin `pymysql`) y falla con `ModuleNotFoundError`. Con el entorno activo (o el directorio del entorno al principio del PATH) funciona.

## Qué se pide y cómo se ha decidido el tipo de gráfico

El enunciado pide dos visualizaciones (mapas, gráficas o líneas de tiempo) que respondan a las preguntas del apartado 1. El Tema 9 (`APD-IA-T9-visualizacion-3.pdf`) dice que la visualización depende del objetivo (p.20: ranking, comparativas, correlaciones, distribución, evolución en el tiempo) y que se elige según **finalidad, público, uso y características del dataset** (p.25). Aplicado a este proyecto:

| Criterio (Tema 9 p.25) | Nuestro caso |
|---|---|
| Finalidad | P1 es una **evolución en el tiempo**; P2 es una **comparativa entre territorios** |
| Público objetivo | Tribunal y ciudadanía (transparencia, 4W del apartado 1): expertos en el dominio, no en visualización |
| Uso | Comunicativo (la figura estática ya cuenta la historia) y exploratorio (el HTML da el dato exacto al pasar el ratón) |
| Dataset | 4,9 M de concesiones y 35.022 participaciones, **agregadas en SQL** a 19 puntos (año) y 52 símbolos (provincia): el problema del volumen (p.26) no aparece porque no se dibuja el dato en bruto |

Con eso salen dos objetivos distintos del listado de la p.20, que es lo que conviene para que las dos figuras no sean la misma gráfica dos veces (p.30: "habitualmente es necesario utilizar múltiples visualizaciones").

## Figura 1 · Evolución temporal BDNS frente a CORDIS

![Evolución temporal](figuras/a6_evolucion_temporal.png)

**Decisiones**

| Decisión | Por qué | Tema y página |
|---|---|---|
| Gráfico de líneas con año en el eje x | La pregunta es "cómo evoluciona": "reflejan el cambio de valor de una variable con respecto al tiempo" | Tema 9, p.24 |
| **Dos paneles con el mismo eje de años**, no un eje doble | La IA de las dos fuentes tiene el mismo orden de magnitud (3,7 a 180 M€ frente a 0,05 a 127 M€) y comparte eje; la digitalización de la BDNS (de 8.002 a 183 M€) aplastaría esa escala, y CORDIS no etiqueta digitalización. Un eje doble haría que la pendiente dependiera de la escala elegida | Un solo eje de valores por panel y Tema 9, p.28 (sobrecarga de información) |
| Se dibuja **IA y digitalización**, no el total | La pregunta 1 habla de IA y digitalización; el total de la BDNS (de 42.064 a 48.928 M€ en los años completos, ayudas de todo tipo) no es "dinero para IA" | Apartado 1, pregunta 1 |
| Año incompleto = círculo hueco o barra rayada | Evita que 2026 (BDNS) y 2026-2027 (CORDIS) se lean como caídas o subidas reales | Tema 9, p.29 |
| Banda gris en 2022-2026 y aviso en el pie | La BDNS solo publica 4 años; CORDIS cubre 2014-2027 | Decisión del grupo |
| Azul = BDNS, naranja = CORDIS, etiqueta directa al final de cada línea y leyenda | Colores validados para daltonismo (ver "Paleta") y la identidad no depende solo del color | Tema 9, p.27 |

**Lectura.** Responde a la pregunta 1: el dinero europeo para IA que llega a España sube de 42,5 M€ (2015) a un máximo de 127,2 M€ (2023) y cae a 38,0 M€ en 2025; la BDNS no sigue una tendencia clara (107,5 M€ en 2022, 3,7 M€ en 2024 y 180,7 M€ en 2026, año incompleto). La digitalización de la BDNS baja cada año, de 8.001,6 M€ en 2022 (Kit Digital y fondos MRR) a 1.318,9 M€ en 2025. **Limitaciones:** (1) la serie de la BDNS depende de pocas convocatorias grandes: las dos mayores (Red.es) son el 51,7 % de todo el dinero de IA de la BDNS y las cinco mayores el 77,4 % (Q6), así que sus picos y valles son decisiones de convocatoria, no tendencia; (2) los periodos no coinciden y los años no son equivalentes (CORDIS asigna al año de inicio toda la contribución del proyecto; la BDNS, al año de la concesión); (3) "IA" es una etiqueta aproximada (palabras clave en el título de la convocatoria en la BDNS: 113 convocatorias de 215.882; área EuroSciVoc en CORDIS) y se solapa con digitalización en 11 convocatorias, por eso no se suman.

## Figura 2 · Mapa de euros de IA por habitante y provincia

![Mapa, capa total](figuras/a6_mapa_ia_por_habitante_total.png)

(Las capas nacional y europeo están en `docs/figuras/a6_mapa_ia_por_habitante_nacional.png` y `..._europeo.png`; el HTML las cambia con tres botones.)

**Decisiones**

| Decisión | Por qué | Tema y página |
|---|---|---|
| **Nivel provincia, no comunidad autónoma** | La pregunta 2 pide la posición de Alicante y la comunidad autónoma la esconde: la Comunitat Valenciana es la 6.ª de 19 comunidades con 23,05 €/habitante (Q2), pero Alicante es la 35.ª de 52 provincias con 9,8 €/habitante. La provincia es también el nivel en que el almacén guarda el territorio (`dim_territorio`) y en que el INE da la población | Tema 3 (granularidad de la dimensión territorio) |
| Variante por provincia **Q2p** (nueva, al final de `03_consultas_comprobacion.sql`) | Q2 agrupa por `ccaa` y suma las dos fuentes; Q2p devuelve una fila por provincia con las capas nacional, europeo y total por separado y conserva la fila 99 | Tema 2 (drill-across) y Tema 3 (dimensión conformada `dim_territorio`) |
| **Euros por habitante**, no euros totales | Los euros totales solo miden el tamaño de la provincia (Madrid y Barcelona suman el 55,7 % del dinero); la tasa permite comparar | Tema 9, p.22 (comparativa) |
| **Símbolos proporcionales** (área ∝ €/hab.) en las coordenadas de `dim_territorio` | Es un gráfico de burbujas sobre un mapa, que el Tema 9 cita para comparar grupos (p.22); usa el enriquecimiento de Wikidata del apartado 4 (`latitud`, `longitud` = P625) y evita cargar geometrías externas | Tema 9, p.22; apartado 4 (enriquecimiento) |
| Tres capas (total, nacional, europeo) con **un solo selector** y la misma escala de tamaño | Un círculo del mismo tamaño son los mismos €/hab. en las tres capas, así se comparan; no hay más controles | Tema 9, p.28 (sobrecarga) |
| Etiquetas solo para las 3 primeras de cada capa y las tres provincias de la Comunitat Valenciana con su puesto en esa capa, p. ej. "Alicante (35.ª)" (Alicante, además, con anillo oscuro) | Evita 52 etiquetas y responde en la propia figura a la pregunta 2 (la posición de la Comunitat Valenciana y de Alicante) | Tema 9, p.28 |
| Canarias en un recuadro con su posición real | Mantiene las coordenadas de Wikidata sin dibujar un océano vacío entre la península y las islas | Criterio propio (sin página de teoría) |
| Un color por capa (azul, naranja, aguamarina) | Colores validados (ver "Paleta"); el color identifica la capa y el tamaño el valor | Tema 9, p.27 |
| Un círculo hueco para "0 € de IA en esta capa" | Un cero no es un dato que falta; no se dibuja como si no existiera | Criterio propio (sin página de teoría) |

**La fila 99 (provincia desconocida)** no tiene población ni posición: no se puede dividir por habitante ni dibujar. No se descarta en silencio: Q2p la conserva y la figura dice cuánto queda fuera de cada capa, con las cifras de la consulta: **6,55 M€ en la capa nacional (1,55 %), 0,05 M€ en la europea (0,01 %) y 6,60 M€ en el total (0,49 %)**.

**Lectura.** Responde a la pregunta 2: el dinero de IA por habitante se concentra en Gipuzkoa (98,7 €/hab.: 17,2 de la BDNS y 81,5 de CORDIS), Madrid (63,3) y Barcelona (56,1); la mediana provincial es 12,5 €/hab. Alicante queda en el puesto 35 de 52 con 9,8 €/hab. (5,7 nacional, puesto 31, y 4,0 europeo, puesto 27); Valencia es la 7.ª con 35,1 y Castellón la 27.ª con 12,4. En la capa europea 9 provincias no reciben nada (Albacete, Cáceres, Cuenca, Lugo, Ourense, Toledo, Zamora, Ceuta y Melilla), mientras que la nacional llega a casi todas (solo Zamora y Ceuta con cero). **Limitaciones:** (1) el total suma BDNS 2022-2026 y CORDIS 2014-2027, periodos distintos, como hace Q2; (2) el dinero se asigna a la provincia de la organización beneficiaria (el ETL la saca del prefijo del CIF en la BDNS y del NUTS3 en CORDIS), así que una empresa con sede en Madrid que ejecuta el proyecto en otra provincia cuenta en Madrid; (3) las provincias con poca población exageran la tasa (Cuenca, 42,4 €/hab., es todo BDNS y suma 8,3 M€); (4) la población es la del Padrón del INE de 2021 (tabla 2852), anterior a casi todo el periodo de la BDNS; (5) las coordenadas son las de Wikidata (P625), no centroides calculados: Alicante está en (38,5; -0,5), redondeada.

## Paleta, accesibilidad y legibilidad

- Paleta categórica azul `#257de0` (BDNS, capa nacional), naranja `#f47230` (CORDIS, capa europea) y aguamarina `#00b894` (total), comprobada con un validador de contraste y daltonismo sobre todos los pares (modo claro): pasa la banda de luminosidad, el suelo de croma, la separación para daltonismo (peor par ΔE 12,6, deuteranopía) y el suelo de visión normal (ΔE 23,0). Responde al "problema del uso del color y el daltonismo" (Tema 9, p.27).
- El validador avisa de que el naranja (2,88:1) y el aguamarina (2,54:1) tienen menos de 3:1 de contraste con el fondo blanco. La compensación que exige es tener etiquetas visibles o una vista en tabla: hay etiquetas directas en las líneas y en el mapa, el HTML da el valor al pasar el ratón y el cuaderno muestra la tabla con las cifras (celda final).
- Un solo eje de valores por panel, rejilla suave, líneas de 2,5 px, marcadores de 10 px con anillo blanco para que no se pierdan donde se cruzan.
- Texto del pie siempre visible, con el aviso metodológico y las citas, también en los PNG.

## Cita obligatoria y reglas

- Toda figura lleva en el pie: "Origen de los datos: Intervención General de la Administración del Estado (BDNS). Fecha de extracción: 16/10/2026 a 04/11/2026; concesiones hasta el 15/10/2026." Las fechas salen de Q5 (mínimo y máximo de `fecha_extraccion` en `hecho_concesion`). La capa europea del mapa cita solo CORDIS (05/10/2026), porque no usa datos de la BDNS.
- **Personas físicas:** las figuras solo leen agregados por año y provincia (ningún NIF, nombre ni importe individual) sobre un almacén que ya excluye a las personas físicas.
- **Secretos:** ninguna credencial en el cuaderno ni en las salidas.

## Comprobaciones ejecutadas

| Qué | Comando | Resultado |
|---|---|---|
| Almacén cargado | `python scripts/instalar_bd.py comprobar` | todas las comprobaciones OK con las cifras de la recarga (`hecho_participacion` 35.022, `dim_organizacion` 779.972; `hecho_concesion` 4.939.676 sin cambios) |
| Coordenadas del apartado 4 | `SELECT COUNT(latitud), COUNT(longitud), COUNT(wikidata_qid) FROM dim_territorio` | 52, 52, 52 |
| Q2p coincide con Q2 | Q2 devuelve Comunidad de Madrid 63,34 y Comunitat Valenciana 23,05 €/hab.; Q2p por provincia da Madrid 63,34 | coinciden |
| Corte de la BDNS | Q5 | concesiones del 01/01/2022 al 15/10/2026; extracción del 16/10 al 04/11/2026. CORDIS: inicios del 01/01/2014 al 01/09/2027, extracción 05/10/2026 |
| El cuaderno se ejecuta entero | `python -m jupyter nbconvert --to notebook --execute --inplace notebooks/apartado6_visualizaciones.ipynb` (entorno `apd`) | código de salida 0; genera 1 HTML y 1 PNG de la figura 1, 1 HTML y 3 PNG del mapa |
| El selector del mapa direcciona todas las trazas | `assert` en el cuaderno | cada botón muestra exactamente una capa |
| Lectura visual de cada PNG | Abiertos y revisados | sin texto cortado, cita visible |

## Limitaciones

- **El HTML en un navegador** (selector de capa, información al pasar el ratón): el cuaderno comprueba la estructura de los botones, pero no se ha abierto el HTML en un navegador en esta sesión. Cómo comprobarlo: abrir `docs/figuras/a6_mapa_ia_por_habitante.html` y pulsar los tres botones.
- **Los HTML necesitan Internet** (plotly.js se carga de una CDN y el mapa base, de cdn.plot.ly). Los PNG no.
- La calidad de la etiqueta de IA (regex en la BDNS, EuroSciVoc en CORDIS) no está medida; es la del almacén.
- Si se vuelve a cargar el almacén o a rellenar las coordenadas, hay que volver a ejecutar el cuaderno: las cifras de este documento salen de la recarga del almacén posterior al 04/11/2026 (revisadas contra la salida del cuaderno tras esa recarga).

## Dependencias

El cuaderno usa `pandas`, `plotly`, `kaleido`, `pymysql`, `ipykernel` y `jupyterlab`/`nbconvert` (para ejecutarlo). Están todos en `requirements.txt` (Tema 9, p.31: "README y requirements.txt" para reutilizar).
