"""Historical registry of NBA Championships won by players and franchises."""
import json
from pathlib import Path
from typing import Optional

_ROSTERS_CACHE: Optional[dict[int, list[str]]] = None


def _load_player_championships() -> dict[int, list[str]]:
    """Dynamically load player championships from relational champion rosters dataset."""
    global _ROSTERS_CACHE
    if _ROSTERS_CACHE is not None:
        return _ROSTERS_CACHE

    _ROSTERS_CACHE = {}
    json_path = Path(__file__).resolve().parent / "data" / "all_historical_champion_rosters.json"
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                entries = json.load(f)
            for item in entries:
                pid = item.get("player_id")
                yr = str(item.get("champion_year", ""))
                if pid and yr:
                    _ROSTERS_CACHE.setdefault(pid, []).append(yr)
            return _ROSTERS_CACHE
        except Exception:
            pass

    # Relational SQLite Fallback if JSON file is missing
    try:
        import sqlite3
        db_path = Path(__file__).resolve().parent.parent.parent.parent / "nba_bot.db"
        if db_path.exists():
            conn = sqlite3.connect(db_path)
            rows = conn.execute("SELECT player_id, champion_year FROM historical_champion_rosters").fetchall()
            for pid, yr in rows:
                _ROSTERS_CACHE.setdefault(pid, []).append(str(yr))
            conn.close()
    except Exception:
        pass

    return _ROSTERS_CACHE


def get_player_championships(player_id: int) -> list[str]:
    """Retrieve list of championship calendar years won by player.
    Dynamically resolved from relational champion rosters without static dictionaries.

    Args:
        player_id: NBA Person ID.

    Returns:
        List of year strings, e.g. ['2012', '2013', '2016', '2020'].
    """
    mapping = _load_player_championships()
    return sorted(list(set(mapping.get(player_id, []))))


# Mapping of NBA franchise team_id -> list of championship calendar years won
TEAM_CHAMPIONSHIPS: dict[int, list[str]] = {
    1610612738: ["1957", "1959", "1960", "1961", "1962", "1963", "1964", "1965", "1966", "1968", "1969", "1974", "1976", "1981", "1984", "1986", "2008", "2024"],  # Boston Celtics (18)
    1610612747: ["1949", "1950", "1952", "1953", "1954", "1972", "1980", "1982", "1985", "1987", "1988", "2000", "2001", "2002", "2009", "2010", "2020"],  # Los Angeles Lakers (17)
    1610612744: ["1947", "1956", "1975", "2015", "2017", "2018", "2022"],  # Golden State Warriors (7)
    1610612741: ["1991", "1992", "1993", "1996", "1997", "1998"],  # Chicago Bulls (6)
    1610612759: ["1999", "2003", "2005", "2007", "2014"],  # San Antonio Spurs (5)
    1610612748: ["2006", "2012", "2013"],  # Miami Heat (3)
    1610612765: ["1989", "1990", "2004"],  # Detroit Pistons (3)
    1610612755: ["1955", "1967", "1983"],  # Philadelphia 76ers (3)
    1610612745: ["1994", "1995"],  # Houston Rockets (2)
    1610612752: ["1970", "1973"],  # New York Knicks (2)
    1610612749: ["1971", "2021"],  # Milwaukee Bucks (2)
    1610612760: ["1979"],  # Oklahoma City Thunder / SuperSonics (1)
    1610612737: ["1958"],  # Atlanta Hawks / St. Louis Hawks (1)
    1610612764: ["1978"],  # Washington Wizards / Bullets (1)
    1610612757: ["1977"],  # Portland Trail Blazers (1)
    1610612742: ["2011"],  # Dallas Mavericks (1)
    1610612739: ["2016"],  # Cleveland Cavaliers (1)
    1610612761: ["2019"],  # Toronto Raptors (1)
    1610612743: ["2023"],  # Denver Nuggets (1)
    1610612758: ["1951"],  # Sacramento Kings / Rochester Royals (1)
    1610612756: [],  # Phoenix Suns (0)
    1610612754: [],  # Indiana Pacers (0)
    1610612746: [],  # LA Clippers (0)
    1610612763: [],  # Memphis Grizzlies (0)
    1610612750: [],  # Minnesota Timberwolves (0)
    1610612740: [],  # New Orleans Pelicans (0)
    1610612762: [],  # Utah Jazz (0)
    1610612751: [],  # Brooklyn Nets (0)
    1610612766: [],  # Charlotte Hornets (0)
    1610612753: [],  # Orlando Magic (0)
}


def get_team_championships(team_id: int) -> list[str]:
    """Retrieve list of championship calendar years won by franchise.
    
    Args:
        team_id: NBA Team ID (e.g. 1610612738 for Boston Celtics).
        
    Returns:
        List of year strings, e.g. ['1957', '1959', ..., '2024'].
    """
    return sorted(TEAM_CHAMPIONSHIPS.get(team_id, []))
