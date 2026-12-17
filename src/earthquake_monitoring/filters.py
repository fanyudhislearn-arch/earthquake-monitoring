import streamlit as st

MAG = dict(Minor="#22C55E", Light="#EAB308", Moderate="#F97316", Strong="#EF4444")
DEPTH = dict(Shallow="#38BDF8", Intermediate="#2563EB", Deep="#1E3A8A", Unknown="#94A3B8")


def reset():
    st.session_state.update(
        scope="Latest Batch", minimum=0.0, magnitudes=list(MAG),
        depths=st.session_state.get("depth_options", list(DEPTH)), location="",
    )


def select_scope():
    st.sidebar.subheader(":material/tune: Filters")
    return st.sidebar.radio("Data Scope", ["Latest Batch", "All History"], key="scope")


def filter_events(events, minimum, magnitudes, depths, location):
    mask = (events.magnitude.ge(minimum) & events.magnitude_category.isin(magnitudes)
            & events.depth_category.isin(depths))
    if location.strip():
        mask &= events.place.astype("string").str.contains(
            location.strip(), case=False, regex=False, na=False
        )
    return events.loc[mask]


def sidebar(events):
    options = list(DEPTH)
    if not events.depth_category.eq("Unknown").any():
        options.remove("Unknown")
    previous = st.session_state.get("depth_options")
    if previous and previous != options:
        chosen = st.session_state.get("depths", previous)
        st.session_state.depths = options if set(chosen) == set(previous) else [
            item for item in chosen if item in options
        ]
    st.session_state.depth_options = options
    with st.sidebar:
        st.session_state.setdefault("magnitudes", list(MAG))
        st.session_state.setdefault("depths", options)
        minimum = st.slider("Minimum Magnitude", 0.0, 10.0, step=0.5, key="minimum")
        mags = st.multiselect("Magnitude Category", list(MAG), key="magnitudes")
        depths = st.multiselect("Depth Category", options, key="depths")
        location = st.text_input("Search Location", placeholder="City or region", key="location")
        st.button("Reset Filters", icon=":material/restart_alt:", on_click=reset, width="stretch")
        result = filter_events(events, minimum, mags, depths, location)
        st.caption(f"Showing {len(result):,} of {len(events):,} events in this scope")
    return result
