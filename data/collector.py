"""Pengumpul dataset: MQTT -> CSV berlabel (Kontrak 4.2, 4.3, 4.4).

Cara pakai (dari root repo):
    pip install -r requirements.txt
    python data/collector.py --broker test.mosquitto.org

Aturan label ("sticky"):
    - Saat tombol label di ESP32 ditekan, label itu menjadi LABEL AKTIF.
    - Setiap data sensor yang masuk diberi label aktif.
    - Label aktif berganti saat tombol lain ditekan.
    - Label aktif dikosongkan jika ESP32 offline, atau lewat --label-timeout.
    - Baris tanpa label tetap disimpan (label kosong) dan dibuang saat cleaning.

Setiap kali script dijalankan = 1 sesi = 1 file CSV baru di data/raw/.
"""
import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ml"))
from common import CSV_COLUMNS, LABELS, SENSOR_KEYS, WIB, hour_wib  # noqa: E402


class LabelState:
    """Menyimpan label aktif beserta waktu terakhir tombol ditekan."""

    def __init__(self, fixed_label=None, timeout=0):
        self.fixed_label = fixed_label
        self.timeout = timeout
        self.label = fixed_label or ""
        self.set_at = time.time()

    def set(self, label):
        self.label = label
        self.set_at = time.time()

    def clear(self):
        if not self.fixed_label:
            self.label = ""

    def current(self):
        if self.fixed_label:
            return self.fixed_label
        if self.label and self.timeout and time.time() - self.set_at > self.timeout:
            self.label = ""
        return self.label


def parse_sensor(raw: bytes):
    """Validasi JSON sensor. Kembalikan dict atau None jika tidak sesuai kontrak."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, "JSON tidak valid"
    missing = [key for key in SENSOR_KEYS if key not in data]
    if missing:
        return None, f"key hilang: {missing}"
    if any(data[key] is None for key in SENSOR_KEYS):
        return None, "ada nilai null"
    return data, ""


def build_row(data: dict, label: str, received_at: float) -> dict:
    ts = int(data["ts"])
    if ts <= 0:
        ts = int(received_at)  # NTP ESP32 gagal: pakai waktu terima
    return {
        "timestamp": ts,
        "temp": data["temp"],
        "hum": data["hum"],
        "light": data["light"],
        "motion_count": data["motion_count"],
        "door_ir": data["door_ir"],
        "pot": data["pot"],
        "lamp_state": data["lamp_state"],
        "fan_state": data["fan_state"],
        "hour": hour_wib(ts),
        "label": label,
    }


class Collector:
    def __init__(self, out_dir: Path, prefix: str, labels: LabelState):
        self.prefix = prefix.rstrip("/")
        self.labels = labels
        session = datetime.now(WIB).strftime("%Y%m%d_%H%M%S")
        out_dir.mkdir(parents=True, exist_ok=True)
        self.csv_path = out_dir / f"raw_{session}.csv"
        self.event_path = out_dir / f"labels_{session}.csv"
        self.csv_file = open(self.csv_path, "w", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.csv_file, fieldnames=CSV_COLUMNS)
        self.writer.writeheader()
        self.event_file = open(self.event_path, "w", newline="", encoding="utf-8")
        self.event_writer = csv.writer(self.event_file)
        self.event_writer.writerow(["received_at", "ts", "label"])
        self.counts = {label: 0 for label in LABELS}
        self.counts["(kosong)"] = 0

    def topic(self, name):
        return f"{self.prefix}/{name}"

    def handle(self, topic: str, payload: bytes):
        now = time.time()
        if topic == self.topic("label"):
            self.on_label(payload, now)
        elif topic == self.topic("sensor"):
            self.on_sensor(payload, now)
        elif topic == self.topic("status"):
            status = payload.decode(errors="replace")
            print(f"[STATUS] ESP32 {status}")
            if status == "offline":
                self.labels.clear()

    def on_label(self, payload: bytes, now: float):
        try:
            data = json.loads(payload)
            label = data["label"]
        except (json.JSONDecodeError, KeyError, TypeError):
            print("[LABEL] format salah, diabaikan")
            return
        if label not in LABELS:
            print(f"[LABEL] '{label}' bukan label kontrak, diabaikan")
            return
        self.labels.set(label)
        self.event_writer.writerow([int(now), data.get("ts", 0), label])
        self.event_file.flush()
        print(f"[LABEL] label aktif sekarang: {label}")

    def on_sensor(self, payload: bytes, now: float):
        data, error = parse_sensor(payload)
        if data is None:
            print(f"[SENSOR] dilewati ({error})")
            return
        label = self.labels.current()
        row = build_row(data, label, now)
        self.writer.writerow(row)
        self.csv_file.flush()
        self.counts[label or "(kosong)"] += 1
        summary = " ".join(f"{k}={v}" for k, v in self.counts.items())
        print(f"[DATA] temp={row['temp']} hum={row['hum']} light={row['light']} "
              f"label={label or '-'} | {summary}")

    def close(self):
        self.csv_file.close()
        self.event_file.close()
        print(f"\nTersimpan: {self.csv_path}")
        print("Jumlah per label:", self.counts)


def main():
    parser = argparse.ArgumentParser(description="Kumpulkan data sensor ESP32 ke CSV")
    parser.add_argument("--broker", default="test.mosquitto.org")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--prefix", default="arcanine/room1")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent / "raw"))
    parser.add_argument("--label", choices=LABELS,
                        help="Paksa semua baris sesi ini memakai satu label")
    parser.add_argument("--label-timeout", type=int, default=0,
                        help="Detik sebelum label aktif kedaluwarsa (0 = tidak pernah)")
    args = parser.parse_args()

    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        sys.exit("paho-mqtt belum terpasang: pip install -r requirements.txt")

    collector = Collector(Path(args.out), args.prefix,
                          LabelState(args.label, args.label_timeout))

    def on_connect(client, userdata, flags, reason_code, properties=None):
        print(f"Terhubung ke {args.broker} (kode {reason_code})")
        for name in ("sensor", "label", "status"):
            client.subscribe(collector.topic(name), qos=1)

    def on_message(client, userdata, msg):
        collector.handle(msg.topic, msg.payload)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.broker, args.port, keepalive=60)

    print(f"Menyimpan ke {collector.csv_path}. Tekan Ctrl+C untuk berhenti.")
    if args.label:
        print(f"Mode label tetap: semua baris = {args.label}")
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()
        collector.close()


if __name__ == "__main__":
    main()
