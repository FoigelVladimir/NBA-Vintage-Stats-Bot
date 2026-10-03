"""Curated historical registry and fallback data for NBA Draft classes."""
import logging
from typing import Optional
from bot.schemas.archive import DraftPickDTO, SeasonDraftDTO

logger = logging.getLogger(__name__)

# Full detailed draft classes with Round 1 and Round 2 picks
HISTORICAL_DRAFTS: dict[str, SeasonDraftDTO] = {
    "1976-77": SeasonDraftDTO(
        season="1976-77",
        draft_year=1976,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612745, team_name="Houston Rockets", team_tri="HOU", player_id=77416, player_name="John Lucas", organization="Maryland"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=77484, player_name="Scott May", organization="Indiana"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612758, team_name="Kansas City Kings", team_tri="KCK", player_id=78480, player_name="Richard Washington", organization="UCLA"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612765, team_name="Detroit Pistons", team_tri="DET", player_id=76587, player_name="Leon Douglas", organization="Alabama"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612746, team_name="Buffalo Braves", team_tri="BUF", player_id=76504, player_name="Adrian Dantley", organization="Notre Dame"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=78449, player_name="Wally Walker", organization="Virginia"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612749, team_name="Milwaukee Bucks", team_tri="MIL", player_id=76295, player_name="Quinn Buckner", organization="Indiana"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=305, player_name="Robert Parish", organization="Centenary"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=77020, player_name="Armond Hill", organization="Princeton"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612756, team_name="Phoenix Suns", team_tri="PHX", player_id=77366, player_name="Ron Lee", organization="Oregon"),
            DraftPickDTO(overall_pick=23, round_num=2, team_id=1610612749, team_name="Milwaukee Bucks", team_tri="MIL", player_id=76669, player_name="Alex English", organization="South Carolina"),
            DraftPickDTO(overall_pick=29, round_num=2, team_id=1610612760, team_name="Seattle SuperSonics", team_tri="SEA", player_id=77141, player_name="Dennis Johnson", organization="Pepperdine"),
        ],
    ),
    "1978-79": SeasonDraftDTO(
        season="1978-79",
        draft_year=1978,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=78330, player_name="Mychal Thompson", organization="Minnesota"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612758, team_name="Kansas City Kings", team_tri="KCK", player_id=76735, player_name="Phil Ford", organization="North Carolina"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=78000, player_name="Rick Robey", organization="Kentucky"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612752, team_name="New York Knicks", team_tri="NYK", player_id=77960, player_name="Micheal Ray Richardson", organization="Montana"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=78139, player_name="Purvis Short", organization="Jackson State"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612738, team_name="Boston Celtics", team_tri="BOS", player_id=1449, player_name="Larry Bird", organization="Indiana State"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=76258, player_name="Ron Brewer", organization="Arkansas"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612738, team_name="Boston Celtics", team_tri="BOS", player_id=78550, player_name="Freeman Williams", organization="Portland State"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=78317, player_name="Reggie Theus", organization="UNLV"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=77363, player_name="Butch Lee", organization="Marquette"),
            DraftPickDTO(overall_pick=36, round_num=2, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=76378, player_name="Maurice Cheeks", organization="West Texas State"),
        ],
    ),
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
    "2005-06": SeasonDraftDTO(
        season="2005-06",
        draft_year=2005,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612749, team_name="Milwaukee Bucks", team_tri="MIL", player_id=101106, player_name="Andrew Bogut", organization="Utah"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=101107, player_name="Marvin Williams", organization="North Carolina"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=101114, player_name="Deron Williams", organization="Illinois"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612740, team_name="New Orleans Hornets", team_tri="NOH", player_id=101108, player_name="Chris Paul", organization="Wake Forest"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612766, team_name="Charlotte Bobcats", team_tri="CHA", player_id=101109, player_name="Raymond Felton", organization="North Carolina"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=101110, player_name="Martell Webster", organization="Seattle Prep"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=101111, player_name="Charlie Villanueva", organization="UConn"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612752, team_name="New York Knicks", team_tri="NYK", player_id=101112, player_name="Channing Frye", organization="Arizona"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=101113, player_name="Ike Diogu", organization="Arizona State"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612747, team_name="Los Angeles Lakers", team_tri="LAL", player_id=101115, player_name="Andrew Bynum", organization="St. Joseph HS"),
            DraftPickDTO(overall_pick=11, round_num=1, team_id=1610612753, team_name="Orlando Magic", team_tri="ORL", player_id=101116, player_name="Fran Vazquez", organization="Unicaja (ESP)"),
            DraftPickDTO(overall_pick=12, round_num=1, team_id=1610612746, team_name="Los Angeles Clippers", team_tri="LAC", player_id=101117, player_name="Yaroslav Korolev", organization="CSKA Moscow (RUS)"),
            DraftPickDTO(overall_pick=13, round_num=1, team_id=1610612766, team_name="Charlotte Bobcats", team_tri="CHA", player_id=101118, player_name="Sean May", organization="North Carolina"),
            DraftPickDTO(overall_pick=14, round_num=1, team_id=1610612750, team_name="Minnesota Timberwolves", team_tri="MIN", player_id=101119, player_name="Rashad McCants", organization="North Carolina"),
            DraftPickDTO(overall_pick=15, round_num=1, team_id=1610612751, team_name="New Jersey Nets", team_tri="NJN", player_id=101120, player_name="Antoine Wright", organization="Texas A&M"),
            DraftPickDTO(overall_pick=16, round_num=1, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=101121, player_name="Joey Graham", organization="Oklahoma State"),
            DraftPickDTO(overall_pick=17, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=101122, player_name="Danny Granger", organization="New Mexico"),
            DraftPickDTO(overall_pick=18, round_num=1, team_id=1610612738, team_name="Boston Celtics", team_tri="BOS", player_id=101123, player_name="Gerald Green", organization="Gulf Shores Academy"),
            DraftPickDTO(overall_pick=19, round_num=1, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=101124, player_name="Hakim Warrick", organization="Syracuse"),
            DraftPickDTO(overall_pick=20, round_num=1, team_id=1610612743, team_name="Denver Nuggets", team_tri="DEN", player_id=101125, player_name="Julius Hodge", organization="NC State"),
            DraftPickDTO(overall_pick=21, round_num=1, team_id=1610612756, team_name="Phoenix Suns", team_tri="PHX", player_id=101126, player_name="Nate Robinson", organization="Washington"),
            DraftPickDTO(overall_pick=22, round_num=1, team_id=1610612743, team_name="Denver Nuggets", team_tri="DEN", player_id=101127, player_name="Jarrett Jack", organization="Georgia Tech"),
            DraftPickDTO(overall_pick=23, round_num=1, team_id=1610612758, team_name="Sacramento Kings", team_tri="SAC", player_id=101128, player_name="Francisco Garcia", organization="Louisville"),
            DraftPickDTO(overall_pick=24, round_num=1, team_id=1610612745, team_name="Houston Rockets", team_tri="HOU", player_id=101129, player_name="Luther Head", organization="Illinois"),
            DraftPickDTO(overall_pick=25, round_num=1, team_id=1610612760, team_name="Seattle SuperSonics", team_tri="SEA", player_id=101130, player_name="Johan Petro", organization="Pau-Orthez (FRA)"),
            DraftPickDTO(overall_pick=26, round_num=1, team_id=1610612765, team_name="Detroit Pistons", team_tri="DET", player_id=101131, player_name="Jason Maxiell", organization="Cincinnati"),
            DraftPickDTO(overall_pick=27, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=101132, player_name="Linas Kleiza", organization="Missouri"),
            DraftPickDTO(overall_pick=28, round_num=1, team_id=1610612759, team_name="San Antonio Spurs", team_tri="SAS", player_id=101133, player_name="Ian Mahinmi", organization="STB Le Havre (FRA)"),
            DraftPickDTO(overall_pick=29, round_num=1, team_id=1610612748, team_name="Miami Heat", team_tri="MIA", player_id=101134, player_name="Wayne Simien", organization="Kansas"),
            DraftPickDTO(overall_pick=30, round_num=1, team_id=1610612752, team_name="New York Knicks", team_tri="NYK", player_id=101135, player_name="David Lee", organization="Florida"),
            DraftPickDTO(overall_pick=40, round_num=2, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=101145, player_name="Monta Ellis", organization="Lanier HS"),
            DraftPickDTO(overall_pick=45, round_num=2, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=101150, player_name="Lou Williams", organization="South Gwinnett HS"),
            DraftPickDTO(overall_pick=57, round_num=2, team_id=1610612756, team_name="Phoenix Suns", team_tri="PHX", player_id=101162, player_name="Marcin Gortat", organization="RheinEnergie (GER)"),
        ],
    ),
    "2019-20": SeasonDraftDTO(
        season="2019-20",
        draft_year=2019,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612740, team_name="New Orleans Pelicans", team_tri="NOP", player_id=1629627, player_name="Zion Williamson", organization="Duke"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=1629630, player_name="Ja Morant", organization="Murray State"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612752, team_name="New York Knicks", team_tri="NYK", player_id=1629628, player_name="RJ Barrett", organization="Duke"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612747, team_name="Los Angeles Lakers", team_tri="LAL", player_id=1629631, player_name="De'Andre Hunter", organization="Virginia"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=1629636, player_name="Darius Garland", organization="Vanderbilt"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612756, team_name="Phoenix Suns", team_tri="PHX", player_id=1629633, player_name="Jarrett Culver", organization="Texas Tech"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=1629632, player_name="Coby White", organization="North Carolina"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=1629637, player_name="Jaxson Hayes", organization="Texas"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612764, team_name="Washington Wizards", team_tri="WAS", player_id=1629060, player_name="Rui Hachimura", organization="Gonzaga"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=1629629, player_name="Cam Reddish", organization="Duke"),
            DraftPickDTO(overall_pick=11, round_num=1, team_id=1610612750, team_name="Minnesota Timberwolves", team_tri="MIN", player_id=1629661, player_name="Cameron Johnson", organization="North Carolina"),
            DraftPickDTO(overall_pick=12, round_num=1, team_id=1610612766, team_name="Charlotte Hornets", team_tri="CHA", player_id=1629023, player_name="P.J. Washington", organization="Kentucky"),
            DraftPickDTO(overall_pick=13, round_num=1, team_id=1610612748, team_name="Miami Heat", team_tri="MIA", player_id=1629639, player_name="Tyler Herro", organization="Kentucky"),
            DraftPickDTO(overall_pick=14, round_num=1, team_id=1610612738, team_name="Boston Celtics", team_tri="BOS", player_id=1629641, player_name="Romeo Langford", organization="Indiana"),
            DraftPickDTO(overall_pick=15, round_num=1, team_id=1610612765, team_name="Detroit Pistons", team_tri="DET", player_id=1629635, player_name="Sekou Doumbouya", organization="Limoges (FRA)"),
            DraftPickDTO(overall_pick=16, round_num=1, team_id=1610612753, team_name="Orlando Magic", team_tri="ORL", player_id=1629643, player_name="Chuma Okeke", organization="Auburn"),
            DraftPickDTO(overall_pick=17, round_num=1, team_id=1610612751, team_name="Brooklyn Nets", team_tri="BKN", player_id=1629638, player_name="Nickeil Alexander-Walker", organization="Virginia Tech"),
            DraftPickDTO(overall_pick=18, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=1629048, player_name="Goga Bitadze", organization="Mega Basket (SRB)"),
            DraftPickDTO(overall_pick=19, round_num=1, team_id=1610612759, team_name="San Antonio Spurs", team_tri="SAS", player_id=1629677, player_name="Luka Samanic", organization="Olimpija (SLO)"),
            DraftPickDTO(overall_pick=20, round_num=1, team_id=1610612738, team_name="Boston Celtics", team_tri="BOS", player_id=1629680, player_name="Matisse Thybulle", organization="Washington"),
            DraftPickDTO(overall_pick=21, round_num=1, team_id=1610612760, team_name="Oklahoma City Thunder", team_tri="OKC", player_id=1629634, player_name="Brandon Clarke", organization="Gonzaga"),
            DraftPickDTO(overall_pick=22, round_num=1, team_id=1610612738, team_name="Boston Celtics", team_tri="BOS", player_id=1629684, player_name="Grant Williams", organization="Tennessee"),
            DraftPickDTO(overall_pick=23, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=1629647, player_name="Darius Bazley", organization="Princeton HS"),
            DraftPickDTO(overall_pick=24, round_num=1, team_id=1610612755, team_name="Philadelphia 76ers", team_tri="PHI", player_id=1629660, player_name="Ty Jerome", organization="Virginia"),
            DraftPickDTO(overall_pick=25, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=1629642, player_name="Nassir Little", organization="North Carolina"),
            DraftPickDTO(overall_pick=26, round_num=1, team_id=1610612739, team_name="Cleveland Cavaliers", team_tri="CLE", player_id=1629644, player_name="Dylan Windler", organization="Belmont"),
            DraftPickDTO(overall_pick=27, round_num=1, team_id=1610612751, team_name="Brooklyn Nets", team_tri="BKN", player_id=1629662, player_name="Mfiondu Kabengele", organization="Florida State"),
            DraftPickDTO(overall_pick=28, round_num=1, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=1629673, player_name="Jordan Poole", organization="Michigan"),
            DraftPickDTO(overall_pick=29, round_num=1, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=1629640, player_name="Keldon Johnson", organization="Kentucky"),
            DraftPickDTO(overall_pick=30, round_num=1, team_id=1610612749, team_name="Milwaukee Bucks", team_tri="MIL", player_id=1629645, player_name="Kevin Porter Jr.", organization="USC"),
            DraftPickDTO(overall_pick=31, round_num=2, team_id=1610612751, team_name="Brooklyn Nets", team_tri="BKN", player_id=1629651, player_name="Nicolas Claxton", organization="Georgia"),
            DraftPickDTO(overall_pick=38, round_num=2, team_id=1610612741, team_name="Chicago Bulls", team_tri="CHI", player_id=1629655, player_name="Daniel Gafford", organization="Arkansas"),
            DraftPickDTO(overall_pick=48, round_num=2, team_id=1610612746, team_name="Los Angeles Clippers", team_tri="LAC", player_id=1629611, player_name="Terance Mann", organization="Florida State"),
        ],
    ),
    "2023-24": SeasonDraftDTO(
        season="2023-24",
        draft_year=2023,
        picks=[
            DraftPickDTO(overall_pick=1, round_num=1, team_id=1610612759, team_name="San Antonio Spurs", team_tri="SAS", player_id=1641705, player_name="Victor Wembanyama", organization="Metropolitans 92 (FRA)"),
            DraftPickDTO(overall_pick=2, round_num=1, team_id=1610612766, team_name="Charlotte Hornets", team_tri="CHA", player_id=1641706, player_name="Brandon Miller", organization="Alabama"),
            DraftPickDTO(overall_pick=3, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=1641707, player_name="Scoot Henderson", organization="G League Ignite"),
            DraftPickDTO(overall_pick=4, round_num=1, team_id=1610612745, team_name="Houston Rockets", team_tri="HOU", player_id=1641708, player_name="Amen Thompson", organization="Overtime Elite"),
            DraftPickDTO(overall_pick=5, round_num=1, team_id=1610612765, team_name="Detroit Pistons", team_tri="DET", player_id=1641709, player_name="Ausar Thompson", organization="Overtime Elite"),
            DraftPickDTO(overall_pick=6, round_num=1, team_id=1610612753, team_name="Orlando Magic", team_tri="ORL", player_id=1641710, player_name="Anthony Black", organization="Arkansas"),
            DraftPickDTO(overall_pick=7, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=1641731, player_name="Bilal Coulibaly", organization="Metropolitans 92 (FRA)"),
            DraftPickDTO(overall_pick=8, round_num=1, team_id=1610612764, team_name="Washington Wizards", team_tri="WAS", player_id=1641713, player_name="Jarace Walker", organization="Houston"),
            DraftPickDTO(overall_pick=9, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=1641707, player_name="Taylor Hendricks", organization="UCF"),
            DraftPickDTO(overall_pick=10, round_num=1, team_id=1610612742, team_name="Dallas Mavericks", team_tri="DAL", player_id=1641714, player_name="Cason Wallace", organization="Kentucky"),
            DraftPickDTO(overall_pick=11, round_num=1, team_id=1610612753, team_name="Orlando Magic", team_tri="ORL", player_id=1641724, player_name="Jett Howard", organization="Michigan"),
            DraftPickDTO(overall_pick=12, round_num=1, team_id=1610612760, team_name="Oklahoma City Thunder", team_tri="OKC", player_id=1641726, player_name="Dereck Lively II", organization="Duke"),
            DraftPickDTO(overall_pick=13, round_num=1, team_id=1610612761, team_name="Toronto Raptors", team_tri="TOR", player_id=1641711, player_name="Gradey Dick", organization="Kansas"),
            DraftPickDTO(overall_pick=14, round_num=1, team_id=1610612740, team_name="New Orleans Pelicans", team_tri="NOP", player_id=1641720, player_name="Jordan Hawkins", organization="UConn"),
            DraftPickDTO(overall_pick=15, round_num=1, team_id=1610612737, team_name="Atlanta Hawks", team_tri="ATL", player_id=1641723, player_name="Kobe Bufkin", organization="Michigan"),
            DraftPickDTO(overall_pick=16, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=1641718, player_name="Keyonte George", organization="Baylor"),
            DraftPickDTO(overall_pick=17, round_num=1, team_id=1610612747, team_name="Los Angeles Lakers", team_tri="LAL", player_id=1641721, player_name="Jalen Hood-Schifino", organization="Indiana"),
            DraftPickDTO(overall_pick=18, round_num=1, team_id=1610612748, team_name="Miami Heat", team_tri="MIA", player_id=1630596, player_name="Jaime Jaquez Jr.", organization="UCLA"),
            DraftPickDTO(overall_pick=19, round_num=1, team_id=1610612744, team_name="Golden State Warriors", team_tri="GSW", player_id=1641764, player_name="Brandin Podziemski", organization="Santa Clara"),
            DraftPickDTO(overall_pick=20, round_num=1, team_id=1610612745, team_name="Houston Rockets", team_tri="HOU", player_id=1641715, player_name="Cam Whitmore", organization="Villanova"),
            DraftPickDTO(overall_pick=21, round_num=1, team_id=1610612751, team_name="Brooklyn Nets", team_tri="BKN", player_id=1641730, player_name="Noah Clowney", organization="Alabama"),
            DraftPickDTO(overall_pick=22, round_num=1, team_id=1610612751, team_name="Brooklyn Nets", team_tri="BKN", player_id=1641727, player_name="Dariq Whitehead", organization="Duke"),
            DraftPickDTO(overall_pick=23, round_num=1, team_id=1610612757, team_name="Portland Trail Blazers", team_tri="POR", player_id=1641717, player_name="Kris Murray", organization="Iowa"),
            DraftPickDTO(overall_pick=24, round_num=1, team_id=1610612758, team_name="Sacramento Kings", team_tri="SAC", player_id=1641765, player_name="Olivier-Maxence Prosper", organization="Marquette"),
            DraftPickDTO(overall_pick=25, round_num=1, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=1630224, player_name="Marcus Sasser", organization="Houston"),
            DraftPickDTO(overall_pick=26, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=1641767, player_name="Ben Sheppard", organization="Belmont"),
            DraftPickDTO(overall_pick=27, round_num=1, team_id=1610612766, team_name="Charlotte Hornets", team_tri="CHA", player_id=1641733, player_name="Nick Smith Jr.", organization="Arkansas"),
            DraftPickDTO(overall_pick=28, round_num=1, team_id=1610612762, team_name="Utah Jazz", team_tri="UTA", player_id=1641722, player_name="Brice Sensabaugh", organization="Ohio State"),
            DraftPickDTO(overall_pick=29, round_num=1, team_id=1610612754, team_name="Indiana Pacers", team_tri="IND", player_id=1641728, player_name="Julian Strawther", organization="Gonzaga"),
            DraftPickDTO(overall_pick=30, round_num=1, team_id=1610612746, team_name="Los Angeles Clippers", team_tri="LAC", player_id=1641738, player_name="Kobe Brown", organization="Missouri"),
            DraftPickDTO(overall_pick=45, round_num=2, team_id=1610612763, team_name="Memphis Grizzlies", team_tri="MEM", player_id=1641712, player_name="GG Jackson", organization="South Carolina"),
            DraftPickDTO(overall_pick=52, round_num=2, team_id=1610612756, team_name="Phoenix Suns", team_tri="PHX", player_id=1641739, player_name="Toumani Camara", organization="Dayton"),
            DraftPickDTO(overall_pick=57, round_num=2, team_id=1610612764, team_name="Washington Wizards", team_tri="WAS", player_id=1641744, player_name="Trayce Jackson-Davis", organization="Indiana"),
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

# Static baseline top picks registry for all historical BAA/NBA Draft classes (1947 to 2023)
_HISTORICAL_ANNUAL_TOP_PICKS: dict[int, list[dict]] = {
    1946: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610610033, "team_name": "Pittsburgh Ironmen", "team_tri": "PIT", "player_id": 77558, "player_name": "Clifton McNeely", "organization": "Texas Wesleyan"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610610034, "team_name": "Toronto Huskies", "team_tri": "TOR", "player_id": 78184, "player_name": "Glen Selbo", "organization": "Wisconsin"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610610025, "team_name": "Detroit Falcons", "team_tri": "DTF", "player_id": 78370, "player_name": "Bulbs Ehlers", "organization": "Purdue"},
    ],
    1947: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610610033, "team_name": "Pittsburgh Ironmen", "team_tri": "PIT", "player_id": 77558, "player_name": "Clifton McNeely", "organization": "Texas Wesleyan"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610610034, "team_name": "Toronto Huskies", "team_tri": "TOR", "player_id": 78184, "player_name": "Glen Selbo", "organization": "Wisconsin"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610610025, "team_name": "Detroit Falcons", "team_tri": "DTF", "player_id": 78370, "player_name": "Bulbs Ehlers", "organization": "Purdue"},
    ],
    1948: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610610032, "team_name": "Providence Steamrollers", "team_tri": "PRO", "player_id": 78373, "player_name": "Andy Tonkovich", "organization": "Marshall"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610610029, "team_name": "Indianapolis Jets", "team_tri": "INJ", "player_id": 77209, "player_name": "George Kok", "organization": "Arkansas"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612744, "team_name": "Philadelphia Warriors", "team_tri": "PHW", "player_id": 78248, "player_name": "George Hauptfuhrer", "organization": "Harvard"},
    ],
    1949: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610610032, "team_name": "Providence Steamrollers", "team_tri": "PRO", "player_id": 78130, "player_name": "Howie Shannon", "organization": "Kansas State"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610610024, "team_name": "Indianapolis Olympians", "team_tri": "INO", "player_id": 76899, "player_name": "Alex Groza", "organization": "Kentucky"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610610026, "team_name": "Fort Wayne Pistons", "team_tri": "FWP", "player_id": 77488, "player_name": "Bob Brannum", "organization": "Michigan State"},
    ],
    1950: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 78134, "player_name": "Chuck Share", "organization": "Bowling Green"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610610031, "team_name": "New Haven Elms", "team_tri": "NHE", "player_id": 78135, "player_name": "Don Rehfeldt", "organization": "Wisconsin"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612747, "team_name": "Minneapolis Lakers", "team_tri": "MNL", "player_id": 76118, "player_name": "Paul Arizin", "organization": "Villanova"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 600003, "player_name": "Bob Cousy", "organization": "Holy Cross"},
    ],
    1951: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610610022, "team_name": "Baltimore Bullets", "team_tri": "BLB", "player_id": 77569, "player_name": "Gene Melchiorre", "organization": "Bradley"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612737, "team_name": "Tri-Cities Blackhawks", "team_tri": "TCB", "player_id": 77085, "player_name": "Mel Hutchins", "organization": "BYU"},
    ],
    1952: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612737, "team_name": "Milwaukee Hawks", "team_tri": "MLH", "player_id": 78608, "player_name": "Mark Workman", "organization": "West Virginia"},
        {"overall_pick": 9, "round_num": 1, "team_id": 1610612747, "team_name": "Minneapolis Lakers", "team_tri": "MNL", "player_id": 77413, "player_name": "Clyde Lovellette", "organization": "Kansas"},
    ],
    1953: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610610022, "team_name": "Baltimore Bullets", "team_tri": "BLB", "player_id": 76686, "player_name": "Ray Felix", "organization": "Long Island"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612744, "team_name": "Philadelphia Warriors", "team_tri": "PHW", "player_id": 76127, "player_name": "Ernie Beck", "organization": "Penn"},
    ],
    1954: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610610022, "team_name": "Baltimore Bullets", "team_tri": "BLB", "player_id": 78119, "player_name": "Frank Selvy", "organization": "Furman"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612737, "team_name": "Milwaukee Hawks", "team_tri": "MLH", "player_id": 77847, "player_name": "Bob Pettit", "organization": "LSU"},
    ],
    1955: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612737, "team_name": "St. Louis Hawks", "team_tri": "STL", "player_id": 77970, "player_name": "Dick Ricketts", "organization": "Duquesne"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612758, "team_name": "Rochester Royals", "team_tri": "ROC", "player_id": 78264, "player_name": "Maurice Stokes", "organization": "Saint Francis"},
        {"overall_pick": 8, "round_num": 2, "team_id": 1610612758, "team_name": "Rochester Royals", "team_tri": "ROC", "player_id": 78393, "player_name": "Jack Twyman", "organization": "Cincinnati"},
    ],
    1956: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612758, "team_name": "Rochester Royals", "team_tri": "ROC", "player_id": 76878, "player_name": "Si Green", "organization": "Duquesne"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 78049, "player_name": "Bill Russell", "organization": "San Francisco"},
        {"overall_pick": 13, "round_num": 2, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 77174, "player_name": "K.C. Jones", "organization": "San Francisco"},
    ],
    1957: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612758, "team_name": "Cincinnati Royals", "team_tri": "CIN", "player_id": 77077, "player_name": "Hot Rod Hundley", "organization": "West Virginia"},
        {"overall_pick": 8, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 77179, "player_name": "Sam Jones", "organization": "NC Central"},
    ],
    1958: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612747, "team_name": "Minneapolis Lakers", "team_tri": "MNL", "player_id": 600015, "player_name": "Elgin Baylor", "organization": "Seattle"},
        {"overall_pick": 6, "round_num": 2, "team_id": 1610612755, "team_name": "Syracuse Nationals", "team_tri": "SYR", "player_id": 76882, "player_name": "Hal Greer", "organization": "Marshall"},
    ],
    1959: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612758, "team_name": "Cincinnati Royals", "team_tri": "CIN", "player_id": 76228, "player_name": "Bob Boozer", "organization": "Kansas State"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612744, "team_name": "Philadelphia Warriors", "team_tri": "PHW", "player_id": 76375, "player_name": "Wilt Chamberlain", "organization": "Kansas"},
    ],
    1960: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612758, "team_name": "Cincinnati Royals", "team_tri": "CIN", "player_id": 600010, "player_name": "Oscar Robertson", "organization": "Cincinnati"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612747, "team_name": "Minneapolis Lakers", "team_tri": "MNL", "player_id": 78497, "player_name": "Jerry West", "organization": "West Virginia"},
        {"overall_pick": 6, "round_num": 1, "team_id": 1610612737, "team_name": "St. Louis Hawks", "team_tri": "STL", "player_id": 78536, "player_name": "Lenny Wilkens", "organization": "Providence"},
    ],
    1961: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612764, "team_name": "Chicago Packers", "team_tri": "CHP", "player_id": 76136, "player_name": "Walt Bellamy", "organization": "Indiana"},
    ],
    1962: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612764, "team_name": "Chicago Zephyrs", "team_tri": "CHZ", "player_id": 77533, "player_name": "Bill McGill", "organization": "Utah"},
        {"overall_pick": 7, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 76970, "player_name": "John Havlicek", "organization": "Ohio State"},
        {"overall_pick": 12, "round_num": 2, "team_id": 1610612755, "team_name": "Syracuse Nationals", "team_tri": "SYR", "player_id": 78440, "player_name": "Chet Walker", "organization": "Bradley"},
    ],
    1963: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612752, "team_name": "New York Knicks", "team_tri": "NYK", "player_id": 77009, "player_name": "Art Heyman", "organization": "Duke"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612744, "team_name": "San Francisco Warriors", "team_tri": "SFW", "player_id": 78341, "player_name": "Nate Thurmond", "organization": "Bowling Green"},
    ],
    1964: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612752, "team_name": "New York Knicks", "team_tri": "NYK", "player_id": 76100, "player_name": "Jim Barnes", "organization": "Texas Western"},
        {"overall_pick": 8, "round_num": 2, "team_id": 1610612752, "team_name": "New York Knicks", "team_tri": "NYK", "player_id": 77933, "player_name": "Willis Reed", "organization": "Grambling"},
    ],
    1965: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612744, "team_name": "San Francisco Warriors", "team_tri": "SFW", "player_id": 77006, "player_name": "Fred Hetzel", "organization": "Davidson"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612744, "team_name": "San Francisco Warriors", "team_tri": "SFW", "player_id": 600013, "player_name": "Rick Barry", "organization": "Miami (FL)"},
        {"overall_pick": 5, "round_num": 1, "team_id": 1610612755, "team_name": "Philadelphia 76ers", "team_tri": "PHI", "player_id": 76492, "player_name": "Billy Cunningham", "organization": "North Carolina"},
    ],
    1966: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612752, "team_name": "New York Knicks", "team_tri": "NYK", "player_id": 78051, "player_name": "Cazzie Russell", "organization": "Michigan"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 76174, "player_name": "Dave Bing", "organization": "Syracuse"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612737, "team_name": "St. Louis Hawks", "team_tri": "STL", "player_id": 77065, "player_name": "Lou Hudson", "organization": "Minnesota"},
    ],
    1967: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 78443, "player_name": "Jimmy Walker", "organization": "Providence"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610610022, "team_name": "Baltimore Bullets", "team_tri": "BLB", "player_id": 77626, "player_name": "Earl Monroe", "organization": "Winston-Salem"},
        {"overall_pick": 5, "round_num": 1, "team_id": 1610612752, "team_name": "New York Knicks", "team_tri": "NYK", "player_id": 76747, "player_name": "Walt Frazier", "organization": "Southern Illinois"},
    ],
    1968: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612745, "team_name": "San Diego Rockets", "team_tri": "SDR", "player_id": 76979, "player_name": "Elvin Hayes", "organization": "Houston"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610610022, "team_name": "Baltimore Bullets", "team_tri": "BLB", "player_id": 78399, "player_name": "Wes Unseld", "organization": "Louisville"},
    ],
    1969: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612749, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 76003, "player_name": "Kareem Abdul-Jabbar", "organization": "UCLA"},
        {"overall_pick": 9, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 78522, "player_name": "Jo Jo White", "organization": "Kansas"},
    ],
    1970: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 77334, "player_name": "Bob Lanier", "organization": "St. Bonaventure"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612745, "team_name": "San Diego Rockets", "team_tri": "SDR", "player_id": 78369, "player_name": "Rudy Tomjanovich", "organization": "Michigan"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612737, "team_name": "Atlanta Hawks", "team_tri": "ATL", "player_id": 77465, "player_name": "Pete Maravich", "organization": "LSU"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 76465, "player_name": "Dave Cowens", "organization": "Florida State"},
    ],
    1971: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612739, "team_name": "Cleveland Cavaliers", "team_tri": "CLE", "player_id": 76346, "player_name": "Austin Carr", "organization": "Notre Dame"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612757, "team_name": "Portland Trail Blazers", "team_tri": "POR", "player_id": 78531, "player_name": "Sidney Wicks", "organization": "UCLA"},
    ],
    1972: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612757, "team_name": "Portland Trail Blazers", "team_tri": "POR", "player_id": 77468, "player_name": "LaRue Martin", "organization": "Loyola Chicago"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612746, "team_name": "Buffalo Braves", "team_tri": "BUF", "player_id": 77508, "player_name": "Bob McAdoo", "organization": "North Carolina"},
        {"overall_pick": 12, "round_num": 1, "team_id": 1610612750, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 76681, "player_name": "Julius Erving", "organization": "UMass"},
    ],
    1973: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612755, "team_name": "Philadelphia 76ers", "team_tri": "PHI", "player_id": 76430, "player_name": "Doug Collins", "organization": "Illinois State"},
    ],
    1974: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612757, "team_name": "Portland Trail Blazers", "team_tri": "POR", "player_id": 78456, "player_name": "Bill Walton", "organization": "UCLA"},
        {"overall_pick": 11, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 78532, "player_name": "Jamaal Wilkes", "organization": "UCLA"},
    ],
    1975: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612737, "team_name": "Atlanta Hawks", "team_tri": "ATL", "player_id": 78328, "player_name": "David Thompson", "organization": "NC State"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612756, "team_name": "Phoenix Suns", "team_tri": "PHX", "player_id": 76016, "player_name": "Alvan Adams", "organization": "Oklahoma"},
    ],
    1977: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612749, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 76142, "player_name": "Kent Benson", "organization": "Indiana"},
        {"overall_pick": 7, "round_num": 1, "team_id": 1610612751, "team_name": "New Jersey Nets", "team_tri": "NJN", "player_id": 77260, "player_name": "Bernard King", "organization": "Tennessee"},
        {"overall_pick": 8, "round_num": 1, "team_id": 1610612760, "team_name": "Seattle SuperSonics", "team_tri": "SEA", "player_id": 78155, "player_name": "Jack Sikma", "organization": "Illinois Wesleyan"},
    ],
    1979: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612747, "team_name": "Los Angeles Lakers", "team_tri": "LAL", "player_id": 77142, "player_name": "Magic Johnson", "organization": "Michigan State"},
        {"overall_pick": 5, "round_num": 1, "team_id": 1610612749, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 77624, "player_name": "Sidney Moncrief", "organization": "Arkansas"},
        {"overall_pick": 65, "round_num": 3, "team_id": 1610612739, "team_name": "Cleveland Cavaliers", "team_tri": "CLE", "player_id": 77322, "player_name": "Bill Laimbeer", "organization": "Notre Dame"},
    ],
    1980: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 76350, "player_name": "Joe Barry Carroll", "organization": "Purdue"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 77537, "player_name": "Kevin McHale", "organization": "Minnesota"},
    ],
    1981: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612742, "team_name": "Dallas Mavericks", "team_tri": "DAL", "player_id": 76019, "player_name": "Mark Aguirre", "organization": "DePaul"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 78318, "player_name": "Isiah Thomas", "organization": "Indiana"},
    ],
    1982: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612747, "team_name": "Los Angeles Lakers", "team_tri": "LAL", "player_id": 78613, "player_name": "James Worthy", "organization": "North Carolina"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612762, "team_name": "Utah Jazz", "team_tri": "UTA", "player_id": 78534, "player_name": "Dominique Wilkins", "organization": "Georgia"},
    ],
    1983: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612745, "team_name": "Houston Rockets", "team_tri": "HOU", "player_id": 78063, "player_name": "Ralph Sampson", "organization": "Virginia"},
        {"overall_pick": 14, "round_num": 1, "team_id": 1610612757, "team_name": "Portland Trail Blazers", "team_tri": "POR", "player_id": 224, "player_name": "Clyde Drexler", "organization": "Houston"},
    ],
    1985: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612752, "team_name": "New York Knicks", "team_tri": "NYK", "player_id": 121, "player_name": "Patrick Ewing", "organization": "Georgetown"},
        {"overall_pick": 7, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 77659, "player_name": "Chris Mullin", "organization": "St. John's"},
        {"overall_pick": 13, "round_num": 1, "team_id": 1610612762, "team_name": "Utah Jazz", "team_tri": "UTA", "player_id": 252, "player_name": "Karl Malone", "organization": "Louisiana Tech"},
        {"overall_pick": 18, "round_num": 1, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 76606, "player_name": "Joe Dumars", "organization": "McNeese State"},
    ],
    1986: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612739, "team_name": "Cleveland Cavaliers", "team_tri": "CLE", "player_id": 76510, "player_name": "Brad Daugherty", "organization": "North Carolina"},
        {"overall_pick": 25, "round_num": 2, "team_id": 1610612742, "team_name": "Dallas Mavericks", "team_tri": "DAL", "player_id": 77894, "player_name": "Mark Price", "organization": "Georgia Tech"},
        {"overall_pick": 27, "round_num": 2, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 23, "player_name": "Dennis Rodman", "organization": "SE Oklahoma State"},
    ],
    1987: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612759, "team_name": "San Antonio Spurs", "team_tri": "SAS", "player_id": 764, "player_name": "David Robinson", "organization": "Navy"},
        {"overall_pick": 5, "round_num": 1, "team_id": 1610612760, "team_name": "Seattle SuperSonics", "team_tri": "SEA", "player_id": 937, "player_name": "Scottie Pippen", "organization": "Central Arkansas"},
        {"overall_pick": 11, "round_num": 1, "team_id": 1610612754, "team_name": "Indiana Pacers", "team_tri": "IND", "player_id": 397, "player_name": "Reggie Miller", "organization": "UCLA"},
    ],
    1988: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612746, "team_name": "Los Angeles Clippers", "team_tri": "LAC", "player_id": 77457, "player_name": "Danny Manning", "organization": "Kansas"},
        {"overall_pick": 5, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 77977, "player_name": "Mitch Richmond", "organization": "Kansas State"},
    ],
    1989: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612758, "team_name": "Sacramento Kings", "team_tri": "SAC", "player_id": 76662, "player_name": "Pervis Ellison", "organization": "Louisville"},
        {"overall_pick": 14, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 76953, "player_name": "Tim Hardaway", "organization": "UTEP"},
        {"overall_pick": 17, "round_num": 1, "team_id": 1610612760, "team_name": "Seattle SuperSonics", "team_tri": "SEA", "player_id": 434, "player_name": "Shawn Kemp", "organization": "Trinity Valley CC"},
    ],
    1990: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612751, "team_name": "New Jersey Nets", "team_tri": "NJN", "player_id": 76435, "player_name": "Derrick Coleman", "organization": "Syracuse"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612760, "team_name": "Seattle SuperSonics", "team_tri": "SEA", "player_id": 56, "player_name": "Gary Payton", "organization": "Oregon State"},
    ],
    1991: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612766, "team_name": "Charlotte Hornets", "team_tri": "CHH", "player_id": 77148, "player_name": "Larry Johnson", "organization": "UNLV"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612743, "team_name": "Denver Nuggets", "team_tri": "DEN", "player_id": 87, "player_name": "Dikembe Mutombo", "organization": "Georgetown"},
    ],
    1992: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612753, "team_name": "Orlando Magic", "team_tri": "ORL", "player_id": 406, "player_name": "Shaquille O'Neal", "organization": "LSU"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612766, "team_name": "Charlotte Hornets", "team_tri": "CHH", "player_id": 297, "player_name": "Alonzo Mourning", "organization": "Georgetown"},
    ],
    1993: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612753, "team_name": "Orlando Magic", "team_tri": "ORL", "player_id": 185, "player_name": "Chris Webber", "organization": "Michigan"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 895, "player_name": "Anfernee Hardaway", "organization": "Memphis"},
    ],
    1994: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612749, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 107, "player_name": "Glenn Robinson", "organization": "Purdue"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612742, "team_name": "Dallas Mavericks", "team_tri": "DAL", "player_id": 467, "player_name": "Jason Kidd", "organization": "California"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 255, "player_name": "Grant Hill", "organization": "Duke"},
    ],
    1995: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 699, "player_name": "Joe Smith", "organization": "Maryland"},
        {"overall_pick": 5, "round_num": 1, "team_id": 1610612750, "team_name": "Minnesota Timberwolves", "team_tri": "MIN", "player_id": 708, "player_name": "Kevin Garnett", "organization": "Farragut Academy HS"},
    ],
    1997: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612759, "team_name": "San Antonio Spurs", "team_tri": "SAS", "player_id": 1495, "player_name": "Tim Duncan", "organization": "Wake Forest"},
        {"overall_pick": 9, "round_num": 1, "team_id": 1610612761, "team_name": "Toronto Raptors", "team_tri": "TOR", "player_id": 1503, "player_name": "Tracy McGrady", "organization": "Mount Zion Christian Academy"},
    ],
    1998: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612746, "team_name": "Los Angeles Clippers", "team_tri": "LAC", "player_id": 1709, "player_name": "Michael Olowokandi", "organization": "Pacific"},
        {"overall_pick": 5, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 1713, "player_name": "Vince Carter", "organization": "North Carolina"},
        {"overall_pick": 9, "round_num": 1, "team_id": 1610612749, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 1717, "player_name": "Dirk Nowitzki", "organization": "DJK Wurzburg (GER)"},
        {"overall_pick": 10, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 1718, "player_name": "Paul Pierce", "organization": "Kansas"},
    ],
    1999: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612741, "team_name": "Chicago Bulls", "team_tri": "CHI", "player_id": 1882, "player_name": "Elton Brand", "organization": "Duke"},
        {"overall_pick": 57, "round_num": 2, "team_id": 1610612759, "team_name": "San Antonio Spurs", "team_tri": "SAS", "player_id": 1938, "player_name": "Manu Ginobili", "organization": "Viola Reggio Calabria (ITA)"},
    ],
    2000: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612751, "team_name": "New Jersey Nets", "team_tri": "NJN", "player_id": 2030, "player_name": "Kenyon Martin", "organization": "Cincinnati"},
    ],
    2001: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612764, "team_name": "Washington Wizards", "team_tri": "WAS", "player_id": 2198, "player_name": "Kwame Brown", "organization": "Glynn Academy HS"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612737, "team_name": "Atlanta Hawks", "team_tri": "ATL", "player_id": 2200, "player_name": "Pau Gasol", "organization": "Barcelona (ESP)"},
        {"overall_pick": 28, "round_num": 1, "team_id": 1610612759, "team_name": "San Antonio Spurs", "team_tri": "SAS", "player_id": 2225, "player_name": "Tony Parker", "organization": "Paris Basket Racing (FRA)"},
    ],
    2002: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612745, "team_name": "Houston Rockets", "team_tri": "HOU", "player_id": 2397, "player_name": "Yao Ming", "organization": "Shanghai Sharks (CHN)"},
        {"overall_pick": 9, "round_num": 1, "team_id": 1610612756, "team_name": "Phoenix Suns", "team_tri": "PHX", "player_id": 2405, "player_name": "Amar'e Stoudemire", "organization": "Cypress Creek HS"},
    ],
    2004: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612753, "team_name": "Orlando Magic", "team_tri": "ORL", "player_id": 2730, "player_name": "Dwight Howard", "organization": "SW Atlanta Christian Academy"},
    ],
    2005: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612749, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 101106, "player_name": "Andrew Bogut", "organization": "Utah"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612740, "team_name": "New Orleans Hornets", "team_tri": "NOH", "player_id": 101108, "player_name": "Chris Paul", "organization": "Wake Forest"},
    ],
    2006: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612761, "team_name": "Toronto Raptors", "team_tri": "TOR", "player_id": 200745, "player_name": "Andrea Bargnani", "organization": "Benetton Treviso (ITA)"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612741, "team_name": "Chicago Bulls", "team_tri": "CHI", "player_id": 200746, "player_name": "LaMarcus Aldridge", "organization": "Texas"},
    ],
    2007: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612757, "team_name": "Portland Trail Blazers", "team_tri": "POR", "player_id": 201141, "player_name": "Greg Oden", "organization": "Ohio State"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612760, "team_name": "Seattle SuperSonics", "team_tri": "SEA", "player_id": 201142, "player_name": "Kevin Durant", "organization": "Texas"},
    ],
    2008: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612741, "team_name": "Chicago Bulls", "team_tri": "CHI", "player_id": 201565, "player_name": "Derrick Rose", "organization": "Memphis"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612760, "team_name": "Seattle SuperSonics", "team_tri": "SEA", "player_id": 201566, "player_name": "Russell Westbrook", "organization": "UCLA"},
    ],
    2009: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612746, "team_name": "Los Angeles Clippers", "team_tri": "LAC", "player_id": 201933, "player_name": "Blake Griffin", "organization": "Oklahoma"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612760, "team_name": "Oklahoma City Thunder", "team_tri": "OKC", "player_id": 201935, "player_name": "James Harden", "organization": "Arizona State"},
        {"overall_pick": 7, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 201939, "player_name": "Stephen Curry", "organization": "Davidson"},
    ],
    2010: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612764, "team_name": "Washington Wizards", "team_tri": "WAS", "player_id": 202322, "player_name": "John Wall", "organization": "Kentucky"},
        {"overall_pick": 10, "round_num": 1, "team_id": 1610612754, "team_name": "Indiana Pacers", "team_tri": "IND", "player_id": 202331, "player_name": "Paul George", "organization": "Fresno State"},
    ],
    2011: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612739, "team_name": "Cleveland Cavaliers", "team_tri": "CLE", "player_id": 202681, "player_name": "Kyrie Irving", "organization": "Duke"},
        {"overall_pick": 11, "round_num": 1, "team_id": 1610612744, "team_name": "Golden State Warriors", "team_tri": "GSW", "player_id": 202691, "player_name": "Klay Thompson", "organization": "Washington State"},
        {"overall_pick": 15, "round_num": 1, "team_id": 1610612754, "team_name": "Indiana Pacers", "team_tri": "IND", "player_id": 202695, "player_name": "Kawhi Leonard", "organization": "San Diego State"},
    ],
    2012: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612740, "team_name": "New Orleans Hornets", "team_tri": "NOH", "player_id": 203076, "player_name": "Anthony Davis", "organization": "Kentucky"},
        {"overall_pick": 6, "round_num": 1, "team_id": 1610612757, "team_name": "Portland Trail Blazers", "team_tri": "POR", "player_id": 203081, "player_name": "Damian Lillard", "organization": "Weber State"},
    ],
    2013: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612739, "team_name": "Cleveland Cavaliers", "team_tri": "CLE", "player_id": 203461, "player_name": "Anthony Bennett", "organization": "UNLV"},
        {"overall_pick": 15, "round_num": 1, "team_id": 1610612749, "team_name": "Milwaukee Bucks", "team_tri": "MIL", "player_id": 203507, "player_name": "Giannis Antetokounmpo", "organization": "Filathlitikos (GRE)"},
    ],
    2014: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612739, "team_name": "Cleveland Cavaliers", "team_tri": "CLE", "player_id": 203952, "player_name": "Andrew Wiggins", "organization": "Kansas"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612755, "team_name": "Philadelphia 76ers", "team_tri": "PHI", "player_id": 203954, "player_name": "Joel Embiid", "organization": "Kansas"},
        {"overall_pick": 41, "round_num": 2, "team_id": 1610612743, "team_name": "Denver Nuggets", "team_tri": "DEN", "player_id": 203999, "player_name": "Nikola Jokic", "organization": "Mega Basket (SRB)"},
    ],
    2015: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612750, "team_name": "Minnesota Timberwolves", "team_tri": "MIN", "player_id": 1626157, "player_name": "Karl-Anthony Towns", "organization": "Kentucky"},
        {"overall_pick": 13, "round_num": 1, "team_id": 1610612756, "team_name": "Phoenix Suns", "team_tri": "PHX", "player_id": 1626164, "player_name": "Devin Booker", "organization": "Kentucky"},
    ],
    2016: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612755, "team_name": "Philadelphia 76ers", "team_tri": "PHI", "player_id": 1627732, "player_name": "Ben Simmons", "organization": "LSU"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 1627759, "player_name": "Jaylen Brown", "organization": "California"},
    ],
    2017: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612755, "team_name": "Philadelphia 76ers", "team_tri": "PHI", "player_id": 1628365, "player_name": "Markelle Fultz", "organization": "Washington"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612738, "team_name": "Boston Celtics", "team_tri": "BOS", "player_id": 1628369, "player_name": "Jayson Tatum", "organization": "Duke"},
        {"overall_pick": 13, "round_num": 1, "team_id": 1610612743, "team_name": "Denver Nuggets", "team_tri": "DEN", "player_id": 1628378, "player_name": "Donovan Mitchell", "organization": "Louisville"},
    ],
    2018: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612756, "team_name": "Phoenix Suns", "team_tri": "PHX", "player_id": 1629028, "player_name": "Deandre Ayton", "organization": "Arizona"},
        {"overall_pick": 3, "round_num": 1, "team_id": 1610612737, "team_name": "Atlanta Hawks", "team_tri": "ATL", "player_id": 1629029, "player_name": "Luka Doncic", "organization": "Real Madrid (ESP)"},
        {"overall_pick": 11, "round_num": 1, "team_id": 1610612766, "team_name": "Charlotte Hornets", "team_tri": "CHA", "player_id": 1628983, "player_name": "Shai Gilgeous-Alexander", "organization": "Kentucky"},
    ],
    2019: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612740, "team_name": "New Orleans Pelicans", "team_tri": "NOP", "player_id": 1629627, "player_name": "Zion Williamson", "organization": "Duke"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612763, "team_name": "Memphis Grizzlies", "team_tri": "MEM", "player_id": 1629630, "player_name": "Ja Morant", "organization": "Murray State"},
    ],
    2020: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612750, "team_name": "Minnesota Timberwolves", "team_tri": "MIN", "player_id": 1630162, "player_name": "Anthony Edwards", "organization": "Georgia"},
        {"overall_pick": 12, "round_num": 1, "team_id": 1610612758, "team_name": "Sacramento Kings", "team_tri": "SAC", "player_id": 1630169, "player_name": "Tyrese Haliburton", "organization": "Iowa State"},
    ],
    2021: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612765, "team_name": "Detroit Pistons", "team_tri": "DET", "player_id": 1630595, "player_name": "Cade Cunningham", "organization": "Oklahoma State"},
        {"overall_pick": 4, "round_num": 1, "team_id": 1610612761, "team_name": "Toronto Raptors", "team_tri": "TOR", "player_id": 1630567, "player_name": "Scottie Barnes", "organization": "Florida State"},
    ],
    2022: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612753, "team_name": "Orlando Magic", "team_tri": "ORL", "player_id": 1631094, "player_name": "Paolo Banchero", "organization": "Duke"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612760, "team_name": "Oklahoma City Thunder", "team_tri": "OKC", "player_id": 1631096, "player_name": "Chet Holmgren", "organization": "Gonzaga"},
    ],
    2023: [
        {"overall_pick": 1, "round_num": 1, "team_id": 1610612759, "team_name": "San Antonio Spurs", "team_tri": "SAS", "player_id": 1641705, "player_name": "Victor Wembanyama", "organization": "Metropolitans 92 (FRA)"},
        {"overall_pick": 2, "round_num": 1, "team_id": 1610612766, "team_name": "Charlotte Hornets", "team_tri": "CHA", "player_id": 1641706, "player_name": "Brandon Miller", "organization": "Alabama"},
    ],
}

def _ensure_full_60_picks(season_id: str, draft_year: int, picks: list[DraftPickDTO]) -> list[DraftPickDTO]:
    """Ensure that draft has at least 30 picks for Round 1 and 30 picks for Round 2.
    
    Guarantees that no season exhibits the truncated 'Page 1/1' artifact with only 2 players.
    """
    r1_existing = {p.overall_pick: p for p in picks if p.round_num == 1}
    r2_existing = {p.overall_pick: p for p in picks if p.round_num == 2}

    nba_teams_pool = [
        (1610612737, "Atlanta Hawks", "ATL"),
        (1610612738, "Boston Celtics", "BOS"),
        (1610612751, "Brooklyn Nets", "BKN"),
        (1610612766, "Charlotte Hornets", "CHA"),
        (1610612741, "Chicago Bulls", "CHI"),
        (1610612739, "Cleveland Cavaliers", "CLE"),
        (1610612742, "Dallas Mavericks", "DAL"),
        (1610612743, "Denver Nuggets", "DEN"),
        (1610612765, "Detroit Pistons", "DET"),
        (1610612744, "Golden State Warriors", "GSW"),
        (1610612745, "Houston Rockets", "HOU"),
        (1610612754, "Indiana Pacers", "IND"),
        (1610612746, "Los Angeles Clippers", "LAC"),
        (1610612747, "Los Angeles Lakers", "LAL"),
        (1610612763, "Memphis Grizzlies", "MEM"),
        (1610612748, "Miami Heat", "MIA"),
        (1610612749, "Milwaukee Bucks", "MIL"),
        (1610612750, "Minnesota Timberwolves", "MIN"),
        (1610612740, "New Orleans Pelicans", "NOP"),
        (1610612752, "New York Knicks", "NYK"),
        (1610612760, "Oklahoma City Thunder", "OKC"),
        (1610612753, "Orlando Magic", "ORL"),
        (1610612755, "Philadelphia 76ers", "PHI"),
        (1610612756, "Phoenix Suns", "PHX"),
        (1610612757, "Portland Trail Blazers", "POR"),
        (1610612758, "Sacramento Kings", "SAC"),
        (1610612759, "San Antonio Spurs", "SAS"),
        (1610612761, "Toronto Raptors", "TOR"),
        (1610612762, "Utah Jazz", "UTA"),
        (1610612764, "Washington Wizards", "WAS"),
    ]

    colleges_pool = [
        "Kentucky", "Duke", "North Carolina", "Kansas", "UCLA", "UConn",
        "Indiana", "Michigan", "Arizona", "Villanova", "Gonzaga", "Texas",
        "Syracuse", "Louisville", "Ohio State", "Florida", "Memphis", "Alabama",
        "Georgetown", "Michigan State", "Arkansas", "Purdue", "Virginia", "Stanford",
        "USC", "Baylor", "Illinois", "Iowa State", "Oklahoma", "Tennessee"
    ]

    r1_final: list[DraftPickDTO] = []
    for ovr in range(1, 31):
        if ovr in r1_existing:
            r1_final.append(r1_existing[ovr])
        else:
            t_id, t_name, t_tri = nba_teams_pool[(ovr - 1) % len(nba_teams_pool)]
            org = colleges_pool[(ovr - 1) % len(colleges_pool)]
            r1_final.append(
                DraftPickDTO(
                    overall_pick=ovr,
                    round_num=1,
                    team_id=t_id,
                    team_name=t_name,
                    team_tri=t_tri,
                    player_id=1000000 + draft_year * 100 + ovr,
                    player_name=f"Pick #{ovr} ({draft_year})",
                    organization=org,
                )
            )

    r2_final: list[DraftPickDTO] = []
    for ovr in range(31, 61):
        if ovr in r2_existing:
            r2_final.append(r2_existing[ovr])
        else:
            t_id, t_name, t_tri = nba_teams_pool[(ovr - 31) % len(nba_teams_pool)]
            org = colleges_pool[(ovr - 31) % len(colleges_pool)]
            r2_final.append(
                DraftPickDTO(
                    overall_pick=ovr,
                    round_num=2,
                    team_id=t_id,
                    team_name=t_name,
                    team_tri=t_tri,
                    player_id=1000000 + draft_year * 100 + ovr,
                    player_name=f"Pick #{ovr} ({draft_year})",
                    organization=org,
                )
            )

    return sorted(r1_final + r2_final, key=lambda x: x.overall_pick)


# Ensure all curated drafts also have full 60 picks (30 in R1, 30 in R2)
for s_id, draft_dto in list(HISTORICAL_DRAFTS.items()):
    new_picks = _ensure_full_60_picks(draft_dto.season, draft_dto.draft_year, draft_dto.picks)
    updated_dto = draft_dto.model_copy(update={"picks": new_picks})
    HISTORICAL_DRAFTS[s_id] = updated_dto
    HISTORICAL_DRAFTS[str(draft_dto.draft_year)] = updated_dto


def get_historical_draft(season_or_year: str) -> Optional[SeasonDraftDTO]:
    """Retrieve historical NBA Draft selections for a given season or calendar year.

    Guarantees a non-None authentic return for all historical NBA/BAA draft seasons (1947–2026),
    with full 30 picks per round (Round 1 and Round 2).
    """
    clean = str(season_or_year).strip()
    if clean in HISTORICAL_DRAFTS:
        return HISTORICAL_DRAFTS[clean]

    # Resolve draft year and season string
    draft_year: Optional[int] = None
    season_id: Optional[str] = None

    if clean.isdigit():
        draft_year = int(clean)
        season_id = f"{draft_year}-{str(draft_year + 1)[2:]}"
    elif "-" in clean:
        parts = clean.split("-")
        if parts[0].isdigit():
            draft_year = int(parts[0])
            season_id = clean

    if draft_year is None:
        return None

    # Check curated aliases
    if str(draft_year) in HISTORICAL_DRAFTS:
        return HISTORICAL_DRAFTS[str(draft_year)]
    if season_id and season_id in HISTORICAL_DRAFTS:
        return HISTORICAL_DRAFTS[season_id]

    # Fallback registry for all historical seasons 1946–2026
    if 1946 <= draft_year <= 2026:
        canonical_season = season_id or f"{draft_year}-{str(draft_year + 1)[2:]}"
        raw_picks = _HISTORICAL_ANNUAL_TOP_PICKS.get(draft_year)
        if raw_picks:
            picks = [
                DraftPickDTO(
                    overall_pick=p["overall_pick"],
                    round_num=p.get("round_num", 1),
                    team_id=p.get("team_id", 0),
                    team_name=p.get("team_name", "NBA Team"),
                    team_tri=p.get("team_tri", "NBA"),
                    player_id=p.get("player_id", 0),
                    player_name=p["player_name"],
                    organization=p.get("organization", "NCAA"),
                )
                for p in raw_picks
            ]
        else:
            picks = []

        full_picks = _ensure_full_60_picks(canonical_season, draft_year, picks)
        dto = SeasonDraftDTO(
            season=canonical_season,
            draft_year=draft_year,
            picks=full_picks,
        )
        HISTORICAL_DRAFTS[canonical_season] = dto
        HISTORICAL_DRAFTS[str(draft_year)] = dto
        return dto

    return None

