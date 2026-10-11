"""Accepted current official rosters can refresh status without overriding retirement."""
from sqlalchemy import select
from datetime import date, timezone
from bot.database.models import Player, PlayerStatusEvidence, SyncJob


async def apply_roster_status(session, observation, snapshot_id, digest):
    if observation.kind!='get_team_roster' or observation.source_family!='nba' or observation.coverage_status!='complete':
        return
    from bot.services.local_stats_provider import current_season
    value=observation.payload.get('value',{})
    if value.get('season')!=current_season():return
    for item in value.get('players',[]):
        pid=item['player_id']
        if pid<=0:continue
        player=await session.get(Player,pid)
        if player is None:continue
        evidence=await session.get(PlayerStatusEvidence,pid)
        if evidence and evidence.status=='retired':continue
        date=observation.fetched_at.isoformat()
        if evidence and evidence.fetched_at>date:continue
        if evidence is None:
            evidence=PlayerStatusEvidence(player_id=pid)
            session.add(evidence)
        evidence.status='active';evidence.effective_at=date[:10]
        evidence.source_url='https://stats.nba.com/stats/commonteamroster'
        evidence.source_sha256=digest;evidence.fetched_at=date
        player.is_active=True


async def apply_regular_debut(session, observation, digest):
    """Official participation supersedes an older confirmed absence of NBA games."""
    if observation.kind != 'get_game_box_score' or observation.game_status != 'final' or observation.coverage_status != 'complete' or observation.source_family != 'nba':
        return
    from bot.schemas.scoreboard import GameBoxScoreDTO, _parse_boxscore_minutes_to_seconds
    from bot.services.local_stats_provider import current_season
    box = GameBoxScoreDTO.model_validate(observation.payload['value'])
    played_on = date.fromisoformat(box.game_date[:10])
    year = played_on.year if played_on.month >= 7 else played_on.year - 1
    if not box.game_id.startswith('002') or f'{year}-{(year+1)%100:02d}' != current_season():
        return
    for team in (box.home_team, box.away_team):
        for item in team.all_players:
            if item.player_id <= 0 or item.is_dnp or _parse_boxscore_minutes_to_seconds(item.minutes) <= 0:
                continue
            # Participation resolves an earlier ambiguous absence, without
            # overriding transport cooldowns or retry budgets for other failures.
            job = await session.scalar(select(SyncJob).where(
                SyncJob.operation == 'get_career_stats',
                SyncJob.state == 'failed', SyncJob.last_error == 'career_absence_unconfirmed',
                SyncJob.arguments['player_id'].as_integer() == item.player_id))
            if job is not None:
                job.next_attempt_at = observation.fetched_at.astimezone(timezone.utc).replace(tzinfo=None)
            evidence = await session.get(PlayerStatusEvidence, item.player_id)
            if evidence is None or evidence.status != 'never_played_nba' or evidence.effective_at[:10] > played_on.isoformat():
                continue
            player = await session.get(Player, item.player_id)
            if player is None:
                continue
            evidence.status = 'active'
            evidence.effective_at = played_on.isoformat()
            evidence.source_url = f'https://www.nba.com/game/{box.game_id}/box-score'
            evidence.source_sha256 = digest
            evidence.fetched_at = observation.fetched_at.isoformat()
            player.is_active = True
