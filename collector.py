import os, time, logging
import psycopg
import requests 
from dotenv import load_dotenv
from riotAPIs import get_account_info, get_match_history, get_single_match, get_match_timeline

load_dotenv()
log = logging.getLogger("collector")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

API_KEY = os.getenv('RIOT_API_KEY')
HEADER = {"X-Riot-Token": API_KEY}

BASE_ACCOUNT = "https://americas.api.riotgames.com"
BASE_MATCH = "https://americas.api.riotgames.com"
BASE_SUMMONER = "https://na1.api.riotgames.com"

def routing_value_match_account(region:str) -> str:
    region = region.lower()
    match(region):
        case "na1" | "br1" | "la1" | "la2":
            return "https://americas.api.riotgames.com"   
        case "kr" | "jp1":
            return "https://asia.api.riotgames.com"
        case "eun1" | "euw1" | "tr1" | "ru" | "me1":
            return "https://europe.api.riotgames.com"
        case "oc1" | "sg2" | "vn2" | "tw2":
            return "https://sea.api.riotgames.com"

def routing_value_leaguev4(region:str) -> str:
    region = region.lower()
    return f"https://{region}.api.riotgames.com"


def get_ranked_list(region:str, tier:str, division:str) -> list:
    route = routing_value_leaguev4(region)
    url = f"{route}/lol/league/v4/entries/RANKED_SOLO_5v5/{tier}/{division}"
    params = {"page": 1}
    response = requests.get(url, headers=HEADER, params=params)
    response.raise_for_status()
    entries = response.json()
    result = []
    for e in entries:
        result.append([e["puuid"], region,e["rank"], e["tier"], e["leaguePoints"]])
        return result
    
def get_tier_division_for_puuid(puuid:str, region:str) -> tuple:
    route = routing_value_leaguev4(region)
    url = f"{route}/lol/league/v4/entries/by-puuid/{puuid}"  
    response = requests.get(url, headers=HEADER)
    response.raise_for_status()
    entries = response.json()
    for e in entries:
        if e["queueType"] == "RANKED_SOLO_5x5":
            return (e["tier"], e["rank"])
    return (None, None)

def get_match_ids_for_puuid(puuid:str, count:int=20, start:int=0) -> list:
    route = routing_value_match_account("NA1")  # default to NA1, nearest server for me and can still get matches from other regions
    url = f"{route}/lol/match/v5/matches/by-puuid/{puuid}/ids"
    params = {"start": start, "count": count}
    response = requests.get(url, headers=HEADER, params=params)
    response.raise_for_status()
    return response.json()

def parse_match(match, rank_lookup):
    info = match["info"]
    mins = info["gameDuration"] / 60
    parts = info["participants"]
    team_dmg, team_kills, team_deaths = {}, {}, {}
    for p in parts:
        t = p["teamId"]
        team_dmg[t]    = team_dmg.get(t, 0)    + p["totalDamageDealtToChampions"]
        team_kills[t]  = team_kills.get(t, 0)  + p["kills"]
        team_deaths[t] = team_deaths.get(t, 0) + p["deaths"]

    by_role = {(p["teamId"], p["teamPosition"]): p["championName"] for p in parts}
    rows = []
    for p in parts:
        t = p["teamId"]
        cs = p["totalMinionsKilled"] + p["neutralMinionsKilled"]
        enemy_team = 200 if t == 100 else 100
        tier, div = get_tier_division_for_puuid(p["puuid"], rank_lookup.get(p["puuid"], "NA1"))
        rows.append({
            "match_id": match["metadata"]["matchId"], "puuid": p["puuid"], "team_id": t,
            "champion_id": p["championId"], "champion": p["championName"],
            "role": p["teamPosition"], "enemy_champion": by_role.get((enemy_team, p["teamPosition"])),
            "rank_tier": tier, "rank_division": div, "win": p["win"],
            "kills": p["kills"], "deaths": p["deaths"], "assists": p["assists"], "cs": cs,
            "gold_earned": p["goldEarned"], "damage_to_champs": p["totalDamageDealtToChampions"],
            "damage_taken": p["totalDamageTaken"], "vision_score": p["visionScore"],
            "wards_placed": p["wardsPlaced"], "wards_killed": p["wardsKilled"],
            "control_wards": p["visionWardsBoughtInGame"],
            "cs_per_min": cs / mins, "vision_per_min": p["visionScore"] / mins,
            "gold_per_min": p["goldEarned"] / mins,
            "dpm": p["totalDamageDealtToChampions"] / mins,
            "kda": (p["kills"] + p["assists"]) / max(p["deaths"], 1),
            "damage_share": p["totalDamageDealtToChampions"] / max(team_dmg[t], 1),
            "death_share": p["deaths"] / max(sum(team_deaths.values()), 1),
            "kill_participation": (p["kills"] + p["assists"]) / max(team_kills[t], 1),
        })
    return info, rows

def save_match(conn, match, rows, info):
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO matches (match_id, platform, queue_id, patch, game_version, duration_s, created_at)
            VALUES (%s,%s,%s,%s,%s,%s, to_timestamp(%s/1000.0))
            ON CONFLICT DO NOTHING
        """, (match["metadata"]["matchId"], info["platformId"], info["queueId"],
              ".".join(info["gameVersion"].split(".")[:2]), info["gameVersion"],
              info["gameDuration"], info["gameCreation"]))
        for r in rows:
            cur.execute("INSERT INTO players (puuid) VALUES (%s) ON CONFLICT DO NOTHING", (r["puuid"],))
        cols = list(rows[0].keys())
        cur.executemany(
            f"INSERT INTO participants ({','.join(cols)}) VALUES ({','.join('%('+c+')s' for c in cols)}) "
            "ON CONFLICT DO NOTHING", rows)
    conn.commit()