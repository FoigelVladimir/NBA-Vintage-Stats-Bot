"""Explicitly provisional team aggregates; arithmetic is not accounting attestation."""
import asyncio
import re
from datetime import datetime, timezone

from nba_api.stats.static.teams import get_teams
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from bot.schemas.finance import FinancialLedger, SalaryThresholds, TeamPayroll
from bot.services.finance_source import GATE, THRESHOLD_FILE, check_finance_pause, fetch_html

SOURCE_URL = "https://jjnba.com/data/summary.json"


class TeamSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    cap: tuple[int, ...] = Field(min_length=1)
    active: tuple[int, ...] = Field(min_length=1)
    dead: tuple[int, ...] = Field(min_length=1)
    holds: tuple[int, ...] = Field(min_length=1)
    alloc: tuple[int, ...] = Field(min_length=1)
    space: tuple[int, ...] = Field(min_length=1)
    apron_total: tuple[int, ...] = Field(min_length=1)
    apron1_room: tuple[int, ...] = Field(min_length=1)
    apron2_room: tuple[int, ...] = Field(min_length=1)


def parse_jjnba(data: str, page: str, season: str, now: datetime,
                thresholds: SalaryThresholds) -> FinancialLedger:
    if f"{season} NBA Salary Cap Overview" not in page:
        raise ValueError("JJNBA season is not explicitly confirmed")
    dates = set(re.findall(r'<time[^>]*datetime="(\d{4}-\d{2}-\d{2})"', page))
    if len(dates) != 1:
        raise ValueError("JJNBA update date missing or ambiguous")
    updated = datetime.fromisoformat(next(iter(dates))).replace(tzinfo=timezone.utc)
    if updated > now:
        raise ValueError("JJNBA update date is future")
    source = TypeAdapter(dict[str, TeamSummary]).validate_json(data, strict=True)
    official = {team["full_name"]: team for team in get_teams()}
    if set(source) != set(official):
        raise ValueError("JJNBA requires thirty unique official teams")
    teams: list[TeamPayroll] = []
    for name, row in source.items():
        gross = row.active[0] + row.dead[0]
        allocation = gross + row.holds[0]
        if min(row.active[0], row.dead[0], row.holds[0], row.apron_total[0]) < 0:
            raise ValueError("negative JJNBA accounting component")
        if row.cap[0] != thresholds.salary_cap or row.alloc[0] != allocation:
            raise ValueError("JJNBA cap or component sum disagrees")
        if row.space[0] != thresholds.salary_cap - allocation:
            raise ValueError("JJNBA cap space disagrees")
        if (row.apron1_room[0] != thresholds.first_apron - row.apron_total[0]
                or row.apron2_room[0] != thresholds.second_apron - row.apron_total[0]):
            raise ValueError("JJNBA apron rooms disagree")
        identity = official[name]
        teams.append(TeamPayroll(team_id=identity["id"], team_name=name,
            abbreviation=identity["abbreviation"], gross_salary=gross,
            reported_cap_allocation=allocation, cap_salary=allocation,
            apron_salary=row.apron_total[0], accounting_source_url=SOURCE_URL,
            accounting_as_of=updated, coverage="complete"))
    return FinancialLedger(season=season, as_of=now, source_url=SOURCE_URL,
        source_name="JJNBA · projections, CC BY 4.0", thresholds=thresholds,
        teams=tuple(teams), coverage="complete", accounting_status="estimated",
        source_updated_at=updated)


async def fetch_jjnba(season: str) -> FinancialLedger:
    await check_finance_pause()
    cache = TypeAdapter(dict[str, SalaryThresholds]).validate_json(THRESHOLD_FILE.read_bytes())
    if season not in cache:
        raise ValueError("official seasonal thresholds unavailable")
    async with GATE.acquire(2):
        page = await asyncio.to_thread(fetch_html, "https://jjnba.com/")
    async with GATE.acquire(2):
        data = await asyncio.to_thread(fetch_html, SOURCE_URL)
    return parse_jjnba(data, page, season, datetime.now(timezone.utc), cache[season])
