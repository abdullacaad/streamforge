"""Streamlit dark-console UI over explicitly simulated StreamForge data."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from services.dashboard import data

st.set_page_config(
    page_title="StreamForge Event Console",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp { background: #090d16; color: #e6edf7; }
    [data-testid="stSidebar"] { background: #101827; }
    .block-container { padding-top: 1.6rem; }
    div[data-testid="stMetric"] {
      background: linear-gradient(145deg, #151f31, #101827);
      border: 1px solid #27364c; border-radius: 12px; padding: 14px;
    }
    div[data-testid="stDataFrame"] { border: 1px solid #27364c; border-radius: 10px; }
    .sim-banner {
      border: 1px solid #b7791f; background: #2a2112; color: #ffd58a;
      padding: 10px 14px; border-radius: 9px; margin: 8px 0 18px 0;
      font-size: 0.9rem;
    }
    .section-kicker { color: #7f9dbd; font-size: .75rem; letter-spacing: .12em; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("◈ StreamForge / Event Console")
st.caption("Event-driven order platform · operational overview")
st.markdown(
    '<div class="sim-banner"><b>SIMULATED DATA</b> — illustrative values only. '
    "This console is not connected to Kafka/Redpanda, the API, worker, or Prometheus.</div>",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### CONSOLE FILTERS")
    environment = st.selectbox("Environment", ["all", *data.ENVIRONMENTS], index=0)
    status = st.selectbox("Status", ["all", *data.STATUSES], index=0)
    st.divider()
    st.caption("Data source: deterministic in-process sample dataset")
    st.caption("Refresh the page to regenerate DLQ first-seen timestamps.")

funnel = data.get_order_funnel(environment)
topic_rows = data.get_topics(environment)
dlq_rows = data.get_dlq_entries(environment)
worker_rows = data.get_worker_health(environment)

if status != "all":
    topic_rows = data.filter_rows(topic_rows, status=status)
    worker_rows = data.filter_rows(worker_rows, status=status)
    dlq_status = "open" if status == "degraded" else ("resolved" if status == "healthy" else "all")
    dlq_rows = data.get_dlq_entries(environment, dlq_status)

st.markdown('<div class="section-kicker">01 / ORDER LIFECYCLE</div>', unsafe_allow_html=True)
st.subheader("Order funnel")
cols = st.columns(4)
for col, item in zip(cols, funnel, strict=False):
    col.metric(item["stage"].upper(), f"{item['orders']:,}")
st.caption("Counts are simulated stage totals, not a measured conversion cohort.")

st.markdown("---")
left, right = st.columns([1.35, 1], gap="large")
with left:
    st.markdown('<div class="section-kicker">02 / BROKER FLOW</div>', unsafe_allow_html=True)
    st.subheader("Topic throughput & consumer lag")
    if topic_rows:
        st.dataframe(pd.DataFrame(topic_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No topics match the selected filters.")
with right:
    st.markdown('<div class="section-kicker">03 / WORKER STATUS</div>', unsafe_allow_html=True)
    st.subheader("Worker health")
    if worker_rows:
        st.dataframe(pd.DataFrame(worker_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No workers match the selected filters.")

st.markdown("---")
st.markdown('<div class="section-kicker">04 / FAILURE HANDLING</div>', unsafe_allow_html=True)
st.subheader("Dead-letter queue")
if dlq_rows:
    st.dataframe(pd.DataFrame(dlq_rows), use_container_width=True, hide_index=True)
else:
    st.success("No simulated DLQ entries match the selected filters.")

st.caption(
    "Demo console only · no replay controls are exposed · do not use these sample values "
    "for incident response or capacity decisions."
)
