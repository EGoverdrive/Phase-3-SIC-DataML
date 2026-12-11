# dashboard/app.py — Dashboard Smart Room Comfort & Energy Classifier (Orang 3)
# Jalankan dari root repo:  streamlit run dashboard/app.py
import time
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
LIVE_LOG = ROOT / "data" / "logs" / "live_log.csv"
SIM_DATA = ROOT / "data" / "clean" / "dataset.csv"

REFRESH_SEC = 5
OFFLINE_AFTER_SEC = 30  # sama dengan fail-safe ESP32 (kontrak Bagian 3)
LABELS = ["NYAMAN", "PANAS", "LEMBAP", "BOROS"]
LABEL_COLOR = {"NYAMAN": "#2e9e4f", "PANAS": "#d93025", "LEMBAP": "#e8a800", "BOROS": "#d93025"}

st.set_page_config(page_title="Arcanine Smart Room", page_icon="🏠", layout="wide")


# ---------- Pemuatan data ----------
def load_live() -> pd.DataFrame:
    """Baca live_log.csv (ditulis inference.py). Kosong jika belum ada."""
    if not LIVE_LOG.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(LIVE_LOG)
    except Exception:  # file sedang ditulis / rusak sesaat
        return pd.DataFrame()


@st.cache_data
def load_sim_source() -> pd.DataFrame:
    """Baca dataset.csv untuk diputar ulang di mode simulasi."""
    if not SIM_DATA.exists():
        return pd.DataFrame()
    return pd.read_csv(SIM_DATA)


def add_time(df: pd.DataFrame) -> pd.DataFrame:
    """Tambah kolom waktu WIB untuk sumbu grafik."""
    df = df.copy()
    df["waktu"] = pd.to_datetime(df["timestamp"], unit="s", utc=True).dt.tz_convert("Asia/Jakarta")
    return df.set_index("waktu")


# ---------- Konteks untuk AI Assistant (Nopal, Tahap 6) ----------
def get_assistant_context(df: pd.DataFrame, mode: str) -> dict:
    """Hanya data nyata yang ada. Nilai yang tidak tersedia = None, tidak dikarang."""
    if df.empty:
        return {"mode": mode, "tersedia": False}
    last = df.iloc[-1]
    ts_last = int(last["timestamp"])
    hour_df = df[df["timestamp"] >= ts_last - 3600]
    conf = last["confidence"] if "confidence" in df.columns and pd.notna(last.get("confidence")) else None
    return {
        "mode": mode,
        "tersedia": True,
        "terakhir": {k: last[k] for k in ["temp", "hum", "light", "motion_count", "door_ir", "pot"]},
        "label": last.get("label"),
        "confidence": None if conf is None else float(conf),
        "relay": {"lamp_state": int(last["lamp_state"]), "fan_state": int(last["fan_state"])},
        "ringkasan_1jam": {
            "jumlah_data": int(len(hour_df)),
            "rata2_temp": round(float(hour_df["temp"].mean()), 1),
            "rata2_hum": round(float(hour_df["hum"].mean()), 1),
            "rata2_light": round(float(hour_df["light"].mean()), 0),
            "jumlah_label": hour_df["label"].value_counts().to_dict(),
        },
    }


# ---------- Tampilan ----------
def render_status(df: pd.DataFrame, mode: str):
    if mode == "SIMULATION":
        st.warning("MODE SIMULASI — data diputar ulang dari dataset, bukan dari ESP32.")
        return
    if df.empty:
        st.error("ESP32: OFFLINE (belum ada data di live_log.csv)")
        return
    age = time.time() - int(df.iloc[-1]["timestamp"])
    if age > OFFLINE_AFTER_SEC:
        st.error(f"ESP32: OFFLINE (data terakhir {int(age)} detik lalu)")
    else:
        st.success(f"ESP32: ONLINE (data terakhir {int(age)} detik lalu)")


def render_prediction(last: pd.Series, mode: str):
    label = str(last.get("label", "—"))
    color = LABEL_COLOR.get(label, "#666")
    conf = last.get("confidence") if "confidence" in last.index else None
    conf_txt = f"{float(conf):.0%}" if conf is not None and pd.notna(conf) else "—"
    model = last.get("model", "") if mode == "LIVE" else "SIMULATION"
    st.markdown(
        f"<div style='background:{color};color:white;padding:16px;border-radius:12px;text-align:center'>"
        f"<div style='font-size:14px'>Kondisi ruangan</div>"
        f"<div style='font-size:42px;font-weight:700'>{label}</div>"
        f"<div style='font-size:16px'>Confidence: {conf_txt} &nbsp;|&nbsp; Model: {model}</div></div>",
        unsafe_allow_html=True,
    )


def render_metrics(last: pd.Series):
    c = st.columns(6)
    c[0].metric("Suhu (°C)", f"{last['temp']:.1f}")
    c[1].metric("Kelembapan (%)", f"{last['hum']:.1f}")
    c[2].metric("Cahaya (0–4095)", int(last["light"]))
    c[3].metric("Gerakan (60 dtk)", int(last["motion_count"]))
    c[4].metric("Lampu", "ON" if int(last["lamp_state"]) else "OFF")
    c[5].metric("Kipas", "ON" if int(last["fan_state"]) else "OFF")


def render_charts(df: pd.DataFrame):
    tdf = add_time(df.tail(200))
    g1, g2 = st.columns(2)
    with g1:
        st.caption("Suhu & kelembapan")
        st.line_chart(tdf[["temp", "hum"]])
    with g2:
        st.caption("Cahaya")
        st.line_chart(tdf[["light"]])
    st.caption("Jumlah tiap label (data yang ditampilkan)")
    counts = tdf["label"].value_counts().reindex(LABELS, fill_value=0)
    st.bar_chart(counts)


# ---------- Sidebar ----------
st.title("Smart Room Comfort & Energy Classifier")
st.sidebar.header("Pengaturan")
simulate = st.sidebar.toggle("Mode simulasi (tanpa MQTT)", value=False)
mode = "SIMULATION" if simulate else "LIVE"
if simulate and st.sidebar.button("Ulang simulasi dari awal"):
    st.session_state.sim_idx = 0
st.sidebar.caption(f"Refresh tiap {REFRESH_SEC} detik")

tab_dash, tab_ai = st.tabs(["Dashboard", "AI Assistant"])


@st.fragment(run_every=REFRESH_SEC)
def dashboard_fragment():
    if mode == "SIMULATION":
        src = load_sim_source()
        if src.empty:
            st.error(f"Dataset simulasi tidak ditemukan: {SIM_DATA}")
            return
        idx = st.session_state.get("sim_idx", 0)
        df = src.iloc[: idx + 1]
        st.session_state.sim_idx = (idx + 1) % len(src)  # putar ulang baris demi baris
    else:
        df = load_live()

    render_status(df, mode)
    if df.empty:
        st.info("Belum ada data. Jalankan inference.py, atau aktifkan mode simulasi.")
        return
    render_prediction(df.iloc[-1], mode)
    render_metrics(df.iloc[-1])
    render_charts(df)
    st.session_state.assistant_context = get_assistant_context(df, mode)


with tab_dash:
    dashboard_fragment()

with tab_ai:
    # Tempat AI Assistant (Nopal, Tahap 6). Dashboard tetap jalan jika panel ini error.
    st.info("AI Assistant belum dipasang. Konteks tersedia di st.session_state.assistant_context.")
