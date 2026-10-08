"""Unknown or tied rank never identifies a team or removes its table row."""
import pytest
from bot.database.models import HistoricalStanding
from bot.database.repositories.standings_repository import StandingsRepository


@pytest.mark.asyncio
async def test_all_teams_survive_unknown_and_shared_rank(test_session):
    test_session.add_all([
        HistoricalStanding(season='1946-47',team_id=ident,team_name=f'Club {ident}',
            abbreviation=f'C{ident}',conference='East',rank=rank,wins=wins,losses=20,win_pct=wins/(wins+20))
        for ident, rank, wins in ((1,None,30),(2,None,25),(3,1,40),(4,1,35))])
    await test_session.flush()
    repository = StandingsRepository(test_session)
    for teams in (await repository.get_by_season('1946-47'),
                  await repository.get_by_season_and_conference('1946-47','East')):
        assert [team.team_id for team in teams] == [3,4,1,2]
        assert [team.rank for team in teams] == [1,1,None,None]
