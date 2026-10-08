"""Team identity lookups backed by the primary database."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from bot.database.primary_history import team_identity, team_id_by_name

class TeamEraIdentityDTO(BaseModel):
    """Immutable representation of a team's official identity during a specific era/season."""
    model_config = ConfigDict(frozen=True)

    team_id: int = Field(..., description="NBA Team ID")
    season: str = Field(..., description="Season label (e.g. '1995-96')")
    team_name: str = Field(..., description="Official franchise name in that era (e.g. 'Seattle SuperSonics')")
    abbreviation: str = Field(..., description="Tri-code in that era (e.g. 'SEA')")
    city: str = Field(..., description="City or home region (e.g. 'Seattle')")

MODERN_FRANCHISE_IDENTITIES = {}
FRANCHISE_ERA_OVERHAULS = []
FRANCHISE_NAME_TO_TEAM_ID = {}
TEAM_ID_TO_ABBR = {}

def parse_season_start_year(season):
    try:
        return int(str(season)[:4])
    except ValueError:
        return None

class FranchiseLineageRegistry:
    @classmethod
    def get_team_identity(cls, team_id, season=None):
        from bot.services.local_stats_provider import current_season
        row = team_identity(team_id, season)
        return TeamEraIdentityDTO(team_id=team_id, season=season or current_season(),
            team_name=row['team_name'] if row else 'Нет данных',
            abbreviation=(row['team_tricode'] or '—') if row else '—', city=row.get('city','') if row else '')

    resolve_identity = get_team_identity

    @classmethod
    def get_team_id_by_name(cls, name):
        return team_id_by_name(name)
