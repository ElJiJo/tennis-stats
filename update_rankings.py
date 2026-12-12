#!/usr/bin/env python3
"""
Refreshes players.js with the current ATP top 100.

  rank / name / country / birth date -> scraped from Tennis Abstract (updated weekly)
  ranking points         -> ESPN's public rankings feed
  height / hand / backhand -> read from player-details.json (these never change)

It also refreshes grand-slams.js (active Grand Slam winners and their titles) from
Wikipedia's year-by-year table of Grand Slam champions; see update_grand_slams() below.
And masters.js (this year's Masters 1000 champions) from Wikipedia's page for the season;
see update_masters() below.
And titles-year.js (this year's singles titles per player); see update_year_titles() below.
And open-era.js (weeks at No. 1, Slam champions since 1968); see update_open_era() below.
And finals.js (Olympic and ATP Finals singles finals); see update_finals() below.
And history.js (year-end No. 1s, title leaders, Davis Cup finals); see update_history() below.

If a player in the new top 100 is not in player-details.json, the script looks
them up on Wikipedia and saves the result there (entries marked "auto"). If
nothing is found, they still appear in the rankings but are left out of the
stats, and the lookup is retried on the next run.

Usage:
  python3 update_rankings.py                 # download and update
  python3 update_rankings.py --html page.html  # use a saved page (for testing)

Only uses the Python standard library.
"""
import argparse
import datetime
import html
import json
import re
import sys
import time
import unicodedata
from html.parser import HTMLParser
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://www.tennisabstract.com/reports/atpRankings.html"
HERE = Path(__file__).parent


def normalize(name):
    """'Félix Auger-Aliassime' -> 'felixaugeraliassime' (for matching names)."""
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", name.lower())


def spelling_variant(name, details, used):
    """Same last name + same first letter as exactly one known player not yet matched
    (e.g. 'Alexander Shevchenko' vs 'Aleksandr Shevchenko')."""
    parts = normalize(name.split()[-1]), normalize(name)[:1]
    candidates = [n for n in details
                  if n not in used and normalize(n.split()[-1]) == parts[0] and normalize(n)[:1] == parts[1]]
    return candidates[0] if len(candidates) == 1 else None


def download(url, agent="tennis-stats-site/1.0 (https://github.com/ElJiJo/tennis-stats; personal hobby project)"):
    req = urllib.request.Request(url, headers={"User-Agent": agent})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


# ---------- Automatic lookup of new players (Wikipedia) ----------

WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_HEADERS = {"User-Agent": "tennis-stats-site/1.0 (https://github.com/ElJiJo/tennis-stats; personal hobby project)"}


def wiki_get_json(params):
    """Calls the Wikipedia API and returns parsed JSON."""
    url = WIKI_API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    req = urllib.request.Request(url, headers=WIKI_HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def infobox_field(wikitext, field):
    """Returns the raw text of one infobox field, e.g. '| plays = Right-handed ...'."""
    m = re.search(r"^\s*\|\s*" + field + r"\s*=\s*(.*?)\s*(?=^\s*\|\s*\w+\s*=|\n\}\}|\Z)",
                  wikitext, re.S | re.M | re.I)
    return m.group(1) if m else ""


def parse_infobox(wikitext):
    """Extracts (height_cm, hand, backhand) from a tennis infobox, or None if incomplete."""
    if "infobox tennis biography" not in wikitext.lower():
        return None

    # Reject obviously wrong people (e.g. a retired player with the same name).
    born = re.search(r"(\d{4})", infobox_field(wikitext, "birth_date"))
    if born and int(born.group(1)) < 1982:
        return None

    plays = infobox_field(wikitext, "plays").lower()
    hand = "L" if "left" in plays else "R" if "right" in plays else None
    backhand = "1H" if "one-hand" in plays or "one hand" in plays else \
               "2H" if "two-hand" in plays or "two hand" in plays else None

    h = infobox_field(wikitext, "height")
    height = None
    if (m := re.search(r"(\d)\.(\d{2})\s*\|?\s*m\b", h)) or (m := re.search(r"m\s*=\s*(\d)\.(\d{2})", h)):
        height = int(m.group(1)) * 100 + int(m.group(2))             # 1.88 m
    elif m := re.search(r"(\d{3})\s*\|?\s*cm", h):
        height = int(m.group(1))                                      # 188 cm
    elif m := re.search(r"ft\s*=\s*(\d)\D+in\s*=\s*(\d+)", h) or \
              re.search(r"(\d)\s*(?:ft|'|\|ft)\D{0,4}(\d{1,2})\s*(?:in|\"|\|in)", h):
        height = round((int(m.group(1)) * 12 + int(m.group(2))) * 2.54)  # 6 ft 2 in

    if not (height and 160 <= height <= 215 and hand and backhand):
        return None
    return height, hand, backhand


def lookup_new_player(name):
    """Tries to find a player's details on Wikipedia. Returns a dict or None. Never raises."""
    try:
        found = wiki_get_json({"action": "query", "list": "search", "srlimit": 4,
                               "srsearch": f"{name} tennis player"})
        last = normalize(name.split()[-1])
        for hit in found["query"]["search"]:
            title = hit["title"]
            if last not in normalize(title):          # the page must be about this name
                continue
            page = wiki_get_json({"action": "query", "prop": "revisions", "rvprop": "content",
                                  "rvslots": "main", "titles": title})
            wikitext = page["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]
            parsed = parse_infobox(wikitext)
            if parsed:
                height, hand, backhand = parsed
                return {"height": height, "hand": hand, "backhand": backhand,
                        "auto": f"wikipedia: {title}"}
            time.sleep(1)
    except Exception as e:                            # network error, odd page format, ...
        print(f"  (lookup failed for {name}: {e})")
    return None


def parse_rankings(page):
    """Returns (list of {rank, name, country, born}, last_update_string)."""
    text = re.sub(r"<[^>]+>", " ", page)          # drop tags
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)

    # A row looks like:  1 Alexander Zverev GER 1997-04-20
    row = re.compile(r"(?<!\d)(\d{1,3}) ([^\d]+?) ([A-Z]{3}) (\d{4}-\d{2}-\d{2})")
    rows = {}
    for m in row.finditer(text):
        rank = int(m.group(1))
        if 1 <= rank <= 100 and rank not in rows:
            rows[rank] = {"rank": rank, "name": m.group(2).strip(), "country": m.group(3),
                          "born": m.group(4)}

    updated = re.search(r"Last update:\s*(\d{4}-\d{2}-\d{2})", text)
    return [rows[r] for r in sorted(rows)], (updated.group(1) if updated else "unknown")


# ---------- Ranking points (ESPN's public rankings feed) ----------
# Tennis Abstract has no points column, so they come from a second source.

POINTS_URL = "https://site.api.espn.com/apis/site/v2/sports/tennis/atp/rankings"


def match_points(ranking, entries):
    """{player name: points} for the players found in the feed. Returns {} if the feed
    looks like a different week (fewer than 90 players with the same rank)."""
    by_name = {normalize(e["athlete"]["displayName"]): e for e in entries}
    by_rank = {e["current"]: e for e in entries}
    points, same_rank = {}, 0
    for p in ranking:
        # The two sources can spell a name differently, so try ours and Tennis Abstract's
        # (e.g. 'Daniel Merida' vs 'Daniel Merida Aguilar').
        entry = by_name.get(normalize(p["name"])) or by_name.get(normalize(p["source_name"]))
        if not entry:                       # e.g. 'Coleman Wong' vs 'Chak Lam Coleman Wong'
            other = by_rank.get(p["rank"])
            if other and normalize(other["athlete"]["displayName"]).endswith(normalize(p["name"].split()[-1])):
                entry = other
        if entry:
            points[p["name"]] = int(entry["points"])
            same_rank += entry["current"] == p["rank"]
    return points if same_rank >= 90 else {}


def read_old_points(updated):
    """Points already saved in players.js, only if they are for the same ranking date."""
    path = HERE / "players.js"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if f'LAST_UPDATED = "{updated}"' not in text:
        return {}
    return {json.loads(m.group(1)): int(m.group(2))
            for m in re.finditer(r'name: ("(?:[^"\\]|\\.)*").*?points: (\d+)', text)}


def ranking_points(ranking, updated):
    """Points for the current ranking. Never raises: missing points show as '-'."""
    try:
        points = match_points(ranking, json.loads(download(POINTS_URL, "tennis-stats-client/1.0"))["rankings"][0]["ranks"])
        if points:
            return points
        print("POINTS NOT UPDATED: the points feed does not match this week's ranking.")
    except Exception as e:
        print(f"POINTS NOT UPDATED ({type(e).__name__}: {e}).")
    return read_old_points(updated)


# ---------- Grand Slam winners (Wikipedia year-by-year table) ----------

SLAM_PAGE = "List of Grand Slam men's singles champions"
SLAM_KEYS = ["ao", "rg", "wim", "uso"]       # Australian Open, Roland Garros, Wimbledon, US Open


class _TableParser(HTMLParser):
    """Collects every <table> of a page as a list of rows, each a list of cell texts."""

    def __init__(self):
        super().__init__()
        self.tables, self._row, self._cell, self._skip = [], None, None, 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self._row = []
            self.tables[-1].append(self._row)
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag in ("sup", "style", "script"):       # footnote marks like [1] are ignored
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = "".join(self._cell).replace("\xa0", " ")
            self._row.append(re.sub(r"\s+", " ", text).strip())
            self._cell = None
        elif tag in ("sup", "style", "script") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._cell is not None and not self._skip:
            self._cell.append(data)


def parse_all_ranked(page):
    """Every ranked player (not only the top 100): {normalized name: (name, country, rank)}."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    text = re.sub(r"\s+", " ", text)
    row = re.compile(r"(?<!\d)(\d{1,4}) ([^\d]+?) ([A-Z]{3}) \d{4}-\d{2}-\d{2}")
    return {normalize(m.group(2)): (m.group(2).strip(), m.group(3), int(m.group(1))) for m in row.finditer(text)}


def parse_slam_table(page_html):
    """Reads the year-by-year champions table. Returns {name: {ao, rg, wim, uso, claimed}} for
    titles won since 2000, where 'claimed' is the career total Wikipedia prints as (n/total).
    Returns None if the table cannot be found."""
    parser = _TableParser()
    parser.feed(page_html)

    best = []
    for table in parser.tables:
        rows = [r for r in table if len(r) >= 5 and re.fullmatch(r"\d{4}", r[0])]
        if len(rows) > len(best):
            best = rows
    if len(best) < 10:
        return None

    wins = {}
    for r in best:
        if int(r[0]) < 2000:
            continue
        for key, cell in zip(SLAM_KEYS, r[1:5]):
            m = re.match(r"(.+?)\s*\((\d+)/(\d+)\)", cell)
            name = (m.group(1) if m else cell).strip(" *†‡")
            if not name:                                  # tournament not played yet this year
                continue
            w = wins.setdefault(name, {"ao": 0, "rg": 0, "wim": 0, "uso": 0, "claimed": 0})
            w[key] += 1
            if m:
                w["claimed"] = max(w["claimed"], int(m.group(3)))
    return wins or None


def is_retired(name):
    """True if the player's Wikipedia infobox has a 'retired' date. Any error -> False."""
    try:
        data = wiki_get_json({"action": "query", "prop": "revisions", "rvprop": "content",
                              "rvslots": "main", "titles": name, "redirects": 1})
        wikitext = data["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]
        value = re.sub(r"<!--.*?-->", "", infobox_field(wikitext, "retired"), flags=re.S)
        return bool(value.strip())
    except Exception as e:
        print(f"  (could not check retirement for {name}: {e})")
        return False


def active_slam_winners(wins, ranked, retired_check=is_retired):
    """Keeps players who are still ranked and not retired. Returns (list, problems)."""
    winners, problems = [], []
    for wiki_name, w in wins.items():
        match = ranked.get(normalize(wiki_name))
        if not match:                                     # not on the ranking list: retired long ago
            continue
        name, country, rank = match
        total = w["ao"] + w["rg"] + w["wim"] + w["uso"]
        if w["claimed"] and w["claimed"] != total:        # self-check against Wikipedia's own count
            problems.append(f"{name}: counted {total} titles but Wikipedia says {w['claimed']}")
        if retired_check(wiki_name):
            print(f"  (excluded {name}: retired)")
            continue
        winners.append({"name": name, "country": country, "rank": rank,
                        "ao": w["ao"], "rg": w["rg"], "wim": w["wim"], "uso": w["uso"]})
    winners.sort(key=lambda p: (-(p["ao"] + p["rg"] + p["wim"] + p["uso"]), p["name"]))
    return winners, problems


def read_old_slam_totals():
    path = HERE / "grand-slams.js"
    if not path.exists():
        return {}
    return {m.group(1): sum(int(x) for x in m.groups()[1:]) for m in re.finditer(
        r'name: "([^"]+)".*?ao: (\d+),\s*rg: (\d+),\s*wim: (\d+),\s*uso: (\d+)',
        path.read_text(encoding="utf-8"))}


def update_grand_slams(ranking_page):
    """Rewrites grand-slams.js. Never raises: on any doubt it keeps the existing file."""
    try:
        data = wiki_get_json({"action": "parse", "page": SLAM_PAGE, "prop": "text", "redirects": 1})
        wins = parse_slam_table(data["parse"]["text"])
        if not wins:
            print("\nGRAND SLAMS NOT UPDATED: could not find the champions table on Wikipedia.")
            return
        winners, problems = active_slam_winners(wins, parse_all_ranked(ranking_page))

        old = read_old_slam_totals()
        for p in winners:                                 # titles can only go up
            total = p["ao"] + p["rg"] + p["wim"] + p["uso"]
            if p["name"] in old and total < old[p["name"]]:
                problems.append(f'{p["name"]}: {total} titles is fewer than the {old[p["name"]]} already saved')
        if not winners:
            problems.append("no active winners found")
        if problems:
            print("\nGRAND SLAMS NOT UPDATED (data looked wrong, grand-slams.js kept as it was):")
            for pr in problems:
                print("  " + pr)
            return

        lines = ["  { name: %s, country: %s, ao: %d, rg: %d, wim: %d, uso: %d, rank: %d },"
                 % (json.dumps(p["name"]), json.dumps(p["country"]), p["ao"], p["rg"], p["wim"], p["uso"], p["rank"])
                 for p in winners]
        (HERE / "grand-slams.js").write_text(
            "// AUTO-GENERATED by update_rankings.py - do not edit by hand.\n"
            "// Active men's singles Grand Slam winners, from Wikipedia's table of Slam champions.\n"
            "// ao = Australian Open, rg = Roland Garros, wim = Wimbledon, uso = US Open.\n\n"
            "const GRAND_SLAM_WINNERS = [\n" + "\n".join(lines) + "\n];\n", encoding="utf-8")
        print("\ngrand-slams.js updated: " + ", ".join(
            f'{p["name"]} ({p["ao"] + p["rg"] + p["wim"] + p["uso"]})' for p in winners))
        for gone in sorted(set(old) - {p["name"] for p in winners}):
            print(f"  (no longer listed: {gone})")
    except Exception as e:
        print(f"\nGRAND SLAMS NOT UPDATED ({type(e).__name__}: {e}); grand-slams.js kept as it was.")


# ---------- Masters 1000 champions of the current year (Wikipedia season page) ----------

# (id, label shown on the site, lowercase words that identify the row on Wikipedia), in calendar order.
MASTERS_EVENTS = [
    ("indian-wells", "Indian Wells", ["indian wells"]),
    ("miami",        "Miami",        ["miami"]),
    ("monte-carlo",  "Monte-Carlo",  ["monte"]),
    ("madrid",       "Madrid",       ["madrid"]),
    ("rome",         "Rome",         ["italian", "rome"]),
    ("canada",       "Canada",       ["canadian", "toronto", "montreal"]),
    ("cincinnati",   "Cincinnati",   ["cincinnati"]),
    ("shanghai",     "Shanghai",     ["shanghai"]),
    ("paris",        "Paris",        ["paris"]),
]


def parse_masters_table(page_html):
    """Reads the 'Singles champions' table of a season page.
    Returns ({event id: (champion, runner-up)}, problems), or (None, problems) if no table is found.
    Events without a champion yet are simply missing from the result."""
    parser = _TableParser()
    parser.feed(page_html)

    rows = []
    for table in parser.tables:
        if any(len(r) >= 3 and "singles champion" in r[1].lower() for r in table):
            rows = [r for r in table if len(r) >= 3]
            break
    if not rows:
        return None, ["could not find the 'Singles champions' table"]

    found, problems = {}, []
    for r in rows:
        label = r[0].lower()
        event = next((e for e in MASTERS_EVENTS if any(k in label for k in e[2])), None)
        champion = r[1].strip(" *†‡")
        runner_up = r[2].strip(" *†‡")
        if not event or champion.lower() in ("", "tbd", "tba", "-", "—", "–") or "singles champion" in champion.lower():
            continue
        if re.search(r"\d", champion) or len(champion) > 40:
            problems.append(f"{event[1]}: strange champion text {champion!r}")
            continue
        if event[0] in found:
            if found[event[0]][0] != champion:        # the same tournament listed twice, disagreeing
                problems.append(f"{event[1]}: listed with two champions ({found[event[0]][0]} / {champion})")
            continue
        found[event[0]] = (champion, runner_up)
    return found, problems


def read_old_masters():
    """(year, number of champions) of the saved masters.js, or (None, 0)."""
    path = HERE / "masters.js"
    if not path.exists():
        return None, 0
    text = path.read_text(encoding="utf-8")
    year = re.search(r"MASTERS_YEAR = (\d{4})", text)
    return (int(year.group(1)) if year else None), len(re.findall(r'champion: "', text))


def update_masters(ranking_page):
    """Rewrites masters.js. Never raises: on any doubt it keeps the existing file."""
    try:
        year = datetime.date.today().year
        data = wiki_get_json({"action": "parse", "page": f"{year} ATP Masters 1000 tournaments",
                              "prop": "text", "redirects": 1})
        found, problems = parse_masters_table(data["parse"]["text"])
        if found is None or problems:
            print("\nMASTERS NOT UPDATED (masters.js kept as it was):")
            for pr in problems:
                print("  " + pr)
            return

        old_year, old_count = read_old_masters()
        if old_year == year and len(found) < old_count:   # champions can't disappear within a season
            print(f"\nMASTERS NOT UPDATED: found {len(found)} champions, fewer than the {old_count} already saved.")
            return

        ranked = parse_all_ranked(ranking_page)           # for spelling and country of each champion
        lines = []
        for event_id, label, _ in MASTERS_EVENTS:
            if event_id not in found:
                lines.append("  { id: %s, tournament: %s, champion: null, country: null, runnerUp: null },"
                             % (json.dumps(event_id), json.dumps(label)))
                continue
            champion, runner_up = found[event_id]
            name, country, _ = ranked.get(normalize(champion), (champion, None, None))
            lines.append("  { id: %s, tournament: %s, champion: %s, country: %s, runnerUp: %s },"
                         % (json.dumps(event_id), json.dumps(label), json.dumps(name),
                            json.dumps(country), json.dumps(runner_up or None)))
        (HERE / "masters.js").write_text(
            "// AUTO-GENERATED by update_rankings.py - do not edit by hand.\n"
            "// Singles champions of this year's nine ATP Masters 1000 tournaments, in calendar order,\n"
            "// from Wikipedia. champion: null means the tournament has not been played yet.\n\n"
            f"const MASTERS_YEAR = {year};\n\n"
            "const MASTERS_1000 = [\n" + "\n".join(lines) + "\n];\n", encoding="utf-8")
        print(f"\nmasters.js updated ({year}): {len(found)} of {len(MASTERS_EVENTS)} champions known.")
    except Exception as e:
        print(f"\nMASTERS NOT UPDATED ({type(e).__name__}: {e}); masters.js kept as it was.")


# ---------- Singles titles of the current year (Wikipedia season page) ----------

# Column groups of the 'titles won by player' table on the season page, in the order shown on the site.
YEAR_TITLE_GROUPS = [("gs", "Grand Slam"), ("finals", "ATP Finals"), ("masters", "ATP 1000"),
                     ("atp500", "ATP 500"), ("atp250", "ATP 250")]


def parse_year_titles(page_html):
    """[{name, country, gs, finals, masters, atp500, atp250, total}] for every man with at least one
    singles title this year, from the 'Total | Player | Grand Slam ... S D X' table of the season page.
    Returns None if the table is not found."""
    for grid in grids(page_html):
        if len(grid) < 3 or [c["text"] for c in grid[0][:2]] != ["Total", "Player"]:
            continue
        head, sub = [c["text"] for c in grid[0]], [c["text"] for c in grid[1]]
        cols = {}
        for key, group in YEAR_TITLE_GROUPS + [("total", "Total")]:
            at = [i for i in range(2, len(head)) if head[i] == group and sub[i] == "S"]
            if len(at) != 1:
                return None
            cols[key] = at[0]
        rows = []
        for r in grid[2:]:
            m = re.fullmatch(r"(.+?)\s*\(([A-Z]{3})\)", r[1]["text"]) if len(r) > cols["total"] else None
            if not m:
                continue
            counts = {k: (int(r[i]["text"]) if r[i]["text"].isdigit() else len(re.findall("●", r[i]["text"])))
                      for k, i in cols.items() if k != "total"}
            total = int(r[cols["total"]]["text"]) if r[cols["total"]]["text"].isdigit() else sum(counts.values())
            if total != sum(counts.values()):
                return None                              # the columns don't add up: misread table
            if total:
                rows.append({"name": clean_name(m.group(1)), "country": m.group(2), **counts, "total": total})
        return rows
    return None


def read_old_year_titles():
    """(year, total titles) of the saved titles-year.js, or (None, 0)."""
    path = HERE / "titles-year.js"
    if not path.exists():
        return None, 0
    text = path.read_text(encoding="utf-8")
    year = re.search(r"TITLES_YEAR = (\d{4})", text)
    return (int(year.group(1)) if year else None), sum(int(n) for n in re.findall(r"total: (\d+)", text))


def update_year_titles(ranking_page):
    """Rewrites titles-year.js. Never raises: on any doubt it keeps the existing file."""
    try:
        year = datetime.date.today().year
        data = wiki_get_json({"action": "parse", "page": f"{year} ATP Tour", "prop": "text", "redirects": 1})
        rows = parse_year_titles(data["parse"]["text"])
        if rows is None:
            print("\nYEAR TITLES NOT UPDATED (titles-year.js kept as it was): could not read the titles table.")
            return
        old_year, old_total = read_old_year_titles()
        new_total = sum(r["total"] for r in rows)
        if old_year == year and new_total < old_total:    # titles can't disappear within a season
            print(f"\nYEAR TITLES NOT UPDATED: found {new_total} titles, fewer than the {old_total} already saved.")
            return

        ranked = parse_all_ranked(ranking_page)           # for spelling of each name
        for r in rows:
            r["name"] = ranked.get(normalize(r["name"]), (r["name"],))[0]
        rows.sort(key=lambda r: (-r["total"], -r["gs"], -r["finals"], -r["masters"], -r["atp500"], r["name"]))
        lines = ["  { name: %s, country: %s, gs: %d, finals: %d, masters: %d, atp500: %d, atp250: %d, total: %d },"
                 % (json.dumps(r["name"], ensure_ascii=False), json.dumps(r["country"]), r["gs"], r["finals"],
                    r["masters"], r["atp500"], r["atp250"], r["total"]) for r in rows]
        (HERE / "titles-year.js").write_text(
            "// AUTO-GENERATED by update_rankings.py - do not edit by hand.\n"
            "// Men's singles titles won so far this year, by player, from Wikipedia's page for the season.\n"
            "// gs = Grand Slam, finals = ATP Finals, masters = ATP 1000, atp500, atp250.\n\n"
            f"const TITLES_YEAR = {year};\n\n"
            "const YEAR_TITLE_LEADERS = [\n" + "\n".join(lines) + "\n];\n", encoding="utf-8")
        print(f"\ntitles-year.js updated ({year}): {new_total} singles titles won by {len(rows)} players.")
    except Exception as e:
        print(f"\nYEAR TITLES NOT UPDATED ({type(e).__name__}: {e}); titles-year.js kept as it was.")


# ---------- Open Era statistics (open-era.js) ----------
# Weeks at No. 1 and every Slam champion since April 1968, both from Wikipedia.

NO1_PAGE = "List of ATP number 1 ranked singles tennis players"

# Flag names used on Wikipedia -> the 3-letter codes the site uses.
FLAG_NAMES = {
    "Argentina": "ARG", "Australia": "AUS", "Austria": "AUT", "Brazil": "BRA", "Chile": "CHI",
    "Croatia": "CRO", "Czechoslovakia": "TCH", "Czech Republic": "CZE", "Ecuador": "ECU",
    "France": "FRA", "Germany": "GER", "West Germany": "FRG", "United Kingdom": "GBR",
    "Great Britain": "GBR", "Italy": "ITA", "Netherlands": "NED", "Romania": "ROU",
    "Russia": "RUS", "Serbia": "SRB", "FR Yugoslavia": "SCG", "Serbia and Montenegro": "SCG",
    "South Africa": "RSA", "Spain": "ESP", "Sweden": "SWE", "Switzerland": "SUI",
    "United States": "USA",
}


class _GridParser(HTMLParser):
    """Like _TableParser, but also keeps each cell's flag and its row/column span."""

    def __init__(self):
        super().__init__()
        self.tables, self._row, self._cell, self._skip = [], None, None, 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self._row = []
            self.tables[-1].append(self._row)
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"text": [], "flag": "", "rows": int(attrs.get("rowspan") or 1),
                          "cols": int(attrs.get("colspan") or 1)}
        elif tag == "img" and self._cell is not None and not self._cell["flag"]:
            self._cell["flag"] = attrs.get("alt") or ""
        elif tag in ("sup", "style", "script"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = "".join(self._cell["text"]).replace("\xa0", " ")
            self._cell["text"] = re.sub(r"\s+", " ", text).strip()
            self._row.append(self._cell)
            self._cell = None
        elif tag in ("sup", "style", "script") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._cell is not None and not self._skip:
            self._cell["text"].append(data)


def grids(page_html):
    """Every table as a plain grid: a cell spanning several rows or columns is repeated."""
    parser = _GridParser()
    parser.feed(page_html)
    result = []
    for table in parser.tables:
        grid, pending = [], {}                      # pending: column -> [cell, rows left]
        for cells in table:
            row, col, queue = [], 0, list(cells)
            while queue or col in pending:
                if col in pending:
                    row.append(pending[col][0])
                    pending[col][1] -= 1
                    if not pending[col][1]:
                        del pending[col]
                    col += 1
                    continue
                cell = queue.pop(0)
                for _ in range(cell["cols"]):
                    row.append(cell)
                    if cell["rows"] > 1:
                        pending[col] = [cell, cell["rows"] - 1]
                    col += 1
            grid.append(row)
        result.append(grid)
    return result


def clean_name(text):
    """'Manuel Orantes (1/1) §' -> 'Manuel Orantes'."""
    return re.sub(r"[*†‡§#]", "", text.split("(")[0]).strip()


def parse_champions(page_html):
    """{year: [ao, rg, wim, uso]}, each a list of (name, country code)."""
    def year_rows(grid):
        return sum(1 for r in grid if len(r) >= 5 and re.match(r"\d{4}", r[0]["text"]))

    years, year = {}, 0
    for r in max(grids(page_html), key=year_rows):
        if len(r) < 5:
            continue
        if m := re.match(r"\d{4}", r[0]["text"]):   # the second 1968 row has no year of its own
            year = int(m.group(0))
        if year < 1968:
            continue
        slams = years.setdefault(year, [[], [], [], []])
        for k, cell in enumerate(r[1:5]):
            # Champions have a flag; notes don't. The 1968 Australian Open was still amateur.
            if not cell["flag"] or (year == 1968 and k == 0):
                continue
            champion = (clean_name(cell["text"]), FLAG_NAMES.get(cell["flag"], cell["flag"]))
            if champion not in slams[k]:
                slams[k].append(champion)
    return years


def parse_no1_weeks(page_html):
    """[(name, country code, total weeks)] from the 'No. | Player | Total' table."""
    tables = grids(page_html)
    country = {}
    for grid in tables:
        for row in grid:
            for cell in row:
                if m := re.match(r"(.+?)\s*\(([A-Z]{3})\)", cell["text"]):
                    country.setdefault(clean_name(m.group(1)), m.group(2))
    for grid in tables:
        if grid and len(grid[0]) == 3 and [c["text"] for c in grid[0][1:]] == ["Player", "Total"]:
            weeks = []
            for row in grid[1:]:
                if len(row) == 3 and (m := re.match(r"\d+", row[2]["text"])):
                    name = clean_name(row[1]["text"])
                    weeks.append((name, country.get(name, ""), int(m.group(0))))
            return weeks
    return []


def no1_details(names):
    """{name: {height, hand, backhand}} for the Open Era player lists. Retired players are kept
    by hand in no1-details.json; newer ones come from player-details.json, then Wikipedia."""
    known = {}
    for filename in ("player-details.json", "no1-details.json"):
        data = json.loads((HERE / filename).read_text(encoding="utf-8"))
        known.update({normalize(name): d for name, d in data.items()})
    return {name: known.get(normalize(name)) or lookup_new_player(name) or {} for name in names}


def update_open_era():
    """Rewrites open-era.js. Never raises: on any doubt it keeps the existing file."""
    try:
        def page(title):
            return wiki_get_json({"action": "parse", "page": title, "prop": "text",
                                  "redirects": 1})["parse"]["text"]

        years = parse_champions(page(SLAM_PAGE))
        weeks = parse_no1_weeks(page(NO1_PAGE))
        titles = sum(len(slam) for slams in years.values() for slam in slams)

        path = HERE / "open-era.js"
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        old_titles = len(re.findall(r'\["', old))
        old_weeks = sum(int(n) for n in re.findall(r"weeks: (\d+)", old))
        new_weeks = sum(w for _, _, w in weeks)
        # Both numbers can only grow, so anything smaller means the page was misread.
        if not weeks or titles < old_titles or new_weeks < old_weeks:
            print(f"\nOPEN ERA NOT UPDATED: read {titles} titles and {new_weeks} weeks, "
                  f"but {old_titles} and {old_weeks} are already saved.")
            return

        def quote(value):
            return json.dumps(value, ensure_ascii=False)

        details = no1_details([n for n, _, _ in weeks])
        week_lines = ["  { name: %s, country: %s, weeks: %d, height: %s, hand: %s, backhand: %s },"
                      % (quote(n), quote(c), w, quote(details[n].get("height")),
                         quote(details[n].get("hand")), quote(details[n].get("backhand")))
                      for n, c, w in weeks]
        champion_lines = []
        for year, slams in sorted(years.items()):
            parts = ", ".join(
                "%s: [%s]" % (key, ", ".join(f"[{quote(n)}, {quote(c)}]" for n, c in slam))
                for key, slam in zip(SLAM_KEYS, slams))
            champion_lines.append(f"  {{ year: {year}, {parts} }},")

        path.write_text(
            "// AUTO-GENERATED by update_rankings.py - do not edit by hand.\n"
            "// Open Era (from April 1968) statistics, from Wikipedia.\n\n"
            "const NO1_WEEKS = [\n" + "\n".join(week_lines) + "\n];\n\n"
            "// Men's singles champions per year. Each Slam is a list of [name, country]:\n"
            "// empty if not held (or not played yet), two entries for the 1977 Australian Open.\n"
            "const SLAM_CHAMPIONS = [\n" + "\n".join(champion_lines) + "\n];\n", encoding="utf-8")
        print(f"\nopen-era.js updated: {len(weeks)} No. 1 players, {titles} Slam titles.")
    except Exception as e:
        print(f"\nOPEN ERA NOT UPDATED ({type(e).__name__}: {e}); open-era.js kept as it was.")


# ---------- Olympic and ATP Finals singles finals (finals.js) ----------
# Champion and finalist of every edition in the Open Era, both from Wikipedia.

OLYMPIC_PAGE = "List of Olympic medalists in tennis"
ATP_FINALS_PAGE = "ATP Finals"

# Countries that appear in these finals, on top of the ones in FLAG_NAMES.
# 'ROC' is how Russian players competed at the 2020 Olympics.
FINALS_FLAG_NAMES = {**FLAG_NAMES, "Belgium": "BEL", "Bulgaria": "BUL", "Greece": "GRE",
                     "Norway": "NOR", "Poland": "POL", "ROC": "RUS"}


def parse_olympic_finals(page_html):
    """[(year, champion, country, finalist, country)] of the men's singles since 1988 (when
    tennis returned to the Games). The page has one medal table under a heading per year."""
    finals = []
    for part in re.split(r'(?=<div class="mw-heading)', page_html):
        heading = re.search(r'<h[2-6][^>]*\bid="(\d{4})"', part)
        if not heading or int(heading.group(1)) < 1988:
            continue
        # A medal cell is 'Name<br>flag Country', so mark the line break before reading it.
        for grid in grids(re.sub(r"<br\s*/?>", "|", part)):
            row = next((r for r in grid if len(r) >= 3 and r[0]["text"] == "Men's singles"), None)
            if not row:
                continue
            medals = [[x.strip() for x in cell["text"].split("|")] for cell in row[1:3]]
            if all(len(m) == 2 and all(m) for m in medals):      # not filled in before the final
                (champion, c1), (finalist, c2) = medals
                finals.append((int(heading.group(1)), clean_name(champion), FINALS_FLAG_NAMES.get(c1, c1),
                               clean_name(finalist), FINALS_FLAG_NAMES.get(c2, c2)))
            break
    return finals


def parse_atp_finals(page_html):
    """[(year, champion, country, finalist, country)] from the first 'Year | Champions |
    Runners-up' table of the page, which is the singles one."""
    for grid in grids(page_html):
        if grid and [c["text"] for c in grid[0][:3]] == ["Year", "Champions", "Runners-up"]:
            return [(int(r[0]["text"][:4]),
                     clean_name(r[1]["text"]), FINALS_FLAG_NAMES.get(r[1]["flag"], r[1]["flag"]),
                     clean_name(r[2]["text"]), FINALS_FLAG_NAMES.get(r[2]["flag"], r[2]["flag"]))
                    for r in grid[1:]
                    # Players have a flag; notes and editions not played yet don't.
                    if len(r) >= 3 and re.match(r"\d{4}", r[0]["text"]) and r[1]["flag"] and r[2]["flag"]]
    return []


def update_finals():
    """Rewrites finals.js. Never raises: on any doubt it keeps the existing file."""
    try:
        path = HERE / "finals.js"
        old = path.read_text(encoding="utf-8") if path.exists() else ""

        blocks, counts = [], []
        for const, title, parse in (("OLYMPIC_FINALS", OLYMPIC_PAGE, parse_olympic_finals),
                                    ("ATP_FINALS", ATP_FINALS_PAGE, parse_atp_finals)):
            page = wiki_get_json({"action": "parse", "page": title, "prop": "text", "redirects": 1})
            finals = parse(page["parse"]["text"])
            saved = re.search(r"const %s = \[(.*?)\n\];" % const, old, re.S)
            old_count = len(re.findall(r"year: \d{4}", saved.group(1))) if saved else 0
            # Editions can't disappear, so anything smaller means the page was misread.
            if not finals or len(finals) < old_count:
                print(f"\nFINALS NOT UPDATED: read {len(finals)} editions for {const}, "
                      f"but {old_count} are already saved.")
                return

            lines = ["  { year: %d, champion: %s, country: %s, finalist: %s, finalistCountry: %s },"
                     % (year, *(json.dumps(v, ensure_ascii=False) for v in rest))
                     for year, *rest in sorted(finals)]
            blocks.append(f"const {const} = [\n" + "\n".join(lines) + "\n];\n")
            counts.append(len(finals))

        path.write_text(
            "// AUTO-GENERATED by update_rankings.py - do not edit by hand.\n"
            "// Men's singles finals at the Olympics (from 1988) and the ATP Finals (from 1970),\n"
            "// from Wikipedia.\n\n" + "\n".join(blocks), encoding="utf-8")
        print(f"\nfinals.js updated: {counts[0]} Olympic finals, {counts[1]} ATP Finals.")
    except Exception as e:
        print(f"\nFINALS NOT UPDATED ({type(e).__name__}: {e}); finals.js kept as it was.")


# ---------- Year-end No. 1s, title leaders and Davis Cup finals (history.js) ----------

TITLES_PAGE = "List of tennis title leaders in the Open Era"
DAVIS_PAGE = "List of Davis Cup champions"

# Countries that appear in these lists, on top of the ones in FINALS_FLAG_NAMES.
# 'RTF' (Russian Tennis Federation) is how Russia competed in the 2020-21 Davis Cup.
HISTORY_FLAG_NAMES = {**FINALS_FLAG_NAMES, "Canada": "CAN", "India": "IND", "Mexico": "MEX",
                      "Slovakia": "SVK", "RTF": "RUS"}


def history_code(country):
    return HISTORY_FLAG_NAMES.get(country, country)


def parse_year_end_no1(page_html):
    """[(year, name, country)] from the 'Year | Player' tables of the No. 1 page."""
    rows = []
    for grid in grids(page_html):
        if not grid or [c["text"] for c in grid[0][:2]] != ["Year", "Player"]:
            continue
        for r in grid[1:]:
            if len(r) >= 2 and re.fullmatch(r"\d{4}", r[0]["text"]) and r[1]["text"]:
                # The country is either a flag picture or a code in brackets: 'Name (ROU)'.
                code = re.search(r"\(([A-Z]{3})\)", r[1]["text"])
                rows.append((int(r[0]["text"]), clean_name(r[1]["text"]),
                             code.group(1) if code else history_code(r[1]["flag"])))
    return sorted(rows)


def parse_title_leaders(page_html):
    """[(name, country, singles titles)] of every man with 25 or more, most first. Uses the
    first 'Player | Singles | Doubles ...' table (the men's), which lists everyone with 25+
    titles of any kind."""
    for grid in grids(page_html):
        if grid and [c["text"] for c in grid[0][:3]] == ["Player", "Singles", "Doubles"]:
            rows = [(clean_name(r[0]["text"]), history_code(r[0]["flag"]), int(r[1]["text"]))
                    for r in grid[1:]
                    if len(r) >= 3 and r[0]["flag"] and r[1]["text"].isdigit() and int(r[1]["text"]) >= 25]
            return sorted(rows, key=lambda r: (-r[2], r[0]))
    return []


def parse_davis_cup(page_html):
    """[(year, winner, score, runner-up)] since 1968. The year is text ('2020-21')."""
    for grid in grids(page_html):
        if grid and [c["text"] for c in grid[0][:4]] == ["Year", "Winner", "Score", "Runner-up"]:
            rows = []
            for r in grid[1:]:
                # Years without a final have a single note across the row.
                if len(r) < 4 or not re.match(r"\d{4}", r[0]["text"]) or r[1] is r[3]:
                    continue
                if int(r[0]["text"][:4]) < 1968 or not r[2]["text"]:
                    continue
                winner, runner_up = (history_code(clean_name(r[i]["text"].replace("◊", ""))) for i in (1, 3))
                rows.append((r[0]["text"], winner, r[2]["text"].strip(" *†‡"), runner_up))
            return rows
    return []


def update_history():
    """Rewrites history.js. Never raises: on any doubt it keeps the existing file."""
    try:
        path = HERE / "history.js"
        old = path.read_text(encoding="utf-8") if path.exists() else ""

        sections = (
            ("YEAR_END_NO1", NO1_PAGE, parse_year_end_no1,
             "  { year: %s, name: %s, country: %s, height: %s, hand: %s, backhand: %s },"),
            ("TITLE_LEADERS", TITLES_PAGE, parse_title_leaders,
             "  { name: %s, country: %s, titles: %s, height: %s, hand: %s, backhand: %s },"),
            ("DAVIS_CUP_FINALS", DAVIS_PAGE, parse_davis_cup,
             "  { year: %s, winner: %s, score: %s, runnerUp: %s },"),
        )
        blocks, counts = [], []
        for const, title, parse, line in sections:
            page = wiki_get_json({"action": "parse", "page": title, "prop": "text", "redirects": 1})
            rows = parse(page["parse"]["text"])
            saved = re.search(r"const %s = \[(.*?)\n\];" % const, old, re.S)
            saved = saved.group(1) if saved else ""
            old_count = saved.count("{ ")
            old_titles = sum(int(n) for n in re.findall(r"titles: (\d+)", saved))
            new_titles = sum(r[2] for r in rows) if const == "TITLE_LEADERS" else 0
            # Entries and titles can't disappear, so anything smaller means the page was misread.
            if not rows or len(rows) < old_count or new_titles < old_titles:
                print(f"\nHISTORY NOT UPDATED: read {len(rows)} entries for {const}, "
                      f"but {old_count} are already saved (or titles went down).")
                return
            if const != "DAVIS_CUP_FINALS":                # player lists also get height, hand, backhand
                name_at = 1 if const == "YEAR_END_NO1" else 0
                details = no1_details(list(dict.fromkeys(r[name_at] for r in rows)))
                rows = [(*r, *(details[r[name_at]].get(k) for k in ("height", "hand", "backhand")))
                        for r in rows]
            lines = [line % tuple(json.dumps(v, ensure_ascii=False) for v in row) for row in rows]
            blocks.append(f"const {const} = [\n" + "\n".join(lines) + "\n];\n")
            counts.append(len(rows))

        path.write_text(
            "// AUTO-GENERATED by update_rankings.py - do not edit by hand.\n"
            "// Year-end No. 1s, singles title leaders (25 or more) and Davis Cup finals of the\n"
            "// Open Era, from Wikipedia.\n\n" + "\n".join(blocks), encoding="utf-8")
        print(f"\nhistory.js updated: {counts[0]} year-end No. 1s, {counts[1]} title leaders, "
              f"{counts[2]} Davis Cup finals.")
    except Exception as e:
        print(f"\nHISTORY NOT UPDATED ({type(e).__name__}: {e}); history.js kept as it was.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", help="read this saved HTML file instead of downloading")
    ap.add_argument("--no-lookup", action="store_true",
                    help="don't look up new players online (testing)")
    args = ap.parse_args()

    page = Path(args.html).read_text(encoding="utf-8") if args.html else download(URL)
    ranking, updated = parse_rankings(page)

    # Safety check: never overwrite good data with a broken scrape.
    if [p["rank"] for p in ranking] != list(range(1, 101)):
        sys.exit(f"ERROR: expected ranks 1-100, got {len(ranking)} rows. "
                 "The source page may have changed. players.js was NOT modified.")

    details = json.loads((HERE / "player-details.json").read_text(encoding="utf-8"))
    lookup = {}
    for name, d in details.items():
        lookup[normalize(name)] = (name, d)
        for alias in d.get("aliases", []):
            lookup[normalize(alias)] = (name, d)

    # Players matched by exact name first, so the spelling fallback only uses leftovers.
    used = {lookup[normalize(p["name"])][0] for p in ranking if normalize(p["name"]) in lookup}

    rows, missing, auto_added = [], [], []
    for p in ranking:
        match = lookup.get(normalize(p["name"]))
        if not match:
            variant = spelling_variant(p["name"], details, used)
            if variant:
                match = (variant, details[variant])
                used.add(variant)
        if not match and not args.no_lookup:
            # New to the top 100: try to find their details automatically.
            found = lookup_new_player(p["name"])
            if found:
                details[p["name"]] = found
                match = lookup[normalize(p["name"])] = (p["name"], found)
                auto_added.append(f'{p["rank"]}. {p["name"]} -> {found["auto"]}, '
                                  f'{found["height"]} cm, {found["hand"]}, {found["backhand"]}')
            time.sleep(1)
        if match:
            name, d = match
            height, hand, backhand = d["height"], d["hand"], d["backhand"]
        else:
            name, height, hand, backhand = p["name"], None, None, None
            missing.append(f'{p["rank"]}. {p["name"]} ({p["country"]})')
        rows.append({"rank": p["rank"], "name": name, "source_name": p["name"], "country": p["country"],
                     "born": p["born"], "height": height, "hand": hand, "backhand": backhand})

    points = {} if args.no_lookup else ranking_points(rows, updated)
    lines = [
        "  { rank: %d, name: %s, country: %s, born: %s, height: %s, hand: %s, backhand: %s, points: %s },"
        % (r["rank"], json.dumps(r["name"]), json.dumps(r["country"]), json.dumps(r["born"]), json.dumps(r["height"]),
           json.dumps(r["hand"]), json.dumps(r["backhand"]), json.dumps(points.get(r["name"])))
        for r in rows
    ]

    out = (
        "// AUTO-GENERATED by update_rankings.py - do not edit by hand.\n"
        "// To change a player's height / hand / backhand, edit player-details.json\n"
        "// and run the script again.\n"
        "// A null height means the player is new and not yet in player-details.json.\n\n"
        f'const LAST_UPDATED = "{updated}"; // date of the source rankings\n\n'
        "const PLAYERS = [\n" + "\n".join(lines) + "\n];\n"
    )
    (HERE / "players.js").write_text(out, encoding="utf-8")

    if auto_added:
        # Remember them, so we don't look them up again next week.
        (HERE / "player-details.json").write_text(
            json.dumps(details, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"players.js updated (rankings dated {updated}).")
    if not args.no_lookup:
        update_grand_slams(page)
        update_masters(page)
        update_year_titles(page)
        update_open_era()
        update_finals()
        update_history()
    if auto_added:
        print("\nNew players added automatically (entries marked \"auto\" in player-details.json):")
        for m in auto_added:
            print("  " + m)
    if missing:
        print("\nNo details found yet (will retry on the next run; or add them to player-details.json):")
        for m in missing:
            print("  " + m)


if __name__ == "__main__":
    main()
