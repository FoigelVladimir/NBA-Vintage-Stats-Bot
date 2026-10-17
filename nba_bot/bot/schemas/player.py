"""Data Transfer Objects (DTO) and schemas for Player entities."""
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class PlayerHeaderDTO(BaseModel):
    """Verified identity/status needed by a screen, without loading a biography."""
    model_config = ConfigDict(frozen=True)

    player_id: int
    name: str
    is_active: Optional[bool] = None
    nba_status: Optional[str] = None
    status_source: Optional[str] = None
    status_effective_at: Optional[str] = None


class PlayerBase(BaseModel):
    """Base schema for NBA Player data."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Full name of the player")
    first_name: str = Field(..., description="First name of the player")
    last_name: str = Field(..., description="Last name of the player")
    is_active: Optional[bool] = Field(default=None, description="Whether player is currently active in NBA")
    team_id: Optional[int] = Field(default=None, description="Current team ID if active")


class PlayerSearchResult(BaseModel):
    """Compact DTO representing player in search results."""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="NBA Person ID")
    full_name: str = Field(..., description="Full name of the player")
    is_active: Optional[bool] = Field(..., description="Whether player is currently active")


class PlayerDetail(PlayerBase):
    """Detailed player schema including formatted display attributes."""

    @property
    def status_label(self) -> str:
        """Return human-readable status badge."""
        return "Статус неизвестен" if self.is_active is None else ("🟢 Активен (в ростере)" if self.is_active else "⚪ Завершил карьеру")


class PlayerAccoladesDTO(BaseModel):
    """Immutable representation of player's career achievements and awards."""
    model_config = ConfigDict(frozen=True)

    championships: list[str] = Field(default_factory=list, description="Championship years won (e.g. ['2012', '2013'])")
    mvp_count: Optional[int] = Field(default=None, description="Regular Season MVP awards count")
    finals_mvp_count: Optional[int] = Field(default=None, description="Finals MVP awards count")
    dpoy_count: Optional[int] = Field(default=None, description="Defensive Player of the Year awards count")
    roty_year: Optional[str] = Field(default=None, description="Rookie of the Year award season/year")
    sixth_man_count: Optional[int] = Field(default=None, description="Sixth Man of the Year awards count")
    mip_year: Optional[str] = Field(default=None, description="Most Improved Player award season/year")
    clutch_poy_count: Optional[int] = Field(default=None, description="Clutch Player of the Year awards count")
    all_nba_1st: Optional[int] = Field(default=None, description="All-NBA 1st Team selections count")
    all_nba_2nd: Optional[int] = Field(default=None, description="All-NBA 2nd Team selections count")
    all_nba_3rd: Optional[int] = Field(default=None, description="All-NBA 3rd Team selections count")
    all_def_1st: Optional[int] = Field(default=None, description="All-Defensive 1st Team selections count")
    all_def_2nd: Optional[int] = Field(default=None, description="All-Defensive 2nd Team selections count")
    all_rookie_1st: Optional[bool] = Field(default=None, description="Whether selected to All-Rookie 1st Team")
    all_star_appearances: Optional[int] = Field(default=None, description="Total All-Star Game appearances count")
    all_star_selections: Optional[int] = Field(default=None, description="Confirmed selections; does not assert participation in the game")
    all_star_mvp_count: Optional[int] = Field(default=None, description="All-Star Game MVP awards count")

    @property
    def all_nba_total(self) -> int:
        """Total All-NBA team selections (1st + 2nd + 3rd)."""
        return sum(v for v in (self.all_nba_1st, self.all_nba_2nd, self.all_nba_3rd) if v is not None) if any(v is not None for v in (self.all_nba_1st, self.all_nba_2nd, self.all_nba_3rd)) else None
