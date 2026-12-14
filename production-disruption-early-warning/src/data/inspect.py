"""Dataset inspection and data quality profiling for all raw CSV files."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"

CANDIDATE_ENCODINGS = ["utf-8", "utf-8-sig", "cp1252", "latin-1"]
TIMESTAMP_NAME_HINTS = ("date", "time", "timestamp", "datetime", "created_at", "updated_at")


def detect_encoding_and_delimiter(file_path: Path) -> tuple[str, str]:
    raw_bytes = file_path.read_bytes()[:65536]
    chosen_encoding = "utf-8"
    decoded_sample = ""
    for enc in CANDIDATE_ENCODINGS:
        try:
            decoded_sample = raw_bytes.decode(enc)
            chosen_encoding = enc
            break
        except UnicodeDecodeError:
            continue
    else:
        chosen_encoding = "latin-1"
        decoded_sample = raw_bytes.decode("latin-1", errors="replace")

    delimiter = ","
    try:
        sample_lines = "\n".join(decoded_sample.splitlines()[:20])
        dialect = csv.Sniffer().sniff(sample_lines, delimiters=",;\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ","
    return chosen_encoding, delimiter


def is_probable_timestamp_column(col_name: str, series: pd.Series) -> bool:
    if pd.api.types.is_numeric_dtype(series):
        return False
    lower_name = col_name.lower()
    if any(hint in lower_name for hint in TIMESTAMP_NAME_HINTS):
        return True
    non_null = series.dropna().astype(str).head(50)
    if non_null.empty:
        return False
    # Check if strings look like ISO or slash dates
    looks_like_date = non_null.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}").mean()
    return float(looks_like_date) > 0.7


def inspect_csv(file_path: Path, dataset_name: str) -> dict[str, Any]:
    encoding, delimiter = detect_encoding_and_delimiter(file_path)
    df = pd.read_csv(file_path, encoding=encoding, sep=delimiter, low_memory=False)
    row_count = int(len(df))
    col_count = int(len(df.columns))
    duplicate_rows = int(df.duplicated().sum())

    missing_details: list[dict[str, Any]] = []
    quality_details: list[dict[str, Any]] = []
    column_profiles: list[dict[str, Any]] = []

    invalid_timestamp_total = 0
    outlier_total = 0

    for col in df.columns:
        series = df[col]
        missing_count = int(series.isna().sum())
        missing_pct = round((missing_count / row_count) * 100, 4) if row_count > 0 else 0.0
        unique_count = int(series.nunique(dropna=True))

        missing_details.append(
            {
                "dataset": dataset_name,
                "file_name": file_path.name,
                "column_name": col,
                "dtype": str(series.dtype),
                "total_rows": row_count,
                "missing_count": missing_count,
                "missing_pct": missing_pct,
                "unique_count": unique_count,
            }
        )

        invalid_ts_count = 0
        outlier_count = 0
        min_val: Any = None
        max_val: Any = None
        mean_val: Any = None
        std_val: Any = None

        if is_probable_timestamp_column(col, series):
            non_null_mask = series.notna()
            parsed = pd.to_datetime(series[non_null_mask], errors="coerce", format="mixed")
            invalid_ts_count = int(parsed.isna().sum())
            invalid_timestamp_total += invalid_ts_count
            valid_ts = parsed.dropna()
            if not valid_ts.empty:
                min_val = valid_ts.min().isoformat()
                max_val = valid_ts.max().isoformat()
        elif pd.api.types.is_numeric_dtype(series):
            valid_num = pd.to_numeric(series, errors="coerce").dropna()
            if not valid_num.empty:
                min_val = float(valid_num.min())
                max_val = float(valid_num.max())
                mean_val = round(float(valid_num.mean()), 4)
                std_val = round(float(valid_num.std(ddof=1)) if len(valid_num) > 1 else 0.0, 4)
                q1 = float(valid_num.quantile(0.25))
                q3 = float(valid_num.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr
                    outlier_count = int(((valid_num < lower) | (valid_num > upper)).sum())
                    outlier_total += outlier_count

        quality_issue = "OK"
        issues: list[str] = []
        if missing_pct > 0:
            issues.append(f"missing={missing_pct}%")
        if invalid_ts_count > 0:
            issues.append(f"invalid_timestamps={invalid_ts_count}")
        if outlier_count > 0:
            issues.append(f"iqr_outliers={outlier_count}")
        if issues:
            quality_issue = "; ".join(issues)

        quality_details.append(
            {
                "dataset": dataset_name,
                "file_name": file_path.name,
                "column_name": col,
                "dtype": str(series.dtype),
                "missing_count": missing_count,
                "missing_pct": missing_pct,
                "invalid_timestamps": invalid_ts_count,
                "iqr_outliers": outlier_count,
                "min": min_val,
                "max": max_val,
                "mean": mean_val,
                "std": std_val,
                "quality_notes": quality_issue,
            }
        )

        sample_vals = [str(v) for v in series.dropna().head(3).tolist()]
        column_profiles.append(
            {
                "name": col,
                "dtype": str(series.dtype),
                "missing_count": missing_count,
                "missing_pct": missing_pct,
                "unique_count": unique_count,
                "invalid_timestamps": invalid_ts_count,
                "iqr_outliers": outlier_count,
                "min": min_val,
                "max": max_val,
                "mean": mean_val,
                "samples": sample_vals,
            }
        )

    return {
        "dataset": dataset_name,
        "file_name": file_path.name,
        "file_path": str(file_path),
        "file_size_bytes": int(file_path.stat().st_size),
        "encoding": encoding,
        "delimiter": repr(delimiter),
        "row_count": row_count,
        "column_count": col_count,
        "duplicate_rows": duplicate_rows,
        "total_missing_cells": int(df.isna().sum().sum()),
        "invalid_timestamps_total": invalid_timestamp_total,
        "iqr_outliers_total": outlier_total,
        "columns": list(df.columns),
        "column_profiles": column_profiles,
        "missing_details": missing_details,
        "quality_details": quality_details,
    }


def run_inspection() -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    datasets = ["mfg005", "microsoft_pdm", "ai4i"]

    file_summaries: list[dict[str, Any]] = []
    missing_rows: list[dict[str, Any]] = []
    quality_rows: list[dict[str, Any]] = []
    json_summary: dict[str, Any] = {"datasets": {}}

    for ds in datasets:
        ds_dir = RAW_DIR / ds
        csv_files = sorted(ds_dir.rglob("*.csv")) if ds_dir.exists() else []
        json_summary["datasets"][ds] = {"file_count": len(csv_files), "files": []}
        for csv_path in csv_files:
            logger.info("Inspecting [%s] %s", ds, csv_path.name)
            info = inspect_csv(csv_path, ds)
            missing_rows.extend(info.pop("missing_details"))
            quality_rows.extend(info.pop("quality_details"))
            column_profiles = info.pop("column_profiles")
            file_summaries.append(
                {
                    "dataset": info["dataset"],
                    "file_name": info["file_name"],
                    "file_size_bytes": info["file_size_bytes"],
                    "encoding": info["encoding"],
                    "delimiter": info["delimiter"],
                    "row_count": info["row_count"],
                    "column_count": info["column_count"],
                    "duplicate_rows": info["duplicate_rows"],
                    "total_missing_cells": info["total_missing_cells"],
                    "invalid_timestamps_total": info["invalid_timestamps_total"],
                    "iqr_outliers_total": info["iqr_outliers_total"],
                    "columns": "|".join(info["columns"]),
                }
            )
            info["column_profiles"] = column_profiles
            json_summary["datasets"][ds]["files"].append(info)

    inspection_df = pd.DataFrame(file_summaries)
    missing_df = pd.DataFrame(missing_rows)
    quality_df = pd.DataFrame(quality_rows)

    inspection_df.to_csv(REPORTS_DIR / "dataset_inspection_report.csv", index=False)
    missing_df.to_csv(REPORTS_DIR / "missing_values_report.csv", index=False)
    quality_df.to_csv(REPORTS_DIR / "data_quality_report.csv", index=False)
    (REPORTS_DIR / "dataset_summary.json").write_text(
        json.dumps(json_summary, indent=2, default=str),
        encoding="utf-8",
    )

    write_markdown_report(json_summary, REPORTS_DIR / "dataset_inspection_report.md")
    logger.info("Inspection reports written to %s", REPORTS_DIR)
    return json_summary


def write_markdown_report(summary: dict[str, Any], out_path: Path) -> None:
    lines: list[str] = [
        "# Dataset Inspection & Quality Report",
        "",
        "This report summarizes all raw CSV files acquired and inspected from the three source datasets.",
        "",
    ]
    for ds_name, ds_info in summary.get("datasets", {}).items():
        lines.append(f"## Dataset: `{ds_name}` ({ds_info['file_count']} CSV file(s))")
        lines.append("")
        if not ds_info["files"]:
            lines.append("_No CSV files found._")
            lines.append("")
            continue
        for f in ds_info["files"]:
            lines.append(f"### `{f['file_name']}`")
            lines.append(f"- **Path**: `{f['file_path']}`")
            lines.append(f"- **Rows**: {f['row_count']:,} | **Columns**: {f['column_count']}")
            lines.append(
                f"- **Encoding**: `{f['encoding']}` | **Delimiter**: `{f['delimiter']}` | "
                f"**Duplicate rows**: {f['duplicate_rows']:,}"
            )
            lines.append(
                f"- **Missing cells**: {f['total_missing_cells']:,} | "
                f"**Invalid timestamps**: {f['invalid_timestamps_total']:,} | "
                f"**IQR outliers**: {f['iqr_outliers_total']:,}"
            )
            lines.append("")
            lines.append("| Column | Dtype | Missing | Unique | Min | Max | Outliers |")
            lines.append("|---|---|---:|---:|---|---|---:|")
            for c in f["column_profiles"]:
                lines.append(
                    f"| `{c['name']}` | `{c['dtype']}` | {c['missing_count']} ({c['missing_pct']}%) | "
                    f"{c['unique_count']} | {c['min']} | {c['max']} | {c['iqr_outliers']} |"
                )
            lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    run_inspection()
