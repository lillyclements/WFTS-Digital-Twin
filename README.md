# WFTS Digital Twin

Interactive analysis and thermodynamic modeling for the USC Liquid Propulsion Laboratory Water Flow Test Stand (WFTS).

## Current stage

PR 0 establishes a safe, tested repository scaffold. Raw WFTS data are intentionally excluded from Git and remain unchanged in `data/raw/`.

## Local setup (Windows PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -r requirements-dev.txt
pytest
```

## Local data

Place the three WFTS ZIP archives and internal P&ID in `data/raw/`. This directory is ignored except for `.gitkeep`.

## Default fluid

The initial default is deionized water at 22 °C. Temperature remains configurable, and later model stages will compute temperature-dependent properties.

## Repository workflow

Development occurs on feature branches and is merged through reviewed pull requests. Historical-data inventory work is developed on `feature/data-inventory`.

## Build the historical-data inventory

Place the WFTS archives in `data/raw/`, then run:

```powershell
python scripts/build_inventory.py
```

The script reads ZIP members directly without extracting them. It writes a detailed ignored inventory to `data/processed/` and a reviewable manifest to `docs/data_manifest.csv`.

