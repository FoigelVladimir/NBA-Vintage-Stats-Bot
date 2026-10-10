"""Bounded public team aggregates. Provider cap allocation is not tax/apron proof."""
import asyncio
from datetime import datetime, timezone
from html.parser import HTMLParser
import logging
import re
import time
from pathlib import Path

from nba_api.stats.static.teams import get_teams
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, JsonValue, TypeAdapter
import requests

from bot.schemas.finance import FinancialLedger, SalaryThresholds, TeamPayroll
from bot.services.request_budget import PriorityRequestGate
from bot.services.source_policy import SourceBackpressure, retry_after_seconds

logger = logging.getLogger(__name__)
SOURCE_URL = "https://hoops-hype-us-east1-664912083968.us-east1.run.app/salaries/teams/"
GATE = PriorityRequestGate()
THRESHOLD_FILE = Path(__file__).resolve().parents[2] / "data" / "sources" / "team-finance-thresholds.json"


class SourceModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class Metric(SourceModel):
    name: str
    value: int = Field(strict=True, ge=0)


class Bucket(SourceModel):
    key: str
    metricAggregations: tuple[Metric, ...] = ()
    bucketAggregations: tuple["Aggregation", ...] = ()


class Aggregation(SourceModel):
    name: str
    buckets: tuple[Bucket, ...] = ()


class Contracts(SourceModel):
    bucketAggregations: tuple[Aggregation, ...] = ()


class ProviderTeam(SourceModel):
    id: str
    teamName: str
    isAllStar: bool = False


class TeamSearch(SourceModel):
    teams: tuple[ProviderTeam, ...] = ()


class QueryState(SourceModel):
    data: dict[str, JsonValue]


class Query(SourceModel):
    queryKey: tuple[JsonValue, ...]
    state: QueryState


class State(SourceModel):
    queries: tuple[Query, ...]


class Variables(SourceModel):
    season: int


class Redux(SourceModel):
    variables: Variables


class Page(SourceModel):
    dehydratedState: State
    initialReduxState: Redux


class Props(SourceModel):
    pageProps: Page


class Bootstrap(SourceModel):
    props: Props


class BootstrapParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._inside = False
        self.fragments: list[str] = []
        self.count = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and dict(attrs).get("id") == "__NEXT_DATA__":
            self._inside = True
            self.count += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._inside = False

    def handle_data(self, data: str) -> None:
        if self._inside:
            self.fragments.append(data)


def season_buckets(aggregations: tuple[Aggregation, ...]) -> list[Bucket]:
    result: list[Bucket] = []
    for aggregation in aggregations:
        if aggregation.name == "teams_season_bucket":
            result.extend(aggregation.buckets)
        else:
            for bucket in aggregation.buckets:
                result.extend(season_buckets(bucket.bucketAggregations))
    return result


def parse_team_aggregates(html: str, season: str, fetched_at: datetime) -> FinancialLedger:
    parser = BootstrapParser()
    parser.feed(html)
    if parser.count != 1:
        raise ValueError("missing or duplicate finance bootstrap")
    page = Bootstrap.model_validate_json("".join(parser.fragments)).props.pageProps
    start = int(season[:4])
    if page.initialReduxState.variables.season != start:
        raise ValueError("financial source season mismatch")
    queries = page.dehydratedState.queries
    teams_matches = [q for q in queries if q.queryKey == ("NBA", start, "teamsOnNba2kPlayerTab")]
    totals_matches = [q for q in queries if q.queryKey == (start, 0, "singleSeason", True)]
    if len(teams_matches) != 1 or len(totals_matches) != 1:
        raise ValueError("missing or duplicate finance aggregate query")
    teams_query, totals_query = teams_matches[0], totals_matches[0]
    source_teams = TeamSearch.model_validate(teams_query.state.data.get("teams"))
    source_totals = Contracts.model_validate(totals_query.state.data.get("contracts"))
    official = {team["full_name"]: team for team in get_teams()}
    regular_teams = [team for team in source_teams.teams if not team.isAllStar]
    if len(regular_teams) != 30 or len({team.id for team in regular_teams}) != 30:
        raise ValueError("duplicate or partial finance source identities")
    identities = {team.id: official[team.teamName] for team in source_teams.teams
                  if not team.isAllStar and team.teamName in official}
    if len(identities) != 30 or len({t["id"] for t in identities.values()}) != 30:
        raise ValueError("unconfirmed thirty-team mapping")
    payrolls: list[TeamPayroll] = []
    seen: set[str] = set()
    for bucket in season_buckets(source_totals.bucketAggregations):
        year, vendor_id = bucket.key.split("|")
        if year != str(start):
            continue
        if vendor_id in seen or vendor_id not in identities:
            raise ValueError("duplicate or unknown financial team")
        seen.add(vendor_id)
        metrics = {metric.name: metric.value for metric in bucket.metricAggregations}
        if len(metrics) != len(bucket.metricAggregations):
            raise ValueError("duplicate financial metric")
        identity = identities[vendor_id]
        payrolls.append(TeamPayroll(team_id=identity["id"], team_name=identity["full_name"],
            abbreviation=identity["abbreviation"], gross_salary=metrics["teams_salary_sum"],
            reported_cap_allocation=metrics["teams_capAllocation_sum"],
            cap_salary=metrics["teams_capAllocation_sum"], cap_verified=False))
    if len(payrolls) != 30:
        raise ValueError("partial league finance response")
    return FinancialLedger(season=season, as_of=fetched_at, source_url=SOURCE_URL,
        source_name="HoopsHype", teams=tuple(payrolls), coverage="partial")


def parse_official_thresholds(html: str, season: str, source_url: str) -> SalaryThresholds:
    # Require the release itself to state the requested season and each separate threshold.
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    text = text.replace("\u2011", "-").replace("\u2013", "-")
    if season not in text:
        raise ValueError("official threshold season mismatch")
    patterns = {
        "salary_cap": r"Salary Cap[^.]{0,100}?\$([0-9]+\.[0-9]+) million",
        "tax_line": r"Tax Level[^.]{0,100}?\$([0-9]+\.[0-9]+) million",
        "first_apron": r"First Apron Level[^$]{0,50}\$([0-9]+\.[0-9]+) million",
        "second_apron": r"Second Apron Level[^$]{0,50}\$([0-9]+\.[0-9]+) million",
    }
    from decimal import Decimal
    amounts: dict[str, int] = {}
    for field, pattern in patterns.items():
        matches = re.findall(pattern, text, flags=re.IGNORECASE)
        if not matches or len(set(matches)) != 1:
            raise ValueError("ambiguous official financial threshold: " + field)
        amount = Decimal(matches[0]) * 1_000_000
        if amount != int(amount):
            raise ValueError("fractional official threshold")
        amounts[field] = int(amount)
    return SalaryThresholds(source_url=HttpUrl(source_url), **amounts)


def fetch_html(url: str) -> str:
    started = time.monotonic()
    with requests.Session() as session:
        session.trust_env = False
        with session.get(url, timeout=(5, 10), stream=True, allow_redirects=False) as response:
            logger.info("[FINANCE HTTP] http=%s duration_ms=%d", response.status_code,
                        (time.monotonic() - started) * 1000)
            if response.status_code in (403, 429):
                raise SourceBackpressure(response.status_code,
                    3600 if response.status_code == 403 else retry_after_seconds(response.headers.get("Retry-After")),
                    origin="team_finance")
            if response.status_code != 200:
                response.raise_for_status()
                raise ValueError("unexpected finance HTTP status")
            content = bytearray()
            for chunk in response.iter_content(65536):
                content.extend(chunk)
                if len(content) > 2_000_000:
                    raise ValueError("finance response exceeds limit")
                if time.monotonic() - started > 20:
                    raise TimeoutError("finance response deadline exceeded")
            return content.decode("utf-8")


async def check_finance_pause() -> None:
    from bot.database.session import get_session
    from bot.database.repositories.sync import SyncRepository
    async with get_session() as session:
        pause = await SyncRepository(session).latest("source-pause:team_finance")
    if pause is not None:
        until = pause.payload.get("until")
        if isinstance(until, str):
            remaining = (datetime.fromisoformat(until) - datetime.now(timezone.utc)).total_seconds()
            if remaining > 0:
                raise SourceBackpressure(None, max(1, int(remaining)), attempted=False, origin="team_finance")


async def fetch_team_aggregates(season: str) -> FinancialLedger:
    await check_finance_pause()
    async with GATE.acquire(2):
        html = await asyncio.to_thread(fetch_html, SOURCE_URL)
    ledger = parse_team_aggregates(html, season, datetime.now(timezone.utc))
    # Published seasonal thresholds do not change with roster transactions.
    cache = TypeAdapter(dict[str, SalaryThresholds]).validate_json(THRESHOLD_FILE.read_bytes())
    if season in cache:
        return ledger.model_copy(update={"thresholds": cache[season]})
    official_url = f"https://pr.nba.com/{season}-salary-cap/"
    async with GATE.acquire(2):
        release = await asyncio.to_thread(fetch_html, official_url)
    thresholds = parse_official_thresholds(release, season, official_url)
    return ledger.model_copy(update={"thresholds": thresholds})
