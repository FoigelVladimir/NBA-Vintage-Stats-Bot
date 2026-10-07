"""Domain registry of historical NBA franchise lineage, relocations, and rebrandings."""
from typing import Final, Optional
from bot.utils.season import current_season
from pydantic import BaseModel, ConfigDict, Field


class TeamEraIdentityDTO(BaseModel):
    """Immutable representation of a team's official identity during a specific era/season."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    season: str = Field(..., description="Season label (e.g. '1995-96')")
    team_name: str = Field(..., description="Official franchise name in that era (e.g. 'Seattle SuperSonics')")
    abbreviation: str = Field(..., description="Tri-code in that era (e.g. 'SEA')")
    city: str = Field(..., description="City or home region (e.g. 'Seattle')")


def parse_season_start_year(season: Optional[str]) -> int:
    """Parse start year from season string ('1995-96' -> 1995, '2024' -> 2024)."""
    if not season:
        return int(current_season()[:4])
    s = str(season).strip()
    if "-" in s:
        part = s.split("-")[0]
        if part.isdigit():
            return int(part)
    elif s.isdigit():
        return int(s)
    return int(current_season()[:4])


# Static modern baseline for all 30 current NBA franchises
MODERN_FRANCHISE_IDENTITIES: dict[int, tuple[str, str, str]] = {
    1610612737: ("Atlanta Hawks", "ATL", "Atlanta"),
    1610612738: ("Boston Celtics", "BOS", "Boston"),
    1610612739: ("Cleveland Cavaliers", "CLE", "Cleveland"),
    1610612740: ("New Orleans Pelicans", "NOP", "New Orleans"),
    1610612741: ("Chicago Bulls", "CHI", "Chicago"),
    1610612742: ("Dallas Mavericks", "DAL", "Dallas"),
    1610612743: ("Denver Nuggets", "DEN", "Denver"),
    1610612744: ("Golden State Warriors", "GSW", "Golden State"),
    1610612745: ("Houston Rockets", "HOU", "Houston"),
    1610612746: ("Los Angeles Clippers", "LAC", "Los Angeles"),
    1610612747: ("Los Angeles Lakers", "LAL", "Los Angeles"),
    1610612748: ("Miami Heat", "MIA", "Miami"),
    1610612749: ("Milwaukee Bucks", "MIL", "Milwaukee"),
    1610612750: ("Minnesota Timberwolves", "MIN", "Minnesota"),
    1610612751: ("Brooklyn Nets", "BKN", "Brooklyn"),
    1610612752: ("New York Knicks", "NYK", "New York"),
    1610612753: ("Orlando Magic", "ORL", "Orlando"),
    1610612754: ("Indiana Pacers", "IND", "Indiana"),
    1610612755: ("Philadelphia 76ers", "PHI", "Philadelphia"),
    1610612756: ("Phoenix Suns", "PHX", "Phoenix"),
    1610612757: ("Portland Trail Blazers", "POR", "Portland"),
    1610612758: ("Sacramento Kings", "SAC", "Sacramento"),
    1610612759: ("San Antonio Spurs", "SAS", "San Antonio"),
    1610612760: ("Oklahoma City Thunder", "OKC", "Oklahoma City"),
    1610612761: ("Toronto Raptors", "TOR", "Toronto"),
    1610612762: ("Utah Jazz", "UTA", "Utah"),
    1610612763: ("Memphis Grizzlies", "MEM", "Memphis"),
    1610612764: ("Washington Wizards", "WAS", "Washington"),
    1610612765: ("Detroit Pistons", "DET", "Detroit"),
    1610612766: ("Charlotte Hornets", "CHA", "Charlotte"),
}

TEAM_ID_TO_ABBR: Final[dict[int, str]] = {
    tid: val[1] for tid, val in MODERN_FRANCHISE_IDENTITIES.items()
}


# Historical era rules: (team_id, start_year_inclusive, end_year_inclusive, team_name, abbr, city)
FRANCHISE_ERA_OVERHAULS: list[tuple[int, int, int, str, str, str]] = [
    # 1. Oklahoma City Thunder / Seattle SuperSonics (1610612760)
    (1610612760, 1967, 2007, "Seattle SuperSonics", "SEA", "Seattle"),
    (1610612760, 2008, 9999, "Oklahoma City Thunder", "OKC", "Oklahoma City"),

    # 2. Memphis Grizzlies / Vancouver Grizzlies (1610612763)
    (1610612763, 1995, 2000, "Vancouver Grizzlies", "VAN", "Vancouver"),
    (1610612763, 2001, 9999, "Memphis Grizzlies", "MEM", "Memphis"),

    # 3. Brooklyn Nets / New Jersey Nets (1610612751)
    (1610612751, 1976, 1976, "New York Nets", "NYN", "New York"),
    (1610612751, 1977, 2011, "New Jersey Nets", "NJN", "New Jersey"),
    (1610612751, 2012, 9999, "Brooklyn Nets", "BKN", "Brooklyn"),

    # 4. Charlotte Hornets / Bobcats (1610612766)
    (1610612766, 1988, 2001, "Charlotte Hornets", "CHH", "Charlotte"),
    (1610612766, 2004, 2013, "Charlotte Bobcats", "CHA", "Charlotte"),
    (1610612766, 2014, 9999, "Charlotte Hornets", "CHA", "Charlotte"),

    # 5. New Orleans Pelicans / Hornets (1610612740)
    (1610612740, 2002, 2004, "New Orleans Hornets", "NOH", "New Orleans"),
    (1610612740, 2005, 2006, "NO/Oklahoma City Hornets", "NOK", "New Orleans"),
    (1610612740, 2007, 2012, "New Orleans Hornets", "NOH", "New Orleans"),
    (1610612740, 2013, 9999, "New Orleans Pelicans", "NOP", "New Orleans"),

    # 6. Utah Jazz / New Orleans Jazz (1610612762)
    (1610612762, 1974, 1978, "New Orleans Jazz", "NOJ", "New Orleans"),
    (1610612762, 1979, 9999, "Utah Jazz", "UTA", "Utah"),

    # 7. Golden State Warriors / San Francisco / Philadelphia (1610612744)
    (1610612744, 1946, 1961, "Philadelphia Warriors", "PHW", "Philadelphia"),
    (1610612744, 1962, 1970, "San Francisco Warriors", "SFW", "San Francisco"),
    (1610612744, 1971, 9999, "Golden State Warriors", "GSW", "Golden State"),

    # 8. Los Angeles Clippers / San Diego / Buffalo Braves (1610612746)
    (1610612746, 1970, 1977, "Buffalo Braves", "BUF", "Buffalo"),
    (1610612746, 1978, 1983, "San Diego Clippers", "SDC", "San Diego"),
    (1610612746, 1984, 9999, "Los Angeles Clippers", "LAC", "Los Angeles"),

    # 9. Sacramento Kings / Kansas City / Cincinnati / Rochester (1610612758)
    (1610612758, 1948, 1956, "Rochester Royals", "ROC", "Rochester"),
    (1610612758, 1957, 1971, "Cincinnati Royals", "CIN", "Cincinnati"),
    (1610612758, 1972, 1974, "Kansas City-Omaha Kings", "KCO", "Kansas City"),
    (1610612758, 1975, 1984, "Kansas City Kings", "KCK", "Kansas City"),
    (1610612758, 1985, 9999, "Sacramento Kings", "SAC", "Sacramento"),

    # 10. Washington Wizards / Bullets (1610612764)
    (1610612764, 1961, 1961, "Chicago Packers", "CHP", "Chicago"),
    (1610612764, 1962, 1962, "Chicago Zephyrs", "CHZ", "Chicago"),
    (1610612764, 1963, 1972, "Baltimore Bullets", "BAL", "Baltimore"),
    (1610612764, 1973, 1973, "Capital Bullets", "CAP", "Washington"),
    (1610612764, 1974, 1996, "Washington Bullets", "WSB", "Washington"),
    (1610612764, 1997, 9999, "Washington Wizards", "WAS", "Washington"),

    # 11. Los Angeles Lakers / Minneapolis (1610612747)
    (1610612747, 1948, 1959, "Minneapolis Lakers", "MNL", "Minneapolis"),
    (1610612747, 1960, 9999, "Los Angeles Lakers", "LAL", "Los Angeles"),

    # 12. Detroit Pistons / Fort Wayne (1610612765)
    (1610612765, 1948, 1956, "Fort Wayne Pistons", "FTW", "Fort Wayne"),
    (1610612765, 1957, 9999, "Detroit Pistons", "DET", "Detroit"),

    # 13. Atlanta Hawks / St. Louis / Milwaukee / Tri-Cities (1610612737)
    (1610612737, 1949, 1950, "Tri-Cities Blackhawks", "TCB", "Tri-Cities"),
    (1610612737, 1951, 1954, "Milwaukee Hawks", "MLH", "Milwaukee"),
    (1610612737, 1955, 1967, "St. Louis Hawks", "STL", "St. Louis"),
    (1610612737, 1968, 9999, "Atlanta Hawks", "ATL", "Atlanta"),

    # 14. Philadelphia 76ers / Syracuse Nationals (1610612755)
    (1610612755, 1949, 1962, "Syracuse Nationals", "SYR", "Syracuse"),
    (1610612755, 1963, 9999, "Philadelphia 76ers", "PHI", "Philadelphia"),

    # 15. Houston Rockets / San Diego (1610612745)
    (1610612745, 1967, 1970, "San Diego Rockets", "SDR", "San Diego"),
    (1610612745, 1971, 9999, "Houston Rockets", "HOU", "Houston"),
]


# Canonical name lookup mapping historical and modern names to team_id
FRANCHISE_NAME_TO_TEAM_ID: dict[str, int] = {
    # Modern team names
    "Atlanta Hawks": 1610612737,
    "Boston Celtics": 1610612738,
    "Cleveland Cavaliers": 1610612739,
    "New Orleans Pelicans": 1610612740,
    "Chicago Bulls": 1610612741,
    "Dallas Mavericks": 1610612742,
    "Denver Nuggets": 1610612743,
    "Golden State Warriors": 1610612744,
    "Houston Rockets": 1610612745,
    "Los Angeles Clippers": 1610612746,
    "Los Angeles Lakers": 1610612747,
    "Miami Heat": 1610612748,
    "Milwaukee Bucks": 1610612749,
    "Minnesota Timberwolves": 1610612750,
    "Brooklyn Nets": 1610612751,
    "New York Knicks": 1610612752,
    "Orlando Magic": 1610612753,
    "Indiana Pacers": 1610612754,
    "Philadelphia 76ers": 1610612755,
    "Phoenix Suns": 1610612756,
    "Portland Trail Blazers": 1610612757,
    "Sacramento Kings": 1610612758,
    "San Antonio Spurs": 1610612759,
    "Oklahoma City Thunder": 1610612760,
    "Toronto Raptors": 1610612761,
    "Utah Jazz": 1610612762,
    "Memphis Grizzlies": 1610612763,
    "Washington Wizards": 1610612764,
    "Detroit Pistons": 1610612765,
    "Charlotte Hornets": 1610612766,

    # Historical names
    "Seattle SuperSonics": 1610612760,
    "Seattle Supersonics": 1610612760,
    "Sonics": 1610612760,
    "SuperSonics": 1610612760,
    "Vancouver Grizzlies": 1610612763,
    "New Jersey Nets": 1610612751,
    "New York Nets": 1610612751,
    "Charlotte Bobcats": 1610612766,
    "Bobcats": 1610612766,
    "New Orleans Hornets": 1610612740,
    "NO/Oklahoma City Hornets": 1610612740,
    "New Orleans/Oklahoma City Hornets": 1610612740,
    "New Orleans Jazz": 1610612762,
    "San Francisco Warriors": 1610612744,
    "Philadelphia Warriors": 1610612744,
    "Buffalo Braves": 1610612746,
    "San Diego Clippers": 1610612746,
    "Rochester Royals": 1610612758,
    "Cincinnati Royals": 1610612758,
    "Kansas City-Omaha Kings": 1610612758,
    "Kansas City Kings": 1610612758,
    "Washington Bullets": 1610612764,
    "Bullets": 1610612764,
    "Baltimore Bullets": 1610612764,
    "Capital Bullets": 1610612764,
    "Minneapolis Lakers": 1610612747,
    "Fort Wayne Pistons": 1610612765,
    "St. Louis Hawks": 1610612737,
    "Milwaukee Hawks": 1610612737,
    "Tri-Cities Blackhawks": 1610612737,
    "Syracuse Nationals": 1610612755,
    "San Diego Rockets": 1610612745,
}


class FranchiseLineageRegistry:
    """Pure In-Memory domain registry for NBA franchise lineage, relocation, and era identities."""

    @classmethod
    def get_team_identity(cls, team_id: int, season: Optional[str] = None) -> TeamEraIdentityDTO:
        """Resolve the official team name, abbreviation, and city for a specific historical season.

        Args:
            team_id: NBA official Team ID.
            season: Optional season string (e.g. '1995-96'). If None, returns modern active identity.

        Returns:
            TeamEraIdentityDTO instance with frozen attributes.
        """
        target_season = season or current_season()
        year = parse_season_start_year(target_season)

        # 1. Search era-specific overhauls
        for t_id, start_yr, end_yr, name, abbr, city in FRANCHISE_ERA_OVERHAULS:
            if t_id == team_id and start_yr <= year <= end_yr:
                return TeamEraIdentityDTO(
                    team_id=team_id,
                    season=target_season,
                    team_name=name,
                    abbreviation=abbr,
                    city=city,
                )

        # 2. Modern baseline fallback
        if team_id in MODERN_FRANCHISE_IDENTITIES:
            name, abbr, city = MODERN_FRANCHISE_IDENTITIES[team_id]
            return TeamEraIdentityDTO(
                team_id=team_id,
                season=target_season,
                team_name=name,
                abbreviation=abbr,
                city=city,
            )

        # 3. Unknown team fallback
        return TeamEraIdentityDTO(
            team_id=team_id,
            season=target_season,
            team_name=f"Team {team_id}",
            abbreviation="NBA",
            city="",
        )

    @classmethod
    def resolve_identity(cls, team_id: int, season: Optional[str] = None) -> TeamEraIdentityDTO:
        """Alias for get_team_identity."""
        return cls.get_team_identity(team_id, season)

    @classmethod
    def get_team_id_by_name(cls, name: str) -> Optional[int]:
        """Resolve team_id from historical or modern franchise name.

        Args:
            name: Team name (e.g. 'Seattle SuperSonics', 'Bulls', 'New Jersey Nets').

        Returns:
            Matching team_id or None if unmapped.
        """
        clean_name = str(name).strip()
        if clean_name in FRANCHISE_NAME_TO_TEAM_ID:
            return FRANCHISE_NAME_TO_TEAM_ID[clean_name]

        # Case-insensitive check
        lowered = clean_name.lower()
        for k, v in FRANCHISE_NAME_TO_TEAM_ID.items():
            if k.lower() == lowered:
                return v

        # Substring / partial check
        for k, v in FRANCHISE_NAME_TO_TEAM_ID.items():
            if lowered in k.lower() or k.lower() in lowered:
                return v

        return None
