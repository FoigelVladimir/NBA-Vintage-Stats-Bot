"""Source presence and NBA recording eras; neither certifies numeric truth."""


def field_applicability(
    field: str,
    league: str,
    season_end_year: int,
    row_count: int,
    non_null_rows: int,
    dataset: str = "",
) -> str:
    if non_null_rows:
        return "source_present" if non_null_rows == row_count else "partial_source"
    if dataset.startswith("bref_team"):
        # Individual recording dates do not certify team estimates or inputs.
        return "needs_evidence" if row_count else "no_source_records"
    # These are recording boundaries for the NBA, not rules for ABA or derived
    # ratings. Keep those fields explicitly unresolved without guessing an era.
    normalized = field.lower().removeprefix("opp_")
    metric = normalized.split("_per_")[0]
    starts = {
        "trb": 1950,
        "rebounds_total": 1950,
        "reboundstotal": 1950,
        "mp": 1951,
        "minutes": 1951,
        "numminutes": 1951,
        "stl": 1973,
        "steals": 1973,
        "blk": 1973,
        "blocks": 1973,
        "orb": 1973,
        "drb": 1973,
        "rebounds_offensive": 1973,
        "rebounds_defensive": 1973,
        "reboundsoffensive": 1973,
        "reboundsdefensive": 1973,
        "tov": 1977,
        "turnovers": 1977,
        "x3p": 1979,
        "x3pa": 1979,
        "x3p_percent": 1979,
        "three_pointers_made": 1979,
        "three_pointers_attempted": 1979,
        "three_pointers_percentage": 1979,
    }
    if league in ("NBA", "BAA") and metric in starts:
        if season_end_year - 1 < starts[metric]:
            return "not_recorded"
        return "source_gap" if row_count else "no_source_records"
    if not row_count:
        return "no_source_records"
    return "needs_evidence"
