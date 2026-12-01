"""PUTTLE: putting games you can log, track and play with others."""
import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

import core
import plots
from games import GAMES
from storage import GitHubStore, LocalStore, ReadOnlyStore, StoreError

st.set_page_config(page_title="PUTTLE", layout="wide")

HERE = Path(__file__).parent
DATA_DIR = HERE / "data"
TZ = ZoneInfo("America/Los_Angeles")
# Set by start.command. Without a GitHub token, a local copy saves to data/ and a hosted copy is read-only.
LOCAL = os.environ.get("PUTTLE_LOCAL") == "1"
NEW_PLAYER = "New player..."
CHART = {"displayModeBar": False}

st.markdown("""<style>
.block-container {padding-top: 2.2rem; padding-bottom: 1rem;}
h1 {padding-bottom: 0; letter-spacing: 0.08em;}
[data-testid="stMetricValue"] {font-size: 1.9rem;}
[data-testid="stVerticalBlock"] {gap: 0.6rem;}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------ storage
def get_store():
    """Built on every run, so a change to the app's secrets takes effect without a reboot."""
    try:
        gh = dict(st.secrets.get("github", {}))
    except Exception:
        gh = {}
    if gh.get("token") and gh.get("repo"):
        return GitHubStore(gh["token"], gh["repo"], gh.get("folder", "data"), gh.get("branch", "main"))
    return LocalStore(DATA_DIR) if LOCAL else ReadOnlyStore(DATA_DIR)


@st.cache_data(ttl=60, show_spinner="Loading scores...")
def load_text(kind, filename):
    return get_store().read(filename)


store = get_store()


def signed_in_player():
    """The player name for the signed-in viewer, from [players] in secrets (email = "Name").

    Only a private app on Streamlit Community Cloud has a signed-in viewer. Locally this is None
    and anyone can pick any name.
    """
    try:
        email = st.user.get("email") or ""
        players = {str(k).strip().lower(): str(v).strip() for k, v in dict(st.secrets.get("players", {})).items()}
    except Exception:
        return None
    return players.get(email.strip().lower()) if email and email != "test@example.com" else None


# A personal link like ...streamlit.app/?me=Ella also fixes the name, so nobody logs for someone else by mistake.
me = signed_in_player() or (st.query_params.get("me") or "").strip() or None
if me:
    st.session_state.setdefault("player", me)

# ------------------------------------------------------------------ sidebar: game and player
with st.sidebar:
    st.header("Game")
    game_id = st.radio("Game", list(GAMES), format_func=lambda g: GAMES[g].name, label_visibility="collapsed")
game = GAMES[game_id]
filename = f"{game.id}.csv"

try:
    df = core.parse(game, load_text(store.kind, filename))
except Exception as exc:  # a bad token or a broken file should say so, not crash
    st.error(f"Could not load scores. {exc}")
    st.stop()

names = sorted(df["Name"].dropna().unique().tolist(), key=str.lower)
all_names = st.session_state.setdefault("known_names", [])
for n in names:
    if n not in all_names:
        all_names.append(n)
if st.session_state.get("player") is None and len(df):
    st.session_state["player"] = df["Name"].iloc[-1]

with st.sidebar:
    st.header("Player")
    if names:
        current = st.session_state.get("player")
        st.session_state["player"] = st.selectbox("Show progress for", names,
                                                  index=names.index(current) if current in names else 0)
    else:
        st.caption("No rounds of this game yet.")
    if st.button("Refresh scores"):
        load_text.clear()
        st.rerun()
    st.caption(store.describe())

st.title("PUTTLE")
st.markdown(f"**{game.name}.** {game.blurb}")


def save(change, message):
    try:
        store.update(filename, change, message)
    except StoreError as exc:
        st.error(str(exc))
        return False
    load_text.clear()
    return True


tab_log, tab_progress, tab_players, tab_history = st.tabs(["Log a round", "Progress", "Players", "History"])

# ------------------------------------------------------------------ log a round
with tab_log:
    version = st.session_state.setdefault("grid_version", 0)
    if "flash" in st.session_state:
        kind, text = st.session_state.pop("flash")
        (st.success if kind == "ok" else st.info)(text)
        if kind == "ok" and st.session_state.pop("pb", False):
            st.balloons()

    c1, c2, c3 = st.columns([2, 1, 3])
    if me:
        who = me
        c1.text_input("Name", value=me, disabled=True, help="Set by your personal link or sign-in.")
    else:
        # No default: everyone picks their own name each visit, so a round never lands on whoever played last.
        options = sorted(set(names) | set(all_names), key=str.lower) + [NEW_PLAYER]
        who = c1.selectbox("Name", options, index=None, placeholder="Pick your name",
                           key="who") or ""
        if who == NEW_PLAYER:
            who = c1.text_input("New player name").strip()
    played = c2.date_input("Date", value=datetime.now(TZ).date(), format="MM/DD/YYYY")
    notes = c3.text_input("Notes (optional)", placeholder="Where, which putter, how it felt")

    start = "1" if game.vdefault == 1 else str(game.vdefault)
    where = "station" if game.unit == "ft" else game.unit.lower()
    st.markdown(f"**{game.value_label} at each {where}.** Every {where} starts at {start}. Change the ones that differ.")
    grid = pd.DataFrame({game.axis_name: list(game.distances),
                         **{label: [game.vdefault] * len(game.distances) for label, _ in game.series}})
    left, right = st.columns([2, 3])
    with left:
        edited = st.data_editor(
            grid, key=f"grid_{game.id}_{version}", hide_index=True, width="stretch",
            height=35 * (len(game.distances) + 1) + 3, num_rows="fixed",
            column_config={game.axis_name: st.column_config.NumberColumn(disabled=True, format=game.axis_format),
                           **{label: st.column_config.NumberColumn(
                               game.value_label if len(game.series) == 1 else label,
                               min_value=game.vmin, max_value=game.vmax, step=1, required=True)
                              for label, _ in game.series}})
    values = {}
    for _, r in edited.iterrows():
        for label, prefix in game.series:
            v = r[label]
            values[f"{prefix}{int(r[game.axis_name])}"] = None if pd.isna(v) else int(v)
    complete = all(v is not None and game.vmin <= v <= game.vmax for v in values.values())
    score = core.score_of(game, values) if complete else None
    ex, ex_label, ex_max = core.extra(game, pd.DataFrame([values])) if complete else (None, None, None)

    with right:
        m1, m2, m3 = st.columns(3)
        m1.metric("Score", score if score is not None else "n/a")
        if score is not None:
            gap = score - game.perfect
            m2.metric("To perfect", f"{gap:+d}" if gap else "Perfect")
            m3.metric(ex_label, f"{int(ex.iloc[0])} of {ex_max}")
        if who in names and score is not None:
            p = core.player(df, who)
            st.caption(f"{who}: best {core.best(game, p['Score']):.0f}, last 5 average {p['Score'].tail(5).mean():.1f}.")
        save_clicked = st.button(f"Save round as {who}" if who else "Save round", type="primary", disabled=store.kind == "read-only", width="stretch")
        if store.kind == "read-only":
            st.caption(store.describe())

    if save_clicked:
        if not who:
            st.error("Pick your name first.")
        elif not complete:
            st.error(f"Every station needs a value from {game.vmin} to {game.vmax}.")
        else:
            row = core.make_row(game, who, played, datetime.now(TZ).replace(tzinfo=None), values, notes)
            message = f"{game.name}: {who} {played:%Y-%m-%d} score {row['Score']}"
            if save(lambda text: core.to_csv(game, core.append(game, core.parse(game, text), row)), message):
                prior = core.player(df, who)["Score"] if who in names else pd.Series(dtype=float)
                is_pb = len(prior) > 0 and core.beats(game, row["Score"], core.best(game, prior))
                st.session_state["pb"] = is_pb
                st.session_state["flash"] = ("ok", f"Saved {who}, {game.name}, {played:%b %d}: {row['Score']}."
                                             + (" New personal best." if is_pb else ""))
                st.session_state["player"] = who
                if who not in all_names:
                    all_names.append(who)
                st.session_state["grid_version"] += 1
                st.rerun()

# ------------------------------------------------------------------ progress
with tab_progress:
    name = st.session_state.get("player")
    if not name or name not in names:
        st.info(f"Log a round of {game.name} to see progress.")
    else:
        p = core.player(df, name)
        s = core.summary(game, p)
        cols = st.columns(6)
        cols[0].metric("Last", f"{s['last']:.0f}")
        cols[1].metric("Best", f"{s['best']:.0f}")
        delta = s["avg5"] - s["avg_all"] if s["sessions"] > 5 else None
        cols[2].metric("Last 5 avg", f"{s['avg5']:.1f}", f"{delta:+.1f} vs all" if delta is not None else None,
                       delta_color="inverse" if game.lower_is_better else "normal")
        cols[3].metric("All-time avg", f"{s['avg_all']:.1f}")
        cols[4].metric(f"{s['extra_label']}, last 5", f"{s['extra5']:.0f} / {s['extra_max']}",
                       help=f"Averaged over the last 5 rounds. Best round: {s['extra_best']:.0f}.")
        cols[5].metric("Rounds", f"{s['sessions']}")

        left, right = st.columns([3, 2], gap="medium")
        with left:
            h, ctl = st.columns([1, 1])
            h.markdown("**Score by round**")
            axis = ctl.radio("Plot by", ["Session", "Date"], horizontal=True, label_visibility="collapsed",
                             format_func=lambda a: "Round" if a == "Session" else a)
            st.plotly_chart(plots.score_figure(game, p, axis), key="score", config=CHART)
            st.caption("Dots are rounds. Lines: last 5 avg, last 20 avg, best so far.")
        with right:
            st.markdown("**Score distribution (CDF)**")
            groups, recent = core.cdf_groups(p, 10)
            st.plotly_chart(plots.cdf_figure(game, groups, recent), key="cdf", config=CHART)
            direction = "left" if game.lower_is_better else "right"
            st.caption(f"Share of rounds at or below each score. One curve per month with 3+ rounds, pale to dark "
                       f"by age. Orange is the last 10. Curves moving {direction} means you are improving. "
                       "A curve crosses 50% at that month's median.")

        left, right = st.columns(2, gap="medium")
        with left:
            h, ctl = st.columns([1, 1])
            h.markdown(f"**By {game.axis_name.lower()}**")
            view = ctl.radio("Show", [f"Avg {game.value_label.split(' (')[0].lower()}", game.rate_label],
                             horizontal=True, label_visibility="collapsed")
            recent_n = min(10, len(p))
            st.plotly_chart(plots.station_figure(game, core.by_station(game, p, recent_n), core.by_station(game, p),
                                                 recent_n, show_rate=view == game.rate_label),
                            key="stations", config=CHART)
            st.caption(f"Solid: last {recent_n} rounds. Dotted: all rounds.")
        with right:
            if game.group_by is None:
                ex, ex_label, ex_max = core.extra(game, p)
                st.markdown(f"**{ex_label} by round**")
                st.plotly_chart(plots.extra_figure(game, p, ex, ex_label, ex_max, axis), key="groups", config=CHART)
            else:
                st.markdown("**By hole**" if game.group_by == "series" else "**Points by distance**")
                st.plotly_chart(plots.group_figure(game, p, axis), key="groups", config=CHART)
            st.caption("Each round, with the last 5 average as a line.")

        st.markdown("**Every station, round by round**")
        st.plotly_chart(plots.heatmap_figure(game, p, 30), key="heat", config=CHART)
        st.caption(f"Last 30 rounds. Darker is more {game.value_label.split(' (')[0].lower()}. "
                   "Rows run in the order you play them.")

# ------------------------------------------------------------------ players
with tab_players:
    board = core.leaderboard(game, df)
    if board.empty:
        st.info(f"No rounds of {game.name} yet.")
    else:
        st.dataframe(board, hide_index=True, width="stretch")
        if len(names) > 1:
            st.plotly_chart(plots.players_figure(game, df, names), key="players", config=CHART)
            st.caption("Lines are each player's last 5 average. Faint dots are single rounds.")

# ------------------------------------------------------------------ history
with tab_history:
    name = st.session_state.get("player")
    if not name or name not in names:
        st.info(f"No rounds of {game.name} yet.")
    else:
        p = core.player(df, name)
        table = p[["Session", "Date", "Score"] + game.stations + ["Notes"]].copy()
        table["Date"] = table["Date"].dt.strftime("%m/%d/%Y")
        table = table.rename(columns={"Session": "Round", **{s: game.station_label(s) for s in game.stations}})
        st.dataframe(table.iloc[::-1], hide_index=True, width="stretch")
        st.download_button(f"Download all {game.name} scores (CSV)", core.to_csv(game, df),
                           file_name=f"puttle-{game.id}.csv", mime="text/csv")

        can_delete = not me or me == name
        if not can_delete:
            st.caption(f"Signed in as {me}. You can delete only your own rounds.")
        else:
            with st.expander("Delete a round"):
                labels = [f"#{r.Session} · {r.Date:%m/%d/%Y} · {int(r.Score)}" for r in p.itertuples()][::-1]
                pick = st.selectbox("Round", labels)
                sure = st.checkbox("Yes, delete it")
                if st.button("Delete", disabled=not sure or store.kind == "read-only"):
                    target = p.iloc[len(p) - 1 - labels.index(pick)]
                    stamp = target["Entered"]

                    def drop(text, name=name, stamp=stamp):
                        full = core.parse(game, text)
                        return core.to_csv(game, full[~((full["Name"] == name) & (full["Entered"] == stamp))])

                    if save(drop, f"{game.name}: delete {name} {target['Date']:%Y-%m-%d} score {int(target['Score'])}"):
                        st.session_state["flash"] = ("info", f"Deleted {pick}.")
                        st.rerun()
