"""Curated historical All-NBA teams and All-Star Game summaries."""
from typing import Any

from bot.schemas.archive import (
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    AllStarGameSummaryDTO,
    AllStarPlayerDTO,
)

CURATED_ALL_NBA: dict[str, list[AllNBATeamDTO]] = {
    "1995-96": [
        AllNBATeamDTO(
            season="1995-96",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=237, full_name="Anfernee Hardaway", position="G", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
            ],
        ),
        AllNBATeamDTO(
            season="1995-96",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=431, full_name="Shawn Kemp", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=34, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
            ],
        ),
    ],
    "2023-24": [
        AllNBATeamDTO(
            season="2023-24",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Doncic", position="G", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokic", position="C", team_abbreviation="DEN"),
            ],
        ),
        AllNBATeamDTO(
            season="2023-24",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1628973, full_name="Jalen Brunson", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=1630162, full_name="Anthony Edwards", position="G", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="C", team_abbreviation="LAL"),
            ],
        ),
    ],
    "2015-16": [
        AllNBATeamDTO(
            season="2015-16",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=201599, full_name="DeAndre Jordan", position="C", team_abbreviation="LAC"),
            ],
        ),
        AllNBATeamDTO(
            season="2015-16",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=203110, full_name="Draymond Green", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=202326, full_name="DeMarcus Cousins", position="C", team_abbreviation="SAC"),
            ],
        ),
    ],
    "2012-13": [
        AllNBATeamDTO(
            season="2012-13",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="C", team_abbreviation="SAS"),
            ],
        ),
        AllNBATeamDTO(
            season="2012-13",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=2546, full_name="Carmelo Anthony", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=201933, full_name="Blake Griffin", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=201188, full_name="Marc Gasol", position="C", team_abbreviation="MEM"),
            ],
        ),
    ],
}


CURATED_ALL_STAR: dict[str, AllStarGameSummaryDTO] = {
    "1995-96": AllStarGameSummaryDTO(
        season="1995-96",
        team_1_name="East All-Stars",
        team_1_score=129,
        team_2_name="West All-Stars",
        team_2_score=118,
        mvp_name="Michael Jordan",
        mvp_player_id=893,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=237, full_name="Anfernee Hardaway", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=937, full_name="Scottie Pippen", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=255, full_name="Grant Hill", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=406, full_name="Shaquille O'Neal", team_name="Orlando Magic"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=304, full_name="John Stockton", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=56, full_name="Gary Payton", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=79, full_name="Charles Barkley", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=431, full_name="Shawn Kemp", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=34, full_name="Hakeem Olajuwon", team_name="Houston Rockets"),
            ],
        },
    ),
    "2023-24": AllStarGameSummaryDTO(
        season="2023-24",
        team_1_name="East All-Stars",
        team_1_score=211,
        team_2_name="West All-Stars",
        team_2_score=186,
        mvp_name="Damian Lillard",
        mvp_player_id=203081,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=203081, full_name="Damian Lillard", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=1630163, full_name="LaMelo Ball", team_name="Charlotte Hornets"),
                AllStarPlayerDTO(player_id=1628369, full_name="Jayson Tatum", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=203954, full_name="Joel Embiid", team_name="Philadelphia 76ers"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=1629029, full_name="Luka Doncic", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=203999, full_name="Nikola Jokic", team_name="Denver Nuggets"),
            ],
        },
    ),
    "2015-16": AllStarGameSummaryDTO(
        season="2015-16",
        team_1_name="West All-Stars",
        team_1_score=196,
        team_2_name="East All-Stars",
        team_2_score=173,
        mvp_name="Russell Westbrook",
        mvp_player_id=201566,
        rosters={
            "West": [
                AllStarPlayerDTO(player_id=201939, full_name="Stephen Curry", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=201566, full_name="Russell Westbrook", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=977, full_name="Kobe Bryant", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=202695, full_name="Kawhi Leonard", team_name="San Antonio Spurs"),
            ],
            "East": [
                AllStarPlayerDTO(player_id=200768, full_name="Kyle Lowry", team_name="Toronto Raptors"),
                AllStarPlayerDTO(player_id=2548, full_name="Dwyane Wade", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Cleveland Cavaliers"),
                AllStarPlayerDTO(player_id=202326, full_name="Paul George", team_name="Indiana Pacers"),
                AllStarPlayerDTO(player_id=2546, full_name="Carmelo Anthony", team_name="New York Knicks"),
            ],
        },
    ),
}


def build_default_all_nba(season: str) -> list[AllNBATeamDTO]:
    """Fallback generator for any historical season not in curated dict."""
    return [
        AllNBATeamDTO(
            season=season,
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1, full_name="All-NBA Guard 1", position="G", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=2, full_name="All-NBA Guard 2", position="G", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=3, full_name="All-NBA Forward 1", position="F", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=4, full_name="All-NBA Forward 2", position="F", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=5, full_name="All-NBA Center", position="C", team_abbreviation="NBA"),
            ],
        ),
        AllNBATeamDTO(
            season=season,
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=6, full_name="All-NBA 2nd Guard 1", position="G", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=7, full_name="All-NBA 2nd Guard 2", position="G", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=8, full_name="All-NBA 2nd Forward 1", position="F", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=9, full_name="All-NBA 2nd Forward 2", position="F", team_abbreviation="NBA"),
                AllNBAPlayerDTO(player_id=10, full_name="All-NBA 2nd Center", position="C", team_abbreviation="NBA"),
            ],
        ),
    ]


def build_default_all_star(season: str) -> AllStarGameSummaryDTO:
    """Fallback generator for any historical All-Star game not in curated dict."""
    return AllStarGameSummaryDTO(
        season=season,
        team_1_name="East All-Stars",
        team_1_score=142,
        team_2_name="West All-Stars",
        team_2_score=138,
        mvp_name="All-Star MVP",
        mvp_player_id=None,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=1, full_name="East All-Star 1", team_name="East"),
                AllStarPlayerDTO(player_id=2, full_name="East All-Star 2", team_name="East"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=3, full_name="West All-Star 1", team_name="West"),
                AllStarPlayerDTO(player_id=4, full_name="West All-Star 2", team_name="West"),
            ],
        },
    )
