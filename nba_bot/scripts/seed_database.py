"""Database seeding script: populates SQLite database with teams, players, archive, and league context."""
import argparse
import asyncio
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nba_api.stats.static import players as nba_players, teams as nba_teams

from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from bot.database.seed_archive_data import HISTORICAL_SEASONS
from bot.database.seed_league_context import seed_league_context_data
from bot.database.session import get_session, init_db

# 30 NBA Teams Conference & Division metadata mapping
TEAM_CONFERENCE_DIVISION: dict[str, tuple[str, str]] = {
    # Eastern Conference
    # Atlantic
    "BOS": ("East", "Atlantic"),
    "BKN": ("East", "Atlantic"),
    "NYK": ("East", "Atlantic"),
    "PHI": ("East", "Atlantic"),
    "TOR": ("East", "Atlantic"),
    # Central
    "CHI": ("East", "Central"),
    "CLE": ("East", "Central"),
    "DET": ("East", "Central"),
    "IND": ("East", "Central"),
    "MIL": ("East", "Central"),
    # Southeast
    "ATL": ("East", "Southeast"),
    "CHA": ("East", "Southeast"),
    "MIA": ("East", "Southeast"),
    "ORL": ("East", "Southeast"),
    "WAS": ("East", "Southeast"),

    # Western Conference
    # Northwest
    "DEN": ("West", "Northwest"),
    "MIN": ("West", "Northwest"),
    "OKC": ("West", "Northwest"),
    "POR": ("West", "Northwest"),
    "UTA": ("West", "Northwest"),
    # Pacific
    "GSW": ("West", "Pacific"),
    "LAC": ("West", "Pacific"),
    "LAL": ("West", "Pacific"),
    "PHX": ("West", "Pacific"),
    "SAC": ("West", "Pacific"),
    # Southwest
    "DAL": ("West", "Southwest"),
    "HOU": ("West", "Southwest"),
    "MEM": ("West", "Southwest"),
    "NOP": ("West", "Southwest"),
    "SAS": ("West", "Southwest"),
}


async def seed_teams(team_repo: TeamRepository) -> int:
    """Fetch teams from nba_api and seed teams table via TeamRepository.

    Args:
        team_repo: Initialized TeamRepository instance.

    Returns:
        Total number of teams in the database.
    """
    raw_teams = nba_teams.get_teams()
    print(f"📦 Загрузка команд из nba_api: получено {len(raw_teams)} клубов.")

    teams_data = []
    for t in raw_teams:
        abbr = t["abbreviation"]
        conf, div = TEAM_CONFERENCE_DIVISION.get(abbr, ("Unknown", "Unknown"))
        teams_data.append({
            "id": t["id"],
            "full_name": t["full_name"],
            "abbreviation": abbr,
            "conference": conf,
            "division": div,
        })

    await team_repo.bulk_upsert(teams_data)
    count = await team_repo.count()
    print(f"✅ Таблица teams успешно заполнена: {count} записей.")
    return count


async def seed_players(player_repo: PlayerRepository) -> int:
    """Fetch players from nba_api and seed players table via PlayerRepository.

    Args:
        player_repo: Initialized PlayerRepository instance.

    Returns:
        Total number of players in the database.
    """
    raw_players = nba_players.get_players()
    print(f"📦 Загрузка игроков из nba_api: получено {len(raw_players)} баскетболистов.")

    players_data = []
    for p in raw_players:
        players_data.append({
            "id": p["id"],
            "full_name": p["full_name"],
            "first_name": p.get("first_name", ""),
            "last_name": p.get("last_name", ""),
            "is_active": bool(p.get("is_active", False)),
            "team_id": p.get("team_id"),
        })

    await player_repo.bulk_upsert(players_data, chunk_size=500)
    count = await player_repo.count()
    print(f"✅ Таблица players успешно заполнена: {count} записей.")
    return count


async def seed_archive(archive_repo: ArchiveRepository) -> int:
    """Seed historical seasons archive (1946–2024).

    Args:
        archive_repo: Initialized ArchiveRepository instance.

    Returns:
        Total number of historical season records.
    """
    print("⏳ Заполнение таблицы season_archives историческими данными...")
    await archive_repo.bulk_upsert(HISTORICAL_SEASONS)
    count = await archive_repo.count()
    print(f"✅ Таблица season_archives успешно заполнена: {count} записей.")
    return count


async def main(target: str = "all") -> None:
    """Initialize DB schema and run seeding for specified target.

    Args:
        target: Seeding target ('all', 'players', 'teams', 'archive', 'league_context').
    """
    print(f"🚀 Старт инициализации базы данных NBA (цель: {target})...")
    await init_db()
    print("✅ Схема базы данных (таблицы) успешно проверена/создана.")

    summary_lines = []

    async with get_session() as session:
        if target in ("all", "teams"):
            team_repo = TeamRepository(session)
            teams_count = await seed_teams(team_repo)
            summary_lines.append(f" - Команд (teams): {teams_count}")

        if target in ("all", "players"):
            player_repo = PlayerRepository(session)
            players_count = await seed_players(player_repo)
            summary_lines.append(f" - Игроков (players): {players_count}")

        if target in ("all", "archive"):
            archive_repo = ArchiveRepository(session)
            archive_count = await seed_archive(archive_repo)
            summary_lines.append(f" - Исторических сезонов (archives): {archive_count}")

        if target in ("all", "league_context"):
            league_context_count = await seed_league_context_data(session)
            summary_lines.append(f" - Контекст лиги (league_context): {league_context_count}")

    print("\n🎉 Сидинг базы данных успешно завершен!")
    print("📊 Итоговая статистика:\n" + "\n".join(summary_lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NBA Bot database seeding script")
    parser.add_argument(
        "--target",
        choices=["all", "players", "teams", "archive", "league_context"],
        default="all",
        help="Specify which dataset to seed into SQLite database (default: all)",
    )
    args = parser.parse_args()
    asyncio.run(main(target=args.target))
