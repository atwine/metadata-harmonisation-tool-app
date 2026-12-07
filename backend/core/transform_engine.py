"""
Applies confirmed mappings + transformations to example data and returns a ZIP of CSVs.
Mirrors the reference Streamlit app's download package (app/components/transform_engine.py
and download.py): per study, the ZIP contains original_data.csv, {study}_transformed.csv,
mapping_summary.csv and validation_report.txt/summary.txt — not just the transformed CSV.
"""
from __future__ import annotations
import collections
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from core.transformation_utils import direct_convert, categorical_convert
from core.errors import log_failure
from storage import db
from storage.files import neutralise_formulas


def apply_transformations(studies: list[str]) -> tuple[bytes, list[dict]]:
    """
    Returns (zip_bytes, results_list).
    results_list contains one dict per study: {"study", "status", "reason"?, "metrics"?}.
    status is "ok" or "skipped" (with a human-readable "reason").
    A study is namespaced under its own folder in the ZIP so multiple studies can be
    exported together without filename collisions.
    """
    zip_buffer = io.BytesIO()
    results: list[dict] = []

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for study in studies:
            outcome = _transform_study(study)
            results.append({k: v for k, v in outcome.items() if k != "files"})
            for filename, content in outcome.get("files", {}).items():
                zf.writestr(f"{study}/{filename}", content)

        skipped = [r for r in results if r["status"] == "skipped"]
        if skipped:
            lines = ["Studies skipped from this export:", ""]
            for r in skipped:
                lines.append(f"- {r['study']}: {r['reason']}")
            zf.writestr("SKIPPED.txt", "\n".join(lines))

    zip_buffer.seek(0)
    return zip_buffer.read(), results


def _transform_study(study: str) -> dict:
    example_path = Path("input") / study / "example_data.csv"

    if not db.study_has_any_mappings(study):
        return {"study": study, "status": "skipped", "reason": "No mapping results yet"}
    if not example_path.exists():
        return {
            "study": study,
            "status": "skipped",
            "reason": "No example_data.csv (metadata-only study) — use the mapping CSV export instead",
        }

    try:
        source_df = pd.read_csv(example_path)
        mapping_df = pd.DataFrame(db.list_mappings(study))
    except Exception as e:
        log_failure("transform read", e)
        return {"study": study, "status": "skipped", "reason": "Could not read the study's data or mappings. Check the server log."}

    mapped_rows = mapping_df[mapping_df["marked"].astype(str).str.strip() == "Successfully mapped"]
    output_cols: dict[str, list] = {}
    col_owner: dict[str, str] = {}  # codebook column name -> the study_var that claimed it
    metrics: list[dict] = []
    warnings: list[str] = []

    for _, row in mapped_rows.iterrows():
        study_var    = row.get("study_var")
        codebook_var = row.get("codebook_var")
        t_type       = row.get("transformation_type")
        t_instr      = row.get("transformation_instructions")
        src_dtype    = str(row.get("source_dtype") or "string")
        tgt_dtype    = str(row.get("target_dtype") or "string")

        if not study_var or study_var not in source_df.columns:
            warnings.append(f"Source column missing: {study_var}")
            metrics.append({"variable": study_var, "successes": 0, "errors": 1, "warning": "Source column not found in example data"})
            continue

        col_name = str(codebook_var) if codebook_var else str(study_var)
        if col_name in output_cols:
            # Two study variables mapped to the same codebook column would
            # otherwise silently overwrite each other in the output — keep
            # whichever was mapped first and surface the conflict instead.
            warnings.append(
                f"Skipped '{study_var}': codebook column '{col_name}' is already filled by "
                f"'{col_owner[col_name]}' — two variables can't map to the same output column."
            )
            metrics.append({
                "variable": study_var,
                "successes": 0,
                "errors": 1,
                "warning": f"Duplicate mapping to '{col_name}' (kept '{col_owner[col_name]}' instead)",
            })
            continue

        results_col: list = []
        errors = 0
        not_in_table: collections.Counter = collections.Counter()
        has_instr = isinstance(t_instr, str) and t_instr.strip()

        if not has_instr:
            warnings.append(f"No transformation for {study_var} -> {codebook_var}; copied through.")

        for val in source_df[study_var]:
            try:
                if pd.isna(val):
                    results_col.append(np.nan)
                    continue
                if not has_instr:
                    # No formula means no change: the value is copied as it is.
                    results_col.append(val)
                elif t_type == "Direct":
                    results_col.append(direct_convert(val, str(t_instr), src_dtype, tgt_dtype))
                elif t_type == "Categorical":
                    result = categorical_convert(val, str(t_instr))
                    if isinstance(result, float) and np.isnan(result):
                        not_in_table[str(val)] += 1
                    results_col.append(result)
                else:
                    warnings.append(f"Unknown transformation type for {study_var}: {t_type}; copied through.")
                    results_col.append(val)
            except Exception:
                results_col.append(np.nan)
                errors += 1

        if errors:
            warnings.append(
                f"{errors} value(s) of {study_var} could not be converted and were left empty (counted as errors)."
            )
        if not_in_table:
            warnings.append(_not_in_table_warning(study_var, not_in_table))
        output_cols[col_name] = results_col
        col_owner[col_name] = study_var
        metrics.append({
            "variable": study_var,
            "successes": len(results_col) - errors,
            "errors": errors,
        })

    if not output_cols:
        return {"study": study, "status": "skipped", "reason": "No variables marked 'Successfully mapped' with usable data"}

    transformed_df = pd.DataFrame(output_cols)

    total_success = sum(m["successes"] for m in metrics)
    total_errors  = sum(m["errors"] for m in metrics)
    total_records = total_success + total_errors
    success_rate  = (100.0 * total_success / total_records) if total_records else 0.0

    summary_lines = [
        f"Study: {study}",
        f"Variables processed: {len(metrics)}",
        f"Total records processed: {total_records}",
        f"Successes: {total_success}",
        f"Errors: {total_errors}",
        f"Success rate: {success_rate:.2f}%",
    ]
    if warnings:
        summary_lines += ["", "Warnings:"] + [f"- {w}" for w in warnings]

    validation_lines = ["Validation Report", "=================", ""]
    for m in metrics:
        validation_lines.append(f"- {m['variable']}: success={m['successes']}, errors={m['errors']}")
    validation_lines += ["", f"Total successes: {total_success}", f"Total errors: {total_errors}"]
    if warnings:
        validation_lines += ["", "Warnings:"] + [f"- {w}" for w in warnings]

    summary_cols = [c for c in [
        "study_var", "codebook_var", "confidence", "marked",
        "transformation_type", "source_dtype", "target_dtype", "transformation_instructions",
        "afpo_values_mapped", "afpo_values_gaps",
    ] if c in mapping_df.columns]

    files = {
        "original_data.csv": source_df.to_csv(index=False),
        f"{study}_transformed.csv": transformed_df.to_csv(index=False),
        "mapping_summary.csv": neutralise_formulas(mapping_df[summary_cols]).to_csv(index=False),
        "validation_report.txt": "\n".join(validation_lines),
        "summary.txt": "\n".join(summary_lines),
    }

    return {"study": study, "status": "ok", "metrics": metrics, "files": files}


MAX_MISSING_LISTED = 10
MAX_MISSING_CHARS = 50


def _not_in_table_warning(study_var: str, not_in_table: collections.Counter) -> str:
    """One report line naming the values a lookup table did not know. They are left empty
    and are not counted as errors, the same as in the downloadable script."""
    by_count = sorted(not_in_table.items(), key=lambda kv: (-kv[1], kv[0]))
    listed = ", ".join(
        "%s (%d row%s)" % (json.dumps(value[:MAX_MISSING_CHARS]), rows, "" if rows == 1 else "s")
        for value, rows in by_count[:MAX_MISSING_LISTED]
    )
    more = len(by_count) - MAX_MISSING_LISTED
    if more > 0:
        listed += ", and %d more distinct value(s)" % more
    return (
        f"{sum(not_in_table.values())} value(s) of {study_var} are not in the lookup table "
        f"and were left empty (not counted as errors): {listed}"
    )
