# Informe de calidad y cobertura — dataset 2026-11-07 (SCRUM-40)

Generado con `uv run python -m pipeline.quality --date 2026-11-07` a partir de `data/dataset/2026-11-07/`.

## Cobertura por universidad

| Métrica | UC3M | UPV | UV |
|---|---|---|---|
| Grupos | 136 | 67 | 451 |
| Tipos de grupo | group 136 | institute 30, department 25, centre 12 | group 451 |
| Líneas | 1086 | 1121 | 1573 |
| Investigadores (únicos) | 2173 | 0 | 2361 |
| Pertenencias grupo–investigador | 2346 | 0 | 2564 |
| Grupos con descripción | 0 % | 0 % | 100 % |
| Grupos con ≥ 1 línea | 97 % | 100 % | 100 % |
| Grupos con investigadores | 100 % | 0 % | 97 % |
| Grupos con director identificado | 100 % | 0 % | 74 % |
| Líneas por grupo (media / mediana / máx.) | 8.0 / 7 / 43 | 16.7 / 11 / 76 | 3.5 / 3 / 10 |
| Líneas con descripción | 0 % | 91 % | 100 % |
| Idioma de grupos | en 128, desconocido 4, es 4 | es 67 | ca 450, es 1 |
| Idioma de líneas | en 1056, es 25, ca 5 | es 1116, en 3, ca 2 | ca 1571, es 2 |

## Trazabilidad y URLs

| Comprobación | UC3M | UPV | UV |
|---|---|---|---|
| URLs oficial/fuente con formato o dominio incorrecto | 0 | 0 | 0 |
| Registros sin `retrieved_at` | 0 | 0 | 0 |
| Grupos cuyo nombre es el de un investigador (error de parseo) | 0 | 0 | 0 |
| Muestra de URLs oficiales que responden (HTTP 2xx) | 10/10 | 10/10 | 10/10 |

## Problemas detectados

- **UC3M:** 4 grupos sin líneas: Nanostructured And Multifunctional Materials; Asymmetry, Persistence and Volatility in Economic Variables; Economics of Technical Change; Artistic Thought and Visual Reality
- **UV:** 2 grupos sin líneas: Grup d'Investigació en Reconeixement per a la Sostenibilitat; Grup d'Investigació en Diferenciabilitat, Renormaments i Funcions Analítiques en Espais de Banach
