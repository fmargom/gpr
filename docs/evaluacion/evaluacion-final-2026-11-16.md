# Evaluación final: recomendaciones y trazabilidad — 2026-11-16 (SCRUM-78)

Generado con `uv run python -m evaluation.final`. Benchmark `evaluation/benchmark.json` v2026-11-08 (8 consultas, dataset 2026-11-07); interpretaciones del LLM fijadas en `evaluation/interpretations.json` para que el resultado sea reproducible.

## 1. Calidad del ranking

| Sistema | P@5 (≥1) | P@10 (≥1) | MRR (≥1) | P@5 (=2) | P@10 (=2) | MRR (=2) |
|---|---|---|---|---|---|---|
| búsqueda léxica (search_lexical) | 0.375 | 0.237 | 0.766 | 0.200 | 0.129 | 0.494 |
| búsqueda semántica (embeddings + search_semantic_groups) | 0.500 | 0.350 | 0.906 | 0.314 | 0.214 | 0.583 |
| búsqueda híbrida (recomendador sin LLM: semántica + léxica) | 0.475 | 0.300 | 0.823 | 0.257 | 0.157 | 0.583 |
| asistente del Sprint 1: conceptos (Gemini) + search_concepts | 0.575 | 0.350 | 0.885 | 0.343 | 0.186 | 0.725 |
| **recomendador del asistente: conceptos (Gemini) + semántica + léxica** | 0.575 | 0.388 | 0.938 | 0.371 | 0.214 | 0.743 |

«≥1»: grupos relevantes o muy relevantes; «=2»: solo muy relevantes (7 consultas con juicios de grado 2).
El sistema que usa el asistente es el de la última fila.

### Top-5 del sistema completo por consulta

| Consulta | P@5 (máx.) | 1.er relevante | Top-5 |
|---|---|---|---|
| Q1 · Data Science + aviación | 0.40 (0.40) | 1 | Aerospace Engineering Research Group (UC3M, 73 %); Institut Universitari Valencià d'investigació en Intel·ligència Artificial (UPV, 71 %); Instituto Universitario de Tecnologías de la Información y Comunicaciones (UPV, 67 %); Instituto Universitario Mixto de Tecnología Informática (UPV, 65 %); Applied Artificial Intelligence Group (GIAA) (UC3M, 64 %) |
| Q2 · IA + energía | 0.80 (1.00) | 1 | Institut Universitari Valencià d'investigació en Intel·ligència Artificial (UPV, 87 %); Instituto Universitario de Tecnologías de la Información y Comunicaciones (UPV, 77 %); Instituto Universitario Mixto de Tecnología Informática (UPV, 68 %); Departamento De Informática De Sistemas Y Computadores (UPV, 67 %); Instituto Universitario de Investigación de Seguridad Industrial, Radiofísica y Medioambiental (UPV, 66 %) |
| Q3 · Computer vision + agricultura | 0.40 (0.80) | 2 | Grup d'Investigació en Sistemes Intel·ligents i d'Altes Prestacions (UV, 61 %); Departamento De Ingeniería Rural Y Agroalimentaria (UPV, 60 %); Instituto Universitario de Tecnologías de la Información y Comunicaciones (UPV, 57 %); Instituto Universitario de Investigación en Tecnología Centrada en el Ser Humano (UPV, 56 %); Instituto Universitario de Automática e Informática Industrial (UPV, 52 %) |
| Q4 · NLP + derecho | 0.40 (0.60) | 1 | Institut Universitari Valencià d'investigació en Intel·ligència Artificial (UPV, 69 %); Justice in the social and democratic Rule of Law (UC3M, 52 %); Human Language and Accessibility Technologies (HULAT) (UC3M, 51 %); ACCURSIO (UC3M, 50 %); Society, Technology and Business Law (SOCITEC) (UC3M, 45 %) |
| Q5 · Ciberseguridad + redes | 0.40 (1.00) | 1 | Network Technologies (UC3M, 77 %); Departamento De Informática De Sistemas Y Computadores (UPV, 69 %); Departamento De Comunicaciones (UPV, 68 %); Instituto Universitario de Tecnología NanoFotónica (UPV, 58 %); Instituto de Instrumentación para Imagen Molecular (UPV, 50 %) |
| Q6 · Optimización + logística | 0.60 (1.00) | 1 | Centro de Investigación en Gestión e Ingeniería de la Producción (UPV, 80 %); Instituto Universitario Mixto de Tecnología Informática (UPV, 79 %); Instituto Universitario de Automática e Informática Industrial (UPV, 79 %); Instituto Universitario de Telecomunicación y Aplicaciones Multimedia (UPV, 71 %); Departamento De Comunicaciones (UPV, 71 %) |
| Q7 · Imágenes + cáncer | 0.60 (1.00) | 1 | Departamento De Estadística E Investigación Operativa Aplicadas Y Calidad (UPV, 95 %); Instituto Universitario de Investigación de Seguridad Industrial, Radiofísica y Medioambiental (UPV, 81 %); Instituto de Instrumentación para Imagen Molecular (UPV, 81 %); Grup d'Investigació en Desenvolupaments Diagnòstics i Terapèutics Innovadors en Tumors Sòlids (UV, 71 %); Institut Universitari Valencià d'investigació en Intel·ligència Artificial (UPV, 62 %) |
| Q8 · Satélites + incendios | 1.00 (1.00) | 1 | Instituto Universitario de Telecomunicación y Aplicaciones Multimedia (UPV, 70 %); Grup d'Investigació en Unitat de Canvi Global (UV, 65 %); Instituto Universitario de Ingeniería del Agua y del Medio Ambiente (UPV, 64 %); Grup d'Investigació en Canvi Climàtic, Riscos Meteorològics i Inputs al Sistema Hidrològic en la Mediterrànea (UV, 56 %); Departamento De Ingeniería Cartográfica Geodesia Y Fotogrametría (UPV, 56 %) |

## 2. Trazabilidad de las recomendaciones

Sobre las 40 recomendaciones del top-5 de las 8 consultas:

| Comprobación | Resultado |
|---|---|
| Con fuente oficial (URL `https` de la ficha del grupo) | 40 de 40 (100 %) |
| Con evidencia estructurada (líneas que la justifican) | 40 de 40 (100 %) |
| Con score desglosado coherente (las aportaciones suman el score) | 40 de 40 (100 %) |
| URLs oficiales distintas que responden (HTTP 2xx) | 27 de 27 (100 %) |

## 3. Duplicados

Grupos repetidos dentro de un mismo top-5: **0** (mismo id, mismo nombre normalizado o marcados como duplicados por `pipeline.dedupe`).
