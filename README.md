# PharmaTrace

Medication Waste Analyzer demo built with Flask, SQLite, and Chart.js.

## Features
- Overview dashboard with Actual Waste and Potential Waste indicators
- Waste Identification
- Expiry Risk Prediction (batch-level)
- Data Management for medicines, batches, stock transactions, and waste records
- Reports & Analytics with CSV export
- FEFO dispensing, PBF restock, and audit log
- Seeded demonstration dataset (not real hospital data)

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

The SQLite database is created automatically in `instance/pharmatrace.db`.
