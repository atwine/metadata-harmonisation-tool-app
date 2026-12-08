from __future__ import annotations
import io
import os
import re
import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile


def list_studies() -> list[str]:
    input_path = Path("input")
    if not input_path.exists():
        return []
    # Folders starting with "." (save_study's half-written ones) or "_" are not studies.
    return [
        name for name in os.listdir(input_path)
        if (input_path / name).is_dir()
        and not name.startswith(".")
        and not name.startswith("_")
    ]


class StudyNameTaken(Exception):
    def __init__(self, existing: str):
        super().__init__(existing)
        self.existing = existing


def existing_study_named(name: str) -> str | None:
    """The folder already holding a study of this name, ignoring capitals, or None.
    Ignoring capitals everywhere stops Cohort and cohort being two studies on Linux
    that would collide when the workspace moves to Windows or a Mac."""
    root = Path("input")
    if not root.exists():
        return None
    return next((p.name for p in root.iterdir() if p.name.lower() == name.lower()), None)


def save_study(name: str, files: dict[str, bytes]) -> None:
    """Saves a new study's files under input/<name>. They are written into a hidden
    folder that is renamed into place in one step, so the study appears whole or not
    at all. Raises StudyNameTaken if the name is in use."""
    root = Path("input")
    root.mkdir(parents=True, exist_ok=True)
    taken = existing_study_named(name)
    if taken:
        raise StudyNameTaken(taken)
    staging = root / f".upload-{uuid.uuid4().hex}"
    try:
        staging.mkdir()
        for file_name, content in files.items():
            (staging / file_name).write_bytes(content)
        try:
            staging.rename(root / name)
        except OSError:
            taken = existing_study_named(name)
            if taken:
                raise StudyNameTaken(taken)
            raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def sanitise_study_name(raw: str) -> str:
    clean = re.sub(r"[^\w\s\-]", "", raw).strip()
    clean = re.sub(r"\s+", "_", clean)
    if not clean:
        raise ValueError("Study title is empty after sanitisation")
    if clean.startswith("_"):
        raise ValueError("A study name cannot start with _.")
    root = Path("input").resolve()
    resolved = (root / clean).resolve()
    if resolved == root or not resolved.is_relative_to(root):
        raise ValueError("Invalid study name (path traversal detected)")
    return clean


async def read_capped(upload: UploadFile, max_bytes: int) -> bytes | None:
    """The upload's bytes, or None once it is larger than max_bytes.
    Reads in pieces so an oversized file is never held in memory whole."""
    pieces: list[bytes] = []
    total = 0
    while piece := await upload.read(1024 * 1024):
        total += len(piece)
        if total > max_bytes:
            return None
        pieces.append(piece)
    return b"".join(pieces)


def validate_pdf_magic(content: bytes) -> bool:
    return content[:4] == b"%PDF"


def get_study_status(study_name: str) -> str:
    from storage import db

    study_dir = Path("input") / study_name
    recs_path = study_dir / "dataset_variables_with_PID_date_recommendations.csv"

    if not recs_path.exists():
        return "uploaded"

    try:
        total, todo_count = db.count_todo(study_name)
    except Exception:
        return "initialised"

    if total == 0:
        return "initialised"
    if todo_count == total:
        return "initialised"
    if todo_count == 0:
        return "complete"
    return "mapping"


_FORMULA_STARTS = ("=", "+", "-", "@", chr(9), chr(13))  # 9 is a tab, 13 a carriage return


def _is_number(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        return False


def neutralise_formulas(df):
    """A copy of df where text that a spreadsheet would run as a formula starts with a
    single quote instead, which Excel and LibreOffice show as plain text. Numbers such
    as -5 are left alone. Used for the mapping files only: participant data files are
    never changed (owner decision, 2026-12-07)."""
    def fix(value):
        if isinstance(value, str) and value.startswith(_FORMULA_STARTS) and not _is_number(value):
            return "'" + value
        return value

    import pandas as pd

    df = df.copy()
    for col in df.columns:
        # Not "dtype == object": pandas 3 gives text columns their own type.
        if not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].map(fix)
    return df


def read_csv_robust(content: str):
    """Parse CSV with automatic delimiter detection via clevercsv, fallback to pandas."""
    try:
        import clevercsv
        dialect = clevercsv.Sniffer().sniff(content[:4096], verbose=False)
        if dialect and dialect.delimiter:
            import pandas as pd
            return pd.read_csv(io.StringIO(content), sep=dialect.delimiter)
    except Exception:
        pass
    import pandas as pd
    return pd.read_csv(io.StringIO(content))
