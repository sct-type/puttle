"""The PUTTLE games.

Each game is a grid of stations: one row per distance, one column per series
(the hole, or just "Made"). You enter one number per station. Add a game by
adding a Game to GAMES. Its scores go in data/<id>.csv.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Game:
    id: str
    name: str
    blurb: str
    distances: tuple          # feet, in play order
    series: tuple             # ((column label, code prefix), ...) in play order at each distance
    value_label: str          # what you enter at each station
    vmin: int
    vmax: int
    vdefault: int
    weight_by_distance: bool  # True: a station scores value x distance. False: value x 1.
    lower_is_better: bool
    perfect: int
    good: int | None = None   # a benchmark line, if the game has one
    balls: int | None = None  # balls per station, for make-rate games
    rate: str = "first"       # "first": share of stations holed in 1. "fraction": value / balls.
    rate_label: str = "Made on the first putt"
    extra: str = "first_putt_feet"   # second headline number, see core.extra()
    group_by: str = "series"  # subtotal plot splits by "series" or by "distance"

    @property
    def stations(self):
        return [f"{prefix}{d}" for d in self.distances for _, prefix in self.series]

    def distance(self, code):
        return int(code.lstrip("".join(p for _, p in self.series)))

    def series_of(self, code):
        for label, prefix in self.series:
            if code.startswith(prefix) and code[len(prefix):].isdigit():
                return label
        raise KeyError(code)

    def weight(self, code):
        return self.distance(code) if self.weight_by_distance else 1

    def station_label(self, code):
        d = self.distance(code)
        if len(self.series) == 1:
            return f"{d} ft"
        return f"{d} ft {self.series_of(code).split()[0].lower()}"


GAMES = {g.id: g for g in (
    Game(
        id="ladder9",
        name="Indoor ladder",
        blurb="A 9 ft strip with a big hole and a small hole. At each foot from 1 to 9, hole out on the big hole, "
              "then on the small hole. The score is the total strokes: 18 holes, 90 feet, perfect 18. Lower is better.",
        distances=tuple(range(1, 10)),
        series=(("Big hole", "B"), ("Small hole", "S")),
        value_label="Strokes", vmin=1, vmax=30, vdefault=1,
        weight_by_distance=False, lower_is_better=True, perfect=18,
        rate="first", rate_label="Made on the first putt", extra="first_putt_feet", group_by="series",
    ),
    Game(
        id="outdoor200",
        name="Outdoor 200",
        blurb="Four balls each from 5, 10, 15 and 20 feet. Every make scores its distance in feet. "
              "Perfect is 200, and 100 is a good round. Higher is better.",
        distances=(5, 10, 15, 20),
        series=(("Made", "M"),),
        value_label="Made (of 4)", vmin=0, vmax=4, vdefault=0,
        weight_by_distance=True, lower_is_better=False, perfect=200, good=100, balls=4,
        rate="fraction", rate_label="Make rate", extra="makes", group_by="distance",
    ),
)}
