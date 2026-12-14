"""Automated data acquisition pipeline for MFG-005, Microsoft PdM, and UCI AI4I 2020."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import requests
from huggingface_hub import HfApi, hf_hub_download

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "data" / "reports"

MFG005_REPO_ID = "xpertsystems/mfg005-sample"
MICROSOFT_GITHUB_API = (
    "https://api.github.com/repos/ashishpatel26/"
    "Predictive_Maintenance_using_Machine-Learning_Microsoft_Casestudy/contents/data?ref=master"
)
MICROSOFT_REPO_ZIP = (
    "https://github.com/ashishpatel26/"
    "Predictive_Maintenance_using_Machine-Learning_Microsoft_Casestudy/archive/refs/heads/master.zip"
)
AI4I_ZIP_URL = "https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip"
AI4I_DIRECT_CSV_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/00601/ai4i2020.csv"


@dataclass
class DownloadedFileRecord:
    dataset: str
    filename: str
    local_path: str
    source_url: str
    size_bytes: int
    sha256: str
    status: str
    error: str | None = None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def download_with_retry(
    url: str,
    dest_path: Path,
    max_retries: int = 3,
    timeout: int = 60,
    headers: dict[str, str] | None = None,
) -> Path:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            logger.info("Downloading %s -> %s (attempt %d/%d)", url, dest_path.name, attempt, max_retries)
            with requests.get(url, stream=True, timeout=timeout, headers=headers or {}) as resp:
                resp.raise_for_status()
                with dest_path.open("wb") as f:
                    for chunk in resp.iter_content(chunk_size=65536):
                        if chunk:
                            f.write(chunk)
            if dest_path.stat().st_size == 0:
                raise ValueError(f"Downloaded file is empty: {dest_path}")
            return dest_path
        except Exception as exc:
            last_exc = exc
            logger.warning("Download attempt %d failed for %s: %s", attempt, url, exc)
            if attempt < max_retries:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Failed to download {url} after {max_retries} attempts: {last_exc}")


def extract_zip(zip_path: Path, target_dir: Path) -> list[Path]:
    extracted: list[Path] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            member_path = Path(member.filename)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError(f"Unsafe zip member path detected: {member.filename}")
            out_path = target_dir / member_path.name
            with zf.open(member, "r") as src, out_path.open("wb") as dst:
                dst.write(src.read())
            extracted.append(out_path)
            logger.info("Extracted %s (%d bytes)", out_path.name, out_path.stat().st_size)
    return extracted


def download_mfg005() -> list[DownloadedFileRecord]:
    target_dir = RAW_DIR / "mfg005"
    target_dir.mkdir(parents=True, exist_ok=True)
    records: list[DownloadedFileRecord] = []
    api = HfApi()
    try:
        repo_files = api.list_repo_files(repo_id=MFG005_REPO_ID, repo_type="dataset")
        logger.info("Found %d files in HuggingFace dataset %s: %s", len(repo_files), MFG005_REPO_ID, repo_files)
    except Exception as exc:
        logger.error("Failed to list HuggingFace repo %s: %s", MFG005_REPO_ID, exc)
        return [
            DownloadedFileRecord(
                dataset="mfg005",
                filename="<repo_listing>",
                local_path="",
                source_url=f"https://huggingface.co/datasets/{MFG005_REPO_ID}",
                size_bytes=0,
                sha256="",
                status="FAILED",
                error=str(exc),
            )
        ]

    for repo_file in repo_files:
        if repo_file.startswith(".") and repo_file != ".gitattributes":
            continue
        source_url = f"https://huggingface.co/datasets/{MFG005_REPO_ID}/resolve/main/{repo_file}"
        try:
            cached = hf_hub_download(
                repo_id=MFG005_REPO_ID,
                repo_type="dataset",
                filename=repo_file,
                local_dir=str(target_dir),
            )
            local_path = Path(cached)
            if local_path.suffix.lower() == ".zip":
                extracted = extract_zip(local_path, target_dir)
                for ex in extracted:
                    records.append(
                        DownloadedFileRecord(
                            dataset="mfg005",
                            filename=ex.name,
                            local_path=str(ex),
                            source_url=source_url,
                            size_bytes=ex.stat().st_size,
                            sha256=sha256_file(ex),
                            status="DOWNLOADED_EXTRACTED",
                        )
                    )
            records.append(
                DownloadedFileRecord(
                    dataset="mfg005",
                    filename=repo_file,
                    local_path=str(local_path),
                    source_url=source_url,
                    size_bytes=local_path.stat().st_size,
                    sha256=sha256_file(local_path),
                    status="DOWNLOADED",
                )
            )
        except Exception as exc:
            logger.error("Failed to download %s from %s: %s", repo_file, MFG005_REPO_ID, exc)
            records.append(
                DownloadedFileRecord(
                    dataset="mfg005",
                    filename=repo_file,
                    local_path="",
                    source_url=source_url,
                    size_bytes=0,
                    sha256="",
                    status="FAILED",
                    error=str(exc),
                )
            )
    return records


def download_microsoft_pdm() -> list[DownloadedFileRecord]:
    target_dir = RAW_DIR / "microsoft_pdm"
    target_dir.mkdir(parents=True, exist_ok=True)
    records: list[DownloadedFileRecord] = []

    try:
        resp = requests.get(
            MICROSOFT_GITHUB_API,
            timeout=30,
            headers={"Accept": "application/vnd.github.v3+json"},
        )
        resp.raise_for_status()
        items = resp.json()
        if not isinstance(items, list):
            raise ValueError(f"Unexpected GitHub API response: {items}")

        for item in items:
            if item.get("type") != "file":
                continue
            name = item["name"]
            download_url = item.get("download_url")
            if not download_url:
                continue
            dest = target_dir / name
            try:
                download_with_retry(download_url, dest)
                if dest.suffix.lower() == ".zip":
                    extracted = extract_zip(dest, target_dir)
                    for ex in extracted:
                        records.append(
                            DownloadedFileRecord(
                                dataset="microsoft_pdm",
                                filename=ex.name,
                                local_path=str(ex),
                                source_url=download_url,
                                size_bytes=ex.stat().st_size,
                                sha256=sha256_file(ex),
                                status="DOWNLOADED_EXTRACTED",
                            )
                        )
                records.append(
                    DownloadedFileRecord(
                        dataset="microsoft_pdm",
                        filename=name,
                        local_path=str(dest),
                        source_url=download_url,
                        size_bytes=dest.stat().st_size,
                        sha256=sha256_file(dest),
                        status="DOWNLOADED",
                    )
                )
            except Exception as exc:
                records.append(
                    DownloadedFileRecord(
                        dataset="microsoft_pdm",
                        filename=name,
                        local_path="",
                        source_url=download_url,
                        size_bytes=0,
                        sha256="",
                        status="FAILED",
                        error=str(exc),
                    )
                )
        return records
    except Exception as exc:
        logger.warning("GitHub API listing failed (%s); falling back to repository ZIP archive.", exc)

    zip_dest = target_dir / "microsoft_pdm_repo.zip"
    try:
        download_with_retry(MICROSOFT_REPO_ZIP, zip_dest)
        records.append(
            DownloadedFileRecord(
                dataset="microsoft_pdm",
                filename=zip_dest.name,
                local_path=str(zip_dest),
                source_url=MICROSOFT_REPO_ZIP,
                size_bytes=zip_dest.stat().st_size,
                sha256=sha256_file(zip_dest),
                status="DOWNLOADED",
            )
        )
        with zipfile.ZipFile(zip_dest, "r") as zf:
            for member in zf.infolist():
                if member.is_dir():
                    continue
                if "/data/" in member.filename.replace("\\", "/"):
                    out_path = target_dir / Path(member.filename).name
                    with zf.open(member, "r") as src, out_path.open("wb") as dst:
                        dst.write(src.read())
                    records.append(
                        DownloadedFileRecord(
                            dataset="microsoft_pdm",
                            filename=out_path.name,
                            local_path=str(out_path),
                            source_url=MICROSOFT_REPO_ZIP,
                            size_bytes=out_path.stat().st_size,
                            sha256=sha256_file(out_path),
                            status="DOWNLOADED_EXTRACTED",
                        )
                    )
    except Exception as zip_exc:
        records.append(
            DownloadedFileRecord(
                dataset="microsoft_pdm",
                filename="microsoft_pdm_repo.zip",
                local_path="",
                source_url=MICROSOFT_REPO_ZIP,
                size_bytes=0,
                sha256="",
                status="FAILED",
                error=str(zip_exc),
            )
        )
    return records


def download_ai4i() -> list[DownloadedFileRecord]:
    target_dir = RAW_DIR / "ai4i"
    target_dir.mkdir(parents=True, exist_ok=True)
    records: list[DownloadedFileRecord] = []

    zip_path = target_dir / "ai4i_2020_predictive_maintenance_dataset.zip"
    try:
        download_with_retry(AI4I_ZIP_URL, zip_path)
        records.append(
            DownloadedFileRecord(
                dataset="ai4i",
                filename=zip_path.name,
                local_path=str(zip_path),
                source_url=AI4I_ZIP_URL,
                size_bytes=zip_path.stat().st_size,
                sha256=sha256_file(zip_path),
                status="DOWNLOADED",
            )
        )
        extracted = extract_zip(zip_path, target_dir)
        for ex in extracted:
            records.append(
                DownloadedFileRecord(
                    dataset="ai4i",
                    filename=ex.name,
                    local_path=str(ex),
                    source_url=AI4I_ZIP_URL,
                    size_bytes=ex.stat().st_size,
                    sha256=sha256_file(ex),
                    status="DOWNLOADED_EXTRACTED",
                )
            )
        return records
    except Exception as exc:
        logger.warning("Official UCI ZIP download failed (%s); trying direct UCI CSV URL.", exc)

    csv_path = target_dir / "ai4i2020.csv"
    try:
        download_with_retry(AI4I_DIRECT_CSV_URL, csv_path)
        records.append(
            DownloadedFileRecord(
                dataset="ai4i",
                filename=csv_path.name,
                local_path=str(csv_path),
                source_url=AI4I_DIRECT_CSV_URL,
                size_bytes=csv_path.stat().st_size,
                sha256=sha256_file(csv_path),
                status="DOWNLOADED",
            )
        )
    except Exception as csv_exc:
        records.append(
            DownloadedFileRecord(
                dataset="ai4i",
                filename="ai4i2020.csv",
                local_path="",
                source_url=AI4I_DIRECT_CSV_URL,
                size_bytes=0,
                sha256="",
                status="FAILED",
                error=str(csv_exc),
            )
        )
    return records


def detect_duplicate_files(records: list[DownloadedFileRecord]) -> list[dict[str, Any]]:
    by_hash: dict[str, list[DownloadedFileRecord]] = {}
    for rec in records:
        if rec.sha256 and rec.local_path and not rec.local_path.endswith(".zip"):
            by_hash.setdefault(rec.sha256, []).append(rec)
    duplicates: list[dict[str, Any]] = []
    for digest, items in by_hash.items():
        if len(items) > 1:
            duplicates.append(
                {
                    "sha256": digest,
                    "files": [i.local_path for i in items],
                    "datasets": [i.dataset for i in items],
                }
            )
    return duplicates


def run_download() -> dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    all_records: list[DownloadedFileRecord] = []
    all_records.extend(download_mfg005())
    all_records.extend(download_microsoft_pdm())
    all_records.extend(download_ai4i())

    duplicates = detect_duplicate_files(all_records)
    manifest = {
        "records": [asdict(r) for r in all_records],
        "duplicate_file_hashes": duplicates,
        "failed_count": sum(1 for r in all_records if r.status == "FAILED"),
    }
    manifest_path = REPORTS_DIR / "download_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    logger.info("Saved download manifest to %s (failures: %d)", manifest_path, manifest["failed_count"])
    return manifest


if __name__ == "__main__":
    result = run_download()
    print(json.dumps(result, indent=2))
