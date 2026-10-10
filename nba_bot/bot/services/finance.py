"""Validated financial imports and local-only screen reads. No paid service is enabled."""
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from html import escape
from pathlib import Path

from bot.database.repositories.sync import SyncRepository
from bot.schemas.finance import FinancialLedger, PlayerContract, TeamPayroll
from bot.schemas.sync import SnapshotInput


def finance_key(season: str) -> str:
    from bot.services.local_stats_provider import request_key
    return request_key("get_financial_ledger", {"season": season})


async def fetch_financial_ledger(arguments: dict[str, str]) -> SnapshotInput:
    from bot.config import config
    if not config.finance_import_file:
        raise ValueError("financial source is not configured")
    path = Path(config.finance_import_file).resolve(strict=True)
    if path.suffix.lower() != ".json" or path.stat().st_size > 2_000_000:
        raise ValueError("financial import must be bounded JSON")
    ledger = FinancialLedger.model_validate_json(await asyncio.to_thread(path.read_bytes))
    if ledger.season != arguments["season"]:
        raise ValueError("financial season mismatch")
    if ledger.as_of > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise ValueError("financial source date is in the future")
    return SnapshotInput(data_key=finance_key(ledger.season), kind="get_financial_ledger",
        payload={"value": ledger.model_dump(mode="json")}, source=str(ledger.source_url),
        source_family="finance", source_version="ledger-v1", fetched_at=ledger.as_of,
        fresh_until=ledger.as_of + timedelta(days=1), coverage_status=ledger.coverage,
        known_fields=frozenset({"value.season"}), verification_status="source_matched")


async def read_finance(season: str) -> FinancialLedger | None:
    from bot.database.session import get_session
    async with get_session() as session:
        snapshot = await SyncRepository(session).latest(finance_key(season))
    return FinancialLedger.model_validate(snapshot.payload["value"]) if snapshot else None


def money(value: int | None) -> str:
    return "—" if value is None else f"${Decimal(value) / Decimal(1_000_000):.2f} млн"


def source_note(ledger: FinancialLedger) -> str:
    age = datetime.now(timezone.utc) - ledger.as_of
    return (f"Источник: {escape(ledger.source_name)} · данные на {ledger.as_of.astimezone(timezone.utc):%d.%m.%Y %H:%M UTC}" +
        ("\n⚠️ Данные устарели." if age > timedelta(days=1) else ""))


def apron_badge(team: TeamPayroll, ledger: FinancialLedger) -> str:
    if not team.apron_verified or team.apron_salary is None or ledger.thresholds is None:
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
