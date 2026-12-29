#!/usr/bin/env python3
"""Refresh Roster Rush player names from broad historical registers and current rosters.

Sources are public, no API key required. The script fails closed when a source is
unavailable or its coverage is implausibly small; it never publishes partial data.
"""
from __future__ import annotations
import csv, io, json, re, unicodedata, urllib.request, urllib.parse
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NFL_URL = "https://github.com/nflverse/nflverse-data/releases/download/players/players.csv"
NBA_URL = "https://www.bradley-analytics.com/players"
CURRENT_URL = "https://raw.githubusercontent.com/AlexRosen23/LASTLEGEND/gh-pages/data/active_rosters_v24.json"
HEADERS = {"User-Agent": "RosterRushPlayerDatabase/1.0 (public sports-name game)"}

def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} while fetching {url}")
        return response.read()

def normalize(name: str) -> str:
    value = unicodedata.normalize("NFKD", name.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", value)

class NBANameParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_profile = False
        self.parts = []
        self.names = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")
            self.in_profile = href.startswith("/players/") and href != "/players/"
            self.parts = []
    def handle_data(self, data):
        if self.in_profile:
            self.parts.append(data)
    def handle_endtag(self, tag):
        if tag == "a" and self.in_profile:
            name = " ".join("".join(self.parts).split())
            if name and re.search(r"[A-Za-z]", name):
                self.names.append(name)
            self.in_profile = False
            self.parts = []

def unique_records(records):
    out, seen = [], set()
    for item in records:
        name = str(item.get("name", "")).strip()
        league = str(item.get("league", "")).upper()
        key = (league, normalize(name))
        if not name or league not in {"NFL", "NBA", "MLB", "NHL"} or not key[1] or key in seen:
            continue
        seen.add(key)
        out.append({"name": name, "league": league, "era": str(item.get("era", "mixed"))})
    return out, seen

def add_source_names(records, seen, names, league, era):
    added = 0
    for raw in names:
        name = " ".join(str(raw or "").split())
        key = (league, normalize(name))
        if not name or len(key[1]) < 3 or key in seen:
            continue
        if not re.search(r"[A-Za-z]", name) or re.search(r"\b(team|unknown player)\b", name, re.I):
            continue
        records.append({"name": name, "league": league, "era": era})
        seen.add(key)
        added += 1
    return added

def update_table(text: str, counts: dict[str, int], total: int) -> str:
    for league, count in counts.items():
        text = re.sub(rf"(?m)^\| {league} \| [0-9,]+ \|$", f"| {league} | {count:,} |", text)
    text = re.sub(r"(?m)^\| \*\*Total\*\* \| \*\*[0-9,]+\*\* \|$", f"| **Total** | **{total:,}** |", text)
    return text

def main():
    players_path = ROOT / "players.json"
    current_path = ROOT / "current_players.json"
    # Rebuild NHL from official NHL Records career tables rather than
    # preserving the old third-party register, which included many names
    # without a verified NHL game appearance.
    existing = json.loads(players_path.read_text(encoding="utf-8"))
    players, seen = unique_records([item for item in existing if str(item.get("league", "")).upper() != "NHL"])

    def nhl_records(endpoint):
        rows, start, total = [], 0, None
        while total is None or start < total:
            query = urllib.parse.urlencode({"start": start, "limit": 1000})
            payload = json.loads(fetch(f"https://records.nhl.com/site/api/{endpoint}?{query}").decode("utf-8"))
            batch = payload.get("data", [])
            if not isinstance(batch, list):
                raise RuntimeError(f"Unexpected NHL Records API schema for {endpoint}")
            total = int(payload.get("total", len(batch)))
            if not batch:
                break
            rows.extend(batch)
            start += len(batch)
            if start > 30000:
                raise RuntimeError(f"NHL Records API {endpoint} exceeded safety row limit")
        return rows

    nhl_names = []
    nhl_source_rows = {}
    for kind, endpoint in (
        ("skaters", "skater-career-scoring-regular-plus-playoffs"),
        ("goalies", "goalie_career_stats_incl_playoffs"),
    ):
        rows = nhl_records(endpoint)
        nhl_source_rows[kind] = len(rows)
        for row in rows:
            franchise = row.get("franchise_id", row.get("franchiseId"))
            if franchise not in (None, "", "null"):
                continue
            first = row.get("first_name") or row.get("firstName") or ""
            last = row.get("last_name") or row.get("lastName") or ""
            name = (str(first) + " " + str(last)).strip()
            name = name or row.get("full_name") or row.get("player_name") or row.get("name")
            if name:
                nhl_names.append(name)
    nhl_names = list(dict.fromkeys(nhl_names))
    if len(nhl_names) < 5000:
        raise RuntimeError(f"Official NHL career tables unexpectedly small: {len(nhl_names)} distinct names; rows={nhl_source_rows}")
    nhl_added = add_source_names(players, seen, nhl_names, "NHL", "Official NHL Records all-time career stats (skaters and goalies)")

    nfl_csv = fetch(NFL_URL).decode("utf-8-sig")
    nfl_rows = csv.DictReader(io.StringIO(nfl_csv))
    if not nfl_rows.fieldnames or "display_name" not in nfl_rows.fieldnames:
        raise RuntimeError("nflverse player CSV is missing display_name")
    nfl_names = [row.get("display_name", "") for row in nfl_rows]
    if len(nfl_names) < 20000:
        raise RuntimeError(f"nflverse player register unexpectedly small: {len(nfl_names)}")
    nfl_added = add_source_names(players, seen, nfl_names, "NFL", "NFL roster register (1974-present; nflverse)")

    nba_html = fetch(NBA_URL).decode("utf-8", errors="replace")
    parser = NBANameParser()
    parser.feed(nba_html)
    nba_names = parser.names
    nba_names = list(dict.fromkeys(nba_names))
    if len(nba_names) < 4500:
        raise RuntimeError(f"NBA all-time index unexpectedly small: {len(nba_names)}")
    nba_added = add_source_names(players, seen, nba_names, "NBA", "NBA all-time register (1946-47-present; Bradley Analytics)")

    current = json.loads(fetch(CURRENT_URL).decode("utf-8"))
    if not current.get("generatedAt") or set(current.get("leagues", {})) != {"NFL", "NBA", "MLB", "NHL"}:
        raise RuntimeError("Current roster snapshot is incomplete or has an unknown schema")
    current_records = []
    current_added = {league: 0 for league in ("NFL", "NBA", "MLB", "NHL")}
    for league, payload in current["leagues"].items():
        roster_names = [person.get("name", "") for person in payload.get("players", [])]
        if len(roster_names) < {"NFL": 1000, "NBA": 400, "MLB": 500, "NHL": 500}[league]:
            raise RuntimeError(f"{league} current roster feed unexpectedly small: {len(roster_names)}")
        year = "2026-27" if league in {"NBA", "NHL"} else "2026"
        current_added[league] = add_source_names(current_records, seen, roster_names, league, f"Current roster {year}")
    players_path.write_text(json.dumps(players, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    current_path.write_text(json.dumps(current_records, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    combined = players + current_records
    counts = {league: sum(1 for p in combined if p["league"] == league) for league in ("NFL", "NBA", "MLB", "NHL")}
    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    readme = re.sub(r"The current database contains [0-9,]+ unique name records", f"The current database contains {len(combined):,} unique name records", readme)
    readme = re.sub(r"(?m)^- `players.json` — historical player-name database \([0-9,]+ records\)\.$", f"- `players.json` — historical player-name database ({len(players):,} records).", readme)
    for league, count in counts.items():
        readme = re.sub(rf"(?m)^- {league}: [0-9,]+$", f"- {league}: {count:,}", readme)
    readme = update_table(readme, counts, len(combined))
    readme_path.write_text(readme, encoding="utf-8")

    docs_path = ROOT / "DATABASE_SOURCES.md"
    docs = docs_path.read_text(encoding="utf-8")
    docs = re.sub(r"(?m)^Last assembled: .*?$", f"Last assembled: {current['generatedAt'][:10]}", docs)
    roster_note = (
        f"- **Current roster supplement — ESPN-reported snapshot dated {current['generatedAt'][:10]}.** "
        "`current_players.json` contains names missing from the historical register after normalization, drawn from all 124 current NBA, NFL, MLB, and NHL franchise roster feeds in the public "
        "[LAST LEGEND active-roster snapshot](https://github.com/AlexRosen23/LASTLEGEND/blob/gh-pages/data/active_rosters_v24.json). "
        f"The source snapshot lists NBA {current['leagues']['NBA']['playerCount']}, NFL {current['leagues']['NFL']['playerCount']}, "
        f"MLB {current['leagues']['MLB']['playerCount']}, and NHL {current['leagues']['NHL']['playerCount']} distinct rostered players. "
        "It includes players ESPN lists on team rosters, including injured/inactive designations; it is not independent official league verification. "
        f"Unique additions after deduplication: NFL {current_added['NFL']}, NBA {current_added['NBA']}, MLB {current_added['MLB']}, NHL {current_added['NHL']}. "
        "The game loads both JSON files and deduplicates defensively."
    )
    docs = re.sub(r"(?m)^- \*\*Current roster supplement.*$", roster_note, docs)
    docs = update_table(docs, counts, len(combined))
    docs_path.write_text(docs, encoding="utf-8")
    print(json.dumps({
        "source_snapshot": current["generatedAt"],
        "nflverse_rows": len(nfl_names), "nba_index_names": len(nba_names), "nhl_records_rows": nhl_source_rows, "nhl_verified_names": len(nhl_names),
        "historical_added": {"NFL": nfl_added, "NBA": nba_added},
        "current_added": current_added, "counts": counts, "total": len(combined)
    }, indent=2))

if __name__ == "__main__":
    main()
