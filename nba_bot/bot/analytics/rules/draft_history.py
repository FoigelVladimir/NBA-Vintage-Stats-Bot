"""Curated historical registry and fallback data for NBA Draft classes."""
import logging
from typing import Optional
from bot.schemas.archive import DraftPickDTO, SeasonDraftDTO

logger = logging.getLogger(__name__)

HISTORICAL_DRAFTS: dict[str, SeasonDraftDTO] = {
    "1984-85": SeasonDraftDTO(
        season="1984-85",
        draft_year=1984,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612745, team_name="Houston Rockets", team_tri="HOU", player_id=165, player_name="Hakeem Olajuwon", organization="Houston"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=76244, player_name="Sam Bowie", organization="Kentucky"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=893, player_name="Michael Jordan", organization="North Carolina"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612742, team_name="Dallas Mavericks", team_tri="DAL", player_id=156, player_name="Sam Perkins", organization="North Carolina"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=788, player_name="Charles Barkley", organization="Auburn"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=78385, player_name="Melvin Turpin", organization="Kentucky"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612759, team_name="San Antonio Spurs", team_tri="SAS", player_id=77983, player_name="Alvin Robertson", organization="Arkansas"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612746, team_name="Los Angeles Clippers", team_tri="LAC", player_id=76840, player_name="Lancaster Gordon", organization="Louisville"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612758, team_name="Sacramento Kings", team_tri="SAC", player_id=146, player_name="Otis Thorpe", organization="Providence"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=78598, player_name="Leon Wood", organization="Cal State Fullerton"),
            DraftPickDTO(overall_pick=11, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=275, player_name="Kevin Willis", organization="Michigan State"),
            DraftPickDTO(overall_pick=12, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=77519, player_name="Tim McCormick", organization="Michigan"),
            DraftPickDTO(overall_pick=13, round_num=1, team_id=1610612756, team_name="Phoenix Suns", team_tri="PHX", player_id=77074, player_name="Jay Humphries", organization="Colorado"),
            DraftPickDTO(overall_pick=14, round_num=1, team_id=1610612746, team_name="Los Angeles Clippers", team_tri="LAC", player_id=76327, player_name="Michael Cage", organization="San Diego State"),
            DraftPickDTO(overall_pick=15, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=78229, player_name="Terence Stansbury", organization="Temple"),
            DraftPickDTO(overall_pick=16, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=304, player_name="John Stockton", organization="Gonzaga"),
            DraftPickDTO(overall_pick=25, round_num=2, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=76620, player_name="Devin Durrant", organization="BYU"),
            DraftPickDTO(overall_pick=47, round_num=2, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=77249, player_name="Jerome Kersey", organization="Longwood"),
        ],
    ),
    "1996-97": SeasonDraftDTO(
        season="1996-97",
        draft_year=1996,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=947, player_name="Allen Iverson", organization="Georgetown"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=948, player_name="Marcus Camby", organization="UMass"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612763, team_name="Vancouver Grizzlies", team_tri="VAN", player_id=949, player_name="Shareef Abdur-Rahim", organization="California"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612749, team_name="Milwaukee Bucks", team_tri="MIL", player_id=950, player_name="Stephon Marbury", organization="Georgia Tech"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612750, team_name="Minnesota Timberwolves", team_tri="MIN", player_id=951, player_name="Ray Allen", organization="UConn"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612738, team_name="Boston Celtics", team_tri="BOS", player_id=952, player_name="Antoine Walker", organization="Kentucky"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612746, team_name="Los Angeles Clippers", team_tri="LAC", player_id=953, player_name="Lorenzen Wright", organization="Memphis"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612751, team_name="New Jersey Nets", team_tri="NJN", player_id=954, player_name="Kerry Kittles", organization="Villanova"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612742, team_name="Dallas Mavericks", team_tri="DAL", player_id=955, player_name="Samaki Walker", organization="Louisville"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=956, player_name="Erick Dampier", organization="Mississippi State"),
            DraftPickDTO(overall_pick=11, round_num=1, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=957, player_name="Todd Fuller", organization="NC State"),
            DraftPickDTO(overall_pick=12, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=958, player_name="Vitaly Potapenko", organization="Wright State"),
            DraftPickDTO(overall_pick=13, round_num=1, team_id=1610612766, team_name="Charlotte Hornets", team_tri="CHH", player_id=977, player_name="Kobe Bryant", organization="Lower Merion HS"),
            DraftPickDTO(overall_pick=14, round_num=1, team_id=1610612758, team_name="Sacramento Kings", team_tri="SAC", player_id=978, player_name="Peja Stojakovic", organization="PAOK (GRE)"),
            DraftPickDTO(overall_pick=15, round_num=1, team_id=1610612756, team_name="Phoenix Suns", team_tri="PHX", player_id=959, player_name="Steve Nash", organization="Santa Clara"),
            DraftPickDTO(overall_pick=17, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=979, player_name="Jermaine O'Neal", organization="Eau Claire HS"),
            DraftPickDTO(overall_pick=20, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=963, player_name="Zydrunas Ilgauskas", organization="Atletas (LTU)"),
            DraftPickDTO(overall_pick=24, round_num=1, team_id=1610612747, team_name="Los Angeles Lakers", team_tri="LAL", player_id=967, player_name="Derek Fisher", organization="Little Rock"),
            DraftPickDTO(overall_pick=37, round_num=2, team_id=1610612743, team_name="Denver Nuggets", team_tri="DEN", player_id=983, player_name="Jeff McInnis", organization="North Carolina"),
            DraftPickDTO(overall_pick=44, round_num=2, team_id=1610612766, team_name="Charlotte Hornets", team_tri="CHH", player_id=990, player_name="Malik Rose", organization="Drexel"),
        ],
    ),
    "2003-04": SeasonDraftDTO(
        season="2003-04",
        draft_year=2003,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=2544, player_name="LeBron James", organization="St. Vincent-St. Mary HS"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612765, team_name="Detroit Pistons", team_tri="DET", player_id=2545, player_name="Darko Milicic", organization="Hemofarm (SRB)"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612743, team_name="Denver Nuggets", team_tri="DEN", player_id=2546, player_name="Carmelo Anthony", organization="Syracuse"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=2547, player_name="Chris Bosh", organization="Georgia Tech"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612748, team_name="Miami Heat", team_tri="MIA", player_id=2548, player_name="Dwyane Wade", organization="Marquette"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612746, team_name="Los Angeles Clippers", team_tri="LAC", player_id=2549, player_name="Chris Kaman", organization="Central Michigan"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=2550, player_name="Kirk Hinrich", organization="Kansas"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612749, team_name="Milwaukee Bucks", team_tri="MIL", player_id=2551, player_name="T.J. Ford", organization="Texas"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612752, team_name="New York Knicks", team_tri="NYK", player_id=2552, player_name="Mike Sweetney", organization="Georgetown"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612764, team_name="Washington Wizards", team_tri="WAS", player_id=2553, player_name="Jarvis Hayes", organization="Georgia"),
            DraftPickDTO(overall_pick=11, round_num=1, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=2554, player_name="Mickael Pietrus", organization="Pau-Orthez (FRA)"),
            DraftPickDTO(overall_pick=12, round_num=1, team_id=1610612760, team_name="Seattle SuperSonics", team_tri="SEA", player_id=2555, player_name="Nick Collison", organization="Kansas"),
            DraftPickDTO(overall_pick=13, round_num=1, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=2556, player_name="Marcus Banks", organization="UNLV"),
            DraftPickDTO(overall_pick=14, round_num=1, team_id=1610612760, team_name="Seattle SuperSonics", team_tri="SEA", player_id=2557, player_name="Luke Ridnour", organization="Oregon"),
            DraftPickDTO(overall_pick=18, round_num=1, team_id=1610612740, team_name="New Orleans Hornets", team_tri="NOH", player_id=2561, player_name="David West", organization="Xavier"),
            DraftPickDTO(overall_pick=21, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=2564, player_name="Boris Diaw", organization="Pau-Orthez (FRA)"),
            DraftPickDTO(overall_pick=29, round_num=1, team_id=1610612742, team_name="Dallas Mavericks", team_tri="DAL", player_id=2572, player_name="Josh Howard", organization="Wake Forest"),
            DraftPickDTO(overall_pick=47, round_num=2, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=2590, player_name="Mo Williams", organization="Alabama"),
            DraftPickDTO(overall_pick=51, round_num=2, team_id=1610612751, team_name="New Jersey Nets", team_tri="NJN", player_id=2594, player_name="Kyle Korver", organization="Creighton"),
        ],
    ),
    "2024-25": SeasonDraftDTO(
        season="2024-25",
        draft_year=2024,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=1642258, player_name="Zaccharie Risacher", organization="JL Bourg (FRA)"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612764, team_name="Washington Wizards", team_tri="WAS", player_id=1642259, player_name="Alex Sarr", organization="Perth Wildcats (AUS)"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612745, team_name="Houston Rockets", team_tri="HOU", player_id=1642263, player_name="Reed Sheppard", organization="Kentucky"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612759, team_name="San Antonio Spurs", team_tri="SAS", player_id=1642264, player_name="Stephon Castle", organization="UConn"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=1641824, player_name="Matas Buzelis", organization="G League Ignite"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612766, team_name="Charlotte Hornets", team_tri="CHA", player_id=1642260, player_name="Tidjane Salaun", organization="Cholet (FRA)"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=1642270, player_name="Donovan Clingan", organization="UConn"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612750, team_name="Minnesota Timberwolves", team_tri="MIN", player_id=1642265, player_name="Rob Dillingham", organization="Kentucky"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=1641744, player_name="Zach Edey", organization="Purdue"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=1642266, player_name="Cody Williams", organization="Colorado"),
            DraftPickDTO(overall_pick=11, round_num=1, team_id=1610612765, team_name="Detroit Pistons", team_tri="DET", player_id=1641842, player_name="Ronald Holland II", organization="G League Ignite"),
            DraftPickDTO(overall_pick=12, round_num=1, team_id=1610612760, team_name="Oklahoma City Thunder", team_tri="OKC", player_id=1642268, player_name="Nikola Topic", organization="Mega Basket (SRB)"),
            DraftPickDTO(overall_pick=13, round_num=1, team_id=1610612758, team_name="Sacramento Kings", team_tri="SAC", player_id=1642267, player_name="Devin Carter", organization="Providence"),
            DraftPickDTO(overall_pick=14, round_num=1, team_id=1610612764, team_name="Washington Wizards", team_tri="WAS", player_id=1642269, player_name="Bub Carrington", organization="Pittsburgh"),
            DraftPickDTO(overall_pick=15, round_num=1, team_id=1610612748, team_name="Miami Heat", team_tri="MIA", player_id=1642276, player_name="Kel'el Ware", organization="Indiana"),
            DraftPickDTO(overall_pick=16, round_num=1, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=1642272, player_name="Jared McCain", organization="Duke"),
            DraftPickDTO(overall_pick=17, round_num=1, team_id=1610612747, team_name="Los Angeles Lakers", team_tri="LAL", player_id=1642261, player_name="Dalton Knecht", organization="Tennessee"),
            DraftPickDTO(overall_pick=18, round_num=1, team_id=1610612753, team_name="Orlando Magic", team_tri="ORL", player_id=1642280, player_name="Tristan da Silva", organization="Colorado"),
            DraftPickDTO(overall_pick=19, round_num=1, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=1642271, player_name="Ja'Kobe Walter", organization="Baylor"),
            DraftPickDTO(overall_pick=20, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=1642281, player_name="Jaylon Tyson", organization="California"),
            DraftPickDTO(overall_pick=31, round_num=2, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=1642367, player_name="Jonathan Mogbo", organization="San Francisco"),
            DraftPickDTO(overall_pick=39, round_num=2, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=1642377, player_name="Jaylen Wells", organization="Washington State"),
            DraftPickDTO(overall_pick=55, round_num=2, team_id=1610612747, team_name="Los Angeles Lakers", team_tri="LAL", player_id=1642355, player_name="Bronny James", organization="USC"),
        ],
    ),
    "2025-26": SeasonDraftDTO(
        season="2025-26",
        draft_year=2025,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612742, team_name="Dallas Mavericks", team_tri="DAL", player_id=1642843, player_name="Cooper Flagg", organization="Duke"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612759, team_name="San Antonio Spurs", team_tri="SAS", player_id=1642844, player_name="Dylan Harper", organization="Rutgers"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=1642845, player_name="V.J. Edgecombe", organization="Baylor"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612766, team_name="Charlotte Hornets", team_tri="CHA", player_id=1642851, player_name="Kon Knueppel", organization="Duke"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=1642907, player_name="Cedric Coward", organization="Eastern Washington"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=1642846, player_name="Ace Bailey", organization="Rutgers"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612764, team_name="Washington Wizards", team_tri="WAS", player_id=1642847, player_name="Tre Johnson", organization="Texas"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612751, team_name="Brooklyn Nets", team_tri="BKN", player_id=1642848, player_name="Drake Powell", organization="North Carolina"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612765, team_name="Detroit Pistons", team_tri="DET", player_id=1642849, player_name="Nolan Traore", organization="Saint-Quentin (FRA)"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=1642850, player_name="Egor Demin", organization="BYU"),
            DraftPickDTO(overall_pick=31, round_num=2, team_id=1610612750, team_name="Minnesota Timberwolves", team_tri="MIN", player_id=1642852, player_name="Karter Knox", organization="Arkansas"),
            DraftPickDTO(overall_pick=32, round_num=2, team_id=1610612758, team_name="Sacramento Kings", team_tri="SAC", player_id=1642853, player_name="Boogie Fland", organization="Arkansas"),
        ],
    ),
}

# Aliases for 4-digit draft years
for s_id, draft_dto in list(HISTORICAL_DRAFTS.items()):
    year_str = str(draft_dto.draft_year)
    HISTORICAL_DRAFTS[year_str] = draft_dto


def get_historical_draft(season_or_year: str) -> Optional[SeasonDraftDTO]:
    """Retrieve historical NBA Draft selections for a given season or calendar year."""
    clean = str(season_or_year).strip()
    if clean in HISTORICAL_DRAFTS:
        return HISTORICAL_DRAFTS[clean]
    
    # Try year translation
    if clean.isdigit():
        y = int(clean)
        s_id = f"{y}-{str(y+1)[2:]}"
        if s_id in HISTORICAL_DRAFTS:
            return HISTORICAL_DRAFTS[s_id]
    elif "-" in clean:
        y = int(clean.split("-")[0])
        if str(y) in HISTORICAL_DRAFTS:
            return HISTORICAL_DRAFTS[str(y)]

    return None
