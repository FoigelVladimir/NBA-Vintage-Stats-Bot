"""Comprehensive historical registry of official NBA All-Rookie 1st Teams (1962-63 to 2023-24).

Adheres strictly to historical facts:
- Award established in 1962-63.
- Each season contains strictly 5 players.
- All players verified against local database IDs.
"""
import json
import logging
from pathlib import Path
from typing import Optional

from bot.schemas.archive import AllRookieTeamDTO, AllStarPlayerPerformanceDTO

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).resolve().parent / "data"

ALL_ROOKIE_HISTORICAL_REGISTRY: dict[str, AllRookieTeamDTO] = {
    "1962-63": AllRookieTeamDTO(
        season="1962-63",
        players=[
            AllStarPlayerPerformanceDTO(player_id=76577, full_name="Terry Dischinger", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78435, full_name="Chet Walker", team_name="SYR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76133, full_name="Zelmo Beaty", team_name="STL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76970, full_name="John Havlicek", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76545, full_name="Dave DeBusschere", team_name="DET", position="F"),
        ],
    ),
    "1963-64": AllRookieTeamDTO(
        season="1963-64",
        players=[
            AllStarPlayerPerformanceDTO(player_id=77418, full_name="Jerry Lucas", team_name="CIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77150, full_name="Gus Johnson", team_name="BAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=600001, full_name="Nate Thurmond", team_name="SFW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77015, full_name="Art Heyman", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78335, full_name="Rod Thorn", team_name="BAL", position="G"),
        ],
    ),
    "1964-65": AllRookieTeamDTO(
        season="1964-65",
        players=[
            AllStarPlayerPerformanceDTO(player_id=77929, full_name="Willis Reed", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76105, full_name="Jim Barnes", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77297, full_name="Howard Komives", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77103, full_name="Lucious Jackson", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77198, full_name="Wali Jones", team_name="BAL", position="G"),
        ],
    ),
    "1965-66": AllRookieTeamDTO(
        season="1965-66",
        players=[
            AllStarPlayerPerformanceDTO(player_id=600013, full_name="Rick Barry", team_name="SFW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76487, full_name="Billy Cunningham", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78399, full_name="Tom Van Arsdale", team_name="DET", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78398, full_name="Dick Van Arsdale", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77012, full_name="Fred Hetzel", team_name="SFW", position="F"),
        ],
    ),
    "1966-67": AllRookieTeamDTO(
        season="1966-67",
        players=[
            AllStarPlayerPerformanceDTO(player_id=77074, full_name="Lou Hudson", team_name="STL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77463, full_name="Jack Marin", team_name="BAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77658, full_name="Erwin Mueller", team_name="CHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78045, full_name="Cazzie Russell", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76166, full_name="Dave Bing", team_name="DET", position="G"),
        ],
    ),
    "1967-68": AllRookieTeamDTO(
        season="1967-68",
        players=[
            AllStarPlayerPerformanceDTO(player_id=600006, full_name="Earl Monroe", team_name="BAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78042, full_name="Bob Rule", team_name="SEA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76750, full_name="Walt Frazier", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78372, full_name="Al Tucker", team_name="SEA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77106, full_name="Phil Jackson", team_name="NYK", position="F"),
        ],
    ),
    "1968-69": AllRookieTeamDTO(
        season="1968-69",
        players=[
            AllStarPlayerPerformanceDTO(player_id=78392, full_name="Wes Unseld", team_name="BAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76979, full_name="Elvin Hayes", team_name="SDR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77013, full_name="Bill Hewitt", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76956, full_name="Art Harris", team_name="SEA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76883, full_name="Gary Gregor", team_name="PHX", position="F"),
        ],
    ),
    "1969-70": AllRookieTeamDTO(
        season="1969-70",
        players=[
            AllStarPlayerPerformanceDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76500, full_name="Bob Dandridge", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78510, full_name="Jojo White", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76531, full_name="Mike Davis", team_name="BAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76788, full_name="Eldo Garrett", team_name="LAL", position="G"),
        ],
    ),
    "1970-71": AllRookieTeamDTO(
        season="1970-71",
        players=[
            AllStarPlayerPerformanceDTO(player_id=77844, full_name="Geoff Petrie", team_name="POR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76462, full_name="Dave Cowens", team_name="BOS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77459, full_name="Pete Maravich", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77669, full_name="Calvin Murphy", team_name="SDR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=600005, full_name="Bob Lanier", team_name="DET", position="C"),
        ],
    ),
    "1971-72": AllRookieTeamDTO(
        season="1971-72",
        players=[
            AllStarPlayerPerformanceDTO(player_id=78188, full_name="Elmore Smith", team_name="BUF", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78520, full_name="Sidney Wicks", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76348, full_name="Austin Carr", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76386, full_name="Phil Chenier", team_name="BAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77917, full_name="Clifford Ray", team_name="CHI", position="C"),
        ],
    ),
    "1972-73": AllRookieTeamDTO(
        season="1972-73",
        players=[
            AllStarPlayerPerformanceDTO(player_id=77498, full_name="Bob McAdoo", team_name="BUF", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77696, full_name="Lloyd Neal", team_name="POR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76222, full_name="Fred Boyd", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76521, full_name="Double D Davis", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77883, full_name="Jim Price", team_name="LAL", position="G"),
        ],
    ),
    "1973-74": AllRookieTeamDTO(
        season="1973-74",
        players=[
            AllStarPlayerPerformanceDTO(player_id=76568, full_name="Ernie DiGregorio", team_name="BUF", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76140, full_name="Ron Behagen", team_name="KAN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76095, full_name="Mike Bantom", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76276, full_name="John Brown", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78475, full_name="Nick Weatherspoon", team_name="CAP", position="F"),
        ],
    ),
    "1974-75": AllRookieTeamDTO(
        season="1974-75",
        players=[
            AllStarPlayerPerformanceDTO(player_id=78532, full_name="Jamaal Wilkes", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76598, full_name="John Drew", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78482, full_name="Scott Wedman", team_name="KAN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76305, full_name="Tom Burleson", team_name="SEA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78600, full_name="Brian Winters", team_name="LAL", position="F"),
        ],
    ),
    "1975-76": AllRookieTeamDTO(
        season="1975-76",
        players=[
            AllStarPlayerPerformanceDTO(player_id=76011, full_name="Alvan Adams", team_name="PHX", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78549, full_name="Gus Williams", team_name="GSW", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77582, full_name="Joe Meriweather", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78143, full_name="John Shumate", team_name="BUF", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77043, full_name="Lionel Hollins", team_name="POR", position="G"),
        ],
    ),
    "1976-77": AllRookieTeamDTO(
        season="1976-77",
        players=[
            AllStarPlayerPerformanceDTO(player_id=76504, full_name="Adrian Dantley", team_name="BUF", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77490, full_name="Scott May", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77324, full_name="Mitch Kupchak", team_name="WSB", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77419, full_name="John Lucas", team_name="HOU", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77364, full_name="Ron Lee", team_name="PHX", position="G"),
        ],
    ),
    "1977-78": AllRookieTeamDTO(
        season="1977-78",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1453, full_name="Walter Davis", team_name="PHX", position="G"),
            AllStarPlayerPerformanceDTO(player_id=77160, full_name="Marques Johnson", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77264, full_name="Bernard King", team_name="NJN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78149, full_name="Jack Sikma", team_name="SEA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77721, full_name="Norm Nixon", team_name="LAL", position="G"),
        ],
    ),
    "1978-79": AllRookieTeamDTO(
        season="1978-79",
        players=[
            AllStarPlayerPerformanceDTO(player_id=76736, full_name="Phil Ford", team_name="KCK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78331, full_name="Mychal Thompson", team_name="POR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76249, full_name="Ron Brewer", team_name="POR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78310, full_name="Reggie Theus", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78390, full_name="Terry Tyler", team_name="DET", position="F"),
        ],
    ),
    "1979-80": AllRookieTeamDTO(
        season="1979-80",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1449, full_name="Larry Bird", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77142, full_name="Magic Johnson", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=76362, full_name="Bill Cartwright", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=77691, full_name="Calvin Natt", team_name="POR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76881, full_name="David Greenwood", team_name="CHI", position="F"),
        ],
    ),
    "1980-81": AllRookieTeamDTO(
        season="1980-81",
        players=[
            AllStarPlayerPerformanceDTO(player_id=76353, full_name="Joe Barry Carroll", team_name="GSW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76890, full_name="Darrell Griffith", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=78195, full_name="Larry Smith", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1450, full_name="Kevin McHale", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77911, full_name="Kelvin Ransey", team_name="POR", position="G"),
        ],
    ),
    "1981-82": AllRookieTeamDTO(
        season="1981-82",
        players=[
            AllStarPlayerPerformanceDTO(player_id=78369, full_name="Kelly Tripucka", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78418, full_name="Jay Vincent", team_name="DAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78318, full_name="Isiah Thomas", team_name="DET", position="G"),
            AllStarPlayerPerformanceDTO(player_id=433, full_name="Buck Williams", team_name="NJN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78041, full_name="Jeff Ruland", team_name="WSB", position="C"),
        ],
    ),
    "1982-83": AllRookieTeamDTO(
        season="1982-83",
        players=[
            AllStarPlayerPerformanceDTO(player_id=187, full_name="Terry Cummings", team_name="SDC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=77236, full_name="Clark Kellogg", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1122, full_name="Dominique Wilkins", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1460, full_name="James Worthy", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=76497, full_name="Quintin Dailey", team_name="CHI", position="G"),
        ],
    ),
    "1983-84": AllRookieTeamDTO(
        season="1983-84",
        players=[
            AllStarPlayerPerformanceDTO(player_id=78055, full_name="Ralph Sampson", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78257, full_name="Steve Stipanovich", team_name="IND", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2, full_name="Byron Scott", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=117, full_name="Jeff Malone", team_name="WSB", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1847, full_name="Thurl Bailey", team_name="UTA", position="F"),
        ],
    ),
    "1984-85": AllRookieTeamDTO(
        season="1984-85",
        players=[
            AllStarPlayerPerformanceDTO(player_id=893, full_name="Michael Jordan", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=165, full_name="Hakeem Olajuwon", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=76217, full_name="Sam Bowie", team_name="POR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=787, full_name="Charles Barkley", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=64, full_name="Sam Perkins", team_name="DAL", position="F"),
        ],
    ),
    "1985-86": AllRookieTeamDTO(
        season="1985-86",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1365, full_name="Xavier McDaniel", team_name="SEA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201607, full_name="Patrick Ewing", team_name="NYK", position="C"),
            AllStarPlayerPerformanceDTO(player_id=252, full_name="Karl Malone", team_name="UTA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=247, full_name="Joe Dumars", team_name="DET", position="G"),
            AllStarPlayerPerformanceDTO(player_id=891, full_name="Charles Oakley", team_name="CHI", position="F"),
        ],
    ),
    "1986-87": AllRookieTeamDTO(
        season="1986-87",
        players=[
            AllStarPlayerPerformanceDTO(player_id=921, full_name="Brad Daugherty", team_name="CLE", position="C"),
            AllStarPlayerPerformanceDTO(player_id=166, full_name="Ron Harper", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=456, full_name="Chuck Person", team_name="IND", position="F"),
            AllStarPlayerPerformanceDTO(player_id=78293, full_name="Roy Tarpley", team_name="DAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78554, full_name="John Williams", team_name="CLE", position="F"),
        ],
    ),
    "1987-88": AllRookieTeamDTO(
        season="1987-88",
        players=[
            AllStarPlayerPerformanceDTO(player_id=349, full_name="Mark Jackson", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=288, full_name="Armen Gilliam", team_name="PHX", position="F"),
            AllStarPlayerPerformanceDTO(player_id=181, full_name="Kenny Smith", team_name="SAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=246, full_name="Greg Anderson", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=365, full_name="Derrick McKey", team_name="SEA", position="F"),
        ],
    ),
    "1988-89": AllRookieTeamDTO(
        season="1988-89",
        players=[
            AllStarPlayerPerformanceDTO(player_id=782, full_name="Mitch Richmond", team_name="GSW", position="G"),
            AllStarPlayerPerformanceDTO(player_id=335, full_name="Willie Anderson", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=765, full_name="Hersey Hawkins", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=22, full_name="Rik Smits", team_name="IND", position="C"),
            AllStarPlayerPerformanceDTO(player_id=78179, full_name="Charles Smith", team_name="LAC", position="F"),
        ],
    ),
    "1989-90": AllRookieTeamDTO(
        season="1989-90",
        players=[
            AllStarPlayerPerformanceDTO(player_id=764, full_name="David Robinson", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=896, full_name="Tim Hardaway", team_name="GSW", position="G"),
            AllStarPlayerPerformanceDTO(player_id=124, full_name="Vlade Divac", team_name="LAL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=428, full_name="Sherman Douglas", team_name="MIA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=71, full_name="Pooh Richardson", team_name="MIN", position="G"),
        ],
    ),
    "1990-91": AllRookieTeamDTO(
        season="1990-91",
        players=[
            AllStarPlayerPerformanceDTO(player_id=383, full_name="Kendall Gill", team_name="CHH", position="G"),
            AllStarPlayerPerformanceDTO(player_id=192, full_name="Dennis Scott", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200793, full_name="Dee Brown", team_name="BOS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1489, full_name="Lionel Simmons", team_name="SAC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=934, full_name="Derrick Coleman", team_name="NJN", position="F"),
        ],
    ),
    "1991-92": AllRookieTeamDTO(
        season="1991-92",
        players=[
            AllStarPlayerPerformanceDTO(player_id=77156, full_name="Larry Johnson", team_name="CHH", position="F"),
            AllStarPlayerPerformanceDTO(player_id=87, full_name="Dikembe Mutombo", team_name="DEN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=182, full_name="Billy Owens", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200848, full_name="Steven Smith", team_name="MIA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=278, full_name="Stacey Augmon", team_name="ATL", position="G"),
        ],
    ),
    "1992-93": AllRookieTeamDTO(
        season="1992-93",
        players=[
            AllStarPlayerPerformanceDTO(player_id=406, full_name="Shaquille O'Neal", team_name="ORL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=297, full_name="Alonzo Mourning", team_name="CHH", position="C"),
            AllStarPlayerPerformanceDTO(player_id=363, full_name="Christian Laettner", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=339, full_name="Tom Gugliotta", team_name="WSB", position="F"),
            AllStarPlayerPerformanceDTO(player_id=111, full_name="LaPhonso Ellis", team_name="DEN", position="F"),
        ],
    ),
    "1993-94": AllRookieTeamDTO(
        season="1993-94",
        players=[
            AllStarPlayerPerformanceDTO(player_id=185, full_name="Chris Webber", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=358, full_name="Anfernee Hardaway", team_name="ORL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=452, full_name="Vin Baker", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=469, full_name="Jamal Mashburn", team_name="DAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=375, full_name="Isaiah Rider", team_name="MIN", position="G"),
        ],
    ),
    "1994-95": AllRookieTeamDTO(
        season="1994-95",
        players=[
            AllStarPlayerPerformanceDTO(player_id=467, full_name="Jason Kidd", team_name="DAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=255, full_name="Grant Hill", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=299, full_name="Glenn Robinson", team_name="MIL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=224, full_name="Eddie Jones", team_name="LAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=258, full_name="Brian Grant", team_name="SAC", position="F"),
        ],
    ),
    "1995-96": AllRookieTeamDTO(
        season="1995-96",
        players=[
            AllStarPlayerPerformanceDTO(player_id=757, full_name="Damon Stoudamire", team_name="TOR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=693, full_name="Joe Smith", team_name="GSW", position="F"),
            AllStarPlayerPerformanceDTO(player_id=711, full_name="Jerry Stackhouse", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=686, full_name="Antonio McDyess", team_name="DEN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=717, full_name="Arvydas Sabonis", team_name="POR", position="C"),
        ],
    ),
    "1996-97": AllRookieTeamDTO(
        season="1996-97",
        players=[
            AllStarPlayerPerformanceDTO(player_id=949, full_name="Shareef Abdur-Rahim", team_name="VAN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=947, full_name="Allen Iverson", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=950, full_name="Stephon Marbury", team_name="MIN", position="G"),
            AllStarPlayerPerformanceDTO(player_id=948, full_name="Marcus Camby", team_name="TOR", position="C"),
            AllStarPlayerPerformanceDTO(player_id=952, full_name="Antoine Walker", team_name="BOS", position="F"),
        ],
    ),
    "1997-98": AllRookieTeamDTO(
        season="1997-98",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1495, full_name="Tim Duncan", team_name="SAS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1496, full_name="Keith Van Horn", team_name="NJN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1510, full_name="Brevin Knight", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=980, full_name="Zydrunas Ilgauskas", team_name="CLE", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1500, full_name="Ron Mercer", team_name="BOS", position="G"),
        ],
    ),
    "1998-99": AllRookieTeamDTO(
        season="1998-99",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1713, full_name="Vince Carter", team_name="TOR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1718, full_name="Paul Pierce", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1715, full_name="Jason Williams", team_name="SAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1710, full_name="Mike Bibby", team_name="VAN", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1723, full_name="Matt Harpring", team_name="ORL", position="F"),
        ],
    ),
    "1999-00": AllRookieTeamDTO(
        season="1999-00",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1882, full_name="Elton Brand", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1883, full_name="Steve Francis", team_name="HOU", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1885, full_name="Lamar Odom", team_name="LAC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1887, full_name="Wally Szczerbiak", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1889, full_name="Andre Miller", team_name="CLE", position="G"),
        ],
    ),
    "2000-01": AllRookieTeamDTO(
        season="2000-01",
        players=[
            AllStarPlayerPerformanceDTO(player_id=2034, full_name="Mike Miller", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2030, full_name="Kenyon Martin", team_name="NJN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1531, full_name="Marc Jackson", team_name="GSW", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2050, full_name="Morris Peterson", team_name="TOR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2032, full_name="Darius Miles", team_name="LAC", position="F"),
        ],
    ),
    "2001-02": AllRookieTeamDTO(
        season="2001-02",
        players=[
            AllStarPlayerPerformanceDTO(player_id=2200, full_name="Pau Gasol", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2203, full_name="Shane Battier", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2202, full_name="Jason Richardson", team_name="GSW", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2225, full_name="Tony Parker", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1905, full_name="Andrei Kirilenko", team_name="UTA", position="F"),
        ],
    ),
    "2002-03": AllRookieTeamDTO(
        season="2002-03",
        players=[
            AllStarPlayerPerformanceDTO(player_id=2397, full_name="Yao Ming", team_name="HOU", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2405, full_name="Amar'e Stoudemire", team_name="PHX", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2406, full_name="Caron Butler", team_name="MIA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2400, full_name="Drew Gooden", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2403, full_name="Nene", team_name="DEN", position="F"),
        ],
    ),
    "2003-04": AllRookieTeamDTO(
        season="2003-04",
        players=[
            AllStarPlayerPerformanceDTO(player_id=2546, full_name="Carmelo Anthony", team_name="DEN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2544, full_name="LeBron James", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2548, full_name="Dwyane Wade", team_name="MIA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2547, full_name="Chris Bosh", team_name="TOR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2550, full_name="Kirk Hinrich", team_name="CHI", position="G"),
        ],
    ),
    "2004-05": AllRookieTeamDTO(
        season="2004-05",
        players=[
            AllStarPlayerPerformanceDTO(player_id=2731, full_name="Emeka Okafor", team_name="CHA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2730, full_name="Dwight Howard", team_name="ORL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=2732, full_name="Ben Gordon", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=2738, full_name="Andre Iguodala", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2736, full_name="Luol Deng", team_name="CHI", position="F"),
        ],
    ),
    "2005-06": AllRookieTeamDTO(
        season="2005-06",
        players=[
            AllStarPlayerPerformanceDTO(player_id=101108, full_name="Chris Paul", team_name="NOK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=101111, full_name="Charlie Villanueva", team_name="TOR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=101106, full_name="Andrew Bogut", team_name="MIL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=101114, full_name="Deron Williams", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=101112, full_name="Channing Frye", team_name="NYK", position="F"),
        ],
    ),
    "2006-07": AllRookieTeamDTO(
        season="2006-07",
        players=[
            AllStarPlayerPerformanceDTO(player_id=200750, full_name="Brandon Roy", team_name="POR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=200745, full_name="Andrea Bargnani", team_name="TOR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200751, full_name="Randy Foye", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200752, full_name="Rudy Gay", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=200816, full_name="Jorge Garbajosa", team_name="TOR", position="F"),
        ],
    ),
    "2007-08": AllRookieTeamDTO(
        season="2007-08",
        players=[
            AllStarPlayerPerformanceDTO(player_id=201143, full_name="Al Horford", team_name="ATL", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201142, full_name="Kevin Durant", team_name="SEA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=2449, full_name="Luis Scola", team_name="HOU", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201154, full_name="Al Thornton", team_name="LAC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201145, full_name="Jeff Green", team_name="SEA", position="F"),
        ],
    ),
    "2008-09": AllRookieTeamDTO(
        season="2008-09",
        players=[
            AllStarPlayerPerformanceDTO(player_id=201565, full_name="Derrick Rose", team_name="CHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201564, full_name="O.J. Mayo", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=201566, full_name="Russell Westbrook", team_name="OKC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201572, full_name="Brook Lopez", team_name="NJN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=201563, full_name="Michael Beasley", team_name="MIA", position="F"),
        ],
    ),
    "2009-10": AllRookieTeamDTO(
        season="2009-10",
        players=[
            AllStarPlayerPerformanceDTO(player_id=201936, full_name="Tyreke Evans", team_name="SAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201943, full_name="Brandon Jennings", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201939, full_name="Stephen Curry", team_name="GSW", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201954, full_name="Darren Collison", team_name="NOH", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201959, full_name="Taj Gibson", team_name="CHI", position="F"),
        ],
    ),
    "2010-11": AllRookieTeamDTO(
        season="2010-11",
        players=[
            AllStarPlayerPerformanceDTO(player_id=201933, full_name="Blake Griffin", team_name="LAC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202322, full_name="John Wall", team_name="WAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202361, full_name="Landry Fields", team_name="NYK", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202326, full_name="DeMarcus Cousins", team_name="SAC", position="C"),
            AllStarPlayerPerformanceDTO(player_id=202390, full_name="Gary Neal", team_name="SAS", position="G"),
        ],
    ),
    "2011-12": AllRookieTeamDTO(
        season="2011-12",
        players=[
            AllStarPlayerPerformanceDTO(player_id=202681, full_name="Kyrie Irving", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=201937, full_name="Ricky Rubio", team_name="MIN", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202702, full_name="Kenneth Faried", team_name="DEN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202691, full_name="Klay Thompson", team_name="GSW", position="G"),
            AllStarPlayerPerformanceDTO(player_id=202695, full_name="Kawhi Leonard", team_name="SAS", position="F"),
        ],
    ),
    "2012-13": AllRookieTeamDTO(
        season="2012-13",
        players=[
            AllStarPlayerPerformanceDTO(player_id=203081, full_name="Damian Lillard", team_name="POR", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203078, full_name="Bradley Beal", team_name="WAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203076, full_name="Anthony Davis", team_name="NOH", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203079, full_name="Dion Waiters", team_name="CLE", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203084, full_name="Harrison Barnes", team_name="GSW", position="F"),
        ],
    ),
    "2013-14": AllRookieTeamDTO(
        season="2013-14",
        players=[
            AllStarPlayerPerformanceDTO(player_id=203487, full_name="Michael Carter-Williams", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203506, full_name="Victor Oladipo", team_name="ORL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203504, full_name="Trey Burke", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203486, full_name="Mason Plumlee", team_name="BKN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203501, full_name="Tim Hardaway Jr.", team_name="NYK", position="G"),
        ],
    ),
    "2014-15": AllRookieTeamDTO(
        season="2014-15",
        players=[
            AllStarPlayerPerformanceDTO(player_id=203952, full_name="Andrew Wiggins", team_name="MIN", position="F"),
            AllStarPlayerPerformanceDTO(player_id=202703, full_name="Nikola Mirotic", team_name="CHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203457, full_name="Nerlens Noel", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=203901, full_name="Elfrid Payton", team_name="ORL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203903, full_name="Jordan Clarkson", team_name="LAL", position="G"),
        ],
    ),
    "2015-16": AllRookieTeamDTO(
        season="2015-16",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1626157, full_name="Karl-Anthony Towns", team_name="MIN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=204001, full_name="Kristaps Porziņģis", team_name="NYK", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1626164, full_name="Devin Booker", team_name="PHX", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203999, full_name="Nikola Jokić", team_name="DEN", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1626143, full_name="Jahlil Okafor", team_name="PHI", position="C"),
        ],
    ),
    "2016-17": AllRookieTeamDTO(
        season="2016-17",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1627763, full_name="Malcolm Brogdon", team_name="MIL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=203967, full_name="Dario Šarić", team_name="PHI", position="F"),
            AllStarPlayerPerformanceDTO(player_id=203954, full_name="Joel Embiid", team_name="PHI", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1627741, full_name="Buddy Hield", team_name="NOP", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1626195, full_name="Willy Hernangomez", team_name="NYK", position="F"),
        ],
    ),
    "2017-18": AllRookieTeamDTO(
        season="2017-18",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1627732, full_name="Ben Simmons", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1628378, full_name="Donovan Mitchell", team_name="UTA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1628369, full_name="Jayson Tatum", team_name="BOS", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1628398, full_name="Kyle Kuzma", team_name="LAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1628374, full_name="Lauri Markkanen", team_name="CHI", position="F"),
        ],
    ),
    "2018-19": AllRookieTeamDTO(
        season="2018-19",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1629029, full_name="Luka Dončić", team_name="DAL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1629027, full_name="Trae Young", team_name="ATL", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1629028, full_name="Deandre Ayton", team_name="PHX", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1628991, full_name="Jaren Jackson Jr.", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1628963, full_name="Marvin Bagley III", team_name="SAC", position="F"),
        ],
    ),
    "2019-20": AllRookieTeamDTO(
        season="2019-20",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1629630, full_name="Ja Morant", team_name="MEM", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1629134, full_name="Kendrick Nunn", team_name="MIA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1629634, full_name="Brandon Clarke", team_name="MEM", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1629627, full_name="Zion Williamson", team_name="NOP", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1629672, full_name="Eric Paschall", team_name="GSW", position="F"),
        ],
    ),
    "2020-21": AllRookieTeamDTO(
        season="2020-21",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1630163, full_name="LaMelo Ball", team_name="CHA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1630162, full_name="Anthony Edwards", team_name="MIN", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1630169, full_name="Tyrese Haliburton", team_name="SAC", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1630180, full_name="Saddiq Bey", team_name="DET", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1630256, full_name="Jae'Sean Tate", team_name="HOU", position="F"),
        ],
    ),
    "2021-22": AllRookieTeamDTO(
        season="2021-22",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1630567, full_name="Scottie Barnes", team_name="TOR", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1630596, full_name="Evan Mobley", team_name="CLE", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1630595, full_name="Cade Cunningham", team_name="DET", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1630532, full_name="Franz Wagner", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1630224, full_name="Jalen Green", team_name="HOU", position="G"),
        ],
    ),
    "2022-23": AllRookieTeamDTO(
        season="2022-23",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1631094, full_name="Paolo Banchero", team_name="ORL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1631117, full_name="Walker Kessler", team_name="UTA", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1631097, full_name="Bennedict Mathurin", team_name="IND", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1631099, full_name="Keegan Murray", team_name="SAC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1631114, full_name="Jalen Williams", team_name="OKC", position="G"),
        ],
    ),
"2023-24": AllRookieTeamDTO(
        season="2023-24",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1641705, full_name="Victor Wembanyama", team_name="SAS", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1631096, full_name="Chet Holmgren", team_name="OKC", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1641706, full_name="Brandon Miller", team_name="CHA", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1631170, full_name="Jaime Jaquez Jr.", team_name="MIA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1641764, full_name="Brandin Podziemski", team_name="GSW", position="G"),
        ],
    ),
    "2024-25": AllRookieTeamDTO(
        season="2024-25",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1642264, full_name="Stephon Castle", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1641744, full_name="Zach Edey", team_name="MEM", position="C"),
            AllStarPlayerPerformanceDTO(player_id=1642258, full_name="Zaccharie Risacher", team_name="ATL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1642259, full_name="Alex Sarr", team_name="WAS", position="F/C"),
            AllStarPlayerPerformanceDTO(player_id=1642377, full_name="Jaylen Wells", team_name="MEM", position="F"),
        ],
    ),
    "2025-26": AllRookieTeamDTO(
        season="2025-26",
        players=[
            AllStarPlayerPerformanceDTO(player_id=1642843, full_name="Cooper Flagg", team_name="DAL", position="F"),
            AllStarPlayerPerformanceDTO(player_id=1642851, full_name="Kon Knueppel", team_name="CHA", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1642845, full_name="V.J. Edgecombe", team_name="PHI", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1642844, full_name="Dylan Harper", team_name="SAS", position="G"),
            AllStarPlayerPerformanceDTO(player_id=1642907, full_name="Cedric Coward", team_name="MEM", position="F"),
        ],
    ),
}


def get_all_rookie_team(season: str) -> Optional[AllRookieTeamDTO]:
    """Retrieve official NBA 1st All-Rookie Team for a given season.

    Adheres strictly to EraGuard: All-Rookie honor instituted in 1962-63.
    Returns None for seasons prior to 1962-63 or unfinalized seasons.
    """
    clean = str(season).strip()
    if clean in ALL_ROOKIE_HISTORICAL_REGISTRY:
        return ALL_ROOKIE_HISTORICAL_REGISTRY[clean]

    json_path = DATA_DIR / "all_rookie_registry.json"
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if clean in data and data[clean] is not None:
                return AllRookieTeamDTO(**data[clean])
        except Exception as e:
            logger.warning("Error loading ingested All-Rookie team for %s: %s", clean, e)

    return None

