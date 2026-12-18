import pytest

from queuesense.app import app
from queuesense.db import connect


@pytest.fixture()
def client(tmp_path, monkeypatch):
    database = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(database))
    from queuesense import app as app_module
    app_module._bundle = None
    app.config.update(TESTING=True, SECRET_KEY="test-only")
    from queuesense.db import init_db
    init_db()
    with app.test_client() as test_client:
        yield test_client


def test_health_endpoint_is_explicitly_nonclinical(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["clinical_use"] is False
    assert payload["synthetic_demo_only"] is True


def test_dashboard_and_intake_load(client):
    assert client.get("/").status_code == 200
    assert client.get("/intake").status_code == 200
    assert client.get("/analytics").status_code == 200


def test_intake_persists_synthetic_scenario(client):
    response = client.post("/intake", data={
        "name": "Scenario A", "age_years": "32", "sex": "F",
        "pregnant": "unknown", "arrival_mode": "walk-in",
        "chief_complaint": "mild headache for one day",
        "bp_systolic": "118", "bp_diastolic": "76", "pulse_bpm": "78",
        "temp_c": "36.8", "spo2_pct": "98",
    })
    assert response.status_code == 200
    assert b"Assessment summary" in response.data
    with connect() as conn:
        row = conn.execute("SELECT visit_id, name FROM patients").fetchone()
    assert row is not None
    assert row["visit_id"].startswith("QS-")


def test_status_update_and_override(client):
    client.post("/intake", data={"name":"Scenario B","age_years":"25","sex":"M",
        "chief_complaint":"routine checkup"})
    with connect() as conn:
        patient_id = conn.execute("SELECT id FROM patients").fetchone()["id"]
    response = client.post(f"/patient/{patient_id}/status", data={"status":"In consultation"})
    assert response.status_code == 302
    response = client.post(f"/patient/{patient_id}/override", data={
        "level":"3", "note":"Synthetic demonstration review"
    })
    assert response.status_code == 302
    with connect() as conn:
        row = conn.execute("SELECT status, level, override_note FROM patients WHERE id=?",
                           (patient_id,)).fetchone()
    assert row["status"] == "In consultation"
    assert row["level"] == 3
    assert row["override_note"] == "Synthetic demonstration review"


def test_invalid_status_is_rejected(client):
    response = client.post("/patient/1/status", data={"status":"anything"})
    assert response.status_code == 302
