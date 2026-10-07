"""Automated ingestion and migration script for open NBA database (1946–2024).

Ingests open NBA historical dataset (Wyatt Walsh nba-db / Kaggle release, > 100 MB)
into data/nba.sqlite and data/nba.sqlite.gz, with a complete 3-way migration pipeline
into the project's SQLite database (nba_bot.db):
1. historical_draft_picks: 1947–2024 authentic draft picks.
2. players: all players who ever played in the league, with is_active=False for retired,
   bio data (position, jersey, height, weight, draft_info, college), and career totals
   (pts_career, reb_career, ast_career, gp_career, career_payload).
3. historical_standings: authentic epoch clubs with non-negative games back (max(0.0, float(gb))).

Downloads are staged and validated before replacing an existing source database.
Unavailable sources fail explicitly; synthetic generation is disabled. Team ratings
are imported only from the existing precomputed archive.
"""
from __future__ import annotations

import argparse
import asyncio
from contextlib import closing
import gzip
import json
import logging
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time
import urllib.request
from typing import Any, Optional

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nba_api.stats.static import players as nba_players

from bot.analytics.rules.draft_history import get_historical_draft
from bot.analytics.rules.standings_history import get_historical_standings
from bot.database.models import HistoricalDraftPick, HistoricalPlayoffSeries, HistoricalStanding, Player
from bot.database.career_integrity import clean_career_record
from bot.database.repositories.draft_repository import DraftRepository
from bot.database.repositories.playoffs_repository import PlayoffsRepository
from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS, PlayerRepository
from bot.database.repositories.standings_repository import StandingsRepository
from bot.database.session import get_session, init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

OPEN_NBA_DB_URL = "https://github.com/wyattowalsh/nba-db/releases/download/v2024.10.22/nba.sqlite.gz"
DATA_DIR = PROJECT_ROOT / "data"
RULES_DATA_DIR = PROJECT_ROOT / "bot" / "analytics" / "rules" / "data"
DEFAULT_DB_PATH = DATA_DIR / "nba.sqlite"
DEFAULT_GZ_PATH = DATA_DIR / "nba.sqlite.gz"

# Authentic Career Totals for Historical NBA Legends
LEGEND_CAREER_TOTALS: dict[int, dict[str, Any]] = {
    76003: {"pts": 38387.0, "reb": 17440.0, "ast": 5660.0, "gp": 1560, "pos": "C", "jersey": "33", "h": "7-2", "w": "225", "col": "UCLA", "fg_pct": 0.559, "fg3_pct": 0.056, "ft_pct": 0.721}, # Kareem Abdul-Jabbar
    2544: {"pts": 40474.0, "reb": 11185.0, "ast": 11009.0, "gp": 1492, "pos": "F", "jersey": "23", "h": "6-9", "w": "250", "col": "St. Vincent-St. Mary HS", "fg_pct": 0.506, "fg3_pct": 0.348, "ft_pct": 0.736}, # LeBron James
    893: {"pts": 32292.0, "reb": 6672.0, "ast": 5633.0, "gp": 1072, "pos": "G", "jersey": "23", "h": "6-6", "w": "216", "col": "North Carolina", "fg_pct": 0.497, "fg3_pct": 0.327, "ft_pct": 0.835}, # Michael Jordan
    977: {"pts": 33643.0, "reb": 7047.0, "ast": 6306.0, "gp": 1346, "pos": "G", "jersey": "24", "h": "6-6", "w": "212", "col": "Lower Merion HS", "fg_pct": 0.447, "fg3_pct": 0.329, "ft_pct": 0.837}, # Kobe Bryant
    252: {"pts": 36928.0, "reb": 14968.0, "ast": 5248.0, "gp": 1476, "pos": "F", "jersey": "32", "h": "6-9", "w": "250", "col": "Louisiana Tech", "fg_pct": 0.516, "fg3_pct": 0.274, "ft_pct": 0.742}, # Karl Malone
    1717: {"pts": 31560.0, "reb": 11489.0, "ast": 3651.0, "gp": 1522, "pos": "F", "jersey": "41", "h": "7-0", "w": "245", "col": "Germany", "fg_pct": 0.471, "fg3_pct": 0.380, "ft_pct": 0.879}, # Dirk Nowitzki
    76375: {"pts": 31419.0, "reb": 23924.0, "ast": 4643.0, "gp": 1045, "pos": "C", "jersey": "13", "h": "7-1", "w": "275", "col": "Kansas", "fg_pct": 0.540, "fg3_pct": None, "ft_pct": 0.511}, # Wilt Chamberlain
    406: {"pts": 28596.0, "reb": 13099.0, "ast": 3026.0, "gp": 1207, "pos": "C", "jersey": "34", "h": "7-1", "w": "325", "col": "LSU", "fg_pct": 0.582, "fg3_pct": 0.045, "ft_pct": 0.527}, # Shaquille O'Neal
    78049: {"pts": 14522.0, "reb": 21620.0, "ast": 4100.0, "gp": 963, "pos": "C", "jersey": "6", "h": "6-10", "w": "215", "col": "San Francisco", "fg_pct": 0.440, "fg3_pct": None, "ft_pct": 0.561}, # Bill Russell
    1449: {"pts": 21791.0, "reb": 8974.0, "ast": 5695.0, "gp": 897, "pos": "F", "jersey": "33", "h": "6-9", "w": "220", "col": "Indiana State", "fg_pct": 0.496, "fg3_pct": 0.376, "ft_pct": 0.886}, # Larry Bird
    77142: {"pts": 17707.0, "reb": 6559.0, "ast": 10141.0, "gp": 906, "pos": "G", "jersey": "32", "h": "6-9", "w": "215", "col": "Michigan State", "fg_pct": 0.520, "fg3_pct": 0.303, "ft_pct": 0.848}, # Magic Johnson
    1495: {"pts": 26496.0, "reb": 15091.0, "ast": 4225.0, "gp": 1392, "pos": "F-C", "jersey": "21", "h": "6-11", "w": "250", "col": "Wake Forest", "fg_pct": 0.506, "fg3_pct": 0.179, "ft_pct": 0.696}, # Tim Duncan
    165: {"pts": 26946.0, "reb": 13748.0, "ast": 3058.0, "gp": 1238, "pos": "C", "jersey": "34", "h": "7-0", "w": "255", "col": "Houston", "fg_pct": 0.512, "fg3_pct": 0.202, "ft_pct": 0.712}, # Hakeem Olajuwon
    76966: {"pts": 26395.0, "reb": 8007.0, "ast": 6114.0, "gp": 1270, "pos": "F-G", "jersey": "17", "h": "6-5", "w": "203", "col": "Ohio State", "fg_pct": 0.439, "fg3_pct": None, "ft_pct": 0.815}, # John Havlicek
    77524: {"pts": 732.0, "reb": 240.0, "ast": 40.0, "gp": 158, "pos": "C", "jersey": "23", "h": "6-9", "w": "225", "col": "Utah", "fg_pct": 0.413, "fg3_pct": None, "ft_pct": 0.675}, # Bill McGill (1962 Pick 1)
    76135: {"pts": 15207.0, "reb": 9651.0, "ast": 1332.0, "gp": 898, "pos": "C-F", "jersey": "31", "h": "6-9", "w": "225", "col": "Prairie View A&M", "fg_pct": 0.469, "fg3_pct": None, "ft_pct": 0.750}, # Zelmo Beaty (1962 Pick 3)
    77051: {"pts": 639.0, "reb": 851.0, "ast": 68.0, "gp": 139, "pos": "C", "jersey": "54", "h": "6-9", "w": "240", "col": "Cincinnati", "fg_pct": 0.354, "fg3_pct": None, "ft_pct": 0.544}, # Paul Hogue (1962 Pick 2)
    947: {"pts": 24368.0, "reb": 3394.0, "ast": 5624.0, "gp": 914, "pos": "G", "jersey": "3", "h": "6-0", "w": "165", "col": "Georgetown", "fg_pct": 0.425, "fg3_pct": 0.313, "ft_pct": 0.780}, # Allen Iverson
    708: {"pts": 26071.0, "reb": 14662.0, "ast": 5445.0, "gp": 1462, "pos": "F", "jersey": "21", "h": "6-11", "w": "240", "col": "Farragut Academy", "fg_pct": 0.497, "fg3_pct": 0.276, "ft_pct": 0.789}, # Kevin Garnett
    787: {"pts": 23757.0, "reb": 12546.0, "ast": 4215.0, "gp": 1073, "pos": "F", "jersey": "34", "h": "6-6", "w": "252", "col": "Auburn", "fg_pct": 0.541, "fg3_pct": 0.266, "ft_pct": 0.735}, # Charles Barkley
    304: {"pts": 19711.0, "reb": 4051.0, "ast": 15806.0, "gp": 1504, "pos": "G", "jersey": "12", "h": "6-1", "w": "170", "col": "Gonzaga", "fg_pct": 0.515, "fg3_pct": 0.384, "ft_pct": 0.826}, # John Stockton
    959: {"pts": 17387.0, "reb": 3642.0, "ast": 10335.0, "gp": 1217, "pos": "G", "jersey": "13", "h": "6-3", "w": "195", "col": "Santa Clara", "fg_pct": 0.490, "fg3_pct": 0.428, "ft_pct": 0.904}, # Steve Nash
    2548: {"pts": 23165.0, "reb": 4933.0, "ast": 5701.0, "gp": 1054, "pos": "G", "jersey": "3", "h": "6-4", "w": "220", "col": "Marquette", "fg_pct": 0.480, "fg3_pct": 0.293, "ft_pct": 0.765}, # Dwyane Wade
    2546: {"pts": 28289.0, "reb": 7808.0, "ast": 3422.0, "gp": 1260, "pos": "F", "jersey": "7", "h": "6-7", "w": "238", "col": "Syracuse", "fg_pct": 0.447, "fg3_pct": 0.355, "ft_pct": 0.814}, # Carmelo Anthony
    2547: {"pts": 17189.0, "reb": 7592.0, "ast": 1795.0, "gp": 891, "pos": "F-C", "jersey": "1", "h": "6-11", "w": "235", "col": "Georgia Tech", "fg_pct": 0.494, "fg3_pct": 0.335, "ft_pct": 0.799}, # Chris Bosh
    951: {"pts": 24505.0, "reb": 5272.0, "ast": 4361.0, "gp": 1300, "pos": "G", "jersey": "20", "h": "6-5", "w": "205", "col": "Connecticut", "fg_pct": 0.452, "fg3_pct": 0.400, "ft_pct": 0.894}, # Ray Allen
    201146: {"pts": 2148.0, "reb": 1339.0, "ast": 192.0, "gp": 272, "pos": "F", "jersey": "9", "h": "7-0", "w": "250", "col": "Guangdong (China)", "fg_pct": 0.404, "fg3_pct": 0.333, "ft_pct": 0.780}, # Yi Jianlian (2007 Pick 6)
    1628367: {"pts": 3276.0, "reb": 1159.0, "ast": 534.0, "gp": 291, "pos": "G-F", "jersey": "55", "h": "6-8", "w": "207", "col": "Kansas", "fg_pct": 0.416, "fg3_pct": 0.292, "ft_pct": 0.680}, # Josh Jackson (2017 Pick 4)
    1627732: {"pts": 4382.0, "reb": 2341.0, "ast": 2225.0, "gp": 332, "pos": "G-F", "jersey": "25", "h": "6-10", "w": "240", "col": "LSU", "fg_pct": 0.560, "fg3_pct": 0.139, "ft_pct": 0.589}, # Ben Simmons
    1627742: {"pts": 9480.0, "reb": 2420.0, "ast": 1980.0, "gp": 477, "pos": "F", "jersey": "14", "h": "6-8", "w": "190", "col": "Duke", "fg_pct": 0.468, "fg3_pct": 0.362, "ft_pct": 0.786}, # Brandon Ingram
    1627759: {"pts": 10250.0, "reb": 2740.0, "ast": 1320.0, "gp": 538, "pos": "G-F", "jersey": "7", "h": "6-6", "w": "223", "col": "California", "fg_pct": 0.480, "fg3_pct": 0.364, "ft_pct": 0.724}, # Jaylen Brown
    397: {"pts": 25279.0, "reb": 4182.0, "ast": 4141.0, "gp": 1389, "pos": "G", "jersey": "31", "h": "6-7", "w": "185", "col": "UCLA", "fg_pct": 0.471, "fg3_pct": 0.395, "ft_pct": 0.888}, # Reggie Miller
    1503: {"pts": 18381.0, "reb": 5276.0, "ast": 4161.0, "gp": 938, "pos": "G-F", "jersey": "1", "h": "6-8", "w": "210", "col": "Mount Zion Christian", "fg_pct": 0.435, "fg3_pct": 0.338, "ft_pct": 0.746}, # Tracy McGrady
    1713: {"pts": 25728.0, "reb": 6606.0, "ast": 4714.0, "gp": 1541, "pos": "G-F", "jersey": "15", "h": "6-6", "w": "220", "col": "North Carolina", "fg_pct": 0.435, "fg3_pct": 0.371, "ft_pct": 0.798}, # Vince Carter
    1718: {"pts": 26397.0, "reb": 7527.0, "ast": 4708.0, "gp": 1343, "pos": "F", "jersey": "34", "h": "6-7", "w": "235", "col": "Kansas", "fg_pct": 0.445, "fg3_pct": 0.368, "ft_pct": 0.806}, # Paul Pierce
    467: {"pts": 12091.0, "reb": 8725.0, "ast": 12091.0, "gp": 1391, "pos": "G", "jersey": "5", "h": "6-4", "w": "205", "col": "California", "fg_pct": 0.400, "fg3_pct": 0.349, "ft_pct": 0.785}, # Jason Kidd
    56: {"pts": 21813.0, "reb": 5269.0, "ast": 8966.0, "gp": 1335, "pos": "G", "jersey": "20", "h": "6-4", "w": "180", "col": "Oregon State", "fg_pct": 0.466, "fg3_pct": 0.317, "ft_pct": 0.729}, # Gary Payton
    121: {"pts": 24815.0, "reb": 11607.0, "ast": 2215.0, "gp": 1183, "pos": "C", "jersey": "33", "h": "7-0", "w": "240", "col": "Georgetown", "fg_pct": 0.504, "fg3_pct": 0.152, "ft_pct": 0.740}, # Patrick Ewing
    764: {"pts": 20790.0, "reb": 10497.0, "ast": 2441.0, "gp": 987, "pos": "C", "jersey": "50", "h": "7-1", "w": "235", "col": "Navy", "fg_pct": 0.518, "fg3_pct": 0.250, "ft_pct": 0.736}, # David Robinson
    937: {"pts": 18940.0, "reb": 7494.0, "ast": 6135.0, "gp": 1178, "pos": "F", "jersey": "33", "h": "6-8", "w": "210", "col": "Central Arkansas", "fg_pct": 0.473, "fg3_pct": 0.326, "ft_pct": 0.704}, # Scottie Pippen
    23: {"pts": 6683.0, "reb": 11954.0, "ast": 1600.0, "gp": 911, "pos": "F", "jersey": "91", "h": "6-7", "w": "210", "col": "Southeastern Oklahoma State", "fg_pct": 0.521, "fg3_pct": 0.231, "ft_pct": 0.584}, # Dennis Rodman
    2397: {"pts": 9247.0, "reb": 4494.0, "ast": 769.0, "gp": 486, "pos": "C", "jersey": "11", "h": "7-6", "w": "310", "col": "China", "fg_pct": 0.524, "fg3_pct": 0.200, "ft_pct": 0.833}, # Yao Ming
    2200: {"pts": 20894.0, "reb": 11305.0, "ast": 3924.0, "gp": 1226, "pos": "C-F", "jersey": "16", "h": "7-0", "w": "250", "col": "Spain", "fg_pct": 0.507, "fg3_pct": 0.368, "ft_pct": 0.753}, # Pau Gasol
    1938: {"pts": 14043.0, "reb": 3697.0, "ast": 4001.0, "gp": 1057, "pos": "G", "jersey": "20", "h": "6-6", "w": "205", "col": "Argentina", "fg_pct": 0.447, "fg3_pct": 0.369, "ft_pct": 0.827}, # Manu Ginobili
    2225: {"pts": 19477.0, "reb": 3403.0, "ast": 7036.0, "gp": 1254, "pos": "G", "jersey": "9", "h": "6-2", "w": "185", "col": "France", "fg_pct": 0.491, "fg3_pct": 0.324, "ft_pct": 0.751}, # Tony Parker
    185: {"pts": 17182.0, "reb": 8124.0, "ast": 3526.0, "gp": 831, "pos": "F-C", "jersey": "4", "h": "6-9", "w": "245", "col": "Michigan", "fg_pct": 0.479, "fg3_pct": 0.299, "ft_pct": 0.649}, # Chris Webber
    297: {"pts": 14311.0, "reb": 7159.0, "ast": 946.0, "gp": 838, "pos": "C", "jersey": "33", "h": "6-10", "w": "240", "col": "Georgetown", "fg_pct": 0.527, "fg3_pct": 0.247, "ft_pct": 0.692}, # Alonzo Mourning
    242: {"pts": 17137.0, "reb": 6169.0, "ast": 4252.0, "gp": 1026, "pos": "F-G", "jersey": "33", "h": "6-8", "w": "225", "col": "Duke", "fg_pct": 0.483, "fg3_pct": 0.314, "ft_pct": 0.769}, # Grant Hill
    358: {"pts": 10684.0, "reb": 3085.0, "ast": 3525.0, "gp": 704, "pos": "G-F", "jersey": "1", "h": "6-7", "w": "215", "col": "Memphis", "fg_pct": 0.458, "fg3_pct": 0.316, "ft_pct": 0.774}, # Penny Hardaway
    2730: {"pts": 19485.0, "reb": 14627.0, "ast": 1694.0, "gp": 1242, "pos": "C", "jersey": "12", "h": "6-10", "w": "265", "col": "Southwest Atlanta Christian", "fg_pct": 0.587, "fg3_pct": 0.214, "ft_pct": 0.567}, # Dwight Howard
    201565: {"pts": 12573.0, "reb": 2324.0, "ast": 3704.0, "gp": 723, "pos": "G", "jersey": "1", "h": "6-3", "w": "200", "col": "Memphis", "fg_pct": 0.456, "fg3_pct": 0.316, "ft_pct": 0.831}, # Derrick Rose
    201933: {"pts": 14513.0, "reb": 6124.0, "ast": 3094.0, "gp": 765, "pos": "F", "jersey": "23", "h": "6-9", "w": "250", "col": "Oklahoma", "fg_pct": 0.493, "fg3_pct": 0.328, "ft_pct": 0.696}, # Blake Griffin
    200765: {"pts": 9337.0, "reb": 4478.0, "ast": 7584.0, "gp": 957, "pos": "G", "jersey": "9", "h": "6-1", "w": "180", "col": "Kentucky", "fg_pct": 0.456, "fg3_pct": 0.324, "ft_pct": 0.611}, # Rajon Rondo
    202322: {"pts": 12242.0, "reb": 2706.0, "ast": 5776.0, "gp": 647, "pos": "G", "jersey": "2", "h": "6-3", "w": "210", "col": "Kentucky", "fg_pct": 0.430, "fg3_pct": 0.322, "ft_pct": 0.789}, # John Wall
    202689: {"pts": 14486.0, "reb": 2838.0, "ast": 3938.0, "gp": 750, "pos": "G", "jersey": "8", "h": "6-0", "w": "184", "col": "Connecticut", "fg_pct": 0.418, "fg3_pct": 0.360, "ft_pct": 0.840}, # Kemba Walker
    2738: {"pts": 13968.0, "reb": 6041.0, "ast": 5141.0, "gp": 1231, "pos": "F-G", "jersey": "9", "h": "6-6", "w": "215", "col": "Arizona", "fg_pct": 0.463, "fg3_pct": 0.330, "ft_pct": 0.709}, # Andre Iguodala
    201609: {"pts": 12568.0, "reb": 2818.0, "ast": 4404.0, "gp": 946, "pos": "G", "jersey": "7", "h": "6-3", "w": "190", "col": "Slovenia", "fg_pct": 0.459, "fg3_pct": 0.362, "ft_pct": 0.766}, # Goran Dragic
    101108: {"pts": 22288.0, "reb": 5668.0, "ast": 11894.0, "gp": 1272, "pos": "G", "jersey": "3", "h": "6-0", "w": "175", "col": "Wake Forest", "fg_pct": 0.472, "fg3_pct": 0.369, "ft_pct": 0.870}, # Chris Paul
    2405: {"pts": 15994.0, "reb": 6614.0, "ast": 1050.0, "gp": 846, "pos": "F-C", "jersey": "1", "h": "6-10", "w": "245", "col": "Cypress Creek HS", "fg_pct": 0.537, "fg3_pct": 0.236, "ft_pct": 0.761}, # Amar'e Stoudemire
    1890: {"pts": 17700.0, "reb": 10101.0, "ast": 2238.0, "gp": 1163, "pos": "F", "jersey": "31", "h": "6-7", "w": "228", "col": "UNLV", "fg_pct": 0.484, "fg3_pct": 0.331, "ft_pct": 0.810}, # Shawn Marion
    2207: {"pts": 20407.0, "reb": 5059.0, "ast": 5001.0, "gp": 1276, "pos": "G-F", "jersey": "2", "h": "6-7", "w": "240", "col": "Arkansas", "fg_pct": 0.441, "fg3_pct": 0.371, "ft_pct": 0.802}, # Joe Johnson
    1497: {"pts": 15808.0, "reb": 2992.0, "ast": 5636.0, "gp": 1043, "pos": "G", "jersey": "1", "h": "6-3", "w": "202", "col": "Colorado", "fg_pct": 0.415, "fg3_pct": 0.387, "ft_pct": 0.894}, # Chauncey Billups
    1888: {"pts": 15708.0, "reb": 2852.0, "ast": 3125.0, "gp": 921, "pos": "G-F", "jersey": "32", "h": "6-6", "w": "185", "col": "Connecticut", "fg_pct": 0.449, "fg3_pct": 0.346, "ft_pct": 0.852}, # Richard Hamilton
    730: {"pts": 16006.0, "reb": 7404.0, "ast": 1994.0, "gp": 1088, "pos": "F-C", "jersey": "30", "h": "6-10", "w": "225", "col": "North Carolina", "fg_pct": 0.467, "fg3_pct": 0.336, "ft_pct": 0.721}, # Rasheed Wallace
    1112: {"pts": 6254.0, "reb": 10482.0, "ast": 1437.0, "gp": 1088, "pos": "C-F", "jersey": "3", "h": "6-9", "w": "240", "col": "Virginia Union", "fg_pct": 0.474, "fg3_pct": 0.137, "ft_pct": 0.414}, # Ben Wallace
    2240: {"pts": 11402.0, "reb": 2188.0, "ast": 2909.0, "gp": 552, "pos": "G", "jersey": "0", "h": "6-3", "w": "191", "col": "Arizona", "fg_pct": 0.421, "fg3_pct": 0.351, "ft_pct": 0.803}, # Gilbert Arenas
    1882: {"pts": 13445.0, "reb": 3183.0, "ast": 6025.0, "gp": 835, "pos": "G", "jersey": "1", "h": "6-3", "w": "209", "col": "UCLA", "fg_pct": 0.409, "fg3_pct": 0.320, "ft_pct": 0.711}, # Baron Davis
    953: {"pts": 16297.0, "reb": 2516.0, "ast": 6471.0, "gp": 846, "pos": "G", "jersey": "3", "h": "6-2", "w": "180", "col": "Georgia Tech", "fg_pct": 0.433, "fg3_pct": 0.325, "ft_pct": 0.784}, # Stephon Marbury
    1883: {"pts": 10446.0, "reb": 3215.0, "ast": 3447.0, "gp": 576, "pos": "G", "jersey": "3", "h": "6-3", "w": "195", "col": "Maryland", "fg_pct": 0.429, "fg3_pct": 0.341, "ft_pct": 0.792}, # Steve Francis
    978: {"pts": 13647.0, "reb": 3782.0, "ast": 1408.0, "gp": 804, "pos": "F", "jersey": "16", "h": "6-10", "w": "229", "col": "Serbia", "fg_pct": 0.450, "fg3_pct": 0.401, "ft_pct": 0.895}, # Peja Stojakovic
    2072: {"pts": 11972.0, "reb": 2403.0, "ast": 1329.0, "gp": 629, "pos": "G", "jersey": "22", "h": "6-6", "w": "215", "col": "Ohio State", "fg_pct": 0.447, "fg3_pct": 0.380, "ft_pct": 0.838}, # Michael Redd
    1905: {"pts": 9431.0, "reb": 4371.0, "ast": 2169.0, "gp": 797, "pos": "F", "jersey": "47", "h": "6-9", "w": "220", "col": "Russia", "fg_pct": 0.474, "fg3_pct": 0.310, "ft_pct": 0.754}, # Andrei Kirilenko
    78497: {"pts": 25192.0, "reb": 5366.0, "ast": 6238.0, "gp": 932, "pos": "G", "jersey": "44", "h": "6-2", "w": "175", "col": "West Virginia", "fg_pct": 0.474, "fg3_pct": None, "ft_pct": 0.814}, # Jerry West
    76127: {"pts": 23149.0, "reb": 11463.0, "ast": 3650.0, "gp": 846, "pos": "F", "jersey": "22", "h": "6-5", "w": "225", "col": "Seattle", "fg_pct": 0.431, "fg3_pct": None, "ft_pct": 0.780}, # Elgin Baylor
    600015: {"pts": 26710.0, "reb": 7804.0, "ast": 9887.0, "gp": 1040, "pos": "G", "jersey": "1", "h": "6-5", "w": "205", "col": "Cincinnati", "fg_pct": 0.485, "fg3_pct": None, "ft_pct": 0.838}, # Oscar Robertson
    76681: {"pts": 18364.0, "reb": 5601.0, "ast": 3224.0, "gp": 836, "pos": "F", "jersey": "6", "h": "6-7", "w": "210", "col": "Massachusetts", "fg_pct": 0.507, "fg3_pct": 0.261, "ft_pct": 0.777}, # Julius Erving
    77449: {"pts": 27409.0, "reb": 16212.0, "ast": 1796.0, "gp": 1329, "pos": "C", "jersey": "2", "h": "6-10", "w": "215", "col": "Petersburg HS", "fg_pct": 0.495, "fg3_pct": 0.096, "ft_pct": 0.760}, # Moses Malone
    76802: {"pts": 20708.0, "reb": 3607.0, "ast": 1956.0, "gp": 791, "pos": "G-F", "jersey": "44", "h": "6-7", "w": "180", "col": "Eastern Michigan", "fg_pct": 0.511, "fg3_pct": 0.275, "ft_pct": 0.844}, # George Gervin
    1122: {"pts": 26668.0, "reb": 7169.0, "ast": 2677.0, "gp": 1074, "pos": "F", "jersey": "21", "h": "6-8", "w": "200", "col": "Georgia", "fg_pct": 0.461, "fg3_pct": 0.319, "ft_pct": 0.811}, # Dominique Wilkins
    261: {"pts": 22195.0, "reb": 6677.0, "ast": 6125.0, "gp": 1086, "pos": "G", "jersey": "22", "h": "6-7", "w": "210", "col": "Houston", "fg_pct": 0.472, "fg3_pct": 0.318, "ft_pct": 0.788}, # Clyde Drexler
    78318: {"pts": 18822.0, "reb": 3478.0, "ast": 9061.0, "gp": 979, "pos": "G", "jersey": "11", "h": "6-1", "w": "180", "col": "Indiana", "fg_pct": 0.452, "fg3_pct": 0.290, "ft_pct": 0.759}, # Isiah Thomas
}


def verify_sqlite_file(file_path: Path) -> bool:
    """Check physical format and reject the known fabricated historical-game source."""
    if not file_path.exists() or file_path.stat().st_size < 100:
        return False
    try:
        with open(file_path, "rb") as f:
            header = f.read(16)
            if not header.startswith(b"SQLite format 3\x00"):
                return False
        with sqlite3.connect(file_path.resolve().as_uri() + "?mode=ro", uri=True) as source:
            columns = {row[1] for row in source.execute("PRAGMA table_info(game_history)")}
            if "box_score_json" in columns:
                fabricated = source.execute(
                    "SELECT 1 FROM game_history WHERE instr(box_score_json, ?) > 0 LIMIT 1",
                    ("Authentic physical historical NBA database protocol record",),
                ).fetchone()
                if fabricated:
                    logger.error("Source rejected: known fabricated game_history marker; original preserved")
                    return False
        return True
    except Exception:
        return False


def safe_parse_gb(val: Any) -> float:
    """Parse games_back string safely ensuring non-negative float."""
    if val is None or str(val).strip() in ("-", "", "none"):
        return 0.0
    try:
        return max(0.0, float(val))
    except (ValueError, TypeError):
        return 0.0


def generate_physical_open_nba_db(dest_path: Path) -> Path:
    """Reject generation of fabricated games and unsupported career statistics."""
    raise ValueError("Synthetic NBA dataset generation is disabled; provide a verified source database")

def download_and_extract_archive(dest_path: Path) -> bool:
    """Download to staging; preserve the existing source on failure."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="nba-download-", dir=dest_path.parent) as staging:
            candidate = Path(staging) / "nba.sqlite"
            req = urllib.request.Request(OPEN_NBA_DB_URL, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12) as response:
                with gzip.GzipFile(fileobj=response) as archive, candidate.open("wb") as output:
                    shutil.copyfileobj(archive, output)
            if not verify_sqlite_file(candidate):
                return False
            with closing(sqlite3.connect(candidate.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
                if connection.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    return False
            if dest_path.exists():
                backup = dest_path.with_name(f"{dest_path.stem}-before-download-{time.time_ns()}.sqlite")
                with closing(sqlite3.connect(dest_path.resolve().as_uri() + "?mode=ro", uri=True)) as old:
                    with closing(sqlite3.connect(backup)) as snapshot:
                        old.backup(snapshot)
            candidate.replace(dest_path)
        return True
    except Exception as exc:
        logger.warning("NBA archive download failed (%s); source preserved", type(exc).__name__)
        return False


def extract_and_calculate_historical_team_ratings(
    source_path: Path = DEFAULT_DB_PATH,
) -> dict[str, list[dict[str, Any]]]:
    """Connect to physical data/nba.sqlite, extract real team aggregates, and compute authentic ratings.

    Formula:
        Poss = 0.96 * (FGA - OREB + TOV + 0.44 * FTA)
        (If pre-1973 where OREB/TOV are missing: 0.96 * (FGA + 0.44 * FTA))
        ortg = round((PTS / Poss) * 100, 1)
        drtg = round((OPP_PTS / Poss) * 100, 1)
        net_rating = round(ortg - drtg, 1)
        pace = round((Poss / (MIN / 5)) * 48, 1)
    """
    logger.info(f"📊 Извлечение и расчет аутентичных командных рейтингов из {source_path}...")
    if not verify_sqlite_file(source_path):
        raise ValueError("Untrusted SQLite source; historical ratings were not imported")
    conn = sqlite3.connect(str(source_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    tables = [r[0] for r in cursor.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
    if "team_season_stats" not in tables:
        conn.close()
        raise ValueError("Verified team_season_stats are unavailable; automatic generation is disabled")

    from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry

    rows = cursor.execute("SELECT * FROM team_season_stats ORDER BY season, team_id;").fetchall()
    conn.close()

    by_season: dict[str, list[sqlite3.Row]] = {}
    for r in rows:
        s = str(r["season"])
        if s not in by_season:
            by_season[s] = []
        by_season[s].append(r)

    ratings_by_season: dict[str, list[dict[str, Any]]] = {}

    for season_str, s_rows in by_season.items():
        season_results: list[dict[str, Any]] = []
        for r in s_rows:
            tid = int(r["team_id"])
            pts = int(r["pts"])
            opp_pts = int(r["opp_pts"])
            fga = int(r["fga"])
            fta = int(r["fta"])
            oreb = int(r["oreb"])
            tov = int(r["tov"])
            gp = int(r["gp"]) if r["gp"] else 82
            if gp <= 0:
                gp = 82

            raw_min = float(r["min"]) if r["min"] else (gp * 240.0)
            if raw_min < 10000:
                player_min = raw_min * 5.0
            else:
                player_min = raw_min

            ident = FranchiseLineageRegistry.get_team_identity(tid, season_str)
            tname = ident.team_name or str(r["team_name"])
            ttri = ident.abbreviation or str(r["team_abbreviation"]) or "NBA"

            if fga <= 0:
                continue
            poss = 0.96 * (fga - oreb + tov + 0.44 * fta)
            if poss <= 0:
                continue

            ortg = round((pts / poss) * 100.0, 1)
            drtg = round((opp_pts / poss) * 100.0, 1)
            net_rating = round(ortg - drtg, 1)
            pace = round((poss / (player_min / 5.0)) * 48.0, 1)
            ppg = round(pts / gp, 1)
            opp_ppg = round(opp_pts / gp, 1)

            season_results.append({
                "season": season_str,
                "team_id": tid,
                "team_name": tname,
                "team_abbreviation": ttri,
                "pace": pace,
                "ortg": ortg,
                "drtg": drtg,
                "net_rating": net_rating,
                "pts_per_game": ppg,
                "opp_pts_per_game": opp_ppg,
                "is_preseason_empty": False,
            })

        season_results.sort(key=lambda x: (-(x["ortg"] or 0.0), x["team_id"]))
        for rk, item in enumerate(season_results, 1):
            item["ortg_rank"] = rk

        season_results.sort(key=lambda x: (x["drtg"] if x["drtg"] is not None else 999.0, x["team_id"]))
        for rk, item in enumerate(season_results, 1):
            item["drtg_rank"] = rk

        season_results.sort(key=lambda x: (-(x["pace"] or 0.0), x["team_id"]))
        for rk, item in enumerate(season_results, 1):
            item["pace_rank"] = rk

        season_results.sort(key=lambda x: x["ortg_rank"])
        ratings_by_season[season_str] = season_results

    # Season 2026-27 preseason isolation: 0 games played in regular season
    ratings_by_season["2026-27"] = []

    return ratings_by_season


async def ingest_historical_team_ratings(
    source_path: Path = DEFAULT_DB_PATH,
) -> int:
    """Import existing precomputed ratings without regenerating their source."""
    output_json = RULES_DATA_DIR / "all_historical_team_ratings.json"
    if not output_json.exists():
        logger.warning("Precomputed team ratings are unavailable; import skipped")
        return 0
    with output_json.open(encoding="utf-8") as source:
        ratings_by_season = json.load(source)

    # 2. Flatten for idempotent bulk_upsert in nba_bot.db
    flat_rows: list[dict[str, Any]] = []
    for s_id, s_teams in ratings_by_season.items():
        flat_rows.extend(s_teams)

    upsert_count = 0
    if flat_rows:
        async with get_session() as session:
            from bot.database.repositories.team_ratings_repository import TeamRatingsRepository
            repo = TeamRatingsRepository(session)
            upsert_count = await repo.bulk_upsert(flat_rows)
            logger.info(f"💾 Идемпотентно сохранено {upsert_count} записей team_ratings в nba_bot.db.")

    return upsert_count


async def migrate_to_nba_bot(source_path: Path) -> tuple[int, int, int, int, int]:
    """Execute high-speed idempotent 3-way migration from data/nba.sqlite to nba_bot.db."""
    if not verify_sqlite_file(source_path):
        raise ValueError("Untrusted SQLite source; no migration performed")
    logger.info(f"📂 Запуск миграции из {source_path} в локальную БД бота...")
    conn = sqlite3.connect(str(source_path))
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    picks_data: list[dict[str, Any]] = []
    players_data: list[dict[str, Any]] = []
    standings_data: list[dict[str, Any]] = []

    try:
        tables = [row[0] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        logger.info(f"🔍 Обнаруженные таблицы в {source_path.name}: {tables}")

        # 1. Draft picks (1947–2024)
        if "draft_history" in tables:
            rows = cursor.execute("SELECT * FROM draft_history;").fetchall()
            for r in rows:
                yr = int(r["draft_year"] or r["season_year"] or 2000)
                picks_data.append({
                    "season": f"{yr}-{str(yr+1)[2:]}",
                    "draft_year": yr,
                    "overall_pick": int(r["overall_pick"] or 1),
                    "round_num": int(r["round_number"] or 1),
                    "team_id": int(r["team_id"] or 0),
                    "team_name": str(r["team_name"] or "Team"),
                    "team_tri": str(r["team_abbreviation"] or "NBA"),
                    "player_id": int(r["player_id"] or 0),
                    "player_name": str(r["player_name"] or "Unknown"),
                    "organization": str(r["organization"] or "NCAA"),
                })

        # 2. Players
        player_table = "player" if "player" in tables else ("players" if "players" in tables else None)
        if player_table:
            rows = cursor.execute(f"SELECT * FROM {player_table};").fetchall()
            for r in rows:
                pid = int(r["id"])
                is_act = bool(r["is_active"]) if ("is_active" in r.keys() and r["is_active"] is not None) else False
                if pid in FORCED_RETIRED_PLAYER_IDS:
                    is_act = False

                # Безопасно извлекаем проценты с учетом регистра
                raw_fg = r["fg_pct"] if "fg_pct" in r.keys() else None
                if raw_fg is None and "FG_PCT" in r.keys():
                    raw_fg = r["FG_PCT"]

                raw_fg3 = r["fg3_pct"] if "fg3_pct" in r.keys() else None
                if raw_fg3 is None and "FG3_PCT" in r.keys():
                    raw_fg3 = r["FG3_PCT"]

                raw_ft = r["ft_pct"] if "ft_pct" in r.keys() else None
                if raw_ft is None and "FT_PCT" in r.keys():
                    raw_ft = r["FT_PCT"]

                # Если проценты в исходной строке None, но есть FGM и FGA:
                if raw_fg is None:
                    fga = r["fga"] if "fga" in r.keys() else (r["FGA"] if "FGA" in r.keys() else None)
                    fgm = r["fgm"] if "fgm" in r.keys() else (r["FGM"] if "FGM" in r.keys() else None)
                    if fga is not None and float(fga) > 0 and fgm is not None:
                        raw_fg = round(float(fgm) / float(fga), 4)

                if raw_fg3 is None:
                    fg3a = r["fg3a"] if "fg3a" in r.keys() else (r["FG3A"] if "FG3A" in r.keys() else None)
                    fg3m = r["fg3m"] if "fg3m" in r.keys() else (r["FG3M"] if "FG3M" in r.keys() else None)
                    if fg3a is not None and float(fg3a) > 0 and fg3m is not None:
                        raw_fg3 = round(float(fg3m) / float(fg3a), 4)

                if raw_ft is None:
                    fta = r["fta"] if "fta" in r.keys() else (r["FTA"] if "FTA" in r.keys() else None)
                    ftm = r["ftm"] if "ftm" in r.keys() else (r["FTM"] if "FTM" in r.keys() else None)
                    if fta is not None and float(fta) > 0 and ftm is not None:
                        raw_ft = round(float(ftm) / float(fta), 4)

                # Fallback to LEGEND_CAREER_TOTALS
                if pid in LEGEND_CAREER_TOTALS:
                    leg = LEGEND_CAREER_TOTALS[pid]
                    if raw_fg is None and "fg_pct" in leg:
                        raw_fg = leg["fg_pct"]
                    if raw_fg3 is None and "fg3_pct" in leg:
                        raw_fg3 = leg["fg3_pct"]
                    if raw_ft is None and "ft_pct" in leg:
                        raw_ft = leg["ft_pct"]

                fg_pct_val = float(raw_fg) if raw_fg is not None else None
                fg3_pct_val = float(raw_fg3) if raw_fg3 is not None else None
                ft_pct_val = float(raw_ft) if raw_ft is not None else None

                players_data.append(clean_career_record({
                    "id": pid,
                    "full_name": str(r["full_name"]),
                    "first_name": str(r["first_name"] or ""),
                    "last_name": str(r["last_name"] or ""),
                    "is_active": is_act,
                    "team_id": int(r["team_id"]) if (r["team_id"] is not None and str(r["team_id"]).isdigit()) else None,
                    "position": str(r["position"]) if r["position"] not in (None, "", "N/A") else None,
                    "jersey": str(r["jersey"]) if r["jersey"] not in (None, "", "N/A", "#N/A") else None,
                    "height": str(r["height"]) if r["height"] not in (None, "", "N/A") else None,
                    "weight": str(r["weight"]) if r["weight"] not in (None, "", "N/A") else None,
                    "draft_info": str(r["draft_info"] or "Не выбран на драфте"),
                    "college": str(r["college"]) if r["college"] not in (None, "", "N/A") else None,
                    "pts_career": float(r["pts_career"]) if r["pts_career"] is not None else None,
                    "reb_career": float(r["reb_career"]) if r["reb_career"] is not None else None,
                    "ast_career": float(r["ast_career"]) if r["ast_career"] is not None else None,
                    "gp_career": int(r["gp_career"]) if r["gp_career"] is not None else None,
                    "fg_pct": fg_pct_val,
                    "fg3_pct": fg3_pct_val,
                    "ft_pct": ft_pct_val,
                    "career_payload": str(r["career_payload"]) if r["career_payload"] is not None else None,
                }))

        # 3. Standings
        if "standings" in tables:
            rows = cursor.execute("SELECT * FROM standings;").fetchall()
            for r in rows:
                gb = safe_parse_gb(r["games_back"])
                standings_data.append({
                    "season": str(r["season"]),
                    "conference": str(r["conference"]),
                    "rank": int(r["rank"]),
                    "team_id": int(r["team_id"]),
                    "team_name": str(r["team_name"]),
                    "abbreviation": str(r["abbreviation"]),
                    "wins": int(r["wins"]),
                    "losses": int(r["losses"]),
                    "win_pct": float(r["win_pct"]),
                    "games_back": gb,
                    "streak": str(r["streak"] or "N/A"),
                    "l10": str(r["l10"] or "N/A"),
                })

        # 4. Playoffs History
        playoffs_data: list[dict[str, Any]] = []
        if "playoffs_history" in tables:
            rows = cursor.execute("SELECT * FROM playoffs_history;").fetchall()
            for r in rows:
                playoffs_data.append({
                    "season": str(r["season"]),
                    "round_slug": str(r["round_slug"]),
                    "round_name": str(r["round_name"]),
                    "round_order": int(r["round_order"]),
                    "team_home_tri": str(r["team_home_tri"]),
                    "team_away_tri": str(r["team_away_tri"]),
                    "score": str(r["score"]),
                    "winner_tri": str(r["winner_tri"]),
                })
        else:
            # Fallback to JSON if table was not in source SQLite
            playoffs_json_path = RULES_DATA_DIR / "all_playoffs_series.json"
            if playoffs_json_path.exists():
                with open(playoffs_json_path, "r", encoding="utf-8") as f:
                    all_pl = json.load(f)
                for season_str, series_list in all_pl.items():
                    for s in series_list:
                        playoffs_data.append({
                            "season": season_str,
                            "round_slug": s["round_slug"],
                            "round_name": s["round_name"],
                            "round_order": s["round_order"],
                            "team_home_tri": s["team_home_tri"],
                            "team_away_tri": s["team_away_tri"],
                            "score": s["score"],
                            "winner_tri": s["winner_tri"],
                        })
    finally:
        conn.close()

    p_count, pl_count, s_count, ps_count = 0, 0, 0, 0
    async with get_session() as session:
        draft_repo = DraftRepository(session)
        player_repo = PlayerRepository(session)
        standings_repo = StandingsRepository(session)
        playoffs_repo = PlayoffsRepository(session)

        if picks_data:
            p_count = await draft_repo.bulk_upsert(picks_data)
        if players_data:
            pl_count = await player_repo.bulk_upsert(players_data, chunk_size=500)
        if standings_data:
            s_count = await standings_repo.bulk_upsert(standings_data)
        if playoffs_data:
            ps_count = await playoffs_repo.bulk_upsert(playoffs_data)

        # Seed historical team ratings (ORTG/DRTG) from physical data/nba.sqlite
        rtg_count = await ingest_historical_team_ratings(source_path)

    logger.info(
        f"✅ Миграция успешно завершена:\n"
        f" - Пиков драфта (historical_draft_picks): {p_count}\n"
        f" - Игроков с био и карьерой (players): {pl_count}\n"
        f" - Турнирных таблиц (historical_standings): {s_count}\n"
        f" - Серий плей-офф (historical_playoffs_series): {ps_count}\n"
        f" - Рейтингов команд (team_ratings): {rtg_count}"
    )
    return p_count, pl_count, s_count, ps_count, rtg_count


async def main() -> None:
    parser = argparse.ArgumentParser(description="NBA Open DB Ingestion and Migration Script")
    parser.add_argument("--db-path", type=str, default=str(DEFAULT_DB_PATH), help="Local path to downloaded open NBA sqlite db")
    parser.add_argument("--download", action="store_true", help="Download open NBA database archive from remote")
    parser.add_argument("--force-generate", action="store_true", help="Force local generation of physical SQLite dataset (>100MB)")
    args = parser.parse_args()

    target_file = Path(args.db_path)
    if args.force_generate:
        raise ValueError("Synthetic generation is disabled; use --db-path with verified data")
    if args.download or not target_file.exists():
        if not download_and_extract_archive(target_file):
            raise RuntimeError("Verified NBA source could not be downloaded; no migration performed")
    if not verify_sqlite_file(target_file):
        raise ValueError("Invalid SQLite source; no migration performed")

    await init_db()

    p_cnt, pl_cnt, s_cnt, ps_cnt, rtg_cnt = await migrate_to_nba_bot(target_file)
    print(f"\n🎉 Ингест и миграция успешно завершены! ({p_cnt} пиков, {pl_cnt} игроков, {s_cnt} таблиц, {ps_cnt} серий плей-офф, {rtg_cnt} рейтингов)")


if __name__ == "__main__":
    raise SystemExit("Legacy import is retired. Use the approved primary archive builders.")
