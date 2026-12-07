# Running via Docker Compose

This is the packaged way to run the app for a non-technical end user, without installing
Python, Node, or Ollama separately. Everything runs locally and, with the bundled Ollama,
no data leaves the machine. Only if you choose an online AI provider (OpenAI, Anthropic or
Azure OpenAI) in AI Configuration are variable names, descriptions and excerpts of your
context document sent to that company; the app warns you when you pick one.

## Requirements

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (includes Docker Compose).
  On Windows this also installs WSL2. **Docker Desktop must actually be running** —
  open the app and wait for it to say "Docker Desktop is running" before the next step,
  otherwise `docker compose up` fails with "Cannot connect to the Docker daemon."
- At least ~8GB free RAM and a few GB of free disk space for the bundled AI models.

## Two ways to run

- **Prebuilt (recommended):** download the single file `docker-compose.hub.yml` and run
  `docker compose -f docker-compose.hub.yml pull`, then `... up`. No cloning, no building.
  The [README](../README.md) ("Run it") has the exact steps for Windows and Mac.
- **Build from source:** clone the repo and run `docker compose up`. Slower, for developers
  (see the [developer guide](development.md)).

The commands in the rest of this page are written for the build-from-source way. If you
use the prebuilt file, add `-f docker-compose.hub.yml` to each one — for example
`docker compose -f docker-compose.hub.yml down`. Your data folder works the same way in both.

### Going back to an older version (prebuilt way)

Every time the app is updated, GitHub publishes the new images as `:latest` **and** saves
that build under a permanent name like `:main-1a2b3c4` (the first 7 characters of the
commit). If a new release ever misbehaves, open `docker-compose.hub.yml`, change the two
`image:` lines from `:latest` to that older name, then run `pull` and `up` again. The list
of names is on Docker Hub under `atwine/mht-backend` and `atwine/mht-frontend` (Tags tab).

## First run

1. Clone the repo (or download and unzip it) — anywhere on your machine:
   ```bash
   git clone https://github.com/atwine/metadata-harmonisation-tool-app.git
   ```
2. Open a terminal *inside* the folder that was just created — this matters,
   since `docker compose` looks for a `docker-compose.yml` file in whatever
   directory you run it from, and that file lives at the top level of this repo:
   ```bash
   cd metadata-harmonisation-tool-app
   ```
3. Run:
   ```bash
   docker compose up
   ```

The first run will:
1. Build the `backend` and `frontend` images.
2. Pull the `ollama/ollama` image.
3. Start Ollama, then download the chat model (`llama3.2:3b`) and embedding model
   (`nomic-embed-text`) into a persistent volume — this step is the slow part (several GB).

The app starts only when both models are downloaded. If that takes more than about an
hour, `docker compose up` stops waiting: run the same command again and the download
carries on where it was.

Once you see `[ollama-entrypoint] models ready — serving.` in the logs, open:

- Frontend: http://localhost:8080
- Backend API: http://localhost:8000

Every run after the first is fast — the models stay cached in the `ollama_data` Docker
volume and aren't re-downloaded.

## Who can reach the app (network access)

The app is reachable **only from your own computer**: Docker publishes ports
8080 and 8000 on `127.0.0.1`, so other devices on your Wi-Fi or lab network cannot connect.
This matters because the app has no login and holds participant data.

**Check after updating (prebuilt way).** Since version 0.8.12 the compose file keeps the app
reachable from your own computer only; an old copy of the file still opens it to everyone on
your network, even with the newest images. To check yours, run
`docker compose -f docker-compose.hub.yml config | grep -E "host_ip|published"` (in
PowerShell, replace `grep -E "host_ip|published"` with `Select-String "host_ip|published"`).
You should see `host_ip: 127.0.0.1` above each `published` line. If there is no `host_ip` line,
or it says `0.0.0.0`, download the file again (step 2 in the README).

The API also refuses any request addressed to a host name other than `localhost`,
`127.0.0.1` or `::1` (answer 403, "Invalid host header"). This stops a malicious website
from reaching your data by pointing its own domain at your computer ("DNS rebinding").

**There is no setting to open the app to other devices.** Earlier versions had two,
`MHT_BIND_ADDRESS` and `MHT_ALLOWED_HOSTS`. They were removed because they did not give
other devices a working app (the pages opened but showed no data and could not save),
while they did open the API to the whole network with no login. If either is still in a
`.env` file or in your shell, it is ignored, provided you use the current compose file.
An old copy of `docker-compose.hub.yml` still obeys `MHT_BIND_ADDRESS`, so download the
file again when you update and run the check above. When several people need to work on the
same mappings, take turns on one computer, or pass the work on with a backup (see
"Backup and restore" below). Shared access will come back together with logins
(issue #4).

## Your data

Uploaded studies, mapping results, the audit trail, and the AfPO gap log are stored in
`./harmonisation-data/` next to `docker-compose.yml` — a normal folder on your machine,
not something hidden inside Docker. See "Backup and restore" below for the safe way to
back it up; copying the folder by hand while the app is running can give a broken copy of
the database.

This is a deliberate choice: `docker compose down -v` (which deletes Docker-managed
volumes) does **not** touch this folder, because it isn't a Docker volume. Your work is
safe even if someone runs that command to "reset" the app.

The only thing that *does* live in a Docker-managed volume is the Ollama model cache
(`ollama_data`) — losing that just means re-downloading the models on the next `up`, not
losing any of your work.

## Backup and restore

The database (`harmonisation-data/db/app.db`) is in SQLite WAL mode, so copying the folder
while the app is running can produce an inconsistent copy. The scripts in `scripts/` stop
the backend, make the copy, and start the backend again. Run them from the folder that holds
your compose file.

**Back up** (writes `harmonisation-backups/mht-backup-<date>.tar.gz`):

```bash
./scripts/backup.sh                              # Mac / Linux / Git Bash
./scripts/backup.sh docker-compose.hub.yml       # if you use the prebuilt file
```
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\backup.ps1                                  # Windows
powershell -ExecutionPolicy Bypass -File .\scripts\backup.ps1 -ComposeFile docker-compose.hub.yml
```

**Restore** (the current data folder is renamed to `harmonisation-data.before-restore-<date>`,
never deleted, so you can undo it):

```bash
./scripts/restore.sh harmonisation-backups/mht-backup-<date>.tar.gz
```
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\restore.ps1 -Archive harmonisation-backups\mht-backup-<date>.tar.gz
```

The Windows `-ExecutionPolicy Bypass` part applies to that one command only; Windows blocks
unsigned `.ps1` files by default. The two script pairs make and read the same archive format.

A backup holds participant data: store it somewhere private and never commit or share it
(`harmonisation-backups/` is already ignored by git). Try a restore once before you need one.
The scripts only cover the Docker folder `./harmonisation-data/`; for a manual install, stop
the backend and copy `input/`, `results/`, `logs/` and `db/` yourself.

## Stopping / restarting

```bash
docker compose down     # stops containers, keeps all data and the model cache
docker compose up       # starts again, fast (models already cached)
```

Avoid `docker compose down -v` unless you specifically want to wipe the Ollama model
cache too (your study/mapping data in `./harmonisation-data/` is unaffected either way).

## AfPO ontology and duplicate-request checking

The backend checks for a newer AfPO ontology release from the upstream
`h3abionet/afpo` GitHub repo on every startup, and swaps it in automatically
if there's an update — so a population/ethnicity term that's been added
upstream stops showing up as a "gap" without needing a new image build. If
the check fails (offline, GitHub unreachable) it silently keeps whatever's
already loaded; it never blocks startup.

Before letting you file a new AfPO term request, the app also live-checks
GitHub for an existing issue requesting the same term — this works across
*every* installation of this app, not just yours, since they all point at
the same shared repo. GitHub's search API is capped at 10 requests/minute
without a token; set a `GITHUB_TOKEN` environment variable (in your shell,
or a `.env` file next to `docker-compose.yml`) to raise that to 30/minute if
you're mapping large datasets with many ethnicity gaps at once. No token is
required to use the feature. The `.env` file is ignored by git, so it won't be committed by accident; keep it that way and never paste a token into a tracked file.

## Using a different AI provider

The AI Configuration sidebar in the app works the same as in a manual install — you can
still switch to vLLM, OpenAI, Anthropic, or Azure OpenAI per chat/embedding slot if you'd
rather not use the bundled Ollama.

## Troubleshooting

- **Something went wrong and you want to report it**: send the file
  `./harmonisation-data/logs/app.log` (manual install: `logs/app.log`). It holds the time,
  the step that failed and the kind of error, not your data. Clear Workspace keeps it.
- **The app does not open right after `up`**: on the first run the app waits until both
  models are downloaded, which can take a long time. Check `docker compose logs ollama` and
  wait for "models ready — serving." If `up` gave up after about an hour, run it again.
- **Permission errors writing to `./harmonisation-data/` on Linux**: the backend container
  starts as root only to fix the ownership of these folders, then runs the app as an
  ordinary user. A folder you already own keeps its owner and the app runs as you. A folder
  Docker created (owned by root) is handed to the app user, id 10001, so on the host those
  files show up owned by 10001: to edit or delete them yourself, use
  `sudo chown -R $(id -u):$(id -g) ./harmonisation-data` once. If the container logs
  `warning: could not change the owner`, your folder is on a drive that refuses ownership
  changes (some network drives); make the folders writable for everyone, or open an issue
  with what `docker compose logs backend` says.
