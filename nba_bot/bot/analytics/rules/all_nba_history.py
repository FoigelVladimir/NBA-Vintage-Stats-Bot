"""Comprehensive historical registry of official All-NBA Teams (1947 to 2024)."""
import json
import logging
from pathlib import Path
from bot.schemas.archive import AllNBAPlayerDTO, AllNBATeamDTO

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).resolve().parent / "data"

ALL_NBA_HISTORICAL_ROSTERS: dict[str, list[AllNBATeamDTO]] = {
    "1946-47": [
        AllNBATeamDTO(
            season="1946-47",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76764, full_name="Joe Fulks", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=76698, full_name="Bob Feerick", position="F", team_abbreviation="WSC"),
                AllNBAPlayerDTO(player_id=77587, full_name="Stan Miasek", position="C", team_abbreviation="CHS"),
                AllNBAPlayerDTO(player_id=77546, full_name="Horace McKinney", position="G", team_abbreviation="WSC"),
                AllNBAPlayerDTO(player_id=78638, full_name="Max Zaslofsky", position="G", team_abbreviation="CHS"),
            ],
        ),
        AllNBATeamDTO(
            season="1946-47",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76335, full_name="Ernie Calverley", position="G", team_abbreviation="PRO"),
                AllNBAPlayerDTO(player_id=76126, full_name="Frankie Baumholtz", position="G", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=77403, full_name="Johnny Logan", position="G", team_abbreviation="STB"),
                AllNBAPlayerDTO(player_id=76918, full_name="Chuck Halbert", position="C", team_abbreviation="CHS"),
                AllNBAPlayerDTO(player_id=78094, full_name="Freddie Scolari", position="G", team_abbreviation="WSC"),
            ],
        ),
    ],
    "1947-48": [
        AllNBATeamDTO(
            season="1947-48",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76764, full_name="Joe Fulks", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=78638, full_name="Max Zaslofsky", position="G", team_abbreviation="CHS"),
                AllNBAPlayerDTO(player_id=78050, full_name="Ed Sadowski", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76498, full_name="Howie Dallmar", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=76698, full_name="Bob Feerick", position="G", team_abbreviation="WSC"),
            ],
        ),
        AllNBATeamDTO(
            season="1947-48",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77403, full_name="Johnny Logan", position="G", team_abbreviation="STB"),
                AllNBAPlayerDTO(player_id=76243, full_name="Carl Braun", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=77587, full_name="Stan Miasek", position="F", team_abbreviation="CHS"),
                AllNBAPlayerDTO(player_id=78094, full_name="Freddie Scolari", position="G", team_abbreviation="WSC"),
                AllNBAPlayerDTO(player_id=77125, full_name="Buddy Jeannette", position="G", team_abbreviation="BLT"),
            ],
        ),
    ],
    "1948-49": [
        AllNBATeamDTO(
            season="1948-49",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600012, full_name="George Mikan", position="C", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76764, full_name="Joe Fulks", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=76514, full_name="Bob Davies", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=78638, full_name="Max Zaslofsky", position="G", team_abbreviation="CHS"),
                AllNBAPlayerDTO(player_id=77867, full_name="Jim Pollard", position="F", team_abbreviation="MNL"),
            ],
        ),
        AllNBATeamDTO(
            season="1948-49",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77967, full_name="Arnie Risen", position="C", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=76698, full_name="Bob Feerick", position="F", team_abbreviation="WSC"),
                AllNBAPlayerDTO(player_id=77546, full_name="Horace McKinney", position="F", team_abbreviation="WSC"),
                AllNBAPlayerDTO(player_id=78051, full_name="Kenny Sailors", position="G", team_abbreviation="PRO"),
                AllNBAPlayerDTO(player_id=77403, full_name="Johnny Logan", position="G", team_abbreviation="STB"),
            ],
        ),
    ],
    "1949-50": [
        AllNBATeamDTO(
            season="1949-50",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600012, full_name="George Mikan", position="C", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=77867, full_name="Jim Pollard", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76897, full_name="Alex Groza", position="C", team_abbreviation="INO"),
                AllNBAPlayerDTO(player_id=76514, full_name="Bob Davies", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=78638, full_name="Max Zaslofsky", position="G", team_abbreviation="CHS"),
            ],
        ),
        AllNBATeamDTO(
            season="1949-50",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76250, full_name="Frank Brian", position="G", team_abbreviation="AND"),
                AllNBAPlayerDTO(player_id=78075, full_name="Fred Schaus", position="F", team_abbreviation="FTW"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=76373, full_name="Al Cervi", position="G", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=76131, full_name="Ralph Beard", position="G", team_abbreviation="INO"),
            ],
        ),
    ],
    "1950-51": [
        AllNBATeamDTO(
            season="1950-51",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600012, full_name="George Mikan", position="C", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76897, full_name="Alex Groza", position="F", team_abbreviation="INO"),
                AllNBAPlayerDTO(player_id=77429, full_name="Ed Macauley", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76514, full_name="Bob Davies", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=76131, full_name="Ralph Beard", position="G", team_abbreviation="INO"),
            ],
        ),
        AllNBATeamDTO(
            season="1950-51",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=76250, full_name="Frank Brian", position="G", team_abbreviation="TCB"),
                AllNBAPlayerDTO(player_id=77593, full_name="Vern Mikkelsen", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76764, full_name="Joe Fulks", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=77537, full_name="Dick McGuire", position="G", team_abbreviation="NYK"),
            ],
        ),
    ],
    "1951-52": [
        AllNBATeamDTO(
            season="1951-52",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600012, full_name="George Mikan", position="C", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=77429, full_name="Ed Macauley", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76056, full_name="Paul Arizin", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76514, full_name="Bob Davies", position="G", team_abbreviation="ROC"),
            ],
        ),
        AllNBATeamDTO(
            season="1951-52",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76744, full_name="Larry Foust", position="C", team_abbreviation="FTW"),
                AllNBAPlayerDTO(player_id=77593, full_name="Vern Mikkelsen", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=77867, full_name="Jim Pollard", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=78453, full_name="Bobby Wanzer", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=77853, full_name="Andy Phillip", position="G", team_abbreviation="PHW"),
            ],
        ),
    ],
    "1952-53": [
        AllNBATeamDTO(
            season="1952-53",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600012, full_name="George Mikan", position="C", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77169, full_name="Neil Johnston", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=77429, full_name="Ed Macauley", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
            ],
        ),
        AllNBATeamDTO(
            season="1952-53",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=78126, full_name="Bill Sharman", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77593, full_name="Vern Mikkelsen", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=78453, full_name="Bobby Wanzer", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=76514, full_name="Bob Davies", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=77853, full_name="Andy Phillip", position="G", team_abbreviation="FTW"),
            ],
        ),
    ],
    "1953-54": [
        AllNBATeamDTO(
            season="1953-54",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77169, full_name="Neil Johnston", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=600012, full_name="George Mikan", position="C", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=76773, full_name="Harry Gallatin", position="F", team_abbreviation="NYK"),
            ],
        ),
        AllNBATeamDTO(
            season="1953-54",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77429, full_name="Ed Macauley", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77867, full_name="Jim Pollard", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76243, full_name="Carl Braun", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=78453, full_name="Bobby Wanzer", position="G", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=78117, full_name="Paul Seymour", position="G", team_abbreviation="SYR"),
            ],
        ),
    ],
    "1954-55": [
        AllNBATeamDTO(
            season="1954-55",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77169, full_name="Neil Johnston", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=76744, full_name="Larry Foust", position="C", team_abbreviation="FTW"),
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="MLH"),
            ],
        ),
        AllNBATeamDTO(
            season="1954-55",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77593, full_name="Vern Mikkelsen", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76773, full_name="Harry Gallatin", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=78117, full_name="Paul Seymour", position="G", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=77480, full_name="Slater Martin", position="G", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=78126, full_name="Bill Sharman", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "1955-56": [
        AllNBATeamDTO(
            season="1955-56",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76056, full_name="Paul Arizin", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=77169, full_name="Neil Johnston", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78126, full_name="Bill Sharman", position="G", team_abbreviation="BOS"),
            ],
        ),
        AllNBATeamDTO(
            season="1955-56",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=600016, full_name="Maurice Stokes", position="F", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=77414, full_name="Clyde Lovellette", position="C", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=77480, full_name="Slater Martin", position="G", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76800, full_name="Jack George", position="G", team_abbreviation="PHW"),
            ],
        ),
    ],
    "1956-57": [
        AllNBATeamDTO(
            season="1956-57",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76056, full_name="Paul Arizin", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78126, full_name="Bill Sharman", position="G", team_abbreviation="BOS"),
            ],
        ),
        AllNBATeamDTO(
            season="1956-57",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=78628, full_name="George Yardley", position="F", team_abbreviation="FTW"),
                AllNBAPlayerDTO(player_id=600016, full_name="Maurice Stokes", position="F", team_abbreviation="ROC"),
                AllNBAPlayerDTO(player_id=77169, full_name="Neil Johnston", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=76783, full_name="Dick Garmaker", position="G", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=77480, full_name="Slater Martin", position="G", team_abbreviation="STL"),
            ],
        ),
    ],
    "1957-58": [
        AllNBATeamDTO(
            season="1957-58",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=78628, full_name="George Yardley", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78126, full_name="Bill Sharman", position="G", team_abbreviation="BOS"),
            ],
        ),
        AllNBATeamDTO(
            season="1957-58",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76912, full_name="Cliff Hagan", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=600016, full_name="Maurice Stokes", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76828, full_name="Tom Gola", position="G", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=77480, full_name="Slater Martin", position="G", team_abbreviation="STL"),
            ],
        ),
    ],
    "1958-59": [
        AllNBATeamDTO(
            season="1958-59",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78126, full_name="Bill Sharman", position="G", team_abbreviation="BOS"),
            ],
        ),
        AllNBATeamDTO(
            season="1958-59",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76056, full_name="Paul Arizin", position="F", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=76912, full_name="Cliff Hagan", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="C", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=77480, full_name="Slater Martin", position="G", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76902, full_name="Richie Guerin", position="G", team_abbreviation="NYK"),
            ],
        ),
    ],
    "1959-60": [
        AllNBATeamDTO(
            season="1959-60",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="MNL"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78142, full_name="Gene Shue", position="G", team_abbreviation="DET"),
            ],
        ),
        AllNBATeamDTO(
            season="1959-60",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=78388, full_name="Jack Twyman", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76902, full_name="Richie Guerin", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=78126, full_name="Bill Sharman", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "1960-61": [
        AllNBATeamDTO(
            season="1960-61",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
            ],
        ),
        AllNBATeamDTO(
            season="1960-61",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=78076, full_name="Dolph Schayes", position="F", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=76988, full_name="Tom Heinsohn", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76454, full_name="Larry Costello", position="G", team_abbreviation="SYR"),
                AllNBAPlayerDTO(player_id=78142, full_name="Gene Shue", position="G", team_abbreviation="DET"),
            ],
        ),
    ],
    "1961-62": [
        AllNBATeamDTO(
            season="1961-62",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHW"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
            ],
        ),
        AllNBATeamDTO(
            season="1961-62",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76988, full_name="Tom Heinsohn", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78388, full_name="Jack Twyman", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76902, full_name="Richie Guerin", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "1962-63": [
        AllNBATeamDTO(
            season="1962-63",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1962-63",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76988, full_name="Tom Heinsohn", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77070, full_name="Bailey Howell", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="SFW"),
                AllNBAPlayerDTO(player_id=600003, full_name="Bob Cousy", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76882, full_name="Hal Greer", position="G", team_abbreviation="SYR"),
            ],
        ),
    ],
    "1963-64": [
        AllNBATeamDTO(
            season="1963-64",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="SFW"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1963-64",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76988, full_name="Tom Heinsohn", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77418, full_name="Jerry Lucas", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76882, full_name="Hal Greer", position="G", team_abbreviation="PHI"),
            ],
        ),
    ],
    "1964-65": [
        AllNBATeamDTO(
            season="1964-65",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77418, full_name="Jerry Lucas", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1964-65",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77847, full_name="Bob Pettit", position="F", team_abbreviation="STL"),
                AllNBAPlayerDTO(player_id=77150, full_name="Gus Johnson", position="F", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77196, full_name="Sam Jones", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76882, full_name="Hal Greer", position="G", team_abbreviation="PHI"),
            ],
        ),
    ],
    "1965-66": [
        AllNBATeamDTO(
            season="1965-66",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600013, full_name="Rick Barry", position="F", team_abbreviation="SFW"),
                AllNBAPlayerDTO(player_id=77418, full_name="Jerry Lucas", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1965-66",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77150, full_name="Gus Johnson", position="F", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77196, full_name="Sam Jones", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76882, full_name="Hal Greer", position="G", team_abbreviation="PHI"),
            ],
        ),
    ],
    "1966-67": [
        AllNBATeamDTO(
            season="1966-67",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600013, full_name="Rick Barry", position="F", team_abbreviation="SFW"),
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
            ],
        ),
        AllNBATeamDTO(
            season="1966-67",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77929, full_name="Willis Reed", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=77418, full_name="Jerry Lucas", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76882, full_name="Hal Greer", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77196, full_name="Sam Jones", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "1967-68": [
        AllNBATeamDTO(
            season="1967-68",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77418, full_name="Jerry Lucas", position="F", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76166, full_name="Dave Bing", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
            ],
        ),
        AllNBATeamDTO(
            season="1967-68",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77929, full_name="Willis Reed", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78049, full_name="Bill Russell", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76882, full_name="Hal Greer", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
            ],
        ),
    ],
    "1968-69": [
        AllNBATeamDTO(
            season="1968-69",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76487, full_name="Billy Cunningham", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76127, full_name="Elgin Baylor", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=78392, full_name="Wes Unseld", position="C", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=600006, full_name="Earl Monroe", position="G", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
            ],
        ),
        AllNBATeamDTO(
            season="1968-69",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76545, full_name="Dave DeBusschere", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=77929, full_name="Willis Reed", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76882, full_name="Hal Greer", position="G", team_abbreviation="PHI"),
            ],
        ),
    ],
    "1969-70": [
        AllNBATeamDTO(
            season="1969-70",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76487, full_name="Billy Cunningham", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76972, full_name="Connie Hawkins", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=77929, full_name="Willis Reed", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76750, full_name="Walt Frazier", position="G", team_abbreviation="NYK"),
            ],
        ),
        AllNBATeamDTO(
            season="1969-70",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77150, full_name="Gus Johnson", position="F", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=77074, full_name="Lou Hudson", position="G", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="CIN"),
            ],
        ),
    ],
    "1970-71": [
        AllNBATeamDTO(
            season="1970-71",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76487, full_name="Billy Cunningham", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76750, full_name="Walt Frazier", position="G", team_abbreviation="NYK"),
            ],
        ),
        AllNBATeamDTO(
            season="1970-71",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77150, full_name="Gus Johnson", position="F", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=77412, full_name="Bob Love", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=77929, full_name="Willis Reed", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=76166, full_name="Dave Bing", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=600015, full_name="Oscar Robertson", position="G", team_abbreviation="MIL"),
            ],
        ),
    ],
    "1971-72": [
        AllNBATeamDTO(
            season="1971-72",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76981, full_name="Spencer Haywood", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76750, full_name="Walt Frazier", position="G", team_abbreviation="NYK"),
            ],
        ),
        AllNBATeamDTO(
            season="1971-72",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77412, full_name="Bob Love", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=76487, full_name="Billy Cunningham", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76375, full_name="Wilt Chamberlain", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76054, full_name="Nate Archibald", position="G", team_abbreviation="CIN"),
                AllNBAPlayerDTO(player_id=76397, full_name="Archie Clark", position="G", team_abbreviation="BAL"),
            ],
        ),
    ],
    "1972-73": [
        AllNBATeamDTO(
            season="1972-73",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76981, full_name="Spencer Haywood", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=76054, full_name="Nate Archibald", position="G", team_abbreviation="KCO"),
                AllNBAPlayerDTO(player_id=78497, full_name="Jerry West", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1972-73",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76979, full_name="Elvin Hayes", position="F", team_abbreviation="BAL"),
                AllNBAPlayerDTO(player_id=600013, full_name="Rick Barry", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=76462, full_name="Dave Cowens", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76750, full_name="Walt Frazier", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=77459, full_name="Pete Maravich", position="G", team_abbreviation="ATL"),
            ],
        ),
    ],
    "1973-74": [
        AllNBATeamDTO(
            season="1973-74",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=600013, full_name="Rick Barry", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=76750, full_name="Walt Frazier", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=76832, full_name="Gail Goodrich", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1973-74",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76979, full_name="Elvin Hayes", position="F", team_abbreviation="CAP"),
                AllNBAPlayerDTO(player_id=76981, full_name="Spencer Haywood", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=77498, full_name="Bob McAdoo", position="C", team_abbreviation="BUF"),
                AllNBAPlayerDTO(player_id=76166, full_name="Dave Bing", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=78406, full_name="Norm Van Lier", position="G", team_abbreviation="CHI"),
            ],
        ),
    ],
    "1974-75": [
        AllNBATeamDTO(
            season="1974-75",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600013, full_name="Rick Barry", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=76979, full_name="Elvin Hayes", position="F", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=77498, full_name="Bob McAdoo", position="C", team_abbreviation="BUF"),
                AllNBAPlayerDTO(player_id=76054, full_name="Nate Archibald", position="G", team_abbreviation="KCO"),
                AllNBAPlayerDTO(player_id=76750, full_name="Walt Frazier", position="G", team_abbreviation="NYK"),
            ],
        ),
        AllNBATeamDTO(
            season="1974-75",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76981, full_name="Spencer Haywood", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=76462, full_name="Dave Cowens", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76386, full_name="Phil Chenier", position="G", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=78510, full_name="Jojo White", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "1975-76": [
        AllNBATeamDTO(
            season="1975-76",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=600013, full_name="Rick Barry", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=77532, full_name="George McGinnis", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76054, full_name="Nate Archibald", position="G", team_abbreviation="KCO"),
                AllNBAPlayerDTO(player_id=77459, full_name="Pete Maravich", position="G", team_abbreviation="NOJ"),
            ],
        ),
        AllNBATeamDTO(
            season="1975-76",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76979, full_name="Elvin Hayes", position="F", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=76970, full_name="John Havlicek", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76462, full_name="Dave Cowens", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=78200, full_name="Randy Smith", position="G", team_abbreviation="BUF"),
                AllNBAPlayerDTO(player_id=78199, full_name="Phil Smith", position="G", team_abbreviation="GSW"),
            ],
        ),
    ],
    "1976-77": [
        AllNBATeamDTO(
            season="1976-77",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76979, full_name="Elvin Hayes", position="F", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=78326, full_name="David Thompson", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77459, full_name="Pete Maravich", position="G", team_abbreviation="NOJ"),
                AllNBAPlayerDTO(player_id=78500, full_name="Paul Westphal", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1976-77",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77532, full_name="George McGinnis", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=78450, full_name="Bill Walton", position="C", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=78510, full_name="Jojo White", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "1977-78": [
        AllNBATeamDTO(
            season="1977-78",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77993, full_name="Truck Robinson", position="F", team_abbreviation="NOJ"),
                AllNBAPlayerDTO(player_id=78450, full_name="Bill Walton", position="C", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=78326, full_name="David Thompson", position="G", team_abbreviation="DEN"),
            ],
        ),
        AllNBATeamDTO(
            season="1977-78",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1453, full_name="Walter Davis", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=77420, full_name="Maurice Lucas", position="F", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=78500, full_name="Paul Westphal", position="G", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=77459, full_name="Pete Maravich", position="G", team_abbreviation="NOJ"),
            ],
        ),
    ],
    "1978-79": [
        AllNBATeamDTO(
            season="1978-79",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=77160, full_name="Marques Johnson", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=76979, full_name="Elvin Hayes", position="F", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=78500, full_name="Paul Westphal", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1978-79",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76500, full_name="Bob Dandridge", position="F", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=1453, full_name="Walter Davis", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76753, full_name="World Free", position="G", team_abbreviation="SDC"),
                AllNBAPlayerDTO(player_id=76736, full_name="Phil Ford", position="G", team_abbreviation="KCK"),
            ],
        ),
    ],
    "1979-80": [
        AllNBATeamDTO(
            season="1979-80",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=78500, full_name="Paul Westphal", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1979-80",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=78025, full_name="Dan Roundfield", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=77160, full_name="Marques Johnson", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77141, full_name="Dennis Johnson", position="G", team_abbreviation="SEA"),
            ],
        ),
    ],
    "1980-81": [
        AllNBATeamDTO(
            season="1980-81",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=77141, full_name="Dennis Johnson", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1980-81",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=77160, full_name="Marques Johnson", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=76504, full_name="Adrian Dantley", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=76170, full_name="Otis Birdsong", position="G", team_abbreviation="KCK"),
                AllNBAPlayerDTO(player_id=76054, full_name="Nate Archibald", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "1981-82": [
        AllNBATeamDTO(
            season="1981-82",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=78549, full_name="Gus Williams", position="G", team_abbreviation="SEA"),
            ],
        ),
        AllNBATeamDTO(
            season="1981-82",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76673, full_name="Alex English", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=77264, full_name="Bernard King", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=305, full_name="Robert Parish", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77626, full_name="Sidney Moncrief", position="G", team_abbreviation="MIL"),
            ],
        ),
    ],
    "1982-83": [
        AllNBATeamDTO(
            season="1982-83",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77626, full_name="Sidney Moncrief", position="G", team_abbreviation="MIL"),
            ],
        ),
        AllNBATeamDTO(
            season="1982-83",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76673, full_name="Alex English", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=433, full_name="Buck Williams", position="F", team_abbreviation="NJN"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=76804, full_name="George Gervin", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=78318, full_name="Isiah Thomas", position="G", team_abbreviation="DET"),
            ],
        ),
    ],
    "1983-84": [
        AllNBATeamDTO(
            season="1983-84",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77264, full_name="Bernard King", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=78318, full_name="Isiah Thomas", position="G", team_abbreviation="DET"),
            ],
        ),
        AllNBATeamDTO(
            season="1983-84",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=76504, full_name="Adrian Dantley", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=76681, full_name="Julius Erving", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77626, full_name="Sidney Moncrief", position="G", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=77819, full_name="Jim Paxson", position="G", team_abbreviation="POR"),
            ],
        ),
    ],
    "1984-85": [
        AllNBATeamDTO(
            season="1984-85",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=77264, full_name="Bernard King", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=77449, full_name="Moses Malone", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=78318, full_name="Isiah Thomas", position="G", team_abbreviation="DET"),
            ],
        ),
        AllNBATeamDTO(
            season="1984-85",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=187, full_name="Terry Cummings", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=78055, full_name="Ralph Sampson", position="F", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77626, full_name="Sidney Moncrief", position="G", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
            ],
        ),
    ],
    "1985-86": [
        AllNBATeamDTO(
            season="1985-86",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=78318, full_name="Isiah Thomas", position="G", team_abbreviation="DET"),
            ],
        ),
        AllNBATeamDTO(
            season="1985-86",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=76673, full_name="Alex English", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=77626, full_name="Sidney Moncrief", position="G", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=926, full_name="Alvin Robertson", position="G", team_abbreviation="SAS"),
            ],
        ),
    ],
    "1986-87": [
        AllNBATeamDTO(
            season="1986-87",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=1450, full_name="Kevin McHale", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
            ],
        ),
        AllNBATeamDTO(
            season="1986-87",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=76003, full_name="Kareem Abdul-Jabbar", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=78318, full_name="Isiah Thomas", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=77376, full_name="Lafayette Lever", position="G", team_abbreviation="DEN"),
            ],
        ),
    ],
    "1987-88": [
        AllNBATeamDTO(
            season="1987-88",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1987-88",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=201607, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=17, full_name="Clyde Drexler", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
            ],
        ),
    ],
    "1988-89": [
        AllNBATeamDTO(
            season="1988-89",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
            ],
        ),
        AllNBATeamDTO(
            season="1988-89",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1472, full_name="Tom Chambers", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=904, full_name="Chris Mullin", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=201607, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=134, full_name="Kevin Johnson", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1988-89",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=187, full_name="Terry Cummings", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=305, full_name="Robert Parish", position="C", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=107, full_name="Dale Ellis", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=899, full_name="Mark Price", position="G", team_abbreviation="CLE"),
            ],
        ),
    ],
    "1989-90": [
        AllNBATeamDTO(
            season="1989-90",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=201607, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
            ],
        ),
        AllNBATeamDTO(
            season="1989-90",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=1472, full_name="Tom Chambers", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=134, full_name="Kevin Johnson", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1989-90",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1460, full_name="James Worthy", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=904, full_name="Chris Mullin", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=17, full_name="Clyde Drexler", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=247, full_name="Joe Dumars", position="G", team_abbreviation="DET"),
            ],
        ),
    ],
    "1990-91": [
        AllNBATeamDTO(
            season="1990-91",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=77142, full_name="Magic Johnson", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1990-91",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1449, full_name="Larry Bird", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=904, full_name="Chris Mullin", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=201607, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=134, full_name="Kevin Johnson", position="G", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=17, full_name="Clyde Drexler", position="G", team_abbreviation="POR"),
            ],
        ),
        AllNBATeamDTO(
            season="1990-91",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1460, full_name="James Worthy", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=77264, full_name="Bernard King", position="F", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=247, full_name="Joe Dumars", position="G", team_abbreviation="DET"),
            ],
        ),
    ],
    "1991-92": [
        AllNBATeamDTO(
            season="1991-92",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=904, full_name="Chris Mullin", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=17, full_name="Clyde Drexler", position="G", team_abbreviation="POR"),
            ],
        ),
        AllNBATeamDTO(
            season="1991-92",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=201607, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=896, full_name="Tim Hardaway", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
            ],
        ),
        AllNBATeamDTO(
            season="1991-92",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=23, full_name="Dennis Rodman", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=788, full_name="Kevin Willis", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=921, full_name="Brad Daugherty", position="C", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=899, full_name="Mark Price", position="G", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=134, full_name="Kevin Johnson", position="G", team_abbreviation="PHO"),
            ],
        ),
    ],
    "1992-93": [
        AllNBATeamDTO(
            season="1992-93",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=899, full_name="Mark Price", position="G", team_abbreviation="CLE"),
            ],
        ),
        AllNBATeamDTO(
            season="1992-93",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=77156, full_name="Larry Johnson", position="F", team_abbreviation="CHA"),
                AllNBAPlayerDTO(player_id=201607, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=247, full_name="Joe Dumars", position="G", team_abbreviation="DET"),
            ],
        ),
        AllNBATeamDTO(
            season="1992-93",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=934, full_name="Derrick Coleman", position="F", team_abbreviation="NJN"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=896, full_name="Tim Hardaway", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=77845, full_name="Drazen Petrovic", position="G", team_abbreviation="NJN"),
            ],
        ),
    ],
    "1993-94": [
        AllNBATeamDTO(
            season="1993-94",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=84, full_name="Latrell Sprewell", position="G", team_abbreviation="GSW"),
            ],
        ),
        AllNBATeamDTO(
            season="1993-94",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=431, full_name="Shawn Kemp", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=782, full_name="Mitch Richmond", position="G", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=134, full_name="Kevin Johnson", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1993-94",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=934, full_name="Derrick Coleman", position="F", team_abbreviation="NJN"),
                AllNBAPlayerDTO(player_id=1122, full_name="Dominique Wilkins", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=899, full_name="Mark Price", position="G", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
            ],
        ),
    ],
    "1994-95": [
        AllNBATeamDTO(
            season="1994-95",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=358, full_name="Anfernee Hardaway", position="G", team_abbreviation="ORL"),
            ],
        ),
        AllNBATeamDTO(
            season="1994-95",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=431, full_name="Shawn Kemp", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=782, full_name="Mitch Richmond", position="G", team_abbreviation="SAC"),
            ],
        ),
        AllNBATeamDTO(
            season="1994-95",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=96, full_name="Detlef Schrempf", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=23, full_name="Dennis Rodman", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=397, full_name="Reggie Miller", position="G", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=17, full_name="Clyde Drexler", position="G", team_abbreviation="HOU"),
            ],
        ),
    ],
    "1995-96": [
        AllNBATeamDTO(
            season="1995-96",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=358, full_name="Anfernee Hardaway", position="G", team_abbreviation="ORL"),
            ],
        ),
        AllNBATeamDTO(
            season="1995-96",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=431, full_name="Shawn Kemp", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
            ],
        ),
        AllNBATeamDTO(
            season="1995-96",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=787, full_name="Charles Barkley", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=436, full_name="Juwan Howard", position="F", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=782, full_name="Mitch Richmond", position="G", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=397, full_name="Reggie Miller", position="G", team_abbreviation="IND"),
            ],
        ),
    ],
    "1996-97": [
        AllNBATeamDTO(
            season="1996-97",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=896, full_name="Tim Hardaway", position="G", team_abbreviation="MIA"),
            ],
        ),
        AllNBATeamDTO(
            season="1996-97",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=203318, full_name="Glen Rice", position="F", team_abbreviation="CHA"),
                AllNBAPlayerDTO(player_id=201607, full_name="Patrick Ewing", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
            ],
        ),
        AllNBATeamDTO(
            season="1996-97",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=193, full_name="Anthony Mason", position="F", team_abbreviation="CHA"),
                AllNBAPlayerDTO(player_id=452, full_name="Vin Baker", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=224, full_name="Eddie Jones", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=358, full_name="Anfernee Hardaway", position="G", team_abbreviation="ORL"),
            ],
        ),
    ],
    "1997-98": [
        AllNBATeamDTO(
            season="1997-98",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=893, full_name="Michael Jordan", position="G", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
            ],
        ),
        AllNBATeamDTO(
            season="1997-98",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=452, full_name="Vin Baker", position="F", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=896, full_name="Tim Hardaway", position="G", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=393, full_name="Rod Strickland", position="G", team_abbreviation="WAS"),
            ],
        ),
        AllNBATeamDTO(
            season="1997-98",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=937, full_name="Scottie Pippen", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=203318, full_name="Glen Rice", position="F", team_abbreviation="CHA"),
                AllNBAPlayerDTO(player_id=87, full_name="Dikembe Mutombo", position="C", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=782, full_name="Mitch Richmond", position="G", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=397, full_name="Reggie Miller", position="G", team_abbreviation="IND"),
            ],
        ),
    ],
    "1998-99": [
        AllNBATeamDTO(
            season="1998-99",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=297, full_name="Alonzo Mourning", position="C", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=467, full_name="Jason Kidd", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1998-99",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=185, full_name="Chris Webber", position="F", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=896, full_name="Tim Hardaway", position="G", team_abbreviation="MIA"),
            ],
        ),
        AllNBATeamDTO(
            season="1998-99",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=686, full_name="Antonio McDyess", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=165, full_name="Hakeem Olajuwon", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=304, full_name="John Stockton", position="G", team_abbreviation="UTA"),
            ],
        ),
    ],
    "1999-00": [
        AllNBATeamDTO(
            season="1999-00",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=467, full_name="Jason Kidd", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="1999-00",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=255, full_name="Grant Hill", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=297, full_name="Alonzo Mourning", position="C", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="1999-00",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=185, full_name="Chris Webber", position="F", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=1713, full_name="Vince Carter", position="F", team_abbreviation="TOR"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=224, full_name="Eddie Jones", position="G", team_abbreviation="CHH"),
                AllNBAPlayerDTO(player_id=950, full_name="Stephon Marbury", position="G", team_abbreviation="NJN"),
            ],
        ),
    ],
    "2000-01": [
        AllNBATeamDTO(
            season="2000-01",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=185, full_name="Chris Webber", position="F", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=467, full_name="Jason Kidd", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="2000-01",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=1713, full_name="Vince Carter", position="F", team_abbreviation="TOR"),
                AllNBAPlayerDTO(player_id=87, full_name="Dikembe Mutombo", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="G", team_abbreviation="ORL"),
            ],
        ),
        AllNBATeamDTO(
            season="2000-01",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=252, full_name="Karl Malone", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=764, full_name="David Robinson", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=951, full_name="Ray Allen", position="G", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
            ],
        ),
    ],
    "2001-02": [
        AllNBATeamDTO(
            season="2001-02",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="F", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=467, full_name="Jason Kidd", position="G", team_abbreviation="NJN"),
            ],
        ),
        AllNBATeamDTO(
            season="2001-02",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=185, full_name="Chris Webber", position="F", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=56, full_name="Gary Payton", position="G", team_abbreviation="SEA"),
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
            ],
        ),
        AllNBATeamDTO(
            season="2001-02",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=979, full_name="Jermaine O'Neal", position="F", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=1112, full_name="Ben Wallace", position="C", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=87, full_name="Dikembe Mutombo", position="C", team_abbreviation="NJN"),
                AllNBAPlayerDTO(player_id=1718, full_name="Paul Pierce", position="G", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="DAL"),
            ],
        ),
    ],
    "2002-03": [
        AllNBATeamDTO(
            season="2002-03",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="G", team_abbreviation="ORL"),
            ],
        ),
        AllNBATeamDTO(
            season="2002-03",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=185, full_name="Chris Webber", position="F", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=1112, full_name="Ben Wallace", position="C", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=467, full_name="Jason Kidd", position="G", team_abbreviation="NJN"),
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
            ],
        ),
        AllNBATeamDTO(
            season="2002-03",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1718, full_name="Paul Pierce", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=469, full_name="Jamal Mashburn", position="F", team_abbreviation="NOH"),
                AllNBAPlayerDTO(player_id=979, full_name="Jermaine O'Neal", position="C", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=950, full_name="Stephon Marbury", position="G", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="DAL"),
            ],
        ),
    ],
    "2003-04": [
        AllNBATeamDTO(
            season="2003-04",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=467, full_name="Jason Kidd", position="G", team_abbreviation="NJN"),
            ],
        ),
        AllNBATeamDTO(
            season="2003-04",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=979, full_name="Jermaine O'Neal", position="F", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=978, full_name="Peja Stojakovic", position="F", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=1112, full_name="Ben Wallace", position="C", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=208, full_name="Sam Cassell", position="G", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="G", team_abbreviation="ORL"),
            ],
        ),
        AllNBATeamDTO(
            season="2003-04",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1897, full_name="Metta World Peace", position="F", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=2397, full_name="Yao Ming", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=1884, full_name="Baron Davis", position="G", team_abbreviation="NOH"),
                AllNBAPlayerDTO(player_id=2072, full_name="Michael Redd", position="G", team_abbreviation="MIL"),
            ],
        ),
    ],
    "2004-05": [
        AllNBATeamDTO(
            season="2004-05",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="2004-05",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=2405, full_name="Amar'e Stoudemire", position="C", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=951, full_name="Ray Allen", position="G", team_abbreviation="SEA"),
            ],
        ),
        AllNBATeamDTO(
            season="2004-05",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1890, full_name="Shawn Marion", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="F", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=1112, full_name="Ben Wallace", position="C", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=2240, full_name="Gilbert Arenas", position="G", team_abbreviation="WAS"),
            ],
        ),
    ],
    "2005-06": [
        AllNBATeamDTO(
            season="2005-06",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="PHO"),
            ],
        ),
        AllNBATeamDTO(
            season="2005-06",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1882, full_name="Elton Brand", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=1112, full_name="Ben Wallace", position="C", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=1497, full_name="Chauncey Billups", position="G", team_abbreviation="DET"),
            ],
        ),
        AllNBATeamDTO(
            season="2005-06",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1890, full_name="Shawn Marion", position="F", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=2546, full_name="Carmelo Anthony", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=2397, full_name="Yao Ming", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=947, full_name="Allen Iverson", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=2240, full_name="Gilbert Arenas", position="G", team_abbreviation="WAS"),
            ],
        ),
    ],
    "2006-07": [
        AllNBATeamDTO(
            season="2006-07",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=2405, full_name="Amar'e Stoudemire", position="C", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
            ],
        ),
        AllNBATeamDTO(
            season="2006-07",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=2547, full_name="Chris Bosh", position="F", team_abbreviation="TOR"),
                AllNBAPlayerDTO(player_id=2397, full_name="Yao Ming", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=2240, full_name="Gilbert Arenas", position="G", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="G", team_abbreviation="HOU"),
            ],
        ),
        AllNBATeamDTO(
            season="2006-07",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=2546, full_name="Carmelo Anthony", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=1497, full_name="Chauncey Billups", position="G", team_abbreviation="DET"),
            ],
        ),
    ],
    "2007-08": [
        AllNBATeamDTO(
            season="2007-08",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=708, full_name="Kevin Garnett", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="NOH"),
            ],
        ),
        AllNBATeamDTO(
            season="2007-08",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=2405, full_name="Amar'e Stoudemire", position="C", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="PHO"),
                AllNBAPlayerDTO(player_id=101114, full_name="Deron Williams", position="G", team_abbreviation="UTA"),
            ],
        ),
        AllNBATeamDTO(
            season="2007-08",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=2430, full_name="Carlos Boozer", position="F", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1718, full_name="Paul Pierce", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=2397, full_name="Yao Ming", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=1503, full_name="Tracy McGrady", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=1938, full_name="Manu Ginobili", position="G", team_abbreviation="SAS"),
            ],
        ),
    ],
    "2008-09": [
        AllNBATeamDTO(
            season="2008-09",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
            ],
        ),
        AllNBATeamDTO(
            season="2008-09",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=1718, full_name="Paul Pierce", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=2397, full_name="Yao Ming", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="NOH"),
                AllNBAPlayerDTO(player_id=200750, full_name="Brandon Roy", position="G", team_abbreviation="POR"),
            ],
        ),
        AllNBATeamDTO(
            season="2008-09",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=2546, full_name="Carmelo Anthony", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=2200, full_name="Pau Gasol", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=406, full_name="Shaquille O'Neal", position="C", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=1497, full_name="Chauncey Billups", position="G", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=2225, full_name="Tony Parker", position="G", team_abbreviation="SAS"),
            ],
        ),
    ],
    "2009-10": [
        AllNBATeamDTO(
            season="2009-10",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
            ],
        ),
        AllNBATeamDTO(
            season="2009-10",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=2546, full_name="Carmelo Anthony", position="F", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=2405, full_name="Amar'e Stoudemire", position="C", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=959, full_name="Steve Nash", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=101114, full_name="Deron Williams", position="G", team_abbreviation="UTA"),
            ],
        ),
        AllNBATeamDTO(
            season="2009-10",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=2200, full_name="Pau Gasol", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=101106, full_name="Andrew Bogut", position="C", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=2207, full_name="Joe Johnson", position="G", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=200750, full_name="Brandon Roy", position="G", team_abbreviation="POR"),
            ],
        ),
    ],
    "2010-11": [
        AllNBATeamDTO(
            season="2010-11",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=201565, full_name="Derrick Rose", position="G", team_abbreviation="CHI"),
            ],
        ),
        AllNBATeamDTO(
            season="2010-11",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=2200, full_name="Pau Gasol", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=2405, full_name="Amar'e Stoudemire", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
            ],
        ),
        AllNBATeamDTO(
            season="2010-11",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=200746, full_name="LaMarcus Aldridge", position="F", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=2216, full_name="Zach Randolph", position="F", team_abbreviation="MEM"),
                AllNBAPlayerDTO(player_id=201143, full_name="Al Horford", position="C", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=1938, full_name="Manu Ginobili", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="NOH"),
            ],
        ),
    ],
    "2011-12": [
        AllNBATeamDTO(
            season="2011-12",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="ORL"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="LAC"),
            ],
        ),
        AllNBATeamDTO(
            season="2011-12",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201567, full_name="Kevin Love", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=201933, full_name="Blake Griffin", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=101115, full_name="Andrew Bynum", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=2225, full_name="Tony Parker", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
            ],
        ),
        AllNBATeamDTO(
            season="2011-12",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=2546, full_name="Carmelo Anthony", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=1717, full_name="Dirk Nowitzki", position="F", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=2199, full_name="Tyson Chandler", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=200765, full_name="Rajon Rondo", position="G", team_abbreviation="BOS"),
            ],
        ),
    ],
    "2012-13": [
        AllNBATeamDTO(
            season="2012-13",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="C", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=977, full_name="Kobe Bryant", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="LAC"),
            ],
        ),
        AllNBATeamDTO(
            season="2012-13",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=2546, full_name="Carmelo Anthony", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=201933, full_name="Blake Griffin", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=201188, full_name="Marc Gasol", position="C", team_abbreviation="MEM"),
                AllNBAPlayerDTO(player_id=2225, full_name="Tony Parker", position="G", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
            ],
        ),
        AllNBATeamDTO(
            season="2012-13",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=101135, full_name="David Lee", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=202331, full_name="Paul George", position="F", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=2548, full_name="Dwyane Wade", position="G", team_abbreviation="MIA"),
            ],
        ),
    ],
    "2013-14": [
        AllNBATeamDTO(
            season="2013-14",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=201149, full_name="Joakim Noah", position="C", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="LAC"),
            ],
        ),
        AllNBATeamDTO(
            season="2013-14",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201933, full_name="Blake Griffin", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=201567, full_name="Kevin Love", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=2730, full_name="Dwight Howard", position="C", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=2225, full_name="Tony Parker", position="G", team_abbreviation="SAS"),
            ],
        ),
        AllNBATeamDTO(
            season="2013-14",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=202331, full_name="Paul George", position="F", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=200746, full_name="LaMarcus Aldridge", position="F", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=2744, full_name="Al Jefferson", position="C", team_abbreviation="CHA"),
                AllNBAPlayerDTO(player_id=201609, full_name="Goran Dragic", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
            ],
        ),
    ],
    "2014-15": [
        AllNBATeamDTO(
            season="2014-15",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="F", team_abbreviation="NOP"),
                AllNBAPlayerDTO(player_id=201188, full_name="Marc Gasol", position="C", team_abbreviation="MEM"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
            ],
        ),
        AllNBATeamDTO(
            season="2014-15",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=200746, full_name="LaMarcus Aldridge", position="F", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=202326, full_name="DeMarcus Cousins", position="C", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=2200, full_name="Pau Gasol", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="LAC"),
            ],
        ),
        AllNBATeamDTO(
            season="2014-15",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=201933, full_name="Blake Griffin", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=1495, full_name="Tim Duncan", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=201599, full_name="DeAndre Jordan", position="C", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=202691, full_name="Klay Thompson", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=202681, full_name="Kyrie Irving", position="G", team_abbreviation="CLE"),
            ],
        ),
    ],
    "2015-16": [
        AllNBATeamDTO(
            season="2015-16",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=201599, full_name="DeAndre Jordan", position="C", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
            ],
        ),
        AllNBATeamDTO(
            season="2015-16",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=203110, full_name="Draymond Green", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=202326, full_name="DeMarcus Cousins", position="C", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
            ],
        ),
        AllNBATeamDTO(
            season="2015-16",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=202331, full_name="Paul George", position="F", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=200746, full_name="LaMarcus Aldridge", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=203083, full_name="Andre Drummond", position="C", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=202691, full_name="Klay Thompson", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=200768, full_name="Kyle Lowry", position="G", team_abbreviation="TOR"),
            ],
        ),
    ],
    "2016-17": [
        AllNBATeamDTO(
            season="2016-17",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="C", team_abbreviation="NOP"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
            ],
        ),
        AllNBATeamDTO(
            season="2016-17",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=203497, full_name="Rudy Gobert", position="C", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=202738, full_name="Isaiah Thomas", position="G", team_abbreviation="BOS"),
            ],
        ),
        AllNBATeamDTO(
            season="2016-17",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=202710, full_name="Jimmy Butler III", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=203110, full_name="Draymond Green", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=201599, full_name="DeAndre Jordan", position="C", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=202322, full_name="John Wall", position="G", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=201942, full_name="DeMar DeRozan", position="G", team_abbreviation="TOR"),
            ],
        ),
    ],
    "2017-18": [
        AllNBATeamDTO(
            season="2017-18",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="C", team_abbreviation="NOP"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
            ],
        ),
        AllNBATeamDTO(
            season="2017-18",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=200746, full_name="LaMarcus Aldridge", position="F", team_abbreviation="SAS"),
                AllNBAPlayerDTO(player_id=203954, full_name="Joel Embiid", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=201942, full_name="DeMar DeRozan", position="G", team_abbreviation="TOR"),
            ],
        ),
        AllNBATeamDTO(
            season="2017-18",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=202710, full_name="Jimmy Butler III", position="F", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=202331, full_name="Paul George", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1626157, full_name="Karl-Anthony Towns", position="C", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=203506, full_name="Victor Oladipo", position="G", team_abbreviation="IND"),
            ],
        ),
    ],
    "2018-19": [
        AllNBATeamDTO(
            season="2018-19",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=202331, full_name="Paul George", position="F", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokić", position="C", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
            ],
        ),
        AllNBATeamDTO(
            season="2018-19",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="TOR"),
                AllNBAPlayerDTO(player_id=203954, full_name="Joel Embiid", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=202681, full_name="Kyrie Irving", position="G", team_abbreviation="BOS"),
            ],
        ),
        AllNBATeamDTO(
            season="2018-19",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=201933, full_name="Blake Griffin", position="F", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=203497, full_name="Rudy Gobert", position="C", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=202689, full_name="Kemba Walker", position="G", team_abbreviation="CHA"),
            ],
        ),
    ],
    "2019-20": [
        AllNBATeamDTO(
            season="2019-20",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=203076, full_name="Anthony Davis", position="C", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="HOU"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Dončić", position="G", team_abbreviation="DAL"),
            ],
        ),
        AllNBATeamDTO(
            season="2019-20",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=1627783, full_name="Pascal Siakam", position="F", team_abbreviation="TOR"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokić", position="C", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="OKC"),
            ],
        ),
        AllNBATeamDTO(
            season="2019-20",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=202710, full_name="Jimmy Butler III", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203497, full_name="Rudy Gobert", position="C", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=1627732, full_name="Ben Simmons", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=201566, full_name="Russell Westbrook", position="G", team_abbreviation="HOU"),
            ],
        ),
    ],
    "2020-21": [
        AllNBATeamDTO(
            season="2020-21",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokić", position="C", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Dončić", position="G", team_abbreviation="DAL"),
            ],
        ),
        AllNBATeamDTO(
            season="2020-21",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=203944, full_name="Julius Randle", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=203954, full_name="Joel Embiid", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="PHX"),
            ],
        ),
        AllNBATeamDTO(
            season="2020-21",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=202710, full_name="Jimmy Butler III", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=202331, full_name="Paul George", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=203497, full_name="Rudy Gobert", position="C", team_abbreviation="UTA"),
                AllNBAPlayerDTO(player_id=203078, full_name="Bradley Beal", position="G", team_abbreviation="WAS"),
                AllNBAPlayerDTO(player_id=202681, full_name="Kyrie Irving", position="G", team_abbreviation="BKN"),
            ],
        ),
    ],
    "2021-22": [
        AllNBATeamDTO(
            season="2021-22",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokić", position="C", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=1626164, full_name="Devin Booker", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Dončić", position="G", team_abbreviation="DAL"),
            ],
        ),
        AllNBATeamDTO(
            season="2021-22",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=201942, full_name="DeMar DeRozan", position="F", team_abbreviation="CHI"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="BKN"),
                AllNBAPlayerDTO(player_id=203954, full_name="Joel Embiid", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=1629630, full_name="Ja Morant", position="G", team_abbreviation="MEM"),
            ],
        ),
        AllNBATeamDTO(
            season="2021-22",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1627783, full_name="Pascal Siakam", position="F", team_abbreviation="TOR"),
                AllNBAPlayerDTO(player_id=1626157, full_name="Karl-Anthony Towns", position="C", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=101108, full_name="Chris Paul", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=1629027, full_name="Trae Young", position="G", team_abbreviation="ATL"),
            ],
        ),
    ],
    "2022-23": [
        AllNBATeamDTO(
            season="2022-23",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203954, full_name="Joel Embiid", position="C", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Dončić", position="G", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", position="G", team_abbreviation="OKC"),
            ],
        ),
        AllNBATeamDTO(
            season="2022-23",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=202710, full_name="Jimmy Butler III", position="F", team_abbreviation="MIA"),
                AllNBAPlayerDTO(player_id=1627759, full_name="Jaylen Brown", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokić", position="C", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=1628378, full_name="Donovan Mitchell", position="G", team_abbreviation="CLE"),
            ],
        ),
        AllNBATeamDTO(
            season="2022-23",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=203944, full_name="Julius Randle", position="F", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=1627734, full_name="Domantas Sabonis", position="C", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=1628368, full_name="De'Aaron Fox", position="G", team_abbreviation="SAC"),
                AllNBAPlayerDTO(player_id=203081, full_name="Damian Lillard", position="G", team_abbreviation="POR"),
            ],
        ),
    ],
"2023-24": [
        AllNBATeamDTO(
            season="2023-24",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Dončić", position="G", team_abbreviation="DAL"),
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokić", position="C", team_abbreviation="DEN"),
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
        AllNBATeamDTO(
            season="2023-24",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1626164, full_name="Devin Booker", position="G", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=1630169, full_name="Tyrese Haliburton", position="G", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1627734, full_name="Domantas Sabonis", position="C", team_abbreviation="SAC"),
            ],
        ),
    ],
    "2024-25": [
        AllNBATeamDTO(
            season="2024-25",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=203507, full_name="Giannis Antetokounmpo", position="F", team_abbreviation="MIL"),
                AllNBAPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokic", position="C", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=1628378, full_name="Donovan Mitchell", position="G", team_abbreviation="CLE"),
                AllNBAPlayerDTO(player_id=1628369, full_name="Jayson Tatum", position="F", team_abbreviation="BOS"),
            ],
        ),
        AllNBATeamDTO(
            season="2024-25",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1628973, full_name="Jalen Brunson", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=201939, full_name="Stephen Curry", position="G", team_abbreviation="GSW"),
                AllNBAPlayerDTO(player_id=1630162, full_name="Anthony Edwards", position="G", team_abbreviation="MIN"),
                AllNBAPlayerDTO(player_id=2544, full_name="LeBron James", position="F", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1630596, full_name="Evan Mobley", position="F/C", team_abbreviation="CLE"),
            ],
        ),
        AllNBATeamDTO(
            season="2024-25",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1630595, full_name="Cade Cunningham", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=1630169, full_name="Tyrese Haliburton", position="G", team_abbreviation="IND"),
                AllNBAPlayerDTO(player_id=201935, full_name="James Harden", position="G", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=1626157, full_name="Karl-Anthony Towns", position="C", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=1631114, full_name="Jalen Williams", position="F", team_abbreviation="OKC"),
            ],
        ),
    ],
    "2025-26": [
        AllNBATeamDTO(
            season="2025-26",
            team_number=1,
            players=[
                AllNBAPlayerDTO(player_id=1630595, full_name="Cade Cunningham", position="G", team_abbreviation="DET"),
                AllNBAPlayerDTO(player_id=1629029, full_name="Luka Doncic", position="G", team_abbreviation="LAL"),
                AllNBAPlayerDTO(player_id=1628983, full_name="Shai Gilgeous-Alexander", position="G", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=203999, full_name="Nikola Jokic", position="C", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=1641705, full_name="Victor Wembanyama", position="F/C", team_abbreviation="SAS"),
            ],
        ),
        AllNBATeamDTO(
            season="2025-26",
            team_number=2,
            players=[
                AllNBAPlayerDTO(player_id=1627759, full_name="Jaylen Brown", position="G/F", team_abbreviation="BOS"),
                AllNBAPlayerDTO(player_id=1628973, full_name="Jalen Brunson", position="G", team_abbreviation="NYK"),
                AllNBAPlayerDTO(player_id=201142, full_name="Kevin Durant", position="F", team_abbreviation="PHX"),
                AllNBAPlayerDTO(player_id=202695, full_name="Kawhi Leonard", position="F", team_abbreviation="LAC"),
                AllNBAPlayerDTO(player_id=1628378, full_name="Donovan Mitchell", position="G", team_abbreviation="CLE"),
            ],
        ),
        AllNBATeamDTO(
            season="2025-26",
            team_number=3,
            players=[
                AllNBAPlayerDTO(player_id=1630178, full_name="Tyrese Maxey", position="G", team_abbreviation="PHI"),
                AllNBAPlayerDTO(player_id=1627750, full_name="Jamal Murray", position="G", team_abbreviation="DEN"),
                AllNBAPlayerDTO(player_id=1630552, full_name="Jalen Johnson", position="F", team_abbreviation="ATL"),
                AllNBAPlayerDTO(player_id=1631096, full_name="Chet Holmgren", position="F/C", team_abbreviation="OKC"),
                AllNBAPlayerDTO(player_id=1631105, full_name="Jalen Duren", position="C", team_abbreviation="DET"),
            ],
        ),
    ],
}

def get_historical_all_nba_roster(season: str) -> list[AllNBATeamDTO]:
    """Retrieve official All-NBA rosters for any historical season."""
    clean = str(season).strip()
    if clean in ALL_NBA_HISTORICAL_ROSTERS:
        return ALL_NBA_HISTORICAL_ROSTERS[clean]
    if clean.isdigit():
        y = int(clean)
        s_id = f"{y-1}-{str(y)[2:]}"
        if s_id in ALL_NBA_HISTORICAL_ROSTERS:
            return ALL_NBA_HISTORICAL_ROSTERS[s_id]

    json_path = DATA_DIR / "all_nba_registry.json"
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if clean in data and data[clean] is not None:
                return [AllNBATeamDTO(**t) for t in data[clean]]
        except Exception as e:
            logger.warning("Error loading ingested All-NBA roster for %s: %s", clean, e)

    return []

