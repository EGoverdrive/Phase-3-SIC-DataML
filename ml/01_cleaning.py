# %% [markdown]
# # 01 — Cleaning & Labeling Dataset
# Menggabungkan semua sesi mentah di `data/raw/raw_*.csv`, membersihkan data,
# lalu menyimpan hasilnya ke `data/clean/dataset.csv` (Kontrak 4.2).

# %%
import sys
from pathlib import Path

import pandas as pd

ROOT = Path.cwd() if (Path.cwd() / "ml").exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT / "ml"))
from common import CSV_COLUMNS, LABELS, VALID_RANGES  # noqa: E402

RAW_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ROOT / "data" / "raw"
CLEAN_PATH = ROOT / "data" / "clean" / "dataset.csv"
MIN_PER_CLASS = 50

# %% [markdown]
# ## 1. Gabungkan semua sesi

# %%
files = sorted(RAW_DIR.glob("raw_*.csv"))
if not files:
    raise SystemExit(f"Tidak ada file raw_*.csv di {RAW_DIR}")

frames = []
for path in files:
    part = pd.read_csv(path)
    part["source_file"] = path.name
    frames.append(part)
    print(f"{path.name}: {len(part)} baris")

df = pd.concat(frames, ignore_index=True)
log = {"baris awal": len(df)}
print("Total baris mentah:", len(df))

# %% [markdown]
# ## 2. Cleaning

# %%
missing_cols = [c for c in CSV_COLUMNS if c not in df.columns]
if missing_cols:
    raise SystemExit(f"Kolom tidak sesuai kontrak, hilang: {missing_cols}")

df["label"] = df["label"].fillna("").astype(str).str.strip().str.upper()

before = len(df)
df = df[df["label"].isin(LABELS)]
log["dibuang: tanpa label / label tidak valid"] = before - len(df)

before = len(df)
numeric_cols = [c for c in CSV_COLUMNS if c != "label"]
df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
df = df.dropna(subset=numeric_cols)
log["dibuang: nilai kosong / bukan angka"] = before - len(df)

before = len(df)
mask = pd.Series(True, index=df.index)
for col, (low, high) in VALID_RANGES.items():
    mask &= df[col].between(low, high)
df = df[mask]
log["dibuang: di luar rentang wajar"] = before - len(df)

before = len(df)
df = df.drop_duplicates(subset=["timestamp"], keep="first")
log["dibuang: timestamp duplikat"] = before - len(df)

df = df.sort_values("timestamp").reset_index(drop=True)
int_cols = ["timestamp", "light", "motion_count", "door_ir", "pot",
            "lamp_state", "fan_state", "hour"]
df[int_cols] = df[int_cols].astype(int)
log["baris bersih"] = len(df)

for key, value in log.items():
    print(f"{key:<45} {value}")

# %% [markdown]
# ## 3. Cek keseimbangan kelas

# %%
counts = df["label"].value_counts().reindex(LABELS, fill_value=0)
print(counts.to_string())
kurang = counts[counts < MIN_PER_CLASS]
if len(kurang):
    print(f"\nPERINGATAN: kelas berikut masih < {MIN_PER_CLASS} baris -> {kurang.to_dict()}")
if len(df) < 150:
    print("PERINGATAN: total data < 150 baris (syarat minimal guideline SIC)")

print("\nStatistik per kelas (rata-rata):")
print(df.groupby("label")[["temp", "hum", "light", "motion_count"]].mean().round(1).reindex(LABELS))

# %% [markdown]
# ## 4. Simpan

# %%
CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
df[CSV_COLUMNS].to_csv(CLEAN_PATH, index=False)
print(f"Tersimpan: {CLEAN_PATH} ({len(df)} baris)")
