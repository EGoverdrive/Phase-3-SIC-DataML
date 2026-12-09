"""Konstanta bersama sesuai PROJECT_CONTEXT.md (Kontrak 4.1 & 4.2).

Jangan ubah isi file ini tanpa persetujuan tim (lihat aturan perubahan kontrak).
"""
from datetime import datetime, timedelta, timezone

# Kontrak 4.1: urutan indeks label
LABELS = ["NYAMAN", "PANAS", "LEMBAP", "BOROS"]

# Kontrak 4.2: kolom CSV (urutan tetap)
CSV_COLUMNS = [
    "timestamp", "temp", "hum", "light", "motion_count", "door_ir",
    "pot", "lamp_state", "fan_state", "hour", "label",
]

# Kontrak 6 (Orang 2): fitur model, urutan tetap
FEATURES = [
    "temp", "hum", "light", "motion_count", "door_ir",
    "pot", "lamp_state", "fan_state", "hour",
]

# Key JSON dari ESP32 (Kontrak 4.4a)
SENSOR_KEYS = [
    "ts", "temp", "hum", "light", "motion_count", "door_ir",
    "pot", "lamp_state", "fan_state",
]

WIB = timezone(timedelta(hours=7))

# Rentang nilai wajar untuk cleaning
VALID_RANGES = {
    "temp": (0, 60),
    "hum": (0, 100),
    "light": (0, 4095),
    "pot": (0, 4095),
    "motion_count": (0, 1000),
    "door_ir": (0, 1),
    "lamp_state": (0, 1),
    "fan_state": (0, 1),
    "hour": (0, 23),
}

# Batas waktu antar baris (detik) untuk menganggap sesi pengambilan data baru
SESSION_GAP_SECONDS = 600


def hour_wib(epoch_seconds: int) -> int:
    """Jam lokal WIB (0-23) dari epoch UTC."""
    return datetime.fromtimestamp(int(epoch_seconds), tz=WIB).hour


def sensor_to_features(payload: dict) -> dict:
    """Ubah JSON sensor (Kontrak 4.4a) menjadi dict fitur model.

    Dipakai juga oleh Orang 3 di inference.py supaya fitur saat training
    dan saat live prediction dihitung dengan cara yang sama.
    """
    features = {key: payload[key] for key in FEATURES if key != "hour"}
    features["hour"] = hour_wib(payload["ts"])
    return features
