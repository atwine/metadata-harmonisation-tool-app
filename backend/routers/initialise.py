import asyncio
import json
import shutil
import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from core.errors import ai_error_message, log_failure, server_error
from models.schemas import InitialiseRequest, InitialiseStatusResponse, StudyInitStatus
from storage import db
from storage.files import list_studies
from core.eval_logger import stage_timer, log_ai_config, log_variable_counts

router = APIRouter()

# Initialise rewrites the files in input/ for every study, so only one run at a time.
_RUN_LOCK = threading.Lock()


def _log_variable_counts_best_effort() -> None:
    """Best-effort row counts for the benchmark log — never lets a read
    failure (missing file, bad CSV) interrupt the actual pipeline."""
    import pandas as pd

    n_codebook_vars = 0
    try:
        n_codebook_vars = len(pd.read_csv(Path("input") / "target_variables.csv"))
    except Exception:
        pass

    for study in list_studies():
        try:
            n_study_vars = len(pd.read_csv(Path("input") / study / "dataset_variables.csv"))
        except Exception:
            continue
        log_variable_counts(study, n_study_vars, n_codebook_vars)


# ── SSE streaming endpoint ────────────────────────────────────────────────────

ALREADY_RUNNING = "The recommendation engine is already running. Wait for it to finish."


def emit(step: str, status: str, message: str) -> str:
    return f"data: {json.dumps({'step': step, 'status': status, 'message': message})}\n\n"


@router.post("/run")
async def run_initialise(body: InitialiseRequest):
    if _RUN_LOCK.locked():
        raise HTTPException(409, ALREADY_RUNNING)
    return StreamingResponse(locked_event_stream(body), media_type="text/event-stream")


async def locked_event_stream(body: InitialiseRequest):
    """The Initialise events, with the lock held from the first step until the work has
    really stopped. Closing the browser tab ends the stream, but a step that is already
    running in a worker thread cannot be stopped and carries on writing files, so the
    lock is handed to that step and released when it finishes."""
    if not _RUN_LOCK.acquire(blocking=False):
        yield emit("complete", "error", ALREADY_RUNNING)
        return
    step_in_progress = None

    async def in_thread(fn, *args):
        nonlocal step_in_progress
        step_in_progress = asyncio.get_running_loop().run_in_executor(None, fn, *args)
        # shield: a cancelled stream must not mark the still-running step as finished.
        return await asyncio.shield(step_in_progress)

    try:
        async for event in _run_phases(body, in_thread):
            yield event
    finally:
        if step_in_progress is not None and not step_in_progress.done():
            step_in_progress.add_done_callback(lambda _: _RUN_LOCK.release())
        else:
            _RUN_LOCK.release()


async def _run_phases(body: InitialiseRequest, in_thread):
    log_ai_config(body.ai_config)
    await in_thread(_log_variable_counts_best_effort)

    # Phase 1 — PDF conversion (no AI required)
    yield emit("pdf_conversion", "running", "Converting PDFs to text...")
    try:
        with stage_timer("pdf_conversion"):
            await in_thread(_run_pdf_conversion)
        yield emit("pdf_conversion", "done", "PDFs converted.")
    except Exception as e:
        log_failure("initialise/pdf_conversion", e)
        yield emit("pdf_conversion", "error", "PDF conversion failed. The study will continue without its context document.")
        # Non-fatal — continue

    # Phase 2 — Description generation
    yield emit("descriptions", "running", "Generating variable descriptions...")
    try:
        with stage_timer("descriptions"):
            await in_thread(
                _run_descriptions, body.ai_config, body.init_prompt, body.force_rerun
            )
        yield emit("descriptions", "done", "Descriptions generated.")
    except Exception as e:
        log_failure("initialise/descriptions", e)
        yield emit("descriptions", "error", f"Description generation failed. {ai_error_message(e)}")
        return  # Fatal — embeddings depend on descriptions

    # Phase 3 — Embeddings
    yield emit("embeddings", "running", "Generating embeddings...")
    try:
        with stage_timer("embeddings"):
            await in_thread(_run_embeddings, body.ai_config, body.force_rerun)
        yield emit("embeddings", "done", "Embeddings complete.")
    except Exception as e:
        log_failure("initialise/embeddings", e)
        yield emit("embeddings", "error", f"Embedding failed. {ai_error_message(e)}")
        return

    # Phase 4 — Semantic recommendations
    yield emit("recommendations", "running", "Building semantic recommendations...")
    try:
        with stage_timer("recommendations"):
            await in_thread(_run_recommendations, body.force_rerun)
        yield emit("recommendations", "done", "Recommendations ready.")
    except Exception as e:
        log_failure("initialise/recommendations", e)
        yield emit("recommendations", "error", "Recommendation generation failed. Check the server log for details.")
        return

    # Phase 5 — PID / Date recommendations
    yield emit("pid_date", "running", "Generating PID/Date recommendations...")
    try:
        with stage_timer("pid_date"):
            await in_thread(_run_pid_date, body.ai_config, body.force_rerun)
        yield emit("pid_date", "done", "PID/Date recommendations ready.")
    except Exception as e:
        log_failure("initialise/pid_date", e)
        yield emit("pid_date", "error", "PID/Date recommendation failed. Check the AI connection and the server log.")
        return

    yield emit("complete", "done", "Recommendation engine finished.")


# ── Thread-safe wrappers (run in a worker thread by in_thread) ──────────────────────

def _run_pdf_conversion():
    from core.recommendations import convert_pdf_to_txt
    convert_pdf_to_txt()


def _run_descriptions(ai_config, init_prompt: str, force_rerun: bool):
    from core.descriptions import generate_descriptions
    generate_descriptions(ai_config, init_prompt, force_rerun)


def _run_embeddings(ai_config, force_rerun: bool):
    from core.recommendations import get_embeddings
    get_embeddings(ai_config, force_rerun)


def _run_recommendations(force_rerun: bool):
    from core.recommendations import get_recommendations
    get_recommendations(force_rerun)


def _run_pid_date(ai_config, force_rerun: bool):
    from core.recommendations import get_PID_date_recommendations
    get_PID_date_recommendations(ai_config, force_rerun)


# ── Status endpoint ───────────────────────────────────────────────────────────

@router.get("/status", response_model=InitialiseStatusResponse)
async def get_status():
    studies_status: list[StudyInitStatus] = []
    for name in list_studies():
        study_dir = Path("input") / name
        studies_status.append(
            StudyInitStatus(
                name=name,
                descriptions_generated=(
                    study_dir / "dataset_variables_auto_completed.csv"
                ).exists(),
                embeddings_ready=(
                    study_dir / "dataset_variables_with_embeddings.csv"
                ).exists(),
                recommendations_ready=(
                    study_dir / "dataset_variables_with_recommendations.csv"
                ).exists(),
                pid_date_ready=(
                    study_dir / "dataset_variables_with_PID_date_recommendations.csv"
                ).exists(),
            )
        )

    return InitialiseStatusResponse(
        codebook_embedded=Path("input/target_variables_with_embeddings.csv").exists(),
        studies=studies_status,
    )


# ── Clear workspace ───────────────────────────────────────────────────────────

@router.post("/clear-workspace")
async def clear_workspace():
    """Empty input/ and results/. The error log in logs/ is kept: it holds no study
    data, and it is what a tester sends when something goes wrong."""
    project_root = Path(".").resolve()
    cleared: list[str] = []

    try:
        for d in ["input", "results"]:
            path = Path(d).resolve()
            # Safety: must be a direct child of project root
            if path.parent == project_root and path.exists():
                # Empty the folder but keep it: in Docker these are mounted
                # folders, and removing the mount point itself fails ("Device or resource busy").
                for child in path.iterdir():
                    if child.is_dir() and not child.is_symlink():
                        shutil.rmtree(child)
                    else:
                        child.unlink()
                cleared.append(d)

        db.clear_all()
    except Exception as e:
        raise server_error("/api/initialise/clear-workspace", e)

    return {"status": "cleared", "directories": cleared}
