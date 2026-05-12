import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.datasets import make_classification


def get_dummy_model():
    X, y = make_classification(n_samples=200, n_features=24, random_state=42)
    model = LogisticRegression(max_iter=200)
    model.fit(X, y)
    return model, X


def test_model_predict_shape():
    model, X = get_dummy_model()
    preds = model.predict(X)
    assert preds.shape == (200,)


def test_model_predict_proba_range():
    model, X = get_dummy_model()
    proba = model.predict_proba(X)[:, 1]
    assert np.all(proba >= 0.0)
    assert np.all(proba <= 1.0)


def test_model_binary_output():
    model, X = get_dummy_model()
    preds = model.predict(X)
    assert set(np.unique(preds)).issubset({0, 1})


def test_prediction_on_single_row():
    model, X = get_dummy_model()
    row = pd.DataFrame([X[0]], columns=[f"f{i}" for i in range(24)])
    prob = model.predict_proba(row.values)[0][1]
    assert isinstance(float(prob), float)


