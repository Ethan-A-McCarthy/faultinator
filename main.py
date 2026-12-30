##CLI i/o for now 
## will probably make web part later 
from riotAPIs import get_account_info, get_match_history, get_single_match, get_match_timeline
#from analyzer import calculate_score, load_yaml, scoring, extract_stats
import requests
import pandas as pd
import time 
import collector

def main():
    
    get_ranked_list = collector.get_ranked_list("NA1", "DIAMOND", "I")
    print(get_ranked_list)
    
    #so the total score is stored with the results so if i want to i can look at which constraints are maybe too heavy or too light 
    #but accesssing might be a little weird since its nested in the results dict
    
    
    
    

if  __name__ == "__main__":
    main()
    