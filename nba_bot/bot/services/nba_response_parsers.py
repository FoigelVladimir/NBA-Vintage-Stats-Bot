"""Pure NBA response parsers; no HTTP, SQL or cache access."""

import re
from typing import Any, Optional

from bot.analytics.rules.era_registry import EraRegistry
from bot.domain.errors import StatsServiceUnavailableError
from bot.schemas.stats import PlayerSeasonStatsDTO, TeamSeasonSplitDTO
from bot.schemas.team_ids import TEAM_ID_TO_ABBR as TEAM_ID_TO_ABBR


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    if not isinstance(value, (str, int, float)):
        raise TypeError("Numeric NBA value required")
    return float(value)


def format_iso_minutes(raw_min: Any) -> str:
    """Format minutes from ISO 8601 duration ('PT14M22.00S' -> '14:22', 'PT08M00.00S' -> '08:00') or plain string."""
    if not raw_min:
        return "0:00"
    s = str(raw_min).strip()
    if s.upper() == "DNP":
        return "DNP"
    if ":" in s:
        return s
    match = re.match(r"PT(?:(\d+)M)?(?:([\d.]+)S)?", s)
    if match:
        m_str, s_str = match.groups()
        mins = int(m_str) if m_str else 0
        secs = int(float(s_str)) if s_str else 0
        return f"{mins:02d}:{secs:02d}"
    try:
        f = float(s)
        mins = int(f)
        secs = int(round((f - mins) * 60))
        return f"{mins:02d}:{secs:02d}"
    except (ValueError, TypeError):
        return s


def safe_extract_result_set(
    raw_data: dict[str, Any], target_name: Optional[str] = None
) -> dict[str, Any]:
    """Safely extract target result set from heterogeneous NBA API responses (resultSet vs resultSets)."""
    if not isinstance(raw_data, dict):
        raise StatsServiceUnavailableError("Неизвестная структура ответа NBA API")
    if "resultSet" in raw_data:
        rs = raw_data["resultSet"]
        return rs if isinstance(rs, dict) else {}
    if "resultSets" in raw_data:
        sets = raw_data["resultSets"]
        if not isinstance(sets, list):
            return {}
        if target_name:
            for s in sets:
                if isinstance(s, dict) and s.get("name") == target_name:
                    return s
            if len(sets) == 1 and isinstance(sets[0], dict):
                return sets[0]
            return {}
        return sets[0] if (sets and isinstance(sets[0], dict)) else {}
    raise StatsServiceUnavailableError("Неизвестная структура ответа NBA API")


def resolve_career_totals(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize and aggregate multi-team season trade rows ('TOT').

    For seasons where a player was traded:
    - The 'TOT' row is preserved as the single aggregated season record.
    - `_is_traded` is set to True.
    - `_splits` contains TeamSeasonSplitDTO instances for each individual club.
    - `_traded_teams` contains chronological team abbreviations.
    - `_latest_team_id` is extracted from the last individual club row in that season.
    - `_plus_minus_per_game` is calculated if PLUS_MINUS is available.
    """
    if not rows:
        return []

    # Group rows by SEASON_ID preserving order of appearance
    seasons_map: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        season_id = str(r.get("SEASON_ID", "N/A"))
        seasons_map.setdefault(season_id, []).append(r)

    resolved_rows: list[dict[str, Any]] = []
    for season_id, s_rows in seasons_map.items():
        tot_row = next(
            (r for r in s_rows if str(r.get("TEAM_ABBREVIATION", "")).upper() == "TOT"),
            None,
        )
        if tot_row is not None:
            indiv_rows = [
                r
                for r in s_rows
                if str(r.get("TEAM_ABBREVIATION", "")).upper() != "TOT"
            ]
            latest_row = indiv_rows[-1] if indiv_rows else tot_row
            latest_team_id = int(latest_row.get("TEAM_ID") or 0)
            traded_teams = [str(r.get("TEAM_ABBREVIATION", "")) for r in indiv_rows]

            splits: list[TeamSeasonSplitDTO] = []
            for ir in indiv_rows:
                gp_i = int(ir.get("GP") or 0)
                pts_i = float(ir.get("PTS") or 0.0)
                reb_raw = ir.get("REB")
                reb_i = float(reb_raw) if reb_raw is not None else None
                ast_i = float(ir.get("AST") or 0.0)
                pm_raw = ir.get("PLUS_MINUS")
                pm_i = (
                    round(float(pm_raw) / gp_i, 1)
                    if (pm_raw is not None and gp_i > 0)
                    else None
                )

                splits.append(
                    TeamSeasonSplitDTO(
                        team_id=int(ir.get("TEAM_ID") or 0),
                        team_abbreviation=str(ir.get("TEAM_ABBREVIATION", "NBA")),
                        games_played=gp_i,
                        pts=round(pts_i / gp_i, 1) if gp_i > 0 else 0.0,
                        reb=round(reb_i / gp_i, 1)
                        if (reb_i is not None and gp_i > 0)
                        else None,
                        ast=round(ast_i / gp_i, 1) if gp_i > 0 else 0.0,
                        plus_minus=pm_i,
                    )
                )

            res = dict(tot_row)
            res["_is_traded"] = True
            res["_traded_teams"] = traded_teams
            res["_latest_team_id"] = latest_team_id
            res["_splits"] = splits

            gp_tot = int(tot_row.get("GP") or 0)
            pm_tot = tot_row.get("PLUS_MINUS")
            res["_plus_minus_per_game"] = (
                round(float(pm_tot) / gp_tot, 1)
                if (pm_tot is not None and gp_tot > 0)
                else None
            )
            resolved_rows.append(res)
        else:
            single_row = dict(s_rows[0])
            single_row["_is_traded"] = False
            single_row["_traded_teams"] = []
            single_row["_latest_team_id"] = int(single_row.get("TEAM_ID") or 0)
            single_row["_splits"] = []

            gp_s = int(single_row.get("GP") or 0)
            pm_s = single_row.get("PLUS_MINUS")
            single_row["_plus_minus_per_game"] = (
                round(float(pm_s) / gp_s, 1)
                if (pm_s is not None and gp_s > 0)
                else None
            )
            resolved_rows.append(single_row)

    return resolved_rows


def build_season_stats_dto(row: dict[str, Any]) -> PlayerSeasonStatsDTO:
    """Construct Era-Aware PlayerSeasonStatsDTO from resolved career row."""
    season_label = str(row.get("SEASON_ID", "2024-25"))
    spec = EraRegistry.get_rule_spec(season_label)

    gp = int(row.get("GP") or 0)
    pts = float(row.get("PTS") or 0.0)
    reb = _optional_float(row.get("REB"))
    oreb = _optional_float(row.get("OREB"))
    dreb = _optional_float(row.get("DREB"))
    ast = float(row.get("AST") or 0.0)
    stl = _optional_float(row.get("STL"))
    blk = _optional_float(row.get("BLK"))
    tov = _optional_float(row.get("TOV"))
    min_tot = _optional_float(row.get("MIN"))

    fg3m_val = _optional_float(row.get("FG3M"))
    fg3a_val = _optional_float(row.get("FG3A"))
    fg3_pct_raw = row.get("FG3_PCT")

    pts_pg = round(pts / gp, 1) if gp > 0 else 0.0
    ast_pg = round(ast / gp, 1) if gp > 0 else 0.0
    min_pg = round(min_tot / gp, 1) if (min_tot is not None and gp > 0) else None

    reb_pg = round(reb / gp, 1) if (reb is not None and gp > 0) else None
    oreb_pg = (
        round(oreb / gp, 1)
        if (oreb is not None and gp > 0 and spec.rebounds_split_tracked)
        else None
    )
    dreb_pg = (
        round(dreb / gp, 1)
        if (dreb is not None and gp > 0 and spec.rebounds_split_tracked)
        else None
    )

    stl_pg = (
        round(stl / gp, 1)
        if (stl is not None and gp > 0 and spec.blocks_steals_tracked)
        else None
    )
    blk_pg = (
        round(blk / gp, 1)
        if (blk is not None and gp > 0 and spec.blocks_steals_tracked)
        else None
    )
    tov_pg = (
        round(tov / gp, 1)
        if (tov is not None and gp > 0 and spec.turnovers_tracked)
        else None
    )

    fg3m_pg = (
        round(fg3m_val / gp, 1)
        if (fg3m_val is not None and gp > 0 and spec.three_point_line)
        else None
    )
    fg3a_pg = (
        round(fg3a_val / gp, 1)
        if (fg3a_val is not None and gp > 0 and spec.three_point_line)
        else None
    )
    fg3_pct = (
        round(float(fg3_pct_raw), 3)
        if (fg3_pct_raw is not None and spec.three_point_line)
        else None
    )

    fgm_val = _optional_float(row.get("FGM"))
    fga_val = _optional_float(row.get("FGA"))
    ftm_val = _optional_float(row.get("FTM"))
    fta_val = _optional_float(row.get("FTA"))
    pf_val = _optional_float(row.get("PF"))

    fgm_pg = round(fgm_val / gp, 2) if (fgm_val is not None and gp > 0) else None
    fga_pg = round(fga_val / gp, 2) if (fga_val is not None and gp > 0) else None
    ftm_pg = round(ftm_val / gp, 2) if (ftm_val is not None and gp > 0) else None
    fta_pg = round(fta_val / gp, 2) if (fta_val is not None and gp > 0) else None
    pf_pg = round(pf_val / gp, 2) if (pf_val is not None and gp > 0) else None

    # Authentic True Shooting Percentage
    ts_pct = None
    if fga_pg is not None and fta_pg is not None and (fga_pg + 0.44 * fta_pg) > 0:
        ts_pct = round(pts_pg / (2.0 * (fga_pg + 0.44 * fta_pg)), 3)

    # Authentic Hollinger Game Score
    game_score = None
    if (
        fgm_pg is not None
        and fga_pg is not None
        and ftm_pg is not None
        and fta_pg is not None
    ):
        if oreb_pg is not None and dreb_pg is not None:
            reb_contrib = 0.7 * oreb_pg + 0.3 * dreb_pg
        elif reb_pg is not None:
            reb_contrib = 0.42 * reb_pg
        else:
            reb_contrib = 0.0

        s_val = stl_pg if stl_pg is not None else 0.0
        b_val = blk_pg if blk_pg is not None else 0.0
        t_val = tov_pg if tov_pg is not None else 1.0
        p_val = pf_pg if pf_pg is not None else 2.2

        game_score = round(
            pts_pg
            + 0.4 * fgm_pg
            - 0.7 * fga_pg
            - 0.4 * (fta_pg - ftm_pg)
            + reb_contrib
            + s_val
            + 0.7 * ast_pg
            + 0.7 * b_val
            - 0.4 * p_val
            - t_val,
            2,
        )

    start_year = (
        int(season_label.split("-")[0])
        if ("-" in season_label and season_label.split("-")[0].isdigit())
        else 2024
    )
    pm_pg = row.get("_plus_minus_per_game")
    if start_year < 1996:
        pm_pg = None

    return PlayerSeasonStatsDTO(
        season=season_label,
        available_fields=frozenset(
            f"{name.lower()}_per_game"
            for name in (
                "PTS",
                "REB",
                "AST",
                "MIN",
                "STL",
                "BLK",
                "TOV",
                "OREB",
                "DREB",
                "FGA",
                "FGM",
                "FTA",
                "FTM",
                "FG3M",
                "FG3A",
                "PF",
            )
            if row.get(name) is not None and gp > 0
        ),
        team_abbreviation=str(row.get("TEAM_ABBREVIATION", "TOT")),
        gp=gp,
        min_per_game=min_pg,
        pts_per_game=pts_pg,
        reb_per_game=reb_pg,
        oreb_per_game=oreb_pg,
        dreb_per_game=dreb_pg,
        ast_per_game=ast_pg,
        stl_per_game=stl_pg,
        blk_per_game=blk_pg,
        tov_per_game=tov_pg,
        pf_per_game=pf_pg,
        fga_per_game=fga_pg,
        fgm_per_game=fgm_pg,
        fta_per_game=fta_pg,
        ftm_per_game=ftm_pg,
        fg_pct=round(float(row["FG_PCT"]), 3)
        if row.get("FG_PCT") is not None and fga_val and fga_val > 0
        else None,
        fg3m_per_game=fg3m_pg,
        fg3a_per_game=fg3a_pg,
        fg3_pct=fg3_pct,
        ft_pct=round(float(row["FT_PCT"]), 3)
        if row.get("FT_PCT") is not None and fta_val and fta_val > 0
        else None,
        plus_minus_per_game=pm_pg,
        ts_pct=ts_pct,
        game_score=game_score,
        is_traded=bool(row.get("_is_traded", False)),
        traded_teams=list(row.get("_traded_teams", [])),
        latest_team_id=row.get("_latest_team_id"),
        splits=list(row.get("_splits", [])),
    )
