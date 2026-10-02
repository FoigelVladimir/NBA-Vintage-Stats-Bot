"""Seed data for historical NBA seasons archive from 1946 to 2024."""
from typing import Any

HISTORICAL_SEASONS: list[dict[str, Any]] = [
    # 2020s
    {
        "season_id": "2026-27", "decade": "2020s", "champion_name": "TBD / In-Progress", "champion_team_id": None,
        "runner_up_name": "TBD", "finals_score": "TBD", "finals_mvp": "TBD",
        "season_mvp": "TBD", "scoring_leader": "TBD",
    },
    {
        "season_id": "2025-26", "decade": "2020s", "champion_name": "Oklahoma City Thunder", "champion_team_id": 1610612760,
        "runner_up_name": "Boston Celtics", "finals_score": "4-3", "finals_mvp": "Shai Gilgeous-Alexander",
        "season_mvp": "Shai Gilgeous-Alexander", "scoring_leader": "Luka Doncic (33.1 PPG)",
    },
    {
        "season_id": "2024-25", "decade": "2020s", "champion_name": "Oklahoma City Thunder", "champion_team_id": 1610612760,
        "runner_up_name": "Indiana Pacers", "finals_score": "4-3", "finals_mvp": "Shai Gilgeous-Alexander",
        "season_mvp": "Shai Gilgeous-Alexander", "scoring_leader": "Shai Gilgeous-Alexander (32.7 PPG)",
    },
    {
        "season_id": "2023-24", "decade": "2020s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Dallas Mavericks", "finals_score": "4-1", "finals_mvp": "Jaylen Brown",
        "season_mvp": "Nikola Jokic", "scoring_leader": "Luka Dončić (33.9 PPG)",
    },
    {
        "season_id": "2022-23", "decade": "2020s", "champion_name": "Denver Nuggets", "champion_team_id": 1610612743,
        "runner_up_name": "Miami Heat", "finals_score": "4-1", "finals_mvp": "Nikola Jokic",
        "season_mvp": "Joel Embiid", "scoring_leader": "Joel Embiid (33.1)",
    },
    {
        "season_id": "2021-22", "decade": "2020s", "champion_name": "Golden State Warriors", "champion_team_id": 1610612744,
        "runner_up_name": "Boston Celtics", "finals_score": "4-2", "finals_mvp": "Stephen Curry",
        "season_mvp": "Nikola Jokic", "scoring_leader": "Joel Embiid (30.6)",
    },
    {
        "season_id": "2020-21", "decade": "2020s", "champion_name": "Milwaukee Bucks", "champion_team_id": 1610612749,
        "runner_up_name": "Phoenix Suns", "finals_score": "4-2", "finals_mvp": "Giannis Antetokounmpo",
        "season_mvp": "Nikola Jokic", "scoring_leader": "Stephen Curry (32.0)",
    },
    {
        "season_id": "2019-20", "decade": "2020s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Miami Heat", "finals_score": "4-2", "finals_mvp": "LeBron James",
        "season_mvp": "Giannis Antetokounmpo", "scoring_leader": "James Harden (34.3)",
    },

    # 2010s
    {
        "season_id": "2018-19", "decade": "2010s", "champion_name": "Toronto Raptors", "champion_team_id": 1610612761,
        "runner_up_name": "Golden State Warriors", "finals_score": "4-2", "finals_mvp": "Kawhi Leonard",
        "season_mvp": "Giannis Antetokounmpo", "scoring_leader": "James Harden (36.1)",
    },
    {
        "season_id": "2017-18", "decade": "2010s", "champion_name": "Golden State Warriors", "champion_team_id": 1610612744,
        "runner_up_name": "Cleveland Cavaliers", "finals_score": "4-0", "finals_mvp": "Kevin Durant",
        "season_mvp": "James Harden", "scoring_leader": "James Harden (30.4)",
    },
    {
        "season_id": "2016-17", "decade": "2010s", "champion_name": "Golden State Warriors", "champion_team_id": 1610612744,
        "runner_up_name": "Cleveland Cavaliers", "finals_score": "4-1", "finals_mvp": "Kevin Durant",
        "season_mvp": "Russell Westbrook", "scoring_leader": "Russell Westbrook (31.6)",
    },
    {
        "season_id": "2015-16", "decade": "2010s", "champion_name": "Cleveland Cavaliers", "champion_team_id": 1610612739,
        "runner_up_name": "Golden State Warriors", "finals_score": "4-3", "finals_mvp": "LeBron James",
        "season_mvp": "Stephen Curry", "scoring_leader": "Stephen Curry (30.1)",
    },
    {
        "season_id": "2014-15", "decade": "2010s", "champion_name": "Golden State Warriors", "champion_team_id": 1610612744,
        "runner_up_name": "Cleveland Cavaliers", "finals_score": "4-2", "finals_mvp": "Andre Iguodala",
        "season_mvp": "Stephen Curry", "scoring_leader": "Russell Westbrook (28.1)",
    },
    {
        "season_id": "2013-14", "decade": "2010s", "champion_name": "San Antonio Spurs", "champion_team_id": 1610612759,
        "runner_up_name": "Miami Heat", "finals_score": "4-1", "finals_mvp": "Kawhi Leonard",
        "season_mvp": "Kevin Durant", "scoring_leader": "Kevin Durant (32.0)",
    },
    {
        "season_id": "2012-13", "decade": "2010s", "champion_name": "Miami Heat", "champion_team_id": 1610612748,
        "runner_up_name": "San Antonio Spurs", "finals_score": "4-3", "finals_mvp": "LeBron James",
        "season_mvp": "LeBron James", "scoring_leader": "Carmelo Anthony (28.7)",
    },
    {
        "season_id": "2011-12", "decade": "2010s", "champion_name": "Miami Heat", "champion_team_id": 1610612748,
        "runner_up_name": "Oklahoma City Thunder", "finals_score": "4-1", "finals_mvp": "LeBron James",
        "season_mvp": "LeBron James", "scoring_leader": "Kevin Durant (28.0)",
    },
    {
        "season_id": "2010-11", "decade": "2010s", "champion_name": "Dallas Mavericks", "champion_team_id": 1610612742,
        "runner_up_name": "Miami Heat", "finals_score": "4-2", "finals_mvp": "Dirk Nowitzki",
        "season_mvp": "Derrick Rose", "scoring_leader": "Kevin Durant (27.7)",
    },
    {
        "season_id": "2009-10", "decade": "2010s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Boston Celtics", "finals_score": "4-3", "finals_mvp": "Kobe Bryant",
        "season_mvp": "LeBron James", "scoring_leader": "Kevin Durant (30.1)",
    },

    # 2000s
    {
        "season_id": "2008-09", "decade": "2000s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Orlando Magic", "finals_score": "4-1", "finals_mvp": "Kobe Bryant",
        "season_mvp": "LeBron James", "scoring_leader": "Dwyane Wade (30.2)",
    },
    {
        "season_id": "2007-08", "decade": "2000s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-2", "finals_mvp": "Paul Pierce",
        "season_mvp": "Kobe Bryant", "scoring_leader": "LeBron James (30.0)",
    },
    {
        "season_id": "2006-07", "decade": "2000s", "champion_name": "San Antonio Spurs", "champion_team_id": 1610612759,
        "runner_up_name": "Cleveland Cavaliers", "finals_score": "4-0", "finals_mvp": "Tony Parker",
        "season_mvp": "Dirk Nowitzki", "scoring_leader": "Kobe Bryant (31.6)",
    },
    {
        "season_id": "2005-06", "decade": "2000s", "champion_name": "Miami Heat", "champion_team_id": 1610612748,
        "runner_up_name": "Dallas Mavericks", "finals_score": "4-2", "finals_mvp": "Dwyane Wade",
        "season_mvp": "Steve Nash", "scoring_leader": "Kobe Bryant (35.4)",
    },
    {
        "season_id": "2004-05", "decade": "2000s", "champion_name": "San Antonio Spurs", "champion_team_id": 1610612759,
        "runner_up_name": "Detroit Pistons", "finals_score": "4-3", "finals_mvp": "Tim Duncan",
        "season_mvp": "Steve Nash", "scoring_leader": "Allen Iverson (30.7)",
    },
    {
        "season_id": "2003-04", "decade": "2000s", "champion_name": "Detroit Pistons", "champion_team_id": 1610612765,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-1", "finals_mvp": "Chauncey Billups",
        "season_mvp": "Kevin Garnett", "scoring_leader": "Tracy McGrady (28.0)",
    },
    {
        "season_id": "2002-03", "decade": "2000s", "champion_name": "San Antonio Spurs", "champion_team_id": 1610612759,
        "runner_up_name": "New Jersey Nets", "finals_score": "4-2", "finals_mvp": "Tim Duncan",
        "season_mvp": "Tim Duncan", "scoring_leader": "Tracy McGrady (32.1)",
    },
    {
        "season_id": "2001-02", "decade": "2000s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "New Jersey Nets", "finals_score": "4-0", "finals_mvp": "Shaquille O'Neal",
        "season_mvp": "Tim Duncan", "scoring_leader": "Allen Iverson (31.4)",
    },
    {
        "season_id": "2000-01", "decade": "2000s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Philadelphia 76ers", "finals_score": "4-1", "finals_mvp": "Shaquille O'Neal",
        "season_mvp": "Allen Iverson", "scoring_leader": "Allen Iverson (31.1)",
    },
    {
        "season_id": "1999-00", "decade": "2000s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Indiana Pacers", "finals_score": "4-2", "finals_mvp": "Shaquille O'Neal",
        "season_mvp": "Shaquille O'Neal", "scoring_leader": "Shaquille O'Neal (29.7)",
    },

    # 1990s
    {
        "season_id": "1998-99", "decade": "1990s", "champion_name": "San Antonio Spurs", "champion_team_id": 1610612759,
        "runner_up_name": "New York Knicks", "finals_score": "4-1", "finals_mvp": "Tim Duncan",
        "season_mvp": "Karl Malone", "scoring_leader": "Allen Iverson (26.8)",
    },
    {
        "season_id": "1997-98", "decade": "1990s", "champion_name": "Chicago Bulls", "champion_team_id": 1610612741,
        "runner_up_name": "Utah Jazz", "finals_score": "4-2", "finals_mvp": "Michael Jordan",
        "season_mvp": "Michael Jordan", "scoring_leader": "Michael Jordan (28.7)",
    },
    {
        "season_id": "1996-97", "decade": "1990s", "champion_name": "Chicago Bulls", "champion_team_id": 1610612741,
        "runner_up_name": "Utah Jazz", "finals_score": "4-2", "finals_mvp": "Michael Jordan",
        "season_mvp": "Karl Malone", "scoring_leader": "Michael Jordan (29.6)",
    },
    {
        "season_id": "1995-96", "decade": "1990s", "champion_name": "Chicago Bulls", "champion_team_id": 1610612741,
        "runner_up_name": "Seattle SuperSonics", "finals_score": "4-2", "finals_mvp": "Michael Jordan",
        "season_mvp": "Michael Jordan", "scoring_leader": "Michael Jordan (30.4)",
    },
    {
        "season_id": "1994-95", "decade": "1990s", "champion_name": "Houston Rockets", "champion_team_id": 1610612745,
        "runner_up_name": "Orlando Magic", "finals_score": "4-0", "finals_mvp": "Hakeem Olajuwon",
        "season_mvp": "David Robinson", "scoring_leader": "Shaquille O'Neal (29.3)",
    },
    {
        "season_id": "1993-94", "decade": "1990s", "champion_name": "Houston Rockets", "champion_team_id": 1610612745,
        "runner_up_name": "New York Knicks", "finals_score": "4-3", "finals_mvp": "Hakeem Olajuwon",
        "season_mvp": "Hakeem Olajuwon", "scoring_leader": "David Robinson (29.8)",
    },
    {
        "season_id": "1992-93", "decade": "1990s", "champion_name": "Chicago Bulls", "champion_team_id": 1610612741,
        "runner_up_name": "Phoenix Suns", "finals_score": "4-2", "finals_mvp": "Michael Jordan",
        "season_mvp": "Charles Barkley", "scoring_leader": "Michael Jordan (32.6)",
    },
    {
        "season_id": "1991-92", "decade": "1990s", "champion_name": "Chicago Bulls", "champion_team_id": 1610612741,
        "runner_up_name": "Portland Trail Blazers", "finals_score": "4-2", "finals_mvp": "Michael Jordan",
        "season_mvp": "Michael Jordan", "scoring_leader": "Michael Jordan (30.1)",
    },
    {
        "season_id": "1990-91", "decade": "1990s", "champion_name": "Chicago Bulls", "champion_team_id": 1610612741,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-1", "finals_mvp": "Michael Jordan",
        "season_mvp": "Michael Jordan", "scoring_leader": "Michael Jordan (31.5)",
    },
    {
        "season_id": "1989-90", "decade": "1990s", "champion_name": "Detroit Pistons", "champion_team_id": 1610612765,
        "runner_up_name": "Portland Trail Blazers", "finals_score": "4-1", "finals_mvp": "Isiah Thomas",
        "season_mvp": "Magic Johnson", "scoring_leader": "Michael Jordan (33.6)",
    },

    # 1980s
    {
        "season_id": "1988-89", "decade": "1980s", "champion_name": "Detroit Pistons", "champion_team_id": 1610612765,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-0", "finals_mvp": "Joe Dumars",
        "season_mvp": "Magic Johnson", "scoring_leader": "Michael Jordan (32.5)",
    },
    {
        "season_id": "1987-88", "decade": "1980s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Detroit Pistons", "finals_score": "4-3", "finals_mvp": "James Worthy",
        "season_mvp": "Michael Jordan", "scoring_leader": "Michael Jordan (35.0)",
    },
    {
        "season_id": "1986-87", "decade": "1980s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Boston Celtics", "finals_score": "4-2", "finals_mvp": "Magic Johnson",
        "season_mvp": "Magic Johnson", "scoring_leader": "Michael Jordan (37.1)",
    },
    {
        "season_id": "1985-86", "decade": "1980s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Houston Rockets", "finals_score": "4-2", "finals_mvp": "Larry Bird",
        "season_mvp": "Larry Bird", "scoring_leader": "Dominique Wilkins (30.3)",
    },
    {
        "season_id": "1984-85", "decade": "1980s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Boston Celtics", "finals_score": "4-2", "finals_mvp": "Kareem Abdul-Jabbar",
        "season_mvp": "Larry Bird", "scoring_leader": "Bernard King (32.9)",
    },
    {
        "season_id": "1983-84", "decade": "1980s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-3", "finals_mvp": "Larry Bird",
        "season_mvp": "Larry Bird", "scoring_leader": "Adrian Dantley (30.6)",
    },
    {
        "season_id": "1982-83", "decade": "1980s", "champion_name": "Philadelphia 76ers", "champion_team_id": 1610612755,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-0", "finals_mvp": "Moses Malone",
        "season_mvp": "Moses Malone", "scoring_leader": "Alex English (28.4)",
    },
    {
        "season_id": "1981-82", "decade": "1980s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Philadelphia 76ers", "finals_score": "4-2", "finals_mvp": "Magic Johnson",
        "season_mvp": "Moses Malone", "scoring_leader": "George Gervin (32.3)",
    },
    {
        "season_id": "1980-81", "decade": "1980s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Houston Rockets", "finals_score": "4-2", "finals_mvp": "Cedric Maxwell",
        "season_mvp": "Julius Erving", "scoring_leader": "Adrian Dantley (30.7)",
    },
    {
        "season_id": "1979-80", "decade": "1980s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Philadelphia 76ers", "finals_score": "4-2", "finals_mvp": "Magic Johnson",
        "season_mvp": "Kareem Abdul-Jabbar", "scoring_leader": "George Gervin (33.1)",
    },

    # 1970s
    {
        "season_id": "1978-79", "decade": "1970s", "champion_name": "Seattle SuperSonics", "champion_team_id": 1610612760,
        "runner_up_name": "Washington Bullets", "finals_score": "4-1", "finals_mvp": "Dennis Johnson",
        "season_mvp": "Moses Malone", "scoring_leader": "George Gervin (29.6)",
    },
    {
        "season_id": "1977-78", "decade": "1970s", "champion_name": "Washington Bullets", "champion_team_id": 1610612764,
        "runner_up_name": "Seattle SuperSonics", "finals_score": "4-3", "finals_mvp": "Wes Unseld",
        "season_mvp": "Bill Walton", "scoring_leader": "George Gervin (27.2)",
    },
    {
        "season_id": "1976-77", "decade": "1970s", "champion_name": "Portland Trail Blazers", "champion_team_id": 1610612757,
        "runner_up_name": "Philadelphia 76ers", "finals_score": "4-2", "finals_mvp": "Bill Walton",
        "season_mvp": "Kareem Abdul-Jabbar", "scoring_leader": "Pete Maravich (31.1)",
    },
    {
        "season_id": "1975-76", "decade": "1970s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Phoenix Suns", "finals_score": "4-2", "finals_mvp": "Jo Jo White",
        "season_mvp": "Kareem Abdul-Jabbar", "scoring_leader": "Bob McAdoo (31.1)",
    },
    {
        "season_id": "1974-75", "decade": "1970s", "champion_name": "Golden State Warriors", "champion_team_id": 1610612744,
        "runner_up_name": "Washington Bullets", "finals_score": "4-0", "finals_mvp": "Rick Barry",
        "season_mvp": "Bob McAdoo", "scoring_leader": "Bob McAdoo (34.5)",
    },
    {
        "season_id": "1973-74", "decade": "1970s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Milwaukee Bucks", "finals_score": "4-3", "finals_mvp": "John Havlicek",
        "season_mvp": "Kareem Abdul-Jabbar", "scoring_leader": "Bob McAdoo (30.6)",
    },
    {
        "season_id": "1972-73", "decade": "1970s", "champion_name": "New York Knicks", "champion_team_id": 1610612752,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-1", "finals_mvp": "Willis Reed",
        "season_mvp": "Dave Cowens", "scoring_leader": "Nate Archibald (34.0)",
    },
    {
        "season_id": "1971-72", "decade": "1970s", "champion_name": "Los Angeles Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "New York Knicks", "finals_score": "4-1", "finals_mvp": "Wilt Chamberlain",
        "season_mvp": "Kareem Abdul-Jabbar", "scoring_leader": "Kareem Abdul-Jabbar (34.8)",
    },
    {
        "season_id": "1970-71", "decade": "1970s", "champion_name": "Milwaukee Bucks", "champion_team_id": 1610612749,
        "runner_up_name": "Baltimore Bullets", "finals_score": "4-0", "finals_mvp": "Kareem Abdul-Jabbar",
        "season_mvp": "Kareem Abdul-Jabbar", "scoring_leader": "Kareem Abdul-Jabbar (31.7)",
    },
    {
        "season_id": "1969-70", "decade": "1970s", "champion_name": "New York Knicks", "champion_team_id": 1610612752,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-3", "finals_mvp": "Willis Reed",
        "season_mvp": "Willis Reed", "scoring_leader": "Jerry West (31.2)",
    },

    # 1960s
    {
        "season_id": "1968-69", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-3", "finals_mvp": "Jerry West",
        "season_mvp": "Wes Unseld", "scoring_leader": "Elvin Hayes (28.4)",
    },
    {
        "season_id": "1967-68", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-2", "finals_mvp": None,
        "season_mvp": "Wilt Chamberlain", "scoring_leader": "Dave Bing (27.1)",
    },
    {
        "season_id": "1966-67", "decade": "1960s", "champion_name": "Philadelphia 76ers", "champion_team_id": 1610612755,
        "runner_up_name": "San Francisco Warriors", "finals_score": "4-2", "finals_mvp": None,
        "season_mvp": "Wilt Chamberlain", "scoring_leader": "Rick Barry (35.6)",
    },
    {
        "season_id": "1965-66", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": "Wilt Chamberlain", "scoring_leader": "Wilt Chamberlain (33.5)",
    },
    {
        "season_id": "1964-65", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-1", "finals_mvp": None,
        "season_mvp": "Bill Russell", "scoring_leader": "Wilt Chamberlain (34.7)",
    },
    {
        "season_id": "1963-64", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "San Francisco Warriors", "finals_score": "4-1", "finals_mvp": None,
        "season_mvp": "Oscar Robertson", "scoring_leader": "Wilt Chamberlain (36.5)",
    },
    {
        "season_id": "1962-63", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-2", "finals_mvp": None,
        "season_mvp": "Bill Russell", "scoring_leader": "Wilt Chamberlain (44.8)",
    },
    {
        "season_id": "1961-62", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Los Angeles Lakers", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": "Bill Russell", "scoring_leader": "Wilt Chamberlain (50.4)",
    },
    {
        "season_id": "1960-61", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "St. Louis Hawks", "finals_score": "4-1", "finals_mvp": None,
        "season_mvp": "Bill Russell", "scoring_leader": "Wilt Chamberlain (38.4)",
    },
    {
        "season_id": "1959-60", "decade": "1960s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "St. Louis Hawks", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": "Wilt Chamberlain", "scoring_leader": "Wilt Chamberlain (37.6)",
    },

    # 1950s & 40s
    {
        "season_id": "1958-59", "decade": "1950s & 40s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "Minneapolis Lakers", "finals_score": "4-0", "finals_mvp": None,
        "season_mvp": "Bob Pettit", "scoring_leader": "Bob Pettit (29.2)",
    },
    {
        "season_id": "1957-58", "decade": "1950s & 40s", "champion_name": "St. Louis Hawks", "champion_team_id": 1610612737,
        "runner_up_name": "Boston Celtics", "finals_score": "4-2", "finals_mvp": None,
        "season_mvp": "Bill Russell", "scoring_leader": "George Yardley (27.8)",
    },
    {
        "season_id": "1956-57", "decade": "1950s & 40s", "champion_name": "Boston Celtics", "champion_team_id": 1610612738,
        "runner_up_name": "St. Louis Hawks", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": "Bob Cousy", "scoring_leader": "Paul Arizin (25.6)",
    },
    {
        "season_id": "1955-56", "decade": "1950s & 40s", "champion_name": "Philadelphia Warriors", "champion_team_id": 1610612744,
        "runner_up_name": "Fort Wayne Pistons", "finals_score": "4-1", "finals_mvp": None,
        "season_mvp": "Bob Pettit", "scoring_leader": "Bob Pettit (25.7)",
    },
    {
        "season_id": "1954-55", "decade": "1950s & 40s", "champion_name": "Syracuse Nationals", "champion_team_id": 1610612755,
        "runner_up_name": "Fort Wayne Pistons", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "Neil Johnston (22.7)",
    },
    {
        "season_id": "1953-54", "decade": "1950s & 40s", "champion_name": "Minneapolis Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Syracuse Nationals", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "Neil Johnston (24.4)",
    },
    {
        "season_id": "1952-53", "decade": "1950s & 40s", "champion_name": "Minneapolis Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "New York Knicks", "finals_score": "4-1", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "Neil Johnston (22.3)",
    },
    {
        "season_id": "1951-52", "decade": "1950s & 40s", "champion_name": "Minneapolis Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "New York Knicks", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "Paul Arizin (25.4)",
    },
    {
        "season_id": "1950-51", "decade": "1950s & 40s", "champion_name": "Rochester Royals", "champion_team_id": 1610612758,
        "runner_up_name": "New York Knicks", "finals_score": "4-3", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "George Mikan (28.4)",
    },
    {
        "season_id": "1949-50", "decade": "1950s & 40s", "champion_name": "Minneapolis Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Syracuse Nationals", "finals_score": "4-2", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "George Mikan (27.4)",
    },
    {
        "season_id": "1948-49", "decade": "1950s & 40s", "champion_name": "Minneapolis Lakers", "champion_team_id": 1610612747,
        "runner_up_name": "Washington Capitols", "finals_score": "4-2", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "George Mikan (28.3)",
    },
    {
        "season_id": "1947-48", "decade": "1950s & 40s", "champion_name": "Baltimore Bullets", "champion_team_id": None,
        "runner_up_name": "Philadelphia Warriors", "finals_score": "4-2", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "Joe Fulks (22.1)",
    },
    {
        "season_id": "1946-47", "decade": "1950s & 40s", "champion_name": "Philadelphia Warriors", "champion_team_id": 1610612744,
        "runner_up_name": "Chicago Stags", "finals_score": "4-1", "finals_mvp": None,
        "season_mvp": None, "scoring_leader": "Joe Fulks (23.2)",
    },
]
