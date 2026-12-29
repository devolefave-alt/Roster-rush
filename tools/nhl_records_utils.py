#!/usr/bin/env python3
"""Fetch complete NHL career summaries from the official NHL Stats REST API."""
from __future__ import annotations
import json
import math
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.nhle.com/stats/rest/en"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/1.2 (public research project)"}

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

def fetch_summary(endpoint, game_type, kind):
    rows, start, total = [], 0, None
    while total is None or start < total:
        query = urllib.parse.urlencode({
            "isAggregate": "true",
            "isGame": "false",
            "start": start,
            "limit": 100,
            "cayenneExp": f"gameTypeId={game_type} and seasonId<=20262027 and seasonId>=19171918",
        })
        url = f"{BASE}/{endpoint}?{query}"
        request = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:700]
            raise RuntimeError(f"NHL Stats REST {endpoint} gameType={game_type} HTTP {exc.code}: {detail}; URL={url}") from exc
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Stats REST payload for {kind} gameType={game_type}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 30000:
            raise RuntimeError(f"NHL Stats REST {endpoint} exceeded safety row limit")
    if not rows:
        raise RuntimeError(f"NHL Stats REST returned no {kind} rows for gameType={game_type}")
    return rows

def fetch_nhl_career_profiles(minimum=7500):
    """Fetch all-time NHL career participants from NHL Stats REST aggregate reports."""
    profiles, source_rows = {}, {}
    base = "https://api.nhle.com/stats/rest/en"
    for kind, endpoint, name_fields, stat_fields, sort_fields in (
        ("skater", "skater/summary", ("skaterFullName", "playerName", "fullName"),
         ("gamesPlayed", "goals", "assists", "points"),
         [{"property": "points", "direction": "DESC"}, {"property": "playerId", "direction": "ASC"}]),
        ("goalie", "goalie/summary", ("goalieFullName", "playerName", "fullName"),
         ("gamesPlayed", "wins", "shutouts", "saves"),
         [{"property": "wins", "direction": "DESC"}, {"property": "playerId", "direction": "ASC"}]),
    ):
        for game_type in (2, 3):
            params = urllib.parse.urlencode({
                "isAggregate": "true", "isGame": "false", "start": "0",
                "limit": "-1", "sort": json.dumps(sort_fields, separators=(",", ":")),
                "cayenneExp": f"gameTypeId={game_type} and seasonId<=20262027",
            })
            request = urllib.request.Request(f"{base}/{endpoint}?{params}", headers=HEADERS)
            try:
                with urllib.request.urlopen(request, timeout=180) as response:
                    payload = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:800]
                raise RuntimeError(f"NHL Stats REST {endpoint} gameTypeId={game_type} HTTP {exc.code}: {detail}") from exc
            rows = payload.get("data", [])
            if not isinstance(rows, list) or not rows:
                raise RuntimeError(f"NHL Stats REST returned no {kind} rows for game type {game_type}")
            source_rows[f"{kind}_{game_type}"] = len(rows)
            for row in rows:
                name = next((row.get(field) for field in name_fields if row.get(field)), "")
                player_id = str(row.get("playerId") or row.get("player_id") or "")
                key = player_id or normalize(name)
                if not key or not name:
                    continue
                p = profiles.setdefault(key, {
                    "name": str(name).strip(), "playerId": player_id,
                    "era": 0, "games": 0.0, "seasons": 0,
                    "production": 0.0, "positionGroup": kind, "_stats": {},
                })
                p["games"] += number(row, "gamesPlayed", "games_played")
                for field in stat_fields[1:]:
                    p["_stats"][field] = p["_stats"].get(field, 0.0) + number(row, field)
                first_season = int(number(row, "firstSeasonForGameType", "first_season_for_game_type"))
                if first_season:
                    year = first_season // 10000
                    if not p["era"] or year < p["era"]:
                        p["era"] = year
                p["seasons"] = max(p["seasons"], int(number(row, "seasonsPlayed", "seasons_played")))
    by_name = {}
    for p in profiles.values():
        stats = p.pop("_stats", {})
        if p["positionGroup"] == "skater":
            production = math.log1p(stats.get("points", 0.0)) + math.log1p(stats.get("goals", 0.0)) * 0.35 + math.log1p(stats.get("assists", 0.0)) * 0.25
        else:
            production = math.log1p(stats.get("wins", 0.0)) * 0.9 + math.log1p(stats.get("shutouts", 0.0)) * 1.2 + math.log1p(stats.get("saves", 0.0)) * 0.03
        p["production"] = production
        key = normalize(p["name"])
        if key and (key not in by_name or p["games"] > by_name[key]["games"]):
            by_name[key] = p
    if len(by_name) < minimum:
        raise RuntimeError(f"NHL Stats REST career summary unexpectedly small: {len(by_name)} distinct players; rows={source_rows}")
    return by_name, source_rows
