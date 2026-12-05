# ATP Top 100 Stats

Open `index.html` in a browser (all the site files must be in the same folder).

## How the data stays up to date

- `update_rankings.py` downloads the current ATP top 100 (rank, name, country, birth date) from
  Tennis Abstract and rewrites `players.js`. It needs only Python 3, no installs.
- Ranking points come from ESPN's public rankings feed (not an officially documented one).
  If it can't be read or is for a different week, the Action's log says `POINTS NOT UPDATED`
  and everything else still updates. Points already saved for the same ranking date are kept;
  otherwise they show as "-".
- `player-details.json` holds each player's height, hand and backhand. These don't change,
  so they only need adding once: by hand, or automatically for new players (see below).
- `.github/workflows/update-rankings.yml` runs the script every Thursday at noon Eastern time and
  commits any changes to `players.js`, `player-details.json`, `grand-slams.js`, `masters.js`,
  `open-era.js`, `finals.js` and `history.js`. You can also run it from the repo's **Actions** tab ("Run workflow").
- A successful (green) run doesn't mean everything updated. Expand the **Refresh players.js**
  step in the run's log and look for `NOT UPDATED`.

## Grand Slam winners tab (automatic)

The same weekly run also refreshes `grand-slams.js`. It reads Wikipedia's year-by-year table of
Grand Slam champions, counts each player's titles per tournament, and keeps only players who
are still ranked and have no "retired" date on their Wikipedia page. A new champion or a
retirement is picked up on the next run, so there is nothing to edit by hand.

Safety: if the table can't be read, a count disagrees with Wikipedia's own "(n/total)" figure,
or a player's titles would go down, the script leaves `grand-slams.js` as it was and prints
`GRAND SLAMS NOT UPDATED` plus the reason in the Action's log. Wikipedia can take a few days to
record a new title, so the tab may lag a Slam by up to a week.

## Open Era tabs (automatic)

The second row of tabs reads `open-era.js`: weeks at No. 1 for every player who has held it, and
every men's singles Grand Slam champion since April 1968, both from Wikipedia. The weekly run
refreshes it. If a page can't be read, or titles or weeks would go down, the file is kept as it
was and the Action's log says `OPEN ERA NOT UPDATED`.

Height, handedness and backhand of retired No. 1 players and title leaders are kept by hand in
`no1-details.json`.

## Olympic champions and ATP Finals tabs (automatic)

These two Open Era tabs read `finals.js`: champion and finalist of the men's singles at every
Olympics since 1988 and every ATP Finals since 1970, from Wikipedia. The weekly run refreshes it.
If a page can't be read, or either list would get shorter, the file is kept as it was and the
Action's log says `FINALS NOT UPDATED`.

## Career Slams tab (automatic)

Lists who has achieved a Career Grand Slam (all four majors), a Career Golden Slam (plus Olympic
singles gold) and a Career Super Slam (plus the ATP Finals), counting Open Era men's singles only.
There is no data file of its own: the page works it out from `open-era.js` and `finals.js`.

## Year-end No. 1, Title leaders and Davis Cup tabs (automatic)

These Open Era tabs read `history.js`, from Wikipedia: the year-end No. 1 of every season since
1973, every man with 25 or more Open Era singles titles, and the Davis Cup finals since 1968.
The weekly run refreshes it. If a page can't be read, a list would get shorter or titles would go
down, the file is kept as it was and the Action's log says `HISTORY NOT UPDATED`.

## Masters 1000 tab (automatic)

The weekly run also refreshes `masters.js`: the singles champions of the current year's nine
Masters 1000 tournaments, read from Wikipedia's page for that season (e.g. "2026 ATP Masters 1000
tournaments"), shown three per line in calendar order. Tournaments not played yet show "To be
played", and on 1 January the tab switches to the new year by itself once Wikipedia has its page.

Safety: if the table can't be read, a champion looks odd, or the count would go down within a
season, the script keeps `masters.js` as it was and prints `MASTERS NOT UPDATED` plus the reason.

## One-time setup (GitHub Pages)

1. Create a GitHub repository and upload everything in this folder (including `.github`).
2. Settings > Pages > "Deploy from a branch" > `main` / root.
3. Settings > Actions > General > Workflow permissions > "Read and write permissions".

## When a new player enters the top 100

Nothing to do. The script looks the player up on Wikipedia (height, hand, backhand) and saves
them in `player-details.json`, marked `"auto"`, so the stats include them straight away.

If nothing usable is found (new players sometimes have no height listed), they still appear in
the Top 100 tab (with "-" for the missing details) and the By country tab, but are left out of
the other stats based on those details. The lookup is retried every week, and the workflow log
names them. You can fill one in by hand:

    "New Player": { "height": 185, "hand": "R", "backhand": "2H" }

Automatic entries come from Wikipedia and could occasionally be wrong; the Action's log lists
each one so you can double-check if you like.

## Run it yourself

    python3 update_rankings.py
