import shutil
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from core.errors import CSV_UNREADABLE, log_failure
from models.schemas import Study, StudyUploadResponse
from storage import db
from storage.files import (
    StudyNameTaken,
    check_new_study_name,
    existing_study_named,
    get_study_status,
    list_studies,
    read_capped,
    read_csv_robust,
    sanitise_study_name,
    save_study,
    study_name_in_use,
    validate_pdf_magic,
)
from core.validation import validate_study_variables_df

router = APIRouter()

NAME_TAKEN = "A study called %s already exists. Delete it first, or choose another name."


@router.post("/upload", response_model=StudyUploadResponse)
async def upload_study(
    study_title: str = Form(...),
    variables_file: UploadFile = File(...),
    example_data_file: Optional[UploadFile] = File(None),
    context_pdf: Optional[UploadFile] = File(None),
):
    try:
        study_name = sanitise_study_name(study_title)
        check_new_study_name(study_name)
    except ValueError as e:
        raise HTTPException(400, str(e))
    taken = existing_study_named(study_name)
    if taken:
        raise HTTPException(409, NAME_TAKEN % taken)

    # Variables CSV
    vars_content = await read_capped(variables_file, 10 * 1024 * 1024)
    if vars_content is None:
        raise HTTPException(400, "Variables file exceeds 10 MB limit")
    try:
        text = vars_content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(400, "Variables file must be UTF-8 encoded")
    try:
        vars_df = read_csv_robust(text)
    except Exception as e:
        log_failure("study variables CSV parse", e)
        raise HTTPException(400, CSV_UNREADABLE)

    errors, warnings = validate_study_variables_df(vars_df)
    if errors:
        raise HTTPException(400, "; ".join(errors))

    # Every file is read and checked before anything is written, so a refused
    # upload leaves nothing behind.
    ex_content = None
    if example_data_file and example_data_file.filename:
        ex_content = await read_capped(example_data_file, 100 * 1024 * 1024)
        if ex_content is None:
            raise HTTPException(400, "Example data file exceeds 100 MB limit")

    pdf_content = None
    if context_pdf and context_pdf.filename:
        pdf_content = await read_capped(context_pdf, 50 * 1024 * 1024)
        if pdf_content is None:
            raise HTTPException(400, "PDF exceeds 50 MB limit")
        if not validate_pdf_magic(pdf_content):
            raise HTTPException(400, "The context document is not a PDF file.")

    files = {"dataset_variables.csv": vars_df.to_csv(index=False).encode("utf-8")}
    if ex_content is not None:
        files["example_data.csv"] = ex_content
    if pdf_content is not None:
        files["context.pdf"] = pdf_content
    try:
        save_study(study_name, files)
    except StudyNameTaken as e:
        raise HTTPException(409, NAME_TAKEN % e.existing)
    except OSError as e:
        log_failure("study upload save", e)
        raise HTTPException(500, "The study could not be saved.")

    return StudyUploadResponse(
        study_name=study_name,
        variable_count=len(vars_df),
        has_example_data=ex_content is not None,
        has_context_pdf=pdf_content is not None,
        warnings=warnings,
    )


@router.get("/", response_model=list[Study])
async def list_studies_endpoint():
    studies: list[Study] = []
    for name in list_studies():
        study_dir = Path("input") / name
        vars_path = study_dir / "dataset_variables.csv"
        var_count = 0
        if vars_path.exists():
            try:
                df = pd.read_csv(vars_path)
                var_count = len(df)
            except Exception:
                pass

        has_results = db.study_has_any_mappings(name)
        has_mapped = db.study_has_mapped_variable(name)

        studies.append(
            Study(
                name=name,
                variable_count=var_count,
                has_example_data=(study_dir / "example_data.csv").exists(),
                has_context_pdf=(study_dir / "context.pdf").exists(),
                has_results=has_results,
                has_mapped_variable=has_mapped,
                status=get_study_status(name),
            )
        )
    return studies


@router.delete("/{study_name}")
async def delete_study(study_name: str):
    try:
        safe_name = study_name_in_use(study_name)
    except ValueError as e:
        raise HTTPException(400, str(e))

    # study_name_in_use has already checked the name stays inside input/.
    # A link is removed as a link, never followed into the folder it points at.
    study_dir = Path("input") / safe_name
    if study_dir.is_symlink():
        study_dir.unlink()
    elif study_dir.is_dir():
        # Only a folder is a study: a file that happens to share the name is left alone.
        shutil.rmtree(study_dir)

    db.delete_study_data(safe_name)

    return {"status": "deleted", "study": safe_name}
