"""Financial release checks, CBA marginal tax and local-only team presentation."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from unittest.mock import AsyncMock

import pytest

from bot.schemas.finance import FinancialLedger, SalaryThresholds, TeamPayroll
from bot.services.finance import (ACCOUNTING_COMPONENTS, FinanceNotReady, checked_team_ledger,
    estimate_luxury_tax, fetch_financial_ledger, ranked_payrolls, source_note,
    team_finance_details, team_finance_summary)
from bot.services.finance_source import parse_official_thresholds, parse_team_aggregates


def complete_ledger() -> FinancialLedger:
    from nba_api.stats.static.teams import get_teams
    now = datetime.now(timezone.utc)
    thresholds = SalaryThresholds(source_url="https://pr.nba.com/2026-27-salary-cap/",
        salary_cap=100, tax_line=150, first_apron=180, second_apron=200,
        tax_bracket_amount=10, tax_bracket_source_url="https://www.nbpa.com/cba/")
    return FinancialLedger(season="2026-27", as_of=now, source_url="https://example.org/ledger",
        source_name="Fixture", thresholds=thresholds, coverage="complete", teams=tuple(
        TeamPayroll(team_id=t["id"], team_name=t["full_name"], abbreviation=t["abbreviation"],
            gross_salary=170, reported_cap_allocation=170, cap_adjustment=0, tax_adjustment=1,
            apron_adjustment=11, cap_salary=170, cap_verified=True, tax_salary=171, tax_verified=True,
            tax_repeater=False, apron_salary=181, apron_verified=True, coverage="complete",
            accounting_source_url="https://example.org/accounting", accounting_as_of=now,
            accounting_components=ACCOUNTING_COMPONENTS) for t in get_teams()))


def test_cached_identity_catalog_preserves_validation(monkeypatch):
    from bot.services.finance import _team_identities
    from nba_api.stats.static import teams
    ledger = complete_ledger()
    original = teams.get_teams
    calls = []

    def catalog():
        calls.append(True)
        return original()

    _team_identities.cache_clear()
    monkeypatch.setattr(teams, "get_teams", catalog)
    try:
        checked_team_ledger(ledger, ledger.as_of)
        checked_team_ledger(ledger, ledger.as_of)
        assert len(calls) == 1
        with pytest.raises(TypeError):
            _team_identities()[ledger.teams[0].team_id] = ("BAD", "Bad name")
        bad = ledger.teams[0].model_copy(update={"abbreviation": "BAD"})
        with pytest.raises(FinanceNotReady, match="name/ID mismatch"):
            checked_team_ledger(ledger.model_copy(update={"teams": (bad, *ledger.teams[1:])}), ledger.as_of)
    finally:
        _team_identities.cache_clear()


@pytest.mark.parametrize("salary,expected", [(149,"0"),(150,"0"),(160,"10"),
    (170,"22.50"),(171,"26"),(180,"57.5"),(190,"105"),(200,"157.5"),(211,"221.25")])
def test_progressive_tax_exact_boundaries(salary, expected):
    assert estimate_luxury_tax(salary,150,10,False,"2026-27") == Decimal(expected)


def test_repeater_and_unknown_do_not_use_standard_guess():
    assert estimate_luxury_tax(171,150,10,True,"2026-27") == Decimal(68)
    assert estimate_luxury_tax(171,150,10,None,"2026-27") is None
    assert estimate_luxury_tax(151,150,10,False,"2026-27") == Decimal(1)
    assert estimate_luxury_tax(161,150,10,False,"2026-27") == Decimal("11.25")
    with pytest.raises(ValueError): estimate_luxury_tax(171,150,0,False,"2026-27")
    with pytest.raises(ValueError): estimate_luxury_tax(171,150,10,False,"2024-25")


def test_release_hides_tax_estimate_and_player_contracts():
    ledger = complete_ledger()
    verified = checked_team_ledger(ledger,ledger.as_of)
    assert len(verified.teams)==30 and all(t.tax_estimate is None for t in verified.teams)
    assert verified.contracts == ()
    text = team_finance_details(verified.teams[0],verified)
    assert "Налоговая база" not in text and "Оценка налога на роскошь" not in text
    assert "Повторный налогоплательщик" not in text and "Первый apron" in text and "Второй apron" in text
    assert "Игрок" not in text
    assert team_finance_summary(verified.teams[0],verified) in text
    bad=ledger.teams[0].model_copy(update={'apron_adjustment':None})
    with pytest.raises(FinanceNotReady):
        checked_team_ledger(ledger.model_copy(update={'teams':(bad,*ledger.teams[1:])}),ledger.as_of)


@pytest.mark.parametrize("field,value", [("apron_verified",False),
    ("accounting_components",frozenset()),("accounting_source_url",None),
    ("accounting_as_of",None),("gross_salary",None),("cap_verified",False)])
def test_one_unverified_team_blocks_whole_league(field,value):
    ledger = complete_ledger()
    bad = ledger.teams[0].model_copy(update={field:value})
    with pytest.raises(FinanceNotReady):
        checked_team_ledger(ledger.model_copy(update={"teams":(bad,*ledger.teams[1:])}),ledger.as_of)


def test_source_age_thresholds_and_ranking_use_cap_not_apron():
    ledger = complete_ledger()
    with pytest.raises(FinanceNotReady): checked_team_ledger(ledger,ledger.as_of+timedelta(days=2))
    no_bracket = ledger.thresholds.model_copy(update={"tax_bracket_amount":None})
    assert checked_team_ledger(ledger.model_copy(update={"thresholds":no_bracket}),ledger.as_of).teams[0].tax_estimate is None
    old = ledger.model_copy(update={"as_of": ledger.as_of-timedelta(days=2)})
    assert "устарели" not in source_note(old)
    assert old.as_of.astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M МСК") in source_note(old)
    ordered = ranked_payrolls(ledger)
    assert [t.abbreviation for t in ordered] == sorted(t.abbreviation for t in ordered)
    high = ledger.teams[0].model_copy(update={"cap_salary":999,"apron_salary":1})
    assert ranked_payrolls(ledger.model_copy(update={"teams":(high,*ledger.teams[1:])}))[0] == high
    assert checked_team_ledger(ledger,ledger.as_of+timedelta(days=2),require_fresh=False).teams[0].tax_estimate is None


def source_html(season=2026, omitted=False, duplicated=False):
    from nba_api.stats.static.teams import get_teams
    teams = get_teams()
    buckets = [{"key":f"{season}|{i}","metricAggregations":[
        {"name":"teams_salary_sum","value":101},
        {"name":"teams_capAllocation_sum","value":100}]} for i in range(30)]
    if omitted: buckets.pop()
    if duplicated: buckets.append(buckets[0])
    queries = [
        {"queryKey":["NBA",season,"teamsOnNba2kPlayerTab"],"state":{"data":{"teams":{"teams":[
            {"id":str(i),"teamName":t["full_name"]} for i,t in enumerate(teams)]}}}},
        {"queryKey":[season,0,"singleSeason",True],"state":{"data":{"contracts":{"bucketAggregations":[
            {"name":"teams_nested_seasons","buckets":[{"key":"nested","bucketAggregations":[
                {"name":"teams_season_bucket","buckets":buckets}]}]}]}}}},
        # Unrelated queries are ignored instead of requiring their teams to have names/IDs.
        {"queryKey":["teamSeason"],"state":{"data":{"teams":{"teams":[{"season":{"year":season}}]}}}},
    ]
    body={"props":{"pageProps":{"initialReduxState":{"variables":{"season":season}},
        "dehydratedState":{"queries":queries}}}}
    return '<script id="__NEXT_DATA__" type="application/json">'+json.dumps(body)+'</script>'


def test_public_aggregates_never_attest_tax_apron_or_repeater():
    ledger = parse_team_aggregates(source_html(),"2026-27",datetime.now(timezone.utc))
    assert len(ledger.teams)==30
    assert all(t.cap_salary==100 and t.gross_salary==101 for t in ledger.teams)
    assert all(t.tax_salary is None and not t.cap_verified and not t.tax_verified and not t.apron_verified for t in ledger.teams)
    with pytest.raises(FinanceNotReady): checked_team_ledger(ledger,ledger.as_of)


@pytest.mark.parametrize("html", ["not json",source_html(2025),source_html(omitted=True),source_html(duplicated=True)])
def test_source_missing_season_partial_or_duplicate_blocks_publication(html):
    with pytest.raises(ValueError): parse_team_aggregates(html,"2026-27",datetime.now(timezone.utc))


def test_official_release_season_and_distinct_thresholds():
    html="2026-27 Salary Cap is $164.961 million. Tax Level is $200.428 million. First Apron Level is $209.015 million. Second Apron Level is $221.686 million."
    t=parse_official_thresholds(html,"2026-27","https://pr.nba.com/2026-27-salary-cap/")
    assert (t.salary_cap,t.tax_line,t.first_apron,t.second_apron)==(164961000,200428000,209015000,221686000)
    assert t.tax_bracket_amount is None
    with pytest.raises(ValueError): parse_official_thresholds(html,"2025-26","https://example.org")
    from pydantic import TypeAdapter
    from bot.services.finance_source import THRESHOLD_FILE
    cached=TypeAdapter(dict[str,SalaryThresholds]).validate_json(THRESHOLD_FILE.read_bytes())
    assert cached['2026-27'].second_apron==221686000
    assert cached['2026-27'].tax_bracket_amount is None


@pytest.mark.asyncio
async def test_file_import_validates_all_teams_and_derives_tax(tmp_path,monkeypatch):
    from bot.config import config
    ledger=complete_ledger();path=tmp_path/'finance.json';path.write_text(ledger.model_dump_json(),encoding='utf-8')
    monkeypatch.setattr(config,"finance_source","file");monkeypatch.setattr(config,"finance_import_file",str(path))
    result=await fetch_financial_ledger({"season":"2026-27"})
    assert result.coverage_status=="complete"
    published=FinancialLedger.model_validate(result.payload['value'])
    assert all(t.tax_estimate is None for t in published.teams)
    bad=ledger.model_copy(update={"teams":ledger.teams[:-1]})
    path.write_text(bad.model_dump_json(),encoding='utf-8')
    with pytest.raises(ValueError): await fetch_financial_ledger({"season":"2026-27"})


@pytest.mark.asyncio
async def test_live_totals_disagreement_blocks_verified_file(tmp_path,monkeypatch):
    from bot.config import config
    import bot.services.finance_source as source
    ledger=complete_ledger();path=tmp_path/'finance.json';path.write_text(ledger.model_dump_json(),encoding='utf-8')
    monkeypatch.setattr(config,"finance_source","hoopshype");monkeypatch.setattr(config,"finance_import_file",str(path))
    candidate=ledger.model_copy(update={"teams":(ledger.teams[0].model_copy(update={"gross_salary":999}),*ledger.teams[1:])})
    monkeypatch.setattr(source,"fetch_team_aggregates",AsyncMock(return_value=candidate))
    with pytest.raises(FinanceNotReady): await fetch_financial_ledger({"season":"2026-27"})


def test_player_contract_button_is_not_exposed():
    from bot.keyboards.player import get_player_card_kb
    kb=get_player_card_kb(2544,True)
    assert all(':contract:' not in (b.callback_data or '') for row in kb.inline_keyboard for b in row)


@pytest.mark.asyncio
async def test_rank_pagination_cap_order_and_mobile_width(monkeypatch):
    import re
    from html import unescape
    from bot.handlers import team as handlers
    from bot.keyboards.team import TeamNavCallback
    import bot.services.finance as finance
    from bot.presentation.grid_formatter import visual_len
    ledger=checked_team_ledger(complete_ledger(),datetime.now(timezone.utc))
    monkeypatch.setattr(finance,'read_finance',AsyncMock(return_value=ledger))
    edit=AsyncMock();monkeypatch.setattr(handlers,'safe_edit_content',edit)
    await handlers.callback_payroll_rank.__wrapped__(object(),TeamNavCallback(action='payroll_rank',page=2))
    text,kb=edit.await_args.args[1:]
    grid=unescape(re.search(r'<pre>(.*?)</pre>',text,re.S)[1])
    rows = [line for line in grid.splitlines() if re.match(r"\s*\d+\s", line)]
    assert len(rows) == 10
    assert all(visual_len(line)<=28 for line in grid.splitlines())
    assert rows[0].lstrip().startswith('11')
    callbacks=[b.callback_data for row in kb.inline_keyboard for b in row]
    pages=[TeamNavCallback.unpack(cb).page for cb in callbacks if cb.startswith('team:payroll_rank:')]
    assert pages==[1,3]
    assert 'Сортировка по сумме для потолка' in text


def test_release_does_not_require_tax_basis_repeater_or_brackets():
    ledger = complete_ledger()
    teams = tuple(t.model_copy(update={"tax_salary":None,"tax_verified":False,
        "tax_repeater":None,"tax_adjustment":None,"tax_estimate":None}) for t in ledger.teams)
    thresholds = ledger.thresholds.model_copy(update={"tax_bracket_amount":None,"tax_bracket_source_url":None})
    result = checked_team_ledger(ledger.model_copy(update={"teams":teams,"thresholds":thresholds}),ledger.as_of)
    assert len(result.teams) == 30
    assert "Оценка налога" not in team_finance_summary(result.teams[0],result)
