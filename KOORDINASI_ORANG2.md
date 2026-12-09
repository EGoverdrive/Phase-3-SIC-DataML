# Koordinasi Orang 2 (Data & ML) — Tim Arcanine

Dokumen ini melengkapi `PROJECT_CONTEXT.md`. Isinya: apa yang sudah disiapkan Orang 2,
keputusan yang perlu disepakati tim, kebutuhan dari tiap anggota, dan SOP pengumpulan data.

---

## 1. Yang sudah disiapkan Orang 2

| File | Fungsi | Status |
|---|---|---|
| `ml/common.py` | Label, kolom CSV, daftar fitur, fungsi hitung fitur (dipakai bersama Orang 3) | Siap |
| `data/collector.py` | MQTT → CSV berlabel, 1 sesi = 1 file | Siap, dites dengan data sintetis |
| `ml/01_cleaning.ipynb` | Gabung semua sesi, cleaning, cek keseimbangan kelas → `data/clean/dataset.csv` | Siap |
| `ml/02_training.ipynb` | Training RF + 3 pembanding, metrik, confusion matrix, cek per sesi, export model | Siap |
| `ml/predict_example.py` | Contoh pemakaian model untuk `inference.py` (Orang 3) | Siap |
| `tests/test_pipeline.py` | Tes seluruh pipeline tanpa hardware (data sintetis, BUKAN untuk laporan) | Lulus |

Versi `.py` dan `.ipynb` dari cleaning & training isinya sama. Pakai salah satu.

---

## 2. Keputusan yang perlu disepakati (mohon jawab di grup)

| # | Keputusan | Usulan Orang 2 | Berdampak ke |
|---|---|---|---|
| K1 | Broker MQTT | `test.mosquitto.org` (sudah dipakai di Wokwi) — kontrak 4.3 perlu diupdate dari `broker.hivemq.com` | O1, O3 |
| K2 | Aturan label | **Sticky**: label aktif sejak tombol ditekan sampai tombol lain ditekan atau ESP32 offline | O1 |
| K3 | Kolom `hour` | Dihitung di Python dari `ts` (WIB). Firmware tidak perlu mengirim `hour` | O1, O3 |
| K4 | QoS publish | PubSubClient hanya bisa publish QoS 0. Kontrak 4.3 "QoS 1 untuk label" diubah jadi QoS 0 untuk semua publish dari ESP32 | O1, O3 |
| K5 | Siapa menjalankan collector | Laptop yang dibawa saat sesi pengambilan data (siapa pun), script dari Orang 2 | Semua |
| K6 | Fitur di inference | Orang 3 **wajib** memakai `common.sensor_to_features()` supaya fitur live = fitur training | O3 |

Format usulan perubahan kontrak (untuk dicatat di Changelog `PROJECT_CONTEXT.md`):

```
USULAN PERUBAHAN KONTRAK: broker -> test.mosquitto.org — alasan: sudah dipakai & teruji di Wokwi — berdampak ke: Orang 1, Orang 3
USULAN PERUBAHAN KONTRAK: publish ESP32 semua QoS 0 — alasan: batasan library PubSubClient — berdampak ke: Orang 1, Orang 3
USULAN PERUBAHAN KONTRAK: hour dihitung di Python dari ts (WIB) — alasan: firmware mengirim epoch UTC — berdampak ke: Orang 3
```

---

## 3. Kebutuhan dari tiap anggota

### Dari Orang 1 (Hardware)
- [ ] Hardware asli sudah terakit dan mengirim data (`SIMULATION false`)
- [ ] Kalibrasi LDR, IR, PIR selesai **sebelum** pengumpulan data (kalau dikalibrasi ulang di tengah, data lama jadi tidak konsisten)
- [ ] Hadir di sesi pengumpulan data untuk mengatur relay (`f`/`l`/`0` di Serial Monitor) dan menekan tombol label
- [ ] Kabari jika ada perubahan pin, sensor, atau cara baca sensor

### Dari Orang 3 (Integrasi & Dashboard)
- [ ] Konfirmasi broker (K1)
- [ ] Pakai `ml/common.py` + `ml/model_meta.json` di `inference.py` (contoh: `ml/predict_example.py`)
- [ ] Mode simulasi dashboard boleh membaca `data/clean/dataset.csv`

### Dari Orang 4 (LLM, Testing & Docs)
- [ ] Ambil metrik dari `ml/model_meta.json` dan gambar dari `docs/img/` untuk laporan
- [ ] Konteks Gemini boleh memakai `confidence` dan `metrics_test_split` dari meta (angka asli, bukan karangan)
- [ ] Dokumentasi foto/video saat sesi pengumpulan data (bahan bagian "Dataset & Labeling")

---

## 4. SOP Sesi Pengumpulan Data

### Sebelum sesi
- [ ] Hardware asli menyala, Serial Monitor terbuka (115200), muncul `Waktu tersinkron` dan `MQTT Connected!`
- [ ] Laptop collector: `python data/collector.py --broker test.mosquitto.org`
- [ ] Pastikan baris `[DATA] ...` muncul tiap ±5 detik
- [ ] Catat di log sesi (tabel di bawah): tanggal, jam, lokasi, siapa

### Saat sesi
1. Buat kondisinya dulu, **tunggu ±1 menit sampai sensor stabil**, baru tekan tombol label
2. Ambil minimal **5 menit per kondisi** (±60 baris)
3. Saat pindah kondisi, tekan tombol label yang baru **setelah** kondisi baru stabil
4. Tidak ada tombol "tanpa label". Kalau kondisi sedang transisi (belum jelas), **hentikan collector (Ctrl+C)** lalu jalankan lagi setelah kondisi stabil. Data transisi tidak ikut tersimpan, dan label otomatis kosong lagi sampai tombol ditekan

### Cara membuat tiap kelas

| Label | Cara membuat kondisi | Variasikan |
|---|---|---|
| `NYAMAN` | Kamar normal, ada orang beraktivitas | Lampu ON/OFF, kipas ON/OFF, pagi/siang/malam |
| `PANAS` | Siang tanpa kipas, ruangan tertutup, atau sensor di dekat sumber hangat (jaga jarak aman, jangan disentuhkan) | Lampu ON/OFF, **kipas ON dan OFF** |
| `LEMBAP` | Dekat kamar mandi setelah mandi, atau uap air hangat dari jarak aman | Lampu ON/OFF, **kipas ON dan OFF** |
| `BOROS` | Lampu dan/atau kipas ON (`l`/`f`) saat kamar kosong (tidak ada gerakan), atau lampu ON saat ruangan sudah terang | Hanya lampu, hanya kipas, keduanya |

### ⚠️ Jebakan penting: jangan sampai kipas = PANAS
Saat RUN, sistem menyalakan kipas setelah memprediksi PANAS/LEMBAP. Kalau di dataset
kipas **selalu** ON saat PANAS, model belajar "kipas ON = PANAS", lalu terjadi lingkaran:
kipas ON → diprediksi PANAS → kipas tetap ON selamanya.
Karena itu, untuk `NYAMAN`, `PANAS`, dan `LEMBAP` **kumpulkan data dengan kipas ON dan OFF**
supaya model belajar dari suhu & kelembapan, bukan dari status kipas.

### Target
- Minimal **50 baris per kelas** (syarat aman), target **100+ per kelas**
- Minimal **3 sesi** di hari/jam berbeda (dibutuhkan untuk cek evaluasi per sesi di notebook)
- Jangan hanya mengandalkan satu tempat dan satu waktu

### Setelah sesi
- [ ] Ctrl+C collector, cek ringkasan jumlah per label yang muncul
- [ ] Commit `data/raw/raw_*.csv` dan `labels_*.csv` ke branch `ml`
- [ ] Isi log sesi

### Log sesi

| Tanggal | Jam | Lokasi | File | Label yang diambil | Petugas | Catatan |
|---|---|---|---|---|---|---|
| | | | | | | |

---

## 5. Alur kerja Orang 2 setelah data terkumpul

```bash
pip install -r requirements.txt
python tests/test_pipeline.py          # opsional: cek script masih jalan
jupyter notebook ml/01_cleaning.ipynb  # atau: python ml/01_cleaning.py
jupyter notebook ml/02_training.ipynb  # atau: python ml/02_training.py
python ml/predict_example.py           # cek model bisa dipakai
```

Lalu kirim ke Orang 3: `ml/model_rf_v1.pkl`, `ml/model_meta.json`, `ml/common.py`.

Notebook dijalankan dari folder repo (folder `ml/` harus ada di repo yang sama).
Di Google Colab: clone repo dulu, lalu `%cd nama-repo` sebelum menjalankan sel.

---

## 6. Timeline Orang 2

| Kapan | Target | Butuh dari |
|---|---|---|
| Minggu ini | Keputusan K1–K6 disepakati, collector dites ke Wokwi | O1, O3 |
| Setelah hardware asli siap | Sesi data 1 (uji coba, cek kualitas) | O1 |
| +2–4 hari | Sesi data 2 & 3, total ≥ 200 baris seimbang | O1, semua |
| +1 hari | Cleaning, training, export model → serahkan ke O3 | — |
| Minggu testing | Retrain jika hasil uji live buruk, siapkan bagian laporan | O3, O4 |

---

## 7. Template pesan grup (tinggal salin)

**Ke semua:**
> Halo tim, dari Orang 2: script pengumpul data, cleaning, dan training sudah siap di repo (folder `data/` dan `ml/`), detailnya di `KOORDINASI_ORANG2.md`. Ada 6 keputusan kecil yang perlu disepakati (bagian 2), tolong dicek dan balas setuju/tidak ya. Yang paling penting: broker pakai `test.mosquitto.org` dan aturan label "sticky".

**Ke Orang 1:**
> Ban, untuk pengumpulan data aku butuh hardware asli sudah terkalibrasi dulu (LDR, IR, PIR). Kira-kira kapan siap? Nanti tiap sesi kita perlu atur relay lewat Serial Monitor (`f`/`l`/`0`), dan kipas harus divariasikan ON/OFF di semua kelas, biar model nggak belajar "kipas ON = panas".

**Ke Orang 3:**
> Untuk inference, tolong pakai `ml/common.py` (`sensor_to_features`) dan `ml/model_meta.json` supaya fitur sama persis dengan training. Contohnya ada di `ml/predict_example.py`. Broker kita sepakati `test.mosquitto.org`?

**Ke Orang 4:**
> Metrik model nanti ada di `ml/model_meta.json`, confusion matrix dan feature importance di `docs/img/`. Kalau bisa, dokumentasikan foto/video saat sesi ambil data untuk bagian "Dataset & Labeling".
