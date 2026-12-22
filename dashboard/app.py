"""Streamlit dashboard for local Anomlytic telemetry."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from anomlytic.config import settings
from anomlytic.storage.sqlite import SQLiteStore

st.set_page_config(page_title="Anomlytic", page_icon="◉", layout="wide")
st.title("Anomlytic")
st.caption("Local, explainable time-series anomaly monitoring · refreshes every 5 seconds")
st_autorefresh(interval=5000, key="anomlytic-live-refresh")
store = SQLiteStore(settings.db_path)
hosts = store.hosts()
selected_host = st.selectbox("Host", ["All hosts", *hosts])
host_filter = None if selected_host == "All hosts" else selected_host
rows = store.recent_samples(1000, host_filter)
events = store.recent_anomalies(250, host_filter)

if not rows:
    st.info("No observations yet. In another terminal run: anomlytic monitor --interval 5")
    st.stop()

df = pd.DataFrame(rows)
df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
latest = df.iloc[-1]
columns = st.columns(4)
for column, label, metric in zip(
    columns,
    ["CPU", "Memory", "Disk", "Samples"],
    ["cpu_percent", "memory_percent", "disk_percent", None],
):
    value = len(df) if metric is None else float(latest[metric])
    column.metric(label, f"{value:.1f}" + ("" if metric is None else "%"))

st.subheader("Host metrics")
available = [
    name for name in (
        "cpu_percent", "memory_percent", "disk_percent",
        "network_sent_kbps", "network_recv_kbps",
    ) if name in df
]
selected = st.multiselect("Metrics", available, default=available[:3])
if selected:
    st.line_chart(df.set_index("timestamp")[selected])

st.subheader("Detected anomalies")
if events:
    st.dataframe(pd.DataFrame(events), use_container_width=True, hide_index=True)
else:
    st.success("No anomalies recorded in the selected host history.")
st.caption(f"Database: {settings.db_path.resolve()} · Latest sample: {latest['timestamp']}")
