# Scripts de Python del proyecto

| Script | Para qué |
|---|---|
| `descargar.py` | Descarga las fuentes en bruto desde la BDNS y CORDIS (este README) |
| `cargar_staging_bdns.py` | Vuelca las páginas de la BDNS a MySQL `apd_staging`, sin transformar |
| `instalar_bd.py` | Lo usa `instalar.ps1`: carga el staging, importa el almacén y comprueba los conteos |
| `empaquetar_datos.py` | Genera los paquetes de datos del release de GitHub (solo si se actualizan los datos) |

> **No hace falta descargar nada a mano:** `instalar.ps1` baja la instantánea del 04/11/2026 del release del repo. `descargar.py` solo sirve para rehacer la extracción desde las fuentes oficiales (tarda horas y las cifras cambiarán porque la BDNS se actualiza).

# `descargar.py`: descarga de los datos del proyecto

Descarga las dos fuentes en bruto del proyecto (BDNS y CORDIS) a `datos/` y genera un inventario de lo que hay en disco. Solo usa la librería estándar de Python (3.9 o superior): no hay que instalar nada.

## Cómo lanzarlo

Desde la carpeta del repo, en una terminal (PowerShell o CMD) normal, porque tarda horas:

```
cd scripts
python descargar.py bdns
```

| Comando | Qué hace |
|---|---|
| `python descargar.py bdns` | Descarga las concesiones de la BDNS desde el 01/01/2022 hasta ayer. Solo guarda las de personas jurídicas |
| `python descargar.py cordis` | Descarga y descomprime los CSV de CORDIS (H2020 y Horizon Europe). Si ya están, no hace nada |
| `python descargar.py inventario` | Cuenta lo que hay en disco y lo escribe en `datos/INVENTARIO.md`. Es lo que hay que enseñar si el profesor pregunta qué datos tenemos |
| `python descargar.py selftest` | Comprueba que el filtro de personas físicas y el cálculo de páginas funcionan |

Opciones de `bdns` (todas opcionales):

| Opción | Por defecto | Para qué |
|---|---|---|
| `--workers 6` | 6 | Peticiones en paralelo. **No subas de 6**: con 8 la API empieza a devolver 429 |
| `--cada 30` | 30 | Segundos entre líneas de estado |
| `--cuelgue 120` | 120 | Segundos sin recibir ningún dato antes de avisar de un posible cuelgue |
| `--lento 10` | 10 | Mbit/s por debajo de los cuales marca la red como lenta |
| `--desde 2022-01-01 --hasta 2026-10-15` | todo | Para descargar solo un rango de días |

## Se puede parar cuando quieras

- **Ctrl+C**, cerrar la terminal o que se apague el ordenador: lo descargado **queda guardado**.
- Para seguir, lanza **el mismo comando**. Se salta todo lo que ya tiene y sigue por donde iba.
- Como mucho se pierden las páginas que estaban a medio bajar en ese momento (unas 6), que se vuelven a pedir.

Esto funciona porque cada página se guarda en su propio fichero en cuanto llega (memoización en disco). Una página solo cuenta como terminada cuando existe su `pXXXX.json`, y ese fichero se escribe después de los datos. Si quedan ficheros `.tmp` sueltos, son restos de un corte y se pueden ignorar o borrar.

## Qué va mostrando

Todo lo que sale en pantalla se guarda también en `datos/bdns/descarga.log`.

### Al arrancar

```
[16/10 20:19:06] ===== Descarga BDNS 2022-01-01 -> 2026-10-15 | 6 hilos | log en ...\datos\bdns\descarga.log =====
[16/10 20:19:06] Fase 1 (contar concesiones por día): 1.749 días ya contados, faltan 0
[16/10 20:19:06] Fase 2 (descargar páginas de 10.000 filas): 1.418/4.266 páginas ya en disco. Faltan 2.848 páginas = 24,43 M de 30,23 M filas.
```

- **Fase 1:** pide a la API cuántas concesiones hay cada día, para saber cuántas páginas descargar. Se guarda en `datos/bdns/conteos.json` y no se repite. La primera vez tarda unos 7 minutos.
- **Fase 2:** la descarga de verdad. Te dice cuánto hay ya en disco y cuánto falta.

### Línea de estado (cada 30 s)

```
[16/10 20:20:09] 1.423/4.266 pág. | filas 0,05 M/24,43 M (0%) | guardadas 0,00 M | 804 filas/s, 7 Mbit/s | quedan ~8 h 25 min | reintentos 0 | LENTO: la red va a 7 Mbit/s
```

| Campo | Qué significa |
|---|---|
| `1.423/4.266 pág.` | Páginas terminadas en disco, contando las de sesiones anteriores, sobre el total |
| `filas 0,05 M/24,43 M (0%)` | Filas recorridas en esta sesión sobre las que faltaban al arrancar. **Este % es el que indica cuánto queda**: las páginas tienen tamaños muy distintos |
| `guardadas` | Filas de personas jurídicas guardadas en esta sesión. En 2025 y 2026 sube muy despacio porque casi todo son personas físicas, y es normal |
| `804 filas/s, 7 Mbit/s` | Velocidad de los últimos ~5 minutos |
| `quedan ~8 h 25 min` | Tiempo estimado con esa velocidad. Los primeros minutos oscila mucho |
| `reintentos` | Peticiones repetidas desde que arrancó. Unas cuantas son normales |
| Último campo | El estado (tabla siguiente) |

### Estados

| Estado | Qué pasa | Qué hacer |
|---|---|---|
| `OK` | Todo bien y a buena velocidad | Nada |
| `arrancando (...)` | Primer minuto: las primeras páginas (unos 7 MB cada una) aún no han llegado | Esperar |
| `LENTO: la red va a X Mbit/s` | Funciona, pero la conexión limita. Con buena conexión se vieron unos 35 Mbit/s (~6.000 filas/s, unas 1,5 h en total). Con 7 Mbit/s son más de 8 h | Cable de red o acercarse al router; que nadie esté viendo vídeo o descargando a la vez. **Subir `--workers` no ayuda**: el límite es la línea |
| `PAUSA: el servidor pidió frenar...` | La API devolvió 429 (demasiadas peticiones) o un error de mantenimiento. Todos los hilos esperan juntos y luego siguen | Nada, es automático |
| `AVISO: no llega ningún dato desde hace X` | Posible cuelgue: no ha llegado ni un byte en 2 minutos | Comprueba que tienes internet. El script reintenta solo (cada petición corta a los 180 s). Si sigue así 15 minutos más, Ctrl+C y relanza |

### Otras líneas

```
  reintento 1/8 (2025-01-16 pág. 33): el servidor cortó la conexión -> espera 5 s
```
Una petición falló y se repite. Las esperas crecen: 5, 10, 20, 40, 80, 160 y 300 s. Que salgan algunas es normal; si salen sin parar, la red o la API tienen un problema.

```
  ERROR: página 2025-01-16 pág. 33 abandonada (8 intentos fallidos). Se reintentará al relanzar.
```
Esa página falló 8 veces seguidas (unos 15 minutos) y se deja para la próxima vez. Las demás siguen.

```
===== Fin de la sesión (1 h 32 min): 2.848 páginas nuevas, 24,43 M filas recorridas, 3,10 M guardadas, 0 páginas fallidas =====
BDNS completa. Siguiente paso: python descargar.py inventario
```
Al terminar. Si hay páginas fallidas, te dirá que lo relances para reintentarlas.

## Dónde quedan los datos

```
PROYECTO/datos/
├── cordis_h2020/*.csv, cordis_horizon/*.csv   CORDIS (CSV con separador ;)
├── bdns/
│   ├── conteos.json                           concesiones por día (fase 1)
│   ├── concesiones/AAAA-MM-DD/pXXXX.jsonl.gz  una concesión por línea (JSON), comprimido
│   ├── concesiones/AAAA-MM-DD/pXXXX.json      marca de página terminada y sus conteos
│   └── descarga.log                           todo lo que ha mostrado el script
└── INVENTARIO.md                              resumen generado por "inventario"
```

## Nota legal

- **Origen de los datos BDNS:** Intervención General de la Administración del Estado.
- Las concesiones a **personas físicas** se descartan en memoria al recibirlas y **nunca se escriben en disco** (disociación exigida por el aviso legal). Se reconocen porque la BDNS les enmascara el NIF (`***4845** NOMBRE...`).
- Los datos de la BDNS cambian con el tiempo: la descarga es una instantánea con fecha (`extraido` en cada `pXXXX.json`).
