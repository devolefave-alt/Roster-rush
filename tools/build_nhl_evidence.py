#!/usr/bin/env python3
"""Build NHL career-evidence rankings from official NHL Records career tables.

The evidence score is a transparent career-achievement proxy, not a survey of
public name recognition. No paid APIs or credentials are required.
"""
from __future__ import annotations
import json, math, re, unicodedata, urllib.request, urllib.parse
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://records.nhl.com/site/api"
HEADERS = {"User-Agent": "RosterRushEvidenceIndex/1.0 (public research project)"}

def norm(value):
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

def fetch_records(endpoint, minimum=500):
    rows, start, total = [], 0, None
    while total is None or start < total:
        query = urllib.parse.urlencode({"start": start, "limit": 1000})
        request = urllib.request.Request(f"{BASE}/{endpoint}?{query}", headers=HEADERS)
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        batch = payload.get("data", [])
        if not isinstance(batch, list):
            raise RuntimeError(f"Invalid NHL Records response for {endpoint}")
        total = int(payload.get("total", len(batch)))
        if not batch:
            break
        rows.extend(batch)
        start += len(batch)
        if start > 30000:
            raise RuntimeError(f"NHL Records endpoint {endpoint} exceeded safety limit")
    if len(rows) < minimum:
        raise RuntimeError(f"NHL Records endpoint {endpoint} unexpectedly small: {len(rows)}")
    return rows

def percentile(values):
    if len(values) < 2:
        return {key: 50.0 for key in values}
    ordered = sorted((value, key) for key, value in values.items())
    output, n, i = {}, len(ordered), 0
    while i < n:
        j = i + 1
        while j < n and ordered[j][0] == ordered[i][0]:
            j += 1
        rank = 100.0 * ((i + j - 1) / 2.0) / (n - 1)
        for _, key in ordered[i:j]:
            output[key] = rank
        i = j
    return output

def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default

def nhl_player_id(value):
    if value in (None, ""): return ""
    try: return str(int(float(value)))
    except (TypeError, ValueError): return str(value).strip()

def row_name(row):
    first = row.get("first_name") or row.get("firstName") or ""
    last = row.get("last_name") or row.get("lastName") or ""
    return (str(first) + " " + str(last)).strip() or row.get("full_name") or row.get("player_name") or row.get("name") or ""

def main():
    profiles, source_rows, player_id_to_key = {}, {}, {}
    for kind, endpoint in (
        ("skater", "skater-career-scoring-regular-plus-playoffs"),
        ("goalie", "goalie_career_stats_incl_playoffs"),
    ):
        rows = fetch_records(endpoint, minimum=500)
        source_rows[kind] = len(rows)
        for row in rows:
            franchise = row.get("franchise_id", row.get("franchiseId"))
            # Keep only the all-franchise career row, not per-team splits.
            if franchise not in (None, "", "null"):
                continue
            name = row_name(row).strip()
            key = norm(name)
            if not key:
                continue
            first_season = int(number(row, "first_season_for_game_type", "firstSeasonForGameType"))
            last_season = int(number(row, "last_season_for_game_type", "lastSeasonForGameType"))
            era = first_season // 10000 if first_season else 0
            span = max(0, last_season // 10000 - first_season // 10000 + 1) if first_season and last_season else 0
            p = profiles.setdefault(key, {
                "name": name, "era": era, "games": 0.0, "seasons": 0,
                "production": 0.0, "positionGroup": kind,
                "allstar": 0.0, "awards": 0.0, "hof": 0,
            })
            player_id = nhl_player_id(row.get("player_id") or row.get("playerId"))
            if player_id:
                player_id_to_key[player_id] = key
            p["games"] = max(p["games"], number(row, "games_played", "gamesPlayed"))
            p["seasons"] = max(p["seasons"], span, int(number(row, "seasons_played", "seasonsPlayed")))
            if not p["era"] or (era and era < p["era"]):
                p["era"] = era
            if kind == "skater":
                raw = (
                    math.log1p(number(row, "points"))
                    + math.log1p(number(row, "goals")) * 0.35
                    + math.log1p(number(row, "assists")) * 0.25
                )
            else:
                raw = (
                    math.log1p(number(row, "wins")) * 0.9
                    + math.log1p(number(row, "shutouts")) * 1.2
                    + math.log1p(number(row, "saves")) * 0.03
                )
            p["production"] = max(p["production"], raw)

    # Add independent All-Star, major-trophy, and Hockey Hall of Fame signals.
    for endpoint in ("all-star-skater-career-stats", "all-star-goaltender-career-stats"):
        rows = fetch_records(endpoint, minimum=50)
        for row in rows:
            player_id = nhl_player_id(row.get("player_id") or row.get("playerId"))
            key = player_id_to_key.get(player_id) or norm(row_name(row))
            if key in profiles:
                profiles[key]["allstar"] = max(
                    profiles[key]["allstar"], number(row, "games_played", "gamesPlayed")
                )

    trophies = fetch_records("trophy", minimum=10)
    trophy_names = {
        str(row.get("id")): str(row.get("name") or row.get("short_name") or "").casefold()
        for row in trophies
    }
    major_trophies = (
        "hart", "conn smythe", "norris", "vezina", "calder", "selke",
        "art ross", "rocket richard", "ted lindsay", "lester b. pearson",
    )
    award_rows = fetch_records("award-details", minimum=100)
    seen_awards = set()
    for row in award_rows:
        player_id = nhl_player_id(row.get("player_id") or row.get("playerId"))
        key = player_id_to_key.get(player_id)
        if key not in profiles:
            continue
        trophy_id = str(row.get("trophy_id") or row.get("trophyId") or "")
        season_id = str(row.get("season_id") or row.get("seasonId") or "")
        award_key = (player_id, trophy_id, season_id)
        if award_key in seen_awards:
            continue
        seen_awards.add(award_key)
        trophy_name = trophy_names.get(trophy_id, "")
        weight = 4.0 if any(term in trophy_name for term in major_trophies) else 1.0
        profiles[key]["awards"] += weight

    hof_rows = fetch_records("hof/players", minimum=1)
    for row in hof_rows:
        player_id = nhl_player_id(row.get("player_id") or row.get("playerId"))
        key = player_id_to_key.get(player_id) or norm(row.get("misc_full_name"))
        if key in profiles:
            profiles[key]["hof"] = 1

    if len(profiles) < 5000:
        raise RuntimeError(f"NHL career player crosswalk unexpectedly small: {len(profiles)}; source rows={source_rows}")

    # Rank within skater/goalie cohorts so incomparable stat types do not
    # distort each other; blend with league-wide placement for a common scale.
    raw_scores = {}
    for key, p in profiles.items():
        raw_scores[key] = (
            math.log1p(p["production"]) * 1.0
            + math.log1p(p["games"]) * 0.45
            + math.log1p(p["seasons"]) * 0.25
            + math.log1p(p.get("allstar", 0.0)) * 1.2
            + math.log1p(p.get("awards", 0.0)) * 1.8
            + p.get("hof", 0) * 2.5
        )
    overall = percentile(raw_scores)
    groups = defaultdict(dict)
    cohorts = defaultdict(dict)
    for key, p in profiles.items():
        group = p["positionGroup"]
        groups[group][key] = raw_scores[key]
        cohort = (p["era"] // 10) * 10 if p["era"] >= 1900 else 0
        cohorts[(group, cohort)][key] = raw_scores[key]
    group_scores = {group: percentile(values) for group, values in groups.items()}
    results = {}
    for key, p in profiles.items():
        cohort = (p["era"] // 10) * 10 if p["era"] >= 1900 else 0
        era_values = cohorts[(p["positionGroup"], cohort)]
        era_score = percentile(era_values)[key] if len(era_values) >= 15 else group_scores[p["positionGroup"]][key]
        score = round(0.50 * era_score + 0.25 * group_scores[p["positionGroup"]][key] + 0.25 * overall[key])
        results["NHL:" + key] = {
            "score": score, "confidence": "high", "source": "nhl-records-career-v1",
            "calibration": "50% position-and-era percentile + 25% position percentile + 25% league percentile",
            "positionGroup": p["positionGroup"], "era": p["era"],
            "evidence": {
                "games": round(p["games"], 1), "seasons": p["seasons"],
                "production": round(p["production"], 2),
                "allStarGames": round(p.get("allstar", 0.0), 1),
                "awards": round(p.get("awards", 0.0), 2),
                "hallOfFame": p.get("hof", 0),
            },
            "sources": ["NHL Records API career tables", "NHL All-Star career tables", "NHL trophy/award register", "Hockey Hall of Fame register"],
        }

    master = load_json(ROOT / "players.json", []) + load_json(ROOT / "current_players.json", [])
    nhl_master = [person for person in master if person.get("league") == "NHL"]
    matched = {}
    for person in nhl_master:
        key = "NHL:" + norm(person.get("name"))
        if key in results:
            matched[key] = results[key]
    if len(matched) < 5000:
        raise RuntimeError(f"NHL master crosswalk unexpectedly small: {len(matched)} of {len(nhl_master)}")

    evidence_path = ROOT / "career_evidence.json"
    evidence = load_json(evidence_path, {"version": 1, "players": {}, "coverage": {}})
    evidence_players = {k: v for k, v in evidence.setdefault("players", {}).items() if not k.startswith("NHL:")}
    evidence_players.update(matched)
    evidence["players"] = evidence_players
    coverage = evidence.setdefault("coverage", {})
    coverage["NHL"] = {
        "matched": len(matched), "players": len(nhl_master),
        "percent": round(100.0 * len(matched) / max(1, len(nhl_master)), 2),
    }
    evidence["generatedAt"] = datetime.now(timezone.utc).isoformat()
    evidence["sources"] = evidence.setdefault("sources", {})
    evidence["sources"]["nhl_career_stats"] = (
        f"{BASE}/skater-career-scoring-regular-plus-playoffs, {BASE}/goalie_career_stats_incl_playoffs, "
        f"{BASE}/all-star-skater-career-stats, {BASE}/all-star-goaltender-career-stats, "
        f"{BASE}/trophy, {BASE}/award-details, and {BASE}/hof/players"
    )
    evidence["method"] = (
        "NHL official regular-plus-playoff career totals, All-Star games, major trophy awards, "
        "and Hall of Fame status, ranked within skater/goalie groups and career-start eras"
    )
    evidence_path.write_text(json.dumps(evidence, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    recognition_path = ROOT / "recognition.json"
    recognition = load_json(recognition_path, {"version": 4, "players": {}, "defaultRecognitionScore": 55})
    recognition_players = recognition.setdefault("players", {})
    recognition_players = {k: v for k, v in recognition_players.items() if not k.startswith("NHL:")}
    anchors_data = load_json(ROOT / "recognition_anchors.json", {"players": {}})
    anchors = {norm(name): score for name, score in anchors_data.get("players", {}).items()}
    for key, record in matched.items():
        name_key = key.split(":", 1)[1]
        anchor = anchors.get(name_key)
        score = round(0.25 * record["score"] + 0.75 * anchor) if isinstance(anchor, (int, float)) else record["score"]
        recognition_players[key] = {
            "score": score, "confidence": "medium" if isinstance(anchor, (int, float)) else "high",
            "source": record["source"],
            "calibration": "75% reviewed recognition anchor + 25% career evidence" if isinstance(anchor, (int, float)) else record["calibration"],
        }
    # Preserve reviewed recognition anchors for verified current-roster names
    # that have not yet recorded an NHL game and therefore lack career stats.
    master_nhl_keys = {"NHL:" + norm(person.get("name")) for person in nhl_master}
    for name, score in anchors_data.get("players", {}).items():
        key = "NHL:" + norm(name)
        if key in master_nhl_keys and key not in recognition_players and isinstance(score, (int, float)):
            recognition_players[key] = {
                "score": score, "confidence": "medium", "source": "reviewed-recognition-anchor",
                "calibration": "human-reviewed name-recognition anchor; no career-stat match yet",
            }
    recognition["players"] = recognition_players
    recognition["version"] = 4
    recognition["playerCount"] = len(master)
    recognition["scoredPlayerCount"] = len(recognition_players)
    recognition["coveragePercent"] = round(100.0 * len(recognition_players) / max(1, len(master)), 2)
    recognition_path.write_text(json.dumps(recognition, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "nhl_coverage": coverage["NHL"], "source_rows": source_rows,
        "career_profiles": len(profiles), "recognition_scored_total": len(recognition_players),
    }, indent=2))

if __name__ == "__main__":
    main()
