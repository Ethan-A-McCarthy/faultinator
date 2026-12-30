##CLI i/o for now 
## will probably make web part later 
from riotAPIs import get_account_info, get_match_history, get_single_match, get_match_timeline
#from analyzer import calculate_score, load_yaml, scoring, extract_stats
import requests
import pandas as pd
import time 
import collector
import psycopg
import requests 
import os

DATABASE_URL = os.getenv("DATABASE_URL")


def test_database():
    print("Testing database connection...")
    test_puuid = collector.test_database_connection()
    print(f"Database connection OK; insert/read/delete succeeded ({test_puuid}).")


def main():
    #ranked_list = collector.get_ranked_list("na1", "DIAMOND", "I")
    #puuid = ranked_list[0][0]
    #test_match = collector.get_match_ids_for_puuid(puuid)[0]
    #print(test_match)
    
    match_id = "NA1_5688588817"
    info, rows = collector.parse_match(match_id)
    
    
    with psycopg.connect(DATABASE_URL) as conn:
        collector.save_match(conn, rows, info)
        


if __name__ == "__main__":
    main()
