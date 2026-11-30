# PUTTLE

PUTTLE is a set of putting games you can log, track and play with others. It started as a way for a dad and his daughters to keep putting together after they leave for college. Everyone plays the same game wherever they are, logs the round, and sees how they stack up.

Run `./start.command`, or double-click it in Finder. The first run sets up Python and the packages in requirements.txt, then starts the app at http://localhost:8501. Later runs start right away.

## Games

Pick the game in the sidebar. Each game keeps its own scores.

**Indoor ladder.** A 9 ft strip with a big hole and a small hole. At each foot from 1 to 9, hole out on the big hole, then on the small hole. The score is the total strokes: 18 holes, 90 feet, perfect 18. Lower is better.

**Outdoor 200.** Four balls each from 5, 10, 15 and 20 feet. Every make scores its distance in feet. Perfect is 200, and 100 is a good round. Higher is better.

To add a game, add a `Game` to `GAMES` in `games.py`. A game is a grid with one row per distance and one column per hole (or a single "Made" column). It also sets what you enter at each station, its limits, whether a station scores 1 or its distance, and whether lower or higher is better.

## Logging a round

Open "Log a round". Pick your name, or choose "New player..." to add one. Every station starts at its usual value, so you only change the ones that differ. The score updates as you type. Press Save round.

## The plots

Progress shows one player at a time. Pick the player in the sidebar.

- **Score by round.** Each round, the average of the last 5 and last 20 rounds, and the best score so far, against the perfect score and any "good" benchmark.
- **Score distribution (CDF).** The share of rounds at or below each score. There is one curve per calendar month with at least 3 rounds, plus the last 10 rounds. Improvement moves the curves left in a lower-is-better game and right in a higher-is-better game.
- **By distance.** The average entry, or the success rate, at each distance. Success means holing out on the first putt in the ladder and the share of balls made in Outdoor 200. Recent rounds are compared with all rounds.
- **By hole or by distance.** The score from each hole (ladder) or each distance (Outdoor 200), round by round.
- **Every station.** A heatmap of the last 30 rounds.

Players has a leaderboard and everyone's last-5 average over time. History lists every round, can delete a mistaken one, and downloads the game's scores as a CSV.

## Where scores are saved

Each game has its own file, `data/<game id>.csv`, with one row per round. A row holds the name, the date, the time the round was entered, the score, the value at each station and any notes.

Without a GitHub token, the copy on your laptop saves to those files directly. Commit and push them like any other file.

With a token, every save is committed to the file in the GitHub repo. This is how the hosted copy on Streamlit Community Cloud keeps its data, because that server's disk is wiped on every restart. It is also what lets everyone play from their own phone or laptop. Make a fine-grained token on GitHub that covers only this repo and has Contents read and write. Then put it in `.streamlit/secrets.toml` on your laptop, which git ignores, and in the app's Secrets on Streamlit Cloud:

```toml
[github]
token = "github_pat_..."
repo = "sct-type/puttle"
branch = "main"
folder = "data"
```

With the token set on both, the laptop and the hosted app read and write the same files. Run `git pull` before you edit code locally, so your copy of `data/` is up to date.

A hosted copy with no token is read-only.

## Who is who

On your laptop, pick your name from the list. Spell it the same way every time, because the name is how rounds are tied to a player.

On the hosted app, make the app private in its sharing settings and invite each player by email. Then add a `[players]` table to the app's Secrets with one line per email:

```toml
[players]
"steve@example.com" = "Steve Thompson"
```

A signed-in player's name is filled in and locked, and they can delete only their own rounds. Anyone whose email is not in the table picks a name from the list.
