# Data & ML — Smart Room Comfort & Energy Classifier

Bagian **Data & Machine Learning (Orang 2)** dari proyek Tim Arcanine, Samsung Innovation Campus Batch 8 (Stage 3).

Isinya: pengumpul data sensor ESP32 lewat MQTT, cleaning dataset, training model klasifikasi
(scikit-learn), dan export model yang siap dipakai untuk prediksi live.

> Aturan proyek (label, kolom CSV, topik MQTT, format JSON) ada di `PROJECT_CONTEXT.md`.
> Koordinasi tim dan SOP sesi pengambilan data ada di `KOORDINASI_ORANG2.md`.

---

## Daftar Isi
1. [Alur singkat](#1-alur-singkat)
2. [Struktur folder](#2-struktur-folder)
3. [Setup pertama kali](#3-setup-pertama-kali)
4. [Cek instalasi](#4-cek-instalasi)
5. [Mengumpulkan data](#5-mengumpulkan-data)
6. [Cleaning dataset](#6-cleaning-dataset)
7. [Training model](#7-training-model)
8. [Memakai model (untuk Orang 3)](#8-memakai-model-untuk-orang-3)
9. [Mengambil hasil untuk laporan (untuk Orang 4)](#9-mengambil-hasil-untuk-laporan-untuk-orang-4)
10. [Aturan penting](#10-aturan-penting)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. Alur singkat

```
ESP32 ──MQTT──▶ data/collector.py ──▶ data/raw/raw_*.csv
                                          │
                            ml/01_cleaning ▼
                                    data/clean/dataset.csv
                                          │
                            ml/02_training ▼
                         ml/model_rf_v1.pkl + ml/model_meta.json + docs/img/*.png
                                          │
                                          ▼
                         inference.py (Orang 3) ──▶ prediksi live ke ESP32 & dashboard
```

Label yang diprediksi: `NYAMAN`, `PANAS`, `LEMBAP`, `BOROS`.

---

## 2. Struktur folder

```
data/
  collector.py          Pengumpul data MQTT -> CSV (1 kali jalan = 1 sesi = 1 file)
  raw/                  CSV mentah per sesi (raw_*.csv) + log tombol label (labels_*.csv)
  clean/                dataset.csv hasil cleaning
ml/
  common.py             Label, kolom, fitur, fungsi hitung fitur (KONTRAK, jangan diubah sepihak)
  01_cleaning.ipynb     Cleaning & cek keseimbangan kelas (versi .py juga ada, isinya sama)
  02_training.ipynb     Training, evaluasi, export model (versi .py juga ada, isinya sama)
  predict_example.py    Contoh memakai model untuk prediksi (acuan inference.py)
  model_rf_v1.pkl       Model hasil training (muncul setelah training)
  model_meta.json       Info model: fitur, label, metrik (muncul setelah training)
docs/img/               Confusion matrix & feature importance (muncul setelah training)
tests/
  test_pipeline.py      Tes semua script tanpa hardware (data sintetis)
requirements.txt
KOORDINASI_ORANG2.md
```

---

## 3. Setup pertama kali

**Kebutuhan:** Python **3.10 atau lebih baru**, Git, koneksi internet.
Cek versi Python: `python --version` (di Mac/Linux mungkin `python3 --version`).

### Langkah 1 — Clone repo
```bash
git clone <URL-REPO-TIM>
cd <nama-folder-repo>
```

### Langkah 2 — Buat virtual environment (disarankan)
Supaya library proyek ini tidak bercampur dengan project lain.

**Windows (PowerShell / CMD):**
```bash
python -m venv .venv
.venv\Scripts\activate
```

**Mac / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

Kalau berhasil, di awal baris terminal muncul `(.venv)`.
Setiap kali membuka terminal baru, jalankan lagi perintah `activate` di atas.

> Kalau PowerShell menolak menjalankan `activate` (error "running scripts is disabled"),
> jalankan sekali: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, lalu coba lagi.

### Langkah 3 — Install library
```bash
pip install -r requirements.txt
```

Untuk membuka file `.ipynb`, pilih salah satu:
- **VS Code** + extension *Python* dan *Jupyter* (paling mudah), atau
- `pip install notebook` lalu `jupyter notebook`

---

## 4. Cek instalasi

Jalankan dari **root repo**:
```bash
python tests/test_pipeline.py
```

Berhasil jika baris terakhir:
```
SEMUA TES LULUS (data sintetis, bukan untuk laporan)
```

Tes ini membuat data **sintetis** di `tests/_tmp/` hanya untuk memastikan script berjalan.
Folder itu tidak dipakai untuk apa pun dan tidak boleh di-commit.

---

## 5. Mengumpulkan data

> Baca dulu **SOP Sesi Pengumpulan Data** di `KOORDINASI_ORANG2.md` (bagian 4),
> terutama aturan variasi kipas ON/OFF.

### Langkah 1 — Nyalakan ESP32
Pastikan Serial Monitor ESP32 (baud 115200) menampilkan:
```
MODE: COLLECT
Waktu tersinkron
MQTT Connected!
```

### Langkah 2 — Jalankan collector
```bash
python data/collector.py
```
Default broker `test.mosquitto.org` dan topik `arcanine/room1/...`.
Kalau tim memakai broker lain: `python data/collector.py --broker <alamat-broker>`.

Tunggu sampai muncul baris seperti ini setiap ±5 detik:
```
[DATA] temp=29.1 hum=65.0 light=2310 label=- | NYAMAN=0 PANAS=0 LEMBAP=0 BOROS=0 (kosong)=3
```

### Langkah 3 — Beri label
1. Buat kondisi ruangan sesuai label yang mau diambil
2. Tunggu ±1 menit sampai sensor stabil
3. Tekan **tombol label** di ESP32. Terminal menampilkan `[LABEL] label aktif sekarang: PANAS`
4. Semua data berikutnya otomatis berlabel itu sampai tombol lain ditekan
5. Lihat ringkasan jumlah per label di akhir setiap baris `[DATA]`

Opsi tambahan:
| Perintah | Fungsi |
|---|---|
| `python data/collector.py --label PANAS` | Semua baris sesi ini dipaksa berlabel PANAS (kalau tombol bermasalah) |
| `python data/collector.py --label-timeout 600` | Label aktif otomatis hilang setelah 600 detik tanpa tombol ditekan |

### Langkah 4 — Selesai
Tekan **Ctrl+C**. Terminal menampilkan lokasi file dan jumlah data per label, misalnya:
```
Tersimpan: data/raw/raw_20261212_140501.csv
Jumlah per label: {'NYAMAN': 64, 'PANAS': 0, 'LEMBAP': 0, 'BOROS': 0, '(kosong)': 12}
```
Baris `(kosong)` (tanpa label) akan otomatis dibuang saat cleaning.

### Langkah 5 — Simpan ke repo
```bash
git checkout ml
git add data/raw/
git commit -m "data: sesi 12 Des siang (NYAMAN, PANAS)"
git push
```
Isi juga **log sesi** di `KOORDINASI_ORANG2.md`.

---

## 6. Cleaning dataset

Buka `ml/01_cleaning.ipynb` lalu **Run All**, atau dari root repo:
```bash
python ml/01_cleaning.py
```

Yang dilakukan:
- Menggabungkan **semua** `data/raw/raw_*.csv`
- Membuang baris tanpa label, nilai kosong, nilai di luar rentang wajar, dan timestamp duplikat
- Menampilkan jumlah data per label dan peringatan jika ada kelas < 50 baris atau total < 150
- Menyimpan `data/clean/dataset.csv`

Jika ada peringatan kelas kurang, **tambah sesi pengambilan data** untuk kelas itu sebelum training.

---

## 7. Training model

Buka `ml/02_training.ipynb` lalu **Run All**, atau:
```bash
python ml/02_training.py
```

Yang dilakukan:
1. Split data 80% train / 20% test (stratified, `random_state=42`)
2. Training **Random Forest** (model utama) + Decision Tree, KNN, Logistic Regression sebagai pembanding
3. Menampilkan accuracy, precision, recall, F1 untuk semua model
4. Menyimpan confusion matrix dan feature importance ke `docs/img/`
5. **Cek per sesi:** melatih dengan sesi awal, menguji di sesi terakhir
6. Menyimpan `ml/model_rf_v1.pkl` dan `ml/model_meta.json`

### Cara membaca hasil
| Kondisi | Artinya | Tindakan |
|---|---|---|
| Akurasi split acak & per sesi sama-sama tinggi | Model bagus | Lanjut serahkan ke Orang 3 |
| Split acak tinggi, per sesi jauh lebih rendah | Model menghafal kondisi sesi tertentu | Tambah sesi di hari/jam/tempat berbeda |
| Satu kelas sering salah di confusion matrix | Data kelas itu kurang atau mirip kelas lain | Tambah data kelas itu, perjelas cara membuat kondisinya |
| `fan_state` / `lamp_state` paling penting di feature importance | Model terlalu bergantung pada status relay | Ambil data dengan variasi kipas/lampu ON dan OFF |

Cek per sesi butuh **minimal 3 sesi** (jeda > 10 menit antar sesi dianggap sesi baru).

### Setelah training
```bash
python ml/predict_example.py
```
Harus mencetak satu JSON prediksi, contoh:
```json
{"ts": 1796818907, "label": "NYAMAN", "confidence": 0.82, "fan": 0, "lamp": 1, "model": "rf_v1"}
```
Lalu commit `ml/model_rf_v1.pkl`, `ml/model_meta.json`, `data/clean/dataset.csv`, dan `docs/img/`.

---

## 8. Memakai model (untuk Orang 3)

File yang dibutuhkan `inference.py`:
- `ml/model_rf_v1.pkl`
- `ml/model_meta.json`
- `ml/common.py`

Contoh lengkap ada di `ml/predict_example.py`. Intinya:

```python
import sys, json, joblib, pandas as pd
sys.path.insert(0, "ml")
from common import sensor_to_features

meta = json.load(open("ml/model_meta.json"))
model = joblib.load("ml/" + meta["model_file"])

def predict(sensor_payload: dict):
    features = sensor_to_features(sensor_payload)          # WAJIB pakai fungsi ini
    row = pd.DataFrame([features], columns=meta["features"])
    proba = model.predict_proba(row)[0]
    best = proba.argmax()
    return model.classes_[best], float(proba[best])
```

**Wajib** memakai `sensor_to_features()` supaya fitur live (termasuk `hour` dalam WIB)
dihitung sama persis seperti saat training. Jangan menghitung fitur sendiri.

Pemetaan label → aksi relay (Kontrak 4.6) juga sudah ada di `predict_example.py` (`ACTIONS`).

---

## 9. Mengambil hasil untuk laporan (untuk Orang 4)

| Kebutuhan laporan | Sumber |
|---|---|
| Accuracy, precision, recall, F1 | `ml/model_meta.json` → `metrics_test_split` |
| Hasil cek per sesi | `ml/model_meta.json` → `metrics_session_split` |
| Perbandingan 4 model | `ml/model_meta.json` → `comparison` |
| Jumlah data per kelas | `ml/model_meta.json` → `class_counts` |
| Confusion matrix | `docs/img/confusion_matrix_rf.png` |
| Feature importance | `docs/img/feature_importance_rf.png` |
| Contoh tabel dataset | 5–10 baris pertama `data/clean/dataset.csv` |

Konteks untuk Gemini juga sebaiknya diambil dari `model_meta.json` supaya angkanya asli.

---

## 10. Aturan penting

1. **Dataset wajib dari sensor asli.** Data dari Wokwi dan dari `tests/` adalah simulasi,
   **tidak boleh** masuk `data/raw/` yang dipakai training atau laporan.
2. **Jangan ubah `ml/common.py` sepihak.** Label, kolom, dan fitur adalah kontrak tim.
   Usulkan perubahan di grup dan catat di Changelog `PROJECT_CONTEXT.md`.
3. **Jangan edit file `raw_*.csv` secara manual.** Perbaikan data dilakukan di notebook cleaning
   supaya prosesnya bisa diulang dan dijelaskan di laporan.
4. Commit lewat branch `ml`, gabung ke `main` lewat Pull Request yang di-review 1 orang.
5. Jangan commit: `tests/_tmp/`, `.venv/`, `__pycache__/`, `.ipynb_checkpoints/`, `.env`.

---

## 11. Troubleshooting

| Masalah | Penyebab umum | Solusi |
|---|---|---|
| `paho-mqtt belum terpasang` | Library belum di-install / venv belum aktif | Aktifkan venv, `pip install -r requirements.txt` |
| `ModuleNotFoundError: common` | Script tidak dijalankan dari root repo | `cd` ke root repo, jalankan `python ml/...` |
| Collector jalan tapi tidak ada `[DATA]` | Broker beda dengan ESP32, ESP32 belum connect, atau simulasi Wokwi berhenti | Cek Serial Monitor ESP32, samakan `--broker` |
| Semua baris `label=-` | Tombol label belum ditekan atau tidak terkirim | Tekan tombol, cek muncul `[LABEL]`. Darurat: pakai `--label` |
| `[SENSOR] dilewati (ada nilai null)` | DHT gagal baca | Cek kabel DHT11; sesekali wajar |
| `Tidak ada file raw_*.csv` saat cleaning | Belum ada data, atau dijalankan dari folder salah | Cek isi `data/raw/`, jalankan dari root repo |
| `Kolom tidak sesuai kontrak` | CSV dibuat manual / dari versi script lama | Pakai CSV hasil `collector.py` |
| Akurasi 100% | Data terlalu sedikit/seragam, atau semua dari 1 sesi | Lihat hasil cek per sesi, tambah sesi berbeda |
| Error di Colab: folder `ml` tidak ditemukan | Notebook tidak dijalankan di dalam repo | `!git clone <URL>` lalu `%cd <folder-repo>` sebelum menjalankan sel |

Masih bingung? Hubungi **Orang 2 (Cikal)** di grup tim.
