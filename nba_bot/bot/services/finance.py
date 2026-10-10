"""Validated financial imports and local-only screen reads. No paid service is enabled."""
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from html import escape
from pathlib import Path
import logging

from bot.database.repositories.sync import SyncRepository
from bot.schemas.finance import FinancialLedger, PlayerContract, TeamPayroll
from bot.schemas.sync import SnapshotInput

logger = logging.getLogger(__name__)
ACCOUNTING_COMPONENTS = frozenset({"bonuses", "waived_salary", "two_way", "cap_holds", "exceptions"})


class FinanceNotReady(ValueError):
    """A source exists, but the entire league has not passed financial accounting checks."""


def estimate_luxury_tax(tax_salary: int, tax_line: int, bracket: int,
                        repeater: bool | None, season: str) -> Decimal | None:
    """CBA 2025+ progressive marginal rates; never round individual brackets."""
    if min(tax_salary, tax_line) < 0 or bracket <= 0 or int(season[:4]) < 2025:
        raise ValueError("invalid or unsupported tax calculation")
    if repeater is None:
        return None
    excess = max(0, tax_salary - tax_line)
    quarters = 0
    surcharge = 8 if repeater else 0
    for rate in (4, 5, 14, 19):
        amount = min(bracket, excess)
        quarters += amount * (rate + surcharge)
        excess -= amount
    full, remaining = divmod(excess, bracket)
    quarters += bracket * (full * (21 + surcharge) + full * (full - 1))
    quarters += remaining * (21 + surcharge + 2 * full)
    return Decimal(quarters) / 4


def checked_team_ledger(ledger: FinancialLedger, now: datetime, *, require_fresh: bool = True) -> FinancialLedger:
    """All thirty teams require dated cap/apron accounting; tax estimates are deferred."""
    if ledger.as_of > now + timedelta(minutes=5) or (require_fresh and now - ledger.as_of > timedelta(days=1)):
        raise FinanceNotReady("financial accounting date is future or stale")
    thresholds = ledger.thresholds
    if ledger.coverage != "complete" or len(ledger.teams) != 30 or thresholds is None:
        raise FinanceNotReady("need 30 complete teams and official seasonal thresholds")
    if {team.team_id for team in ledger.teams} != set(range(1610612737, 1610612767)):
        raise FinanceNotReady("league team identities are incomplete")
    from nba_api.stats.static.teams import get_teams
    identities = {team["id"]: team for team in get_teams()}
    teams: list[TeamPayroll] = []
    for team in ledger.teams:
        identity = identities[team.team_id]
        if team.abbreviation != identity["abbreviation"] or team.team_name != identity["full_name"]:
            raise FinanceNotReady("financial team name/ID mismatch")
        if ledger.accounting_status == "estimated":
            if (str(ledger.source_url) != "https://jjnba.com/data/summary.json"
                    or ledger.source_updated_at is None or ledger.source_updated_at > now
                    or team.accounting_as_of != ledger.source_updated_at
                    or str(team.accounting_source_url) != str(ledger.source_url)
                    or team.gross_salary is None or team.cap_salary is None
                    or team.apron_salary is None or team.reported_cap_allocation != team.cap_salary
                    or team.cap_salary < team.gross_salary
                    or team.cap_verified or team.apron_verified):
                raise FinanceNotReady("incomplete or mislabelled estimated financial observation")
            teams.append(team.model_copy(update={"tax_estimate": None}))
            continue
        if (team.gross_salary is None or not team.cap_verified
                or not team.apron_verified
                or team.accounting_source_url is None or team.accounting_as_of is None
                or not ACCOUNTING_COMPONENTS <= team.accounting_components):
            logger.warning("[FINANCE VERIFY] team=%s missing=cap_apron_accounting", team.abbreviation)
            raise FinanceNotReady("unconfirmed cap/apron accounting: " + team.abbreviation)
        if team.reported_cap_allocation is None:
            raise FinanceNotReady("missing reported cap allocation")
        for basis, adjustment in ((team.cap_salary, team.cap_adjustment),
                                  (team.apron_salary, team.apron_adjustment)):
            if adjustment is None or basis != team.reported_cap_allocation + adjustment:
                raise FinanceNotReady("unconfirmed or inconsistent accounting adjustment")
        date = team.accounting_as_of
        if date.utcoffset() is None or date > now + timedelta(minutes=5) or (require_fresh and now - date > timedelta(days=1)):
            raise FinanceNotReady("team accounting timestamp is future, naive or stale")
        # Legacy fields remain readable, but tax estimates are outside this release.
        teams.append(team.model_copy(update={"tax_estimate": None}))
    return ledger.model_copy(update={"teams": tuple(teams), "contracts": ()})


def finance_key(season: str) -> str:
    from bot.services.local_stats_provider import request_key
    return request_key("get_financial_ledger", {"season": season})


async def fetch_financial_ledger(arguments: dict[str, str]) -> SnapshotInput:
    from bot.config import config
    if config.finance_source == "disabled":
        raise FinanceNotReady("financial source disabled")
    candidate = None
    if config.finance_source == "hoopshype":
        from bot.services.finance_source import fetch_team_aggregates
        candidate = await fetch_team_aggregates(arguments["season"])
    elif config.finance_source == "salaryswish":
        from bot.services.salaryswish_source import fetch_salaryswish
        candidate = await fetch_salaryswish(arguments["season"])
    elif config.finance_source == "jjnba":
        from bot.services.jjnba_source import fetch_jjnba
        candidate = await fetch_jjnba(arguments["season"])
    if not config.finance_import_file and candidate is not None and candidate.accounting_status == "estimated":
        return ledger_snapshot(checked_team_ledger(candidate, datetime.now(timezone.utc)))
    if not config.finance_import_file:
        logger.warning("[FINANCE VERIFY] release blocked: missing confirmed cap/apron bases and accounting components for 30 teams")
        raise FinanceNotReady("free source does not attest full cap/apron accounting")
    path = Path(config.finance_import_file).resolve(strict=True)
    if path.suffix.lower() != ".json" or path.stat().st_size > 2_000_000:
        raise ValueError("financial import must be bounded JSON")
    ledger = FinancialLedger.model_validate_json(await asyncio.to_thread(path.read_bytes))
    if ledger.season != arguments["season"]:
        raise ValueError("financial season mismatch")
    now = datetime.now(timezone.utc)
    ledger = checked_team_ledger(ledger, now)
    if candidate is not None:
        totals = {team.team_id: team for team in candidate.teams}
        for team in ledger.teams:
            observed = totals[team.team_id]
            if ((observed.gross_salary is not None and team.gross_salary != observed.gross_salary) or team.reported_cap_allocation != observed.reported_cap_allocation
                    or team.abbreviation != observed.abbreviation):
                raise FinanceNotReady("verified accounting differs from live source: " + team.abbreviation)
            if config.finance_source == "salaryswish" and (
                    team.cap_salary != observed.cap_salary
                    or team.apron_salary != observed.apron_salary):
                raise FinanceNotReady("verified bases differ from SalarySwish rooms: " + team.abbreviation)
            if config.finance_source == "jjnba" and (
                    team.cap_salary != observed.cap_salary or team.apron_salary != observed.apron_salary):
                raise FinanceNotReady("verified bases differ from JJNBA accounting: " + team.abbreviation)
        assert candidate.thresholds is not None and ledger.thresholds is not None
        for field in ("salary_cap", "tax_line", "first_apron", "second_apron"):
            if getattr(candidate.thresholds, field) != getattr(ledger.thresholds, field):
                raise FinanceNotReady("official seasonal threshold differs")
    return ledger_snapshot(ledger)


def ledger_snapshot(ledger: FinancialLedger) -> SnapshotInput:
    return SnapshotInput(data_key=finance_key(ledger.season), kind="get_financial_ledger",
        payload={"value": ledger.model_dump(mode="json")}, source=str(ledger.source_url),
        source_family="finance", source_version="team-ledger-v3", fetched_at=ledger.as_of,
        fresh_until=max(ledger.as_of, min([ledger.as_of, *(t.accounting_as_of for t in ledger.teams if t.accounting_as_of)]) + timedelta(days=1)), coverage_status=ledger.coverage,
        known_fields=frozenset({"value.season"}), verification_status="source_matched")


async def read_finance(season: str) -> FinancialLedger | None:
    from bot.database.session import get_session
    async with get_session() as session:
        snapshot = await SyncRepository(session).latest(finance_key(season))
    if snapshot is None:
        return None
    try:
        ledger = FinancialLedger.model_validate(snapshot.payload["value"])
        if ledger.season != season:
            return None
        # Revalidate the release contract, but permit displaying an old accepted observation.
        return checked_team_ledger(ledger, datetime.now(timezone.utc), require_fresh=False)
    except ValueError:
        return None


def ranked_payrolls(ledger: FinancialLedger) -> list[TeamPayroll]:
    return sorted((t for t in ledger.teams if (t.cap_verified or ledger.accounting_status == "estimated") and t.cap_salary is not None),
                  key=lambda t: (-(t.cap_salary or 0), t.abbreviation))


def team_finance_summary(team: TeamPayroll, ledger: FinancialLedger) -> str:
    assert ledger.thresholds is not None and team.cap_salary is not None
    percent = Decimal(team.cap_salary) * 100 / ledger.thresholds.salary_cap
    return (f"💰 Для потолка зарплат: {money(team.cap_salary)} ({percent:.1f}% потолка)\n"
            f"{apron_badge(team, ledger)}\n"
            + source_note(ledger))


async def team_finance_card_block(team_id: int) -> str:
    from bot.services.local_stats_provider import current_season
    ledger = await read_finance(current_season())
    team = next((t for t in ledger.teams if t.team_id == team_id), None) if ledger else None
    return "\n\n" + team_finance_summary(team, ledger) if team and ledger else "\n\n💰 Финансовые показатели пока не опубликованы."


def team_finance_details(team: TeamPayroll, ledger: FinancialLedger) -> str:
    assert ledger.thresholds is not None
    thresholds = ledger.thresholds
    lines = [f"💰 <b>{escape(team.team_name)} · {ledger.season}</b>",
             team_finance_summary(team, ledger), "", f"Сумма зарплат источника: {money(team.gross_salary)}",
             f"Cap allocation источника: {money(team.reported_cap_allocation)}",
             f"База apron: {money(team.apron_salary)}",
             f"Потолок зарплат: {money(thresholds.salary_cap)}", f"Налоговый порог: {money(thresholds.tax_line)}",
             f"Первый apron: {money(thresholds.first_apron)}", f"Второй apron: {money(thresholds.second_apron)}"]
    for label, basis, limit in (("Первый apron", team.apron_salary, thresholds.first_apron),
                              ("Второй apron", team.apron_salary, thresholds.second_apron)):
        if basis is not None:
            difference = limit - basis
            lines.append(f"{label}: {'запас' if difference >= 0 else 'превышение'} {money(abs(difference))}")
    return "\n".join(lines)


def money(value: int | Decimal | None) -> str:
    return "—" if value is None else f"${Decimal(value) / Decimal(1_000_000):.2f} млн"


def source_note(ledger: FinancialLedger) -> str:
    date = min([ledger.as_of, *(t.accounting_as_of for t in ledger.teams if t.accounting_as_of)])
    age = datetime.now(timezone.utc) - date
    notice = ("⚠️ Оценки источника, не официальная отчетность NBA.\n"
              "Сумма для потолка включает cap holds; бонусы и исключения могут быть неполными.\n"
              '<a href="https://jjnba.com/">JJNBA / Jeremiah Thomas · CC BY 4.0</a>\n'
              if ledger.accounting_status == "estimated" else "")
    return notice + (f"Источник: {escape(ledger.source_name)} · данные на {date.astimezone(timezone.utc):%d.%m.%Y %H:%M UTC}\nПроверка источника: {ledger.as_of.astimezone(timezone.utc):%d.%m.%Y %H:%M UTC}" +
        ("\n⚠️ Данные устарели." if age > timedelta(days=1) else ""))


def apron_badge(team: TeamPayroll, ledger: FinancialLedger) -> str:
    if (not team.apron_verified and ledger.accounting_status != "estimated") or team.apron_salary is None or ledger.thresholds is None:
        return "Положение относительно apron не подтверждено"
    if team.apron_salary > ledger.thresholds.second_apron:
        return "🔴 Выше второго apron"
    if team.apron_salary > ledger.thresholds.first_apron:
        return "🟠 Выше первого apron"
    return "🟢 Не выше первого apron"


def contract_text(contract: PlayerContract, ledger: FinancialLedger) -> str:
    years = sorted(contract.years, key=lambda year: year.season)
    lines = [f"💰 <b>Контракт: {escape(contract.player_name)}</b>",
        "Действующий" if contract.status == "active" else "Будущее продление" if contract.status == "upcoming" else "Расторгнут",
        f"Общая сумма: {money(contract.total_value)}",
        f"Гарантировано: {money(contract.total_guaranteed)}"]
    for year in years:
        option = {"player": " · опция игрока", "team": " · опция команды", "early_termination": " · досрочное прекращение"}.get(year.option, "")
        lines.append(f"{year.season}: {money(year.salary)}{option}")
    lines += ["", source_note(ledger)]
    return "\n".join(lines)
