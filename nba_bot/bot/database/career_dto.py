"""Persisted career counts converted to immutable screen values."""

from typing import Any

from bot.schemas.stats import PlayerCareerStatsDTO


def local_career_dto(record: dict[str, Any]) -> PlayerCareerStatsDTO | None:
    """Read persisted totals without fabricating missing metrics or historical 3P."""
    gp = record.get("gp_career")
    if not gp or any(
        record.get(k) is None for k in ("pts_career",)
    ):
        return None
    values = dict(
        gp_total=gp,
        pts_total=record["pts_career"],
        reb_total=record["reb_career"],
        ast_total=record["ast_career"],
        fg_pct=record.get("fg_pct"),
        fg3_pct=record.get("fg3_pct"),
        ft_pct=record.get("ft_pct"),
    )
    payload = record.get("career_payload")
    if isinstance(payload, dict):
        sets = payload.get("resultSets", [])
        if isinstance(sets, dict):
            sets = [sets]
        totals = next(
            (rs for rs in sets if rs.get("name") == "CareerTotalsRegularSeason"), None
        )
        if totals and totals.get("rowSet"):
            raw = dict(zip(totals["headers"], totals["rowSet"][0]))
            # Require consistency with trusted scalar totals, never mix different periods.
            if raw.get("GP") == gp and all(
                raw.get(k) == values[v]
                for k, v in (
                    ("PTS", "pts_total"),
                    ("REB", "reb_total"),
                    ("AST", "ast_total"),
                )
            ):
                meaningful = bool(raw.get("FGA")) or bool(raw.get("MIN"))
                if meaningful:
                    for raw_key, key in (
                        ("MIN", "min_total"),
                        ("STL", "stl_total"),
                        ("BLK", "blk_total"),
                    ):
                        value = raw.get(raw_key)
                        values[key] = (
                            value
                            if value is not None and (value != 0 or raw_key != "MIN")
                            else None
                        )
                    for attempts, made, key in (
                        ("FGA", "FGM", "fg_pct"),
                        ("FTA", "FTM", "ft_pct"),
                        ("FG3A", "FG3M", "fg3_pct"),
                    ):
                        if raw.get(attempts) and raw.get(made) is not None:
                            values[key] = round(raw[made] / raw[attempts], 3)
                        elif raw.get(attempts) == 0:
                            values[key] = None
    for total, average in (
        ("pts_total", "pts_per_game"),
        ("reb_total", "reb_per_game"),
        ("ast_total", "ast_per_game"),
        ("min_total", "min_per_game"),
        ("stl_total", "stl_per_game"),
        ("blk_total", "blk_per_game"),
    ):
        if values.get(total) is not None:
            values[average] = round(values[total] / gp, 1)
    return PlayerCareerStatsDTO(**values)
