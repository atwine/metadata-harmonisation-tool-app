# Developer guide

For people who want to read, change or run the code directly. If you only want to use the tool, the [README](../README.md) is all you need.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TanStack Start + Router, TanStack Query, Zustand, Tailwind v4, react-joyride (onboarding tour) |
| Backend | FastAPI, Python 3.12, Pydantic v2, Pandas |
| AI providers | Ollama (local), vLLM (self-hosted, OpenAI-compatible), OpenAI, Anthropic, Azure OpenAI — chat and embedding models are configured independently and can each point at a different provider |
| Embeddings | Cosine similarity, weighted 0.8 × description + 0.2 × variable name |
| Ontology matching | Exact → synonym → fuzzy (rapidfuzz) lookup against the AfPO `.obo` ontology file |


## Project structure

```
.
├── backend/                   # FastAPI application
│   ├── core/
│   │   ├── ai_provider.py     # Provider wrapper (Ollama / vLLM / OpenAI / Anthropic / Azure)
│   │   ├── config.py          # Per-slot provider config + client construction
│   │   ├── afpo_lookup.py     # AfPO .obo parser + exact/synonym/fuzzy lookup + auto-refresh from upstream
│   │   ├── afpo_gap_reporter.py  # Pre-filled GitHub issue URL builder
│   │   ├── afpo_github_check.py  # Live GitHub search — the cross-installation duplicate-request guard
│   │   ├── descriptions.py    # Phase 2: AI description generation
│   │   ├── recommendations.py # Phases 1, 3–5: embeddings + semantic search
│   │   ├── transform_engine.py
│   │   └── transformation_utils.py  # SafeEvaluator (no eval())
│   ├── models/schemas.py      # Pydantic request/response models
│   ├── routers/               # FastAPI routers
│   │   ├── afpo.py            # AfPO lookup + gap submission
│   │   ├── ai_config.py       # Providers, connection test, live model listing
│   │   ├── codebook.py
│   │   ├── download.py
│   │   ├── initialise.py      # SSE streaming endpoint
│   │   ├── mappings.py        # Core mapping CRUD + audit trail
│   │   └── studies.py
│   ├── storage/
│   │   ├── db.py              # SQLite (mapping records, audit trail, AfPO gap log)
│   │   └── files.py
│   ├── main.py
│   ├── requirements.txt
│   └── Dockerfile
├── data/ontologies/           # AfPO ontology data (afpo-base.obo)
├── docs/
│   ├── docker.md               # Docker Compose walkthrough (data location, troubleshooting)
│   ├── development.md          # This page
│   ├── api.md                  # API overview
│   ├── audit-trail.md          # What the audit trail records
│   ├── input-file-format.md    # Column names, sizes and REDCap conversion for the CSV/PDF inputs
│   └── harmonisation_spec.md   # Rebuild spec / architecture reference
├── example_data/              # Sample codebooks + studies for local testing
├── src/                       # React frontend
│   ├── api/client.ts          # Typed API client + TanStack Query hooks
│   ├── components/
│   │   ├── Sidebar.tsx         # Nav, AI Configuration panel, PageHeader + the workflow step strip
│   │   ├── ProductTour.tsx     # Themed react-joyride wrapper + the "Take a tour" replay button
│   │   └── ui/alert-dialog.tsx # shadcn AlertDialog — used for destructive-action confirmations
│   ├── hooks/useProductTour.ts # Per-page tour seen-state (localStorage) + replay control
│   ├── routes/                # File-based routing (TanStack Router)
│   │   ├── upload-codebook.tsx
│   │   ├── upload-studies.tsx
│   │   ├── initialise.tsx     # Includes the AfPO opt-in toggle and the Danger Zone (Clear Workspace)
│   │   ├── map-studies.tsx    # Includes the AfPO population-mapping sub-section
│   │   └── download-results.tsx
│   ├── stores/                # Zustand stores
│   │   ├── aiConfigStore.ts
│   │   ├── mappingStore.ts
│   │   └── wizardStore.ts     # afpoMappingEnabled, relationalModeEnabled — session-only toggles
│   ├── styles.css             # Design tokens (colors, the text-xs..xl type scale)
│   └── types.ts
├── tests/                     # Access tests (test_access.py) + known-failure list (conftest.py)
├── ACCESS.md                  # Who may do what; ACCESS-AUDIT.md / LAUNCH-CHECK.md hold the audit findings
├── docker-compose.yml         # Full-stack local packaging — builds the app from source
├── docker-compose.hub.yml     # Same stack from prebuilt images (download this one file and run)
├── Dockerfile.frontend
└── run_backend.py             # Entry point — runs uvicorn from project root
```

## Running with Docker, built from source

For developers, or anyone who wants to read or change the code. This builds the app
on your own computer, which is slower (it downloads and compiles packages) but needs
nothing from Docker Hub.

```bash
git clone https://github.com/atwine/metadata-harmonisation-tool-app.git
cd metadata-harmonisation-tool-app
docker compose up
```

Run that last command from *inside* the cloned folder — `docker compose` looks for
`docker-compose.yml` in whatever directory you're in, and that file lives at the
top level of this repo. The app is then at <http://localhost:8080>.

Already running the download-and-run version from the README on this computer? Stop it first (run `docker compose -f docker-compose.hub.yml down` in its folder), because both use ports 8000 and 8080. The two are completely separate: each keeps its own copy of the AI models and its own `harmonisation-data` folder. To bring your existing work across, copy your old `harmonisation-data` folder into the new folder before you start.

See [docker.md](docker.md) for the full walkthrough, including where your data lives, how to back it up, and troubleshooting.

## Running without Docker

### Prerequisites

- Python 3.10+
- Node.js 18+
- An AI provider: [Ollama](https://ollama.com) (free, local), a self-hosted vLLM server, or an OpenAI / Anthropic / Azure OpenAI API key

### Backend

```bash
# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1   # Windows
# source .venv/bin/activate  # macOS/Linux

pip install -r backend/requirements.txt

python run_backend.py
# → http://localhost:8000
# → Swagger docs: http://localhost:8000/docs
```

### Frontend

```bash
npm install
npm run dev
# → http://localhost:5173
```

### Environment

Create `.env.local` in the project root (already gitignored):

```
VITE_API_URL=http://localhost:8000
```

Optional backend env var: `GITHUB_TOKEN` — a personal access token to raise the AfPO
duplicate-check's GitHub search rate limit from 10 requests/minute (unauthenticated) to
30/minute. Not required.

## Branches

- **`main`** — protected; only updated via a reviewed PR from `staging`.
- **`staging`** — pushed to directly from `development`, no PR required.
- **`development`** — active work happens here.

