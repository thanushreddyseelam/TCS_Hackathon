"""End-to-end reproducible data, integration, synthetic generation, and ML training pipeline."""

from __future__ import annotations

from src.data.download import run_download
from src.data.generate_synthetic import generate_all_synthetic
from src.data.inspect import run_inspection
from src.data.integrate import run_integration
from src.data.preprocess import run_preprocessing
from src.data.validate import validate_all
from src.models.train_all import run_all_training


def main() -> None:
    run_download()
    run_inspection()
    run_preprocessing()
    generate_all_synthetic()
    run_integration()
    val = validate_all()
    if not val["all_passed"]:
        raise RuntimeError(f"Validation failed: {val}")
    run_all_training()


if __name__ == "__main__":
    main()
