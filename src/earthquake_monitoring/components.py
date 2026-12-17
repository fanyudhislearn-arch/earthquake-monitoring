import pandas as pd
import streamlit as st

from .database import load_data

COLUMNS = {
    "id": "ID", "event_time": "Event Time (UTC)", "place": "Location",
    "magnitude": "Magnitude", "magnitude_category": "Magnitude Category",
    "depth_km": "Depth (km)", "depth_category": "Depth Category",
    "latitude": "Latitude", "longitude": "Longitude", "tsunami": "Tsunami Flag",
    "event_type": "Event Type",
}


def header():
    st.html("""<style>
    .stMainBlockContainer {padding-top:4rem; max-width:1650px}
    [class*="st-key-panel_"], [data-testid="stMetric"] {background:white}
    .stMain h1 {font-size:clamp(1.55rem,3vw,2.1rem)}
    .stMain h3 {font-size:1.08rem}
    [data-testid="stMetricValue"] {font-weight:650}
    </style>""")
    title, action = st.columns([4, 1], vertical_alignment="center")
    title.title("Global Earthquake Monitoring", anchor=False)
    title.caption("USGS earthquake catalog · On-demand PySpark batches in Google Colab")
    if action.button("Refresh Data", type="primary", icon=":material/refresh:"):
        load_data.clear()


def timestamp(value):
    return "Unavailable" if pd.isna(value) else value.strftime("%d %b %Y, %H:%M:%S UTC")


def status(events, magnitude):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.badge("Connected at last read", color="green", icon=":material/database:")
        st.caption(f"Last update · {timestamp(magnitude.generated_at.max())}")
        st.caption(f"Latest event in scope · {timestamp(events.event_time.max())}")


def metrics(events):
    values = [len(events), events.magnitude.mean(), events.magnitude.max(), events.tsunami.eq(1).sum()]
    labels = ["Total Events", "Average Magnitude", "Maximum Magnitude", "Tsunami Flag"]
    icons = ["public", "show_chart", "trending_up", "waves"]
    for col, label, icon, value in zip(st.columns(4), labels, icons, values):
        col.metric(f":primary[:material/{icon}:] {label}",
                   f"{value:,.2f}" if "Magnitude" in label else f"{value:,}", border=True)
    st.caption("Tsunami Flag counts records marked 1. It does not confirm a tsunami or an official warning.")


def tables(events, magnitude, depth):
    with st.container(border=True, key="panel_data"):
        records, mags, depths = st.tabs(["Earthquake Records", "Magnitude Summary", "Depth Summary"])
        with records:
            detail = events[list(COLUMNS)].rename(columns=COLUMNS)
            detail["Event Time (UTC)"] = events.event_time.dt.strftime("%Y-%m-%d %H:%M:%S")
            st.dataframe(detail, hide_index=True, width="stretch")
            st.download_button("Download CSV", detail.to_csv(index=False).encode("utf-8-sig"),
                               "earthquakes.csv", "text/csv", disabled=detail.empty, on_click="ignore")
        for tab, frame in [(mags, magnitude), (depths, depth)]:
            with tab:
                st.caption("Latest PySpark batch before dashboard filters, regardless of data scope.")
                if frame.empty:
                    st.info("No summary available.")
                else:
                    labels = {key: key.replace("_", " ").title() for key in frame}
                    labels["generated_at"] = "Generated At (UTC)"
                    summary = frame.assign(generated_at=frame.generated_at.dt.strftime("%Y-%m-%d %H:%M:%S"))
                    st.dataframe(summary.rename(columns=labels), hide_index=True, width="stretch")
