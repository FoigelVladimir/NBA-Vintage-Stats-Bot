from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import requests
import pytest
from bot.services.source_policy import retry_after_seconds, http_backpressure, SourceBackpressure
from bot.services.nba_api_adapter import NBAApiAdapter


def test_retry_after_numeric_date_and_invalid():
    assert retry_after_seconds('90') == 90
    assert 85 <= retry_after_seconds(format_datetime(datetime.now(timezone.utc)+timedelta(seconds=90))) <= 90
    assert retry_after_seconds('garbage') == 60


@pytest.mark.asyncio
@pytest.mark.parametrize('status,delay',[(403,3600),(429,120)])
async def test_http_failure_pauses_source_and_does_not_repeat(status,delay):
    adapter=NBAApiAdapter()
    calls=[]
    def denied():
        calls.append(1)
        response=requests.Response()
        response.status_code=status
        response.headers['Retry-After']='120'
        raise requests.HTTPError(response=response)
    with pytest.raises(SourceBackpressure) as error:
        await adapter._execute_with_resilience(denied)
    assert error.value.retry_seconds==delay
    with pytest.raises(SourceBackpressure):
        await adapter._execute_with_resilience(denied)
    assert calls == [1]


@pytest.mark.asyncio
async def test_cdn_403_budget_pauses_other_cdn_calls():
    adapter=NBAApiAdapter()
    calls=[]
    def denied():
        calls.append(1)
        raise SourceBackpressure(403,3600)
    with pytest.raises(SourceBackpressure):
        await adapter._execute_cdn(denied)
    with pytest.raises(SourceBackpressure):
        await adapter._execute_cdn(denied)
    assert calls == [1]


def test_unknown_statistics_and_roles_are_nullable():
    from bot.schemas.stats import PlayerBioDTO
    from bot.schemas.archive import AllStarPlayerPerformanceDTO
    assert PlayerBioDTO(player_id=1,name='Unknown',photo_url='').is_active is None
    assert AllStarPlayerPerformanceDTO(player_id=1,full_name='Unknown',team_name='Unknown').pts is None
