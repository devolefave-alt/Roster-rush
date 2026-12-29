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

def fetch_stats_rows(endpoint, game_type, kind):
    query = urllib.parse.urlencode({
        "isAggregate": "false",
        "isGame": "false",
        "start": 0,
        "limit": -1,
        "sort": '[{"property":"playerId","direction":"ASC"},{"property":"gamesPlayed","direction":"DESC"}]',
        "factCayenneExp": "gamesPlayed>=1",
        # Cayenne's required canonical order is gameTypeId, season upper bound,
        # then season lower bound. Reversing the season bounds returns 400.
        "cayenneExp": f"gameTypeId={game_type} and seasonId<=20262027 and seasonId>=19171918",
    })
    url = f"https://api.nhle.com/stats/rest/en/{endpoint}?{query}"
    request = urllib.request.Request(url, headers={"User-Agent": "RosterRushEvidenceIndex/2.0"})
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:700]
        raise RuntimeError(f"NHL Stats REST {endpoint} gameType={game_type} HTTP {exc.code}: {detail}") from exc
    rows = payload.get("data", [])
    if not isinstance(rows, list) or not rows:
        raise RuntimeError(f"NHL Stats REST returned no {kind} rows for gameType={game_type}")
    return rows

def fetch_stats_career_profiles(minimum):
    profiles, source_rows = {}, {}
    for kind, endpoint, stat_fields in (
        ("skater", "skater/summary", ("goals", "assists", "points")),
        ("goalie", "goalie/summary", ("wins", "shutouts", "saves")),
    ):
        for game_type in (2, 3):
            rows = fetch_stats_rows(endpoint, game_type, kind)
            source_rows[f"{kind}_{game_type}"] = len(rows)
            seen_rows = set()
            for row in rows:
                name = row_name(row)
                player_id = str(row.get("playerId") or row.get("player_id") or "")
                key = player_id or normalize(name)
                if not key or not name:
                    continue
                season = int(number(row, "seasonId", "season_id"))
                team = str(row.get("teamAbbrev") or row.get("teamAbbrevs") or "")
                dedupe = (kind, game_type, key, season, team)
                if dedupe in seen_rows:
                    continue
                seen_rows.add(dedupe)
                p = profiles.setdefault((kind, key), {
                    "name": name, "playerId": player_id, "era": 0,
                    "games": 0.0, "seasons": set(), "stats": defaultdict(float),
                    "positionGroup": kind,
                })
                p["games"] += number(row, "gamesPlayed", "games_played")
                if season:
                    p["seasons"].add(season)
                    year = season // 10000
                    if not p["era"] or year < p["era"]:
                        p["era"] = year
                for field in stat_fields:
                    p["stats"][field] += number(row, field)
    by_name = {}
    for p in profiles.values():
        stats = p.pop("stats")
        p["seasons"] = len(p["seasons"])
        if p["positionGroup"] == "skater":
            p["production"] = math.log1p(stats["points"]) + math.log1p(stats["goals"]) * .35 + math.log1p(stats["assists"]) * .25
        else:
            p["production"] = math.log1p(stats["wins"]) * .9 + math.log1p(stats["shutouts"]) * 1.2 + math.log1p(stats["saves"]) * .03
        key = normalize(p["name"])
        if key and (key not in by_name or p["games"] > by_name[key]["games"]):
            by_name[key] = p
    if len(by_name) < minimum:
        raise RuntimeError(f"NHL Stats REST career summaries unexpectedly small: {len(by_name)}; rows={source_rows}")
    return by_name, source_rows

def fetch_nhl_career_profiles(minimum=5000):
    """Prefer full NHL Stats REST season summaries; fall back to official Records tables."""
    try:
        return fetch_stats_career_profiles(minimum)
    except Exception as stats_error:
        profiles, source_rows = {}, {}
        for kind, endpoint in (
            ("skater", "skater-career-scoring-regular-plus-playoffs"),
            ("goalie", "goalie_career_stats_incl_playoffs"),
        ):
            rows = fetch_rows(endpoint)
            source_rows[kind] = len(rows)
            for profile in collapse_player_rows(rows, kind):
                key = normalize(profile["name"])
                if not key:
                    continue
                existing = profiles.get(key)
                if existing is None or profile["games"] > existing["games"]:
                    profiles[key] = profile
        if len(profiles) < minimum:
            raise RuntimeError(
                f"NHL Stats REST failed ({stats_error}); Records career tables returned "
                f"only {len(profiles)} players; rows={source_rows}"
            )
        source_rows["stats_rest_fallback"] = str(stats_error)
        return profiles, source_rows

def fetch_nhl_player_register(minimum=7500):
    """Build the NHL name register from players with an official NHL game appearance."""
    profiles, source_rows = fetch_nhl_career_profiles(minimum=minimum)
    register = [{"name": p["name"], "playerId": p.get("playerId", "")} for p in profiles.values()]
    return register, source_rows
