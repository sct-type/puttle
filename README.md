# PUTTLE

PUTTLE is a set of putting games you can log, track and play with others. It started as a way for a dad and his daughters to keep putting together after they leave for college. Everyone plays the same game wherever they are, logs the round, and sees how they stack up.

Run `./start.command`, or double-click it in Finder. The first run sets up Python and the packages in requirements.txt, then starts the app at http://localhost:8501. Later runs start right away.

## Games

Pick the game in the sidebar. Each game keeps its own scores.

**Indoor ladder.** A 9 ft strip with a big hole and a small hole. At each foot from 1 to 9, hole out on the big hole, then on the small hole. The score is the total strokes: 18 holes, 90 feet, perfect 18. Lower is better.

**Outdoor 200.** Four balls each from 5, 10, 15 and 20 feet. Every make scores its distance in feet. Perfect is 200, and 100 is a good round. Higher is better.

**Hallway maze.** One loop of the office hallway maze: 8 straight sections. In each section, count your strokes plus 1 penalty stroke every time the ball hits a wall. Perfect is 8. Lower is better.

To add a game, add a `Game` to `GAMES` in `games.py`. A game is a grid with one row per distance (or numbered section) and one column per hole (or a single column). It also sets what you enter at each station, its limits, whether a station scores 1 or its distance, and whether lower or higher is better.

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

The name box starts empty on every visit, so each player picks their own name and a round never lands on whoever played last. The Save button shows the name it will save under.

Give each player a personal link with their name on the end, like `https://puttle.streamlit.app/?me=Ella`. Opened from that link, the app fills in the name and locks it. Bookmark it, or add it to the phone's home screen. Use the name exactly as it appears in the scores.

On the hosted app, make the app private in its sharing settings and invite each player by email, so only invited people can open it. If Streamlit passes the signed-in email to the app, a `[players]` table in the app's Secrets maps emails to names in the same way:

```toml
[players]
"steve@example.com" = "Steve Thompson"
```

A player whose name is fixed, by link or by sign-in, can delete only their own rounds. Every save is also a commit in the GitHub repo, so a round logged by mistake can always be found and fixed.
