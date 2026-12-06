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

## Project structure
```
app.py
Procfile
requirements.txt
templates/   (semua file .html)
static/
  css/style.css
  js/app.js
```

## Run locally
Mac/Linux:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Windows:
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000 (hanya bisa dibuka di komputer yang menjalankan aplikasinya).

The SQLite database is created automatically in `instance/pharmatrace.db`.

## Deploy (Render, free)
- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`
