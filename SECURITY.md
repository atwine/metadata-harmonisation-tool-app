# Security

This tool runs on a researcher's own computer and handles participant-level health data (study
CSVs, example data, mappings and exports). It has no user accounts. The rules for who may reach
what are in [ACCESS.md](ACCESS.md).

## 1. Reporting a security problem

- Please do **not** open a public GitHub issue for a security problem or post participant data,
  keys or file contents anywhere public.
- Report it privately with GitHub's **Report a vulnerability** button, on the
  [Security tab](https://github.com/atwine/metadata-harmonisation-tool-app/security/advisories/new)
  of this repository. Only the maintainers can read what you send. You need a GitHub account.
- What to include: what you saw, which version (see [CHANGELOG.md](CHANGELOG.md)), and how to
  reproduce it. Do not attach real participant data.

## 2. First steps in an incident

If you run the tool and think your copy or its data was reached by someone else, do these first,
in this order. They are safe to do while you work out what happened.

1. **Take the app offline.** From the folder that holds your compose file:
   ```bash
   docker compose down                              # built from source
   docker compose -f docker-compose.hub.yml down    # prebuilt download-and-run
   ```
   This stops the containers and keeps your data in `./harmonisation-data/`. A manual install:
   close the terminals running the backend (`python run_backend.py`) and the frontend.
2. **Disconnect the computer from the network** if you think someone else got in (Wi-Fi off or cable out).
3. **Keep the evidence.** Do not delete `harmonisation-data/` or the logs. Make a copy first with
   `scripts/backup.sh` or `scripts/backup.ps1` (see [docs/docker.md](docs/docker.md)). A backup
   holds participant data, so store it privately.
4. **Write down** the time, what you noticed, and which studies were loaded.
5. **Tell the people responsible for the data.** Who must be told, and how soon, is set by your
   institution and by the data-sharing agreements of the studies you loaded, not by this tool.

## 3. Rotating keys

The app stores almost no secrets. Where each one lives and how to replace it:

| Secret | Where it lives | How to rotate |
|---|---|---|
| AI provider keys (OpenAI, Anthropic, Azure OpenAI, vLLM) | Typed into the AI Configuration panel. The app does **not** save them; they are asked for again after a page reload. | Create a new key at the provider, then revoke the old one there. Also check the provider's usage page for use you did not make. |
| `GITHUB_TOKEN` (optional, used for the AfPO duplicate check) | A `.env` file next to `docker-compose.yml`, or your shell. The `.env` file is ignored by git. | Revoke the token in your GitHub account settings, create a new one with no extra permissions, update `.env`, then `docker compose up -d`. |
| `DOCKERHUB_TOKEN` (maintainers only) | A GitHub repository secret, used by the publishing workflow. | Revoke in Docker Hub, create a new access token with Read and Write access, replace the repository secret. |

There are no passwords or login sessions to revoke: the tool has no accounts. If the app was ever
opened to a network on purpose (`MHT_BIND_ADDRESS=0.0.0.0`, see [docs/docker.md](docs/docker.md)),
treat everyone who was on that network during that time as having had access.

## 4. After an incident in the tool itself

- The app and its dependencies are updated if the problem came from them (see the weekly scan in
  `.github/workflows/security-scans.yml`).
- A test that fails without the fix is added to `tests/test_access.py` or a new test file.
- The fix is listed under **Security** in [CHANGELOG.md](CHANGELOG.md).

## 5. How the app protects your data

- Transformation expressions are evaluated by a custom AST-walking `SafeEvaluator` — `eval()` is never called.
- All file paths are sanitised against path traversal before use.
- Uploaded PDFs are validated against their magic bytes before processing.
- The `logs/`, `input/`, `results/`, `db/`, and `ontology_cache/` directories are excluded from git — all runtime-generated, not source.
- AfPO GitHub issue submission is always a manual click — the app never submits on the user's behalf. A local flag prevents this installation from re-filing a term it already submitted, and a live GitHub issue search (`GET /api/afpo/check-github`) catches duplicates across installations too, since every installation of this app points at the same shared AfPO repo.
- Both destructive actions in the app (Clear Workspace, deleting a study) require an explicit confirmation dialog rather than a single click — a deliberate defense against accidental data loss.
- Security scanners run on every commit (gitleaks pre-commit hook; install with `python -m pip install pre-commit && python -m pre_commit install`) and on every push and weekly in GitHub Actions (gitleaks, pip-audit, npm audit, Semgrep). See `.github/workflows/security-scans.yml`.
- The app listens on `127.0.0.1` only by default (Docker ports and `run_backend.py`), so other devices on your network cannot reach it. Setting `MHT_BIND_ADDRESS=0.0.0.0` opens it to the network on purpose; do that only on a trusted network (see [docs/docker.md](docs/docker.md)).
- State-changing requests (POST, PUT, PATCH, DELETE) that carry a browser `Origin` other than the tool's own `localhost` pages are refused with 403, so another website open in your browser cannot upload, overwrite or wipe data. Requests with no `Origin` (curl, scripts) are allowed.
- The API only answers requests addressed to `localhost`, `127.0.0.1` or `::1` (the `Host` header); anything else gets 403. This blocks DNS-rebinding attacks. `MHT_ALLOWED_HOSTS` (comma-separated) adds names for the opt-in network mode.
- ⚠️ A known gap (tracked in [issue #4](../../issues/4)): the API currently has no authentication — don't expose the backend beyond localhost/trusted networks as-is.

## What this page does not cover

The maintainers' own incident plan (who decides, and who is told) is kept outside this
repository. How long data is kept, disk encryption, and the privacy policy are separate decisions
the owner has not made yet (ACCESS.md section 6). A backup archive is not encrypted.
