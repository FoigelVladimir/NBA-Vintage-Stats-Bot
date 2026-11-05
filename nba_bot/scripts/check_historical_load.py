"""Isolated read/format load exercise; blocks source network and changes no historical rows."""
import argparse
import asyncio
import json
import math
import os
from pathlib import Path
import sys
import time


async def exercise(database):
    os.environ['DATABASE_URL']='sqlite+aiosqlite:///'+database.resolve().as_posix()
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    import requests
    def denied(*args,**kwargs):
        raise AssertionError('Historical load attempted network')
    requests.sessions.Session.request=denied
    from bot.services.local_stats_provider import LocalStatsProvider
    from bot.services.official_analytics_service import OfficialAnalyticsService
    from bot.players.handlers import format_season_detail, format_career_view
    from bot.presentation.grid_formatter import format_draft_page, format_head_to_head_screen
    from bot.database.session import engine, write_engine
    provider=LocalStatsProvider()
    analytics=OfficialAnalyticsService(provider)
    async def request(number):
        started=time.perf_counter()
        if number%4==0:
            result=await provider.get_season_detail(2544,'2015-16')
            rendered=format_season_detail(await provider.get_player_bio(2544), result)
        elif number%4==1:
            result=await provider.get_career_stats(1629029)
            rendered=format_career_view(await provider.get_player_bio(1629029), result)
        elif number%4==2:
            result=await provider.get_draft_history('2002-03')
            rendered=format_draft_page(result)
        else:
            result=await analytics.build_compare_payload(2544,1629029,compare_mode='career')
            rendered=format_head_to_head_screen(result)
        if result is None:
            raise AssertionError('Missing positive load fixture')
        if not rendered:
            raise AssertionError('Empty formatted response')
        # Pydantic serialization is part of response preparation; Telegram delivery excluded.
        if isinstance(result,list):
            json.dumps([r.model_dump(mode='json') for r in result])
        else:
            result.model_dump_json()
        return time.perf_counter()-started
    try:
        durations=await asyncio.gather(*(request(i) for i in range(20)))
        ordered=sorted(durations)
        p95=ordered[math.ceil(.95*len(ordered))-1]
        return {'concurrent_requests':20,'errors':0,'p95_seconds':round(p95,4),
                'maximum_seconds':round(max(durations),4),'target_met':p95<=2,
                'scope':'provider + screen formatting + DTO serialization; excludes middleware, keyboard assembly and Telegram delivery'}
    finally:
        await engine.dispose()
        await write_engine.dispose()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--database',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    result=asyncio.run(exercise(a.database))
    a.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))
    raise SystemExit(0 if result['target_met'] else 1)
