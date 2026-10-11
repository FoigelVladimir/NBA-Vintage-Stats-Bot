"""No fake zeros, no salary-only apron classification, no historical-name guessing."""
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from bot.schemas.finance import ContractYear, FinancialLedger, PlayerContract, SalaryThresholds, TeamPayroll
from bot.services.finance import apron_badge, money, contract_text


def ledger(**changes):
    return FinancialLedger(season="2026-27", as_of=datetime.now(timezone.utc), source_url="https://example.org/ledger",
        source_name="Test reference", thresholds=SalaryThresholds(source_url="https://example.org/thresholds",
            salary_cap=100, tax_line=150, first_apron=180, second_apron=200), **changes)


@pytest.mark.parametrize("value,badge", [(180,"🟢"),(181,"🟠"),(200,"🟠"),(201,"🔴")])
def test_apron_exact_boundaries(value, badge):
    team = TeamPayroll(team_id=1610612738, team_name="Boston", abbreviation="BOS",
        apron_salary=value, apron_verified=True, coverage="complete")
    assert apron_badge(team, ledger()).startswith(badge)


def test_salary_alone_does_not_attest_apron():
    team = TeamPayroll(team_id=1610612738, team_name="Boston", abbreviation="BOS", cap_salary=201)
    assert "не подтверждено" in apron_badge(team, ledger())
    with pytest.raises(ValidationError): team.model_copy(update={"apron_verified": True}).__class__.model_validate(
        {**team.model_dump(), "apron_verified": True})
    assert money(None) == "—" and money(0) == "$0.00 млн"


@pytest.mark.parametrize("salary", [-1, True, 1.5])
def test_money_requires_exact_nonnegative_integer(salary):
    with pytest.raises(ValidationError): ContractYear(season="2026-27", salary=salary)


def test_no_fake_complete_league_or_ambiguous_current_contract():
    with pytest.raises(ValidationError): ledger(coverage="complete")
    contract = PlayerContract(player_id=2544, player_name="Player", status="active")
    with pytest.raises(ValidationError): ledger(contracts=(contract, contract))
    future = contract.model_copy(update={"status": "upcoming"})
    value = ledger(contracts=(contract, future))
    assert "Будущее продление" in contract_text(future, value)
    assert "Гарантировано: —" in contract_text(contract, value)


def test_history_separates_returned_names_and_relocation(monkeypatch):
    import bot.services.team_history as history
    data = [{"team_id": 1610612760,"team_name":name,"team_tricode":abbr,"season":season,"source_file":"dated.csv","city":None}
        for name,abbr,season in [("Seattle SuperSonics","SEA","2006-07"),("Seattle SuperSonics","SEA","2007-08"),
            ("Oklahoma City Thunder","OKC","2008-09"),("Oklahoma City Thunder","OKC","2009-10")]]
    monkeypatch.setattr(history,"rows",lambda sql,args=(): [{"id":1610612760,"full_name":"Oklahoma City Thunder"}]
        if "FROM teams" in sql else data)
    eras = history.team_eras()
    assert len(eras) == 2 and eras[0].name == "Seattle SuperSonics"
    assert [era.name for era in history.historical_eras()] == ["Seattle SuperSonics"]
    data.pop(1)
    data.insert(1,{**data[0],"season":"2010-11"})
    # A gap cannot silently become one continuous historical era.
    assert len(history.team_eras()) >= 3


def test_finance_navigation_round_trips():
    from bot.keyboards.player import get_player_card_kb
    from bot.keyboards.team import TeamNavCallback
    kb = get_player_card_kb(2544, True, back_to="pay_1610612738_2")
    callbacks = [b.callback_data for row in kb.inline_keyboard for b in row]
    target = next(cb for cb in callbacks if cb.startswith("team:payroll:"))
    assert len(target.encode()) <= 64 and TeamNavCallback.unpack(target).page == 2


def test_removed_history_is_absent_from_team_navigation():
    from bot.keyboards.team import get_teams_hub_kb, get_team_card_kb, TeamNavCallback
    for keyboard in (get_teams_hub_kb(), get_team_card_kb(1610612738)):
        for row in keyboard.inline_keyboard:
            for button in row:
                if button.callback_data and button.callback_data.startswith("team:"):
                    assert TeamNavCallback.unpack(button.callback_data).action not in {"history", "historical"}
