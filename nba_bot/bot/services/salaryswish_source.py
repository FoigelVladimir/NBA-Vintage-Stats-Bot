"""Public observations only: displayed room does not attest complete CBA accounting."""
import asyncio
from datetime import datetime, timezone
from html.parser import HTMLParser
import re

from nba_api.stats.static.teams import get_teams

from bot.schemas.finance import FinancialLedger, SalaryThresholds, TeamPayroll
from bot.services.finance_source import GATE, THRESHOLD_FILE, check_finance_pause, fetch_html
from pydantic import TypeAdapter

SOURCE_URL = "https://www.salaryswish.com/"


class TeamRows(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value for key, value in attrs if value is not None}
        if tag == "tr" and "data-sort-tm" in values:
            self.rows.append(values)


def parse_salaryswish(html: str, season: str, fetched_at: datetime,
                     thresholds: SalaryThresholds) -> FinancialLedger:
    if not re.search(re.escape(season) + r"\s+SALARY CAP", html, re.IGNORECASE):
        raise ValueError("SalarySwish season not explicitly confirmed")
    parser = TeamRows()
    parser.feed(html)
    official = {team["abbreviation"]: team for team in get_teams()}
    codes = [row["data-sort-tm"] for row in parser.rows]
    if len(codes) != 30 or set(codes) != set(official):
        raise ValueError("SalarySwish requires thirty unique official teams")
    teams: list[TeamPayroll] = []
    for row in parser.rows:
        code = row["data-sort-tm"]
        values: dict[str, int] = {}
        for key in ("ch", "cr", "lr", "ar", "secondApronRoom"):
            raw = row.get("data-sort-" + key.lower(), "")
            if not re.fullmatch(r"-?\d+", raw):
                raise ValueError("missing or malformed SalarySwish amount: " + code)
            values[key] = int(raw)
        cap = values["ch"]
        tax = thresholds.tax_line - values["lr"]
        apron = thresholds.first_apron - values["ar"]
        if thresholds.salary_cap - cap != values["cr"]:
            raise ValueError("SalarySwish cap room disagrees with official threshold")
        if thresholds.second_apron - values["secondApronRoom"] != apron:
            raise ValueError("SalarySwish apron rooms disagree")
        team = official[code]
        teams.append(TeamPayroll(team_id=team["id"], team_name=team["full_name"],
            abbreviation=code, reported_cap_allocation=cap, cap_salary=cap,
            tax_salary=tax, apron_salary=apron, accounting_source_url=SOURCE_URL,
            accounting_as_of=fetched_at))
    return FinancialLedger(season=season, as_of=fetched_at, source_url=SOURCE_URL,
        source_name="SalarySwish (unverified accounting)", thresholds=thresholds,
        teams=tuple(teams), coverage="partial")


async def fetch_salaryswish(season: str) -> FinancialLedger:
    await check_finance_pause()
    cache = TypeAdapter(dict[str, SalaryThresholds]).validate_json(THRESHOLD_FILE.read_bytes())
    if season not in cache:
        raise ValueError("official seasonal thresholds unavailable")
    async with GATE.acquire(2):
        html = await asyncio.to_thread(fetch_html, SOURCE_URL)
    return parse_salaryswish(html, season, datetime.now(timezone.utc), cache[season])
