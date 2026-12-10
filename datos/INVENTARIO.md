# Inventario de datos

Generado por `scripts/descargar.py inventario` el 04/11/2026 19:00.

## CORDIS (ficheros CSV, separador `;`)

| Tabla | H2020 | Horizon Europe | Total |
|---|---:|---:|---:|
| `euroSciVoc.csv` | 111.633 | 53.196 | 164.829 |
| `legalBasis.csv` | 65.807 | 30.840 | 96.647 |
| `organization.csv` | 179.046 | 148.155 | 327.201 |
| `policyPriorities.csv` | 0 | 114.757 | 114.757 |
| `project.csv` | 35.389 | 23.954 | 59.343 |
| `topics.csv` | 35.389 | 23.954 | 59.343 |
| `webItem.csv` | 10 | 7 | 17 |
| `webLink.csv` | 233.829 | 63.288 | 297.117 |
| **Total** | **661.103** | **458.151** | **1.119.254** |

## BDNS (API REST, concesiones; solo personas jurídicas)

Días contados: 1.749. Datos guardados: 257 MB (JSONL gzip).

| Año | Concesiones en la API | Páginas descargadas | Filas recorridas | Guardadas (jurídicas) | Descartadas (físicas) |
|---|---:|---:|---:|---:|---:|
| 2022 | 1.129.131 | 388 / 388 | 1.129.131 | 1.129.130 | 1 |
| 2023 | 1.151.147 | 392 / 392 | 1.151.147 | 1.151.147 | 0 |
| 2024 | 1.204.045 | 388 / 388 | 1.204.045 | 1.204.045 | 0 |
| 2025 | 19.673.154 | 2.192 / 2.192 | 19.682.271 | 1.006.232 | 18.676.039 |
| 2026 | 7.074.179 | 906 / 906 | 7.232.767 | 449.210 | 6.783.557 |
| **Total** | **30.231.656** | **4.266 / 4.266** | **30.399.361** | **4.939.764** | **25.459.597** |

Origen de los datos BDNS: Intervención General de la Administración del Estado. Las concesiones a personas físicas se descartan en memoria al extraerlas y no se guardan (disociación).
