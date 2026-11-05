from datetime import date, datetime, timezone
from typing import Optional
from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, synonym

from bot.database.base import Base


class PlayerSeasonMissedGames(Base):
    """Reviewed coverage and derived count for one player, season and phase."""

    __tablename__ = "player_season_missed_games"

    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True
    )
    season: Mapped[str] = mapped_column(String(7), primary_key=True)
    phase: Mapped[str] = mapped_column(String(8), primary_key=True)
    through: Mapped[date] = mapped_column(Date)
    missed_games: Mapped[int | None] = mapped_column(Integer)
    evidence: Mapped[dict] = mapped_column(JSON)


class LivePlayerGame(Base):
    """Correction-safe runtime ledger, separate from certified archive totals."""
    __tablename__ = "live_player_games"
    game_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    player_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    season: Mapped[str] = mapped_column(String(7), index=True)
    competition: Mapped[str] = mapped_column(String(20))
    team_id: Mapped[int] = mapped_column(Integer)
    game_date: Mapped[str] = mapped_column(String(10))
    statistics: Mapped[dict] = mapped_column(JSON)
    snapshot_id: Mapped[int] = mapped_column(Integer)


class PlayerGameLogRecord(Base):
    """Accepted recent game observations, independent of archive and season totals."""
    __tablename__ = "player_game_log_records"
    __table_args__ = (Index("ix_player_recent_games", "player_id", "competition", "season", "game_date"),)
    game_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    player_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    season: Mapped[str] = mapped_column(String(7))
    competition: Mapped[str] = mapped_column(String(20))
    game_date: Mapped[str] = mapped_column(String(10))
    entry: Mapped[dict] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(300))
    data_key: Mapped[str] = mapped_column(String(300))
    fetched_at: Mapped[datetime] = mapped_column(DateTime)
    snapshot_id: Mapped[int] = mapped_column(Integer)


class LivePlayerSeason(Base):
    __tablename__ = "live_player_seasons"
    player_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    season: Mapped[str] = mapped_column(String(7), primary_key=True)
    competition: Mapped[str] = mapped_column(String(20), primary_key=True)
    totals: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime)


class DataSnapshot(Base):
    """Immutable observation: completeness, trust and freshness are independent."""

    __tablename__ = "data_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data_key: Mapped[str] = mapped_column(String(300), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    source: Mapped[str] = mapped_column(String(300), nullable=False)
    source_version: Mapped[str] = mapped_column(String(100), nullable=False)
    source_family: Mapped[str] = mapped_column(String(100), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    fresh_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    coverage_status: Mapped[str] = mapped_column(String(20), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(40), nullable=False)
    known_fields: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    game_status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    __table_args__ = (
        Index("ix_data_snapshot_lookup", "data_key", "accepted", "fetched_at", "id"),
    )


class SyncJob(Base):
    """One deduplicated durable refresh per data key; leases survive worker restart."""

    __tablename__ = "sync_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data_key: Mapped[str] = mapped_column(String(300), unique=True, nullable=False)
    operation: Mapped[str] = mapped_column(String(80), nullable=False)
    arguments: Mapped[dict] = mapped_column(JSON, nullable=False)
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    network_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    lease_owner: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    lease_until: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    __table_args__ = (
        Index("ix_sync_job_dispatch", "state", "next_attempt_at", "priority"),
    )


class SourceIssue(Base):
    """Persistent exclusion evidence, independent from expendable diagnostic bodies."""

    __tablename__ = "source_issues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    issue_key: Mapped[str] = mapped_column(String(300), unique=True, nullable=False)
    data_key: Mapped[Optional[str]] = mapped_column(String(300), index=True, nullable=True)
    source: Mapped[str] = mapped_column(String(300), index=True, nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="disputed")
    blocks_publication: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class PlayerStatusEvidence(Base):
    """Latest explicit official career event; roster absence is not retirement."""
    __tablename__ = 'player_status_evidence'
    player_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String(20))
    effective_at: Mapped[str] = mapped_column(String(30))
    source_url: Mapped[str] = mapped_column(String(500))
    source_sha256: Mapped[str] = mapped_column(String(64))
    fetched_at: Mapped[str] = mapped_column(String(30))


class Player(Base):
    """Model representing an NBA player."""
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    last_name: Mapped[str] = mapped_column(String(50), nullable=False)
    is_active: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    team_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    position: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    jersey: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    height: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    weight: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    draft_info: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    college: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    pts_career: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reb_career: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ast_career: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gp_career: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fg_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fg3_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ft_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    career_payload: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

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


class TeamSeasonAppearance(Base):
    """One verified player/team/season/competition appearance, including split GP."""

    __tablename__ = "team_season_appearances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(10), nullable=False)
    season_type: Mapped[str] = mapped_column(String(20), nullable=False)
    team_id: Mapped[int] = mapped_column(Integer, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team_tri: Mapped[str] = mapped_column(String(10), nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, nullable=False)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)
    games_played: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fgm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fga: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ftm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fta: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_version: Mapped[str] = mapped_column(String(100), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    coverage_status: Mapped[str] = mapped_column(String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint("season", "season_type", "team_id", "player_id", name="uq_team_season_appearance"),
        Index("ix_team_season_appearances_lookup", "team_id", "season", "season_type"),
        Index("ix_team_season_appearances_player", "player_id", "season", "season_type"),
    )


class TeamRosterSnapshot(Base):
    """Dated roster observation; membership does not imply game participation."""

    __tablename__ = "team_roster_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(Integer, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team_tri: Mapped[str] = mapped_column(String(10), nullable=False)
    season: Mapped[str] = mapped_column(String(10), nullable=False)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    season_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    source_version: Mapped[str] = mapped_column(String(100), nullable=False)
    coverage_status: Mapped[str] = mapped_column(String(20), nullable=False)
    players: Mapped[list[dict]] = mapped_column(JSON, nullable=False)

    __table_args__ = (
        UniqueConstraint("team_id", "season", "as_of", "source", name="uq_team_roster_snapshot"),
        Index("ix_team_roster_snapshots_lookup", "team_id", "season", "as_of"),
    )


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
    overall_pick: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    round_num: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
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
    rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    team_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    abbreviation: Mapped[str] = mapped_column(String(10), nullable=False)
    wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    win_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    games_back: Mapped[str] = mapped_column(String(20), default="-", nullable=False)
    streak: Mapped[str] = mapped_column(String(20), default="N/A", nullable=False)
    l10: Mapped[str] = mapped_column(String(20), default="N/A", nullable=False)
    points_pg: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)
    opp_points_pg: Mapped[Optional[float]] = mapped_column(Float, nullable=True, default=None)

    def __repr__(self) -> str:
        return f"<HistoricalStanding(season='{self.season}', conf='{self.conference}', rank={self.rank}, team='{self.abbreviation}')>"


class HistoricalPlayoffSeries(Base):
    """Model representing authentic historical NBA playoff series."""
    __tablename__ = "historical_playoffs_series"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    round_slug: Mapped[str] = mapped_column(String(30), index=True, nullable=False)  # "finals", "conf_finals", "semis", "round1"
    round_name: Mapped[str] = mapped_column(String(50), nullable=False)  # "Finals", "ECF", "WCF", "E-Sem", "W-Sem", "E-R1", "W-R1"
    round_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    team_home_tri: Mapped[str] = mapped_column(String(10), nullable=False)
    team_away_tri: Mapped[str] = mapped_column(String(10), nullable=False)
    score: Mapped[str] = mapped_column(String(20), nullable=False)
    winner_tri: Mapped[str] = mapped_column(String(10), nullable=False)

    def __repr__(self) -> str:
        return f"<HistoricalPlayoffSeries(season='{self.season}', round='{self.round_slug}', {self.team_home_tri} vs {self.team_away_tri}, score='{self.score}')>"


class HistoricalHonorsRoster(Base):
    """Model representing historical All-NBA, All-Defensive, and All-Rookie team rosters."""
    __tablename__ = "historical_honors_rosters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    award_type: Mapped[str] = mapped_column(String(30), index=True, nullable=False)  # "all_nba", "all_defensive", "all_rookie"
    season: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    team_num: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 1, 2, 3
    position: Mapped[str] = mapped_column(String(20), default="F", nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team_tri: Mapped[str] = mapped_column(String(10), default="NBA", nullable=False)

    def __repr__(self) -> str:
        return f"<HistoricalHonorsRoster(award='{self.award_type}', season='{self.season}', team={self.team_num}, player='{self.player_name}')>"


class HistoricalAllStarGame(Base):
    """Model representing historical NBA All-Star Game results and MVP."""
    __tablename__ = "historical_all_star_games"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    game_date: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    host_city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    arena: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    team_1_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team_2_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team_1_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    team_2_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mvp_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    mvp_player_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    def __repr__(self) -> str:
        return f"<HistoricalAllStarGame(season='{self.season}', {self.team_1_name} {self.team_1_score}-{self.team_2_score} {self.team_2_name}, mvp='{self.mvp_name}')>"


class HistoricalAllStarRoster(Base):
    """Model representing historical NBA All-Star rosters."""
    __tablename__ = "historical_all_star_rosters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)  # "East All-Stars" | "West All-Stars"
    player_id: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team_tri: Mapped[str] = mapped_column(String(10), default="NBA", nullable=False)
    is_starter: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)

    def __repr__(self) -> str:
        return f"<HistoricalAllStarRoster(season='{self.season}', team='{self.team_name}', player='{self.player_name}', starter={self.is_starter})>"


class TeamRating(Base):
    """Model representing persisted team offensive and defensive ratings and advanced metrics."""
    __tablename__ = "team_ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    team_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    team_abbreviation: Mapped[str] = mapped_column(String(10), nullable=False)
    pace: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ortg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    drtg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    net_rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pace_rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ortg_rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    drtg_rank: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pts_per_game: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    opp_pts_per_game: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_preseason_empty: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_team_ratings_season_team", "season", "team_id", unique=True),
    )

    team_tri = synonym("team_abbreviation")

    def __repr__(self) -> str:
        return f"<TeamRating(season='{self.season}', team='{self.team_abbreviation}', ortg={self.ortg}, drtg={self.drtg})>"


TeamRatingRecord = TeamRating


class HistoricalChampionRoster(Base):
    """Model representing historical championship team rosters."""
    __tablename__ = "historical_champion_rosters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    season: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    champion_year: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    team_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    team_name: Mapped[str] = mapped_column(String(100), nullable=False)
    player_id: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    player_name: Mapped[str] = mapped_column(String(100), nullable=False)

    __table_args__ = (
        Index("ix_historical_champion_rosters_season_player", "season", "player_id", unique=True),
    )

    def __repr__(self) -> str:
        return f"<HistoricalChampionRoster(season='{self.season}', year='{self.champion_year}', player='{self.player_name}' [{self.player_id}])>"




