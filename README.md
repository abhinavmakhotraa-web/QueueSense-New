# QueueSense — OPD Triage & Priority Queue

QueueSense is a local-first, clinician-in-the-loop hackathon application for OPD intake, an urgency-sorted queue, clinician overrides, and operational analytics. It combines a scikit-learn baseline with deterministic safety checks and an abstention path.

> **Safety boundary:** This is a hackathon decision-support prototype trained on the supplied synthetic dataset, not a medical device and not clinically validated. Never enter real patient data or use its output to make care decisions. A qualified clinician must assess every person; urgent care must never be delayed for data entry.

## Features
- Browser-based intake, triage summary, priority queue, status workflow and analytics.
- Offline scikit-learn triage and department models with TF-IDF complaint text.
- Deterministic input validation and red-flag screening layer.
- Abstains when intake information is insufficient.
- SQLite persistence and a health endpoint.

## Setup — Windows PowerShell
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python train_model.py
python run.py
```
Open http://127.0.0.1:8000.

## Setup — macOS/Linux
```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python train_model.py
python run.py
```

Model training reads `data/intake_train.csv` and `data/train_labels.csv` and writes `models/queuesense_models.joblib`. Use a supported stable Python version (3.11 recommended). The bundled dataset is synthetic and must not be replaced with identifiable patient data.

## Validation
```bash
python -m compileall -q queuesense tests *.py
pytest -q
```
GitHub Actions runs compilation and tests on pushes and pull requests.

## Limitations and deployment
Keyword screening can miss symptoms and produce false alerts. Model confidence is not a calibrated clinical probability. Synthetic-data metrics do not establish clinical safety. Before any real-world deployment, the system would require clinical governance, prospective validation, calibrated thresholds, authentication and role controls, encryption, privacy/legal review, monitoring, disaster recovery, and an approved clinical workflow. Do not expose this development prototype to the public internet.
