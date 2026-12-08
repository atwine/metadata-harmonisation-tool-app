# Main branch: live test report

- **Code tested:** `main` at commit `6aa3136` (Merge PR #81, release 0.8.26), the same commit as GitHub's `main` on 2026-12-08.
- **How it ran:** from source on this computer. Backend `python run_backend.py` (port 8000), frontend `npm run dev` (port 8080), Ollama on this computer (port 11434).
- **Browser:** Chrome, driven through the Claude in Chrome extension.
- **Labels:** *measured* = I ran it and saw the result. *Inferred* = follows from reading the code. *Guess* = not checked.

---

## Part 1: The four "still open" items from the other agent

| # | Item | Real? | How bad |
|---|---|---|---|
| 1 | Opening the app at `127.0.0.1:8080` breaks saving | **Yes, measured** | Medium. The dev server itself tells you to open that address |
| 2 | A failed upload leaves a half-made study behind | **Yes, measured**, and worse than reported | Medium. Can silently replace an existing study's variable list |
| 3 | No "local AI only" lock; Docker frontend runs the dev server | True as a description, **not a bug** | Feature request, only matters for strict organisations or network mode |
| 4a | Prebuilt images use `:latest` tags | **Yes, inferred** from the file | Low. An old copy of the compose file pulls whatever is newest |
| 4b | Exported script's formula checker differs from the app's | **Yes, measured** | Low. Only odd formulas like `x + True` give different answers |
| 4c | Embeddings are made one at a time | **Yes, inferred** | Speed only. Measured during the end-to-end run below |

### Issue 1: the `127.0.0.1` address (measured)

The backend accepts write requests only from pages whose address starts `http://localhost:`. A page opened at `http://127.0.0.1:8080` (the same computer, written as a number) is refused.

This is not a rare case: `npm run dev` prints `Local: http://127.0.0.1:8080/` when it starts, so a person running from source who clicks that link hits it.

What I did and saw:

- Sent the same "save" request to the backend with each address as the sender:
  - from `http://localhost:8080` -> `200 OK`
  - from `http://127.0.0.1:8080` -> `403 Forbidden`
- Reading data from `127.0.0.1` returns `200` but without the permission header the browser needs, so the browser throws the answer away. Lists stay empty.
- In Chrome at `http://127.0.0.1:8080/upload-studies`, adding a study shows only **"Failed to fetch"**, which does not tell the person what to do. Backend log: `POST /api/studies/upload HTTP/1.1" 403 Forbidden`.

![Upload at 127.0.0.1 fails with "Failed to fetch"](screenshots/issue1-127-upload-failed-to-fetch.jpg)

### Issue 2: half-made study after a failed upload (measured)

The backend saves the variables file first and checks the optional example CSV and PDF afterwards. If the PDF is bad, the person sees an error but the study folder already exists.

What I did and saw, in Chrome at `http://localhost:8080`:

1. Added study `repro_badpdf` with a valid variables file and a fake PDF (a text file renamed `.pdf`).
2. The page said: *"Uploaded file is not a valid PDF (bad magic bytes)"*.
3. After reloading, the study is listed as **Uploaded, 14 variables**. On disk `input/repro_badpdf/` holds `dataset_variables.csv`.

![Error shown after the bad PDF](screenshots/issue2-bad-pdf-error-shown.jpg)
![Same study listed as Uploaded after reload](screenshots/issue2-half-study-left-after-reload.jpg)

**Worse case found (measured, through the API):** uploading again under an *existing* study name with a different variables file and a bad PDF still replaces the old variables file. Study `ow` went from 14 variables to 12, while the person was told the upload failed. The upload page has no "this name already exists" check, so this is reachable from the UI.

Error wording: "bad magic bytes" is programmer language. Something like "This file is not a PDF" would be clearer.

### Issue 3: local-AI-only lock and production frontend build (inferred)

- There is no `MHT_LOCAL_AI_ONLY` setting anywhere in the code. Anyone using the app can switch to a cloud AI provider in AI Configuration. The app already shows a warning when a cloud provider is picked.
- `Dockerfile.frontend` runs `npm run dev`. Its own comment explains why: this frontend's build output is made for Cloudflare Workers, not a plain web server.
- Neither is a bug while the app stays on one computer (both Docker ports are published on `127.0.0.1` only). Both are things to build before offering the app on a shared network or to an organisation that must forbid cloud AI.

### Issue 4: small items

- **4a `:latest` tags (inferred).** `docker-compose.hub.yml` pins Ollama to an exact version and checksum, but the app's own images are `atwine/mht-backend:latest` and `atwine/mht-frontend:latest`. Two people can run different versions from the same file, and a bug report cannot say which version it came from.
- **4b Formula checker mismatch (measured).** The app refuses a formula containing `True`, `False`, `None` or raw bytes. The exported script does not:

  | Formula, x = 5 | App | Exported script |
  |---|---|---|
  | `x * 2` | 10 | 10 |
  | `x + True` | refused | 6 |
  | `x + None` | refused | refused (different message) |

  Saving a mapping does not run the formula check (only the preview does), so a formula like this can be saved. Unlikely in real use.
- **4c Embeddings one at a time (inferred).** `backend/core/recommendations.py` calls the embedding model once per text. Correct, only slower. See the timing in Part 2.

---

## Part 2: End-to-end run of `main`

`main` was run unchanged, from a separate clean copy of GitHub's `main` (commit `6aa3136`). Test data: `example_data/target_variables.csv` as the codebook, plus the ACE_Uganda and CH_SIB sample studies. Everything below was done by clicking in Chrome unless it says otherwise.

### Summary

The whole workflow works from start to finish: upload, AI set-up, Initialise, mapping, AfPO lookup, formulas, downloads, the exported script, delete and clear. No server crashes, no errors in the app's error log, no errors in the browser console.

The weak spot is **the quality of the AI suggestions on this computer**. The cause is this computer's Ollama, not the app (see problem A), but the app does not notice when the AI hands back useless results.

### What worked (all measured)

| # | Feature | Result | Proof |
|---|---|---|---|
| 1 | Home page | Loads, shows v0.8.26 | `e2e-01-home.jpg` |
| 2 | AI Configuration | Lists the models installed in local Ollama; Test Connection reports both chat and embedding model connected | `e2e-02`, `e2e-03` |
| 3 | Upload Codebook | 43 variables loaded, preview table shown | `e2e-04` |
| 4 | Upload Studies | ACE_Uganda (14 variables, example data) and CH_SIB (20 variables, example data, PDF) both listed with the right badges | `e2e-05` |
| 5 | Initialise | PDF to text, descriptions, embeddings, suggestions and patient-ID/date suggestions all completed for both studies. First run about 5.5 minutes (09:39:17 to 09:44:43), forced re-run about 4 minutes. No server errors. | `e2e-06`, `e2e-07` |
| 6 | Map Studies | Suggestions with confidence shown; saving moves to the next variable; the counter goes 1/20, 2/20, 3/20; a saved variable becomes read-only with "Reopen for edit"; an already-used codebook entry is marked "(used)" | `e2e-08`, `e2e-14` |
| 7 | AfPO lookup | "Zulu" exact match (100%), "Yoruba" found, "Martian" listed under "Not found in AfPO" with a GitHub search link and a submit button (not pressed: it opens a public issue) | `e2e-09` |
| 8 | Formula safety | `__import__('os')` refused before anything runs | `e2e-11` |
| 9 | Formula preview | `x * 2.2046` on weight: 78.6 becomes 173.28, correct | `e2e-12` |
| 10 | Lookup-table preview | `{'F': 'Former', 'S': 'Smoker', 'N': 'Never'}`: 3 of 3 converted | `e2e-13` |
| 11 | Audit trail | 3 records, each with operator `e2e-tester`, time, and before/after values | `e2e-14` |
| 12 | Downloads | Mapping CSV, transformed-data ZIP, transform script and audit log all answer `200` when requested from the page itself. ZIP holds the transformed CSV, original data, mapping summary, summary and validation report. | `e2e-15` |
| 13 | Exported script | Run with Python on the study's data, it produced **exactly** the app's output (10 rows x 3 columns, 30 successes, 0 errors) | `script-vs-app-output.txt` |
| 14 | Delete a study | Clear confirmation box, study removed | `e2e-16` |
| 15 | Clear Workspace | Confirmation box names what will be deleted; afterwards no studies, `input/` empty, `logs/app.log` kept | `e2e-17`, `e2e-18` |
| 16 | Server health | 144 requests: 139 OK, 4 "not found" for the codebook before one was uploaded (expected), 1 bad request I sent myself. `logs/app.log` empty. Browser console: no errors. | backend log |

### Problems found (new, not in the other agent's list)

| | Problem | How bad | Label |
|---|---|---|---|
| A | **This computer's Ollama gives broken embeddings.** `nomic-embed-text` in Ollama 0.15.1 returns the *same* fingerprint for every text with the same number of words ("Date" = "Time", "Birth Date" = "Patient Identifier"). So every codebook entry scores the same on description, and suggestions are close to random: for `pt` ("patient ID") the top suggestion was Tuberculosis, and `patient_id` ranked 16th. The `llama3.1:8b` model in the same Ollama gives different fingerprints, so the fault is that model on this install. **The app does not notice** that all fingerprints came back identical. | High for anyone with this Ollama set-up; the Docker set-up uses its own pinned Ollama (0.40.21), which I did not test | measured (`ollama-embedding-check.txt`); Docker part is a guess |
| B | **AfPO lookup matches single letters to real populations at 90%.** The box is pre-filled with the column's codes (X, B, A, K, O, W). "X" became Tsonga, "B" Samburu, "K" and "O" both Khoekhoe, all "fuzzy, 90%". These wrong codes were saved into the mapping and the mapping CSV. Cause: the fuzzy matcher (rapidfuzz `WRatio`, cut-off 85) scores a one-letter text found inside a longer name at 90. | Medium: wrong ontology codes end up in exported files | measured |
| C | **The AfPO switch is forgotten on reload or in a new tab.** It is kept only in the page's memory. After a reload, Map Studies tells you to switch on AfPO even though you did before running Initialise. | Low to medium: confusing | measured |
| D | **"Force re-run" replaces descriptions the researcher wrote.** After a forced re-run, `pt` ("patient ID" in the uploaded file) read "*Patient identifier is already translated. For 'pt' I'll try again: patient", which is AI chatter. The code says force re-run does this on purpose; the checkbox label only says "overwrite existing results". | Low: design question | measured |
| E | **Lookup-table mappings are saved as number types.** The type boxes are hidden for lookup tables but still send "float", so the mapping CSV says `float,float` for smoking status. The output itself was correct. | Low | measured |
| F | **Small wording and display issues.** A refused formula says "Unsupported expression node: Call" (programmer language). The preview shows `173.28155999999998` instead of a rounded number. "Saved successfully." from the previous variable stays visible on the next one. | Low | measured |
| G | **Sample data quirks.** `example_data/target_variables.csv` has a typo in the sex categories (`Male', 'Female', 'integerersex'`). The sample `dataset_variables.csv` files start with an unnamed index column, which is saved as `Unnamed: 0`. | Low: sample files only | measured |
| H | AfPO matches are stored in the mapping table but not applied to the exported data (ethnicity codes are copied through unchanged). Probably by design; worth confirming. | Question | inferred |
| I | Once, the Chrome tab stopped producing screenshots on Map Studies. The page still answered, and a new tab showed the same page fine. | Inconclusive: most likely Chrome, not the app | measured once |

Not covered: mapping in the ACE_Uganda study (it was uploaded and initialised, not mapped), cloud AI providers (no keys used), the Docker images, and actually submitting an AfPO issue to GitHub.

---

## Part 3: Fixes made for items 1, 2 and 4b

Done in the branch `claude/elastic-cannon-0f3753` (not committed or pushed yet).

| Fix | What changed |
|---|---|
| 1 | The backend accepts pages from `localhost`, `127.0.0.1` and `[::1]`, any port or none. Look-alike addresses (`127.0.0.1.evil.example`, `localhost.evil.example`, `https://...`, `null`) are still refused. |
| 2 | Every upload file is checked before anything is written. The study is written into a hidden folder and renamed into place in one step. A name already in use (ignoring capitals) is refused with "A study called X already exists. Delete it first, or choose another name." Names starting with `_` are refused, because the study list hides them. A bad PDF now says "The context document is not a PDF file." |
| 4b | The exported script refuses `True`, `False`, `None` and bytes in formulas, like the app does. |

Evidence:

- `fix-tests-before.txt`: the new tests failing on the old code (12 in round one, 6 more added after review).
- `fix-tests-after.txt`: all 29 new tests passing.
- `full-suite-after-fixes.txt`: the whole test suite, 453 passed, 4 skipped, 0 failed.
- Screenshots of the fixes working live in Chrome at `127.0.0.1:8080`:

![Bad PDF at 127.0.0.1: plain message, request reached the backend](screenshots/fix-127-bad-pdf-plain-message.jpg)
![Upload at 127.0.0.1 works and the list loads](screenshots/fix-127-upload-works.jpg)
![Same name again is refused, old study untouched](screenshots/fix-name-taken-refused.jpg)

Reviews run on the fix: code review (standards and spec) and security review. Security found nothing. The spec review found four gaps (no-port addresses, `_` names, names differing only in capitals, leftover temp folders). All four were fixed with tests *after* the screenshots above were taken. Those second-round changes do not alter the three screens shown; the tests cover the new cases.

---

## Part 4: Testing branch (`eval/instrumentation-build`), checked without screenshots

Commit `75f5afb` (main's 0.8.26 plus the testing extras), run from source with the testing switches on, in a fresh browser session. Everything below was measured by clicking in Chrome.

**Works:** the orange "TESTING BUILD" banner; the data-use notice on first visit; check-ins after Upload Codebook, Upload Studies, Initialise, Map Studies and Download Results, with answers saved in the browser; the Evaluation Report questionnaire; the list of check-ins still missing, with links that open each one; the performance log (`logs/benchmark_log.jsonl`) with hardware and per-stage times; Initialise (about 3.2 minutes for one 20-variable study, no errors); mapping, all four downloads, and the exported script matching the app's output exactly. "Submit Report" builds a correct GitHub new-issue link (title, labels `evaluation, has-skipped-checkins`, timings, skipped steps). The link was caught, not opened, so nothing was posted.

**Problems found on the testing branch:**

1. **Test Connection is out of reach on an ordinary laptop screen.** With the banner and the extra "Evaluation Report" menu item, the AI panel's bottom (with Test Connection) sits about 120 pixels below a 911-pixel-tall window and cannot be scrolled into view. Initialise cannot run until Test Connection is clicked, so a tester on a screen like this gets stuck, unless they think to zoom out. Cause: the panel is `max-h-[60vh]` and set not to shrink (`Sidebar.tsx`). `main` uses the same sidebar code, so a shorter screen (around 768 pixels) probably hits the same wall there. That part is a guess; I didn't check it.
2. **Clicking outside a check-in counts as "skipped" and it never comes back.** The report page only chases check-ins with no record at all, so a stray click loses that answer for good. Two of my five in-flow check-ins were lost this way.
3. **The AfPO check-in quietly stops being required after a page reload.** It is required only while the AfPO switch is on, and that switch is forgotten on reload (problem C in Part 2). The "still missing" links reload the page, so following one dropped the AfPO question from the list.

Per-stage times from the performance log (one study, one run, `llama3.1:8b` for chat and embeddings): descriptions 93 s, embeddings 66 s, patient-ID/date suggestions 36 s, matching 4 s, PDF 1 s. Embeddings were about a third of Initialise, which puts a number on item 4c.

The browser's earlier testing session (9 October, "Walkthrough answer…") was saved before this test and put back afterwards.

---

## Part 5: Second round of fixes (the problems found in Parts 2 and 4)

All on the same branch `claude/elastic-cannon-0f3753`, except the check-in fix, which is testing-build-only and sits on its own branch `eval-work/checkin-outside-click` (eval changes never go to main). Nothing is committed or pushed yet. All results below are measured.

| Problem (from Parts 2 and 4) | What changed | Proof |
|---|---|---|
| Test Connection out of reach (eval 1) | The AI panel may now shrink and scrolls inside the sidebar | `fix2-sidebar-measurement.txt`: reachable at sidebar heights 819, 700, 600 and 520 px; `fix2-test-connection-visible.jpg` |
| AfPO single letters matched (B) | A guess needs the whole value to be close to a name, or one whole word to be a known name. Chosen by you over the plain 3-letter cut-off, which still let "unk" and "oth" through | `fix2-afpo-lookup-after.txt`, `fix2-afpo-lookup-after.jpg`: X, unk, oth not found; Baganda, Lango, Acholi, Ganda still found; "Luo tribe" and "Yorub" found |
| AfPO switch forgotten (C, eval 3) | Saved for the browser tab, like the AI settings | `fix2-afpo-switch-kept-after-reload.jpg`; no page-loading warnings in the console |
| Broken embeddings not noticed (A) | Warning line in the Initialise log plus an amber finish banner. Texts differing only in capitals or spaces don't count, so healthy models don't set it off | `fix2-embedding-warning-line.png`, `fix2-embedding-warning-banner.jpg`: "gave 39 different texts exactly the same result" with this computer's nomic model |
| Force re-run replaced your descriptions (D) | Only the AI's own descriptions are redone. Chosen by you | AfPO_Uganda_Clinical descriptions identical before and after a forced re-run |
| Rounding noise (F) | Results rounded to 15 significant digits in the preview, downloads and script. Whole numbers are never rounded, so a 16-digit ID keeps its last digit | `fix2-preview-rounded.jpg` (83.5 becomes 184.0841); downloaded data and script output identical |
| Programmer-language formula messages (F) | All refusals reworded, for example "Only + - * / can be used for sums in a formula." | `fix2-formula-message-plain.jpg` |
| Misleading "Saved successfully." (F) | Now "Saved wt_kg." | seen live after the page moved on to `ht_cm` |
| Sample data typos (G) | `intersex`, `HANCESTRO`, `groupb_strep_infection` restored; index column removed from the three sample variable lists and from the generator. The example *data* files keep theirs on purpose (the generator says it mirrors real files) | `git diff example_data` |
| Check-in lost on an outside click (eval 2) | Outside clicks do nothing; Skip, the close button and Esc still skip. Chosen by you | `fix2-eval-checkin-stays-open.jpg`: open after two outside clicks, nothing recorded; Skip still records a skip |

**Tests:** each fix got tests that fail on the old code first (`fix2-tests-before-*.txt`, `fix3-tests-before-afpo.txt`). Full suite after all fixes: 487 passed, 4 skipped, 0 failed (`full-suite-after-fixes-round3.txt`).

**Reviews:** security review found nothing. The code review found four things, all fixed and covered by tests:
- 3-letter placeholders still matched.
- The new warning could fire for a healthy model.
- Rounding could cut a 16-digit whole number.
- Two formula messages still used programmer language.

**Left as is, on purpose:**
- Lookup-table mappings still save the hidden type as "float" (problem E). The output was correct, and changing it risks changing results.
- On a reload with AfPO on, the switch shows "off" for one frame before it restores.
- The testing branch only gets the main-side fixes (including the AfPO switch) when they are merged into it after release.
