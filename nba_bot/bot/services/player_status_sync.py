"""Accepted current official rosters can refresh status without overriding retirement."""
from sqlalchemy import select
from bot.database.models import Player, PlayerStatusEvidence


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
