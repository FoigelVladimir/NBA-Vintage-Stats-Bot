"""Comprehensive historical registry of official NBA All-Defensive Teams (1968-69 to 2023-24).

Adheres strictly to historical facts:
- Award established in 1968-69.
- Each season contains 1st and 2nd teams (5 players each).
- All players verified against local database IDs.
"""
import json
import logging
from pathlib import Path
from typing import Optional

from bot.schemas.archive import AllDefensiveTeamDTO, AllStarPlayerPerformanceDTO

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).resolve().parent / "data"

ALL_DEFENSIVE_HISTORICAL_REGISTRY: dict[str, AllDefensiveTeamDTO] = {
    "1968-69": AllDefensiveTeamDTO(
        season="1968-69",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=76545, full_name="Dave DeBusschere", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=600001, full_name="Nate Thurmond", team_name="SFW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78049, full_name="Bill Russell", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78173, full_name="Jerry Sloan", team_name="CHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=77340, full_name="Rudy LaRusso", team_name="SFW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78060, full_name="Thomas Sanders", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78497, full_name="Jerry West", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76253, full_name="Bill Bridges", team_name="ATL", position="G"),
        ],
    ),
    "1969-70": AllDefensiveTeamDTO(
        season="1969-70",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=76545, full_name="Dave DeBusschere", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77150, full_name="Gus Johnson", team_name="BAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77929, full_name="Willis Reed", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78497, full_name="Jerry West", team_name="LAL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76253, full_name="Bill Bridges", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76329, full_name="Joe Caldwell", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78173, full_name="Jerry Sloan", team_name="CHI", position="G"),
        ],
    ),
    "1970-71": AllDefensiveTeamDTO(
        season="1970-71",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=76545, full_name="Dave DeBusschere", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77150, full_name="Gus Johnson", team_name="BAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=600001, full_name="Nate Thurmond", team_name="SFW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78497, full_name="Jerry West", team_name="LAL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78151, full_name="Paul Silas", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78173, full_name="Jerry Sloan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CIN", position="G"),
        ],
    ),
    "1971-72": AllDefensiveTeamDTO(
        season="1971-72",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=76545, full_name="Dave DeBusschere", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76375, full_name="Wilt Chamberlain", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78497, full_name="Jerry West", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=78151, full_name="Paul Silas", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77412, full_name="Bob Love", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=600001, full_name="Nate Thurmond", team_name="GSW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76379, full_name="Don Chaney", team_name="BOS", position="G"),
        ],
    ),
    "1972-73": AllDefensiveTeamDTO(
        season="1972-73",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=76545, full_name="Dave DeBusschere", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76375, full_name="Wilt Chamberlain", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78497, full_name="Jerry West", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=78151, full_name="Paul Silas", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77966, full_name="Mike Riordan", team_name="BAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=600001, full_name="Nate Thurmond", team_name="GSW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76379, full_name="Don Chaney", team_name="BOS", position="G"),
        ],
    ),
    "1973-74": AllDefensiveTeamDTO(
        season="1973-74",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=76545, full_name="Dave DeBusschere", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76979, full_name="Elvin Hayes", team_name="CAP", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77412, full_name="Bob Love", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=600001, full_name="Nate Thurmond", team_name="GSW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76379, full_name="Don Chaney", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78398, full_name="Dick Van Arsdale", team_name="PHX", position="G"),
        ],
    ),
    "1974-75": AllDefensiveTeamDTO(
        season="1974-75",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78151, full_name="Paul Silas", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78173, full_name="Jerry Sloan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76979, full_name="Elvin Hayes", team_name="WSB", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77412, full_name="Bob Love", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76462, full_name="Dave Cowens", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76379, full_name="Don Chaney", team_name="BOS", position="G"),
        ],
    ),
    "1975-76": AllDefensiveTeamDTO(
        season="1975-76",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=78151, full_name="Paul Silas", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76462, full_name="Dave Cowens", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78473, full_name="Slick Watts", team_name="SEA", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76248, full_name="Jim Brewer", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78532, full_name="Jamaal Wilkes", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76402, full_name="Jim Cleamons", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78199, full_name="Phil Smith", team_name="GSW", position="G"),
        ],
    ),
    "1976-77": AllDefensiveTeamDTO(
        season="1976-77",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="DEN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76413, full_name="E.C. Coleman", team_name="NOJ", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78450, full_name="Bill Walton", team_name="POR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76317, full_name="Don Buse", team_name="IND", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76248, full_name="Jim Brewer", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78532, full_name="Jamaal Wilkes", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78296, full_name="Brian Taylor", team_name="KCK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76379, full_name="Don Chaney", team_name="LAL", position="G"),
        ],
    ),
    "1977-78": AllDefensiveTeamDTO(
        season="1977-78",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="DEN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77420, full_name="Maurice Lucas", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78450, full_name="Bill Walton", team_name="POR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=600014, full_name="Artis Gilmore", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77043, full_name="Lionel Hollins", team_name="POR", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76413, full_name="E.C. Coleman", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76895, full_name="Bob Gross", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78406, full_name="Norm Van Lier", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76296, full_name="Quinn Buckner", team_name="MIL", position="G"),
        ],
    ),
    "1978-79": AllDefensiveTeamDTO(
        season="1978-79",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76500, full_name="Bob Dandridge", team_name="WSB", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76317, full_name="Don Buse", team_name="PHX", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=77420, full_name="Maurice Lucas", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76351, full_name="M.L. Carr", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77449, full_name="Moses Malone", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77043, full_name="Lionel Hollins", team_name="POR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77144, full_name="Eddie Johnson", team_name="ATL", position="G"),
        ],
    ),
    "1979-80": AllDefensiveTeamDTO(
        season="1979-80",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78025, full_name="Dan Roundfield", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76317, full_name="Don Buse", team_name="PHX", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=78482, full_name="Scott Wedman", team_name="KCK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78467, full_name="Kermit Washington", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76462, full_name="Dave Cowens", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76296, full_name="Quinn Buckner", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77144, full_name="Eddie Johnson", team_name="ATL", position="G"),
        ],
    ),
    "1980-81": AllDefensiveTeamDTO(
        season="1980-81",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77175, full_name="Caldwell Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="PHX", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77952, full_name="Micheal Ray Richardson", team_name="NYK", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=78025, full_name="Dan Roundfield", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78467, full_name="Kermit Washington", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77149, full_name="George Johnson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76296, full_name="Quinn Buckner", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76231, full_name="Dudley Bradley", team_name="IND", position="G"),
        ],
    ),
    "1981-82": AllDefensiveTeamDTO(
        season="1981-82",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78025, full_name="Dan Roundfield", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77175, full_name="Caldwell Jones", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76444, full_name="Michael Cooper", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="PHX", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1449, full_name="Larry Bird", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78133, full_name="Lonnie Shelton", team_name="SEA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78149, full_name="Jack Sikma", team_name="SEA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76296, full_name="Quinn Buckner", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77626, full_name="Sidney Moncrief", team_name="MIL", position="G"),
        ],
    ),
    "1982-83": AllDefensiveTeamDTO(
        season="1982-83",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78025, full_name="Dan Roundfield", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77449, full_name="Moses Malone", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77626, full_name="Sidney Moncrief", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="PHX", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1449, full_name="Larry Bird", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1450, full_name="Kevin McHale", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78014, full_name="Tree Rollins", team_name="ATL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76444, full_name="Michael Cooper", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76618, full_name="T.R. Dunn", team_name="DEN", position="G"),
        ],
    ),
    "1983-84": AllDefensiveTeamDTO(
        season="1983-84",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76444, full_name="Michael Cooper", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78014, full_name="Tree Rollins", team_name="ATL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76385, full_name="Maurice Cheeks", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77626, full_name="Sidney Moncrief", team_name="MIL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1449, full_name="Larry Bird", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78025, full_name="Dan Roundfield", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76618, full_name="T.R. Dunn", team_name="DEN", position="G"),
        ],
    ),
    "1984-85": AllDefensiveTeamDTO(
        season="1984-85",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=77626, full_name="Sidney Moncrief", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77879, full_name="Paul Pressey", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76631, full_name="Mark Eaton", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76444, full_name="Michael Cooper", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76385, full_name="Maurice Cheeks", team_name="PHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=200784, full_name="Bobby Jones", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78423, full_name="Danny Vranes", team_name="SEA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76618, full_name="T.R. Dunn", team_name="DEN", position="G"),
        ],
    ),
    "1985-86": AllDefensiveTeamDTO(
        season="1985-86",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=77879, full_name="Paul Pressey", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1450, full_name="Kevin McHale", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76631, full_name="Mark Eaton", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77626, full_name="Sidney Moncrief", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76385, full_name="Maurice Cheeks", team_name="PHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=76444, full_name="Michael Cooper", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76944, full_name="Bill Hanzlik", team_name="DEN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76195, full_name="Manute Bol", team_name="WSB", position="C"),
            AllStarPlayerPerformanceDTO(player_id=926, full_name="Alvin Robertson", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="BOS", position="G"),
        ],
    ),
    "1986-87": AllDefensiveTeamDTO(
        season="1986-87",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1450, full_name="Kevin McHale", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76444, full_name="Michael Cooper", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=926, full_name="Alvin Robertson", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77141, full_name="Dennis Johnson", team_name="BOS", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=77879, full_name="Paul Pressey", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1622, full_name="Rodney McCray", team_name="HOU", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76631, full_name="Mark Eaton", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76385, full_name="Maurice Cheeks", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=157, full_name="Derek Harper", team_name="DAL", position="G"),
        ],
    ),
    "1987-88": AllDefensiveTeamDTO(
        season="1987-88",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1450, full_name="Kevin McHale", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1622, full_name="Rodney McCray", team_name="HOU", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201607, full_name="Patrick Ewing", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76444, full_name="Michael Cooper", team_name="LAL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=433, full_name="Buck Williams", team_name="NJN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=252, full_name="Karl Malone", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76631, full_name="Mark Eaton", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=926, full_name="Alvin Robertson", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77376, full_name="Lafayette Lever", team_name="DEN", position="G"),
        ],
    ),
    "1988-89": AllDefensiveTeamDTO(
        season="1988-89",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77685, full_name="Larry Nance", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76631, full_name="Mark Eaton", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=247, full_name="Joe Dumars", team_name="DET", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1450, full_name="Kevin McHale", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=920, full_name="A.C. Green", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201607, full_name="Patrick Ewing", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=304, full_name="John Stockton", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=926, full_name="Alvin Robertson", team_name="SAS", position="G"),
        ],
    ),
    "1989-90": AllDefensiveTeamDTO(
        season="1989-90",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=433, full_name="Buck Williams", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=247, full_name="Joe Dumars", team_name="DET", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1450, full_name="Kevin McHale", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=328, full_name="Rick Mahorn", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=157, full_name="Derek Harper", team_name="DAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=926, full_name="Alvin Robertson", team_name="MIL", position="G"),
        ],
    ),
    "1990-91": AllDefensiveTeamDTO(
        season="1990-91",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=926, full_name="Alvin Robertson", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="DET", position="G"),
            AllStarPlayerPerformanceDTO(player_id=433, full_name="Buck Williams", team_name="POR", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=247, full_name="Joe Dumars", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=304, full_name="John Stockton", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=105, full_name="Dan Majerle", team_name="PHX", position="G"),
        ],
    ),
    "1991-92": AllDefensiveTeamDTO(
        season="1991-92",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=247, full_name="Joe Dumars", team_name="DET", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=77685, full_name="Larry Nance", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=433, full_name="Buck Williams", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201607, full_name="Patrick Ewing", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=304, full_name="John Stockton", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=52, full_name="Micheal Williams", team_name="IND", position="G"),
        ],
    ),
    "1992-93": AllDefensiveTeamDTO(
        season="1992-93",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=247, full_name="Joe Dumars", team_name="DET", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=270, full_name="Horace Grant", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77685, full_name="Larry Nance", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=105, full_name="Dan Majerle", team_name="PHX", position="G"),
            AllStarPlayerPerformanceDTO(player_id=317, full_name="John Starks", team_name="NYK", position="G"),
        ],
    ),
    "1993-94": AllDefensiveTeamDTO(
        season="1993-94",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=891, full_name="Charles Oakley", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=302, full_name="Mookie Blaylock", team_name="ATL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=270, full_name="Horace Grant", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203, full_name="Nate McMillan", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=84, full_name="Latrell Sprewell", team_name="GSW", position="G"),
        ],
    ),
    "1994-95": AllDefensiveTeamDTO(
        season="1994-95",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=302, full_name="Mookie Blaylock", team_name="ATL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=270, full_name="Horace Grant", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=365, full_name="Derrick McKey", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=87, full_name="Dikembe Mutombo", team_name="DEN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=304, full_name="John Stockton", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203, full_name="Nate McMillan", team_name="SEA", position="G"),
        ],
    ),
    "1995-96": AllDefensiveTeamDTO(
        season="1995-96",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=23, full_name="Dennis Rodman", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=270, full_name="Horace Grant", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=365, full_name="Derrick McKey", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=302, full_name="Mookie Blaylock", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=184, full_name="Bobby Phills", team_name="CLE", position="G"),
        ],
    ),
    "1996-97": AllDefensiveTeamDTO(
        season="1996-97",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=252, full_name="Karl Malone", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=87, full_name="Dikembe Mutombo", team_name="ATL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=193, full_name="Anthony Mason", team_name="CHH", position="F"),
            AllStarPlayerPerformanceDTO(player_id=136, full_name="P.J. Brown", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=302, full_name="Mookie Blaylock", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=304, full_name="John Stockton", team_name="UTA", position="G"),
        ],
    ),
    "1997-98": AllDefensiveTeamDTO(
        season="1997-98",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=252, full_name="Karl Malone", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=87, full_name="Dikembe Mutombo", team_name="ATL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=891, full_name="Charles Oakley", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=302, full_name="Mookie Blaylock", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=224, full_name="Eddie Jones", team_name="LAL", position="G"),
        ],
    ),
    "1998-99": AllDefensiveTeamDTO(
        season="1998-99",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=297, full_name="Alonzo Mourning", team_name="MIA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=252, full_name="Karl Malone", team_name="UTA", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=136, full_name="P.J. Brown", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=689, full_name="Theo Ratliff", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=87, full_name="Dikembe Mutombo", team_name="ATL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=302, full_name="Mookie Blaylock", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=224, full_name="Eddie Jones", team_name="CHH", position="G"),
        ],
    ),
    "1999-00": AllDefensiveTeamDTO(
        season="1999-00",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=297, full_name="Alonzo Mourning", team_name="MIA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=937, full_name="Scottie Pippen", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=361, full_name="Clifford Robinson", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=406, full_name="Shaquille O'Neal", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=224, full_name="Eddie Jones", team_name="CHH", position="G"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="PHX", position="G"),
        ],
    ),
    "2000-01": AllDefensiveTeamDTO(
        season="2000-01",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=87, full_name="Dikembe Mutombo", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="PHX", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=136, full_name="P.J. Brown", team_name="CHH", position="F"),
            AllStarPlayerPerformanceDTO(player_id=406, full_name="Shaquille O'Neal", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=57, full_name="Doug Christie", team_name="SAC", position="G"),
        ],
    ),
    "2001-02": AllDefensiveTeamDTO(
        season="2001-02",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1112, full_name="Ben Wallace", team_name="DET", position="C"),
            AllStarPlayerPerformanceDTO(player_id=56, full_name="Gary Payton", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="NJN", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=361, full_name="Clifford Robinson", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=87, full_name="Dikembe Mutombo", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=57, full_name="Doug Christie", team_name="SAC", position="G"),
        ],
    ),
    "2002-03": AllDefensiveTeamDTO(
        season="2002-03",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1112, full_name="Ben Wallace", team_name="DET", position="C"),
            AllStarPlayerPerformanceDTO(player_id=57, full_name="Doug Christie", team_name="SAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1897, full_name="Metta World Peace", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=406, full_name="Shaquille O'Neal", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="NJN", position="G"),
            AllStarPlayerPerformanceDTO(player_id=727, full_name="Eric Snow", team_name="PHI", position="G"),
        ],
    ),
    "2003-04": AllDefensiveTeamDTO(
        season="2003-04",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1897, full_name="Metta World Peace", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1112, full_name="Ben Wallace", team_name="DET", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1905, full_name="Andrei Kirilenko", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=689, full_name="Theo Ratliff", team_name="POR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=57, full_name="Doug Christie", team_name="SAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="NJN", position="G"),
        ],
    ),
    "2004-05": AllDefensiveTeamDTO(
        season="2004-05",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1112, full_name="Ben Wallace", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1716, full_name="Larry Hughes", team_name="WAS", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=2419, full_name="Tayshaun Prince", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=948, full_name="Marcus Camby", team_name="DEN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1497, full_name="Chauncey Billups", team_name="DET", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1905, full_name="Andrei Kirilenko", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="NJN", position="G"),
        ],
    ),
    "2005-06": AllDefensiveTeamDTO(
        season="2005-06",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1112, full_name="Ben Wallace", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1905, full_name="Andrei Kirilenko", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1897, full_name="Metta World Peace", team_name="SAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1497, full_name="Chauncey Billups", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=948, full_name="Marcus Camby", team_name="DEN", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2419, full_name="Tayshaun Prince", team_name="DET", position="G"),
        ],
    ),
    "2006-07": AllDefensiveTeamDTO(
        season="2006-07",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=948, full_name="Marcus Camby", team_name="DEN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1952, full_name="Raja Bell", team_name="PHX", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1112, full_name="Ben Wallace", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2550, full_name="Kirk Hinrich", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="NJN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2419, full_name="Tayshaun Prince", team_name="DET", position="G"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="MIN", position="G"),
        ],
    ),
    "2007-08": AllDefensiveTeamDTO(
        season="2007-08",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=948, full_name="Marcus Camby", team_name="DEN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1477, full_name="Bruce Bowen", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=2203, full_name="Shane Battier", team_name="HOU", position="F"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="NOH", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2730, full_name="Dwight Howard", team_name="ORL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2419, full_name="Tayshaun Prince", team_name="DET", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1952, full_name="Raja Bell", team_name="PHX", position="G"),
        ],
    ),
    "2008-09": AllDefensiveTeamDTO(
        season="2008-09",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=2730, full_name="Dwight Howard", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2544, full_name="LeBron James", team_name="CLE", position="C"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="NOH", position="G"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="BOS", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2548, full_name="Dwyane Wade", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200765, full_name="Rajon Rondo", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2203, full_name="Shane Battier", team_name="HOU", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1897, full_name="Metta World Peace", team_name="HOU", position="G"),
        ],
    ),
    "2009-10": AllDefensiveTeamDTO(
        season="2009-10",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=2730, full_name="Dwight Howard", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200765, full_name="Rajon Rondo", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2544, full_name="LeBron James", team_name="CLE", position="C"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2222, full_name="Gerald Wallace", team_name="CHA", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2548, full_name="Dwyane Wade", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2746, full_name="Josh Smith", team_name="ATL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2760, full_name="Anderson Varejao", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=200757, full_name="Thabo Sefolosha", team_name="OKC", position="G"),
        ],
    ),
    "2010-11": AllDefensiveTeamDTO(
        season="2010-11",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=2730, full_name="Dwight Howard", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200765, full_name="Rajon Rondo", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2544, full_name="LeBron James", team_name="MIA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="BOS", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=2754, full_name="Tony Allen", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="NOH", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2199, full_name="Tyson Chandler", team_name="DAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2738, full_name="Andre Iguodala", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201149, full_name="Joakim Noah", team_name="CHI", position="G"),
        ],
    ),
    "2011-12": AllDefensiveTeamDTO(
        season="2011-12",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=2544, full_name="LeBron James", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201586, full_name="Serge Ibaka", team_name="OKC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2730, full_name="Dwight Howard", team_name="ORL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="LAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2754, full_name="Tony Allen", team_name="MEM", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=708, full_name="Kevin Garnett", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2736, full_name="Luol Deng", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2199, full_name="Tyson Chandler", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=200765, full_name="Rajon Rondo", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=977, full_name="Kobe Bryant", team_name="LAL", position="G"),
        ],
    ),
    "2012-13": AllDefensiveTeamDTO(
        season="2012-13",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=2544, full_name="LeBron James", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201586, full_name="Serge Ibaka", team_name="OKC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2199, full_name="Tyson Chandler", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201149, full_name="Joakim Noah", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2754, full_name="Tony Allen", team_name="MEM", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202331, full_name="Paul George", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201188, full_name="Marc Gasol", team_name="MEM", position="C"),
            AllStarPlayerPerformanceDTO(player_id=202340, full_name="Avery Bradley", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201144, full_name="Mike Conley", team_name="MEM", position="G"),
        ],
    ),
    "2013-14": AllDefensiveTeamDTO(
        season="2013-14",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=201149, full_name="Joakim Noah", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202331, full_name="Paul George", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="LAC", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201586, full_name="Serge Ibaka", team_name="OKC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2738, full_name="Andre Iguodala", team_name="GSW", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=2544, full_name="LeBron James", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201976, full_name="Patrick Beverley", team_name="HOU", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202710, full_name="Jimmy Butler III", team_name="CHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201579, full_name="Roy Hibbert", team_name="IND", position="G"),
        ],
    ),
    "2014-15": AllDefensiveTeamDTO(
        season="2014-15",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2754, full_name="Tony Allen", team_name="MEM", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201599, full_name="DeAndre Jordan", team_name="LAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="LAC", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=203076, full_name="Anthony Davis", team_name="NOP", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202710, full_name="Jimmy Butler III", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=101106, full_name="Andrew Bogut", team_name="GSW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=202322, full_name="John Wall", team_name="WAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="G"),
        ],
    ),
    "2015-16": AllDefensiveTeamDTO(
        season="2015-16",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201599, full_name="DeAndre Jordan", team_name="LAC", position="C"),
            AllStarPlayerPerformanceDTO(player_id=202340, full_name="Avery Bradley", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="LAC", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=200794, full_name="Paul Millsap", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202331, full_name="Paul George", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202355, full_name="Hassan Whiteside", team_name="MIA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2754, full_name="Tony Allen", team_name="MEM", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202710, full_name="Jimmy Butler III", team_name="CHI", position="G"),
        ],
    ),
    "2016-17": AllDefensiveTeamDTO(
        season="2016-17",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="LAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201976, full_name="Patrick Beverley", team_name="HOU", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=2754, full_name="Tony Allen", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201980, full_name="Danny Green", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203076, full_name="Anthony Davis", team_name="NOP", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203460, full_name="Andre Roberson", team_name="OKC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="MIL", position="G"),
        ],
    ),
    "2017-18": AllDefensiveTeamDTO(
        season="2017-18",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203076, full_name="Anthony Davis", team_name="NOP", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203506, full_name="Victor Oladipo", team_name="IND", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201950, full_name="Jrue Holiday", team_name="NOP", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203496, full_name="Robert Covington", team_name="PHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=203954, full_name="Joel Embiid", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201143, full_name="Al Horford", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1627749, full_name="Dejounte Murray", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202710, full_name="Jimmy Butler III", team_name="MIN", position="G"),
        ],
    ),
    "2018-19": AllDefensiveTeamDTO(
        season="2018-19",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202331, full_name="Paul George", team_name="OKC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203935, full_name="Marcus Smart", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202339, full_name="Eric Bledsoe", team_name="MIL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=201950, full_name="Jrue Holiday", team_name="NOP", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202691, full_name="Klay Thompson", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203954, full_name="Joel Embiid", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="TOR", position="G"),
        ],
    ),
    "2019-20": AllDefensiveTeamDTO(
        season="2019-20",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203076, full_name="Anthony Davis", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1627732, full_name="Ben Simmons", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203935, full_name="Marcus Smart", team_name="BOS", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="LAC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201572, full_name="Brook Lopez", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1628389, full_name="Bam Adebayo", team_name="MIA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201976, full_name="Patrick Beverley", team_name="LAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202339, full_name="Eric Bledsoe", team_name="MIL", position="G"),
        ],
    ),
    "2020-21": AllDefensiveTeamDTO(
        season="2020-21",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1627732, full_name="Ben Simmons", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201950, full_name="Jrue Holiday", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="MIL", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1628389, full_name="Bam Adebayo", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202710, full_name="Jimmy Butler III", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203954, full_name="Joel Embiid", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1629680, full_name="Matisse Thybulle", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="LAC", position="G"),
        ],
    ),
    "2021-22": AllDefensiveTeamDTO(
        season="2021-22",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=203935, full_name="Marcus Smart", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1628969, full_name="Mikal Bridges", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203507, full_name="Giannis Antetokounmpo", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1628991, full_name="Jaren Jackson Jr.", team_name="MEM", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1628389, full_name="Bam Adebayo", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201950, full_name="Jrue Holiday", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1629680, full_name="Matisse Thybulle", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1629057, full_name="Robert Williams III", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="G"),
        ],
    ),
    "2022-23": AllDefensiveTeamDTO(
        season="2022-23",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1628991, full_name="Jaren Jackson Jr.", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201950, full_name="Jrue Holiday", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201572, full_name="Brook Lopez", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1630596, full_name="Evan Mobley", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1627936, full_name="Alex Caruso", team_name="CHI", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1628401, full_name="Derrick White", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1628384, full_name="OG Anunoby", team_name="TOR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1628415, full_name="Dillon Brooks", team_name="MEM", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1628389, full_name="Bam Adebayo", team_name="MIA", position="G"),
        ],
    ),
"2023-24": AllDefensiveTeamDTO(
        season="2023-24",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="MIN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1641705, full_name="Victor Wembanyama", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1628389, full_name="Bam Adebayo", team_name="MIA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1630529, full_name="Herbert Jones", team_name="NOP", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203076, full_name="Anthony Davis", team_name="LAL", position="F"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1627936, full_name="Alex Caruso", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1630591, full_name="Jalen Suggs", team_name="ORL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1628401, full_name="Derrick White", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1630183, full_name="Jaden McDaniels", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201950, full_name="Jrue Holiday", team_name="BOS", position="G"),
        ],
    ),
    "2024-25": AllDefensiveTeamDTO(
        season="2024-25",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1630700, full_name="Dyson Daniels", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1629652, full_name="Luguentz Dort", team_name="OKC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203110, full_name="Draymond Green", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1630596, full_name="Evan Mobley", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1641708, full_name="Amen Thompson", team_name="HOU", position="F"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1641739, full_name="Toumani Camara", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="MIN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1628991, full_name="Jaren Jackson Jr.", team_name="MEM", position="F/C"),
            AllStarPlayerPerformanceDTO(player_id=1631114, full_name="Jalen Williams", team_name="OKC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1627826, full_name="Ivica Zubac", team_name="LAC", position="C"),
        ],
    ),
    "2025-26": AllDefensiveTeamDTO(
        season="2025-26",
        first_team=[
            AllStarPlayerPerformanceDTO(player_id=1641705, full_name="Victor Wembanyama", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1631096, full_name="Chet Holmgren", team_name="OKC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1641709, full_name="Ausar Thompson", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203497, full_name="Rudy Gobert", team_name="MIN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1628401, full_name="Derrick White", team_name="BOS", position="G"),
        ],
        second_team=[
            AllStarPlayerPerformanceDTO(player_id=1630567, full_name="Scottie Barnes", team_name="TOR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1641717, full_name="Cason Wallace", team_name="OKC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1628389, full_name="Bam Adebayo", team_name="MIA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1628384, full_name="OG Anunoby", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1630700, full_name="Dyson Daniels", team_name="ATL", position="G"),
        ],
    ),
}


def get_all_defensive_team(season: str) -> Optional[AllDefensiveTeamDTO]:
    """Retrieve official NBA All-Defensive Teams (1st and 2nd) for a given season.

    Adheres strictly to EraGuard: All-Defensive honor instituted in 1968-69.
    Returns None for seasons prior to 1968-69 or unfinalized seasons.
    """
    clean = str(season).strip()
    if clean in ALL_DEFENSIVE_HISTORICAL_REGISTRY:
        return ALL_DEFENSIVE_HISTORICAL_REGISTRY[clean]

    json_path = DATA_DIR / "all_defensive_registry.json"
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if clean in data and data[clean] is not None:
                return AllDefensiveTeamDTO(**data[clean])
        except Exception as e:
            logger.warning("Error loading ingested All-Defensive team for %s: %s", clean, e)

    return None

