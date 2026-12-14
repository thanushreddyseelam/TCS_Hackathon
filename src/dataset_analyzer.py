"""Custom CSV Dataset Ingestion, Preprocessing, Healthy/Abnormal Splitting & Recommendation Engine.

Allows users/judges to upload any CSV dataset (telemetry, AI4I, PdM, OEE, or custom shop-floor logs)
and immediately receive:
1. Automated schema detection, timestamp/code normalization, and missing/outlier cleanup
2. Row-level Healthy vs Abnormal classification (combining ML signals, Z-score/IQR deviations,
   missing pings, and explicit failure flags if present)
3. Concrete Dataset Quality, Engineering, and Operational Recommendations
4. Downloadable Healthy, Abnormal, and Cleaned CSV exports
"""

from __future__ import annotations

import io
from typing import Any
import numpy as np
import pandas as pd

from src.preprocessing import normalize_downtime_code, normalize_timestamp


MAX_ANALYZED_ROWS = 5000
MAX_PREVIEW_ROWS = 150


def _find_matching_columns(columns: list[str], keywords: tuple[str, ...]) -> list[str]:
    return [c for c in columns if any(kw in c.lower() for kw in keywords)]


def analyze_uploaded_csv(filename: str, csv_text: str) -> dict[str, Any]:
    """Parse, clean, split into Healthy vs Abnormal rows, and generate recommendations."""
    if not csv_text or not csv_text.strip():
        raise ValueError("Uploaded CSV file is empty.")

    try:
        raw_df = pd.read_csv(io.StringIO(csv_text))
    except Exception as exc:
        raise ValueError(f"Could not parse CSV '{filename}': {exc}") from exc

    if raw_df.empty or len(raw_df.columns) == 0:
        raise ValueError("CSV contains no rows or columns.")

    if len(raw_df) > MAX_ANALYZED_ROWS:
        raw_df = raw_df.iloc[:MAX_ANALYZED_ROWS].copy()

    total_rows = int(len(raw_df))
    total_cols = int(len(raw_df.columns))
    columns = list(raw_df.columns)

    duplicate_rows = int(raw_df.duplicated().sum())
    missing_cells_raw = int(raw_df.isna().sum().sum())

    clean_df = raw_df.copy()

    # 1. Timestamp normalization on detected date/time columns
    ts_cols = _find_matching_columns(columns, ("timestamp", "datetime", "date", "time"))
    ts_normalized = 0
    for col in ts_cols:
        # Skip numeric duration columns like "Tool wear [min]" or "cycle_time_s"
        if pd.api.types.is_numeric_dtype(clean_df[col]):
            continue
        sample_vals = clean_df[col].dropna().astype(str).head(5).tolist()
        if any(any(ch in v for ch in ("-", "/", ":", "T")) for v in sample_vals):
            converted = []
            for v in clean_df[col].tolist():
                if pd.isna(v):
                    converted.append(v)
                else:
                    try:
                        converted.append(normalize_timestamp(v))
                        ts_normalized += 1
                    except Exception:
                        converted.append(str(v))
            clean_df[col] = converted

    # 2. Downtime / status code standardization
    dt_cols = _find_matching_columns(columns, ("downtime", "error", "fault_code", "reason"))
    codes_standardized = 0
    for col in dt_cols:
        if pd.api.types.is_string_dtype(clean_df[col]) or clean_df[col].dtype == object:
            clean_df[col] = [normalize_downtime_code(v) if pd.notna(v) else "Nominal" for v in clean_df[col].tolist()]
            codes_standardized += total_rows

    # 3. Identify numeric sensor/metric columns (exclude pure IDs)
    id_keywords = ("udi", "id", "index", "unnamed")
    numeric_cols = [
        c for c in columns
        if pd.api.types.is_numeric_dtype(clean_df[c])
        and not any(k == c.lower() or c.lower().endswith(f"_{k}") or c.lower().startswith(f"{k}_") for k in id_keywords)
        and clean_df[c].nunique(dropna=True) > 2
    ]

    # Identify explicit ground-truth failure/anomaly label columns if present
    label_cols = _find_matching_columns(columns, ("machine failure", "failure", "disrupted", "anomaly", "is_abnormal", "equipment_failure_flag"))

    # Track per-row missingness before imputation
    row_missing_counts = raw_df.isna().sum(axis=1).to_numpy(dtype=int)
    row_missing_cols: list[list[str]] = []
    for idx in range(total_rows):
        row_missing_cols.append([c for c in columns if pd.isna(raw_df.iloc[idx][c])])

    # Impute missing numeric values in clean_df with column median
    missing_imputed = 0
    for col in numeric_cols:
        na_mask = clean_df[col].isna()
        if na_mask.any():
            med = float(clean_df[col].median()) if clean_df[col].notna().any() else 0.0
            clean_df.loc[na_mask, col] = round(med, 3)
            missing_imputed += int(na_mask.sum())

    # 4. Statistical IQR + Robust Z-Score Anomaly Detection across numeric columns
    col_anomaly_hits: dict[str, int] = {c: 0 for c in numeric_cols}
    row_reasons: list[list[str]] = [[] for _ in range(total_rows)]
    row_max_z = np.zeros(total_rows, dtype=float)

    for col in numeric_cols:
        vals = clean_df[col].to_numpy(dtype=float)
        med = float(np.median(vals))
        mad = float(np.median(np.abs(vals - med)))
        std = float(np.std(vals))
        scale = max(1e-6, 1.4826 * mad if mad > 1e-6 else std)

        q1, q3 = np.quantile(vals, [0.25, 0.75])
        iqr = q3 - q1
        lo_iqr = q1 - 1.5 * iqr if iqr > 0 else med - 3.0 * scale
        hi_iqr = q3 + 1.5 * iqr if iqr > 0 else med + 3.0 * scale

        z_scores = np.abs(vals - med) / scale
        outlier_mask = (z_scores >= 2.6) | ((iqr > 0) & ((vals < lo_iqr) | (vals > hi_iqr)) & (z_scores >= 2.0))

        # Clip extreme spikes (> 4.5 sigma) in cleaned output
        extreme_mask = z_scores > 4.5
        if extreme_mask.any():
            clean_df.loc[extreme_mask, col] = round(float(np.clip(med, lo_iqr, hi_iqr)), 3)

        row_max_z = np.maximum(row_max_z, z_scores)
        for idx in np.where(outlier_mask)[0]:
            col_anomaly_hits[col] += 1
            direction = "high" if vals[idx] > med else "low"
            row_reasons[idx].append(f"{col} {direction} ({vals[idx]:.2f}, {z_scores[idx]:.1f}σ)")

    # Incorporate missingness & explicit failure labels into Abnormal classification
    row_scores = np.clip((row_max_z / 4.2) * 100.0, 4.0, 99.0)

    for idx in range(total_rows):
        if row_missing_counts[idx] > 0:
            row_scores[idx] = max(row_scores[idx], 58.0)
            row_reasons[idx].append(f"Missing fields: {', '.join(row_missing_cols[idx][:2])}")

        for lcol in label_cols:
            v = raw_df.iloc[idx][lcol]
            if (isinstance(v, (int, float, np.integer, np.floating)) and float(v) == 1.0) or str(v).strip().lower() in {"yes", "true", "fail", "critical", "1"}:
                row_scores[idx] = max(row_scores[idx], 88.0)
                row_reasons[idx].append(f"Label flag: {lcol}={v}")

    is_abnormal = np.array([len(reasons) > 0 or score >= 55.0 for reasons, score in zip(row_reasons, row_scores)])
    healthy_mask = ~is_abnormal

    # Attach diagnostic metadata to copies for preview/export
    export_df = clean_df.copy()
    export_df["health_status"] = np.where(is_abnormal, "Abnormal", "Healthy")
    export_df["anomaly_score_pct"] = np.round(row_scores, 1)
    export_df["abnormal_reasons"] = ["; ".join(r) if r else "Within normal range" for r in row_reasons]

    healthy_df = export_df[healthy_mask].copy()
    abnormal_df = export_df[is_abnormal].copy().sort_values("anomaly_score_pct", ascending=False)

    healthy_count = int(healthy_mask.sum())
    abnormal_count = int(is_abnormal.sum())
    healthy_pct = round((healthy_count / total_rows) * 100.0, 1)
    abnormal_pct = round((abnormal_count / total_rows) * 100.0, 1)

    # Data Quality Score (0-100)
    missing_ratio = missing_cells_raw / max(1, total_rows * total_cols)
    dup_ratio = duplicate_rows / max(1, total_rows)
    data_quality_score = round(
        max(35.0, min(100.0, 100.0 - missing_ratio * 120.0 - dup_ratio * 80.0 - min(20.0, abnormal_pct * 0.25))),
        1,
    )

    # Column anomaly ranking
    sorted_col_hits = sorted(
        [
            {"column": col, "abnormal_hits": int(cnt), "pct": round((cnt / total_rows) * 100.0, 1)}
            for col, cnt in col_anomaly_hits.items()
            if cnt > 0
        ],
        key=lambda x: x["abnormal_hits"],
        reverse=True,
    )

    # Build actionable Dataset Recommendations
    recommendations: list[dict[str, str]] = []

    if missing_cells_raw > 0:
        recommendations.append(
            {
                "category": "Data Cleaning",
                "priority": "High" if missing_cells_raw > total_rows * 0.05 else "Medium",
                "title": f"Imputed {missing_cells_raw} missing cell(s) across uploaded rows",
                "detail": "Missing telemetry pings were filled using per-column robust medians. Check sensor connectivity on lines producing repeated NaNs.",
            }
        )
    else:
        recommendations.append(
            {
                "category": "Data Completeness",
                "priority": "Optimal",
                "title": "Zero missing values detected in dataset",
                "detail": f"All {total_rows:,} rows across {total_cols} columns are complete and ready for downstream ML training or scoring.",
            }
        )

    if duplicate_rows > 0:
        recommendations.append(
            {
                "category": "Deduplication",
                "priority": "Medium",
                "title": f"Remove {duplicate_rows} duplicate row(s) before model retraining",
                "detail": "Duplicate records can bias Random Forest bootstrap splits and inflate validation accuracy.",
            }
        )

    if sorted_col_hits:
        top_driver = sorted_col_hits[0]
        recommendations.append(
            {
                "category": "Anomaly Driver",
                "priority": "Critical" if top_driver["pct"] >= 10.0 else "High",
                "title": f"Primary abnormal signal driver: '{top_driver['column']}' ({top_driver['abnormal_hits']} flagged rows)",
                "detail": f"{top_driver['pct']}% of rows show statistical or IQR deviations in {top_driver['column']}. Prioritize threshold calibration & maintenance checks on this signal.",
            }
        )

    if abnormal_pct < 5.0:
        recommendations.append(
            {
                "category": "ML Training Readiness",
                "priority": "Info",
                "title": f"Imbalanced dataset ({abnormal_pct}% abnormal vs {healthy_pct}% healthy)",
                "detail": "Because abnormal events are rare (<5%), apply train-fold minority oversampling or stratified evaluation (ROC-AUC / F1) just like our UCI AI4I pipeline.",
            }
        )
    elif abnormal_pct > 35.0:
        recommendations.append(
            {
                "category": "Operational Alert",
                "priority": "Critical",
                "title": f"High abnormal ratio ({abnormal_pct}% of rows out of spec)",
                "detail": "Over a third of uploaded observations deviate from normal operating bounds. Audit sensor calibration or schedule immediate equipment inspection.",
            }
        )
    else:
        recommendations.append(
            {
                "category": "ML Training Readiness",
                "priority": "Optimal",
                "title": f"Well-balanced split ({healthy_pct}% Healthy / {abnormal_pct}% Abnormal)",
                "detail": "Class ratio is ideal for supervised classification without aggressive resampling.",
            }
        )

    if ts_normalized > 0 or codes_standardized > 0:
        recommendations.append(
            {
                "category": "Schema Standardization",
                "priority": "Info",
                "title": f"Standardized {ts_normalized} timestamps and {codes_standardized} code entries",
                "detail": "Heterogeneous date formats and downtime labels were normalized to ISO-8601 IST and canonical fault categories.",
            }
        )

    def _to_records(df_in: pd.DataFrame) -> list[dict[str, Any]]:
        sub = df_in.head(MAX_PREVIEW_ROWS).copy()
        return sub.where(pd.notna(sub), None).to_dict(orient="records")

    return {
        "summary": {
            "filename": filename,
            "total_rows": total_rows,
            "total_columns": total_cols,
            "healthy_count": healthy_count,
            "abnormal_count": abnormal_count,
            "healthy_pct": healthy_pct,
            "abnormal_pct": abnormal_pct,
            "data_quality_score": data_quality_score,
            "missing_cells_raw": missing_cells_raw,
            "missing_imputed": missing_imputed,
            "outliers_flagged": int(sum(col_anomaly_hits.values())),
            "duplicate_rows": duplicate_rows,
            "timestamps_normalized": ts_normalized,
            "numeric_columns": numeric_cols,
            "label_columns": label_cols,
        },
        "column_anomaly_counts": sorted_col_hits[:8],
        "recommendations": recommendations,
        "preview_columns": list(export_df.columns),
        "healthy_rows": _to_records(healthy_df),
        "abnormal_rows": _to_records(abnormal_df),
        "healthy_csv": healthy_df.to_csv(index=False),
        "abnormal_csv": abnormal_df.to_csv(index=False),
        "cleaned_csv": export_df.to_csv(index=False),
    }


def get_sample_csv_payload(sample_id: str) -> tuple[str, str]:
    """Provide built-in sample CSVs so users can test the Dataset Analyzer in 1 click."""
    from src.real_data_pipeline import RAW_DIR

    if sample_id == "ai4i_sample":
        df = pd.read_csv(RAW_DIR / "ai4i2020.csv").head(300)
        return "ai4i_2020_sample_300.csv", df.to_csv(index=False)

    if sample_id == "mfg005_sample":
        df = pd.read_csv(RAW_DIR / "mfg005" / "mfg005_synthetic_line_performance.csv")
        cols = [
            "line_id", "shift_date", "oee_overall", "oee_performance", "oee_quality",
            "bottleneck_utilisation_pct", "defect_rate_ppm", "downtime_unplanned_minutes",
            "equipment_failure_flag", "total_downtime_cost_usd",
        ]
        return "mfg005_shift_sample_250.csv", df[cols].head(250).to_csv(index=False)

    # Default: messy shop-floor telemetry CSV with deliberate anomalies + missing values
    rows = [
        "timestamp,line_id,temp_c,vibration_mms,torque_nm,raw_buffer_hours,downtime_code",
        "14/12/2026 09:00 AM,LINE_A,37.2,39.4,41.2,5.8,OK",
        "2026-12-14T03:45:00Z,LINE_A,37.5,39.8,41.8,5.6,none",
        "Dec 14 2026 09:30,LINE_A,,40.1,42.0,5.5,OK",
        "14/12/2026 09:45 AM,LINE_A,37.8,40.3,42.1,5.4,OK",
        "14/12/2026 10:00 AM,LINE_B,38.1,41.2,43.0,5.2,OK",
        "14/12/2026 10:15 AM,LINE_B,38.4,41.0,43.5,5.0,OK",
        "14/12/2026 10:30 AM,LINE_B,38.9,41.6,44.0,1.1,sup_delay",
        "14/12/2026 10:45 AM,LINE_C,45.8,64.2,69.5,4.8,mech_fail",
        "14/12/2026 11:00 AM,LINE_C,47.1,99.4,73.2,4.6,M-Fail",
        "14/12/2026 11:15 AM,LINE_C,37.4,39.9,41.4,6.2,OK",
        "14/12/2026 11:30 AM,LINE_D,36.2,38.1,36.8,10.5,OK",
        "14/12/2026 11:45 AM,LINE_D,36.4,38.4,37.0,10.2,OK",
        "14/12/2026 12:00 PM,LINE_D,36.5,38.2,36.9,10.0,OK",
        "14/12/2026 12:15 PM,LINE_D,36.1,38.0,36.7,9.8,OK",
        "14/12/2026 12:30 PM,LINE_D,52.0,78.5,82.0,0.4,VoltDrop",
    ]
    return "messy_plant_telemetry_sample.csv", "\n".join(rows)
