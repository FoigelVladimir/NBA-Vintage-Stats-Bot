"""Historical registry of NBA Championships won by players."""
from typing import Optional

# Mapping of player_id -> list of championship calendar years won
PLAYER_CHAMPIONSHIPS: dict[int, list[str]] = {
    # All-Time Legends
    78049: ["1957", "1959", "1960", "1961", "1962", "1963", "1964", "1965", "1966", "1968", "1969"],  # Bill Russell (11)
    893: ["1991", "1992", "1993", "1996", "1997", "1998"],  # Michael Jordan (6)
    937: ["1991", "1992", "1993", "1996", "1997", "1998"],  # Scottie Pippen (6)
    76003: ["1971", "1980", "1982", "1985", "1987", "1988"],  # Kareem Abdul-Jabbar (6)
    77142: ["1980", "1982", "1985", "1987", "1988"],  # Magic Johnson (5)
    977: ["2000", "2001", "2002", "2009", "2010"],  # Kobe Bryant (5)
    1495: ["1999", "2003", "2005", "2007", "2014"],  # Tim Duncan (5)
    23: ["1989", "1990", "1996", "1997", "1998"],  # Dennis Rodman (5)
    109: ["1994", "1995", "2000", "2001", "2002", "2005", "2007"],  # Robert Horry (7)
    
    # 2000s - 2020s Era
    2544: ["2012", "2013", "2016", "2020"],  # LeBron James (4)
    201939: ["2015", "2017", "2018", "2022"],  # Stephen Curry (4)
    202691: ["2015", "2017", "2018", "2022"],  # Klay Thompson (4)
    203110: ["2015", "2017", "2018", "2022"],  # Draymond Green (4)
    2738: ["2015", "2017", "2018", "2022"],  # Andre Iguodala (4)
    406: ["2000", "2001", "2002", "2006"],  # Shaquille O'Neal (4)
    1938: ["2003", "2005", "2007", "2014"],  # Manu Ginobili (4)
    2225: ["2003", "2005", "2007", "2014"],  # Tony Parker (4)
    
    # 3x Champions
    1449: ["1981", "1984", "1986"],  # Larry Bird (3)
    2548: ["2006", "2012", "2013"],  # Dwyane Wade (3)
    2617: ["2006", "2012", "2013"],  # Udonis Haslem (3)
    201980: ["2014", "2019", "2020"],  # Danny Green (3)
    201580: ["2017", "2018", "2020"],  # JaVale McGee (3)
    203943: ["2017", "2018", "2022"],  # Kevon Looney (3)
    
    # 2x Champions
    201142: ["2017", "2018"],  # Kevin Durant (2)
    202695: ["2014", "2019"],  # Kawhi Leonard (2)
    165: ["1994", "1995"],  # Hakeem Olajuwon (2)
    78318: ["1989", "1990"],  # Isiah Thomas (2)
    2547: ["2012", "2013"],  # Chris Bosh (2)
    2200: ["2009", "2010"],  # Pau Gasol (2)
    200765: ["2008", "2020"],  # Rajon Rondo (2)
    951: ["2008", "2013"],  # Ray Allen (2)
    201937: ["2020", "2023"],  # Kentavious Caldwell-Pope (2)
    201950: ["2021", "2024"],  # Jrue Holiday (2)
    1630165: ["2020", "2025"],  # Alex Caruso (2: LAL 2020, OKC 2025)
    1628384: ["2019", "2026"],  # OG Anunoby (2: TOR 2019, NYK 2026)
    
    # 1x Champions
    203507: ["2021"],  # Giannis Antetokounmpo (2021)
    203114: ["2021"],  # Khris Middleton (2021)
    201572: ["2021"],  # Brook Lopez (2021)
    1626171: ["2021"],  # Bobby Portis (2021)
    203999: ["2023"],  # Nikola Jokic (2023)
    1627750: ["2023"],  # Jamal Murray (2023)
    203932: ["2023"],  # Aaron Gordon (2023)
    1629008: ["2023"],  # Michael Porter Jr. (2023)
    1628369: ["2024"],  # Jayson Tatum (2024)
    1627759: ["2024"],  # Jaylen Brown (2024)
    1628401: ["2024"],  # Derrick White (2024)
    204001: ["2024"],  # Kristaps Porzingis (2024)
    201143: ["2024"],  # Al Horford (2024)
    1630202: ["2024"],  # Payton Pritchard (2024)
    1628983: ["2025"],  # Shai Gilgeous-Alexander (2025)
    1631096: ["2025"],  # Chet Holmgren (2025)
    1631114: ["2025"],  # Jalen Williams (2025)
    1629652: ["2025"],  # Luguentz Dort (2025)
    1628392: ["2025"],  # Isaiah Hartenstein (2025)
    1641717: ["2025"],  # Cason Wallace (2025)
    1628973: ["2026"],  # Jalen Brunson (2026)
    1626157: ["2026"],  # Karl-Anthony Towns (2026)
    1628969: ["2026"],  # Mikal Bridges (2026)
    1628404: ["2026"],  # Josh Hart (2026)
    1629011: ["2026"],  # Mitchell Robinson (2026)
    1630540: ["2026"],  # Miles McBride (2026)
    1717: ["2011"],  # Dirk Nowitzki (2011)
    467: ["2011"],  # Jason Kidd (2011)
    708: ["2008"],  # Kevin Garnett (2008)
    1718: ["2008"],  # Paul Pierce (2008)
    202681: ["2016"],  # Kyrie Irving (2016)
    201567: ["2016"],  # Kevin Love (2016)
    203076: ["2020"],  # Anthony Davis (2020)
    1627783: ["2019"],  # Pascal Siakam (2019)
    200768: ["2019"],  # Kyle Lowry (2019)
    1627832: ["2019"],  # Fred VanVleet (2019)
}


def get_player_championships(player_id: int) -> list[str]:
    """Retrieve list of championship calendar years won by player.
    
    Args:
        player_id: NBA Person ID.
        
    Returns:
        List of year strings, e.g. ['2012', '2013', '2016', '2020'].
    """
    return sorted(PLAYER_CHAMPIONSHIPS.get(player_id, []))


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
