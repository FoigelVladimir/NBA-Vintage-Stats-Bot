"""Curated historical All-NBA teams and All-Star Game summaries across iconic NBA eras."""
from typing import Any, Optional

from bot.analytics.rules.all_nba_history import (
    ALL_NBA_HISTORICAL_ROSTERS,
    get_historical_all_nba_roster,
)
from bot.analytics.rules.all_star_history import (
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.schemas.archive import (
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    AllStarGameFormat,
    AllStarGameSummaryDTO,
    AllStarPlayerDTO,
)

CURATED_ALL_NBA: dict[str, list[AllNBATeamDTO]] = ALL_NBA_HISTORICAL_ROSTERS
_LEGACY_CURATED_ALL_NBA: dict[str, list[AllNBATeamDTO]] = {
    # 1950s: Pioneer Era
    "1950-51": [
        AllNBATeamDTO(
            season="1950-51",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76514, full_name="Bob Davies", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=76118, full_name="Ralph Beard", position="G", team_abbreviation="INO"),
                AllNBAPlayerDTO(player_id=76899, full_name="Alex Groza", position="F", team_abbreviation="INO"),
                AllNBAPlayerDTO(player_id=77429, full_name="Ed Macauley", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=600012, full_name="George Mikan", position="C", team_abbreviation="MNL"),
            ],
        ),
        AllNBATeamDTO(
            season="1950-51",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76261, full_name="Frank Brian", position="G", team_abbreviation="TCB"),
                AllNBAPlayerDTO(player_id=77519, full_name="Dick McGuire", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=76764, full_name="Joe Fulks", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=77593, full_name="Vern Mikkelsen", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="C", team_abbreviation="SYR"),
            ],
        ),
    ],
    # 1960s: Classic Dynasty & Wilt 100 pt season
    "1961-62": [
        AllNBATeamDTO(
            season="1961-62",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHW"),
            ],
        ),
        AllNBATeamDTO(
            season="1961-62",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76902, full_name="Richie Guerin", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=76988, full_name="Tom Heinsohn", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78384, full_name="Jack Twyman", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
            ],
        ),
    ],
    # 1970s: Kareem Bucks Era
    "1970-71": [
        AllNBATeamDTO(
            season="1970-71",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76750, full_name="Walt Frazier", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=76166, full_name="Dave Bing", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76489, full_name="Billy Cunningham", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="MIL"),
            ],
        ),
        AllNBATeamDTO(
            season="1970-71",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77141, full_name="Gus Johnson", position="F", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=77404, full_name="Bob Love", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=77929, full_name="Willis Reed", position="C", team_abbreviation="NYK"),
            ],
        ),
    ],
    # 1979-80: Arrival of Magic & Bird
    "1979-80": [
        AllNBATeamDTO(
            season="1979-80",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=78505, full_name="Paul Westphal", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1979-80",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77140, full_name="Dennis Johnson", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=77149, full_name="Marques Johnson", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=78028, full_name="Dan Roundfield", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="HOU"),
            ],
        ),
    ],
    # 1985-86: Bird Celtics 67-15 peak
    "1985-86": [
        AllNBATeamDTO(
            season="1985-86",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=78318, full_name="Isiah Thomas", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1985-86",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=926, full_name="Alvin Robertson", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=77626, full_name="Sidney Moncrief", position="G", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76673, full_name="Alex English", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
            ],
        ),
    ],
    # 1987-88: Michael Jordan MVP, DPOY, ASG MVP
    "1987-88": [
        AllNBATeamDTO(
            season="1987-88",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
            ],
        ),
        AllNBATeamDTO(
            season="1987-88",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=17, full_name="Clyde Drexler", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=121, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
            ],
        ),
    ],
    # 1992-93: Bulls First Three-Peat
    "1992-93": [
        AllNBATeamDTO(
            season="1992-93",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=899, full_name="Mark Price", position="G", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
            ],
        ),
        AllNBATeamDTO(
            season="1992-93",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=247, full_name="Joe Dumars", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=913, full_name="Larry Johnson", position="F", team_abbreviation="CHA"),
                AllNBAPlayerDTO(player_id=121, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
            ],
        ),
    ],
    # 1995-96: Bulls 72-10 Historic Season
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
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
            ],
        ),
    ],
    # 1996-97: Bulls 69 wins & Glen Rice ASG record
    "1996-97": [
        AllNBATeamDTO(
            season="1996-97",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=896, full_name="Tim Hardaway", position="G", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
            ],
        ),
        AllNBATeamDTO(
            season="1996-97",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=779, full_name="Glen Rice", position="F", team_abbreviation="CHH"),
                AllNBAPlayerDTO(player_id=121, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
            ],
        ),
    ],
    # 1997-98: "The Last Dance" & Kobe's 1st ASG
    "1997-98": [
        AllNBATeamDTO(
            season="1997-98",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1997-98",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=393, full_name="Rod Strickland", position="G", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
            ],
        ),
    ],
    # 2002-03: Duncan MVP & Jordan Final Season
    "2002-03": [
        AllNBATeamDTO(
            season="2002-03",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="G", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="2002-03",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=467, full_name="Jason Kidd", position="G", team_abbreviation="NJN"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=185, full_name="Chris Webber", position="F", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=1112, full_name="Ben Wallace", position="C", team_abbreviation="DET"),
            ],
        ),
    ],
    # 2007-08: Kobe MVP & Celtics Big 3 Championship
    "2007-08": [
        AllNBATeamDTO(
            season="2007-08",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="NOH"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="ORL"),
            ],
        ),
        AllNBATeamDTO(
            season="2007-08",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=101114, full_name="Deron Williams", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=2405, full_name="Amar'e Stoudemire", position="C", team_abbreviation="PHX"),
            ],
        ),
    ],
    # 2012-13: LeBron Heat 27-Game Streak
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
    # 2015-16: GSW 73-9 & Cavs 3-1 Comeback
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
    # 2017-18: Harden MVP & GSW Dynasty
    "2017-18": [
        AllNBATeamDTO(
            season="2017-18",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="C", team_abbreviation="NOP"),
            ],
        ),
        AllNBATeamDTO(
            season="2017-18",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=200746, full_name="LaMarcus Aldridge", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=203954, full_name="Joel Embiid", position="C", team_abbreviation="PHI"),
            ],
        ),
    ],
    # 2019-20: Lakers Bubble Ring & Giannis MVP
    "2019-20": [
        AllNBATeamDTO(
            season="2019-20",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Doncic", position="G", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="C", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="2019-20",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=1627783, full_name="Pascal Siakam", position="F", team_abbreviation="TOR"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokic", position="C", team_abbreviation="DEN"),
            ],
        ),
    ],
    # 2020-21: Jokic 1st MVP & Giannis Finals MVP
    "2020-21": [
        AllNBATeamDTO(
            season="2020-21",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Doncic", position="G", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokic", position="C", team_abbreviation="DEN"),
            ],
        ),
        AllNBATeamDTO(
            season="2020-21",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=203944, full_name="Julius Randle", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=203954, full_name="Joel Embiid", position="C", team_abbreviation="PHI"),
            ],
        ),
    ],
    # 2023-24: Boston Championship & Positionless All-NBA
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
    # 2024-25: Latest NBA Season
    "2024-25": [
        AllNBATeamDTO(
            season="2024-25",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Doncic", position="G", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokic", position="C", team_abbreviation="DEN"),
            ],
        ),
        AllNBATeamDTO(
            season="2024-25",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=1630162, full_name="Anthony Edwards", position="G", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="C", team_abbreviation="LAL"),
            ],
        ),
    ],
    "2025-26": [
        AllNBATeamDTO(
            season="2025-26",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Doncic", position="G", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=1641705, full_name="Victor Wembanyama", position="C", team_abbreviation="SAS"),
            ],
        ),
        AllNBATeamDTO(
            season="2025-26",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1630162, full_name="Anthony Edwards", position="G", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=1628973, full_name="Jalen Brunson", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=1627759, full_name="Jaylen Brown", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokic", position="C", team_abbreviation="DEN"),
            ],
        ),
    ],
}


CURATED_ALL_STAR: dict[str, AllStarGameSummaryDTO] = {
    # 1950-51: First NBA All-Star Game (Boston Garden)
    "1950-51": AllStarGameSummaryDTO(
        season="1950-51",
        team_1_name="East All-Stars",
        team_1_score=111,
        team_2_name="West All-Stars",
        team_2_score=94,
        mvp_name="Ed Macauley",
        mvp_player_id=77429,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=600003, full_name="Bob Cousy", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=76764, full_name="Joe Fulks", team_name="Philadelphia Warriors"),
                AllStarPlayerDTO(player_id=77429, full_name="Ed Macauley", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=78076, full_name="Dolph Schayes", team_name="Syracuse Nationals"),
                AllStarPlayerDTO(player_id=76056, full_name="Paul Arizin", team_name="Philadelphia Warriors"),
                AllStarPlayerDTO(player_id=77519, full_name="Dick McGuire", team_name="New York Knicks"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=600012, full_name="George Mikan", team_name="Minneapolis Lakers"),
                AllStarPlayerDTO(player_id=76514, full_name="Bob Davies", team_name="Rochester Royals"),
                AllStarPlayerDTO(player_id=76899, full_name="Alex Groza", team_name="Indianapolis Olympians"),
                AllStarPlayerDTO(player_id=76261, full_name="Frank Brian", team_name="Tri-Cities Blackhawks"),
                AllStarPlayerDTO(player_id=77593, full_name="Vern Mikkelsen", team_name="Minneapolis Lakers"),
            ],
        },
    ),
    # 1961-62: Wilt 42 pts & Pettit 27 reb MVP
    "1961-62": AllStarGameSummaryDTO(
        season="1961-62",
        team_1_name="West All-Stars",
        team_1_score=150,
        team_2_name="East All-Stars",
        team_2_score=130,
        mvp_name="Bob Pettit",
        mvp_player_id=77847,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "West": [
                AllStarPlayerDTO(player_id=600015, full_name="Oscar Robertson", team_name="Cincinnati Royals"),
                AllStarPlayerDTO(player_id=78497, full_name="Jerry West", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=76127, full_name="Elgin Baylor", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=77847, full_name="Bob Pettit", team_name="St. Louis Hawks"),
                AllStarPlayerDTO(player_id=76136, full_name="Walt Bellamy", team_name="Chicago Packers"),
            ],
            "East": [
                AllStarPlayerDTO(player_id=600003, full_name="Bob Cousy", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=76882, full_name="Hal Greer", team_name="Syracuse Nationals"),
                AllStarPlayerDTO(player_id=76902, full_name="Richie Guerin", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=76988, full_name="Tom Heinsohn", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", team_name="Philadelphia Warriors"),
                AllStarPlayerDTO(player_id=78049, full_name="Bill Russell", team_name="Boston Celtics"),
            ],
        },
    ),
    # 1970-71: Lenny Wilkens MVP in San Diego
    "1970-71": AllStarGameSummaryDTO(
        season="1970-71",
        team_1_name="West All-Stars",
        team_1_score=108,
        team_2_name="East All-Stars",
        team_2_score=107,
        mvp_name="Lenny Wilkens",
        mvp_player_id=600010,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "West": [
                AllStarPlayerDTO(player_id=78497, full_name="Jerry West", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=76166, full_name="Dave Bing", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=76979, full_name="Elvin Hayes", team_name="San Diego Rockets"),
                AllStarPlayerDTO(player_id=600010, full_name="Lenny Wilkens", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=600015, full_name="Oscar Robertson", team_name="Milwaukee Bucks"),
            ],
            "East": [
                AllStarPlayerDTO(player_id=76750, full_name="Walt Frazier", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=77627, full_name="Earl Monroe", team_name="Baltimore Bullets"),
                AllStarPlayerDTO(player_id=76970, full_name="John Havlicek", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=76489, full_name="Billy Cunningham", team_name="Philadelphia 76ers"),
                AllStarPlayerDTO(player_id=77929, full_name="Willis Reed", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=78392, full_name="Wes Unseld", team_name="Baltimore Bullets"),
            ],
        },
    ),
    # 1979-80: George Gervin 34 pts & Bird/Magic Debut
    "1979-80": AllStarGameSummaryDTO(
        season="1979-80",
        team_1_name="East All-Stars",
        team_1_score=144,
        team_2_name="West All-Stars",
        team_2_score=136,
        mvp_name="George Gervin",
        mvp_player_id=76804,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=76804, full_name="George Gervin", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=76681, full_name="Julius Erving", team_name="Philadelphia 76ers"),
                AllStarPlayerDTO(player_id=1449, full_name="Larry Bird", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=77449, full_name="Moses Malone", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=76979, full_name="Elvin Hayes", team_name="Washington Bullets"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=77142, full_name="Magic Johnson", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=78505, full_name="Paul Westphal", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=76504, full_name="Adrian Dantley", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=77149, full_name="Marques Johnson", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="Los Angeles Lakers"),
            ],
        },
    ),
    # 1985-86: Isiah Thomas 30 pts, 10 ast in Dallas
    "1985-86": AllStarGameSummaryDTO(
        season="1985-86",
        team_1_name="East All-Stars",
        team_1_score=139,
        team_2_name="West All-Stars",
        team_2_score=132,
        mvp_name="Isiah Thomas",
        mvp_player_id=78318,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=78318, full_name="Isiah Thomas", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=76681, full_name="Julius Erving", team_name="Philadelphia 76ers"),
                AllStarPlayerDTO(player_id=1449, full_name="Larry Bird", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=77449, full_name="Moses Malone", team_name="Washington Bullets"),
                AllStarPlayerDTO(player_id=1122, full_name="Dominique Wilkins", team_name="Atlanta Hawks"),
                AllStarPlayerDTO(player_id=121, full_name="Patrick Ewing", team_name="New York Knicks"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=77142, full_name="Magic Johnson", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=926, full_name="Alvin Robertson", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=78625, full_name="James Worthy", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=78055, full_name="Ralph Sampson", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="Houston Rockets"),
            ],
        },
    ),
    # 1987-88: Michael Jordan 40 pts Chicago All-Star
    "1987-88": AllStarGameSummaryDTO(
        season="1987-88",
        team_1_name="East All-Stars",
        team_1_score=138,
        team_2_name="West All-Stars",
        team_2_score=133,
        mvp_name="Michael Jordan",
        mvp_player_id=893,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=78318, full_name="Isiah Thomas", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=1122, full_name="Dominique Wilkins", team_name="Atlanta Hawks"),
                AllStarPlayerDTO(player_id=1449, full_name="Larry Bird", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=77449, full_name="Moses Malone", team_name="Washington Bullets"),
                AllStarPlayerDTO(player_id=121, full_name="Patrick Ewing", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=787, full_name="Charles Barkley", team_name="Philadelphia 76ers"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=77142, full_name="Magic Johnson", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=77376, full_name="Lafayette Lever", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=76673, full_name="Alex English", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=252, full_name="Karl Malone", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=17, full_name="Clyde Drexler", team_name="Portland Trail Blazers"),
            ],
        },
    ),
    # 1992-93: Salt Lake City OT & Malone/Stockton Co-MVPs
    "1992-93": AllStarGameSummaryDTO(
        season="1992-93",
        team_1_name="West All-Stars",
        team_1_score=135,
        team_2_name="East All-Stars",
        team_2_score=132,
        mvp_name="Karl Malone & John Stockton",
        mvp_player_id=252,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "West": [
                AllStarPlayerDTO(player_id=304, full_name="John Stockton", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=17, full_name="Clyde Drexler", team_name="Portland Trail Blazers"),
                AllStarPlayerDTO(player_id=787, full_name="Charles Barkley", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=252, full_name="Karl Malone", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=764, full_name="David Robinson", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=431, full_name="Shawn Kemp", team_name="Seattle SuperSonics"),
            ],
            "East": [
                AllStarPlayerDTO(player_id=78318, full_name="Isiah Thomas", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=937, full_name="Scottie Pippen", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=913, full_name="Larry Johnson", team_name="Charlotte Hornets"),
                AllStarPlayerDTO(player_id=406, full_name="Shaquille O'Neal", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=121, full_name="Patrick Ewing", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=899, full_name="Mark Price", team_name="Cleveland Cavaliers"),
            ],
        },
    ),
    # 1995-96: Michael Jordan MVP in San Antonio
    "1995-96": AllStarGameSummaryDTO(
        season="1995-96",
        team_1_name="East All-Stars",
        team_1_score=129,
        team_2_name="West All-Stars",
        team_2_score=118,
        mvp_name="Michael Jordan",
        mvp_player_id=893,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=237, full_name="Anfernee Hardaway", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=937, full_name="Scottie Pippen", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=255, full_name="Grant Hill", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=406, full_name="Shaquille O'Neal", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=121, full_name="Patrick Ewing", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=397, full_name="Reggie Miller", team_name="Indiana Pacers"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=304, full_name="John Stockton", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=56, full_name="Gary Payton", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=787, full_name="Charles Barkley", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=431, full_name="Shawn Kemp", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=252, full_name="Karl Malone", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=764, full_name="David Robinson", team_name="San Antonio Spurs"),
            ],
        },
    ),
    # 1996-97: Glen Rice 20-pt 3rd Q record MVP
    "1996-97": AllStarGameSummaryDTO(
        season="1996-97",
        team_1_name="East All-Stars",
        team_1_score=132,
        team_2_name="West All-Stars",
        team_2_score=120,
        mvp_name="Glen Rice",
        mvp_player_id=779,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=237, full_name="Anfernee Hardaway", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=255, full_name="Grant Hill", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=937, full_name="Scottie Pippen", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=121, full_name="Patrick Ewing", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=779, full_name="Glen Rice", team_name="Charlotte Hornets"),
                AllStarPlayerDTO(player_id=397, full_name="Reggie Miller", team_name="Indiana Pacers"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=56, full_name="Gary Payton", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=304, full_name="John Stockton", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=431, full_name="Shawn Kemp", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=252, full_name="Karl Malone", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=406, full_name="Shaquille O'Neal", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=787, full_name="Charles Barkley", team_name="Houston Rockets"),
            ],
        },
    ),
    # 1997-98: MSG All-Star Game: Jordan MVP & Kobe 1st ASG
    "1997-98": AllStarGameSummaryDTO(
        season="1997-98",
        team_1_name="East All-Stars",
        team_1_score=135,
        team_2_name="West All-Stars",
        team_2_score=114,
        mvp_name="Michael Jordan",
        mvp_player_id=893,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=237, full_name="Anfernee Hardaway", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Chicago Bulls"),
                AllStarPlayerDTO(player_id=255, full_name="Grant Hill", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=431, full_name="Shawn Kemp", team_name="Cleveland Cavaliers"),
                AllStarPlayerDTO(player_id=87, full_name="Dikembe Mutombo", team_name="Atlanta Hawks"),
                AllStarPlayerDTO(player_id=397, full_name="Reggie Miller", team_name="Indiana Pacers"),
                AllStarPlayerDTO(player_id=779, full_name="Glen Rice", team_name="Charlotte Hornets"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=56, full_name="Gary Payton", team_name="Seattle SuperSonics"),
                AllStarPlayerDTO(player_id=977, full_name="Kobe Bryant", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=708, full_name="Kevin Garnett", team_name="Minnesota Timberwolves"),
                AllStarPlayerDTO(player_id=252, full_name="Karl Malone", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=406, full_name="Shaquille O'Neal", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=1495, full_name="Tim Duncan", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=764, full_name="David Robinson", team_name="San Antonio Spurs"),
            ],
        },
    ),
    # 2002-03: Atlanta 2OT, Garnett 37 pts & Jordan Farewell
    "2002-03": AllStarGameSummaryDTO(
        season="2002-03",
        team_1_name="West All-Stars",
        team_1_score=155,
        team_2_name="East All-Stars",
        team_2_score=145,
        mvp_name="Kevin Garnett",
        mvp_player_id=708,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "West": [
                AllStarPlayerDTO(player_id=1883, full_name="Steve Francis", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=977, full_name="Kobe Bryant", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=708, full_name="Kevin Garnett", team_name="Minnesota Timberwolves"),
                AllStarPlayerDTO(player_id=1495, full_name="Tim Duncan", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=2397, full_name="Yao Ming", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=406, full_name="Shaquille O'Neal", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=959, full_name="Steve Nash", team_name="Dallas Mavericks"),
            ],
            "East": [
                AllStarPlayerDTO(player_id=947, full_name="Allen Iverson", team_name="Philadelphia 76ers"),
                AllStarPlayerDTO(player_id=893, full_name="Michael Jordan", team_name="Washington Wizards"),
                AllStarPlayerDTO(player_id=1503, full_name="Tracy McGrady", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=979, full_name="Jermaine O'Neal", team_name="Indiana Pacers"),
                AllStarPlayerDTO(player_id=1112, full_name="Ben Wallace", team_name="Detroit Pistons"),
                AllStarPlayerDTO(player_id=467, full_name="Jason Kidd", team_name="New Jersey Nets"),
                AllStarPlayerDTO(player_id=1713, full_name="Vince Carter", team_name="Toronto Raptors"),
                AllStarPlayerDTO(player_id=1718, full_name="Paul Pierce", team_name="Boston Celtics"),
            ],
        },
    ),
    # 2007-08: LeBron James MVP in New Orleans
    "2007-08": AllStarGameSummaryDTO(
        season="2007-08",
        team_1_name="East All-Stars",
        team_1_score=134,
        team_2_name="West All-Stars",
        team_2_score=128,
        mvp_name="LeBron James",
        mvp_player_id=2544,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=467, full_name="Jason Kidd", team_name="New Jersey Nets"),
                AllStarPlayerDTO(player_id=2548, full_name="Dwyane Wade", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Cleveland Cavaliers"),
                AllStarPlayerDTO(player_id=708, full_name="Kevin Garnett", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=2730, full_name="Dwight Howard", team_name="Orlando Magic"),
                AllStarPlayerDTO(player_id=951, full_name="Ray Allen", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=1718, full_name="Paul Pierce", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=2547, full_name="Chris Bosh", team_name="Toronto Raptors"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=947, full_name="Allen Iverson", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=977, full_name="Kobe Bryant", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=2546, full_name="Carmelo Anthony", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=1495, full_name="Tim Duncan", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=2397, full_name="Yao Ming", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=101108, full_name="Chris Paul", team_name="New Orleans Hornets"),
                AllStarPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=959, full_name="Steve Nash", team_name="Phoenix Suns"),
            ],
        },
    ),
    # 2012-13: Chris Paul 20 pts, 15 ast MVP in Houston
    "2012-13": AllStarGameSummaryDTO(
        season="2012-13",
        team_1_name="West All-Stars",
        team_1_score=143,
        team_2_name="East All-Stars",
        team_2_score=138,
        mvp_name="Chris Paul",
        mvp_player_id=101108,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "West": [
                AllStarPlayerDTO(player_id=101108, full_name="Chris Paul", team_name="Los Angeles Clippers"),
                AllStarPlayerDTO(player_id=977, full_name="Kobe Bryant", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=201933, full_name="Blake Griffin", team_name="Los Angeles Clippers"),
                AllStarPlayerDTO(player_id=2730, full_name="Dwight Howard", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201566, full_name="Russell Westbrook", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=201935, full_name="James Harden", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=1495, full_name="Tim Duncan", team_name="San Antonio Spurs"),
            ],
            "East": [
                AllStarPlayerDTO(player_id=2548, full_name="Dwyane Wade", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=2546, full_name="Carmelo Anthony", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=708, full_name="Kevin Garnett", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=2547, full_name="Chris Bosh", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=202681, full_name="Kyrie Irving", team_name="Cleveland Cavaliers"),
                AllStarPlayerDTO(player_id=202331, full_name="Paul George", team_name="Indiana Pacers"),
            ],
        },
    ),
    # 2015-16: Russell Westbrook MVP in Toronto
    "2015-16": AllStarGameSummaryDTO(
        season="2015-16",
        team_1_name="West All-Stars",
        team_1_score=196,
        team_2_name="East All-Stars",
        team_2_score=173,
        mvp_name="Russell Westbrook",
        mvp_player_id=201566,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "West": [
                AllStarPlayerDTO(player_id=201939, full_name="Stephen Curry", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=201566, full_name="Russell Westbrook", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=977, full_name="Kobe Bryant", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=202695, full_name="Kawhi Leonard", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=202691, full_name="Klay Thompson", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=203110, full_name="Draymond Green", team_name="Golden State Warriors"),
            ],
            "East": [
                AllStarPlayerDTO(player_id=200768, full_name="Kyle Lowry", team_name="Toronto Raptors"),
                AllStarPlayerDTO(player_id=2548, full_name="Dwyane Wade", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Cleveland Cavaliers"),
                AllStarPlayerDTO(player_id=202331, full_name="Paul George", team_name="Indiana Pacers"),
                AllStarPlayerDTO(player_id=2546, full_name="Carmelo Anthony", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=201942, full_name="DeMar DeRozan", team_name="Toronto Raptors"),
                AllStarPlayerDTO(player_id=203076, full_name="Anthony Davis", team_name="New Orleans Pelicans"),
            ],
        },
    ),
    # 2017-18: Captains Draft Debut: Team LeBron vs Team Stephen
    "2017-18": AllStarGameSummaryDTO(
        season="2017-18",
        team_1_name="Team LeBron",
        team_1_score=148,
        team_2_name="Team Stephen",
        team_2_score=145,
        mvp_name="LeBron James",
        mvp_player_id=2544,
        format_type=AllStarGameFormat.CAPTAINS_DRAFT,
        rosters={
            "Team LeBron": [
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Cleveland Cavaliers"),
                AllStarPlayerDTO(player_id=202681, full_name="Kyrie Irving", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=203076, full_name="Anthony Davis", team_name="New Orleans Pelicans"),
                AllStarPlayerDTO(player_id=201566, full_name="Russell Westbrook", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=202331, full_name="Paul George", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=203078, full_name="Bradley Beal", team_name="Washington Wizards"),
                AllStarPlayerDTO(player_id=202689, full_name="Kemba Walker", team_name="Charlotte Hornets"),
            ],
            "Team Stephen": [
                AllStarPlayerDTO(player_id=201939, full_name="Stephen Curry", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=201935, full_name="James Harden", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=201942, full_name="DeMar DeRozan", team_name="Toronto Raptors"),
                AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=203954, full_name="Joel Embiid", team_name="Philadelphia 76ers"),
                AllStarPlayerDTO(player_id=203081, full_name="Damian Lillard", team_name="Portland Trail Blazers"),
                AllStarPlayerDTO(player_id=202691, full_name="Klay Thompson", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=203110, full_name="Draymond Green", team_name="Golden State Warriors"),
            ],
        },
    ),
    # 2019-20: Elam Ending Debut & Kawhi Leonard Kobe Bryant MVP
    "2019-20": AllStarGameSummaryDTO(
        season="2019-20",
        team_1_name="Team LeBron",
        team_1_score=157,
        team_2_name="Team Giannis",
        team_2_score=155,
        mvp_name="Kawhi Leonard",
        mvp_player_id=202695,
        format_type=AllStarGameFormat.CAPTAINS_DRAFT,
        rosters={
            "Team LeBron": [
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=203076, full_name="Anthony Davis", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=202695, full_name="Kawhi Leonard", team_name="Los Angeles Clippers"),
                AllStarPlayerDTO(player_id=1629029, full_name="Luka Doncic", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=201935, full_name="James Harden", team_name="Houston Rockets"),
                AllStarPlayerDTO(player_id=101108, full_name="Chris Paul", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=203081, full_name="Damian Lillard", team_name="Portland Trail Blazers"),
                AllStarPlayerDTO(player_id=203999, full_name="Nikola Jokic", team_name="Denver Nuggets"),
            ],
            "Team Giannis": [
                AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=203954, full_name="Joel Embiid", team_name="Philadelphia 76ers"),
                AllStarPlayerDTO(player_id=1627783, full_name="Pascal Siakam", team_name="Toronto Raptors"),
                AllStarPlayerDTO(player_id=202689, full_name="Kemba Walker", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=1629027, full_name="Trae Young", team_name="Atlanta Hawks"),
                AllStarPlayerDTO(player_id=1628389, full_name="Bam Adebayo", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=202710, full_name="Jimmy Butler", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=1628378, full_name="Donovan Mitchell", team_name="Utah Jazz"),
                AllStarPlayerDTO(player_id=203497, full_name="Rudy Gobert", team_name="Utah Jazz"),
            ],
        },
    ),
    # 2020-21: Giannis 16-16 FG MVP in Atlanta
    "2020-21": AllStarGameSummaryDTO(
        season="2020-21",
        team_1_name="Team LeBron",
        team_1_score=170,
        team_2_name="Team Durant",
        team_2_score=150,
        mvp_name="Giannis Antetokounmpo",
        mvp_player_id=203507,
        format_type=AllStarGameFormat.CAPTAINS_DRAFT,
        rosters={
            "Team LeBron": [
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201939, full_name="Stephen Curry", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=1629029, full_name="Luka Doncic", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=203999, full_name="Nikola Jokic", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=203081, full_name="Damian Lillard", team_name="Portland Trail Blazers"),
                AllStarPlayerDTO(player_id=101108, full_name="Chris Paul", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=202331, full_name="Paul George", team_name="Los Angeles Clippers"),
            ],
            "Team Durant": [
                AllStarPlayerDTO(player_id=202681, full_name="Kyrie Irving", team_name="Brooklyn Nets"),
                AllStarPlayerDTO(player_id=203078, full_name="Bradley Beal", team_name="Washington Wizards"),
                AllStarPlayerDTO(player_id=202695, full_name="Kawhi Leonard", team_name="Los Angeles Clippers"),
                AllStarPlayerDTO(player_id=1628369, full_name="Jayson Tatum", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=1629627, full_name="Zion Williamson", team_name="New Orleans Pelicans"),
                AllStarPlayerDTO(player_id=201935, full_name="James Harden", team_name="Brooklyn Nets"),
                AllStarPlayerDTO(player_id=1628378, full_name="Donovan Mitchell", team_name="Utah Jazz"),
            ],
        },
    ),
    # 2023-24: Damian Lillard 39 pts MVP in Indianapolis
    "2023-24": AllStarGameSummaryDTO(
        season="2023-24",
        team_1_name="East All-Stars",
        team_1_score=211,
        team_2_name="West All-Stars",
        team_2_score=186,
        mvp_name="Damian Lillard",
        mvp_player_id=203081,
        format_type=AllStarGameFormat.EAST_VS_WEST,
        rosters={
            "East": [
                AllStarPlayerDTO(player_id=203081, full_name="Damian Lillard", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=1628369, full_name="Jayson Tatum", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=1628389, full_name="Bam Adebayo", team_name="Miami Heat"),
                AllStarPlayerDTO(player_id=1628378, full_name="Donovan Mitchell", team_name="Cleveland Cavaliers"),
                AllStarPlayerDTO(player_id=1628973, full_name="Jalen Brunson", team_name="New York Knicks"),
                AllStarPlayerDTO(player_id=1630163, full_name="LaMelo Ball", team_name="Charlotte Hornets"),
            ],
            "West": [
                AllStarPlayerDTO(player_id=1629029, full_name="Luka Doncic", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=203999, full_name="Nikola Jokic", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=1630162, full_name="Anthony Edwards", team_name="Minnesota Timberwolves"),
                AllStarPlayerDTO(player_id=203076, full_name="Anthony Davis", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=201939, full_name="Stephen Curry", team_name="Golden State Warriors"),
            ],
        },
    ),
    # 2024-25: Stephen Curry MVP in San Francisco Tournament
    "2024-25": AllStarGameSummaryDTO(
        season="2024-25",
        team_1_name="Team Shaq",
        team_1_score=41,
        team_2_name="Team Chuck",
        team_2_score=25,
        mvp_name="Stephen Curry",
        mvp_player_id=201939,
        format_type=AllStarGameFormat.TOURNAMENT_4_TEAMS,
        rosters={
            "Team Shaq": [
                AllStarPlayerDTO(player_id=201939, full_name="Stephen Curry", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=1628369, full_name="Jayson Tatum", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=2544, full_name="LeBron James", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=203076, full_name="Anthony Davis", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=203081, full_name="Damian Lillard", team_name="Milwaukee Bucks"),
            ],
            "Team Chuck": [
                AllStarPlayerDTO(player_id=203999, full_name="Nikola Jokic", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=1629029, full_name="Luka Doncic", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=1630162, full_name="Anthony Edwards", team_name="Minnesota Timberwolves"),
                AllStarPlayerDTO(player_id=1628973, full_name="Jalen Brunson", team_name="New York Knicks"),
            ],
        },
    ),
    # 2025-26: Anthony Edwards MVP in Los Angeles Tournament
    "2025-26": AllStarGameSummaryDTO(
        season="2025-26",
        team_1_name="Team USA",
        team_1_score=42,
        team_2_name="Team World",
        team_2_score=39,
        mvp_name="Anthony Edwards",
        mvp_player_id=1630162,
        format_type=AllStarGameFormat.TOURNAMENT_4_TEAMS,
        rosters={
            "Team USA": [
                AllStarPlayerDTO(player_id=1630162, full_name="Anthony Edwards", team_name="Minnesota Timberwolves"),
                AllStarPlayerDTO(player_id=1628369, full_name="Jayson Tatum", team_name="Boston Celtics"),
                AllStarPlayerDTO(player_id=201939, full_name="Stephen Curry", team_name="Golden State Warriors"),
                AllStarPlayerDTO(player_id=201142, full_name="Kevin Durant", team_name="Phoenix Suns"),
                AllStarPlayerDTO(player_id=203076, full_name="Anthony Davis", team_name="Los Angeles Lakers"),
                AllStarPlayerDTO(player_id=1630178, full_name="Tyrese Maxey", team_name="Philadelphia 76ers"),
            ],
            "Team World": [
                AllStarPlayerDTO(player_id=203999, full_name="Nikola Jokic", team_name="Denver Nuggets"),
                AllStarPlayerDTO(player_id=1629029, full_name="Luka Doncic", team_name="Dallas Mavericks"),
                AllStarPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", team_name="Oklahoma City Thunder"),
                AllStarPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="Milwaukee Bucks"),
                AllStarPlayerDTO(player_id=1641705, full_name="Victor Wembanyama", team_name="San Antonio Spurs"),
                AllStarPlayerDTO(player_id=1630532, full_name="Franz Wagner", team_name="Orlando Magic"),
            ],
        },
    ),
}


def build_default_all_nba(season: str) -> list[AllNBATeamDTO]:
    """Fallback generator for historical seasons returning official All-NBA rosters."""
    return get_historical_all_nba_roster(season)


def build_default_all_star(season: str) -> AllStarGameSummaryDTO:
    """Historical generator for any All-Star game using authentic record without mock players."""
    return get_all_star_summary(season)
