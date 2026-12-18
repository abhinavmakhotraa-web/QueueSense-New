"""QueueSense: local synthetic-data workflow prototype.

This application is for hackathon demonstration with synthetic scenarios only.
It is not clinically validated and must never guide real patient care.
"""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

import joblib
from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for

from .db import connect, init_db
from .ml import predict_models
from .rules import assess

BASE = Path(__file__).resolve().parent.parent
load_dotenv(BASE / ".env")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or os.urandom(32),
    MAX_CONTENT_LENGTH=64 * 1024,
)
os.environ.setdefault("DATABASE_PATH", str(BASE / "instance" / "queuesense.db"))
init_db()

MODEL_DIR = Path(os.getenv("MODEL_DIR", str(BASE / "models")))
if not MODEL_DIR.is_absolute():
    MODEL_DIR = BASE / MODEL_DIR
MODEL_PATH = MODEL_DIR / "queuesense_models.joblib"
_bundle = None


def get_bundle():
    global _bundle
    if _bundle is None and MODEL_PATH.is_file():
        _bundle = joblib.load(MODEL_PATH)
    return _bundle


def predict(record):
    """Return an advisory result for a synthetic demonstration scenario."""
    safety = assess(record)
    bundle = get_bundle()
    model_level, model_department, confidence, model_flags = 4, "General Medicine", 0.0, []
    if bundle:
        try:
            model_level, model_department, confidence, model_flags = predict_models(record, bundle)
        except (ValueError, KeyError, TypeError):
            bundle = None

    if safety["abstain"]:
        return {
            "level": None,
            "department": "Nurse assessment required",
            "flags": safety["flags"],
            "confidence": confidence,
            "abstain": True,
            "reasons": ["Insufficient intake information"],
            "vitals": safety["vitals"],
            "model_level": model_level,
            "model_department": model_department,
        }

    level = safety["level"] if safety["level"] is not None else model_level
    department = "Emergency/Casualty" if level <= 2 else (
        model_department if bundle else "General Medicine"
    )
    return {
        "level": int(level),
        "department": department,
        "flags": sorted(set(safety["flags"] + model_flags)),
        "confidence": confidence,
        "abstain": False,
        "reasons": safety["reasons"] or ["Model suggestion; clinician confirmation required"],
        "vitals": safety["vitals"],
        "model_level": model_level,
        "model_department": model_department,
    }


@app.get("/")
def dashboard():
    with connect() as conn:
        patients = conn.execute(
            """SELECT * FROM patients
               WHERE status != 'Discharged'
               ORDER BY CASE WHEN level IS NULL THEN 6 ELSE level END, created_at, id"""
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
        count_rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM patients GROUP BY status"
        ).fetchall()
    counts = {row["status"]: row["n"] for row in count_rows}
    return render_template("dashboard.html", patients=patients, total=total, counts=counts, model_ready=get_bundle() is not None)


@app.route("/intake", methods=["GET", "POST"])
def intake():
    if request.method == "GET":
        return render_template("intake.html")

    fields = [
        "name", "age_years", "age_months", "sex", "pregnant", "arrival_mode",
        "bp_systolic", "bp_diastolic", "pulse_bpm", "temp_c", "spo2_pct",
        "chief_complaint", "known_conditions", "current_medications",
    ]
    record = {key: request.form.get(key, "").strip() for key in fields}
    try:
        age = float(record["age_years"] or 0)
        if not 0 <= age <= 120:
            raise ValueError
        for key in ("age_months", "bp_systolic", "bp_diastolic", "pulse_bpm", "temp_c", "spo2_pct"):
            if record[key]:
                float(record[key])
    except ValueError:
        flash("Please enter a valid age and numeric values for the available fields.")
        return redirect(url_for("intake"))

    record["age_years"] = age
    result = predict(record)
    visit_id = "QS-" + uuid.uuid4().hex[:8].upper()
    with connect() as conn:
        cursor = conn.execute(
            """INSERT INTO patients
               (visit_id, name, age, sex, complaint, level, department, flags,
                confidence, model_level, model_department, reasons)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                visit_id, record["name"] or "Synthetic scenario", int(age),
                record["sex"], record["chief_complaint"], result["level"],
                result["department"], ";".join(result["flags"]), result["confidence"],
                result["model_level"], result["model_department"],
                json.dumps(result["reasons"]),
            ),
        )
        patient_id = cursor.lastrowid

    return render_template("result.html", p=result, visit_id=visit_id, patient_id=patient_id)


@app.post("/patient/<int:patient_id>/status")
def update_status(patient_id: int):
    status = request.form.get("status", "")
    allowed = {"Waiting", "In consultation", "Discharged"}
    if status not in allowed:
        flash("That queue status is not supported.")
        return redirect(url_for("dashboard"))
    with connect() as conn:
        conn.execute("UPDATE patients SET status = ? WHERE id = ?", (status, patient_id))
    flash("Queue status updated.")
    return redirect(url_for("dashboard"))


@app.post("/patient/<int:patient_id>/override")
def clinician_override(patient_id: int):
    try:
        level = int(request.form.get("level", ""))
    except ValueError:
        flash("Choose a valid demonstration level.")
        return redirect(url_for("dashboard"))
    note = request.form.get("note", "").strip()
    if level not in range(1, 6) or not note:
        flash("A valid level and an explanation are required.")
        return redirect(url_for("dashboard"))
    with connect() as conn:
        conn.execute(
            "UPDATE patients SET level = ?, override_note = ? WHERE id = ?",
            (level, note[:500], patient_id),
        )
    flash("Demonstration override saved.")
    return redirect(url_for("dashboard"))


@app.get("/analytics")
def analytics():
    with connect() as conn:
        stats = conn.execute(
            """SELECT COALESCE(level, 0) AS level, COUNT(*) AS count
               FROM patients GROUP BY level ORDER BY level"""
        ).fetchall()
        departments = conn.execute(
            """SELECT department, COUNT(*) AS count FROM patients
               GROUP BY department ORDER BY count DESC, department"""
        ).fetchall()
    return render_template("analytics.html", stats=stats, departments=departments)


@app.get("/api/health")
def health():
    loaded = get_bundle() is not None
    return jsonify(
        status="ok" if loaded else "degraded",
        model_loaded=loaded,
        clinical_use=False,
        synthetic_demo_only=True,
        mode="ml_plus_rules" if loaded else "rules_fallback",
    ), 200


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
    return response
