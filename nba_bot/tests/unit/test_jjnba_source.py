from datetime import datetime, timezone
import json

from nba_api.stats.static.teams import get_teams
import pytest

from bot.schemas.finance import SalaryThresholds
from bot.services.finance import FinanceNotReady, checked_team_ledger
from bot.services.jjnba_source import parse_jjnba


def source():
    return {t["full_name"]: {"cap":[100],"active":[120],"dead":[10],"holds":[20],
        "alloc":[150],"space":[-50],"apron_total":[140],
        "apron1_room":[40],"apron2_room":[60]} for t in get_teams()}


def parse(data, page='2026-27 NBA Salary Cap Overview <time datetime="2026-10-05">'):
    thresholds = SalaryThresholds(source_url="https://pr.nba.com/2026-27-salary-cap/",
        salary_cap=100,tax_line=160,first_apron=180,second_apron=200)
    return parse_jjnba(json.dumps(data),page,"2026-27",datetime.now(timezone.utc),thresholds)


def test_aggregates_keep_salary_holds_and_apron_separate_and_provisional():
    ledger = parse(source())
    assert len(ledger.teams) == 30
    team = ledger.teams[0]
    assert (team.gross_salary,team.cap_salary,team.apron_salary)==(130,150,140)
    assert not team.cap_verified and not team.apron_verified
    assert ledger.accounting_status == "estimated"
    assert checked_team_ledger(ledger,ledger.as_of).coverage == "complete"


@pytest.mark.parametrize("field,value", [("alloc",151),("space",-51),
    ("cap",101),("apron1_room",41),("apron2_room",61),("dead",-1)])
def test_invalid_component_or_threshold_rejected(field,value):
    data = source()
    next(iter(data.values()))[field]=[value]
    with pytest.raises(ValueError): parse(data)


def test_wrong_season_and_partial_league_rejected():
    data=source()
    with pytest.raises(ValueError): parse(data,"2025-26 NBA Salary Cap Overview")
    data.pop(next(iter(data)))
    with pytest.raises(ValueError): parse(data)


def test_update_date_required_and_not_replaced_by_fetch_date():
    with pytest.raises(ValueError):
        parse(source(), "2026-27 NBA Salary Cap Overview")
    ledger = parse(source())
    assert ledger.source_updated_at < ledger.as_of
    from bot.services.finance import source_note, ranked_payrolls
    assert len(ranked_payrolls(ledger)) == 30
    assert "Оценка платежки" in source_note(ledger) and "⚠" not in source_note(ledger)
    assert "Данные устарели" not in source_note(ledger)
    assert "МСК" in source_note(ledger)
    assert "UTC" not in source_note(ledger)
    assert "JJNBA" not in source_note(ledger)
    assert "href=" not in source_note(ledger)
    assert "Источник:" not in source_note(ledger)


def test_stale_observation_snapshot_is_valid_and_immediately_expired():
    from bot.services.finance import ledger_snapshot
    ledger = parse(source())
    snapshot = ledger_snapshot(ledger)
    assert snapshot.fresh_until == snapshot.fetched_at
    assert snapshot.payload["value"]["source_updated_at"].startswith("2026-10-05")
