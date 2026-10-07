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

    def to_summary_dto(self) -> AllStarGameSummaryDTO:
        pid = None
        if self.rosters and self.mvp_name:
            mvp_clean = self.mvp_name.split("&")[0].strip().lower()
            for conf_roster in self.rosters.values():
                for p in conf_roster.all_players:
                    p_name_lower = p.full_name.lower()
                    if p_name_lower in mvp_clean or mvp_clean in p_name_lower:
                        pid = p.player_id
                        break
                    # Also check last names
                    p_last = p_name_lower.split()[-1] if p_name_lower.split() else ""
                    if p_last and p_last in mvp_clean:
                        pid = p.player_id
                        break
                if pid:
                    break

        return AllStarGameSummaryDTO(
            season=self.season_id,
            team_1_name=self.team_1_name,
            team_1_score=self.team_1_score,
            team_2_name=self.team_2_name,
            team_2_score=self.team_2_score,
            mvp_name=self.mvp_name,
            mvp_player_id=pid,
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
    summary = get_all_star_summary(season)
    if summary.status == 'unavailable':
        return None
    return AllStarHistoryRecord(season_id=season, year=int(season[:4])+1, host_city="",
        format_type=summary.format_type, team_1_name=summary.team_1_name,
        team_2_name=summary.team_2_name, team_1_score=summary.team_1_score,
        team_2_score=summary.team_2_score, mvp_name=summary.mvp_name)
