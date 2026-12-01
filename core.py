"""Scores, parsing and summary math for PUTTLE.

Nothing in here calls Streamlit, so it is easy to test on its own. Every
function takes the Game it works on (see games.py).
"""
import io

import pandas as pd

BASE = ["Name", "Date", "Entered", "Score"]


def columns(game):
    return BASE + game.stations + ["Notes"]


def empty_frame(game):
    return pd.DataFrame(columns=columns(game))


def score_of(game, values):
    """values: dict or row with one entry per station."""
    return sum(values[s] * game.weight(s) for s in game.stations)


def parse(game, text):
    """Read a game's scores CSV into a clean DataFrame sorted by play order."""
    if not text or not text.strip():
        return empty_frame(game)
    df = pd.read_csv(io.StringIO(text), dtype={"Name": "string", "Notes": "string"})
    df = df.rename(columns={"Total": "Score"})
    for col in columns(game):
        if col not in df.columns:
            df[col] = pd.NA
    df = df[columns(game)].copy()
    df["Name"] = df["Name"].astype("string").str.strip()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Entered"] = pd.to_datetime(df["Entered"], errors="coerce")
    for col in game.stations + ["Score"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Name", "Date"])
    df = df[df["Name"] != ""]
    complete = df[game.stations].notna().all(axis=1)
    df.loc[complete, "Score"] = score_of(game, df.loc[complete])
    return df.sort_values(["Date", "Entered"]).reset_index(drop=True)


def to_csv(game, df):
    out = df[columns(game)].copy()
    out["Date"] = out["Date"].dt.strftime("%Y-%m-%d")
    out["Entered"] = out["Entered"].dt.strftime("%Y-%m-%d %H:%M:%S")
    for col in game.stations + ["Score"]:
        out[col] = out[col].astype("Int64")
    return out.to_csv(index=False, lineterminator="\n")


def make_row(game, name, date, entered, values, notes=""):
    """values: dict station -> number entered."""
    bad = [s for s in game.stations
           if not isinstance(values.get(s), (int, float)) or not game.vmin <= values[s] <= game.vmax]
    if bad:
        raise ValueError(f"Each station needs a value from {game.vmin} to {game.vmax}. Check "
                         + ", ".join(game.station_label(s) for s in bad) + ".")
    row = {"Name": name.strip(), "Date": pd.Timestamp(date), "Entered": pd.Timestamp(entered),
           "Notes": (notes or "").strip()}
    row.update({s: int(values[s]) for s in game.stations})
    row["Score"] = score_of(game, row)
    return row


def append(game, df, row):
    new = pd.DataFrame([row], columns=columns(game))
    if df.empty:
        return new
    return pd.concat([df, new], ignore_index=True).sort_values(["Date", "Entered"]).reset_index(drop=True)


def player(df, name):
    """One player's rounds in play order, numbered from 1."""
    p = df[df["Name"] == name].reset_index(drop=True)
    p.insert(0, "Session", range(1, len(p) + 1))
    return p


# ------------------------------------------------------------ better / worse

def best(game, scores):
    return scores.min() if game.lower_is_better else scores.max()


def best_so_far(game, scores):
    return scores.cummin() if game.lower_is_better else scores.cummax()


def beats(game, a, b):
    """True if score a is better than score b."""
    return a < b if game.lower_is_better else a > b


# ------------------------------------------------------------ summaries

def station_rate(game, values):
    """Per-station success, 0 to 1: holed in one putt, or the share of balls made."""
    return (values == 1).astype(float) if game.rate == "first" else values / game.balls


def extra(game, p):
    """A second headline number per round.

    first_putt_feet: feet holed on the first putt. makes: balls made.
    Returns (series, label, maximum).
    """
    if game.extra == "clean":
        s = sum((p[c] == 1).astype(int) for c in game.stations)
        return s, "Clean sections", len(game.stations)
    if game.extra == "first_putt_feet":
        s = sum((p[c] == 1) * game.distance(c) for c in game.stations)
        return s, "First-putt feet", sum(game.distance(c) for c in game.stations)
    s = p[game.stations].sum(axis=1)
    return s, "Balls made", game.balls * len(game.stations)


def summary(game, p):
    scores = p["Score"].dropna()
    if scores.empty:
        return {}
    ex, ex_label, ex_max = extra(game, p)
    return {"last": scores.iloc[-1], "best": best(game, scores), "avg5": scores.tail(5).mean(),
            "avg_all": scores.mean(), "sessions": len(scores),
            "extra5": ex.tail(5).mean(), "extra_best": ex.max(),
            "extra_label": ex_label, "extra_max": ex_max}


def trailing(scores, n):
    """Average of the last n rounds at each round (fewer at the start)."""
    return scores.rolling(n, min_periods=1).mean()


def by_station(game, p, last=None):
    """Mean value and success rate per distance and series. Long frame."""
    rows = p.tail(last) if last else p
    out = []
    for code in game.stations:
        vals = rows[code].dropna()
        out.append({"Distance": game.distance(code), "Series": game.series_of(code),
                    "Value": vals.mean() if len(vals) else None,
                    "Rate": station_rate(game, vals).mean() if len(vals) else None, "Rounds": len(vals)})
    return pd.DataFrame(out)


def group_totals(game, p):
    """Score contribution per group each round: per hole, or per distance.

    Returns a list of (label, series, perfect for that group).
    """
    groups = []
    if game.group_by is None:
        return groups
    if game.group_by == "series":
        for label, prefix in game.series:
            cols = [f"{prefix}{d}" for d in game.distances]
            perfect = sum(game.weight(c) * (game.vmin if game.lower_is_better else game.vmax) for c in cols)
            groups.append((label, sum(p[c] * game.weight(c) for c in cols), perfect))
    else:
        for d in game.distances:
            cols = [f"{prefix}{d}" for _, prefix in game.series]
            perfect = sum(game.weight(c) * (game.vmin if game.lower_is_better else game.vmax) for c in cols)
            groups.append((f"{d} ft", sum(p[c] * game.weight(c) for c in cols), perfect))
    return groups


def ecdf(scores):
    """(sorted scores, fraction of rounds at or below each score)."""
    x = scores.dropna().sort_values().to_numpy()
    return x, (pd.Series(range(1, len(x) + 1)) / len(x)).to_numpy()


def cdf_groups(p, recent=10):
    """Score samples to compare: one per calendar month (oldest first, 3+ rounds), then the last few rounds."""
    groups = [(m.strftime("%b %Y"), g["Score"]) for m, g in p.groupby(p["Date"].dt.to_period("M"))]
    groups = [(label, s) for label, s in groups if s.notna().sum() >= 3]
    return groups, (f"Last {recent} rounds", p["Score"].tail(recent))


def leaderboard(game, df):
    rows = []
    for name, g in df.groupby("Name"):
        s = g.sort_values(["Date", "Entered"])["Score"].dropna()
        if s.empty:
            continue
        rows.append({"Player": name, "Rounds": len(s), "Best": int(best(game, s)),
                     "Last 5 avg": round(s.tail(5).mean(), 1), "All-time avg": round(s.mean(), 1),
                     "Last played": g["Date"].max().date()})
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(["Last 5 avg", "Best"], ascending=game.lower_is_better)
