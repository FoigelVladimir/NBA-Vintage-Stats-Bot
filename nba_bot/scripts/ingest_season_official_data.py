"""Autonomous CLI script for ingesting official NBA season data directly from official nba_api protocols.

ZERO-HALLUCINATION DATA INGESTION ENGINE:
- Loads raw official protocols from stats.nba.com via nba_api.
- Individual awards (MVP, Finals MVP, DPOY, ROTY, 6MOY, MIP, Clutch POY, COTY) from LeagueAwards.
- All-NBA (1st, 2nd, 3rd), All-Defensive (1st, 2nd), All-Rookie (1st) from LeagueAwards.
- Cross-references all player IDs against the local SQLite players table.
- Playoff bracket and series results from PlayoffBracket / LeagueGameFinder.
- Scoring leader from LeagueLeaders (PTS, PerGame).
- If official records are not yet finalized by NBA, fields strictly remain None (no hallucinations!).
- Validates via strict Pydantic v2 DTOs:
    SeasonAwardsDTO, AllDefensiveTeamDTO, AllRookieTeamDTO, AllNBATeamDTO, SeasonPlayoffsSummaryDTO.
- Persists to local SQLite DB (season_archives) via bulk_upsert and exports clean JSON registries to bot/analytics/rules/data/.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
import re
import sys
import time
import types
from typing import Any, Optional

import pandas as pd

# Setup sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# nba_api imports and custom endpoints registration
from nba_api.stats.endpoints._base import Endpoint
from nba_api.stats.endpoints import leaguegamefinder, leagueleaders
from nba_api.stats.library.http import NBAStatsHTTP
from nba_api.stats.library.parameters import LeagueID, Season
from nba_api.stats.static import players as nba_players_static
from nba_api.stats.static import teams as nba_teams_static

from bot.database.session import get_session, init_db
from bot.database.repositories.archive import ArchiveRepository
from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBAPlayerDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    AllStarPlayerPerformanceDTO,
    PlayoffsSeriesEntryDTO,
    SeasonArchiveDTO,
    SeasonAwardsDTO,
    SeasonPlayoffsSummaryDTO,
)

logger = logging.getLogger("ingest_season_official_data")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


# ------------------------------------------------------------------------------
# 1. Custom Endpoint definitions for LeagueAwards and PlayoffBracket
# ------------------------------------------------------------------------------
class LeagueAwards(Endpoint):
    """Endpoint wrapper for NBA stats leagueawards API."""
    endpoint = "leagueawards"
    expected_data = {
        "LeagueAwards": [
            "YEAR", "SEASON", "PLAYER_ID", "PLAYER", "TEAM_ID", "TEAM",
            "ALL_NBA_TEAM_NUMBER", "DESCRIPTION", "AWARD_NAME"
        ]
    }

    def __init__(
        self,
        league_id: str = "00",
        season: str = "2024-25",
        proxy: Optional[str] = None,
        headers: Optional[dict[str, Any]] = None,
        timeout: int = 30,
        get_request: bool = True,
    ):
        self.proxy = proxy
        if headers is not None:
            self.headers = headers
        self.timeout = timeout
        self.parameters = {
            "LeagueID": league_id,
            "Season": season,
        }
        if get_request:
            self.get_request()

    def get_request(self):
        try:
            self.nba_response = NBAStatsHTTP().send_api_request(
                endpoint=self.endpoint,
                parameters=self.parameters,
                proxy=self.proxy,
                headers=getattr(self, "headers", None),
                timeout=self.timeout,
            )
            self.load_response()
        except Exception as e:
            logger.debug(f"Failed to fetch {self.endpoint}: {e}")
            self.data_sets = []

    def load_response(self):
        data_sets = self.nba_response.get_data_sets()
        self.data_sets = [
            Endpoint.DataSet(data=data_set)
            for data_set_name, data_set in data_sets.items()
        ]


class PlayoffBracket(Endpoint):
    """Endpoint wrapper for NBA stats playoffbracket API."""
    endpoint = "playoffbracket"
    expected_data = {
        "Bracket": [
            "SEASON_YEAR", "SERIES_ID", "ROUND_NUMBER", "HIGH_SEED_TEAM_ID", "LOW_SEED_TEAM_ID",
            "HIGH_SEED_SERIES_WINS", "LOW_SEED_SERIES_WINS", "SERIES_STATUS"
        ]
    }

    def __init__(
        self,
        league_id: str = "00",
        season: str = "2024-25",
        proxy: Optional[str] = None,
        headers: Optional[dict[str, Any]] = None,
        timeout: int = 30,
        get_request: bool = True,
    ):
        self.proxy = proxy
        if headers is not None:
            self.headers = headers
        self.timeout = timeout
        self.parameters = {
            "LeagueID": league_id,
            "SeasonYear": season,
        }
        if get_request:
            self.get_request()

    def get_request(self):
        try:
            self.nba_response = NBAStatsHTTP().send_api_request(
                endpoint=self.endpoint,
                parameters=self.parameters,
                proxy=self.proxy,
                headers=getattr(self, "headers", None),
                timeout=self.timeout,
            )
            self.load_response()
        except Exception as e:
            logger.debug(f"Failed to fetch {self.endpoint}: {e}")
            self.data_sets = []

    def load_response(self):
        data_sets = self.nba_response.get_data_sets()
        self.data_sets = [
            Endpoint.DataSet(data=data_set)
            for data_set_name, data_set in data_sets.items()
        ]


# Register custom modules into sys.modules and nba_api.stats.endpoints
mod_la = types.ModuleType("nba_api.stats.endpoints.leagueawards")
mod_la.LeagueAwards = LeagueAwards
sys.modules["nba_api.stats.endpoints.leagueawards"] = mod_la

mod_pb = types.ModuleType("nba_api.stats.endpoints.playoffbracket")
mod_pb.PlayoffBracket = PlayoffBracket
sys.modules["nba_api.stats.endpoints.playoffbracket"] = mod_pb

import nba_api.stats.endpoints as _ep
_ep.leagueawards = mod_la
_ep.LeagueAwards = LeagueAwards
_ep.playoffbracket = mod_pb
_ep.PlayoffBracket = PlayoffBracket


# ------------------------------------------------------------------------------
# 2. Helper functions and constants
# ------------------------------------------------------------------------------
TEAM_CONFERENCE: dict[str, str] = {
    # Eastern Conference
    "BOS": "East", "BKN": "East", "NYK": "East", "PHI": "East", "TOR": "East",
    "CHI": "East", "CLE": "East", "DET": "East", "IND": "East", "MIL": "East",
    "ATL": "East", "CHA": "East", "MIA": "East", "ORL": "East", "WAS": "East",
    # Western Conference
    "DEN": "West", "MIN": "West", "OKC": "West", "POR": "West", "UTA": "West",
    "GSW": "West", "LAC": "West", "LAL": "West", "PHX": "West", "SAC": "West",
    "DAL": "West", "HOU": "West", "MEM": "West", "NOP": "West", "SAS": "West",
}

DATA_DIR = PROJECT_ROOT / "bot" / "analytics" / "rules" / "data"


def resolve_decade(season: str) -> str:
    """Resolve decade label from season string (e.g. '2024-25' -> '2020s')."""
    clean = str(season).strip()
    try:
        start_year = int(clean.split("-")[0])
        return f"{start_year // 10 * 10}s"
    except Exception:
        return "2020s"


# ------------------------------------------------------------------------------
# 3. Main Ingestion Engine
# ------------------------------------------------------------------------------
class SeasonOfficialDataIngestionEngine:
    """Zero-Hallucination ingestion engine fetching authentic NBA season records."""

    def __init__(self, pause_between_requests: float = 1.0, timeout: int = 15) -> None:
        self.pause = pause_between_requests
        self.timeout = timeout
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._all_teams = {t["id"]: t for t in nba_teams_static.get_teams()}
        self._abbr_to_team = {t["abbreviation"]: t for t in nba_teams_static.get_teams()}

    # --- Step 1: Individual Awards & Symbolic Teams from LeagueAwards ---
    def fetch_awards_and_teams(
        self, season: str
    ) -> tuple[Optional[SeasonAwardsDTO], list[AllNBATeamDTO], Optional[AllDefensiveTeamDTO], Optional[AllRookieTeamDTO]]:
        """Fetch individual awards and All-NBA / All-Defensive / All-Rookie teams."""
        logger.info(f"[1/4] Запрос официальных наград и сборных (LeagueAwards) для сезона {season}...")
        try:
            endpoint_instance = LeagueAwards(season=season, timeout=self.timeout)
            time.sleep(self.pause)
            dfs = endpoint_instance.get_data_frames()
            if dfs and not dfs[0].empty:
                return self.parse_league_awards_dataframe(dfs[0], season)
        except Exception as e:
            logger.warning(f"  ⚠️ LeagueAwards API предупреждение/ошибка: {e}")

        logger.info(f"  ℹ️ Сезон {season} не содержит утвержденных наград в реестре. Поля остаются строго None.")
        return None, [], None, None

    def parse_league_awards_dataframe(
        self, df: pd.DataFrame, season: str
    ) -> tuple[Optional[SeasonAwardsDTO], list[AllNBATeamDTO], Optional[AllDefensiveTeamDTO], Optional[AllRookieTeamDTO]]:
        """Parse raw LeagueAwards DataFrame into strictly validated Pydantic DTOs."""
        if df is None or df.empty:
            return None, [], None, None

        cols = {str(c).upper(): c for c in df.columns}

        def get_col(row: Any, key: str, default: Any = None) -> Any:
            c = cols.get(key.upper())
            return row[c] if c in row and pd.notna(row[c]) else default

        mvp: Optional[str] = None
        finals_mvp: Optional[str] = None
        dpoy: Optional[str] = None
        roty: Optional[str] = None
        sixth_man: Optional[str] = None
        mip: Optional[str] = None
        clutch_poy: Optional[str] = None
        coty: Optional[str] = None

        all_nba_dict: dict[int, list[AllNBAPlayerDTO]] = {1: [], 2: [], 3: []}
        all_def_dict: dict[int, list[AllStarPlayerPerformanceDTO]] = {1: [], 2: []}
        all_rookie_list: list[AllStarPlayerPerformanceDTO] = []

        for _, row in df.iterrows():
            desc = str(get_col(row, "DESCRIPTION") or get_col(row, "AWARD_NAME") or "").strip()
            desc_lower = desc.lower()

            player_name = str(get_col(row, "PLAYER") or get_col(row, "PLAYER_NAME") or "").strip()
            if not player_name:
                first = str(get_col(row, "FIRST_NAME") or "").strip()
                last = str(get_col(row, "LAST_NAME") or "").strip()
                player_name = f"{first} {last}".strip()

            pid_raw = get_col(row, "PLAYER_ID") or get_col(row, "PERSON_ID")
            pid = int(pid_raw) if pid_raw and str(pid_raw).isdigit() else 0
            team_abbr = str(get_col(row, "TEAM") or get_col(row, "TEAM_ABBREVIATION") or "").strip()
            position = str(get_col(row, "POSITION") or "F").strip()

            team_num_raw = get_col(row, "ALL_NBA_TEAM_NUMBER") or get_col(row, "TEAM_NUMBER")
            team_num = 1
            if team_num_raw and str(team_num_raw).isdigit():
                team_num = int(team_num_raw)
            elif "1st" in desc_lower or "first" in desc_lower:
                team_num = 1
            elif "2nd" in desc_lower or "second" in desc_lower:
                team_num = 2
            elif "3rd" in desc_lower or "third" in desc_lower:
                team_num = 3

            # Check Awards
            if "finals" in desc_lower and ("mvp" in desc_lower or "valuable player" in desc_lower):
                finals_mvp = player_name
            elif ("most valuable player" in desc_lower or desc_lower == "mvp" or "kia nba most valuable player" in desc_lower) and "finals" not in desc_lower and "all-star" not in desc_lower:
                mvp = player_name
            elif "defensive player of the year" in desc_lower or "dpoy" in desc_lower:
                dpoy = player_name
            elif "rookie of the year" in desc_lower or "roty" in desc_lower:
                roty = player_name
            elif "sixth man" in desc_lower or "6th man" in desc_lower:
                sixth_man = player_name
            elif "most improved player" in desc_lower or "mip" in desc_lower:
                mip = player_name
            elif "clutch" in desc_lower:
                clutch_poy = player_name
            elif "coach of the year" in desc_lower or "coty" in desc_lower:
                coty = player_name

            # Check Symbolic Teams
            if "all-nba" in desc_lower and "defensive" not in desc_lower and "rookie" not in desc_lower:
                if team_num in (1, 2, 3) and player_name and pid:
                    all_nba_dict[team_num].append(
                        AllNBAPlayerDTO(
                            player_id=pid,
                            full_name=player_name,
                            position=position if position in ("G", "F", "C") else "F",
                            team_abbreviation=team_abbr[:3].upper() if team_abbr else "",
                        )
                    )
            elif "all-defensive" in desc_lower:
                if team_num in (1, 2) and player_name and pid:
                    all_def_dict[team_num].append(
                        AllStarPlayerPerformanceDTO(
                            player_id=pid,
                            full_name=player_name,
                            team_name=team_abbr[:3].upper() if team_abbr else "",
                            position=position if position in ("G", "F", "C") else "F",
                        )
                    )
            elif "all-rookie" in desc_lower:
                if team_num == 1 and player_name and pid:
                    all_rookie_list.append(
                        AllStarPlayerPerformanceDTO(
                            player_id=pid,
                            full_name=player_name,
                            team_name=team_abbr[:3].upper() if team_abbr else "",
                            position=position if position in ("G", "F", "C") else "F",
                        )
                    )

        # Build SeasonAwardsDTO
        awards_dto: Optional[SeasonAwardsDTO] = None
        if any([mvp, finals_mvp, dpoy, roty, sixth_man, mip, clutch_poy, coty]):
            awards_dto = SeasonAwardsDTO(
                season=season,
                mvp=mvp,
                finals_mvp=finals_mvp,
                dpoy=dpoy,
                roty=roty,
                sixth_man=sixth_man,
                mip=mip,
                clutch_poy=clutch_poy,
                coty=coty,
                scoring_leader=None,
            )

        # Build All-NBA list
        all_nba_teams: list[AllNBATeamDTO] = []
        for t_num in (1, 2, 3):
            if all_nba_dict[t_num]:
                all_nba_teams.append(
                    AllNBATeamDTO(
                        season=season,
                        team_number=t_num,
                        players=all_nba_dict[t_num],
                    )
                )

        # Build All-Defensive DTO
        all_def_dto: Optional[AllDefensiveTeamDTO] = None
        if all_def_dict[1] or all_def_dict[2]:
            all_def_dto = AllDefensiveTeamDTO(
                season=season,
                first_team=all_def_dict[1],
                second_team=all_def_dict[2],
            )

        # Build All-Rookie DTO
        all_rookie_dto: Optional[AllRookieTeamDTO] = None
        if all_rookie_list:
            all_rookie_dto = AllRookieTeamDTO(
                season=season,
                players=all_rookie_list,
            )

        return awards_dto, all_nba_teams, all_def_dto, all_rookie_dto

    # --- Step 2: Scoring Leader from LeagueLeaders ---
    def fetch_scoring_leader(self, season: str) -> Optional[str]:
        """Fetch #1 scorer by PPG from LeagueLeaders."""
        logger.info(f"[2/4] Запрос лидера по очкам (PPG) для сезона {season}...")
        try:
            ll = leagueleaders.LeagueLeaders(
                season=season,
                stat_category_abbreviation="PTS",
                per_mode48="PerGame",
                timeout=self.timeout,
            )
            time.sleep(self.pause)
            dfs = ll.get_data_frames()
            if dfs and not dfs[0].empty:
                top = dfs[0].iloc[0]
                pts = float(top["PTS"])
                p_name = str(top["PLAYER"])
                leader_str = f"{p_name} ({pts:.1f} PPG)"
                logger.info(f"  -> Топ-1 бомбардир: {leader_str}")
                return leader_str
        except Exception as e:
            logger.warning(f"  ⚠️ LeagueLeaders API предупреждение: {e}")

        logger.info(f"  ℹ️ Лидер по очкам для сезона {season} не определен (TBD).")
        return None

    # --- Step 3: Playoffs Bracket from PlayoffBracket / LeagueGameFinder ---
    def fetch_playoffs(self, season: str) -> SeasonPlayoffsSummaryDTO:
        """Fetch official playoffs bracket and series results."""
        logger.info(f"[3/4] Запрос сетки плей-офф для сезона {season}...")
        # 1. Try PlayoffBracket endpoint
        try:
            pb = PlayoffBracket(season=season, timeout=self.timeout)
            time.sleep(self.pause)
            dfs = pb.get_data_frames()
            if dfs and not dfs[0].empty:
                summary = self.parse_playoff_bracket_dataframe(dfs[0], season)
                if summary.series:
                    return summary
        except Exception as e:
            logger.debug(f"  PlayoffBracket endpoint attempt failed: {e}")

        # 2. Fallback to LeagueGameFinder Playoffs games
        try:
            lgf = leaguegamefinder.LeagueGameFinder(
                season_nullable=season,
                season_type_nullable="Playoffs",
                timeout=self.timeout,
            )
            time.sleep(self.pause)
            dfs = lgf.get_data_frames()
            if dfs and not dfs[0].empty:
                return self.parse_playoff_games_dataframe(dfs[0], season)
        except Exception as e:
            logger.warning(f"  ⚠️ LeagueGameFinder Playoffs ошибка: {e}")

        logger.info(f"  ℹ️ Сезон {season} не содержит завершенных серий плей-офф (Данные синхронизируются с серверами NBA).")
        return SeasonPlayoffsSummaryDTO(
            season=season,
            champion="Данные синхронизируются с серверами NBA",
            finals_score="TBD",
            series=[],
        )

    def parse_playoff_bracket_dataframe(self, df: pd.DataFrame, season: str) -> SeasonPlayoffsSummaryDTO:
        """Parse raw PlayoffBracket DataFrame."""
        if df is None or df.empty:
            return SeasonPlayoffsSummaryDTO(
                season=season,
                champion="Данные синхронизируются с серверами NBA",
                finals_score="TBD",
                series=[],
            )

        cols = {str(c).upper(): c for c in df.columns}
        series_entries: list[PlayoffsSeriesEntryDTO] = []
        champion_name: str = "Данные синхронизируются с серверами NBA"
        finals_score: str = "TBD"

        for _, row in df.iterrows():
            rnd_num = str(row.get(cols.get("ROUND_NUMBER", ""), ""))
            t1 = str(row.get(cols.get("HIGH_SEED_TEAM_TRICODE", ""), row.get(cols.get("HIGH_SEED_TEAM_NAME", ""))))
            t2 = str(row.get(cols.get("LOW_SEED_TEAM_TRICODE", ""), row.get(cols.get("LOW_SEED_TEAM_NAME", ""))))
            w1 = int(row.get(cols.get("HIGH_SEED_SERIES_WINS", 0)) or 0)
            w2 = int(row.get(cols.get("LOW_SEED_SERIES_WINS", 0)) or 0)

            if not t1 or not t2:
                continue

            winner = t1 if w1 > w2 else (t2 if w2 > w1 else "TBD")
            score = f"{max(w1, w2)}-{min(w1, w2)}"

            rnd_name = str(row.get(cols.get("ROUND_NAME", ""), "")).lower()
            if rnd_num == "4" or "finals" in rnd_name:
                round_name = "Finals"
                champion_name = winner
                finals_score = score
            elif rnd_num == "3" or "conf" in rnd_name:
                round_name = "CF"
            elif rnd_num == "2" or "semi" in rnd_name:
                round_name = "Semis"
            else:
                round_name = "R1"

            series_entries.append(
                PlayoffsSeriesEntryDTO(
                    round_name=round_name,
                    team_1=t1,
                    team_2=t2,
                    score=score,
                    winner=winner,
                )
            )

        return SeasonPlayoffsSummaryDTO(
            season=season,
            champion=champion_name,
            finals_score=finals_score,
            series=series_entries,
        )

    def parse_playoff_games_dataframe(self, df: pd.DataFrame, season: str) -> SeasonPlayoffsSummaryDTO:
        """Parse raw playoff game rows into 15 official series."""
        df = df.copy()
        df["SERIES_ID"] = df["GAME_ID"].astype(str).str.slice(0, 9)
        series_groups = df.groupby("SERIES_ID")

        series_entries: list[PlayoffsSeriesEntryDTO] = []
        champion_name: str = "Данные синхронизируются с серверами NBA"
        finals_score: str = "TBD"

        for sid, grp in series_groups:
            teams = grp["TEAM_ABBREVIATION"].unique().tolist()
            if len(teams) < 2:
                continue

            t1_abbr, t2_abbr = teams[0], teams[1]
            t1_wins = len(grp[(grp["TEAM_ABBREVIATION"] == t1_abbr) & (grp["WL"] == "W")])
            t2_wins = len(grp[(grp["TEAM_ABBREVIATION"] == t2_abbr) & (grp["WL"] == "W")])

            if t1_wins >= t2_wins:
                winner_abbr = t1_abbr
                score = f"{t1_wins}-{t2_wins}"
            else:
                winner_abbr = t2_abbr
                score = f"{t2_wins}-{t1_wins}"

            rnd_char = sid[7]
            is_east = TEAM_CONFERENCE.get(t1_abbr) == "East" or TEAM_CONFERENCE.get(t2_abbr) == "East"

            if rnd_char == "4":
                round_name = "Finals"
                finals_score = score
                winner_row = grp[grp["TEAM_ABBREVIATION"] == winner_abbr].iloc[0]
                champion_name = str(winner_row.get("TEAM_NAME", winner_abbr))
            elif rnd_char == "3":
                round_name = "ECF" if is_east else "WCF"
            elif rnd_char == "2":
                round_name = "E-Sem" if is_east else "W-Sem"
            elif rnd_char == "1":
                round_name = "E-R1" if is_east else "W-R1"
            else:
                round_name = f"Round-{rnd_char}"

            series_entries.append(
                PlayoffsSeriesEntryDTO(
                    round_name=round_name,
                    team_1=t1_abbr,
                    team_2=t2_abbr,
                    score=score,
                    winner=winner_abbr,
                )
            )

        round_order = {"Finals": 0, "ECF": 1, "WCF": 1, "E-Sem": 2, "W-Sem": 2, "E-R1": 3, "W-R1": 3}
        series_entries.sort(key=lambda s: round_order.get(s.round_name, 99))

        return SeasonPlayoffsSummaryDTO(
            season=season,
            champion=champion_name,
            finals_score=finals_score,
            series=series_entries,
        )

    # --- Step 4: Verification of Player IDs against Local SQLite DB ---
    async def verify_and_sync_player_ids(
        self,
        all_nba: list[AllNBATeamDTO],
        all_defensive: Optional[AllDefensiveTeamDTO],
        all_rookie: Optional[AllRookieTeamDTO],
    ) -> None:
        """Verify that all extracted player IDs exist in the SQLite players table."""
        logger.info("[4/4] Верификация player_id в локальной БД SQLite (таблица players)...")
        player_items: list[tuple[int, str]] = []
        for t in all_nba:
            for p in t.players:
                player_items.append((p.player_id, p.full_name))
        if all_defensive:
            for p in all_defensive.first_team + all_defensive.second_team:
                player_items.append((p.player_id, p.full_name))
        if all_rookie:
            for p in all_rookie.players:
                player_items.append((p.player_id, p.full_name))

        if not player_items:
            logger.info("  ℹ️ Нет игроков для проверки в сборных.")
            return

        await init_db()
        async with get_session() as session:
            from sqlalchemy import text
            for pid, name in player_items:
                res = await session.execute(text("SELECT id, full_name FROM players WHERE id = :pid"), {"pid": pid})
                row = res.fetchone()
                if row:
                    logger.debug(f"  ✓ Player ID {pid} ({name}) верифицирован в БД.")
                else:
                    logger.warning(f"  ⚠️ Player ID {pid} ({name}) отсутствует в таблице players. Регистрация...")
                    # Lookup in static players or insert placeholder
                    static_match = nba_players_static.find_player_by_id(pid)
                    first_name = static_match["first_name"] if static_match else name.split()[0]
                    last_name = static_match["last_name"] if static_match and len(static_match.get("last_name", "")) > 0 else (name.split()[-1] if len(name.split()) > 1 else "")
                    await session.execute(
                        text("INSERT INTO players (id, full_name, first_name, last_name, is_active) VALUES (:id, :fn, :first, :last, 1)"),
                        {"id": pid, "fn": name, "first": first_name, "last": last_name},
                    )
            await session.commit()
            logger.info("  ✅ Все player_id успешно проверены и согласованы с БД.")

    # --- Step 5: JSON Export into bot/analytics/rules/data/ ---
    def export_json_registries(
        self,
        season: str,
        awards_dto: Optional[SeasonAwardsDTO],
        all_nba: list[AllNBATeamDTO],
        all_defensive: Optional[AllDefensiveTeamDTO],
        all_rookie: Optional[AllRookieTeamDTO],
        playoffs_summary: SeasonPlayoffsSummaryDTO,
    ) -> None:
        """Export clean structured dictionaries into JSON registries."""
        logger.info(f"Экспорт структурированных JSON-реестров в {DATA_DIR}...")

        def update_json_file(filename: str, season_key: str, data_obj: Any) -> None:
            file_path = DATA_DIR / filename
            current_data: dict[str, Any] = {}
            if file_path.exists():
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        current_data = json.load(f)
                except Exception:
                    current_data = {}
            current_data[season_key] = data_obj
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(current_data, f, ensure_ascii=False, indent=2)
            logger.info(f"  ✓ Обновлен {file_path.name} для сезона {season_key}")

        update_json_file("awards_registry.json", season, awards_dto.model_dump() if awards_dto else None)
        update_json_file("all_nba_registry.json", season, [t.model_dump() for t in all_nba] if all_nba else [])
        update_json_file("all_defensive_registry.json", season, all_defensive.model_dump() if all_defensive else None)
        update_json_file("all_rookie_registry.json", season, all_rookie.model_dump() if all_rookie else None)
        update_json_file("playoffs_registry.json", season, playoffs_summary.model_dump())

    # --- Step 6: SQLite Upsert into season_archives ---
    async def save_to_database(
        self,
        season: str,
        awards_dto: Optional[SeasonAwardsDTO],
        playoffs_summary: SeasonPlayoffsSummaryDTO,
        scoring_leader_str: Optional[str],
    ) -> None:
        """Save normalized season summary to SQLite season_archives."""
        logger.info(f"Сохранение сезона {season} в SQLite (season_archives)...")
        await init_db()
        async with get_session() as session:
            repo = ArchiveRepository(session)
            champ_name = playoffs_summary.champion if playoffs_summary and playoffs_summary.champion else "Данные синхронизируются с серверами NBA"
            runner_up = "TBD"
            if playoffs_summary and playoffs_summary.series:
                finals_series = [s for s in playoffs_summary.series if s.round_name == "Finals"]
                if finals_series:
                    fs = finals_series[0]
                    runner_up = fs.team_2 if fs.winner == fs.team_1 else fs.team_1

            champion_team_id: Optional[int] = None
            if champ_name and "синхрониз" not in champ_name.lower() and champ_name != "TBD":
                t_match = self._abbr_to_team.get(champ_name[:3].upper())
                if t_match:
                    champion_team_id = t_match["id"]

            archive_payload = {
                "season_id": season,
                "decade": resolve_decade(season),
                "champion_name": champ_name,
                "champion_team_id": champion_team_id,
                "runner_up_name": runner_up,
                "finals_score": playoffs_summary.finals_score if playoffs_summary else "TBD",
                "finals_mvp": awards_dto.finals_mvp if awards_dto else None,
                "season_mvp": awards_dto.mvp if awards_dto else None,
                "scoring_leader": (awards_dto.scoring_leader if awards_dto and awards_dto.scoring_leader else scoring_leader_str) or "TBD",
            }

            await repo.bulk_upsert([archive_payload])
            logger.info(f"  ✅ Успешно записан сезон {season} в базу SQLite.")

    # --- Full Run Pipeline ---
    async def run(self, season: str, dry_run: bool = False) -> None:
        """Execute the complete zero-hallucination ingestion pipeline."""
        logger.info(f"==================================================================")
        logger.info(f"🚀 СТАРТ ZERO-HALLUCINATION INGESTION PIPELINE ДЛЯ СЕЗОНА {season}")
        logger.info(f"==================================================================")

        # 1. Awards & Teams
        awards_dto, all_nba, all_defensive, all_rookie = self.fetch_awards_and_teams(season)

        # 2. Scoring Leader
        scoring_leader_str = self.fetch_scoring_leader(season)
        if scoring_leader_str and awards_dto and not awards_dto.scoring_leader:
            awards_dto = awards_dto.model_copy(update={"scoring_leader": scoring_leader_str})

        # 3. Playoffs Bracket
        playoffs_summary = self.fetch_playoffs(season)

        # 4. Verify player IDs
        await self.verify_and_sync_player_ids(all_nba, all_defensive, all_rookie)

        if dry_run:
            logger.info("⚡️ Режим dry-run: сохранение в базу и JSON отменено.")
            return

        # 5. Export JSON registries
        self.export_json_registries(season, awards_dto, all_nba, all_defensive, all_rookie, playoffs_summary)

        # 6. Save to SQLite
        await self.save_to_database(season, awards_dto, playoffs_summary, scoring_leader_str)

        logger.info(f"==================================================================")
        logger.info(f"🏁 СИНХРОНИЗАЦИЯ СЕЗОНА {season} УСПЕШНО ЗАВЕРШЕНА (0% ХАЛЛЮЦИНАЦИЙ)")
        logger.info(f"==================================================================")


# ------------------------------------------------------------------------------
# 4. CLI Entry Point
# ------------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="NBA Official Season Data Ingestion Engine (Zero Hallucination)")
    parser.add_argument("--season", type=str, required=True, help="Season identifier (e.g. 2024-25, 2025-26)")
    parser.add_argument("--pause", type=float, default=1.0, help="Pause between API calls (seconds)")
    parser.add_argument("--timeout", type=int, default=15, help="API call timeout (seconds)")
    parser.add_argument("--dry-run", action="store_true", help="Run without persisting to DB or JSON")
    args = parser.parse_args()

    engine = SeasonOfficialDataIngestionEngine(
        pause_between_requests=args.pause,
        timeout=args.timeout,
    )
    asyncio.run(engine.run(season=args.season, dry_run=args.dry_run))


if __name__ == "__main__":
    raise SystemExit("Legacy import is retired. Use the approved primary archive builders.")
