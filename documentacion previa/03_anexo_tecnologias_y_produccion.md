# Anexo tecnológico, arquitectura y puesta en producción

## 1. Principios tecnológicos

La selección tecnológica seguirá cinco criterios:

1. **Coste próximo a 0 €** durante desarrollo y demostración.
2. Uso preferente de herramientas **open source**.
3. Tecnologías conocidas y documentadas.
4. Arquitectura que permita pasar de prototipo a producción sin reescribir el proyecto.
5. Evitar infraestructura innecesariamente compleja.

## 2. Stack tecnológico propuesto

```text
FUENTES EXTERNAS
      │
      ▼
ETL EN PYTHON
      │
      ▼
PostgreSQL + pgvector
      │
 ┌────┴────┐
 ▼         ▼
SQL     Vector search
 └────┬────┘
      ▼
Recommender
      │
      ▼
FastAPI
      │
 ┌────┴────┐
 ▼         ▼
Chatbot  Dashboard
      │
      ▼
Next.js / React
```

## 3. Lenguaje principal

### Python

Usos:

- extracción;
- limpieza;
- análisis;
- embeddings;
- recomendación;
- evaluación;
- backend.

Librerías:

- pandas;
- numpy;
- httpx;
- beautifulsoup4;
- pydantic;
- sqlalchemy;
- alembic;
- sentence-transformers;
- scikit-learn;
- pytest.

Coste: **0 €**.

## 4. Backend

### FastAPI

Responsabilidades:

```text
GET /universities
GET /universities/{id}
GET /groups
GET /groups/{id}
GET /research-lines
POST /search
POST /recommend
POST /chat
GET /health
```

Ventajas:

- Python;
- OpenAPI;
- Pydantic;
- contenerización;
- coste 0 €.

## 5. Base de datos

### PostgreSQL

Almacenará:

- universidades;
- departamentos;
- centros;
- institutos;
- grupos;
- líneas;
- investigadores;
- capacidades;
- proyectos;
- publicaciones;
- oportunidades;
- fuentes;
- embeddings.

## 6. Búsqueda vectorial

### pgvector

Se utilizará para almacenar y consultar embeddings dentro de PostgreSQL.

Evita tener que mantener una segunda base de datos vectorial.

## 7. Base de datos en producción académica

### Supabase Free

Uso previsto:

- PostgreSQL gestionado;
- pgvector;
- despliegue sencillo;
- coste 0 € dentro de cuota.

## 8. ORM y migraciones

### SQLAlchemy

Para mapear entidades.

### Alembic

Para versionar cambios del esquema.

Ejemplos:

```text
001_create_universities
002_create_groups
003_create_research_lines
004_add_source_records
005_add_vector_extension
006_add_embeddings
```

## 9. Extracción

### HTTPX

Primera opción para APIs y páginas.

### BeautifulSoup

Procesamiento de HTML.

### Playwright

Solo cuando sea imprescindible ejecutar JavaScript.

## 10. Conectores por universidad

```text
connectors/
├── upv/
│   ├── extractor.py
│   ├── parser.py
│   └── mapper.py
├── uv/
│   ├── extractor.py
│   ├── parser.py
│   └── mapper.py
├── ugr/
│   ├── extractor.py
│   ├── parser.py
│   └── mapper.py
└── uc3m/
    ├── extractor.py
    ├── parser.py
    └── mapper.py
```

## 11. Embeddings

### Sentence Transformers

Se usarán embeddings open source para:

- líneas;
- grupos;
- proyectos;
- capacidades;
- consultas.

Los embeddings del corpus se generarán durante la ingesta, no en cada consulta.

## 12. LLM

### Desarrollo local

**Ollama**

Ventajas:

- ejecución local;
- coste 0 €;
- útil para desarrollo.

### Demo desplegada

**Gemini API Free Tier**

Ventajas:

- evita alojar un modelo grande;
- sencilla integración;
- adecuada para demo.

Se debe evitar enviar datos personales sensibles.

## 13. Abstracción del proveedor LLM

```text
LLMProvider
├── OllamaProvider
└── GeminiProvider
```

Variables:

```text
LLM_PROVIDER=ollama
```

o:

```text
LLM_PROVIDER=gemini
```

## 14. Función del LLM

El LLM no debe realizar el ranking.

```text
Usuario
   ↓
LLM interpreta
   ↓
perfil estructurado
   ↓
recommender
   ↓
resultados reales
   ↓
LLM redacta explicación
```

## 15. Frontend

### Next.js + React + TypeScript

Funciones:

- chatbot;
- perfil;
- resultados;
- filtros;
- dashboard;
- detalle de grupo;
- comparación.

### Tailwind CSS

Para estilos.

### shadcn/ui

Para componentes.

### Recharts

Para gráficos.

### Leaflet / MapLibre

Si se implementa mapa.

## 16. Alternativa rápida

### Streamlit

Plan B si falta tiempo.

Ventaja:

- desarrollo rápido.

Inconveniente:

- menor control de UX y arquitectura.

## 17. Control de versiones

### GitHub

Estructura:

```text
research-navigator/
├── backend/
├── frontend/
├── data/
├── notebooks/
├── connectors/
├── tests/
├── docs/
└── docker/
```

Branches:

```text
main
develop
feature/*
fix/*
```

## 18. CI/CD

### GitHub Actions

Pipeline:

```text
push / pull request
       ↓
install
       ↓
lint
       ↓
tests
       ↓
build
```

## 19. Calidad de código

- Ruff.
- pytest.
- tests unitarios.
- tests de integración.
- tests de conectores.
- tests de recomendación.

## 20. Docker

### Desarrollo local

```text
docker compose up
```

Servicios:

```text
postgres
backend
frontend
ollama (opcional)
```

## 21. Variables de entorno

```text
DATABASE_URL=
GEMINI_API_KEY=
LLM_PROVIDER=
FRONTEND_URL=
ENVIRONMENT=
LOG_LEVEL=
```

No guardar secretos en Git.

## 22. Entornos

- LOCAL.
- TEST.
- PREVIEW.
- PRODUCTION.

## 23. Producción académica

Arquitectura:

```text
INTERNET
   │
   ▼
VERCEL
Next.js
   │
   ▼
RENDER
FastAPI
   │
   ▼
SUPABASE
PostgreSQL + pgvector
   │
   ▼
GEMINI API
```

Objetivo: **0 €/mes** dentro de las cuotas gratuitas.

## 24. Frontend en producción

### Vercel

Despliegue automático desde GitHub.

```text
git push main
     ↓
Vercel build
     ↓
deployment
```

## 25. Backend público

### Render

Despliegue del backend FastAPI.

Ejemplo:

```text
https://research-navigator-api.onrender.com
```

## 26. Consideración sobre producción

El free tier debe presentarse como:

- despliegue público del MVP;
- producción académica;
- entorno de demo.

No como infraestructura empresarial con SLA.

## 27. Seguridad mínima

- secretos fuera del repositorio;
- CORS limitado;
- validación de input;
- timeouts;
- retries limitados;
- errores sin stack traces;
- no almacenar información sensible;
- no registrar claves.

## 28. Health checks

```text
GET /health
GET /ready
```

## 29. Logging

Registrar:

```text
timestamp
request_id
endpoint
duration_ms
status_code
error_type
```

## 30. Actualización periódica

No hacer scraping durante la consulta del usuario.

Correcto:

```text
JOB PROGRAMADO
 ↓
actualizar datos
 ↓
database
```

Luego:

```text
usuario
 ↓
database
 ↓
respuesta
```

## 31. Programación de ETL

### GitHub Actions Scheduled Workflows

Posibles frecuencias:

- líneas y grupos: semanal;
- información estable: mensual;
- becas y oportunidades: diaria o semanal.

## 32. Tareas de Jira — Technical Foundation

- TECH-01 crear repo.
- TECH-02 definir estructura.
- TECH-03 `.gitignore`.
- TECH-04 `.env.example`.
- TECH-05 configurar Python.
- TECH-06 entorno virtual.
- TECH-07 dependencias.
- TECH-08 FastAPI.
- TECH-09 SQLAlchemy.
- TECH-10 Alembic.
- TECH-11 pgvector.
- TECH-12 pytest.
- TECH-13 Ruff.
- TECH-14 app FastAPI.
- TECH-15 `/health`.
- TECH-16 configuración por entorno.
- TECH-17 logging.
- TECH-18 CORS.

## 33. Tareas de Jira — Database Infrastructure

- DB-01 PostgreSQL local.
- DB-02 activar pgvector.
- DB-03 crear DB.
- DB-04 usuario aplicación.
- DB-05 primera migración.
- DB-06 tabla university.
- DB-07 organizational_unit.
- DB-08 research_group.
- DB-09 research_line.
- DB-10 researcher.
- DB-11 project.
- DB-12 source_record.
- DB-13 relaciones.
- DB-14 índices.
- DB-15 columna vectorial.
- DB-16 índice vectorial.
- DB-17 seed mínimo.
- DB-18 validar migraciones.

## 34. Tareas de Jira — Embeddings

- EMB-01 seleccionar modelos.
- EMB-02 descargar modelo A.
- EMB-03 descargar modelo B.
- EMB-04 benchmark.
- EMB-05 generar embeddings.
- EMB-06 medir tiempo.
- EMB-07 medir memoria.
- EMB-08 evaluar español.
- EMB-09 evaluar inglés.
- EMB-10 evaluar valenciano.
- EMB-11 Precision@5.
- EMB-12 seleccionar modelo.
- EMB-13 documentar.
- EMB-14 crear EmbeddingService.
- EMB-15 persistir vectores.
- EMB-16 búsqueda vectorial.

## 35. Tareas de Jira — LLM

- LLM-01 interfaz LLMProvider.
- LLM-02 Ollama Provider.
- LLM-03 modelo local.
- LLM-04 prompt base.
- LLM-05 resultados estructurados.
- LLM-06 evitar respuesta sin contexto.
- LLM-07 Gemini Provider.
- LLM-08 secret API key.
- LLM-09 timeout.
- LLM-10 retry.
- LLM-11 fallback.
- LLM-12 ausencia de resultados.
- LLM-13 alucinaciones.
- LLM-14 documentar diferencias.

## 36. Tareas de Jira — Frontend

- FE-01 Next.js.
- FE-02 TypeScript.
- FE-03 Tailwind.
- FE-04 estructura.
- FE-05 layout.
- FE-06 header.
- FE-07 inicio.
- FE-08 chat.
- FE-09 mensaje usuario.
- FE-10 mensaje asistente.
- FE-11 card investigación.
- FE-12 fuente.
- FE-13 filtros.
- FE-14 loading.
- FE-15 empty.
- FE-16 error.
- FE-17 integrar API.

## 37. Tareas de Jira — DevOps

- OPS-01 Dockerfile backend.
- OPS-02 Dockerfile frontend si procede.
- OPS-03 docker-compose.
- OPS-04 PostgreSQL.
- OPS-05 healthchecks.
- OPS-06 GitHub Actions backend.
- OPS-07 Ruff.
- OPS-08 pytest.
- OPS-09 GitHub Actions frontend.
- OPS-10 build Next.js.
- OPS-11 bloquear merge si fallan tests.
- OPS-12 documentar ejecución local.

## 38. Tareas de Jira — Production Deployment

- PROD-01 crear Supabase.
- PROD-02 seleccionar región.
- PROD-03 obtener DATABASE_URL.
- PROD-04 activar pgvector.
- PROD-05 ejecutar migraciones.
- PROD-06 cargar seed.
- PROD-07 cargar dataset.
- PROD-08 verificar integridad.
- PROD-09 crear Render.
- PROD-10 conectar GitHub.
- PROD-11 build backend.
- PROD-12 variables entorno.
- PROD-13 DATABASE_URL.
- PROD-14 Gemini key.
- PROD-15 `ENVIRONMENT=production`.
- PROD-16 CORS.
- PROD-17 desplegar backend.
- PROD-18 probar `/health`.
- PROD-19 probar DB.
- PROD-20 crear Vercel.
- PROD-21 conectar frontend.
- PROD-22 configurar API URL.
- PROD-23 build frontend.
- PROD-24 desplegar.
- PROD-25 CORS frontend.
- PROD-26 test end-to-end.
- PROD-27 test chatbot.
- PROD-28 test semántico.
- PROD-29 test fuentes.
- PROD-30 test móvil.
- PROD-31 error backend.
- PROD-32 caída API externa.
- PROD-33 revisar logs.
- PROD-34 documentar URLs.
- PROD-35 checklist demo.

## 39. Tareas de Jira — Refresh

- REFRESH-01 script UPV.
- REFRESH-02 script UV.
- REFRESH-03 script UGR.
- REFRESH-04 script UC3M.
- REFRESH-05 pipeline común.
- REFRESH-06 data quality.
- REFRESH-07 evitar duplicados.
- REFRESH-08 actualizar retrieved_at.
- REFRESH-09 regenerar embeddings modificados.
- REFRESH-10 workflow programado.
- REFRESH-11 log.
- REFRESH-12 alerta de fallo.

## 40. Costes

### Desarrollo local

| Tecnología | Coste |
|---|---:|
| Python | 0 € |
| FastAPI | 0 € |
| PostgreSQL | 0 € |
| pgvector | 0 € |
| Sentence Transformers | 0 € |
| Ollama | 0 € |
| Next.js | 0 € |
| Tailwind | 0 € |
| GitHub | 0 € |
| Docker educativo | 0 € |

### Despliegue académico

| Servicio | Plan |
|---|---|
| Frontend | Vercel Hobby |
| Backend | Render Free |
| Database | Supabase Free |
| CI/CD | GitHub Actions |
| LLM | Gemini free tier |
| Embeddings | open source |

Objetivo: **0 €/mes** dentro de las cuotas.

## 41. Orden recomendado de implementación

1. Python + PostgreSQL + conector UPV.
2. Modelo de datos + ETL.
3. FastAPI + búsqueda textual.
4. Sentence Transformers + pgvector.
5. Recommender.
6. Next.js.
7. Chat + LLM.
8. Docker + tests.
9. Supabase + Render + Vercel.
10. ETL programado + monitorización + demo.

## 42. Definition of Done del producto

- aplicación pública;
- frontend desplegado;
- backend desplegado;
- DB desplegada;
- búsqueda textual;
- búsqueda semántica;
- chatbot;
- recomendaciones con datos reales;
- fuentes;
- gestión de ausencia de resultados;
- tests;
- secretos protegidos;
- logs;
- documentación local;
- documentación de despliegue;
- dataset versionado;
- release etiquetada.

## 43. Release final

Crear:

```text
v1.0-gpr
```

Con:

```text
README
arquitectura
modelo de datos
fuentes
instrucciones local
instrucciones deploy
tests
métricas
limitaciones
```
