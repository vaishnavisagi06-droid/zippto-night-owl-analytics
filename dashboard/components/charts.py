from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go

NAVY = "#e6edf1"
TEAL = "#a8c8b0"
BLUE = "#87afbe"
AMBER = "#cfad77"
RED = "#d8837d"
MUTED = "#85949e"
GRID = "#2b3740"


def polish(fig, height=370, legend=True):
    fig.update_layout(
        template="plotly_dark", height=height, margin=dict(l=12, r=12, t=54, b=12),
        font=dict(family="Inter, ui-sans-serif, system-ui, sans-serif", color=NAVY, size=12),
        title=dict(font=dict(size=16, color=NAVY), x=0.02, xanchor="left"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(color="#aab5bc")) if legend else None,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#111920",
    )
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    fig.update_yaxes(showgrid=True, gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    return fig


def daypart_bar(values, value_col, title, y_title, color_map=None):
    fig = px.bar(values, x="daypart", y=value_col, color="daypart", color_discrete_map=color_map or {"night": TEAL, "day": BLUE},
                 title=title, hover_data={value_col: ":,.2f"})
    fig.update_layout(showlegend=False, xaxis_title="", yaxis_title=y_title)
    return polish(fig)


def experiment_effect_chart(data, metric, title, y_title, percentage=False):
    fig = go.Figure()
    for label, color, value_col in [("Control", MUTED, "control"), ("Free delivery", TEAL, "treatment")]:
        values = data[value_col]
        fig.add_trace(go.Bar(name=label, x=data["metric_label"], y=values, marker_color=color,
                             hovertemplate=f"%{{x}}<br>{label}: %{{y:.4f}}<extra></extra>"))
    fig.update_layout(title=title, barmode="group", yaxis_title=y_title)
    return polish(fig)

