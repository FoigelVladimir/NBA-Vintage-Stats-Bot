"""All-Star history is loaded from the primary database only."""
from dataclasses import dataclass, field

from typing import Optional

from bot.schemas.archive import (
    AllStarConferenceRosterDTO,
    AllStarGameFormat,
    AllStarGameSummaryDTO,
    AllStarPlayerPerformanceDTO,
    resolve_all_star_format,
)

ASG_PLAYED = "played"

ASG_NOT_ESTABLISHED = "asg_not_established"

ASG_CANCELLED_LOCKOUT = "asg_cancelled_lockout"

ASG_UPCOMING = "asg_upcoming"

@dataclass(frozen=True)
class AllStarHistoryRecord:
    """Historical record for an official NBA All-Star Game."""
    season_id: str
    year: int
    team_1_name: str
    team_1_score: int
    team_2_name: str
    team_2_score: int
    mvp_name: str
    host_city: str
    format_type: AllStarGameFormat
    is_cancelled: bool = False
    status: str = ASG_PLAYED
    rosters: Optional[dict[str, AllStarConferenceRosterDTO]] = None
    box_score: list[AllStarPlayerPerformanceDTO] = field(default_factory=list)
    injury_notes: Optional[str] = None
    tournament_bracket: Optional[str] = None
    contest_winners: Optional[str] = None
    mvp_player_id: Optional[int] = None

    def to_summary_dto(self) -> AllStarGameSummaryDTO:
        return AllStarGameSummaryDTO(
            season=self.season_id,
            team_1_name=self.team_1_name,
            team_1_score=self.team_1_score,
            team_2_name=self.team_2_name,
            team_2_score=self.team_2_score,
            mvp_name=self.mvp_name,
            mvp_player_id=self.mvp_player_id,
            format_type=self.format_type,
            status=self.status,
            rosters=self.rosters,
            box_score=self.box_score,
            injury_notes=self.injury_notes,
            tournament_bracket=self.tournament_bracket,
            contest_winners=self.contest_winners,
        )

ALL_STAR_HISTORICAL_REGISTRY = {}

def get_all_star_summary(season):
    from bot.database.primary_history import all_star
    return all_star(season)

def get_all_star_history_record(season):
    if len(str(season)) == 4 and str(season).isdigit():
        year = int(season)
        season = f'{year-1}-{year%100:02d}'
    summary = get_all_star_summary(season)
    if summary.status == 'unavailable':
        return None
    from bot.database.primary_history import rows
    metadata = rows('SELECT host_city FROM archive_all_star_metadata WHERE season=?', (season,))
    return AllStarHistoryRecord(season_id=season, year=int(season[:4])+1,
        host_city=metadata[0]['host_city'] or '' if metadata else '',
        format_type=summary.format_type, team_1_name=summary.team_1_name,
        team_2_name=summary.team_2_name, team_1_score=summary.team_1_score,
        team_2_score=summary.team_2_score, mvp_name=summary.mvp_name,
        status=summary.status, rosters=summary.rosters, box_score=summary.box_score,
        injury_notes=summary.injury_notes, tournament_bracket=summary.tournament_bracket,
        contest_winners=summary.contest_winners, mvp_player_id=summary.mvp_player_id)
