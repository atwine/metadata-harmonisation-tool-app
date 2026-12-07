# Metadata Harmonisation Tool

A web application for mapping study dataset variables onto a canonical target codebook, built for the [eLwazi Open Data Science Platform](https://elwazi.org).

**New here?** The [step-by-step guide](https://elwazi.github.io/metadata-harmonisation-tool-docs/) walks you through installing and using the app.

See [CHANGELOG.md](CHANGELOG.md) for release notes.

## What it does

You upload a target codebook (the standard list of variables you want) and one or more study datasets. An AI model describes each study variable in plain words and suggests the best codebook match. You review each suggestion, approve or change it, and download the result.

Everything runs on your own computer. With the built-in local AI (Ollama), your data never leaves the machine. If you choose an online AI provider (OpenAI, Anthropic or Azure OpenAI) in AI Configuration, variable names, descriptions and excerpts of your context document are sent to that company; the app warns you when you pick one.

**The five steps in the app:**
1. **Upload Codebook** — the target variable list (CSV)
2. **Upload Studies** — one or more study variable CSVs, with optional example data and a context PDF
3. **Initialise** — the AI writes descriptions and suggests matches
4. **Map Studies** — you review each variable and confirm its match
5. **Download Results** — export the mapping table, the transformed data, the audit log, or a script that applies your mappings to your full dataset (see [Transform your full dataset with a script](docs/script-export.md))

Each page offers a short guided tour the first time you open it; replay it anytime with "Take a tour".

Studies with population or ethnicity variables can also be checked against the [AfPO](https://github.com/h3abionet/afpo) (African Population Ontology). This is off by default; turn it on from the Initialise page.

> **Before you start:** your codebook and study files need specific column names and a CSV format. See [Preparing your input files](docs/input-file-format.md) (includes a quick REDCap conversion), as this is the step that takes most people the longest.

## What you need

- [Docker Desktop](https://www.docker.com/products/docker-desktop/), installed **and running** (open it and wait until it says "Docker Desktop is running").
- About 8 GB of free RAM.
- A few GB of free disk space for the AI models.
- A good internet connection for the first run (several GB of downloads).

You do not need to install Python, Node or anything else.

## Run it

Docker downloads ready-made copies of the app. The same steps work on Windows PCs, Intel Macs and Apple-Silicon Macs. You only need **one small file**, not the whole repository.

1. **Make an empty folder** anywhere (for example `mht`) and open a terminal in it.
   On a Mac use *Terminal*; on Windows use *PowerShell*.
   ```bash
   mkdir mht
   cd mht
   ```

2. **Download the one file** that tells Docker what to run.

   Mac or Linux:
   ```bash
   curl -O https://raw.githubusercontent.com/atwine/metadata-harmonisation-tool-app/main/docker-compose.hub.yml
   ```
   Windows (PowerShell) — note it is `curl.exe`, not `curl`:
   ```bash
   curl.exe -O https://raw.githubusercontent.com/atwine/metadata-harmonisation-tool-app/main/docker-compose.hub.yml
   ```

3. **Download the app:**
   ```bash
   docker compose -f docker-compose.hub.yml pull
   ```
   This is the **biggest download: several GB in total**. Do it on a good connection. If it is
   interrupted, just run the same command again — it skips whatever already finished.

4. **Start it:**
   ```bash
   docker compose -f docker-compose.hub.yml up
   ```
   The **first** time, it also downloads the AI models (several GB), so be patient.
   When you see `[ollama-entrypoint] models ready — serving.` it is ready.

5. **Open the app** in your browser: <http://localhost:8080>

**Which folder do I run these in?** Always the folder that contains
`docker-compose.hub.yml` — Docker looks for the file in the folder you are in.

**Your data** is saved in a folder called `harmonisation-data`, created next to the
file you downloaded. It is a normal folder — back it up by copying it. Stopping or
updating the app never deletes it.

**Stopping:** press `Ctrl+C` in the terminal, then run
`docker compose -f docker-compose.hub.yml down`.

**Updating to the newest version:** run steps 2, 3 and 4 again (download the file, `pull`,
then `up`). **Do not skip step 2** — the file itself sometimes changes, and an old copy can
leave the app open to other devices on your network.

**Something not working?** See the [Docker guide](docs/docker.md) for troubleshooting,
backups, and going back to an older version.

## Keep it on your own computer

The app has no login. By default only your own computer can reach it; do not open it to a
network you do not trust. Details are in [SECURITY.md](SECURITY.md).

## More detail

| If you want to… | Read |
|---|---|
| Follow a step-by-step guide to the whole app | [The online guide](https://elwazi.github.io/metadata-harmonisation-tool-docs/) |
| Prepare your CSV files | [docs/input-file-format.md](docs/input-file-format.md) |
| Troubleshoot Docker, back up data, use a different AI provider | [docs/docker.md](docs/docker.md) |
| Apply your mappings to a full dataset | [docs/script-export.md](docs/script-export.md) |
| Know what the audit trail records | [docs/audit-trail.md](docs/audit-trail.md) |
| Report a security problem, or see how the app protects data | [SECURITY.md](SECURITY.md) |
| Run or change the code (tech stack, project layout, running without Docker, branches) | [docs/development.md](docs/development.md) |
| Use the API | [docs/api.md](docs/api.md) |

## License

MIT
