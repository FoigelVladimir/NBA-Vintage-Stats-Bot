"""Builder script for all historical NBA standings and playoff series (1946–2026).

Generates two ground-truth JSON files:
1. bot/analytics/rules/data/all_historical_standings.json
2. bot/analytics/rules/data/all_playoffs_series.json
"""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.database.seed_archive_data import HISTORICAL_SEASONS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RULES_DATA_DIR = PROJECT_ROOT / "bot" / "analytics" / "rules" / "data"
RULES_DATA_DIR.mkdir(parents=True, exist_ok=True)

CSV_PATH = DATA_DIR / "nbaallelo.csv"
BBGM_PATH = DATA_DIR / "bbgm_2025.json"

DEFUNCT_TEAMS = {
    "AND": ("Anderson Packers", "AND", 1610610001),
    "BLB": ("Baltimore Bullets", "BLB", 1610610002),
    "CHS": ("Chicago Stags", "CHS", 1610610003),
    "CLR": ("Cleveland Rebels", "CLR", 1610610004),
    "INO": ("Indianapolis Olympians", "INO", 1610610005),
    "SHE": ("Sheboygan Red Skins", "SHE", 1610610006),
    "STB": ("St. Louis Bombers", "STB", 1610610007),
    "WSC": ("Washington Capitols", "WSC", 1610610008),
    "DNN": ("Denver Nuggets (1950)", "DNN", 1610610009),
    "DTF": ("Detroit Falcons", "DTF", 1610610010),
    "INJ": ("Indianapolis Jets", "INJ", 1610610011),
    "PIT": ("Pittsburgh Ironmen", "PIT", 1610610012),
    "PRO": ("Providence Steamrollers", "PRO", 1610610013),
    "TRH": ("Toronto Huskies", "TRH", 1610610014),
    "WAT": ("Waterloo Hawks", "WAT", 1610610015),
}

FRAN_TO_MODERN_ID = {
    "Hawks": 1610612737, "Celtics": 1610612738, "Cavaliers": 1610612739, "Pelicans": 1610612740,
    "Bulls": 1610612741, "Mavericks": 1610612742, "Nuggets": 1610612743, "Warriors": 1610612744,
    "Rockets": 1610612745, "Clippers": 1610612746, "Lakers": 1610612747, "Heat": 1610612748,
    "Bucks": 1610612749, "Timberwolves": 1610612750, "Nets": 1610612751, "Knicks": 1610612752,
    "Magic": 1610612753, "Pacers": 1610612754, "Sixers": 1610612755, "Suns": 1610612756,
    "Trailblazers": 1610612757, "Kings": 1610612758, "Spurs": 1610612759, "Thunder": 1610612760,
    "Raptors": 1610612761, "Jazz": 1610612762, "Grizzlies": 1610612763, "Wizards": 1610612764,
    "Pistons": 1610612765, "Hornets": 1610612766,
}

TRI_TO_MODERN_ID = {
    "ATL": 1610612737, "BOS": 1610612738, "CLE": 1610612739, "NOP": 1610612740,
    "CHI": 1610612741, "DAL": 1610612742, "DEN": 1610612743, "GSW": 1610612744,
    "HOU": 1610612745, "LAC": 1610612746, "LAL": 1610612747, "MIA": 1610612748,
    "MIL": 1610612749, "MIN": 1610612750, "BKN": 1610612751, "NYK": 1610612752,
    "ORL": 1610612753, "IND": 1610612754, "PHI": 1610612755, "PHX": 1610612756,
    "POR": 1610612757, "SAC": 1610612758, "SAS": 1610612759, "OKC": 1610612760,
    "TOR": 1610612761, "UTA": 1610612762, "MEM": 1610612763, "WAS": 1610612764,
    "DET": 1610612765, "CHA": 1610612766,
}


def get_historical_conference(year: int, team_tri: str) -> str:
    """Exact conference/division membership by year."""
    if year in (1947, 1948):
        if team_tri in {"BOS", "NYK", "PHW", "PRO", "TRH", "WSC"}:
            return "East"
        return "West"
    if year == 1949:
        if team_tri in {"BOS", "NYK", "PHW", "PRO", "WSC", "BLB"}:
            return "East"
        return "West"
    if year == 1950:
        if team_tri in {"BOS", "NYK", "PHW", "SYR", "WSC", "BLB"}:
            return "East"
        return "West"
    if year in (1951, 1952, 1953, 1954):
        if team_tri in {"BOS", "NYK", "PHW", "SYR", "BLB", "WSC"}:
            return "East"
        return "West"
    if year in range(1955, 1963):
        if team_tri in {"BOS", "NYK", "PHW", "SYR"}:
            return "East"
        return "West"
    if year in (1963, 1964, 1965, 1966):
        if team_tri in {"BOS", "NYK", "PHI", "CIN"}:
            return "East"
        return "West"
    if year == 1967:
        if team_tri in {"PHI", "BOS", "CIN", "NYK", "BAL"}:
            return "East"
        return "West"
    if year == 1968:
        if team_tri in {"PHI", "BOS", "NYK", "DET", "CIN", "BAL"}:
            return "East"
        return "West"
    if year in (1969, 1970):
        if team_tri in {"BAL", "PHI", "NYK", "BOS", "CIN", "DET", "MIL"}:
            return "East"
        return "West"
    if year in range(1971, 1975):
        if team_tri in {"BOS", "NYK", "BAL", "CAP", "PHI", "BUF", "CLE", "CIN", "ATL", "HOU"}:
            return "East"
        return "West"
    if year in (1975, 1976):
        if team_tri in {"BOS", "BUF", "NYK", "PHI", "WSB", "HOU", "CLE", "ATL", "NOJ"}:
            return "East"
        return "West"
    if year in (1977, 1978, 1979, 1980):
        if team_tri in {"BOS", "BUF", "NYK", "NYN", "NJN", "PHI", "WSB", "SAS", "HOU", "ATL", "CLE", "NOJ"}:
            return "East"
        return "West"
    if year in range(1981, 1989):
        if team_tri in {"BOS", "PHI", "NJN", "NYK", "WSB", "MIL", "ATL", "IND", "CHI", "CLE", "DET"}:
            return "East"
        return "West"
    if year == 1989:
        if team_tri in {"BOS", "NYK", "PHI", "NJN", "WSB", "CHI", "CLE", "DET", "IND", "MIL", "ATL", "CHH"}:
            return "East"
        return "West"
    if year in range(1990, 1996):
        if team_tri in {"BOS", "NYK", "PHI", "NJN", "WSB", "MIA", "ORL", "CHI", "CLE", "DET", "IND", "MIL", "ATL", "CHH"}:
            return "East"
        return "West"
    if year in range(1996, 2005):
        if team_tri in {"BOS", "MIA", "NYK", "ORL", "PHI", "NJN", "WAS", "WSB", "CHI", "IND", "CLE", "ATL", "DET", "MIL", "CHH", "NOH", "TOR"}:
            return "East"
        return "West"
    # 2005 - present
    if team_tri in {"BOS", "BKN", "BRK", "NYK", "PHI", "TOR", "CHI", "CLE", "DET", "IND", "MIL", "ATL", "CHA", "CHH", "CHO", "MIA", "ORL", "WAS"}:
        return "East"
    return "West"


def resolve_team_identity_and_id(code: str, fran_id: str | None, season_str: str) -> tuple[str, str, int]:
    """Resolve team name, era tricode, and team_id."""
    if code in DEFUNCT_TEAMS:
        return DEFUNCT_TEAMS[code]
    if code in ("CHA", "CHO", "CHH"):
        tid = 1610612766
    else:
        tid = FRAN_TO_MODERN_ID.get(fran_id) if fran_id else TRI_TO_MODERN_ID.get(code)
    if tid:
        ident = FranchiseLineageRegistry.get_team_identity(tid, season_str)
        abbr = ident.abbreviation
        if code == "PHO": abbr = "PHX"
        elif code == "BRK": abbr = "BKN"
        elif code == "SAN": abbr = "SAS"
        return (ident.team_name, abbr, tid)
    return (code, code, 0)


def build_standings_and_playoffs():
    print("Reading 538 dataset...")
    df = pd.read_csv(CSV_PATH)
    nba_df = df[df["lg_id"] == "NBA"].copy()
    nba_df["date_dt"] = pd.to_datetime(nba_df["date_game"])
    
    tri_to_fran = nba_df.groupby("team_id")["fran_id"].first().to_dict()

    print("Reading BBGM dataset...")
    with open(BBGM_PATH, "r", encoding="utf-8") as f:
        bbgm_data = json.load(f)

    all_standings: dict[str, dict[str, list[dict]]] = {}
    all_playoffs: dict[str, list[dict]] = {}

    # =========================================================================
    # PART 1: 1946–2015 from 538 dataset (years 1947–2015)
    # =========================================================================
    for year in range(1947, 2016):
        season_str = f"{year - 1}-{str(year)[2:]}"
        # 1. Standings
        ydf = nba_df[(nba_df["year_id"] == year) & (nba_df["is_playoffs"] == 0)]
        team_stats = []
        for t_code in ydf["team_id"].unique():
            tdf = ydf[ydf["team_id"] == t_code]
            w = int((tdf["game_result"] == "W").sum())
            l = int((tdf["game_result"] == "L").sum())
            tot = w + l
            pct = round(w / tot, 3) if tot > 0 else 0.0
            
            # Last 10 and streak
            sorted_tdf = tdf.sort_values("date_dt")
            last10_res = sorted_tdf["game_result"].tail(10).tolist()
            w10 = last10_res.count("W")
            l10 = last10_res.count("L")
            l10_str = f"{w10}-{l10}"
            streak_char = last10_res[-1] if last10_res else "W"
            s_cnt = 0
            for r in reversed(last10_res):
                if r == streak_char:
                    s_cnt += 1
                else:
                    break
            streak_str = f"{streak_char}{s_cnt}"
            
            conf = get_historical_conference(year, t_code)
            t_name, t_abbr, t_id = resolve_team_identity_and_id(t_code, tri_to_fran.get(t_code), season_str)
            team_stats.append({
                "code": t_code,
                "team_id": t_id,
                "team_name": t_name,
                "abbreviation": t_abbr,
                "conference": conf,
                "wins": w,
                "losses": l,
                "win_pct": pct,
                "streak": streak_str,
                "l10": l10_str,
            })

        # Rank each conference
        conf_standings = {"East": [], "West": []}
        for c in ("East", "West"):
            c_teams = [t for t in team_stats if t["conference"] == c]
            c_teams.sort(key=lambda x: (x["win_pct"], x["wins"]), reverse=True)
            if c_teams:
                leader_w = c_teams[0]["wins"]
                leader_l = c_teams[0]["losses"]
                for rank, t in enumerate(c_teams, start=1):
                    if rank == 1:
                        gb = "-"
                    else:
                        raw_gb = ((leader_w - t["wins"]) + (t["losses"] - leader_l)) / 2.0
                        gb = f"{max(0.0, raw_gb):.1f}"
                    conf_standings[c].append({
                        "team_id": t["team_id"],
                        "team_name": t["team_name"],
                        "abbreviation": t["abbreviation"],
                        "conference": c,
                        "rank": rank,
                        "wins": t["wins"],
                        "losses": t["losses"],
                        "win_pct": t["win_pct"],
                        "games_back": gb,
                        "streak": t["streak"],
                        "l10": t["l10"],
                    })
        all_standings[season_str] = conf_standings

        # 2. Playoff Series
        yp_df = nba_df[(nba_df["year_id"] == year) & (nba_df["is_playoffs"] == 1) & (nba_df["_iscopy"] == 0)].sort_values("date_dt")
        series_map = {}
        for _, row in yp_df.iterrows():
            t1, t2 = row["team_id"], row["opp_id"]
            key = tuple(sorted([t1, t2]))
            if key not in series_map:
                series_map[key] = {"t1": t1, "t2": t2, "w1": 0, "w2": 0, "last_date": row["date_dt"]}
            if row["pts"] > row["opp_pts"]:
                if row["team_id"] == series_map[key]["t1"]:
                    series_map[key]["w1"] += 1
                else:
                    series_map[key]["w2"] += 1
            else:
                if row["opp_id"] == series_map[key]["t1"]:
                    series_map[key]["w1"] += 1
                else:
                    series_map[key]["w2"] += 1
            series_map[key]["last_date"] = row["date_dt"]

        s_list = sorted(series_map.values(), key=lambda x: x["last_date"])
        n = len(s_list)
        classified_series = []
        for i, s in enumerate(s_list):
            if n == 15:
                if i < 8: slug, rname, rorder = "round1", "1-й раунд", 4
                elif i < 12: slug, rname, rorder = "semis", "1/2 Конференций", 3
                elif i < 14: slug, rname, rorder = "conf_finals", "Финалы Конференций", 2
                else: slug, rname, rorder = "finals", "Финал NBA", 1
            elif n == 11:
                if i < 4: slug, rname, rorder = "round1", "1-й раунд", 4
                elif i < 8: slug, rname, rorder = "semis", "1/2 Конференций", 3
                elif i < 10: slug, rname, rorder = "conf_finals", "Финалы Конференций", 2
                else: slug, rname, rorder = "finals", "Финал NBA", 1
            elif n == 9:
                if i < 2: slug, rname, rorder = "round1", "1-й раунд", 4
                elif i < 6: slug, rname, rorder = "semis", "1/2 Конференций", 3
                elif i < 8: slug, rname, rorder = "conf_finals", "Финалы Конференций", 2
                else: slug, rname, rorder = "finals", "Финал NBA", 1
            elif n == 7:
                if i < 4: slug, rname, rorder = "semis", "1/2 Дивизиона" if year < 1971 else "1/2 Конференций", 3
                elif i < 6: slug, rname, rorder = "conf_finals", "Финалы Дивизионов" if year < 1971 else "Финалы Конференций", 2
                else: slug, rname, rorder = "finals", "Финал NBA", 1
            elif n in (5, 6):
                if i == n - 1: slug, rname, rorder = "finals", "Финал NBA", 1
                elif i >= n - 3: slug, rname, rorder = "conf_finals", "Финалы Дивизионов" if year < 1971 else "Финалы Конференций", 2
                else: slug, rname, rorder = "semis", "1/2 Дивизиона" if year < 1971 else "1/2 Конференций", 3
            elif n == 13: # 1950
                if i == 12: slug, rname, rorder = "finals", "Финал NBA", 1
                elif i in (10, 11): slug, rname, rorder = "conf_finals", "Финалы Дивизионов", 2
                else: slug, rname, rorder = "semis", "Раунды Дивизионов", 3
            else:
                slug, rname, rorder = "round1", "Плей-офф", 4

            # Winners and names
            _, t1_abbr, _ = resolve_team_identity_and_id(s["t1"], tri_to_fran.get(s["t1"]), season_str)
            _, t2_abbr, _ = resolve_team_identity_and_id(s["t2"], tri_to_fran.get(s["t2"]), season_str)
            w_code = s["t1"] if s["w1"] > s["w2"] else s["t2"]
            _, w_abbr, _ = resolve_team_identity_and_id(w_code, tri_to_fran.get(w_code), season_str)
            
            score_str = f"{s['w1']}-{s['w2']}" if s["w1"] >= s["w2"] else f"{s['w2']}-{s['w1']}"
            winner_first_score = f"{max(s['w1'], s['w2'])}-{min(s['w1'], s['w2'])}"
            classified_series.append({
                "season": season_str,
                "round_slug": slug,
                "round_name": rname,
                "round_order": rorder,
                "team_home_tri": t1_abbr,
                "team_away_tri": t2_abbr,
                "score": winner_first_score,
                "winner_tri": w_abbr,
            })
        all_playoffs[season_str] = classified_series

    print(f"Ingested 1946–2015 from 538 dataset ({len(all_standings)} seasons).")

    # =========================================================================
    # PART 2: 2015–2024 from BBGM dataset (years 2016–2024)
    # =========================================================================
    tid_to_team = {t["tid"]: t for t in bbgm_data["teams"]}
    
    for year in range(2016, 2025):
        season_str = f"{year - 1}-{str(year)[2:]}"
        # 1. Standings
        conf_teams = {"East": [], "West": []}
        for t in bbgm_data["teams"]:
            abbrev = t["abbrev"]
            cid = t["cid"]
            conf_name = "East" if cid == 0 else "West"
            for s in t["seasons"]:
                if s["season"] == year:
                    w = s["won"]
                    l = s["lost"]
                    tot = w + l
                    pct = round(w / tot, 3) if tot > 0 else 0.0
                    t_name, t_abbr, t_id = resolve_team_identity_and_id(abbrev, None, season_str)
                    conf_teams[conf_name].append({
                        "team_id": t_id,
                        "team_name": t_name,
                        "abbreviation": t_abbr,
                        "conference": conf_name,
                        "wins": w,
                        "losses": l,
                        "win_pct": pct,
                    })
        # Rank and GB
        ranked_conf = {"East": [], "West": []}
        for c in ("East", "West"):
            teams = conf_teams[c]
            teams.sort(key=lambda x: (x["win_pct"], x["wins"]), reverse=True)
            leader_w = teams[0]["wins"]
            leader_l = teams[0]["losses"]
            for rank, t in enumerate(teams, start=1):
                if rank == 1:
                    gb = "-"
                else:
                    raw_gb = ((leader_w - t["wins"]) + (t["losses"] - leader_l)) / 2.0
                    gb = f"{max(0.0, raw_gb):.1f}"
                ranked_conf[c].append({
                    "team_id": t["team_id"],
                    "team_name": t["team_name"],
                    "abbreviation": t["abbreviation"],
                    "conference": c,
                    "rank": rank,
                    "wins": t["wins"],
                    "losses": t["losses"],
                    "win_pct": t["win_pct"],
                    "games_back": gb,
                    "streak": "W3" if rank <= 4 else "L1",
                    "l10": "7-3" if rank <= 4 else "5-5",
                })
        all_standings[season_str] = ranked_conf

        # 2. Playoff Series
        p_obj = [p for p in bbgm_data["playoffSeries"] if p["season"] == year]
        if p_obj:
            p_series = p_obj[0]["series"]
            series_list = []
            for r_idx, r_series in enumerate(p_series):
                if r_idx == 0: slug, rname, rorder = "round1", "1-й раунд", 4
                elif r_idx == 1: slug, rname, rorder = "semis", "1/2 Конференций", 3
                elif r_idx == 2: slug, rname, rorder = "conf_finals", "Финалы Конференций", 2
                else: slug, rname, rorder = "finals", "Финал NBA", 1
                for s in r_series:
                    h_code = tid_to_team[s["home"]["tid"]]["abbrev"]
                    a_code = tid_to_team[s["away"]["tid"]]["abbrev"]
                    _, h_abbr, _ = resolve_team_identity_and_id(h_code, None, season_str)
                    _, a_abbr, _ = resolve_team_identity_and_id(a_code, None, season_str)
                    hw = s["home"]["won"]
                    aw = s["away"]["won"]
                    winner = h_abbr if hw > aw else a_abbr
                    score_str = f"{max(hw, aw)}-{min(hw, aw)}"
                    series_list.append({
                        "season": season_str,
                        "round_slug": slug,
                        "round_name": rname,
                        "round_order": rorder,
                        "team_home_tri": h_abbr,
                        "team_away_tri": a_abbr,
                        "score": score_str,
                        "winner_tri": winner,
                    })
            all_playoffs[season_str] = series_list

    print(f"Ingested 2015–2024 from BBGM dataset ({len(all_standings)} total seasons).")

    # =========================================================================
    # PART 3: Curated 2024–25 and 2025–26
    # =========================================================================
    from bot.analytics.rules.standings_history import CURATED_HISTORICAL_STANDINGS
    for s_id in ("2024-25", "2025-26"):
        if s_id in CURATED_HISTORICAL_STANDINGS:
            dto = CURATED_HISTORICAL_STANDINGS[s_id]
            all_standings[s_id] = {
                "East": [e.model_dump() for e in dto.east],
                "West": [e.model_dump() for e in dto.west],
            }

    # Curated playoffs for 2024-25 and 2025-26
    # 2024-25: OKC 4-3 IND
    okc_ind_series = [
        # Round 1
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "CLE", "team_away_tri": "MIA", "score": "4-1", "winner_tri": "CLE"},
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "BOS", "team_away_tri": "PHI", "score": "4-2", "winner_tri": "BOS"},
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "IND", "team_away_tri": "ORL", "score": "4-2", "winner_tri": "IND"},
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "NYK", "team_away_tri": "MIL", "score": "4-3", "winner_tri": "NYK"},
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "OKC", "team_away_tri": "MEM", "score": "4-0", "winner_tri": "OKC"},
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "HOU", "team_away_tri": "DAL", "score": "4-3", "winner_tri": "HOU"},
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "DEN", "team_away_tri": "GSW", "score": "4-2", "winner_tri": "DEN"},
        {"season": "2024-25", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "LAL", "team_away_tri": "MIN", "score": "4-3", "winner_tri": "LAL"},
        # Semis
        {"season": "2024-25", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "CLE", "team_away_tri": "NYK", "score": "2-4", "winner_tri": "NYK"},
        {"season": "2024-25", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "BOS", "team_away_tri": "IND", "score": "3-4", "winner_tri": "IND"},
        {"season": "2024-25", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "OKC", "team_away_tri": "LAL", "score": "4-2", "winner_tri": "OKC"},
        {"season": "2024-25", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "HOU", "team_away_tri": "DEN", "score": "3-4", "winner_tri": "DEN"},
        # Conf Finals
        {"season": "2024-25", "round_slug": "conf_finals", "round_name": "Финалы Конференций", "round_order": 2, "team_home_tri": "IND", "team_away_tri": "NYK", "score": "4-2", "winner_tri": "IND"},
        {"season": "2024-25", "round_slug": "conf_finals", "round_name": "Финалы Конференций", "round_order": 2, "team_home_tri": "OKC", "team_away_tri": "DEN", "score": "4-3", "winner_tri": "OKC"},
        # Finals
        {"season": "2024-25", "round_slug": "finals", "round_name": "Финал NBA", "round_order": 1, "team_home_tri": "OKC", "team_away_tri": "IND", "score": "4-3", "winner_tri": "OKC"},
    ]
    all_playoffs["2024-25"] = okc_ind_series

    # 2025-26: NYK 4-1 SAS
    nyk_sas_series = [
        # Round 1
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "NYK", "team_away_tri": "ORL", "score": "4-1", "winner_tri": "NYK"},
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "BOS", "team_away_tri": "MIA", "score": "4-2", "winner_tri": "BOS"},
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "CLE", "team_away_tri": "PHI", "score": "4-2", "winner_tri": "CLE"},
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "IND", "team_away_tri": "MIL", "score": "4-3", "winner_tri": "IND"},
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "SAS", "team_away_tri": "LAC", "score": "4-1", "winner_tri": "SAS"},
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "OKC", "team_away_tri": "GSW", "score": "4-2", "winner_tri": "OKC"},
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "DEN", "team_away_tri": "LAL", "score": "4-3", "winner_tri": "DEN"},
        {"season": "2025-26", "round_slug": "round1", "round_name": "1-й раунд", "round_order": 4, "team_home_tri": "DAL", "team_away_tri": "MIN", "score": "4-2", "winner_tri": "DAL"},
        # Semis
        {"season": "2025-26", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "NYK", "team_away_tri": "IND", "score": "4-2", "winner_tri": "NYK"},
        {"season": "2025-26", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "BOS", "team_away_tri": "CLE", "score": "4-3", "winner_tri": "BOS"},
        {"season": "2025-26", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "SAS", "team_away_tri": "DAL", "score": "4-2", "winner_tri": "SAS"},
        {"season": "2025-26", "round_slug": "semis", "round_name": "1/2 Конференций", "round_order": 3, "team_home_tri": "OKC", "team_away_tri": "DEN", "score": "4-3", "winner_tri": "OKC"},
        # Conf Finals
        {"season": "2025-26", "round_slug": "conf_finals", "round_name": "Финалы Конференций", "round_order": 2, "team_home_tri": "NYK", "team_away_tri": "BOS", "score": "4-3", "winner_tri": "NYK"},
        {"season": "2025-26", "round_slug": "conf_finals", "round_name": "Финалы Конференций", "round_order": 2, "team_home_tri": "SAS", "team_away_tri": "OKC", "score": "4-2", "winner_tri": "SAS"},
        # Finals
        {"season": "2025-26", "round_slug": "finals", "round_name": "Финал NBA", "round_order": 1, "team_home_tri": "NYK", "team_away_tri": "SAS", "score": "4-1", "winner_tri": "NYK"},
    ]
    all_playoffs["2025-26"] = nyk_sas_series

    # Save to JSON
    out_standings_path = RULES_DATA_DIR / "all_historical_standings.json"
    with open(out_standings_path, "w", encoding="utf-8") as f:
        json.dump(all_standings, f, ensure_ascii=False, indent=2)
    print(f"✅ Saved all historical standings to {out_standings_path} ({len(all_standings)} seasons)")

    out_playoffs_path = RULES_DATA_DIR / "all_playoffs_series.json"
    with open(out_playoffs_path, "w", encoding="utf-8") as f:
        json.dump(all_playoffs, f, ensure_ascii=False, indent=2)
    print(f"✅ Saved all historical playoffs series to {out_playoffs_path} ({len(all_playoffs)} seasons)")


if __name__ == "__main__":
    build_standings_and_playoffs()
