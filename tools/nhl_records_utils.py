#!/usr/bin/env python3
"""Official NHL Stats REST season-level career aggregation."""
from __future__ import annotations
import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/2.1 (public research project)"}
FIRST_SEASON = 19171918
LAST_SEASON = 20262027

def normalize(value):
    value = unicodedata.normalize("NFKD", str(value or "").casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]", "", value)

def number(row, *keys):
    for key in keys:
        try:
            value = row.get(key)
            if value not in (None, "", "NA", "nan", "NaN"):
                return float(value)
        except (TypeError, ValueError):
            pass
    return 0.0

def fetch_stats_rows(endpoint, game_type, kind):
    """Page through all season-level rows for one NHL game type."""
    rows, start, total = [], 0, None
    while total is None or start < total:
        params = {
            "isAggregate": "false",
            "isGame": "false",
            "start": start,
            "limit": 100,
            "factCayenneExp": "gamesPlayed>=1",
            "cayenneExp": (
                f"gameTypeId={game_type} and seasonId<={LAST_SEASON} "
                f"and seasonId>={FIRST_SEASON}"
            ),
        }
        url = f"{BASE}/{endpoint}?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            raise RuntimeError(
                f"NHL Stats REST {endpoint} gameTypeId={game_type} "
                f"HTTP {exc.code}: {detail}; URL={url}"
            ) from exc
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Stats REST payload for {kind} gameTypeId={game_type}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 250000:
            raise RuntimeError(f"NHL Stats REST {endpoint} exceeded safety row limit")
    if not rows or len(rows) < total:
        raise RuntimeError(
            f"NHL Stats REST incomplete for {kind} gameTypeId={game_type}: "
            f"received {len(rows)} of {total} rows"
        )
    return rows

def fetch_nhl_career_profiles(minimum=7500):
    """Aggregate every regular-season and playoff appearance by NHL player ID."""
    profiles, source_rows = {}, {}
    for kind, endpoint, name_field, stat_fields in (
        ("skater", "skater/summary", "skaterFullName", ("goals", "assists", "points")),
        ("goalie", "goalie/summary", "goalieFullName", ("wins", "shutouts", "saves")),
    ):
        for game_type in (2, 3):
            rows = fetch_stats_rows(endpoint, game_type, kind)
            source_rows[f"{kind}_{game_type}"] = len(rows)
            for row in rows:
                name = str(row.get(name_field) or row.get("fullName") or row.get("playerName") or "").strip()
                player_id = str(row.get("playerId") or row.get("player_id") or "").strip()
                key = player_id or normalize(name)
                if not key or not name:
                    continue
                p = profiles.setdefault(key, {
                    "name": name, "playerId": player_id, "era": 0,
                    "games": 0.0, "seasons": set(), "production": 0.0,
                    "positionGroup": kind, "_stats": {},
                })
                p["games"] += number(row, "gamesPlayed", "games_played")
                for field in stat_fields:
                    p["_stats"][field] = p["_stats"].get(field, 0.0) + number(row, field)
                season_id = int(number(row, "seasonId", "season_id"))
                if season_id:
                    season_year = season_id // 10000
                    if not p["era"] or season_year < p["era"]:
                        p["era"] = season_year
                    p["seasons"].add(season_id)

    by_name = {}
    for p in profiles.values():
        stats = p.pop("_stats", {})
        p["seasons"] = len(p["seasons"])
        if p["positionGroup"] == "skater":
            p["production"] = (
                math.log1p(stats.get("points", 0.0))
                + math.log1p(stats.get("goals", 0.0)) * 0.35
                + math.log1p(stats.get("assists", 0.0)) * 0.25
            )
        else:
            p["production"] = (
                math.log1p(stats.get("wins", 0.0)) * 0.9
                + math.log1p(stats.get("shutouts", 0.0)) * 1.2
                + math.log1p(stats.get("saves", 0.0)) * 0.03
            )
        key = normalize(p["name"])
        if key and (key not in by_name or p["games"] > by_name[key]["games"]):
            by_name[key] = p
    if len(by_name) < minimum:
        raise RuntimeError(
            f"NHL season-level career crosswalk unexpectedly small: "
            f"{len(by_name)} distinct players; source rows={source_rows}"
        )
    return by_name, source_rows

def fetch_nhl_player_register(minimum=7500):
    """Build the NHL name register from players with an official NHL game appearance."""
    profiles, source_rows = fetch_nhl_career_profiles(minimum=minimum)
    register = [{"name": p["name"], "playerId": p.get("playerId", "")} for p in profiles.values()]
    return register, source_rows
