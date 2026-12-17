import plotly.graph_objects as go
import streamlit as st

from .filters import MAG, DEPTH


def show(figure, height):
    kind = figure.data[0].type
    margins = {
        "bar": dict(l=30, b=42),
        "scattergl": dict(l=55, b=90),
        "pie": dict(l=0, b=62),
        "scattermap": dict(l=0, b=50),
    }
    figure.update_layout(
        height=height, margin=dict(r=8, t=12, **margins[kind]),
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(color="#36506A", family="Arial", size=12),
        legend=dict(orientation="h", y=-0.18 if kind == "scattergl" else -0.04, x=0.5, xanchor="center"),
    )
    st.plotly_chart(figure, theme=None, width="stretch",
                    config={"displaylogo": False, "scrollZoom": False})


def points(events, on_map):
    fig = go.Figure()
    for name, color in MAG.items():
        group = events[events.magnitude_category == name]
        if group.empty:
            continue
        depth = group.depth_km.map(lambda n: f"{n:g} km", na_action="ignore").fillna("Unknown")
        times = group.event_time.dt.strftime("%Y-%m-%d %H:%M:%S UTC").fillna("Unknown")
        common = dict(
            name=name, marker=dict(color=color, opacity=0.8,
                                   size=6 + 2.4 * group.magnitude if on_map else 9),
            customdata=list(zip(group.place.fillna("Unknown"), group.magnitude, depth, times)),
            hovertemplate=("<b>%{customdata[0]}</b><br>Magnitude: %{customdata[1]} · "
                           + name + "<br>Depth: %{customdata[2]}<br>%{customdata[3]}<extra></extra>"),
            mode="markers",
        )
        if on_map:
            fig.add_trace(go.Scattermap(lat=group.latitude, lon=group.longitude, **common))
        else:
            fig.add_trace(go.Scattergl(x=group.depth_km, y=group.magnitude, **common))
    if on_map:
        fig.update_layout(map=dict(style="carto-positron", zoom=0.1, center=dict(lat=10, lon=0)))
    else:
        fig.update_xaxes(title="Depth (km)", gridcolor="#EDF2F6")
        fig.update_yaxes(title="Magnitude", gridcolor="#EDF2F6")
    return fig


def distribution(series, palette, donut=False):
    counts = series.value_counts().reindex(palette, fill_value=0)
    if donut:
        return go.Figure(go.Pie(
            labels=counts.index, values=counts, marker_colors=list(palette.values()),
            hole=0.64, sort=False, textinfo="percent", textposition="inside",
            hovertemplate="%{label}: %{value:,} events (%{percent})<extra></extra>",
        )).update_layout(annotations=[dict(text=f"<b>{counts.sum():,}</b>", showarrow=False,
                                           font_size=20)])
    fig = go.Figure(go.Bar(
        x=counts.index, y=counts, marker_color=list(palette.values()), width=0.56,
        text=counts, textposition="outside", cliponaxis=False,
        hovertemplate="%{x}: %{y:,} events<extra></extra>",
    ))
    fig.update_xaxes(tickfont_size=11, automargin=True)
    fig.update_yaxes(automargin=True, minallowed=0, range=[0, max(1, counts.max() * 1.25)], gridcolor="#EDF2F6", tickformat=",d", dtick=1 if counts.max() < 6 else None)
    return fig


def render_charts(events):
    left, right = st.columns([2, 1])
    with left.container(border=True, key="panel_map"):
        st.subheader("Earthquake Epicenter Map")
        valid = events.latitude.between(-90, 90) & events.longitude.between(-180, 180)
        if valid.any():
            show(points(events[valid], True), 505)
        if not valid.all():
            st.caption(f"{(~valid).sum():,} events without valid coordinates omitted.")
    with right.container(border=True, key="panel_mag"):
        st.subheader("Magnitude Distribution")
        show(distribution(events.magnitude_category, MAG), 188)
    with right.container(border=True, key="panel_depth"):
        st.subheader("Depth Distribution")
        show(distribution(events.depth_category, DEPTH, True), 220)
    with st.container(border=True, key="panel_scatter"):
        st.subheader("Magnitude vs Depth")
        known = events.dropna(subset=["depth_km"])
        if known.empty:
            st.info("No depth measurements available.")
        else:
            show(points(known, False), 340)
