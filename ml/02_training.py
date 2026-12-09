# %% [markdown]
# # 02 — Training & Evaluasi Model
# Input: `data/clean/dataset.csv`
# Output: `ml/model_rf_v1.pkl`, `ml/model_meta.json`, gambar metrik di `docs/img/`

# %%
import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    ConfusionMatrixDisplay, accuracy_score, classification_report,
    f1_score, precision_score, recall_score,
)
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.neighbors import KNeighborsClassifier  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from sklearn.tree import DecisionTreeClassifier  # noqa: E402

ROOT = Path.cwd() if (Path.cwd() / "ml").exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT / "ml"))
from common import FEATURES, LABELS, SESSION_GAP_SECONDS  # noqa: E402

DATA_PATH = ROOT / "data" / "clean" / "dataset.csv"
MODEL_PATH = ROOT / "ml" / "model_rf_v1.pkl"
META_PATH = ROOT / "ml" / "model_meta.json"
IMG_DIR = ROOT / "docs" / "img"
IMG_DIR.mkdir(parents=True, exist_ok=True)
RANDOM_STATE = 42

# %% [markdown]
# ## 1. Load data

# %%
df = pd.read_csv(DATA_PATH)
X = df[FEATURES]
y = df["label"]
print(f"{len(df)} baris, {len(FEATURES)} fitur")
print(y.value_counts().reindex(LABELS, fill_value=0).to_string())

# %% [markdown]
# ## 2. Split train/test (stratified 80/20, sesuai kontrak)

# %%
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE,
)
print("Train:", len(X_train), "| Test:", len(X_test))

# %% [markdown]
# ## 3. Training & perbandingan model

# %%
models = {
    "Random Forest": RandomForestClassifier(
        n_estimators=200, max_depth=10, class_weight="balanced",
        random_state=RANDOM_STATE,
    ),
    "Decision Tree": DecisionTreeClassifier(
        max_depth=6, class_weight="balanced", random_state=RANDOM_STATE,
    ),
    "KNN": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5)),
    "Logistic Regression": make_pipeline(
        StandardScaler(), LogisticRegression(max_iter=1000, class_weight="balanced"),
    ),
}


def evaluate(y_true, y_pred):
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision_macro": precision_score(y_true, y_pred, average="macro", zero_division=0),
        "recall_macro": recall_score(y_true, y_pred, average="macro", zero_division=0),
        "f1_macro": f1_score(y_true, y_pred, average="macro", zero_division=0),
    }


results = {}
for name, model in models.items():
    model.fit(X_train, y_train)
    results[name] = evaluate(y_test, model.predict(X_test))

comparison = pd.DataFrame(results).T.round(3)
print(comparison.to_string())

# %% [markdown]
# ## 4. Detail model utama: Random Forest

# %%
rf = models["Random Forest"]
y_pred = rf.predict(X_test)
print(classification_report(y_test, y_pred, labels=LABELS, zero_division=0))

fig, ax = plt.subplots(figsize=(6, 5))
ConfusionMatrixDisplay.from_predictions(
    y_test, y_pred, labels=LABELS, cmap="Blues", ax=ax, colorbar=False,
)
ax.set_title("Confusion Matrix — Random Forest")
fig.tight_layout()
fig.savefig(IMG_DIR / "confusion_matrix_rf.png", dpi=150)

importance = pd.Series(rf.feature_importances_, index=FEATURES).sort_values()
fig, ax = plt.subplots(figsize=(6, 4))
importance.plot.barh(ax=ax, color="#4C72B0")
ax.set_title("Feature Importance — Random Forest")
ax.set_xlabel("Importance")
fig.tight_layout()
fig.savefig(IMG_DIR / "feature_importance_rf.png", dpi=150)
print(importance.sort_values(ascending=False).round(3).to_string())

# %% [markdown]
# ## 5. Cek kejujuran: evaluasi per sesi
# Data diambil tiap 5 detik sehingga baris yang berdekatan hampir sama.
# Split acak bisa membuat akurasi terlihat terlalu tinggi. Di sini model dilatih
# dengan sesi-sesi awal lalu diuji pada sesi terakhir yang belum pernah dilihat.

# %%
gap = df["timestamp"].diff().fillna(0)
df["session"] = (gap > SESSION_GAP_SECONDS).cumsum()
n_sessions = df["session"].nunique()
print("Jumlah sesi terdeteksi:", n_sessions)

session_check = None
if n_sessions >= 3:
    sessions = sorted(df["session"].unique())
    cut = sessions[int(len(sessions) * 0.75)]
    train_part = df[df["session"] < cut]
    test_part = df[df["session"] >= cut]
    if test_part["label"].nunique() >= 2:
        rf_session = RandomForestClassifier(**rf.get_params())
        rf_session.fit(train_part[FEATURES], train_part["label"])
        session_check = evaluate(test_part["label"], rf_session.predict(test_part[FEATURES]))
        print("Akurasi split acak :", round(results["Random Forest"]["accuracy"], 3))
        print("Akurasi per sesi   :", round(session_check["accuracy"], 3))
        print("Selisih besar = model kemungkinan menghafal kondisi sesi, perlu data lebih beragam.")
    else:
        print("Sesi uji hanya berisi 1 label, cek per sesi dilewati.")
else:
    print("Sesi < 3, cek per sesi dilewati. Ambil data dalam beberapa sesi berbeda.")

# %% [markdown]
# ## 6. Simpan model + metadata untuk Orang 3

# %%
rf.fit(X, y)  # latih ulang dengan seluruh data untuk dipakai live
joblib.dump(rf, MODEL_PATH)

meta = {
    "model_name": "rf_v1",
    "model_file": MODEL_PATH.name,
    "algorithm": "RandomForestClassifier",
    "features": FEATURES,
    "labels": LABELS,
    "classes_order_in_model": list(rf.classes_),
    "trained_at": datetime.now().isoformat(timespec="seconds"),
    "n_rows": int(len(df)),
    "class_counts": {k: int(v) for k, v in y.value_counts().items()},
    "metrics_test_split": {k: round(v, 4) for k, v in results["Random Forest"].items()},
    "metrics_session_split": (
        {k: round(v, 4) for k, v in session_check.items()} if session_check else None
    ),
    "comparison": comparison.to_dict(orient="index"),
    "note": "Gunakan predict_proba lalu ambil kelas dengan probabilitas tertinggi; "
            "urutan probabilitas mengikuti classes_order_in_model.",
}
META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Tersimpan: {MODEL_PATH.name}, {META_PATH.name}")
