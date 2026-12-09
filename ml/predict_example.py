"""Contoh pemakaian model untuk Orang 3 (inference.py).

Menerima JSON sensor (Kontrak 4.4a) dan menghasilkan JSON prediksi (Kontrak 4.4b).
Fitur dihitung lewat common.sensor_to_features supaya sama persis dengan saat training.

Jalankan: python ml/predict_example.py
"""
import json
import sys
import time
from pathlib import Path

import joblib
import pandas as pd

ML_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ML_DIR))
from common import sensor_to_features  # noqa: E402

META = json.loads((ML_DIR / "model_meta.json").read_text(encoding="utf-8"))
MODEL = joblib.load(ML_DIR / META["model_file"])

# Kontrak 4.6: aksi relay diturunkan dari LABEL hasil model.
# None = tidak diubah (ESP32 mempertahankan kondisi sebelumnya).
ACTIONS = {
    "NYAMAN": {"fan": None, "lamp": None},
    "PANAS": {"fan": 1, "lamp": None},
    "LEMBAP": {"fan": 1, "lamp": None},
    "BOROS": {"fan": 0, "lamp": 0},
}


def predict(sensor_payload: dict) -> dict:
    features = sensor_to_features(sensor_payload)
    row = pd.DataFrame([features], columns=META["features"])
    proba = MODEL.predict_proba(row)[0]
    best = int(proba.argmax())
    label = MODEL.classes_[best]
    action = ACTIONS[label]
    return {
        "ts": int(time.time()),
        "label": label,
        "confidence": round(float(proba[best]), 3),
        "fan": action["fan"] if action["fan"] is not None else sensor_payload["fan_state"],
        "lamp": action["lamp"] if action["lamp"] is not None else sensor_payload["lamp_state"],
        "model": META["model_name"],
    }


if __name__ == "__main__":
    sample = {"ts": 1796818374, "temp": 31.5, "hum": 60, "light": 2500,
              "motion_count": 3, "door_ir": 0, "pot": 2048,
              "lamp_state": 1, "fan_state": 0}
    print(json.dumps(predict(sample)))
