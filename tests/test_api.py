import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


EXAMPLE_FEATURES = {
    "tenure": 2,
    "MonthlyCharges": 85.0,
    "TotalCharges": 170.0,
    "SeniorCitizen": 0,
    "Partner": 0,
    "Dependents": 0,
    "PhoneService": 1,
    "PaperlessBilling": 1,
    "OnlineSecurity": 0,
    "OnlineBackup": 0,
    "DeviceProtection": 0,
    "TechSupport": 0,
    "StreamingTV": 1,
    "StreamingMovies": 1,
    "gender_Male": 1,
    "MultipleLines_No_phone_service": 0,
    "MultipleLines_Yes": 1,
    "InternetService_Fiber_optic": 1,
    "InternetService_No": 0,
    "Contract_One_year": 0,
    "Contract_Two_year": 0,
    "PaymentMethod_Credit_card": 0,
    "PaymentMethod_Electronic_check": 1,
    "PaymentMethod_Mailed_check": 0
}

@pytest.fixture
def mock_model_info():
    mock = MagicMock()
    mock.model_name    = "XGBoost"
    mock.model_version = "test-run"
    mock.run_id        = "abc123"
    mock.model.predict_proba.return_value = np.array([[0.25, 0.75]])
    mock.model.predict.return_value       = np.array([1])
    return mock


@pytest.fixture
def client(mock_model_info):
    with patch("serving.model_loader.load_champion_model", return_value=mock_model_info):
        from serving.app import app
        import serving.app as app_module
        app_module.model_info = mock_model_info
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["model_name"] == "XGBoost"


def test_predict_returns_valid_response(client):
    r = client.post("/predict", json=EXAMPLE_FEATURES)
    assert r.status_code == 200
    data = r.json()
    assert "churn_prediction"  in data
    assert "churn_probability" in data
    assert data["churn_prediction"] in [0, 1]
    assert 0.0 <= data["churn_probability"] <= 1.0


def test_predict_high_risk_client(client):
    r = client.post("/predict", json={**EXAMPLE_FEATURES, "tenure": 1})
    assert r.status_code == 200

    data = r.json()
    assert "churn_prediction" in data
    assert "churn_probability" in data
    assert data["churn_prediction"] in [0, 1]
    assert 0.0 <= data["churn_probability"] <= 1.0


def test_predict_missing_required_field(client):
    bad = {k: v for k, v in EXAMPLE_FEATURES.items() if k != "tenure"}
    r = client.post("/predict", json=bad)
    assert r.status_code == 422


def test_metrics_endpoint(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert b"churn_predictions_total" in r.content


