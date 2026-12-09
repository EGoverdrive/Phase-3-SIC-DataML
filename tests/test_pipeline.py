"""Tes pipeline TANPA hardware dan TANPA broker.

PENTING: data di sini SINTETIS, hanya untuk memastikan script berjalan.
JANGAN dipakai untuk training model final atau laporan (guideline SIC: wajib data sensor asli).

Jalankan dari root repo: python tests/test_pipeline.py
Hasil ditulis ke tests/_tmp/ dan tidak menyentuh data/ maupun ml/.
"""
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))
sys.path.insert(0, str(ROOT / "data"))

from collector import Collector, LabelState  # noqa: E402
from common import CSV_COLUMNS  # noqa: E402

TMP = ROOT / "tests" / "_tmp"


def fake_sensor(label, ts):
    base = {
        "NYAMAN": (27, 60, 2500, 1, 0, 0),
        "PANAS": (32, 55, 3000, 2, 1, 0),
        "LEMBAP": (28, 82, 2000, 1, 1, 0),
        "BOROS": (27, 60, 3500, 0, 1, 1),
    }[label]
    temp, hum, light, motion, fan, lamp = base
    return {
        "ts": ts, "temp": round(temp + random.uniform(-1, 1), 1),
        "hum": round(hum + random.uniform(-4, 4), 1),
        "light": int(light + random.uniform(-300, 300)),
        "motion_count": max(0, motion + random.randint(-1, 2)),
        "door_ir": random.randint(0, 1), "pot": random.randint(0, 4095),
        "lamp_state": lamp, "fan_state": fan,
    }


def test_collector(raw_dir):
    collector = Collector(raw_dir, "arcanine/room1", LabelState())
    ts = 1796818000
    collector.handle("arcanine/room1/sensor", json.dumps(fake_sensor("NYAMAN", ts)).encode())
    collector.handle("arcanine/room1/sensor", b"bukan json")
    collector.handle("arcanine/room1/sensor", json.dumps({"ts": ts, "temp": None}).encode())
    collector.handle("arcanine/room1/label", b'{"ts":1796818000,"label":"SALAH"}')
    for session, labels in enumerate([["NYAMAN", "PANAS", "LEMBAP", "BOROS"]] * 4):
        ts += 3600 * (session + 1)
        for label in labels:
            collector.handle("arcanine/room1/label",
                             json.dumps({"ts": ts, "label": label}).encode())
            for _ in range(20):
                ts += 5
                collector.handle("arcanine/room1/sensor",
                                 json.dumps(fake_sensor(label, ts)).encode())
    collector.handle("arcanine/room1/status", b"offline")
    collector.handle("arcanine/room1/sensor", json.dumps(fake_sensor("BOROS", ts + 5)).encode())
    collector.close()

    import csv
    rows = list(csv.DictReader(open(collector.csv_path, encoding="utf-8")))
    assert list(rows[0].keys()) == CSV_COLUMNS, "kolom CSV tidak sesuai kontrak"
    assert rows[0]["label"] == "", "baris sebelum tombol ditekan harus tanpa label"
    assert rows[-1]["label"] == "", "label harus kosong setelah ESP32 offline"
    assert len(rows) == 1 + 4 * 4 * 20 + 1
    print("OK collector:", len(rows), "baris")


def main():
    random.seed(0)
    if TMP.exists():
        shutil.rmtree(TMP)
    work = TMP / "repo"
    shutil.copytree(ROOT / "ml", work / "ml", ignore=shutil.ignore_patterns("*.pkl", "model_meta.json"))
    raw_dir = work / "data" / "raw"
    test_collector(raw_dir)

    for script in ["01_cleaning.py", "02_training.py", "predict_example.py"]:
        result = subprocess.run([sys.executable, str(work / "ml" / script)],
                                cwd=work, capture_output=True, text=True)
        print(f"\n===== {script} =====\n{result.stdout[-2500:]}")
        if result.returncode != 0:
            print(result.stderr)
            raise SystemExit(f"GAGAL: {script}")
    print("\nSEMUA TES LULUS (data sintetis, bukan untuk laporan)")


if __name__ == "__main__":
    main()
