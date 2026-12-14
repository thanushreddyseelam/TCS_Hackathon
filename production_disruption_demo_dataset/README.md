# Mini dataset for Production Disruption Early Warning System

IMPORTANT: Every record in this package is synthetic and generated for demonstration.
These are schema-inspired sample files, NOT downloaded records from MFG-005, Microsoft PdM,
or UCI AI4I. Do not present them as real industrial measurements or official dataset records.

## Contents
- mfg005_sample/: production, downtime, quality, workforce and material indicators.
- microsoft_pdm_sample/: telemetry, machine metadata, errors, failures and maintenance events.
- ai4i_sample/: AI4I-style process measurements and synthetic failure labels.
- integration_demo/demo_asset_crosswalk.csv: explicitly synthetic identifier mapping for this demo only.
- integration_demo/unified_demo_dataset.csv: per-demo-asset aggregated output for testing.

## Suggested reviewer demonstration
1. Load and inspect the individual CSVs.
2. Show schema validation and preprocessing.
3. Explain the crosswalk is synthetic and used only to demonstrate a possible integration workflow.
4. Load the unified dataset into the dashboard.
5. Demonstrate DEMO-M03 and DEMO-M06 warning scenarios.
6. Show provenance flags and limitations.

## Limitations
This small package is for pipeline smoke tests, schema mapping, dashboard preview and demo scenarios.
It is NOT sufficient for reliable model training, production deployment or accuracy claims.
Use the full original public datasets for actual model training and evaluation.
