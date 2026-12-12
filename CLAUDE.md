# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

There is no build step, package manager, linter or test suite. The site is plain HTML/CSS/JS served by GitHub Pages from the root of `main`; open `index.html` in a browser to view it.

```
python3 update_rankings.py                                   # full refresh of the data files (network)
python3 update_rankings.py --html page.html                  # use a saved Tennis Abstract page for the ranking
python3 update_rankings.py --html page.html --no-lookup      # offline
```

The script uses only the Python standard library. `--no-lookup` skips ESPN and Wikipedia, but still rewrites `players.js`, with every `points` value set to `null`. Don't commit that output.

To preview over HTTP, use the `site` configuration in `.claude/launch.json` (port 8765).

At the time of writing, `python` works on the owner's Windows machine (`python3` may not), but HTTPS requests from it fail with `CERTIFICATE_VERIFY_FAILED`, so the script can't fetch anything there. To test a parser, download the pages with `curl` and call its function on the saved files. The real test of a script change is running the workflow from the repo's Actions tab.

## Architecture

Two halves that only meet through generated data files:

1. `update_rankings.py` runs in GitHub Actions (`.github/workflows/update-rankings.yml`, Thursdays at noon America/New_York, or manually) and writes the data files, which a bot commits to `main`. Pull before editing.
2. `index.html` loads those files with `<script>` tags as global constants, then `app.js` renders each tab from them. There is no `fetch`, so the page also works from disk.

| Data file | Global(s) | Sources |
|---|---|---|
| `players.js` | `PLAYERS`, `LAST_UPDATED` | Tennis Abstract (ranking), ESPN (points), `player-details.json` |
| `grand-slams.js` | `GRAND_SLAM_WINNERS` (active players, with current rank) | Wikipedia, Tennis Abstract |
| `masters.js` | `MASTERS_YEAR`, `MASTERS_1000` | Wikipedia, Tennis Abstract |
| `titles-year.js` | `TITLES_YEAR`, `YEAR_TITLE_LEADERS` | Wikipedia (season page), Tennis Abstract |
| `open-era.js` | `NO1_WEEKS`, `SLAM_CHAMPIONS` | Wikipedia, `no1-details.json`, `player-details.json` |
| `finals.js` | `OLYMPIC_FINALS`, `ATP_FINALS` | Wikipedia |
| `history.js` | `YEAR_END_NO1`, `TITLE_LEADERS`, `DAVIS_CUP_FINALS` | Wikipedia, `no1-details.json`, `player-details.json` |

`player-details.json` and `no1-details.json` (retired world No. 1s and title leaders) are the hand-editable inputs. The script also appends new top-100 players to `player-details.json`, marked `"auto"`. Keep retired players in `no1-details.json`: the spelling fallback matches on last name plus first initial, so extra names in `player-details.json` could be matched to a current player.

### Things that span several files

- **A new data file** must be added to both the `git status` and `git add` lists in the workflow, or its updates are silently discarded. It also needs a `<script>` tag before `app.js`.
- **A new tab** needs a `<button data-tab>` and a matching `<section id>` in `index.html` (the "Current" or "Open Era" row), plus a render function listed in the startup array at the bottom of `app.js`.
- **A new country code** needs entries in both `COUNTRY_NAMES` and `FLAG_CODES` in `app.js`. For Open Era champions, also add the Wikipedia flag name to `FLAG_NAMES` in the script (`FINALS_FLAG_NAMES` for the Olympics and ATP Finals, `HISTORY_FLAG_NAMES` for `history.js`).
- **Generated files are read back by the script** with regexes (`read_old_points`, `read_old_slam_totals`, `read_old_masters`, `read_old_year_titles`, `update_open_era`, `update_finals`, `update_history`). Changing an output format means updating the matching reader.
- **Player names differ between sources.** Display names come from `player-details.json` (with `aliases`); anything matching against an outside source should try both that name and the source's spelling.

### Failure behavior

Only a bad top-100 scrape fails the run. Points, Grand Slams, Masters, this year's titles, Open Era, finals and history each catch their own errors, keep or blank the old data, and print `... NOT UPDATED`, so a green workflow run does not mean everything updated. Check the "Refresh players.js" step's log.

The updaters also refuse to write data that went backwards (fewer titles, champions or weeks). Preserve that guard when changing them.

## External sources

- ESPN's rankings feed is undocumented. Requests to it use a generic User-Agent.
- Wikipedia rate-limits rapid one-per-player requests (HTTP 429). Batch titles when looking up many at once.
