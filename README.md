# InvestigaES — University Research Group Advisor

**InvestigaES** is a full-stack web application and AI-powered advisor that helps students and researchers find the university research group that best matches their interests, background, and career goals.

Instead of manually browsing dozens of fragmented university portals, users can search, compare, and chat with an assistant that recommends real research groups across **10 Spanish universities**—complete with explainable match scores, funding opportunities, and direct links to official university sources.

- **Live App (Production):** <https://gpr-plum.vercel.app>
- **Staging / Dev:** <https://gpr-git-develop-ordantis-8590s-projects.vercel.app>
- **API Documentation (OpenAPI):** <https://gpr-api-prod.onrender.com/docs>

> *Note: The product is named **InvestigaES**, while internal identifiers (the `gpr` repository, environment variables, and cloud services) keep the original project code name.*

---

## Why I Built This

Finding the right research group for a thesis, PhD, or fellowship is surprisingly hard: information is scattered across university websites, publication databases, and grant portals, often with inconsistent formats.

I built **InvestigaES** as an end-to-end product to solve this problem—covering everything from **automated data collection and enrichment** to **hybrid search, explainable AI recommendations, and a clean, modern web interface**.

---

## Key Features

- **Conversational Advisor (`/chat`):** Users describe what they are looking for in plain language. The assistant interprets their intent, recommends matching groups with numbered citations, compares options, and highlights relevant grants.
- **Smart Search & Explorer (`/explorar`):** Combines traditional keyword search with semantic (meaning-based) search and filters so users find relevant groups even if they don't know the exact academic terminology.
- **Explainable Match Scores:** Every recommendation explains *why* it was chosen, breaking down the score across clear criteria rather than acting as a black box.
- **Detailed Group Profiles (`/grupos/[id]`):** Displays research lines, team members, publications, related EU projects, active opportunities (scholarships/contracts), and a link to the official source.
- **Personalized Reports (`/informe`):** Generates a printable report with top alternatives, trade-offs, radar charts, collaboration networks, and a geographic view.
- **Side-by-Side Comparison & Map (`/comparar`, `/universidades`, `/mapa`):** Lets users compare groups or universities directly and explore research coverage on an interactive map.

---

## Tech Stack & Skills Demonstrated

This project showcases my experience across **full-stack web development, backend APIs, data engineering, applied AI, and DevOps**:

| Area | Technologies & Practices |
|---|---|
| **Frontend & UI** | **Next.js 15**, **React 19**, **TypeScript**, **Tailwind CSS v4**, **Leaflet** (interactive maps), responsive & accessible design (WCAG AA, light/dark themes) |
| **Backend & API** | **Python 3.11**, **FastAPI**, **Pydantic**, RESTful API design with interactive OpenAPI/Swagger documentation |
| **Database & Search** | **PostgreSQL** with **`pgvector`** (hosted on **Supabase**), combining full-text keyword search and vector similarity search |
| **Applied AI & NLP** | **Google Gemini** (with optional local **Ollama** support) for query understanding and natural-language summaries, plus **ONNX Runtime** for local text embeddings |
| **Data Engineering (ETL)** | Automated Python scraping and enrichment pipelines integrating **10 university portals** (including Dialnet CRIS) with **OpenAlex** (publications), **CORDIS** (EU projects), and **AEI / BDNS** (Spanish funding calls) |
| **DevOps & Deployment** | **Docker & Docker Compose**, **GitHub Actions** (CI testing + scheduled ETL jobs), **Vercel** (frontend), **Render** (backend) |
| **Testing & Quality** | **`pytest`**, **`ruff`** (linting & formatting), **ESLint / TypeScript**, and a custom **evaluation suite** measuring search precision, ranking quality, and AI hallucination prevention |

---

## How It Works (High-Level Architecture)

```text
University Portals & Public APIs (OpenAlex, CORDIS, AEI/BDNS)
        │
        ▼
  [ ETL Pipeline ]  ──► Scheduled via GitHub Actions (collects, cleans & enriches data)
        │
        ▼
  [ PostgreSQL + pgvector ]  ──► Stores structured profiles & semantic embeddings (Supabase)
        │
        ▼
  [ FastAPI Backend ]  ──► Hybrid search, explainable ranking, reports & AI chat (Render)
        │
        ▼
  [ Next.js Web App ]  ──► Interactive UI, comparisons, maps & chat interface (Vercel)
```

### How the AI Assistant Retrieves Information

The LLM does not query the database or invent answers on its own. Instead, the backend orchestrates a **structured Retrieval-Augmented Generation (RAG) pipeline**:

1. **Intent & Query Extraction:** The LLM first translates the user's message into structured search criteria (research topics, user background, preferred or excluded universities, and cities).
2. **Deterministic Retrieval & Ranking:** The FastAPI backend—not the LLM—searches PostgreSQL + `pgvector` using **hybrid search** (combining keyword matching with semantic vector similarity) and ranks the results using a transparent, deterministic scoring model.
3. **Grounded Response & Validation:** The top verified results are passed to the LLM to write a natural-language answer with numbered citations (`[n]`). Before returning the message, the backend validates the response against the retrieved records and automatically falls back to a safe template if anything looks off.

### Repository Structure

- `frontend/` — Next.js + TypeScript web application
- `backend/app/` — FastAPI server (search, recommendations, chat, reports, comparisons, network)
- `connectors/` — Modular data connectors with polite scraping (`robots.txt` compliance and rate limiting)
- `pipeline/` — End-to-end ETL workflow (scrape, quality checks, deduplication, enrichment, and database loading)
- `db/` — Idempotent SQL schema, search functions, row-level security (RLS), and seed data
- `evaluation/` — Automated benchmarks for search relevance, URL validity, duplicates, and AI grounding
- `tests/` — Automated unit and database integration tests (`pytest`)

---

## Engineering Highlights

- **AI with Guardrails (No Black-Box Rankings):** The LLM (Gemini) is only used to interpret user intent and write clear explanations. **All ranking and ordering are handled deterministically** by the recommendation engine, and every entity mentioned in chat is verified against the database (0 unsupported entities in benchmark tests).
- **Graceful Degradation:** If no LLM API key is provided, the chat and report features automatically fall back to structured templates. If semantic embeddings are disabled, the platform seamlessly falls back to keyword search.
- **Responsible Data Collection:** Built with a polite HTTP client that respects `robots.txt`, enforces rate limits, avoids blocked portals rather than bypassing them, and never stores personal emails or phone numbers.
- **Measured Quality:** Evaluated with an internal benchmark suite tracking Precision@5, MRR (Mean Reciprocal Rank), duplicate rates, and source link availability, alongside CI checks running on every pull request against a live `pgvector` container.

---

## Running Locally

### Option 1: Docker (Recommended)

```bash
cp .env.example .env              # Optional: add GEMINI_API_KEY and Supabase vars
SEED=1 docker compose up --build  # Starts Postgres (pgvector), FastAPI, and Next.js with sample data
```

Once running:
- **Web App:** `http://localhost:3000`
- **API Docs:** `http://localhost:8000/docs`
- **Health Check:** `curl -i http://localhost:8000/ready`

To stop and clean up:
```bash
docker compose down -v
```

### Option 2: Manual Setup

Requires [`uv`](https://docs.astral.sh/uv/), Node.js 20+, and PostgreSQL with `pgvector`.

```bash
# 1. Backend & Database
uv sync && cp .env.example .env
export DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr
make db-schema
make db-seed
uv run uvicorn backend.app.main:app --reload

# 2. Frontend (in a separate terminal)
cd frontend && npm ci && npm run dev
```

### Running Tests & Checks

```bash
uv run ruff check . && uv run ruff format --check . && uv run pytest -q
cd frontend && npm run lint && npm run build
```

---

## Documentation & Limitations

- Detailed technical documentation (architecture, data model, ETL, evaluation benchmarks, and deployment guides) is available in [`docs/`](docs/) *(written in Spanish)*.
- Known scope and limitations—such as university coverage, free-tier hosting constraints, and inferred project links—are transparently documented in [`docs/limitaciones.md`](docs/limitaciones.md).
