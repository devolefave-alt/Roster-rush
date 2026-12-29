#!/usr/bin/env python3
"""Build NHL career-evidence rankings from NHL Stats API-derived career tables and NHL Records honors.

The evidence score is a transparent career-achievement proxy, not a survey of
public name recognition. No paid APIs or credentials are required.
"""
from __future__ import annotations
import json, math, re, unicodedata, urllib.request, urllib.parse
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from nhl_records_utils import fetch_nhl_career_profiles, fetch_nhl_player_register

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
    raw_profiles, source_rows = fetch_nhl_career_profiles()
    profiles, player_id_to_key = {}, {}
    for key, source_profile in raw_profiles.items():
        profile = dict(source_profile)
        profile.update({"allstar": 0.0, "awards": 0.0, "hof": 0})
        profiles[key] = profile
        player_id = nhl_player_id(profile.get("playerId"))
        if player_id:
            player_id_to_key[player_id] = key

    # Expand the evidence crosswalk to every player with an NHL season in
    # the public NHL player directory. Players missing a career-stat leaderboard
    # row get a neutral provisional score and low confidence, not a fabricated
    # zero-production ranking.
    directory, directory_source_rows = fetch_nhl_player_register(minimum=7500)
    for item in directory:
        name = str(item.get("name") or "").strip()
        key = norm(name)
        if not key:
            continue
        player_id = nhl_player_id(item.get("playerId"))
        first_digits = re.sub(r"[^0-9]", "", str(item.get("firstSeasonId") or ""))
        last_digits = re.sub(r"[^0-9]", "", str(item.get("lastSeasonId") or ""))
        first_year = int(first_digits[:4]) if len(first_digits) >= 4 else 0
        last_year = int(last_digits[:4]) if len(last_digits) >= 4 else 0
        if key not in profiles:
            position = str(item.get("positionGroup") or "").upper()
            group = "goalie" if position == "G" else "skater"
            profiles[key] = {
                "name": name, "playerId": player_id, "era": first_year,
                "games": 0.0,
                "seasons": max(1, last_year - first_year + 1) if first_year and last_year else 1,
                "production": 0.0, "positionGroup": group,
                "allstar": 0.0, "awards": 0.0, "hof": 0,
                "directoryOnly": True, "seasonsEstimated": True,
            }
        else:
            # The career tables provide games and production but omit reliable
            # first-season fields for some players. Use the NHL player directory
            # for era cohorts, and only estimate seasons when the career table
            # does not supply them.
            if first_year and not profiles[key].get("era"):
                profiles[key]["era"] = first_year
            elif not profiles[key].get("era") and last_year and profiles[key].get("seasons"):
                # Career tables omit first-season for some players. Estimate it
                # from the directory's last season and career seasons played.
                profiles[key]["era"] = max(1917, last_year - int(profiles[key]["seasons"]) + 1)
                profiles[key]["eraEstimated"] = True
            if first_year and last_year and not profiles[key].get("seasons"):
                profiles[key]["seasons"] = max(1, last_year - first_year + 1)
                profiles[key]["seasonsEstimated"] = True
        if player_id:
            player_id_to_key[player_id] = key
    source_rows["player_directory_rows"] = directory_source_rows.get("directory_rows", 0)
    source_rows["directory_players"] = len(directory)

    # Add independent All-Star, major-trophy, and Hockey Hall of Fame signals.
    allstar_seen = set()
    for endpoint in ("all-star-skater-career-stats", "all-star-goaltender-career-stats"):
        rows = fetch_records(endpoint, minimum=50)
        for row in rows:
            player_id = nhl_player_id(row.get("player_id") or row.get("playerId") or row.get("id"))
            key = player_id_to_key.get(player_id) or norm(row_name(row))
            if key not in profiles:
                continue
            row_key = (
                player_id,
                str(row.get("season_id") or row.get("seasonId") or ""),
                str(row.get("nhl_team_id") or row.get("nhlTeamId") or ""),
                str(row.get("all_star_team_id") or row.get("allStarTeamId") or ""),
                endpoint,
            )
            if row_key in allstar_seen:
                continue
            allstar_seen.add(row_key)
            profiles[key]["allstar"] += number(row, "games_played", "gamesPlayed")

    trophies = fetch_records("trophy", minimum=10)
    trophy_names = {
        str(row.get("id")): str(row.get("name") or row.get("short_name") or "").casefold()
        for row in trophies
    }
    major_trophies = (
        "hart", "conn smythe", "norris", "vezina", "calder", "selke",
        "art ross", "rocket richard", "ted lindsay", "lester b. pearson",
        "lady byng", "king clancy", "masterton", "jennings", "mark messier",
    )
    award_rows = fetch_records("award-details", minimum=100)
    seen_awards = set()
    award_status_counts = {}
    for row in award_rows:
        status = str(row.get("status") or "").strip().casefold()
        award_status_counts[status or "(blank)"] = award_status_counts.get(status or "(blank)", 0) + 1
        # The endpoint contains both winners and finalists. Count only explicit
        # winner statuses; unknown statuses are deliberately not treated as wins.
        if status not in {"winner", "won", "w", "winner - selected"}:
            continue
        player_id = nhl_player_id(row.get("player_id") or row.get("playerId") or row.get("id"))
        key = player_id_to_key.get(player_id) or norm(row_name(row))
        if key not in profiles:
            continue
        trophy_id = str(row.get("trophy_id") or row.get("trophyId") or "")
        season_id = str(row.get("season_id") or row.get("seasonId") or "")
        award_key = (key, trophy_id, season_id)
        if award_key in seen_awards:
            continue
        seen_awards.add(award_key)
        trophy_name = trophy_names.get(trophy_id, "")
        if not any(term in trophy_name for term in major_trophies):
            continue
        profiles[key]["awards"] += 1.0
    print("NHL award status values:", json.dumps(award_status_counts, sort_keys=True))

    hof_rows = fetch_records("hof/players", minimum=1)
    for row in hof_rows:
        player_id = nhl_player_id(row.get("player_id") or row.get("playerId"))
        key = player_id_to_key.get(player_id) or norm(row_name(row)) or norm(row.get("misc_full_name"))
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
            + math.log1p(p.get("awards", 0.0) * 4.0) * 1.8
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
        directory_only = bool(p.get("directoryOnly"))
        if directory_only:
            score = max(55, score)
        results["NHL:" + key] = {
            "score": score, "confidence": "low" if directory_only else "high",
            "source": "nhl-player-directory-provisional-v1" if directory_only else "nhl-records-career-v1",
            "calibration": "neutral provisional baseline; no matched career-stat row" if directory_only else "50% position-and-era percentile + 25% position percentile + 25% league percentile",
            "positionGroup": p["positionGroup"], "era": p["era"],
            "evidence": {
                "games": round(p["games"], 1), "seasons": p["seasons"],
                "seasonsEstimated": bool(p.get("seasonsEstimated", False)),
                "eraEstimated": bool(p.get("eraEstimated", False)),
                "production": round(p["production"], 2),
                "allStarGames": round(p.get("allstar", 0.0), 1),
                "awards": round(p.get("awards", 0.0), 2),
                "hallOfFame": p.get("hof", 0),
            },
            "sources": (["NHL public player directory"] if directory_only else ["NHL Records career tables"]) + ["NHL All-Star career tables", "NHL trophy/award register", "Hockey Hall of Fame register"],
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
    directory_only_count = sum(
        1 for value in matched.values()
        if value.get("source") == "nhl-player-directory-provisional-v1"
    )
    career_evidence_count = len(matched) - directory_only_count
    coverage["NHL"] = {
        "matched": career_evidence_count,
        "directory_only": directory_only_count,
        "listed": len(matched),
        "players": len(nhl_master),
        "percent": round(100.0 * career_evidence_count / max(1, len(nhl_master)), 2),
        "directory_percent": round(100.0 * len(matched) / max(1, len(nhl_master)), 2),
    }
    evidence["generatedAt"] = datetime.now(timezone.utc).isoformat()
    evidence["sources"] = evidence.setdefault("sources", {})
    evidence["sources"]["nhl_career_stats"] = (
        "NHL Records all-time skater and goalie career tables; public NHL player directory adds verified NHL-season names without leaderboard rows"
    )
    evidence["sources"]["nhl_honors"] = (
        f"{BASE}/all-star-skater-career-stats, {BASE}/all-star-goaltender-career-stats, "
        f"{BASE}/trophy, {BASE}/award-details, and {BASE}/hof/players"
    )
    evidence["method"] = (
        "NHL Records career tables plus low-confidence public-directory fallbacks for players with an NHL season, "
        "NHL All-Star games, major trophy awards, and Hall of Fame status"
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
            "score": score, "confidence": "medium" if isinstance(anchor, (int, float)) else record["confidence"],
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
    recognition["provisionalPlayerCount"] = sum(
        1 for value in recognition_players.values()
        if value.get("source") in ("nhl-player-directory-provisional-v1", "provisional-default")
    )
    recognition["evidenceBackedPlayerCount"] = len(recognition_players) - recognition["provisionalPlayerCount"]
    recognition["coveragePercent"] = round(
        100.0 * recognition["evidenceBackedPlayerCount"] / max(1, len(master)), 2
    )
    recognition["provisionalCoveragePercent"] = round(
        100.0 * recognition["provisionalPlayerCount"] / max(1, len(master)), 2
    )
    recognition_path.write_text(json.dumps(recognition, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "nhl_coverage": coverage["NHL"], "source_rows": source_rows,
        "career_profiles": len(profiles), "recognition_scored_total": len(recognition_players),
    }, indent=2))

if __name__ == "__main__":
    main()
