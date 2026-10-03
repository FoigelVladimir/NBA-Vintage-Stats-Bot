from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from bot.database.base import Base


class Player(Base):
    """Model representing an NBA player."""
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    last_name: Mapped[str] = mapped_column(String(50), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    team_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    def __repr__(self) -> str:
        return f"<Player(id={self.id}, full_name='{self.full_name}', is_active={self.is_active})>"


class Team(Base):
    """Model representing an NBA team."""
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    abbreviation: Mapped[str] = mapped_column(String(10), nullable=False)
    conference: Mapped[str] = mapped_column(String(10), nullable=False)
    division: Mapped[str] = mapped_column(String(50), nullable=False)

    def __repr__(self) -> str:
        return f"<Team(id={self.id}, abbreviation='{self.abbreviation}', full_name='{self.full_name}')>"


class SeasonArchive(Base):
    """Model representing NBA historical season archive data (1946–2025)."""
    __tablename__ = "season_archives"

    season_id: Mapped[str] = mapped_column(String(20), primary_key=True)  # e.g. "1995-96", "2023-24"
    decade: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # e.g. "1990s", "2020s"
    champion_name: Mapped[str] = mapped_column(String(100), nullable=False)  # "Chicago Bulls"
    champion_team_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    runner_up_name: Mapped[str] = mapped_column(String(100), nullable=False)  # "Seattle SuperSonics"
    finals_score: Mapped[str] = mapped_column(String(20), nullable=False)  # "4-2"
    finals_mvp: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # "Michael Jordan"
    season_mvp: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # "Michael Jordan"
    scoring_leader: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # "Michael Jordan (30.4)"

    def __repr__(self) -> str:
        return f"<SeasonArchive(season_id='{self.season_id}', champion='{self.champion_name}')>"


class SeasonLeagueContext(Base):
    """Model representing historical NBA league context, average metrics, and rules for a season."""
    __tablename__ = "season_league_context"

    season: Mapped[str] = mapped_column(String(10), primary_key=True)
    pace: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ortg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    drtg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lg_pts: Mapped[float] = mapped_column(Float, nullable=False)
    lg_ts_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lg_efg_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lg_3par: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lg_ftr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rule_flags: Mapped[int] = mapped_column(Integer, nullable=False)
    era_name: Mapped[str] = mapped_column(String(64), nullable=False)
    games_per_team: Mapped[int] = mapped_column(Integer, default=82, nullable=False)
    advanced_payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    def __repr__(self) -> str:
        return f"<SeasonLeagueContext(season='{self.season}', era_name='{self.era_name}', lg_pts={self.lg_pts})>"


class UserPreference(Base):
    """Model representing user preferences and favorites."""
    __tablename__ = "user_preferences"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    favorite_team_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("teams.id", ondelete="SET NULL"),
        nullable=True
    )
    tz_offset_hours: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    def __repr__(self) -> str:
        return f"<UserPreference(user_id={self.user_id}, favorite_team_id={self.favorite_team_id}, tz_offset={self.tz_offset_hours})>"


class HistoricalDraftPick(Base):
    """Model representing historical NBA Draft picks."""
    __tablename__ = "historical_draft_picks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    draft_year: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    overall_pick: Mapped[int] = mapped_column(Integer, nullable=False)
    round_num: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    team_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), default="Team", nullable=False)
    team_tri: Mapped[str] = mapped_column(String(10), default="NBA", nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)
    organization: Mapped[str] = mapped_column(String(100), default="NCAA", nullable=False)

    def __repr__(self) -> str:
        return f"<HistoricalDraftPick(year={self.draft_year}, pick={self.overall_pick}, player='{self.player_name}')>"


class HistoricalStanding(Base):
    """Model representing historical NBA standings."""
    __tablename__ = "historical_standings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    conference: Mapped[str] = mapped_column(String(10), nullable=False)  # "East" or "West"
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    team_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    abbreviation: Mapped[str] = mapped_column(String(10), nullable=False)
    wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    win_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    games_back: Mapped[str] = mapped_column(String(20), default="-", nullable=False)
    streak: Mapped[str] = mapped_column(String(20), default="N/A", nullable=False)
    l10: Mapped[str] = mapped_column(String(20), default="N/A", nullable=False)

    def __repr__(self) -> str:
        return f"<HistoricalStanding(season='{self.season}', conf='{self.conference}', rank={self.rank}, team='{self.abbreviation}')>"

