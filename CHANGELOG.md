# Changelog

All notable changes to this project are documented here. Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.8.27] — 2026-12-08

### Security
- **Only the app's own pages may save or read.** The backend accepted pages from any port on this computer, so a page from another local web server (another developer server, a downloaded web page opened through a local server) counted as the tool and could wipe or read studies. It now accepts only the app's ports (8080, 5173, 4173, 8788), under `localhost`, `127.0.0.1` or `[::1]`. If you run the frontend on another port, saving now fails with 403.
- **A study name means the same study everywhere.** Upload already treated `Cohort` and `cohort` as one study, but delete, mappings and downloads compared exact names. Deleting `cohort` could leave study `Cohort`'s mappings behind, and a new study with that name inherited them. Every route now finds the study ignoring capitals.
- **A security audit of the changes in this release was run before it shipped.** It found no vulnerabilities and confirmed that the four open leads from earlier audits are closed. Its hardening notes led to the two entries above and the study-name limits below.

### Fixed
- **The app works when opened at `http://127.0.0.1:8080`.** `npm run dev` prints that address, but the backend only accepted pages at `http://localhost`, so every save failed with "Failed to fetch" and lists stayed empty. Pages at `localhost`, `127.0.0.1` and `[::1]` on the app's ports are now accepted. Other websites are still refused.
- **A refused study upload leaves nothing behind.** The variables file was saved before the example CSV and PDF were checked, so a bad PDF left a half-made study that showed as Uploaded. Every file is now checked first, and the study is saved in one step.
- **A study name already in use is refused.** Uploading again under the same name replaced the old variables file, even when the upload then failed. The app now says the name is taken; delete the old study first to replace it. Names that differ only in capitals (`Cohort` and `cohort`) count as the same name.
- **A study name cannot start with `_`.** The study list hides such folders, so the study could never be seen or deleted.
- **Names Windows cannot use are refused clearly.** CON, NUL, COM1 and the other reserved names, and names over 100 characters, gave a generic server error. They now get a message saying why. Existing studies are not affected.
- **A bad PDF gets a plain message:** "The context document is not a PDF file." instead of "bad magic bytes".
- **The exported script refuses the same formulas as the app.** A formula using `True`, `False`, `None` or bytes (for example `x + True`) was refused by the app but gave a number in the script.
- **Test Connection can always be reached.** The AI Configuration panel did not shrink, so on a short screen (and on the testing build, with its banner) Test Connection sat below the bottom of the window and Initialise could not be started. The panel now shrinks and scrolls inside the sidebar.
- **The AfPO lookup no longer guesses from codes and placeholders.** A single letter or a short placeholder found inside any longer name scored 90%, so "X" became Tsonga and "unk" became Yalunka, and those codes were saved. A guess now needs the whole value to be close to a name (a misspelling such as "Yorub"), or one whole word of it to be a known name ("Luo tribe"). Exact names and synonyms match as before.
- **The AfPO switch is remembered when the page reloads.** It used to switch itself off, so Map Studies asked for it again and the testing build stopped asking its AfPO question.
- **Initialise warns when the embedding model is broken.** If the model gives different texts exactly the same result (seen with `nomic-embed-text` on Ollama 0.15.1, where "Date" and "Time" came out identical), the log shows a warning, the finish banner turns amber, and the suggestions should not be trusted until the model is changed or downloaded again.
- **"Force re-run" keeps the descriptions you wrote.** It used to replace every description, including the ones in your uploaded file, with AI text. It now only redoes the descriptions the AI wrote.
- **Formula results no longer show computer rounding noise.** `78.6 * 2.2046` gave `173.28155999999998`; results are now rounded to 15 significant digits, the same in the preview, the downloaded data and the exported script. Whole numbers are never rounded, so long IDs keep every digit.
- **A refused formula says why in plain words**, for example "Only + - * / can be used for sums in a formula." instead of "Operator not allowed: Pow".
- **The save message names the variable** ("Saved wt_kg."). After saving, the page moves to the next variable, where a bare "Saved successfully." read as if that one were saved.
- **Sample data repaired.** An old find-and-replace had changed `intersex` to `integerersex`, `HANCESTRO` to `HANCEstringO` and `groupb_strep_infection` to `groupb_stringep_infection` in `example_data/target_variables.csv`. The sample variable lists no longer start with an unnamed index column.

## [0.8.26] — 2026-12-07

### Security
- **A slow AI server can no longer freeze the app.** Listing models and Test Connection waited for the AI server in a way that stopped every other page from answering. A website open in the same browser could point the model list at an address that never answers and hold the app for 30 seconds at a time. Both now wait on a worker thread, so the rest of the app keeps answering (measured: another page answered in under 0.8 seconds during the wait, against 1.2 seconds before).
- **The error log file never holds the text of a crash.** The server logs an unexpected crash with its full trace, which can contain cell values and folder paths. `logs/app.log` gets the kind of error only, for example `Exception in ASGI application: ValueError`. The same holds when the app fails to start. The console still shows the full trace.
- **A page on another website cannot write into the error log file.** The file holds warnings and errors only, so routine lines that include a web address are left out. WebSockets, which the app does not use, are switched off, and the warning the server prints for each refused attempt is kept out of the file.
- **Another website can no longer ask the app for its model list.** The list is now asked for with POST, which the app refuses from other websites, so a page elsewhere cannot make the app wait on an address of its choosing. Anything that called `GET /api/ai-config/models` directly must use POST.
- **A security audit of this release was run before it shipped.** It confirmed no holes and raised three leads, which are the three entries above. It did not review how the log file rotates and is backed up.

### Added
- **An error log file you can send.** The server now also writes its log to `logs/app.log` (in Docker: `harmonisation-data/logs/app.log`). It holds the time, the step that failed and the kind of error, never file contents or values. It is kept to about 4 MB (one file of 1 MB plus three older ones). Clear Workspace no longer empties `logs/`, so the file survives a reset.
- **A character counter on Notes and on the transformation Expression or Mapping.** Both boxes show `N / 500` and stop at 500 characters, which is the limit the server already had.

### Fixed
- **The confidence is saved with a mapping.** Saving a mapping stored an empty confidence, so the mapping file and `mapping_summary.csv` had blank `confidence`, `patient_id_confidence` and `date_confidence` columns. The server now looks up the confidence of the match you chose in the suggestions Initialise wrote. A match the AI did not suggest stays blank, a confidence sent by the browser is ignored, and a damaged suggestions file leaves the confidence blank without blocking the save.
- **Text that is too long gets a sentence instead of a code.** The server answered with a block of technical text. It now says, for example, `Too long: notes can be at most 500 characters.` and does not send your text back.
- **With the bundled Ollama, the app opens only when both AI models are downloaded.** Ollama was reported ready as soon as it started, so the app could open while the models were still downloading and Initialise failed. The ready check in both compose files now waits for the chat model and the embedding model, matched by their whole names. Download `docker-compose.hub.yml` again to get it. If the first download takes more than about an hour, `docker compose up` stops waiting: run the same command again and the download carries on.
- **The backend no longer creates an empty `results/` folder at start.** Nothing wrote to it.

## [0.8.25] — 2026-12-07

### Security
- **A key in the `OLLAMA_API_KEY` environment variable is no longer sent to the Ollama address in a request.** The Ollama library attached it to every call. With a hand-started backend, a website open in the same browser could name its own address and receive the key.
- **The two settings that opened the app to a network are removed.** `MHT_BIND_ADDRESS` and `MHT_ALLOWED_HOSTS` did not give other devices a working app: the pages opened but showed no data and could not save, and the pages refused a computer name outright. They did open the API to everyone on the network with no login. With the current `docker-compose.hub.yml` both are ignored and the app always listens on your own computer only. Download that file again when you update: the setting lived in it, so an old copy still obeys it. To work on the same mappings with colleagues, take turns on one computer or pass a backup along (see `docs/docker.md`). Shared access will return together with logins.
- **`SECURITY.md` is finished and says how to report a problem.** Use the private "Report a vulnerability" button on the repository's Security tab. The draft banner and the blank fields are gone; the maintainers' own incident plan is kept outside the repository.
- **The October launch check is removed.** `LAUNCH-CHECK.md` described the app before the access fixes in 0.8.12 to 0.8.14 and still called it not ready. `ACCESS-AUDIT.md` now notes that the vLLM key travels in the `X-Api-Key` header, and the vLLM example address in the AI Configuration panel is a documentation placeholder.
- **JavaScript libraries updated to clear every known hole the library check reports.** Build and developer tooling only (vite, the Cloudflare tooling, undici, sharp, postcss and others); `zod` is removed because nothing in the app used it. The `npm audit` check now passes.
- **An independent audit of the app was checked item by item and the confirmed findings are fixed.** The test output, screenshots and reproduction script are in `audit-evidence/`. The entries below are the changes that came out of it.
- **The AI server address is checked before anything is sent to it.** Only `http://` and `https://` addresses are accepted, an address with a username or password in it is refused, and so are the addresses where cloud machines hand out their own credentials (`169.254.x.x`, `fe80::`, `0.0.0.0`, and the same addresses wrapped in IPv6). The app no longer follows a redirect from an AI server. Addresses on your own network (`10.x`, `192.168.x`) still work. Not covered: a name that points at one address when checked and another a moment later.
- **An OpenAI or Anthropic key is only ever sent to OpenAI or Anthropic.** A custom server address typed next to one of those providers used to receive the key; it is now ignored.
- **Text from your files is passed to the AI as data, not instructions.** Variable names and study context are wrapped in tags with angle brackets escaped, a safety rule is added to every prompt in code, AI answers are no longer fed back as examples, and each answer is stored as one plain line of at most 500 characters. A local test with trick inputs still fooled the model once in four tries, so treat generated descriptions (marked `*`) as drafts to read.
- **A warning shows when you pick an online AI provider.** Choosing OpenAI, Anthropic or Azure in the sidebar now says that variable names, descriptions and study context will be sent to that company. The README and `docs/docker.md` say the same.
- **Mapping exports can no longer carry spreadsheet formulas.** In the mapping CSV and `mapping_summary.csv`, a text cell starting with `=`, `+`, `-`, `@`, tab or return gets a leading `'` so Excel or LibreOffice shows it as text. Numbers are left alone, and participant data is never changed.
- **Size limits on what the app accepts.** Uploads are read in pieces and stopped at the limit instead of being loaded whole; a formula is at most 500 characters and may contain only numbers and text; a formula result is at most 1,000,000 characters; a preview sends back at most 1,000 characters per value; a study's context document is cut to 500 pages and 1,000,000 characters; and AI settings have length limits.
- **Initialise runs one at a time.** A second run is refused with "already running" until the first has really stopped, including when the browser tab was closed part-way.
- **A hand-started frontend listens on this computer only.** `npm run dev` used to be reachable from other devices on the network; it now binds to `127.0.0.1`. The Docker image is unchanged in behaviour (compose already publishes on `127.0.0.1`).
- **Python libraries are pinned to exact versions with checksums.** `backend/requirements.in` lists the libraries; `backend/requirements.txt` is generated from it with `uv pip compile` and the Docker build installs with `--require-hashes`. The bundled Ollama image is pinned to a fixed version and digest in both compose files.
- **The JavaScript library check now blocks.** `npm audit` is clean, so the scan job fails on a new finding instead of only reporting it.

### Fixed
- **The Timeout setting is now used.** It was saved but never passed to the AI libraries, so Test Connection and Initialise could wait for minutes on a server that never answers. With Timeout 5 the connection test now gives up after about 6 seconds (measured) and says the AI service did not answer in time. Listing models has a 30 second limit.
- **The export report names values a lookup table does not know.** A value missing from a Categorical rule came out empty while the report said every value succeeded. The counts are unchanged, and the report now adds a line such as `3 value(s) of sbsmk are not in the lookup table and were left empty (not counted as errors): "S" (2 rows), "N" (1 row)`. The downloadable script already listed these.
- **Audit times have one timezone ending.** They were written as `...+00:00Z`; they are now `...+00:00`.
- **The menu shows the release number.** It still said v0.8.10.
- **A text column mapped without a formula no longer comes out empty.** A variable such as a patient ID, mapped without opening the Transformation section, was exported as an empty column while the report said every value succeeded. With no formula the value is now copied exactly as it is. With a formula, a value that cannot be converted is counted as an error and named in a warning, in the app and in the downloadable script. To change only the type, use the formula `x`.
- **The help text on the Download Results page matches what the export does.** It said a variable with no transformation was left out of the ZIP. A variable marked Successfully mapped is always included: with a formula the formula is applied, without one the values are copied unchanged.
- **Saving a mapping for a variable that does not exist returns "not found".** It used to create a stray row.
- **Deleting a study keeps the missing-term reports already sent to GitHub.** They were deleted with the study, so the same gap could be reported twice.
- **Map Studies no longer opens on a study that is not there.** The page started with a built-in study name selected and kept a deleted study selected.
- **Azure deployments are used for embeddings too, and cached embeddings are kept per provider and model.** Switching model or server no longer reuses vectors from the previous one.
- **Description generation reports a total AI failure.** When every call failed, Initialise said the step was done.
- **An AI server address pasted with a space or line break at the end works.** It was refused as "not allowed".
- **`http://0.0.0.0:8000` gets a clear answer.** vLLM prints that address at start-up; the app now says to use `127.0.0.1` or `localhost` instead.
- **A refused Initialise run says why.** Starting a second run, or sending a prompt that is too long, showed "Error: Conflict"; it now shows the app's own sentence.
- **The embedding cache holds 5,000 entries, not 50,000.** A full cache at the old limit would have taken more than 1 GB of memory.

### Added
- **Download a script to transform your full dataset.** The Download Results page has a new "Download script" button for each study. The script (`transform_<study>.py`) applies the study's confirmed mappings and transformations to your own full CSV on your own computer, so the full data never goes through the app. Run `python transform_<study>.py --input my_data.csv --output out.csv` (needs Python and pandas). It reads in chunks, guesses the separator and text encoding (override with `--sep` and `--encoding`), and writes a results report next to the output (`_report.txt` and `_report.json`) listing what was converted, what came out empty, every lookup value the rule had never seen with its row count, and skipped variables. The report may contain participant values, so keep it private. A test requires the script's output to match the app's, cell for cell. New route `GET /api/download/{study}/script` (listed in `ACCESS.md`). See `docs/script-export.md`.

## [0.8.24] — 2026-10-08

### Security
- **Updating the app now tells you to download the compose file again.** The "listen on your own computer only" setting (0.8.12) lives in `docker-compose.hub.yml`, not in the images. Someone who only ran `pull` and `up` kept their old file, which still opens ports 8000 and 8080 to the whole network, even with the newest images. The README's update steps now include re-downloading the file, with a one-line check (`docker compose config` should show `host_ip: 127.0.0.1`). Checked against the real old and new files.
- **Only `main` can publish the public images.** Running the publish workflow by hand from another branch could have tagged that branch's build as `:latest`. It is now refused.

### Fixed
- **Rootless Docker and Podman keep your file ownership.** There, "root" inside the container is you, so the startup script now detects that setup and leaves ownership alone instead of handing your files to a stranger user id.
- **Upgrading from the old root image no longer leaves unwritable files.** After the earlier versions, files created by root could sit inside folders you own. The startup script now hands those over (and only those: files owned by anyone else are left alone), so rewriting a study, deleting a study or Clear Workspace no longer hit "permission denied". Checked with real containers: a fresh start, a restart, and root-owned files inside user-owned folders.
- **A failed restore can no longer leave you without data.** `restore.sh` and `restore.ps1` now unpack the backup into a temporary folder first and only swap it in when that worked. A damaged or truncated archive is refused with your current data untouched. They also refuse archives that hold files outside `harmonisation-data/` (or paths that climb out of it), so a wrong or edited archive cannot overwrite your compose file or scripts. Tested with a good, a foreign, a path-climbing and a truncated archive, in both bash and PowerShell.
- **The backup and restore scripts stop cleanly when Docker fails.** The PowerShell versions now check whether stopping and restarting the backend worked, instead of carrying on, and the bash versions set up the restart before stopping the backend.

## [0.8.23] — 2026-10-08

### Security
- **The backend app no longer runs as root.** The container still starts as root for a moment, only to make the data folders (`harmonisation-data/...`) writable, then hands over to an ordinary user. A folder you already own keeps its owner and the app runs as you, so files stay editable on your computer; a root-owned folder (Docker creates these on Linux) is given to a new user, id 10001. No extra setup for researchers. Checked with real containers in both cases: the app process ran as the expected user and a real upload wrote its files.
- **Raw error text is replaced with fixed messages in more places.** CSV upload failures, Initialise step failures, the AI connection test, the transformation preview and the download step's "could not read data" reason no longer repeat the library's error text, which can hold file paths, URLs, key fragments or participant values. The server log records only the kind of error. AI failures now say the real reason in plain words (server unreachable, key rejected, timed out, model not found).
- **`.env` files and keys can no longer be copied into an image.** `.dockerignore` now excludes `.env`, `.env.*`, `*.pem` and `*.key`.

## [0.8.22] — 2026-10-08

### Fixed
- **Clear Workspace no longer fails in Docker.** In Docker, `input/`, `results/` and `logs/` are folders mounted from your computer, and the old code tried to delete the folder itself, which Docker refuses ("Device or resource busy"). The click returned an error after deleting the files but before clearing the database, so saved mappings stayed behind. It now deletes everything inside each folder and keeps the folder, then clears the database, and the button works as intended. If anything fails, the response is the generic "Something went wrong. Check the server log." message.

## [0.8.21] — 2026-10-08

### Added
- **Incident plan draft (`SECURITY.md`).** One page covering how to report a problem, who decides, the first steps in an incident (take the app offline with `docker compose down`, keep the evidence, make a backup), where each key lives and how to rotate it (AI provider keys, the optional `GITHUB_TOKEN`, the maintainers' `DOCKERHUB_TOKEN`), and how and when data owners and regulators are told. The names, contact details and notification deadlines are deliberately left as clearly marked **[OWNER TO FILL]** blanks; nothing was invented. Also notes that GitHub's private vulnerability reporting is not enabled on the repository yet.

## [0.8.20] — 2026-10-08

### Added
- **Backup and restore scripts** (`scripts/backup.sh`, `restore.sh`, `backup.ps1`, `restore.ps1`). The only backup advice was "copy the folder", but the database runs in SQLite WAL mode, so a copy made while the app is running can be inconsistent. The scripts stop the backend, write a dated `.tar.gz` to `harmonisation-backups/`, and start it again; restore keeps the current data in `harmonisation-data.before-restore-<date>` instead of deleting it. Tested with a real cycle on the running Docker app (back up, Clear Workspace, restore) from both bash and PowerShell. Documented in `docs/docker.md`, including that Windows needs `-ExecutionPolicy Bypass` for the `.ps1` files. `harmonisation-backups/` is git-ignored because it holds participant data.

## [0.8.19] — 2026-10-08

### Security
- **Server errors no longer show raw Python error text.** When reading the codebook or building the transformed-data download failed, the API sent the exception text back to the caller (for example `Could not read codebook: <file path or data fragment>`). Both now answer a fixed message, "Something went wrong. Check the server log.", and the server log records only the route and the exception class (never the message text or request data, which can hold file paths or participant values). Helpful validation messages (400 errors such as "No studies specified", file-size and column-name problems) are unchanged.

## [0.8.18] — 2026-10-08

### Security
- **The AI provider API key is no longer sent in the web address.** Listing models for a vLLM server used `GET /api/ai-config/models?api_key=...`, so the key could end up in server logs, proxy logs and browser history. The key now travels in an `X-Api-Key` request header; the server no longer reads an `api_key` in the URL (such a request is treated as having no key). The AI Configuration panel sends the header automatically. Found by the access audit's "other observations".

## [0.8.17] — 2026-10-08

### Added
- **Automatic security scanners.** Every `git commit` is checked for leaked keys and tokens (gitleaks, via `.pre-commit-config.yaml`; run `python -m pip install pre-commit` then `python -m pre_commit install` once per clone). GitHub runs `.github/workflows/security-scans.yml` on every push and pull request, and every Monday: gitleaks over the whole history, `pip-audit` on `backend/requirements.txt`, `npm audit --omit=dev` on the JavaScript libraries, and Semgrep on the code. Actions are pinned to exact commits. The first local run found no leaked secrets and no vulnerable Python libraries, but 22 JavaScript findings (1 critical, 16 high) in build tooling (vite, TanStack Start, wrangler, undici, ws). By the owner's decision the npm job reports them without failing the run, and the exception is written in the workflow file; updating those packages is a separate follow-up.

## [0.8.16] — 2026-10-08

### Security
- **A plain `.env` file can no longer be committed by accident.** `docs/docker.md` tells people to put `GITHUB_TOKEN` in a `.env` file next to `docker-compose.yml`, but `.gitignore` did not list it, so a careless `git add .` would have committed the token. `.gitignore` now ignores `.env` and `.env.*`, and still allows a future `.env.example`.

## [0.8.15] — 2026-10-08

### Changed
- **Access audit closed out.** `pytest tests` is fully green (103 passed, no expected failures left), every one of the 28 API routes has a row in `ACCESS.md`, and the three findings in `ACCESS-AUDIT.md` are marked fixed. The output after the fixes is saved in `docs/access-audit-after.txt`. `ACCESS.md` now says both request checks answer 403 and that PATCH is covered like the other write methods. No app behaviour changes.

## [0.8.14] — 2026-10-08

### Security
- **A malicious website can no longer read your data through DNS rebinding.** A website could point its own domain name at your computer, and your browser would then let that page call the API and read the replies, including participant data (finding F3 in `ACCESS-AUDIT.md`). The backend now refuses (403) any request whose `Host` is not `localhost`, `127.0.0.1` or `::1`. Extra names for the opt-in network mode go in the new `MHT_ALLOWED_HOSTS` setting (documented in `docs/docker.md`, passed through both compose files). Starlette's stock host check cannot read IPv6 addresses like `[::1]:8000`, so the app uses a thin wrapper around it. All access tests are now green with no expected failures left; `tests/test_host_check.py` adds checks for IPv6, look-alike names and the setting.

## [0.8.13] — 2026-10-08

### Security
- **Other websites can no longer send hidden writes to the app.** A web page open in your browser could send a background form post to `localhost:8000` that wiped the workspace, replaced the codebook or planted a study (finding F2 in `ACCESS-AUDIT.md`). Browsers always label such requests with the page they came from (the `Origin` header). The backend now answers `403` to any POST, PUT, PATCH or DELETE whose `Origin` is not one of the tool's own localhost addresses, using the same list as the CORS settings. Requests with no `Origin` (curl, scripts) are still allowed, because only browsers can be tricked this way. The F2 tests, plus 14 DNS-rebinding write tests that the same check also closes, are off the expected-failure list; only the F3 read tests remain.

## [0.8.12] — 2026-10-08

### Security
- **The app now listens on your own computer only.** Before, both Docker setups published ports 8080 and 8000 on every network card, and `python run_backend.py` listened on `0.0.0.0`, so anyone on the same Wi-Fi or lab network could open the API and download or delete participant data (finding F1 in `ACCESS-AUDIT.md`). Ports are now published on `127.0.0.1`, and `run_backend.py` defaults to `127.0.0.1`. To open the app to a network on purpose, set `MHT_BIND_ADDRESS=0.0.0.0` (documented in `docs/docker.md` and the README); only do that on a trusted network. The three F1 tests in `tests/test_access.py` now pass and are off the expected-failure list.

## [0.8.11] — 2026-10-08

### Added
- **Access rules and the tests that prove them.** `ACCESS.md` says who may do what (only the researcher on the computer running the tool), `ACCESS-AUDIT.md` lists the three critical gaps found on 2026-10-07 (the API listens on the whole network, any website can send hidden writes, DNS rebinding), and `LAUNCH-CHECK.md` records the launch-readiness check. `tests/test_access.py` proves each rule; run it with `pytest tests/test_access.py`. The 36 tests that fail today because of those gaps are marked as expected failures in `tests/conftest.py`, so the build stays green, and each fix removes its own entries. The output before any fix is saved in `docs/access-audit-before.txt`. No app behaviour changes in this release.

## [0.8.10] — 2026-09-21

### Fixed
- **Initialise no longer stops with "Rate limit exceeded (60 req/min)" on real-sized data.** A built-in cap of 60 AI requests per minute, inherited from the original Streamlit app, aborted the run with an error instead of slowing down. A local Ollama or vLLM server answers in milliseconds, so the cap tripped within seconds and made real projects impossible: the 43-variable sample codebook needs about 109 embedding requests on its own, and the same cap hit any study over roughly 30 variables and any large PDF (which the AI reads in many pieces). It surfaced only at the end, after minutes of description writing. Servers you run yourself (Ollama, vLLM) now have no cap. Paid online services (OpenAI, Anthropic, Azure OpenAI) keep a 60-per-minute brake, but it now waits for a free slot and continues instead of failing the run. Found by running the full download-and-run flow with the real Ollama models on the sample data.

### Changed
- README: the download step of "Way 1" now says plainly that it is a large download (several GB, mostly the Ollama AI engine) and that re-running it resumes.

## [0.8.9] — 2026-09-21

### Added
- **Download-and-run install (no cloning, no building).** A new single file, `docker-compose.hub.yml`, starts the whole app from ready-made images on Docker Hub instead of building it on your own computer. GitHub now builds those images automatically every time `main` changes, for both PCs and Apple-Silicon Macs (Docker picks the right one), and publishes them as `atwine/mht-frontend` and `atwine/mht-backend` with the tag `latest` plus a permanent per-release tag (`main-<commit>`) for rolling back. The README's Docker section now has step-by-step instructions for Windows and Mac, and `docs/docker.md` explains how to pin an older version. The existing build-from-source `docker-compose.yml` is unchanged. The images contain the normal app only, none of the evaluation-build code.

## [0.8.8] — 2026-09-21

### Changed
- **The AI connection now survives a page reload.** Previously the AI settings and the connection test lived only in memory, so any full reload meant redoing Test Connection and re-entering custom provider settings. Provider, model, address and timeout are now kept for the browser session (cleared when the tab is closed), and if the connection was working, a reload re-checks it automatically ("Reconnecting to your AI provider…") before showing connected or not connected. **API keys are never stored** — providers that need one (OpenAI, Anthropic, Azure OpenAI) ask for it again after a reload.

### Fixed
- **The codebook upload now enforces what the screen says.** The Upload Codebook help lists `variable_name` and `description` as required, but the server only rejected a file missing *both*, so a file with just one was accepted and matched poorly. It now rejects a file missing either, and the message names exactly which column is missing. If a column is present but spelled differently (e.g. `Variable Name`), the message points to what it found, since names must match exactly. Study variables files use the same wording for their one required column (`variable_name`).

## [0.8.7] — 2026-09-21

### Added
- **"Preparing your input files" guide** ([`docs/input-file-format.md`](docs/input-file-format.md), linked from the README) — the exact column names, size limits and CSV rules for the codebook, study variables, example data and context PDF, plus a quick REDCap data-dictionary conversion. Getting files into shape was the step that took first-time testers longest, and until now the format was only visible after opening the app.
- Hover tooltips on the Upload Studies drop zones and the Upload Codebook drop zone, explaining what belongs in each.

### Changed
- **Map Studies:** the match score is now labelled "Codebook Confidence Match" — testers weren't sure what the percentage measured.
- **Context Document PDF:** the label, hint and tooltip now say what to upload (protocol, case report forms or a data dictionary), that only one PDF is used per study (merge several first), and that larger files make Initialise slower.
- **Test Connection is now stated as required** on the Initialise banner and in the AI Configuration panel — testers didn't realise the model isn't linked until the test is run.
- The in-app codebook format help no longer says a study variables file needs a `description` column (only `variable_name` is required; missing descriptions are generated during Initialise), and states that optional codebook columns can be left out entirely.

### Fixed
- **Leaving the Initialise page mid-run hid the run.** The progress log and result lived inside the page, so navigating away and back showed "Waiting to start" with the Run button enabled even though the run was still going — inviting a second, overlapping run. The run now lives in an app-wide store: coming back shows the live log or finished result, the prompt and "Force re-run" tick are kept, and starting a second run while one is active is refused. Clear Workspace also clears the previous run's log. (A full browser reload still resets everything, including the connection test — that's a separate change.)

## [0.8.6] — 2026-08-31

### Added
- **Onboarding tour** — every page (Home, Upload Codebook, Upload Studies, Initialise, Map Studies, Download Results) now shows a short guided tour (spotlight + tooltip, Next/Back/Skip) on a visitor's first visit to that page, tracked per-browser via localStorage so it never auto-plays again after Skip/Finish. Each page also has a "Take a tour" link to replay it anytime. Every step targets an element that's always present regardless of app/data state — pages with deeper, state-dependent content (Map Studies' mapping form, Download Results' per-study export cards) describe that content in a closing centered step instead of pointing at something that might not exist yet. Themed to the app's own palette rather than the `react-joyride` library's default black/white.

### Fixed
- `react-joyride` defaults clicking the dimmed tour backdrop to silently advancing to the next step instead of doing nothing — easy to trigger by accident since the overlay covers the whole viewport. Disabled (`overlayClickAction: false`).

## [0.8.5] — 2026-08-31

### Added
- **Opt-in toggle for AfPO population/ethnicity mapping** (closes #18) — the AfPO section on Map Studies previously triggered automatically for any variable whose matched codebook column name contained an ethnicity keyword, with no way to turn it off. Now gated behind an explicit toggle on the Initialise page, off by default. When it's off but a variable still looks like ethnicity data, a hint on Map Studies points the user to Initialise instead of the section silently not appearing.

## [0.8.4] — 2026-08-31

### Changed
- **Destructive-action confirmations are now real modal dialogs** (closes #19) — both "Clear Workspace" and deleting a study previously used an inline swap (the trigger button was replaced in place by confirm/cancel buttons occupying nearly the same screen position), making an accidental second click plausible for an irreversible action. Both now use the project's shadcn `AlertDialog` component, which was already installed but unused — gives focus trap and Esc-to-cancel for free. Each dialog also states exactly what will be deleted (study names, or a specific study's variable count) instead of a generic warning.

## [0.8.3] — 2026-08-24

### Added
- **Typography scale** — the ~180 arbitrary one-off `text-[Npx]` sizes scattered across every page (13-20px, 8 near-random increments) are replaced with 6 named tokens (`text-xs/sm/base/md/lg/xl`, defined once in `src/styles.css`). Two rare, near-duplicate sizes were folded into their nearest neighbor (a 1px shift, visually unnoticeable).
- **Workflow step strip** — every workflow page (Upload Codebook, Upload Studies, Initialise, Map Studies, Download Results) now shows where it sits in that 5-step flow, derived from the current route rather than hardcoded per page. Home's "Getting started" cards read from the same shared list, so the two surfaces can't drift apart.

### Changed
- The AI Configuration sidebar panel now collapses by default instead of always being expanded, freeing space for the actual workflow nav.

### Fixed
- Buttons not responding when clicked directly on their label text. `<button>` elements had no `user-select` override, so a real mouse's natural jitter between mousedown/mouseup on the label text could be interpreted as a text-selection drag instead of a click — clicking the same button's padding worked fine since there was nothing to select there. Fixed globally (`button { user-select: none }`), not just on the one button it was first reported on.

## [0.8.2] — 2026-08-20

### Fixed
- `mapping_summary.csv` inside the transformed-data ZIP export was silently missing AfPO population/ethnicity mapping data (`afpo_values_mapped`, `afpo_values_gaps`) for any variable that had it — present in the separate mapping-CSV download, but omitted from this file's column allowlist since it had never been added there.

## [0.8.1] — 2026-08-20

### Added
- Logo swap (eLwazi icon mark), and a page-by-page UI/UX pass: a "ghost grid" empty state on Upload Studies, a two-column Initialise layout, a Download Results grid with an empty-state nudge, and a Home page rework (justified welcome text, equal-height step cards).

### Fixed
- **AfPO "Submit to AfPO" opening a permanently blank tab.** `window.open(..., "noopener,noreferrer")` makes modern browsers return `null` from the call, severing the reference the code needed to navigate the tab once the backend-built issue URL resolved — so the tab was left on `about:blank` forever. Fixed by dropping `noopener`/`noreferrer` from that specific call (the destination is always our own backend-built `github.com` URL, so there's no reverse-tabnabbing risk).
- **A wrongly-set local "already submitted" AfPO flag had no recovery path**, permanently blocking resubmission of a term even when it was never actually filed (e.g. every term submitted while the bug above was active). Added a `POST /api/afpo/gaps/unsubmitted` endpoint and a "Not there? Re-check" UI action that live-checks GitHub and clears the flag only once it's confirmed no matching issue exists. Also fixed the unmark logic itself — it originally cleared only the single most-recent database row, but the "already submitted" read path checks globally across every historical row for that value, so an older row could keep reporting "submitted" even after the fix.

## [0.8.0] — 2026-08-20

### Added
- **Live GitHub duplicate check for AfPO term requests** — before letting a user file a new "New term request" issue, the backend live-queries the `h3abionet/afpo` repo's GitHub issue search for an existing open or closed issue with that exact term. This is the real cross-installation guard: every installation of this app, anywhere, points at the same shared repo, so a live check there catches duplicates a purely local flag never could (two different organisations independently hitting the same missing tribe name, or someone filing an issue manually outside the app). An open match blocks submission with a link to the existing issue; a closed match shows the link with a "Submit anyway" override since closed could mean merged, declined, or superseded. Results are cached 24h per term — GitHub's search API is capped at 10 requests/minute unauthenticated (30/minute with an optional `GITHUB_TOKEN`).
- **Auto-refreshing AfPO ontology** — the backend checks the upstream `.obo` file's `data-version` against what's loaded on every startup and hot-swaps the in-memory lookup table if there's a newer release, so a population/ethnicity term added upstream stops showing as a local "gap" without needing a rebuild or redeploy. Refreshed copies persist to a bind-mounted cache (`ontology_cache/`, `./harmonisation-data/ontology-cache` in Docker) so an offline restart still uses the last successful fetch instead of reverting to the version baked into the image. Never blocks or fails startup — falls back to whatever's already loaded on any network/parse error, and falls back further to the shipped file if a cached copy turns out corrupted.
- Ontology freshness (`data-version`, last synced) now shown directly in the Map Studies AfPO section.

### Fixed
- `clear-workspace` was wiping the entire AfPO submission history (`afpo_gaps`) along with mapping data — resetting the local duplicate-submission guard on every workspace reset and risking a real duplicate GitHub issue on the next encounter with the same term. It now only clears un-submitted gap rows; submitted history and the GitHub check cache are facts about the outside world, not local mapping progress, so clearing them wouldn't undo the GitHub submission — only make the app forget it happened.

## [0.7.0] — 2026-08-19

### Added
- **Docker Compose packaging** (closes #11) — `docker compose up` runs the full stack (frontend, backend, and a bundled Ollama) locally with no separate Python/Node/Ollama install. First run pulls a smaller default model (`llama3.2:3b`) into a persistent volume; every run after that is fast since the model cache survives `docker compose down`/`up`. Uploaded studies, mapping results, the audit trail, and the SQLite database are bind-mounted to `./harmonisation-data/` on the host — a normal folder, not a Docker-managed volume, so `docker compose down -v` can't silently wipe them. See `docs/docker.md`.
- Ollama's base URL and default chat/embedding models are now overridable via env vars (`OLLAMA_BASE_URL`, `OLLAMA_DEFAULT_CHAT_MODEL`, `OLLAMA_DEFAULT_EMBEDDING_MODEL` backend-side; `VITE_OLLAMA_*` frontend-side) instead of being hardcoded in six-plus places — what the Docker default-value change above needed, generalized to a single source of truth on each side.

### Changed
- **Mapping records, the audit trail, and the AfPO gap log now live in SQLite** (`db/app.db`) instead of `results/*.csv` / `logs/mapping_audit.jsonl` / `logs/afpo_gaps.csv`. Fixes the O(n) full-file-read-and-rewrite pattern on every mapping save, AfPO dedup check, and studies-list status lookup identified in a scale audit — the app now scales to many studies/variables without slowing down. No migration of old CSV/JSONL data (confirmed as synthetic test data, safe to leave behind untouched on disk).

### Fixed
- `DELETE /api/studies/{name}` and `POST /api/initialise/clear-workspace` now also clear the study's SQLite rows — previously they only touched `input/`/`results/`/`logs/`, so deleting a study or clearing the workspace could leave stale mapping data behind under a reused study name.

## [0.6.0] — 2026-08-18

### Added
- **vLLM provider** — chat and embedding models can now point at a self-hosted, OpenAI-compatible vLLM server, alongside Ollama, OpenAI, Anthropic, and Azure OpenAI.
- **Independent chat/embedding provider slots** — chat and embeddings can each use a different provider and server (e.g. chat via vLLM, embeddings via Ollama) instead of one shared config for both.
- **AfPO population/ethnicity ontology mapping** — a full port of the reference Streamlit app's AfPO integration: an ontology lookup engine (exact → synonym → fuzzy match against the African Population Ontology), a population-mapping sub-section on Map Studies triggered automatically by ethnicity-related codebook variables, gap logging, and one-click GitHub issue submission to the AfPO repo with a server-side guard against submitting the same term twice.
- **"Reopen for edit"** — variables outside the "To do" filter are now shown read-only with an explicit reopen step, instead of a live, editable Submit button sitting under every status.
- Audit-log download endpoint and UI section (`GET /api/download/audit-log`).
- `has_results` / `has_mapped_variable` fields on the Study model, so Download Results can gate its buttons on real backend state instead of guessing client-side.
- `docs/harmonisation_spec.md`, `example_data/` (ACE_Uganda, CH_SIB), and `assets/` brought into the repo for reference and end-to-end testing.

### Changed
- Download Results' mapping-CSV export and transformed-data ZIP now match the Streamlit reference exactly: the `0%` placeholder confidence value is stripped, empty columns are pruned, rows show most-recently-mapped first, and the ZIP is a full 5-file package (original data, transformed CSV, mapping summary, validation report, run summary) instead of just the transformed CSV.
- Map Studies: the codebook-match dropdown auto-selects the top recommendation for a fresh variable (matching the reference app's default-select behaviour); the confidence badge now tracks whichever match is actually selected, not just the top one; the status filter shows a live count and an explanatory caption instead of silently swapping the variable list.
- Initialise: a clear pass/fail banner appears once the recommendation engine finishes, and re-running an already-fully-initialised set of studies is blocked unless "Force re-run" is checked.
- Sidebar widened with larger, more readable fonts throughout the AI configuration panel.

### Fixed
- Ollama model-list parsing (`KeyError: 'name'`) on newer Ollama client versions.
- Study upload silently failing 422s because the form field names didn't match what the backend expected.
- Example-data card overflowing its container on Map Studies.
- Two study variables mapped to the same codebook column silently overwriting each other in the transformed export, with no indication the second one had been dropped.
- AfPO ontology mapping data getting wiped when a mapping was resubmitted without re-running the lookup (e.g. after reopening a variable to fix a typo).
- OpenAI/Anthropic "Test Connection" reporting success even when the configured model name doesn't exist, only failing later mid-pipeline.
- A stale-dependency bug that could leave a model dropdown unresolved when switching providers.
- Raw, unparsed JSON error bodies surfacing verbatim in the UI instead of a clean message (fixed client-wide, 7 call sites shared the same bug).
- `HEAD` requests 405ing on the audit-log route, which silently hid its "Download audit log" button.
- Duplicated logic (Ollama model-name parsing, the AfPO GitHub issue template) consolidated to a single source of truth on the backend.

## [0.5.0] — 2026-05-15
- Initial FastAPI backend + full React (TanStack Start) frontend port of the Streamlit app, covering Upload Codebook, Upload Studies, Initialise, Map Studies, and Download Results.
- Ollama connection handling, model dropdowns, wider sidebar with larger fonts.
