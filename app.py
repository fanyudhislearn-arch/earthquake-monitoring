import streamlit as st

from earthquake_monitoring import components
from earthquake_monitoring.charts import render_charts
from earthquake_monitoring.database import MissingSecret, load_data
from earthquake_monitoring.filters import select_scope, sidebar

st.set_page_config(page_title="Global Earthquake Monitoring", layout="wide")
components.header()
scope = select_scope()
try:
    with st.spinner("Reading earthquake data…"):
        events, magnitude, depth = load_data(scope)
except MissingSecret:
    st.warning("Database not configured. Add NEON_DATABASE_URL to Streamlit Secrets and restart the app.")
    st.stop()
except Exception:
    st.error("Database read failed. Check the connection, access permissions and table schema, then refresh.")
    st.stop()

components.status(events, magnitude)
filtered = sidebar(events)
if events.empty:
    st.info("No records in this scope. Check the latest batch or select All History.")
elif filtered.empty:
    st.info("No events match these filters. Adjust your selection or reset filters.")
else:
    components.metrics(filtered)
    render_charts(filtered)
components.tables(filtered, magnitude, depth)
