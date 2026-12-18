# QueueSense — OPD Flow Lab

QueueSense is a local-first hackathon prototype for exploring OPD intake workflows, an urgency-sorted demonstration queue, review overrides, and operational analytics. The interface is designed to make the workflow easy to understand during a synthetic-data demonstration.

> [!CAUTION]
> **Not for clinical use.** QueueSense is not a medical device, is not clinically validated, and must never be used to assess, prioritize, delay, or make care decisions for real people. Use synthetic scenarios only. Automated output can be wrong or miss important information. A qualified clinician must independently assess every person; urgent care must never wait for data entry.

## What is included

- Responsive dark interface with queue overview, intake, result summary, and workload analytics.
- SQLite persistence for demonstration scenarios.
- Queue status updates and documented demonstration overrides.
- Deterministic input cleaning and a transparent rule-screening layer.
- Optional scikit-learn inference when a compatible trained model bundle is available.
- Explicit abstention when the available scenario information is insufficient.
- Local-only Waitress server binding to 127.0.0.1.
- GitHub Actions compilation and automated tests.

## Current model availability

The repository does **not** currently contain the source training dataset or the trained model artifact. Therefore, a fresh checkout starts in **rules-fallback mode** and the health endpoint reports `model_loaded: false`. This is intentional and is surfaced in the system response; do not interpret the fallback output as a validated triage recommendation.

If you have the original **synthetic hackathon dataset**, place these files in a local `data/` directory:

- `intake_train.csv`
- `train_labels.csv`

Then run `python train_model.py` to create `models/queuesense_models.joblib`. Keep all source data synthetic and non-identifiable. The trained artifact is local and is not required for the UI and workflow tests.

## Windows setup

Use a stable Python 3.11 environment.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m compileall -q queuesense tests *.py
python -m pytest -q
python run.py
```

Open **http://127.0.0.1:8000**.

## macOS / Linux setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
python -m compileall -q queuesense tests
python -m pytest -q
python run.py
```

## Configuration

Copy `.env.example` to `.env`. Set a unique random `FLASK_SECRET_KEY` for local sessions. The default database is `instance/queuesense.db`. The server binds to loopback only and should not be exposed to a public network.

## Project layout

```text
queuesense/
  app.py                 Flask routes and workflow
  db.py                  SQLite persistence
  ml.py                  Optional model training and inference
  rules.py               Input cleaning and rule screening
  templates/             Responsive application views
  static/style.css       Visual system and responsive styles
tests/                   Automated tests
run.py                   Local-only application entry point
train_model.py           Optional local model training
```

## Validation and limitations

The automated tests cover route rendering, synthetic intake persistence, queue status updates, demonstration overrides, and the health endpoint's non-clinical boundary. They do not establish clinical safety, diagnostic accuracy, fairness, or suitability for deployment.

The rule screen is incomplete by design and can miss symptoms or produce false alerts. Model confidence is not a calibrated clinical probability. Any future real-world use would require independent clinical governance, prospective validation, privacy and legal review, security controls, monitoring, and an approved care workflow. This project is not a substitute for those requirements.
