#!/usr/bin/env python3
"""Build evidence-derived career profiles and a first-pass recognition proxy.

This is deliberately transparent: measurable career evidence is a proxy for
recognition, not a public-awareness survey. Missing source coverage stays
provisional. All downloads are public and require no API key.
"""
from __future__ import annotations
import csv, io, json, math, re, unicodedata, urllib.request, urllib.error, urllib.parse
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
HEADERS={"User-Agent":"RosterRushEvidenceIndex/1.0 (public research project)"}
URLS={
 "mlb_people":"https://raw.githubusercontent.com/cbwinslow/lahman-database-csv/main/data/People.csv",
 "mlb_awards":"https://raw.githubusercontent.com/cbwinslow/lahman-database-csv/main/data/AwardsPlayers.csv",
 "mlb_allstar":"https://raw.githubusercontent.com/cbwinslow/lahman-database-csv/main/data/AllstarFull.csv",
 "mlb_hof":"https://raw.githubusercontent.com/cbwinslow/lahman-database-csv/main/data/HallOfFame.csv",
 "mlb_batting":"https://raw.githubusercontent.com/cbwinslow/lahman-database-csv/main/data/Batting.csv",
 "mlb_pitching":"https://raw.githubusercontent.com/cbwinslow/lahman-database-csv/main/data/Pitching.csv",
 "nba_totals":"https://raw.githubusercontent.com/sumitrodatta/bball-reference-datasets/master/Data/Player%20Totals.csv",
 "nba_allstar":"https://raw.githubusercontent.com/sumitrodatta/bball-reference-datasets/master/Data/All-Star%20Selections.csv",
 "nba_teams":"https://raw.githubusercontent.com/sumitrodatta/bball-reference-datasets/master/Data/End%20of%20Season%20Teams.csv",
 "nba_awards":"https://raw.githubusercontent.com/sumitrodatta/bball-reference-datasets/master/Data/Player%20Award%20Shares.csv",
 "nba_career":"https://raw.githubusercontent.com/sumitrodatta/bball-reference-datasets/master/Data/Player%20Career%20Info.csv",
 "nhl_stats":"https://records.nhl.com/site/api/skater-career-scoring-regular-season and /goalie-career-stats (all-time regular-season career totals)",
 "nhl_allstar":"https://records.nhl.com/site/api/all-star-skater-career-stats and /all-star-goaltender-career-stats",
 "nhl_hof":"https://records.nhl.com/site/api/hof/players",
 "nhl_awards":"https://records.nhl.com/site/api/award-details and /trophy",
 "nfl_register":"https://github.com/NossaGTS/pfyscraper/blob/main/data/player_list.csv (PFR-derived historical career register)",
 "nfl_stats":"https://github.com/NossaGTS/pfyscraper/blob/main/data/player_stats.csv (all-era Pro Football Reference-derived career totals)",
 "nfl_draft":"https://github.com/nflverse/nflverse-data/releases/download/draft_picks/draft_picks.csv (PFR career honors and value, drafted players 1980 onward)",
 "nfl_career_stats":"https://raw.githubusercontent.com/NossaGTS/pfyscraper/main/data/player_stats.csv (PFR-derived all-era career totals)",

}
def fetch_csv(key):
    req=urllib.request.Request(URLS[key],headers=HEADERS)
    with urllib.request.urlopen(req,timeout=120) as r: raw=r.read()
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig",errors="replace"))))
def norm(s):
    s=unicodedata.normalize("NFKD",str(s or "").casefold())
    s="".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]","",s)
def num(row,*keys):
    for k in keys:
        v=row.get(k)
        try:
            if v not in (None,"","NA","nan","NaN"): return float(v)
        except (TypeError,ValueError): pass
    return 0.0
def add(store,key,field,value):
    if key and value: store[key][field]+=value
def percentile(values):
    if len(values)<2: return {k:50.0 for k in values}
    ordered=sorted((v,k) for k,v in values.items())
    n=len(ordered); out={}
    i=0
    while i<n:
        j=i+1
        while j<n and ordered[j][0]==ordered[i][0]: j+=1
        p=100*((i+j-1)/2)/(n-1)
        for _,k in ordered[i:j]: out[k]=p
        i=j
    return out
def safe_rows(key,minimum):
    rows=fetch_csv(key)
    if len(rows)<minimum: raise RuntimeError(f"{key} source unexpectedly small: {len(rows)}")
    return rows

profiles={}
def profile(league,key,source,era,confidence="medium"):
    p=profiles.setdefault(league+":"+key,{"league":league,"name":source,"era":era,"confidence":confidence,"evidence":defaultdict(float),"sources":set()})
    p["sources"].add(source)
    return p
# MLB: Lahman/SABR IDs link every table, avoiding name collisions.
people=safe_rows("mlb_people",20000)
mlb_id={r.get("playerID"):r for r in people}
mlb={}
def mp(pid):
    person=mlb_id.get(pid)
    if not person: return None
    k=norm((person.get("nameFirst","")+" "+person.get("nameLast","")).strip())
    if not k:return None
    era=int((person.get("debut") or "")[:4]) if (person.get("debut") or "")[:4].isdigit() else 0
    q=mlb.setdefault(k,{"name":(person.get("nameFirst","")+" "+person.get("nameLast","")).strip(),"era":era,"gp":0,"bat":defaultdict(float),"pit":defaultdict(float),"awards":0,"allstar":0,"hof":0})
    return q
for r in safe_rows("mlb_batting",100000):
    q=mp(r.get("playerID"))
    if q:
        q["gp"]+=num(r,"G")
        for f in ("H","HR","R","RBI","SB","BB","2B","3B"): q["bat"][f]+=num(r,f)
for r in safe_rows("mlb_pitching",50000):
    q=mp(r.get("playerID"))
    if q:
        q["gp"]+=num(r,"G")
        for f in ("W","SV","SO","IPouts","SHO","CG"): q["pit"][f]+=num(r,f)
for r in safe_rows("mlb_awards",5000):
    q=mp(r.get("playerID"))
    if q:
        award=(r.get("awardID") or "").lower()
        weights={"most valuable player":12,"cy young award":12,"rookie of the year":8,"gold glove":3,"silver slugger":3,"triple crown":12,"manager of the year":0}
        q["awards"]+=next((w for a,w in weights.items() if a in award),1 if "all-star" in award else 0.5)
for r in safe_rows("mlb_allstar",1000):
    q=mp(r.get("playerID"))
    if q:q["allstar"]+=1
for r in safe_rows("mlb_hof",1000):
    q=mp(r.get("playerID"))
    if q and r.get("inducted")=="Y" and r.get("category")=="Player":q["hof"]=1
for k,q in mlb.items():
    p=profile("MLB",k,q["name"],q["era"],"high")
    ev=p["evidence"]; ev["awards"]=q["awards"];ev["allstar"]=q["allstar"];ev["hof"]=q["hof"];ev["games"]=q["gp"]
    ev["production"]=sum(math.log1p(q["bat"][x])*w for x,w in {"H":.25,"HR":1.0,"R":.18,"RBI":.18,"SB":.15,"BB":.08}.items())+sum(math.log1p(q["pit"][x])*w for x,w in {"W":.8,"SV":.5,"SO":.3,"IPouts":.025,"SHO":1.0}.items())
# NBA: season totals + independent accolades / HOF flags.
nba={}
for r in safe_rows("nba_career",4000):
    k=norm(r.get("player"))
    if k:nba[k]={"name":r.get("player"),"era":int(num(r,"from") or 0),"gp":0,"stats":defaultdict(float),"allstar":0,"teams":0,"awards":0,"hof":1 if r.get("hof","").lower()=="true" else 0}
for r in safe_rows("nba_totals",5000):
    k=norm(r.get("player"))
    if not k:continue
    q=nba.setdefault(k,{"name":r.get("player"),"era":int(num(r,"season") or 0),"gp":0,"stats":defaultdict(float),"allstar":0,"teams":0,"awards":0,"hof":0})
    for f in ("g","pts","trb","ast","stl","blk","mp"):q["stats"][f]+=num(r,f)
    q["gp"]+=num(r,"g")
for r in safe_rows("nba_allstar",100):
    k=norm(r.get("player"))
    if k in nba:nba[k]["allstar"]+=1
for r in safe_rows("nba_teams",100):
    k=norm(r.get("player"))
    if k in nba:
        typ=(r.get("type") or "").lower()
        nba[k]["teams"]+=3 if "all-nba" in typ else 1.5 if "all-defense" in typ else 0.5
for r in safe_rows("nba_awards",100):
    k=norm(r.get("player"))
    if k in nba:
        award=(r.get("award") or "").lower()
        share=num(r,"share")
        nba[k]["awards"]+=share*(12 if "mvp" in award else 8 if "dpoy" in award or "roy" in award else 4)
for k,q in nba.items():
    p=profile("NBA",k,q["name"],q["era"],"high")
    ev=p["evidence"];ev["awards"]=q["awards"]+q["teams"];ev["allstar"]=q["allstar"];ev["hof"]=q["hof"];ev["games"]=q["gp"]
    ev["production"]=sum(math.log1p(q["stats"][x])*w for x,w in {"pts":.30,"trb":.18,"ast":.20,"stl":.12,"blk":.12,"mp":.015}.items())
# NHL: NHL Records API career totals, separate skater and goalie reports.
# These are all-time career tables and avoid the Stats REST season-filter
# canonical-order issues. Pagination uses the Records API's {data,total} shape.
def fetch_json(url):
    req=urllib.request.Request(url,headers=HEADERS)
    try:
        with urllib.request.urlopen(req,timeout=120) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail=exc.read().decode("utf-8",errors="replace")[:500]
        raise RuntimeError(f"NHL Records API {exc.code} for {url}: {detail}") from exc
def nhl_player_id(value):
    if value in (None,""): return ""
    try: return str(int(float(value)))
    except (TypeError,ValueError): return str(value).strip()
def nhl_records(endpoint,minimum=500):
    rows=[];start_at=0;page_size=1000;total=None
    while total is None or start_at<total:
        params=urllib.parse.urlencode({"start":str(start_at),"limit":str(page_size)})
        payload=fetch_json(f"https://records.nhl.com/site/api/{endpoint}?{params}")
        batch=payload.get("data",[])
        if not isinstance(batch,list): raise RuntimeError(f"Invalid NHL Records payload for {endpoint}")
        total=int(payload.get("total",len(batch)))
        rows.extend(batch)
        if not batch: break
        start_at+=len(batch)
        if start_at>50000: raise RuntimeError(f"NHL Records {endpoint} exceeded safety row limit")
    if len(rows)<minimum: raise RuntimeError(f"NHL Records {endpoint} unexpectedly small: {len(rows)}")
    return rows
nhl={}
nhl_id_to_key={}
nhl_rows_total={}
for kind,endpoint in (("skater","skater-career-scoring-regular-season"),("goalie","goalie-career-stats")):
    rows=nhl_records(endpoint)
    nhl_rows_total[kind]=len(rows)
    for r in rows:
        first=r.get("first_name") or r.get("firstName") or ""
        last=r.get("last_name") or r.get("lastName") or ""
        # Records career tables include franchise-specific rows as well as one
        # all-franchise career row (franchise_id is null). Keep only the latter
        # to avoid counting the same career once per team plus once overall.
        franchise=r.get("franchise_id",r.get("franchiseId"))
        if franchise not in (None,"","null"): continue
        name=(str(first)+" "+str(last)).strip() or r.get("player_name") or r.get("full_name")
        k=norm(name)
        if not k: continue
        first_season=int(num(r,"first_season_for_game_type","firstSeasonForGameType") or 0)
        last_season=int(num(r,"last_season_for_game_type","lastSeasonForGameType") or 0)
        era=first_season//10000 if first_season else 0
        span=max(0,(last_season//10000)-(first_season//10000)+1) if last_season and first_season else 0
        q=nhl.setdefault(k,{"name":name,"era":era,"gp":0,"production":0.0,"goalie":False,"seasons":0})
        player_id=nhl_player_id(r.get("player_id") or r.get("playerId"))
        if player_id: nhl_id_to_key[player_id]=k
        q["gp"]=max(q["gp"],num(r,"games_played","gamesPlayed"))
        q["seasons"]=max(q["seasons"],span,int(num(r,"seasons_played","seasonsPlayed") or 0))
        if not q["era"] or (era and era<q["era"]): q["era"]=era
        if kind=="skater":
            raw=math.log1p(num(r,"points"))+math.log1p(num(r,"goals"))*.35+math.log1p(num(r,"assists"))*.25
            q["production"]=max(q["production"],raw)
        else:
            q["goalie"]=True
            raw=math.log1p(num(r,"wins"))*.9+math.log1p(num(r,"shutouts"))*1.2+math.log1p(num(r,"saves"))*.03
            q["production"]=max(q["production"],raw)
if len(nhl)<5000:
    raise RuntimeError(f"NHL career player coverage unexpectedly small: {len(nhl)}, rows={nhl_rows_total}")
for k,q in nhl.items():
    p=profile("NHL",k,q["name"],q["era"],"high")
    ev=p["evidence"];ev["games"]=q["gp"];ev["production"]=q["production"];ev["seasons"]=q["seasons"];ev["goalie"]=1 if q["goalie"] else 0
# NHL All-Star selections and Hockey Hall of Fame are independent honor signals.
for endpoint in ("all-star-skater-career-stats","all-star-goaltender-career-stats"):
    rows=nhl_records(endpoint,minimum=50)
    for r in rows:
        name=r.get("full_name") or ((str(r.get("first_name") or "")+" "+str(r.get("last_name") or "")).strip())
        player_id=nhl_player_id(r.get("player_id") or r.get("playerId"))
        k=nhl_id_to_key.get(player_id) or norm(name)
        if k in nhl:
            nhl[k]["allstar"]=nhl[k].get("allstar",0)+max(1,num(r,"games_played"))
# NHL award winners add independent trophy evidence. Trophy IDs are
# resolved through the NHL's own trophy catalogue rather than guessed.
trophy_rows=nhl_records("trophy",minimum=10)
trophy_names={str(r.get("id")):(r.get("name") or r.get("short_name") or "").casefold() for r in trophy_rows}
award_rows=nhl_records("award-details",minimum=100)
major_trophies=("hart","conn smythe","norris","vezina","calder","selke","art ross","rocket richard","ted lindsay","lester b. pearson")
for r in award_rows:
    player_id=nhl_player_id(r.get("player_id") or r.get("playerId"))
    k=nhl_id_to_key.get(player_id)
    if k in nhl:
        trophy=trophy_names.get(str(r.get("trophy_id") or r.get("trophyId") or ""),"")
        weight=4.0 if any(term in trophy for term in major_trophies) else 1.0
        nhl[k]["awards"]=nhl[k].get("awards",0)+weight
hof_rows=nhl_records("hof/players",minimum=1)
for r in hof_rows:
    player_id=nhl_player_id(r.get("player_id") or r.get("playerId"))
    k=nhl_id_to_key.get(player_id) or norm(r.get("misc_full_name"))
    if k in nhl: nhl[k]["hof"]=1
for k,q in nhl.items():
    p=profiles.get("NHL:"+k)
    if p:
        p["evidence"]["allstar"]=q.get("allstar",0)
        p["evidence"]["hof"]=q.get("hof",0)
        p["evidence"]["awards"]=q.get("awards",0)
def nfl_position_group(value):
    p=str(value or "").upper().strip()
    if p in {"QB","QUARTERBACK"}: return "QB"
    if p in {"RB","HB","FB","TB","RUNNING BACK","FULLBACK"}: return "RB"
    if p in {"WR","WIDE RECEIVER"}: return "WR"
    if p in {"TE","TIGHT END"}: return "TE"
    if p in {"C","G","T","OT","OG","OL","CENTER","GUARD","TACKLE","OFFENSIVE LINE"}: return "OL"
    if p in {"DE","DT","NT","DL","EDGE","DEFENSIVE LINE"}: return "DL"
    if p in {"LB","ILB","OLB","MLB","LINEBACKER"}: return "LB"
    if p in {"CB","S","FS","SS","DB","SAFETY","CORNERBACK","DEFENSIVE BACK"}: return "DB"
    if p in {"K","P","LS","PK","KICKER","PUNTER","LONG SNAPPER"}: return "K/P"
    return "Other"
# NFL: PFR-derived historical player register gives career spans across eras;
# nflverse supplies detailed production from 1999 onward.
pfr_url="https://raw.githubusercontent.com/NossaGTS/pfyscraper/main/data/player_list.csv"
req=urllib.request.Request(pfr_url,headers=HEADERS)
with urllib.request.urlopen(req,timeout=180) as response:
    pfr_rows=list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig",errors="replace"))))
if len(pfr_rows)<20000:
    raise RuntimeError(f"NFL historical player register unexpectedly small: {len(pfr_rows)}")
nfl={}
for r in pfr_rows:
    name=r.get("name");k=norm(name)
    if not k: continue
    begin=num(r,"career_begin");end=num(r,"career_end")
    q=nfl.setdefault(k,{"name":name,"era":int(begin or 0),"games":0,"production":0.0,"seasons":0,"position":r.get("position","")})
    if begin and end:q["seasons"]=max(q["seasons"],int(end-begin+1))
    q["position"]=q.get("position") or r.get("position","")
# Drafted-player career honors and approximate value from nflverse/PFR (1980 onward).
# This adds Hall of Fame, All-Pro, Pro Bowl, and career value signals.
draft_url="https://github.com/nflverse/nflverse-data/releases/download/draft_picks/draft_picks.csv"
req=urllib.request.Request(draft_url,headers=HEADERS)
with urllib.request.urlopen(req,timeout=180) as response:
    draft_rows=list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig",errors="replace"))))
if len(draft_rows)<8000:
    raise RuntimeError(f"NFL draft-pick evidence unexpectedly small: {len(draft_rows)}")
for r in draft_rows:
    name=r.get("pfr_player_name") or r.get("name_display") or r.get("player_name")
    k=norm(name)
    if not k: continue
    q=nfl.setdefault(k,{"name":name,"era":int(num(r,"season") or 0),"games":0,"production":0.0,"seasons":0,"awards":0,"hof":0,"position":r.get("position","")})
    hof=str(r.get("hof","")).strip().lower() in ("true","1","yes","y")
    q["hof"]=max(q.get("hof",0),1 if hof else 0)
    q["position"]=q.get("position") or r.get("position","")
    q["awards"]=q.get("awards",0)+num(r,"allpro")*6+num(r,"probowls")*1.5
    q["production"]+=num(r,"w_av","av")
# PFR-derived career totals provide all-era NFL production in one source.
pfr_stats_url="https://raw.githubusercontent.com/NossaGTS/pfyscraper/main/data/player_stats.csv"
req=urllib.request.Request(pfr_stats_url,headers=HEADERS)
with urllib.request.urlopen(req,timeout=180) as response:
    pfr_stats=list(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig",errors="replace"))))
if len(pfr_stats)<20000:
    raise RuntimeError(f"NFL historical career stats unexpectedly small: {len(pfr_stats)}")
for r in pfr_stats:
    name=r.get("name");k=norm(name)
    if not k:continue
    begin=num(r,"career_begin");end=num(r,"career_end")
    q=nfl.setdefault(k,{"name":name,"era":int(begin or 0),"games":0,"production":0.0,"seasons":0,"awards":0,"hof":0,"position":r.get("position","")})
    q["games"]+=num(r,"games_reg")+num(r,"games_post")
    q["position"]=q.get("position") or r.get("position","")
    if begin and end:q["seasons"]=max(q["seasons"],int(end-begin+1))
    weights={"pass_yds":.002,"pass_td":.8,"rush_yds":.006,"rush_td":1.0,"rec_yds":.006,"rec_td":1.0,"rec":.04,"def_int":1.0,"sacks":1.0,"tackles_combined":.04,"punt_ret_yds":.003,"kick_ret_yds":.003}
    for stat,weight in weights.items():
        q["production"]+=weight*(num(r,stat+"_reg")+num(r,stat+"_post"))
# Add nflverse's season-level feed for modern active players and names that
# are absent from the all-era PFR career table. Do not double-count modern
# production for players already covered by PFR career totals.
pfr_stats_keys={norm(r.get("name")) for r in pfr_stats if norm(r.get("name"))}
nflverse_seasons=defaultdict(set)
nfl_rows=[]
for season in range(1999,2027):
    url=f"https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_regpost_{season}.csv"
    req=urllib.request.Request(url,headers=HEADERS)
    try:
        with urllib.request.urlopen(req,timeout=120) as response:
            nfl_rows.extend(csv.DictReader(io.StringIO(response.read().decode("utf-8-sig",errors="replace"))))
    except urllib.error.HTTPError as exc:
        if exc.code != 404: raise
if len(nfl_rows)<10000:
    raise RuntimeError(f"nflverse regular+postseason data unexpectedly small: {len(nfl_rows)} rows")
for r in nfl_rows:
    name=r.get("player_display_name") or r.get("display_name") or r.get("player_name") or r.get("player")
    k=norm(name)
    if not k: continue
    if k in pfr_stats_keys:
        # PFR career totals omit kicking, so retain the NFL's kicker-specific
        # field-goal / extra-point evidence without duplicating other stats.
        nfl[k]["production"]+=num(r,"fg_made")*.5+num(r,"pat_made")*.1+num(r,"gwfg_made")*1.5
        continue
    q=nfl.setdefault(k,{"name":name,"era":int(num(r,"season") or 0),"games":0,"production":0.0,"seasons":0,"awards":0,"hof":0,"position":r.get("position") or r.get("position_group","")})
    q["games"]+=num(r,"games","games_played","gp")
    q["position"]=q.get("position") or r.get("position") or r.get("position_group","")
    season=int(num(r,"season") or 0)
    if season:nflverse_seasons[k].add(season)
    weights={"passing_yards":.002,"passing_tds":.8,"rushing_yards":.006,"rushing_tds":1.0,"receiving_yards":.006,"receiving_tds":1.0,"receptions":.04,"sacks":1.0,"interceptions":1.0,"passing_interceptions":.6,"tackles":.04,"def_sacks":1.0,"def_interceptions":1.0,"punt_return_yards":.003,"kickoff_return_yards":.003,"fg_made":.5,"pat_made":.1,"gwfg_made":1.5}
    q["production"]+=sum(num(r,field)*weight for field,weight in weights.items())
for k,seasons in nflverse_seasons.items():
    nfl[k]["seasons"]=max(nfl[k]["seasons"],len(seasons))
for k,q in nfl.items():
    group=nfl_position_group(q.get("position"))
    p=profile("NFL",k,q["name"],q["era"],"low" if group in ("OL","K/P","Other") else ("high" if q["seasons"] else "medium"))
    p["positionGroup"]=group
    ev=p["evidence"];ev["games"]=q["games"];ev["production"]=math.log1p(max(0.0,q["production"]));ev["seasons"]=q["seasons"];ev["awards"]=q.get("awards",0);ev["hof"]=q.get("hof",0)
# Convert raw evidence into league/era percentiles. NFL scores are adjusted
# within position groups, then blended with the full-league percentile.
by_league=defaultdict(list)
for key,p in profiles.items():
    e=p["evidence"]
    raw=math.log1p(e["awards"])*1.8+math.log1p(e["allstar"])*1.2+e["hof"]*2.5+math.log1p(e["production"])*1.0+math.log1p(e["games"])*.45+math.log1p(e["seasons"])*.25
    p["rawEvidence"]=raw
    era=p["era"]
    cohort=(era//10)*10 if era>=1900 else 0
    by_league[p["league"]].append((key,raw,cohort))
results={}
for league,items in by_league.items():
    overall=percentile({k:v for k,v,_ in items})
    if league=="NFL":
        groups=defaultdict(list)
        for key,value,cohort in items:
            groups[profiles[key].get("positionGroup","Other")].append((key,value,cohort))
        for group,group_items in groups.items():
            group_overall=percentile({k:v for k,v,_ in group_items})
            cohorts=defaultdict(dict)
            for k,v,cohort in group_items: cohorts[cohort][k]=v
            for k,v,cohort in group_items:
                era_score=percentile(cohorts[cohort])[k] if len(cohorts[cohort])>=15 else group_overall[k]
                score=round(.50*era_score+.25*group_overall[k]+.25*overall[k])
                p=profiles[k]
                results[k]={"score":score,"confidence":p["confidence"],"source":"career-evidence-v1","era":p["era"],"positionGroup":group,"evidence":{a:round(b,2) for a,b in p["evidence"].items()},"sources":sorted(p["sources"])}
    else:
        cohorts=defaultdict(dict)
        for k,v,cohort in items: cohorts[cohort][k]=v
        for k,v,cohort in items:
            within=percentile(cohorts[cohort])[k] if len(cohorts[cohort])>=15 else overall[k]
            score=round(.65*within+.35*overall[k])
            p=profiles[k]
            results[k]={"score":score,"confidence":p["confidence"],"source":"career-evidence-v1","era":p["era"],"evidence":{a:round(b,2) for a,b in p["evidence"].items()},"sources":sorted(p["sources"])}
# Match source evidence to the actual roster/name database by exact normalized full name.
master=json.loads((ROOT/"players.json").read_text(encoding="utf-8"))+json.loads((ROOT/"current_players.json").read_text(encoding="utf-8"))
matched={}
for person in master:
    k=person["league"]+":"+norm(person["name"])
    if k in results:matched[k]=results[k]
coverage={l:sum(1 for p in master if p["league"]==l and l+":"+norm(p["name"]) in matched) for l in ("NFL","NBA","MLB","NHL")}
counts={l:sum(1 for p in master if p["league"]==l) for l in ("NFL","NBA","MLB","NHL")}
payload={"version":1,"generatedAt":__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),"method":"career-evidence proxy; award/accolade, career production, longevity; percentiles blended within 10-year era cohort and full league","coverage":{l:{"matched":coverage[l],"players":counts[l],"percent":round(100*coverage[l]/max(1,counts[l]),2)} for l in counts},"players":matched,"sources":URLS}
(ROOT/"career_evidence.json").write_text(json.dumps(payload,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
# Evidence scores become the recognition estimate when available. Curated anchors are
# retained only as a fallback/calibration reference; never overwrite evidence.
anchors=json.loads((ROOT/"recognition_anchors.json").read_text(encoding="utf-8"))["players"]
anchor_map={}
for name,score in anchors.items():
    for league in ("NFL","NBA","MLB","NHL"):
        key=league+":"+norm(name)
        if key in matched:anchor_map[key]=score
old=json.loads((ROOT/"recognition.json").read_text(encoding="utf-8"))
out={}
for key,rec in matched.items():
    # The reviewed anchors are the only direct name-recognition calibration
    # labels currently available. Keep the career evidence transparent, but
    # weight those human calibration labels heavily where they exist.
    anchor=anchor_map.get(key)
    calibrated=round(.25*rec["score"]+.75*anchor) if anchor is not None else rec["score"]
    out[key]={"score":calibrated,"confidence":"medium" if anchor is not None else rec["confidence"],"source":"career-evidence-v1","calibration":"75% reviewed recognition anchor + 25% career evidence" if anchor is not None else "career evidence percentile"}
for key,score in old.get("players",{}).items():
    if key not in out:out[key]=score
recognition={"version":3,"scale":"0-100; higher means stronger career evidence and is used as a recognition proxy, not measured public awareness","methodology":"Evidence-based career proxy generated from league career stats, awards and longevity. It is not a direct survey of name recognition. See RECOGNITION_METHODOLOGY.md.","defaultRecognitionScore":55,"defaultConfidence":"low","playerCount":len(master),"scoredPlayerCount":len(out),"coveragePercent":round(100*len(out)/max(1,len(master)),2),"players":out}
(ROOT/"recognition.json").write_text(json.dumps(recognition,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"coverage":payload["coverage"],"recognition_coverage_percent":recognition["coveragePercent"],"scored":len(out)},indent=2))
