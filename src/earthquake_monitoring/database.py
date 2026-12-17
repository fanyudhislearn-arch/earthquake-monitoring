import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

EVENTS = """
SELECT id, event_time, place, magnitude, magnitude_category, depth_km,
       depth_category, latitude, longitude, tsunami, event_type, updated_at
FROM public.earthquakes_clean
"""
LATEST = """
WHERE updated_at = (SELECT MAX(generated_at) FROM public.earthquakes_summary)
"""
MAGNITUDES = """
SELECT magnitude_category, total_events, average_magnitude, maximum_magnitude,
       average_depth_km, generated_at
FROM public.earthquakes_summary
"""
DEPTHS = """
SELECT depth_category, total_events, average_magnitude, generated_at
FROM public.earthquakes_depth_summary
"""


class MissingSecret(Exception):
    pass


@st.cache_resource
def engine():
    try:
        url = make_url(st.secrets["NEON_DATABASE_URL"])
    except (FileNotFoundError, KeyError) as exc:
        raise MissingSecret from exc
    return create_engine(
        url.set(drivername="postgresql+psycopg2"),
        connect_args={"connect_timeout": 10},
        pool_pre_ping=True,
        hide_parameters=True,
    )


@st.cache_data(ttl=60, show_spinner=False)
def load_data(scope):
    """Read all three tables from one consistent PostgreSQL snapshot."""
    query = EVENTS + (LATEST if scope == "Latest Batch" else "")
    with engine().connect() as conn:
        conn.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)
        events, magnitude, depth = [
            pd.read_sql_query(text(sql), conn) for sql in (query, MAGNITUDES, DEPTHS)
        ]
    for frame, columns in [(events, ("event_time", "updated_at")),
                           (magnitude, ("generated_at",)), (depth, ("generated_at",))]:
        for column in columns:
            frame[column] = pd.to_datetime(frame[column], errors="coerce", utc=True)
    for column in ("magnitude", "depth_km", "latitude", "longitude"):
        events[column] = pd.to_numeric(events[column], errors="coerce")
    events["depth_category"] = events.depth_category.fillna("Unknown")
    return events.sort_values("event_time", ascending=False), magnitude, depth
