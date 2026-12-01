"""Figure builders for PUTTLE. Every figure works for any game in games.py."""
import plotly.graph_objects as go

import core

BLUE, ORANGE, GREEN, GOLD = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
SERIES_COLORS = [BLUE, ORANGE, GREEN, GOLD]   # fixed order: first series is always blue
SESSION_COLOR = "#000000"
TRAIL_COLORS = {5: BLUE, 20: ORANGE}
GRID = "#e6e6e6"
REF = dict(color="#888", dash="dash", width=1)
# Fixed order for players, so a player keeps their color however many are shown.
PLAYER_COLORS = [BLUE, ORANGE, GREEN, GOLD, "#8a5cd1", "#e87ba4", "#5a6b7b", "#a0522d"]


def _layout(fig, height, x_title, y_title, legend_y=-0.3):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=x_title,
                      yaxis_title=y_title, legend=dict(orientation="h", y=legend_y),
                      plot_bgcolor="white", hovermode="closest")
    fig.update_xaxes(showgrid=False, linecolor="#999")
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def _direction(game):
    return "lower is better" if game.lower_is_better else "higher is better"


def _reference_lines(fig, game, horizontal=True):
    add = fig.add_hline if horizontal else fig.add_vline
    pos = "bottom right" if horizontal else "top right"
    add(game.perfect, line=REF, annotation_text=f"Perfect {game.perfect}", annotation_position=pos)
    if game.good is not None:
        add(game.good, line=dict(color=GREEN, dash="dot", width=1.5),
            annotation_text=f"Good {game.good}", annotation_position=pos)


def _x(p, axis):
    return p["Session"] if axis == "Session" else p["Date"]


def _round_axis(fig, p, axis):
    if axis == "Session":
        fig.update_xaxes(dtick=1 if len(p) <= 20 else None)


def score_figure(game, p, axis="Session"):
    """Each round's score, trailing averages, best so far, and the reference lines."""
    x = _x(p, axis)
    scores = p["Score"]
    when = p["Date"].dt.strftime("%b %d, %Y")
    fig = go.Figure()
    fig.add_scatter(x=x, y=scores, mode="markers", name="Round",
                    marker=dict(color=SESSION_COLOR, size=8, line=dict(color="white", width=2)),
                    customdata=list(zip(p["Session"], when)),
                    hovertemplate="Round %{customdata[0]} · %{customdata[1]}<br>Score %{y:.0f}<extra></extra>")
    for n, color in TRAIL_COLORS.items():
        if len(p) > 1:
            fig.add_scatter(x=x, y=core.trailing(scores, n), mode="lines", name=f"Last {n} avg",
                            line=dict(color=color, width=2), hovertemplate=f"Last {n} avg %{{y:.1f}}<extra></extra>")
    fig.add_scatter(x=x, y=core.best_so_far(game, scores), mode="lines", name="Best so far",
                    line=dict(color=GREEN, width=2, shape="hv"), hovertemplate="Best so far %{y:.0f}<extra></extra>")
    _reference_lines(fig, game)
    _layout(fig, 340, "Round" if axis == "Session" else "Date", f"Score ({_direction(game)})")
    _round_axis(fig, p, axis)
    return fig


def _ramp(n):
    """n blues from pale (oldest) to dark (newest). One hue, so order reads as time."""
    start, end = (0xb7, 0xd3, 0xf2), (0x0b, 0x2f, 0x5e)
    if n == 1:
        return [BLUE]
    return ["#%02x%02x%02x" % tuple(round(a + (b - a) * i / (n - 1)) for a, b in zip(start, end)) for i in range(n)]


def cdf_figure(game, groups, recent):
    """Share of rounds at or below each score."""
    fig = go.Figure()
    hover = "%{y:.0f}% of rounds at or below %{x:.0f}"
    for (label, scores), color in zip(groups, _ramp(len(groups))):
        x, y = core.ecdf(scores)
        fig.add_scatter(x=x, y=y * 100, mode="lines", name=label, line=dict(color=color, width=2, shape="hv"),
                        hovertemplate=f"{label}<br>{hover}<extra></extra>")
    label, scores = recent
    x, y = core.ecdf(scores)
    if len(x):
        fig.add_scatter(x=x, y=y * 100, mode="lines+markers", name=label,
                        line=dict(color=ORANGE, width=2.5, shape="hv"), marker=dict(color=ORANGE, size=8),
                        hovertemplate=f"{label}<br>{hover}<extra></extra>")
    _reference_lines(fig, game, horizontal=False)
    fig.add_hline(y=50, line=dict(color="#bbb", width=1))
    _layout(fig, 340, "Score", "Rounds at or below (%)")
    fig.update_yaxes(range=[0, 102], ticksuffix="%")
    return fig


def station_figure(game, recent, overall, recent_n, show_rate=False):
    """Average value or success rate by distance, one color per series, recent vs all rounds."""
    fig = go.Figure()
    col = "Rate" if show_rate else "Value"
    for (series, _), color in zip(game.series, SERIES_COLORS):
        for frame, label, dash, width in ((overall, "all rounds", "dot", 1.5), (recent, f"last {recent_n}", "solid", 2)):
            sub = frame[frame["Series"] == series]
            y = sub[col] * 100 if show_rate else sub[col]
            name = f"{series} · {label}" if len(game.series) > 1 else label.capitalize()
            fig.add_scatter(x=sub["Distance"], y=y, mode="lines+markers", name=name,
                            line=dict(color=color, dash=dash, width=width),
                            marker=dict(color=color, size=8 if dash == "solid" else 6,
                                        symbol="circle" if dash == "solid" else "circle-open"),
                            customdata=sub["Rounds"],
                            hovertemplate=f"{series}, {game.place('%{x}')} ({label})<br>"
                                          + ("%{y:.0f}%" if show_rate else "%{y:.2f}") + "<br>%{customdata} rounds<extra></extra>")
    if show_rate:
        _layout(fig, 340, game.axis_title, f"{game.rate_label} (%)")
        fig.update_yaxes(range=[0, 105], ticksuffix="%")
    else:
        _layout(fig, 340, game.axis_title, f"Average {game.value_label.lower()}")
        fig.add_hline(y=game.vmin if game.lower_is_better else game.vmax, line=REF)
    fig.update_xaxes(tickvals=list(game.distances))
    return fig


def group_figure(game, p, axis="Session"):
    """Score from each hole (or each distance) every round, with a last-5 average."""
    x = _x(p, axis)
    fig = go.Figure()
    groups = core.group_totals(game, p)
    for (label, series, _), color in zip(groups, SERIES_COLORS + ["#8a5cd1", "#5a6b7b"]):
        fig.add_scatter(x=x, y=series, mode="markers", name=label, legendgroup=label,
                        marker=dict(color=color, size=7, opacity=0.45),
                        hovertemplate=f"{label}: %{{y:.0f}}<extra></extra>")
        if len(p) > 1:
            fig.add_scatter(x=x, y=core.trailing(series, 5), mode="lines", name=f"{label} · last 5 avg",
                            legendgroup=label, showlegend=False, line=dict(color=color, width=2),
                            hovertemplate=f"{label} last 5 avg %{{y:.1f}}<extra></extra>")
    perfects = {g[2] for g in groups}
    if len(perfects) == 1:
        fig.add_hline(y=perfects.pop(), line=REF, annotation_text="Perfect", annotation_position="bottom right")
    _layout(fig, 340, "Round" if axis == "Session" else "Date", f"Score ({_direction(game)})")
    _round_axis(fig, p, axis)
    return fig


def extra_figure(game, p, series, label, maximum, axis="Session"):
    """The second headline number each round (e.g. clean sections), with a last-5 average."""
    x = _x(p, axis)
    fig = go.Figure()
    fig.add_scatter(x=x, y=series, mode="markers", name="Round", marker=dict(color=SESSION_COLOR, size=8),
                    hovertemplate=f"{label}: %{{y:.0f}} of {maximum}<extra></extra>")
    if len(p) > 1:
        fig.add_scatter(x=x, y=core.trailing(series, 5), mode="lines", name="Last 5 avg",
                        line=dict(color=BLUE, width=2), hovertemplate="Last 5 avg %{y:.1f}<extra></extra>")
    fig.add_hline(maximum, line=REF, annotation_text=f"Perfect {maximum}", annotation_position="bottom right")
    _layout(fig, 340, "Round" if axis == "Session" else "Date", f"{label} (higher is better)")
    fig.update_yaxes(range=[-0.3, maximum + 0.5])
    _round_axis(fig, p, axis)
    return fig


def heatmap_figure(game, p, last=30):
    """Value at every station for each recent round. Darker is a bigger number."""
    q = p.tail(last)
    z = q[game.stations].T.to_numpy()
    y = [game.station_label(s) for s in game.stations]
    x = [f"#{s}" for s in q["Session"]]
    dates = q["Date"].dt.strftime("%b %d").tolist()
    custom = [dates for _ in y]
    top = max(game.vmin + 3, float(q[game.stations].max().max())) if game.lower_is_better else game.vmax
    fig = go.Figure(go.Heatmap(
        z=z, x=x, y=y, customdata=custom, zmin=game.vmin, zmax=top, xgap=2, ygap=2,
        colorscale=[[0, "#eaf2fc"], [0.33, "#9cc3ef"], [0.66, BLUE], [1, "#0b2f5e"]],
        colorbar=dict(title=game.value_label.split(" (")[0], thickness=12),
        hovertemplate="Round %{x} · %{customdata}<br>%{y}: %{z}<extra></extra>"))
    fig.update_layout(height=max(220, 26 * len(y) + 60), margin=dict(l=10, r=10, t=10, b=10),
                      plot_bgcolor="white", xaxis_title="Round", yaxis=dict(autorange="reversed"))
    return fig


def players_figure(game, df, names):
    """Everyone's last-5 average by date."""
    fig = go.Figure()
    for i, name in enumerate(names):
        p = core.player(df, name)
        color = PLAYER_COLORS[i % len(PLAYER_COLORS)]
        fig.add_scatter(x=p["Date"], y=p["Score"], mode="markers", name=f"{name} · round",
                        marker=dict(color=color, size=6, opacity=0.4), legendgroup=name, showlegend=False,
                        hovertemplate=f"{name}<br>%{{x|%b %d, %Y}}<br>Score %{{y:.0f}}<extra></extra>")
        fig.add_scatter(x=p["Date"], y=core.trailing(p["Score"], 5), mode="lines+markers", name=name,
                        line=dict(color=color, width=2), marker=dict(color=color, size=5), legendgroup=name,
                        hovertemplate=f"{name}<br>Last 5 avg %{{y:.1f}}<extra></extra>")
    _reference_lines(fig, game)
    return _layout(fig, 380, "Date", f"Score ({_direction(game)})")
