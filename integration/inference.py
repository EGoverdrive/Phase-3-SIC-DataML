# integration/inference.py — Orang 3 (Integrasi & Dashboard)
# Alur: subscribe /sensor -> prediksi model -> publish /predict -> append live_log.csv
# Jalankan dari root repo:  python integration/inference.py
import csv
import json
import os
import random
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))
from common import LABELS, SENSOR_KEYS, hour_wib  # noqa: E402  (konstanta kontrak)

try:  # opsional: baca .env kalau python-dotenv terpasang
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

# Kredensial/alamat broker dari environment, tidak ditulis di kode
BROKER = os.getenv("MQTT_BROKER", "test.mosquitto.org")
PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER")
MQTT_PASS = os.getenv("MQTT_PASS")

PREFIX = "arcanine/room1"
LOG = ROOT / "data" / "logs" / "live_log.csv"
COLS = ["timestamp", "temp", "hum", "light", "motion_count", "door_ir", "pot",
        "lamp_state", "fan_state", "hour", "label", "confidence", "model"]

# ---------- Model ----------
# Model asli dari Orang 2. Kalau belum ada, pakai DUMMY supaya alur bisa dites.
try:
    from predict_example import predict as model_predict  # memuat pkl + meta

    MODEL_OK = True
except Exception as e:  # model/meta belum ada atau rusak
    MODEL_OK = False
    print(f"[PERINGATAN] Model asli tidak bisa dimuat ({e}).")
    print("[PERINGATAN] Memakai prediksi DUMMY acak (model='dummy'). Hanya untuk tes alur.")

# Kontrak 4.6 (label -> aksi relay). None = ikut status sensor saat ini.
ACTIONS = {"NYAMAN": (None, None), "PANAS": (1, None), "LEMBAP": (1, None), "BOROS": (0, 0)}


def dummy_predict(sensor: dict) -> dict:
    label = random.choice(LABELS)
    fan, lamp = ACTIONS[label]
    return {
        "ts": int(time.time()),
        "label": label,
        "confidence": round(random.uniform(0.3, 1.0), 3),
        "fan": sensor["fan_state"] if fan is None else fan,
        "lamp": sensor["lamp_state"] if lamp is None else lamp,
        "model": "dummy",
    }


def validate_sensor(sensor: dict):
    """Tolak payload yang key-nya kurang atau nilainya bukan angka (Kontrak 4.4a)."""
    for key in SENSOR_KEYS:
        if key not in sensor:
            raise ValueError(f"key '{key}' tidak ada")
        if isinstance(sensor[key], bool) or not isinstance(sensor[key], (int, float)):
            raise ValueError(f"key '{key}' bukan angka: {sensor[key]!r}")


def make_prediction(sensor: dict) -> dict:
    validate_sensor(sensor)
    return model_predict(sensor) if MODEL_OK else dummy_predict(sensor)


# ---------- Log ----------
def log_row(sensor: dict, result: dict):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    is_new = not LOG.exists() or LOG.stat().st_size == 0
    row = {k: sensor[k] for k in COLS[1:9]}
    row.update(timestamp=sensor["ts"], hour=hour_wib(sensor["ts"]),
               label=result["label"], confidence=result["confidence"], model=result["model"])
    with LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        if is_new:
            w.writeheader()
        w.writerow(row)


# ---------- MQTT ----------
def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code.is_failure:
        print("Gagal terhubung ke broker:", reason_code)
        return
    client.subscribe(f"{PREFIX}/sensor", qos=1)  # subscribe ulang tiap reconnect
    print(f"Terhubung ke {BROKER}:{PORT}, menunggu data sensor...")


def on_disconnect(client, userdata, flags, reason_code, properties=None):
    print("Terputus dari broker, mencoba menyambung ulang...")


def on_message(client, userdata, msg):
    t0 = time.time()
    try:
        sensor = json.loads(msg.payload)
        result = make_prediction(sensor)
    except Exception as e:  # data rusak tidak boleh mematikan inference
        print("dilewati:", e)
        return
    client.publish(f"{PREFIX}/predict", json.dumps(result), qos=1)
    try:
        log_row(sensor, result)
    except Exception as e:  # gagal menulis log tidak boleh menghalangi prediksi
        print("gagal menulis log:", e)
    print(f"{result['label']} ({result['confidence']}) [{result['model']}] "
          f"{(time.time() - t0) * 1000:.0f} ms")


def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.connect(BROKER, PORT, 60)
    try:
        client.loop_forever(retry_first_connection=True)
    except KeyboardInterrupt:
        print("Dihentikan.")
        client.disconnect()


if __name__ == "__main__":
    main()
