from typing import Optional
from sqlalchemy import Boolean, Integer, String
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
