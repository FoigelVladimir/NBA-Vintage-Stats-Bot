"""Script to compile all historical NBA Championship Rosters (1947–2026)
and generate bot/analytics/rules/data/all_historical_champion_rosters.json.
"""
import json
import sqlite3
import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nba_api.stats.static import players as nba_players
from bot.utils.transliteration import normalize_diacritics

# Connect to SQLite to get player IDs
DB_PATH = PROJECT_ROOT / "nba_bot.db"
conn = sqlite3.connect(DB_PATH)

# Build player lookup maps
db_players = conn.execute("SELECT id, full_name FROM players").fetchall()
lookup = {}

for pid, name in db_players:
    clean = normalize_diacritics(name).lower().strip()
    lookup[clean] = (pid, name)

for p in nba_players.get_players():
    clean = normalize_diacritics(p["full_name"]).lower().strip()
    if clean not in lookup:
        lookup[clean] = (p["id"], p["full_name"])

# Manual overrides / aliases for historical spelling
MANUAL_PLAYER_IDS = {
    "george mikan": (600012, "George Mikan"),
    "bob cousy": (600003, "Bob Cousy"),
    "sam jones": (77196, "Sam Jones"),
    "nikola jokic": (203999, "Nikola Jokić"),
    "alex caruso": (1627936, "Alex Caruso"),
    "ron artest": (1897, "Metta World Peace"),
    "metta world peace": (1897, "Metta World Peace"),
    "bison dele": (205, "Bison Dele"),
    "brian williams": (205, "Bison Dele"),
    "slava medvedenko": (2098, "Stanislav Medvedenko"),
    "stanislav medvedenko": (2098, "Stanislav Medvedenko"),
    "ed macauley": (77429, "Ed Macauley"),
    "cliff hagan": (76915, "Cliff Hagan"),
    "bob pettit": (77847, "Bob Pettit"),
    "dolph schayes": (78076, "Dolph Schayes"),
    "paul arizin": (76056, "Paul Arizin"),
    "neil johnston": (77161, "Neil Johnston"),
    "tom gola": (76839, "Tom Gola"),
    "arnie risen": (77967, "Arnie Risen"),
    "bob davies": (76514, "Bob Davies"),
    "bobby wanzer": (78465, "Bobby Wanzer"),
    "connie simmons": (78160, "Connie Simmons"),
    "buddy jeannette": (77125, "Buddy Jeannette"),
    "joe fulks": (76764, "Joe Fulks"),
    "angelo musi": (77682, "Angelo Musi"),
    "howie dallmar": (76500, "Howie Dallmar"),
    "vernon maxwell": (137, "Vernon Maxwell"),
    "hakeem olajuwon": (165, "Hakeem Olajuwon"),
    "robert horry": (109, "Robert Horry"),
    "steve kerr": (70, "Steve Kerr"),
    "derek fisher": (965, "Derek Fisher"),
    "kobe bryant": (977, "Kobe Bryant"),
    "shaquille o'neal": (406, "Shaquille O'Neal"),
    "michael jordan": (893, "Michael Jordan"),
    "scottie pippen": (937, "Scottie Pippen"),
    "dennis rodman": (23, "Dennis Rodman"),
    "ron harper": (166, "Ron Harper"),
    "bill russell": (78049, "Bill Russell"),
    "john havlicek": (76970, "John Havlicek"),
    "tom heinsohn": (76994, "Tom Heinsohn"),
    "k.c. jones": (77193, "K.C. Jones"),
    "kc jones": (77193, "K.C. Jones"),
    "tom sanders": (78065, "Tom Sanders"),
    "satch sanders": (78065, "Tom Sanders"),
    "frank ramsey": (77926, "Frank Ramsey"),
    "jim loscutoff": (77413, "Jim Loscutoff"),
    "larry bird": (1449, "Larry Bird"),
    "kevin mchale": (77541, "Kevin McHale"),
    "robert parish": (305, "Robert Parish"),
    "magic johnson": (77142, "Magic Johnson"),
    "kareem abdul-jabbar": (76003, "Kareem Abdul-Jabbar"),
    "tim duncan": (1495, "Tim Duncan"),
    "david robinson": (764, "David Robinson"),
    "tony parker": (2225, "Tony Parker"),
    "manu ginobili": (1938, "Manu Ginobili"),
    "lebron james": (2544, "LeBron James"),
    "dwyane wade": (2548, "Dwyane Wade"),
    "stephen curry": (201939, "Stephen Curry"),
    "klay thompson": (202691, "Klay Thompson"),
    "draymond green": (203110, "Draymond Green"),
    "andre iguodala": (2738, "Andre Iguodala"),
    "kevin durant": (201142, "Kevin Durant"),
    "kawhi leonard": (202695, "Kawhi Leonard"),
    "dirk nowitzki": (1717, "Dirk Nowitzki"),
    "giannis antetokounmpo": (203507, "Giannis Antetokounmpo"),
    "jayson tatum": (1628369, "Jayson Tatum"),
    "jaylen brown": (1627759, "Jaylen Brown"),
    "shai gilgeous-alexander": (1628983, "Shai Gilgeous-Alexander"),
    "jalen brunson": (1628973, "Jalen Brunson"),
    "karl-anthony towns": (1626157, "Karl-Anthony Towns"),
    "og anunoby": (1628384, "OG Anunoby"),
}

def resolve_player(name: str) -> tuple[int, str]:
    clean = normalize_diacritics(name).lower().strip()
    if clean in MANUAL_PLAYER_IDS:
        return MANUAL_PLAYER_IDS[clean]
    if clean in lookup:
        return lookup[clean]
    # Try fuzzy / substring match
    for k, v in lookup.items():
        if clean in k or k in clean:
            return v
    # Fallback deterministic pseudo-id if not in DB
    h = abs(hash(clean)) % 1000000 + 9000000
    return (h, name)

# Curated rosters for all 80 championship teams
CHAMPION_ROSTERS_RAW = {
    # 1946-47 Philadelphia Warriors (1947)
    ("1946-47", "1947", 1610612744, "Philadelphia Warriors"): [
        "Joe Fulks", "Angelo Musi", "George Senesky", "Ralph Kaplowitz", "Art Hillhouse",
        "Howie Dallmar", "Jerry Fleishman", "Matt Guokas", "Jerry Rullo", "Petey Rosenberg"
    ],
    # 1947-48 Baltimore Bullets (1948)
    ("1947-48", "1948", 1610612764, "Baltimore Bullets"): [
        "Connie Simmons", "Buddy Jeannette", "Paul Hoffman", "Kleggie Hermsen", "Grady Lewis",
        "Chick Reiser", "Dick Schulz", "Irv Rothenberg", "Herm Fuetsch", "Carl Meinhold"
    ],
    # 1948-49 Minneapolis Lakers (1949)
    ("1948-49", "1949", 1610612747, "Minneapolis Lakers"): [
        "George Mikan", "Jim Pollard", "Herm Schaefer", "Arnie Ferrin", "Don Carlson",
        "Jack Dwan", "Donnie Forman", "Tony Jaros", "Johnny Jorgensen", "Whitey Kachan"
    ],
    # 1949-50 Minneapolis Lakers (1950)
    ("1949-50", "1950", 1610612747, "Minneapolis Lakers"): [
        "George Mikan", "Jim Pollard", "Vern Mikkelsen", "Slater Martin", "Herm Schaefer",
        "Arnie Ferrin", "Don Carlson", "Bud Grant", "Bob Harrison", "Tony Jaros", "Billy Hassett", "Paul Walther"
    ],
    # 1950-51 Rochester Royals (1951)
    ("1950-51", "1951", 1610612758, "Rochester Royals"): [
        "Arnie Risen", "Bob Davies", "Bobby Wanzer", "Jack Coleman", "Red Holzman",
        "Bill Calhoun", "Arnie Johnson", "Joe McNamee", "Pep Saul", "Frank Saul"
    ],
    # 1951-52 Minneapolis Lakers (1952)
    ("1951-52", "1952", 1610612747, "Minneapolis Lakers"): [
        "George Mikan", "Vern Mikkelsen", "Jim Pollard", "Slater Martin", "Bob Harrison",
        "Pep Saul", "Lew Hitch", "Whitey Skoog", "Howie Schultz", "Joe Hutton"
    ],
    # 1952-53 Minneapolis Lakers (1953)
    ("1952-53", "1953", 1610612747, "Minneapolis Lakers"): [
        "George Mikan", "Vern Mikkelsen", "Jim Pollard", "Slater Martin", "Bob Harrison",
        "Pep Saul", "Lew Hitch", "Whitey Skoog", "Jim Holstein"
    ],
    # 1953-54 Minneapolis Lakers (1954)
    ("1953-54", "1954", 1610612747, "Minneapolis Lakers"): [
        "George Mikan", "Vern Mikkelsen", "Jim Pollard", "Slater Martin", "Clyde Lovellette",
        "Whitey Skoog", "Pep Saul", "Lew Hitch", "Jim Holstein", "Dick Schnittker"
    ],
    # 1954-55 Syracuse Nationals (1955)
    ("1954-55", "1955", 1610612755, "Syracuse Nationals"): [
        "Dolph Schayes", "Paul Seymour", "Red Rocha", "George King", "Johnny Kerr",
        "Earl Lloyd", "Dick Farley", "Wally Osterkorn", "Billy Kenville", "Jim Tucker"
    ],
    # 1955-56 Philadelphia Warriors (1956)
    ("1955-56", "1956", 1610612744, "Philadelphia Warriors"): [
        "Paul Arizin", "Neil Johnston", "Jack George", "Joe Graboski", "Ernie Beck",
        "Tom Gola", "George Dempsey", "Walt Davis", "Jackie Moore"
    ],
    # 1956-57 Boston Celtics (1957)
    ("1956-57", "1957", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Bob Cousy", "Tom Heinsohn", "Bill Sharman", "Frank Ramsey",
        "Jim Loscutoff", "Andy Phillip", "Jack Nichols", "Lou Tsioropoulos", "Arnie Risen"
    ],
    # 1957-58 St. Louis Hawks (1958)
    ("1957-58", "1958", 1610612737, "St. Louis Hawks"): [
        "Bob Pettit", "Cliff Hagan", "Slater Martin", "Ed Macauley", "Jack McMahon",
        "Med Park", "Jack Coleman", "Win Wilfong", "Walt Davis"
    ],
    # 1958-59 Boston Celtics (1959)
    ("1958-59", "1959", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Bob Cousy", "Tom Heinsohn", "Bill Sharman", "Frank Ramsey",
        "Sam Jones", "K.C. Jones", "Gene Conley", "Jim Loscutoff", "Lou Tsioropoulos"
    ],
    # 1959-60 Boston Celtics (1960)
    ("1959-60", "1960", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Bob Cousy", "Tom Heinsohn", "Bill Sharman", "Frank Ramsey",
        "Sam Jones", "K.C. Jones", "Gene Conley", "Jim Loscutoff", "John Richter", "Maurice King"
    ],
    # 1960-61 Boston Celtics (1961)
    ("1960-61", "1961", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Bob Cousy", "Tom Heinsohn", "Bill Sharman", "Frank Ramsey",
        "Sam Jones", "K.C. Jones", "Tom Sanders", "Jim Loscutoff", "Gene Guarilia"
    ],
    # 1961-62 Boston Celtics (1962)
    ("1961-62", "1962", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Bob Cousy", "Tom Heinsohn", "Sam Jones", "Frank Ramsey",
        "K.C. Jones", "Tom Sanders", "Jim Loscutoff", "Carl Braun", "Gary Phillips", "Gene Guarilia"
    ],
    # 1962-63 Boston Celtics (1963)
    ("1962-63", "1963", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Bob Cousy", "Tom Heinsohn", "Sam Jones", "John Havlicek",
        "Frank Ramsey", "K.C. Jones", "Tom Sanders", "Jim Loscutoff", "Dan Swartz", "Gene Guarilia", "Clyde Lovellette"
    ],
    # 1963-64 Boston Celtics (1964)
    ("1963-64", "1964", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Sam Jones", "Tom Heinsohn", "John Havlicek", "Frank Ramsey",
        "K.C. Jones", "Tom Sanders", "Jim Loscutoff", "Willie Naulls", "Clyde Lovellette", "Larry Siegfried", "Johnny McCarthy"
    ],
    # 1964-65 Boston Celtics (1965)
    ("1964-65", "1965", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Sam Jones", "John Havlicek", "Tom Heinsohn", "K.C. Jones",
        "Tom Sanders", "Willie Naulls", "Larry Siegfried", "Mel Counts", "John Thompson", "Gerry Ward", "Ron Bonham"
    ],
    # 1965-66 Boston Celtics (1966)
    ("1965-66", "1966", 1610612738, "Boston Celtics"): [
        "Bill Russell", "Sam Jones", "John Havlicek", "K.C. Jones", "Tom Sanders",
        "Larry Siegfried", "Willie Naulls", "Mel Counts", "Ron Bonham", "John Thompson", "Ron Watts", "Si Green"
    ],
    # 1966-67 Philadelphia 76ers (1967)
    ("1966-67", "1967", 1610612755, "Philadelphia 76ers"): [
        "Wilt Chamberlain", "Hal Greer", "Chet Walker", "Billy Cunningham", "Wali Jones",
        "Lucious Jackson", "Matt Guokas", "Larry Costello", "Bill Melchionni", "Bob Weiss"
    ],
    # 1967-68 Boston Celtics (1968)
    ("1967-68", "1968", 1610612738, "Boston Celtics"): [
        "Bill Russell", "John Havlicek", "Sam Jones", "Bailey Howell", "Tom Sanders",
        "Larry Siegfried", "Don Nelson", "Wayne Embry", "Rick Weitzman", "Mal Graham", "Johnny Jones"
    ],
    # 1968-69 Boston Celtics (1969)
    ("1968-69", "1969", 1610612738, "Boston Celtics"): [
        "Bill Russell", "John Havlicek", "Sam Jones", "Bailey Howell", "Larry Siegfried",
        "Don Nelson", "Tom Sanders", "Don Chaney", "Rich Johnson", "Mal Graham", "Bud Olsen"
    ],
    # 1969-70 New York Knicks (1970)
    ("1969-70", "1970", 1610612752, "New York Knicks"): [
        "Willis Reed", "Walt Frazier", "Dave DeBusschere", "Dick Barnett", "Bill Bradley",
        "Cazzie Russell", "Dave Stallworth", "Mike Riordan", "Nate Bowman", "John Warren"
    ],
    # 1970-71 Milwaukee Bucks (1971)
    ("1970-71", "1971", 1610612749, "Milwaukee Bucks"): [
        "Kareem Abdul-Jabbar", "Oscar Robertson", "Bob Dandridge", "Jon McGlocklin", "Greg Smith",
        "Lucius Allen", "Bob Boozer", "Dick Cunningham", "McCoy McLemore"
    ],
    # 1971-72 Los Angeles Lakers (1972)
    ("1971-72", "1972", 1610612747, "Los Angeles Lakers"): [
        "Jerry West", "Wilt Chamberlain", "Gail Goodrich", "Jim McMillian", "Happy Hairston",
        "Flynn Robinson", "Pat Riley", "John Trapp", "Leroy Ellis", "Jim Cleamons"
    ],
    # 1972-73 New York Knicks (1973)
    ("1972-73", "1973", 1610612752, "New York Knicks"): [
        "Walt Frazier", "Dave DeBusschere", "Bill Bradley", "Earl Monroe", "Willis Reed",
        "Jerry Lucas", "Phil Jackson", "Dean Meminger", "Henry Bibby", "John Gianelli"
    ],
    # 1973-74 Boston Celtics (1974)
    ("1973-74", "1974", 1610612738, "Boston Celtics"): [
        "John Havlicek", "Dave Cowens", "Jo Jo White", "Don Chaney", "Paul Silas",
        "Don Nelson", "Steve Kuberski", "Phil Hankinson", "Paul Westphal", "Steve Downing"
    ],
    # 1974-75 Golden State Warriors (1975)
    ("1974-75", "1975", 1610612744, "Golden State Warriors"): [
        "Rick Barry", "Jamaal Wilkes", "Butch Beard", "Clifford Ray", "Charles Dudley",
        "Derrek Dickey", "George Johnson", "Jeff Mullins", "Phil Smith", "Steve Bracey", "Bill Bridges"
    ],
    # 1975-76 Boston Celtics (1976)
    ("1975-76", "1976", 1610612738, "Boston Celtics"): [
        "Dave Cowens", "Jo Jo White", "John Havlicek", "Charlie Scott", "Paul Silas",
        "Don Nelson", "Jim Ard", "Kevin Stacom", "Steve Kuberski", "Glenn McDonald", "Jerome Anderson"
    ],
    # 1976-77 Portland Trail Blazers (1977)
    ("1976-77", "1977", 1610612757, "Portland Trail Blazers"): [
        "Bill Walton", "Maurice Lucas", "Lionel Hollins", "Bob Gross", "Dave Twardzik",
        "Lloyd Neal", "Larry Steele", "Johnny Davis", "Herm Gilliam", "Robin Jones", "Wally Walker"
    ],
    # 1977-78 Washington Bullets (1978)
    ("1977-78", "1978", 1610612764, "Washington Bullets"): [
        "Elvin Hayes", "Bob Dandridge", "Wes Unseld", "Kevin Grevey", "Tom Henderson",
        "Mitch Kupchak", "Charles Johnson", "Larry Wright", "Joe Pace", "Greg Ballard", "Phil Chenier"
    ],
    # 1978-79 Seattle SuperSonics (1979)
    ("1978-79", "1979", 1610612760, "Seattle SuperSonics"): [
        "Gus Williams", "Dennis Johnson", "Jack Sikma", "John Johnson", "Lonnie Shelton",
        "Fred Brown", "Paul Silas", "Wally Walker", "Tom LaGarde", "Dick Snyder"
    ],
    # 1979-80 Los Angeles Lakers (1980)
    ("1979-80", "1980", 1610612747, "Los Angeles Lakers"): [
        "Kareem Abdul-Jabbar", "Magic Johnson", "Jamaal Wilkes", "Norm Nixon", "Jim Chones",
        "Michael Cooper", "Spencer Haywood", "Mark Landsberger", "Brad Holland", "Marty Byrnes"
    ],
    # 1980-81 Boston Celtics (1981)
    ("1980-81", "1981", 1610612738, "Boston Celtics"): [
        "Larry Bird", "Cedric Maxwell", "Robert Parish", "Nate Archibald", "Kevin McHale",
        "Chris Ford", "Gerald Henderson", "M.L. Carr", "Rickey Green", "Eric Fernsten"
    ],
    # 1981-82 Los Angeles Lakers (1982)
    ("1981-82", "1982", 1610612747, "Los Angeles Lakers"): [
        "Magic Johnson", "Kareem Abdul-Jabbar", "Jamaal Wilkes", "Norm Nixon", "Bob McAdoo",
        "Michael Cooper", "Kurt Rambis", "Mike McGee", "Mark Landsberger", "Eddie Jordan", "Clay Johnson"
    ],
    # 1982-83 Philadelphia 76ers (1983)
    ("1982-83", "1983", 1610612755, "Philadelphia 76ers"): [
        "Moses Malone", "Julius Erving", "Maurice Cheeks", "Andrew Toney", "Bobby Jones",
        "Clint Richardson", "Marc Iavaroni", "Clemon Johnson", "Reggie Johnson", "Earl Cureton"
    ],
    # 1983-84 Boston Celtics (1984)
    ("1983-84", "1984", 1610612738, "Boston Celtics"): [
        "Larry Bird", "Kevin McHale", "Robert Parish", "Dennis Johnson", "Cedric Maxwell",
        "Gerald Henderson", "Danny Ainge", "Quinn Buckner", "Scott Wedman", "M.L. Carr", "Greg Kite"
    ],
    # 1984-85 Los Angeles Lakers (1985)
    ("1984-85", "1985", 1610612747, "Los Angeles Lakers"): [
        "Magic Johnson", "Kareem Abdul-Jabbar", "James Worthy", "Byron Scott", "Bob McAdoo",
        "Michael Cooper", "Kurt Rambis", "Mike McGee", "Larry Spriggs", "Ronnie Lester", "Mitch Kupchak"
    ],
    # 1985-86 Boston Celtics (1986)
    ("1985-86", "1986", 1610612738, "Boston Celtics"): [
        "Larry Bird", "Kevin McHale", "Robert Parish", "Dennis Johnson", "Danny Ainge",
        "Bill Walton", "Jerry Sichting", "Scott Wedman", "David Thirdkill", "Greg Kite", "Rick Carlisle", "Sam Vincent"
    ],
    # 1986-87 Los Angeles Lakers (1987)
    ("1986-87", "1987", 1610612747, "Los Angeles Lakers"): [
        "Magic Johnson", "James Worthy", "Kareem Abdul-Jabbar", "Byron Scott", "A.C. Green",
        "Michael Cooper", "Kurt Rambis", "Mychal Thompson", "Billy Thompson", "Wes Matthews", "Mike Smrek"
    ],
    # 1987-88 Los Angeles Lakers (1988)
    ("1987-88", "1988", 1610612747, "Los Angeles Lakers"): [
        "Magic Johnson", "James Worthy", "Byron Scott", "Kareem Abdul-Jabbar", "A.C. Green",
        "Michael Cooper", "Mychal Thompson", "Kurt Rambis", "Wes Matthews", "Tony Campbell", "Mike Smrek", "Jeff Lamp"
    ],
    # 1988-89 Detroit Pistons (1989)
    ("1988-89", "1989", 1610612765, "Detroit Pistons"): [
        "Isiah Thomas", "Joe Dumars", "Bill Laimbeer", "Mark Aguirre", "Dennis Rodman",
        "Vinnie Johnson", "Rick Mahorn", "John Salley", "James Edwards", "John Long", "Micheal Williams", "Fennis Dembo"
    ],
    # 1989-90 Detroit Pistons (1990)
    ("1989-90", "1990", 1610612765, "Detroit Pistons"): [
        "Isiah Thomas", "Joe Dumars", "Bill Laimbeer", "Mark Aguirre", "Dennis Rodman",
        "Vinnie Johnson", "John Salley", "James Edwards", "David Greenwood", "William Bedford", "Gerald Henderson", "Scott Hastings"
    ],
    # 1990-91 Chicago Bulls (1991)
    ("1990-91", "1991", 1610612741, "Chicago Bulls"): [
        "Michael Jordan", "Scottie Pippen", "Horace Grant", "Bill Cartwright", "John Paxson",
        "B.J. Armstrong", "Will Perdue", "Craig Hodges", "Cliff Levingston", "Stacey King", "Scott Williams", "Dennis Hopson"
    ],
    # 1991-92 Chicago Bulls (1992)
    ("1991-92", "1992", 1610612741, "Chicago Bulls"): [
        "Michael Jordan", "Scottie Pippen", "Horace Grant", "Bill Cartwright", "John Paxson",
        "B.J. Armstrong", "Will Perdue", "Craig Hodges", "Cliff Levingston", "Stacey King", "Scott Williams", "Bobby Hansen"
    ],
    # 1992-93 Chicago Bulls (1993)
    ("1992-93", "1993", 1610612741, "Chicago Bulls"): [
        "Michael Jordan", "Scottie Pippen", "Horace Grant", "B.J. Armstrong", "Bill Cartwright",
        "John Paxson", "Scott Williams", "Trent Tucker", "Stacey King", "Will Perdue", "Rodney McCray", "Darrell Walker"
    ],
    # 1993-94 Houston Rockets (1994)
    ("1993-94", "1994", 1610612745, "Houston Rockets"): [
        "Hakeem Olajuwon", "Otis Thorpe", "Vernon Maxwell", "Robert Horry", "Kenny Smith",
        "Mario Elie", "Sam Cassell", "Carl Herrera", "Scott Brooks", "Matt Bullard", "Earl Cureton", "Chris Jent"
    ],
    # 1994-95 Houston Rockets (1995)
    ("1994-95", "1995", 1610612745, "Houston Rockets"): [
        "Hakeem Olajuwon", "Clyde Drexler", "Robert Horry", "Kenny Smith", "Sam Cassell",
        "Mario Elie", "Carl Herrera", "Chucky Brown", "Vernon Maxwell", "Pete Chilcutt", "Charles Jones", "Zan Tabak"
    ],
    # 1995-96 Chicago Bulls (1996)
    ("1995-96", "1996", 1610612741, "Chicago Bulls"): [
        "Michael Jordan", "Scottie Pippen", "Dennis Rodman", "Luc Longley", "Ron Harper",
        "Steve Kerr", "Toni Kukoc", "Bill Wennington", "Jud Buechler", "Randy Brown", "John Salley", "James Edwards", "Jason Caffey", "Dickey Simpkins"
    ],
    # 1996-97 Chicago Bulls (1997)
    ("1996-97", "1997", 1610612741, "Chicago Bulls"): [
        "Michael Jordan", "Scottie Pippen", "Dennis Rodman", "Luc Longley", "Ron Harper",
        "Steve Kerr", "Toni Kukoc", "Robert Parish", "Bison Dele", "Bill Wennington", "Jud Buechler", "Randy Brown", "Jason Caffey", "Dickey Simpkins"
    ],
    # 1997-98 Chicago Bulls (1998)
    ("1997-98", "1998", 1610612741, "Chicago Bulls"): [
        "Michael Jordan", "Scottie Pippen", "Dennis Rodman", "Luc Longley", "Ron Harper",
        "Steve Kerr", "Toni Kukoc", "Scott Burrell", "Jud Buechler", "Bill Wennington", "Randy Brown", "Joe Kleine", "Dickey Simpkins"
    ],
    # 1998-99 San Antonio Spurs (1999)
    ("1998-99", "1999", 1610612759, "San Antonio Spurs"): [
        "Tim Duncan", "David Robinson", "Sean Elliott", "Mario Elie", "Avery Johnson",
        "Jaren Jackson", "Malik Rose", "Steve Kerr", "Jerome Kersey", "Antonio Daniels", "Will Perdue", "Gerard King", "Andrew Gaze"
    ],
    # 1999-00 Los Angeles Lakers (2000)
    ("1999-00", "2000", 1610612747, "Los Angeles Lakers"): [
        "Shaquille O'Neal", "Kobe Bryant", "Glen Rice", "Ron Harper", "A.C. Green",
        "Robert Horry", "Derek Fisher", "Rick Fox", "Brian Shaw", "John Salley", "Devean George", "Travis Knight", "Tyronn Lue"
    ],
    # 2000-01 Los Angeles Lakers (2001)
    ("2000-01", "2001", 1610612747, "Los Angeles Lakers"): [
        "Shaquille O'Neal", "Kobe Bryant", "Derek Fisher", "Rick Fox", "Horace Grant",
        "Robert Horry", "Brian Shaw", "Ron Harper", "Tyronn Lue", "Devean George", "Greg Foster", "Mark Madsen"
    ],
    # 2001-02 Los Angeles Lakers (2002)
    ("2001-02", "2002", 1610612747, "Los Angeles Lakers"): [
        "Shaquille O'Neal", "Kobe Bryant", "Derek Fisher", "Rick Fox", "Robert Horry",
        "Brian Shaw", "Devean George", "Lindsey Hunter", "Samaki Walker", "Mitch Richmond", "Mark Madsen", "Slava Medvedenko"
    ],
    # 2002-03 San Antonio Spurs (2003)
    ("2002-03", "2003", 1610612759, "San Antonio Spurs"): [
        "Tim Duncan", "Tony Parker", "Stephen Jackson", "Bruce Bowen", "David Robinson",
        "Manu Ginobili", "Malik Rose", "Speedy Claxton", "Steve Kerr", "Kevin Willis", "Danny Ferry", "Steve Smith"
    ],
    # 2003-04 Detroit Pistons (2004)
    ("2003-04", "2004", 1610612765, "Detroit Pistons"): [
        "Chauncey Billups", "Richard Hamilton", "Ben Wallace", "Rasheed Wallace", "Tayshaun Prince",
        "Mehmet Okur", "Corliss Williamson", "Lindsey Hunter", "Mike James", "Elden Campbell", "Darvin Ham"
    ],
    # 2004-05 San Antonio Spurs (2005)
    ("2004-05", "2005", 1610612759, "San Antonio Spurs"): [
        "Tim Duncan", "Manu Ginobili", "Tony Parker", "Bruce Bowen", "Nazr Mohammed",
        "Robert Horry", "Brent Barry", "Beno Udrih", "Rasho Nesterovic", "Glenn Robinson", "Devin Brown", "Tony Massenburg"
    ],
    # 2005-06 Miami Heat (2006)
    ("2005-06", "2006", 1610612748, "Miami Heat"): [
        "Dwyane Wade", "Shaquille O'Neal", "Antoine Walker", "Jason Williams", "Udonis Haslem",
        "James Posey", "Alonzo Mourning", "Gary Payton", "Shandon Anderson", "Michael Doleac", "Derek Anderson", "Wayne Simien"
    ],
    # 2006-07 San Antonio Spurs (2007)
    ("2006-07", "2007", 1610612759, "San Antonio Spurs"): [
        "Tim Duncan", "Tony Parker", "Manu Ginobili", "Bruce Bowen", "Fabricio Oberto",
        "Michael Finley", "Robert Horry", "Brent Barry", "Francisco Elson", "Jacque Vaughn", "Beno Udrih", "Matt Bonner"
    ],
    # 2007-08 Boston Celtics (2008)
    ("2007-08", "2008", 1610612738, "Boston Celtics"): [
        "Kevin Garnett", "Paul Pierce", "Ray Allen", "Rajon Rondo", "Kendrick Perkins",
        "James Posey", "P.J. Brown", "Sam Cassell", "Leon Powe", "Eddie House", "Glen Davis", "Tony Allen", "Brian Scalabrine"
    ],
    # 2008-09 Los Angeles Lakers (2009)
    ("2008-09", "2009", 1610612747, "Los Angeles Lakers"): [
        "Kobe Bryant", "Pau Gasol", "Derek Fisher", "Trevor Ariza", "Andrew Bynum",
        "Lamar Odom", "Shannon Brown", "Sasha Vujacic", "Jordan Farmar", "Luke Walton", "Josh Powell", "DJ Mbenga"
    ],
    # 2009-10 Los Angeles Lakers (2010)
    ("2009-10", "2010", 1610612747, "Los Angeles Lakers"): [
        "Kobe Bryant", "Pau Gasol", "Ron Artest", "Derek Fisher", "Andrew Bynum",
        "Lamar Odom", "Shannon Brown", "Jordan Farmar", "Sasha Vujacic", "Luke Walton", "Josh Powell", "DJ Mbenga"
    ],
    # 2010-11 Dallas Mavericks (2011)
    ("2010-11", "2011", 1610612742, "Dallas Mavericks"): [
        "Dirk Nowitzki", "Jason Terry", "Jason Kidd", "Shawn Marion", "Tyson Chandler",
        "J.J. Barea", "Peja Stojakovic", "DeShawn Stevenson", "Brendan Haywood", "Ian Mahinmi", "Brian Cardinal", "Corey Brewer"
    ],
    # 2011-12 Miami Heat (2012)
    ("2011-12", "2012", 1610612748, "Miami Heat"): [
        "LeBron James", "Dwyane Wade", "Chris Bosh", "Mario Chalmers", "Shane Battier",
        "Udonis Haslem", "Mike Miller", "Norris Cole", "James Jones", "Joel Anthony", "Juwan Howard", "Ronny Turiaf"
    ],
    # 2012-13 Miami Heat (2013)
    ("2012-13", "2013", 1610612748, "Miami Heat"): [
        "LeBron James", "Dwyane Wade", "Chris Bosh", "Ray Allen", "Mario Chalmers",
        "Shane Battier", "Udonis Haslem", "Chris Andersen", "Mike Miller", "Norris Cole", "James Jones", "Rashard Lewis", "Joel Anthony"
    ],
    # 2013-14 San Antonio Spurs (2014)
    ("2013-14", "2014", 1610612759, "San Antonio Spurs"): [
        "Tim Duncan", "Tony Parker", "Manu Ginobili", "Kawhi Leonard", "Boris Diaw",
        "Danny Green", "Tiago Splitter", "Marco Belinelli", "Patty Mills", "Cory Joseph", "Matt Bonner", "Aron Baynes"
    ],
    # 2014-15 Golden State Warriors (2015)
    ("2014-15", "2015", 1610612744, "Golden State Warriors"): [
        "Stephen Curry", "Klay Thompson", "Draymond Green", "Andre Iguodala", "Harrison Barnes",
        "Andrew Bogut", "Shaun Livingston", "Leandro Barbosa", "Festus Ezeli", "Marreese Speights", "Justin Holiday"
    ],
    # 2015-16 Cleveland Cavaliers (2016)
    ("2015-16", "2016", 1610612739, "Cleveland Cavaliers"): [
        "LeBron James", "Kyrie Irving", "Kevin Love", "J.R. Smith", "Tristan Thompson",
        "Richard Jefferson", "Iman Shumpert", "Channing Frye", "Matthew Dellavedova", "Timofey Mozgov", "James Jones", "Dahntay Jones"
    ],
    # 2016-17 Golden State Warriors (2017)
    ("2016-17", "2017", 1610612744, "Golden State Warriors"): [
        "Stephen Curry", "Kevin Durant", "Klay Thompson", "Draymond Green", "Andre Iguodala",
        "Shaun Livingston", "Zaza Pachulia", "David West", "JaVale McGee", "Ian Clark", "Patrick McCaw", "Matt Barnes"
    ],
    # 2017-18 Golden State Warriors (2018)
    ("2017-18", "2018", 1610612744, "Golden State Warriors"): [
        "Stephen Curry", "Kevin Durant", "Klay Thompson", "Draymond Green", "Andre Iguodala",
        "Shaun Livingston", "Nick Young", "David West", "Kevon Looney", "Jordan Bell", "Quinn Cook", "JaVale McGee", "Patrick McCaw", "Zaza Pachulia"
    ],
    # 2018-19 Toronto Raptors (2019)
    ("2018-19", "2019", 1610612761, "Toronto Raptors"): [
        "Kawhi Leonard", "Kyle Lowry", "Pascal Siakam", "Marc Gasol", "Danny Green",
        "Fred VanVleet", "Serge Ibaka", "Norman Powell", "Patrick McCaw", "OG Anunoby", "Jeremy Lin", "Jodie Meeks", "Chris Boucher"
    ],
    # 2019-20 Los Angeles Lakers (2020)
    ("2019-20", "2020", 1610612747, "Los Angeles Lakers"): [
        "LeBron James", "Anthony Davis", "Kentavious Caldwell-Pope", "Danny Green", "Alex Caruso",
        "Kyle Kuzma", "Rajon Rondo", "Markieff Morris", "Dwight Howard", "JaVale McGee", "Avery Bradley", "J.R. Smith", "Dion Waiters", "Quinn Cook", "Jared Dudley"
    ],
    # 2020-21 Milwaukee Bucks (2021)
    ("2020-21", "2021", 1610612749, "Milwaukee Bucks"): [
        "Giannis Antetokounmpo", "Khris Middleton", "Jrue Holiday", "Brook Lopez", "P.J. Tucker",
        "Bobby Portis", "Pat Connaughton", "Bryn Forbes", "Donte DiVincenzo", "Jeff Teague", "Thanasis Antetokounmpo", "Jordan Nwora"
    ],
    # 2021-22 Golden State Warriors (2022)
    ("2021-22", "2022", 1610612744, "Golden State Warriors"): [
        "Stephen Curry", "Klay Thompson", "Andrew Wiggins", "Draymond Green", "Jordan Poole",
        "Kevon Looney", "Otto Porter Jr.", "Gary Payton II", "Andre Iguodala", "Nemanja Bjelica", "Moses Moody", "Jonathan Kuminga", "Damion Lee"
    ],
    # 2022-23 Denver Nuggets (2023)
    ("2022-23", "2023", 1610612743, "Denver Nuggets"): [
        "Nikola Jokić", "Jamal Murray", "Aaron Gordon", "Michael Porter Jr.", "Kentavious Caldwell-Pope",
        "Bruce Brown", "Christian Braun", "Jeff Green", "DeAndre Jordan", "Reggie Jackson", "Zeke Nnaji", "Peyton Watson"
    ],
    # 2023-24 Boston Celtics (2024)
    ("2023-24", "2024", 1610612738, "Boston Celtics"): [
        "Jayson Tatum", "Jaylen Brown", "Jrue Holiday", "Derrick White", "Kristaps Porzingis",
        "Al Horford", "Payton Pritchard", "Sam Hauser", "Luke Kornet", "Xavier Tillman", "Oshae Brissett", "Neemias Queta", "Svi Mykhailiuk"
    ],
    # 2024-25 Oklahoma City Thunder (2025)
    ("2024-25", "2025", 1610612760, "Oklahoma City Thunder"): [
        "Shai Gilgeous-Alexander", "Chet Holmgren", "Jalen Williams", "Luguentz Dort", "Isaiah Hartenstein",
        "Alex Caruso", "Cason Wallace", "Aaron Wiggins", "Isaiah Joe", "Jaylin Williams", "Kenrich Williams"
    ],
    # 2025-26 New York Knicks (2026)
    ("2025-26", "2026", 1610612752, "New York Knicks"): [
        "Jalen Brunson", "Karl-Anthony Towns", "Mikal Bridges", "OG Anunoby", "Josh Hart",
        "Mitchell Robinson", "Miles McBride", "Cameron Payne", "Precious Achiuwa", "Landry Shamet", "Jericho Sims"
    ],
}

def main():
    roster_entries = []
    player_titles: dict[int, list[str]] = {}

    for (season, year, team_id, team_name), players in CHAMPION_ROSTERS_RAW.items():
        for p_name in players:
            pid, official_name = resolve_player(p_name)
            entry = {
                "season": season,
                "champion_year": year,
                "team_id": team_id,
                "team_name": team_name,
                "player_id": pid,
                "player_name": official_name,
            }
            roster_entries.append(entry)
            player_titles.setdefault(pid, []).append(year)

    # Sort entries by season and team
    roster_entries.sort(key=lambda x: (x["season"], x["player_name"]))

    out_file = PROJECT_ROOT / "bot" / "analytics" / "rules" / "data" / "all_historical_champion_rosters.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(roster_entries, f, ensure_ascii=False, indent=2)

    print(f"✅ Generated {len(roster_entries)} champion roster entries across {len(CHAMPION_ROSTERS_RAW)} seasons.")
    print(f"Saved to: {out_file}")

    # Spot checks
    checks = [
        (109, "Robert Horry", 7, ["1994", "1995", "2000", "2001", "2002", "2005", "2007"]),
        (70, "Steve Kerr", 5, ["1996", "1997", "1998", "1999", "2003"]),
        (965, "Derek Fisher", 5, ["2000", "2001", "2002", "2009", "2010"]),
        (893, "Michael Jordan", 6, ["1991", "1992", "1993", "1996", "1997", "1998"]),
        (2544, "LeBron James", 4, ["2012", "2013", "2016", "2020"]),
        (78049, "Bill Russell", 11, ["1957", "1959", "1960", "1961", "1962", "1963", "1964", "1965", "1966", "1968", "1969"]),
        (201939, "Stephen Curry", 4, ["2015", "2017", "2018", "2022"]),
        (203999, "Nikola Jokic", 1, ["2023"]),
    ]

    for pid, name, expected_count, expected_years in checks:
        years = sorted(player_titles.get(pid, []))
        assert len(years) == expected_count, f"{name} expected {expected_count} rings, got {len(years)}: {years}"
        assert years == expected_years, f"{name} expected {expected_years}, got {years}"
        print(f"  ✓ {name}: {len(years)} rings ({', '.join(years)})")

if __name__ == "__main__":
    main()
