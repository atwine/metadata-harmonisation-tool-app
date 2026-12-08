# API overview

The backend is a FastAPI app. These are its main routes.

| Method | Path | Description |
|---|---|---|
| POST | `/api/codebook/upload` | Upload target codebook CSV |
| POST | `/api/studies/upload` | Upload a study (variables CSV + optional files). All files are checked before any is saved; a name already in use is refused with 409 |
| POST | `/api/initialise/run` | Run AI pipeline (SSE stream) |
| GET | `/api/mappings/{study}` | List variable mappings with progress |
| GET | `/api/mappings/{study}/variable/{name}` | Variable detail + recommendations |
| PUT | `/api/mappings/{study}/variable/{name}` | Save a mapping decision |
| PUT | `/api/mappings/{study}/variable/{name}/reopen` | Reopen a decided variable back to "To do" |
| POST | `/api/mappings/preview-transformation` | Test a transformation expression |
| GET | `/api/ai-config/providers` | List supported AI providers + capabilities |
| POST | `/api/ai-config/test` | Test chat + embedding connection (independently) |
| POST | `/api/ai-config/models` | Live model listing for Ollama / vLLM |
| POST | `/api/afpo/lookup` | Look up population/ethnicity values against AfPO |
| GET | `/api/afpo/check-github` | Live-check GitHub for an existing term-request issue (cached 24h; `?force=true` bypasses the cache) |
| POST | `/api/afpo/gaps/submitted` | Mark an AfPO gap as submitted to GitHub |
| POST | `/api/afpo/gaps/unsubmitted` | Clear a wrongly-set "already submitted" flag, once a live GitHub check confirms no matching issue actually exists |
| GET | `/api/afpo/issue-url` | Build the pre-filled AfPO GitHub issue URL |
| GET | `/api/afpo/ontology-status` | Current AfPO ontology version and last-sync time |
| GET | `/api/download/{study}/mapping-csv` | Download mapping table |
| GET | `/api/download/{study}/script` | Download a standalone Python script that applies the study's confirmed mappings to a full dataset |
| POST | `/api/download/transformed-data` | Download transformed dataset ZIP |
| GET | `/api/download/audit-log` | Download the append-only mapping audit trail |

Full interactive docs at `http://localhost:8000/docs` when the backend is running.
