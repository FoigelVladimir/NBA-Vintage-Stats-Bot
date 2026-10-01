"""Domain layer for historical NBA rules, era bitmasks, and qualification policies."""
from bot.analytics.rules.all_nba_history import (
    ALL_NBA_HISTORICAL_ROSTERS,
    get_historical_all_nba_roster,
)
from bot.analytics.rules.all_star_history import (
    ALL_STAR_HISTORICAL_REGISTRY,
    AllStarHistoryRecord,
    ASG_CANCELLED_LOCKOUT,
    ASG_NOT_ESTABLISHED,
    ASG_PLAYED,
    ASG_UPCOMING,
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.analytics.rules.awards_history import (
    AWARDS_HISTORICAL_REGISTRY,
    get_season_awards,
)
from bot.analytics.rules.era_flags import (
    EraRuleFlag,
    ERA_PRE_SHOTCLOCK_MASK,
    ERA_EARLY_MASK,
    ERA_MERGER_MASK,
    ERA_3PT_CLASSIC_MASK,
    ERA_MODERN_MASK,
    ERA_CONTEMPORARY_MASK,
)
from bot.analytics.rules.era_registry import EraRegistry, SeasonRuleSpec
from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry, TeamEraIdentityDTO
from bot.analytics.rules.playoffs_history import build_playoffs_summary
from bot.analytics.rules.qualifier_rules import QualificationPolicy

__all__ = [
    "ALL_NBA_HISTORICAL_ROSTERS",
    "get_historical_all_nba_roster",
    "ALL_STAR_HISTORICAL_REGISTRY",
    "AllStarHistoryRecord",
    "ASG_PLAYED",
    "ASG_NOT_ESTABLISHED",
    "ASG_CANCELLED_LOCKOUT",
    "ASG_UPCOMING",
    "get_all_star_history_record",
    "get_all_star_summary",
    "AWARDS_HISTORICAL_REGISTRY",
    "get_season_awards",
    "build_playoffs_summary",
    "EraRuleFlag",
    "ERA_PRE_SHOTCLOCK_MASK",
    "ERA_EARLY_MASK",
    "ERA_MERGER_MASK",
    "ERA_3PT_CLASSIC_MASK",
    "ERA_MODERN_MASK",
    "ERA_CONTEMPORARY_MASK",
    "EraRegistry",
    "SeasonRuleSpec",
    "QualificationPolicy",
    "FranchiseLineageRegistry",
    "TeamEraIdentityDTO",
]
