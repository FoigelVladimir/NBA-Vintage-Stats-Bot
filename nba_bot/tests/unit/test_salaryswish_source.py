from datetime import datetime, timezone

from nba_api.stats.static.teams import get_teams
import pytest

from bot.schemas.finance import SalaryThresholds
from bot.services.finance import FinanceNotReady, checked_team_ledger
from bot.services.salaryswish_source import parse_salaryswish


def page() -> str:
    return "2026-27 SALARY CAP" + "".join(
        f'<tr data-sort-tm="{t["abbreviation"]}" data-sort-ch="160" '
        'data-sort-cr="-60" data-sort-lr="-20" data-sort-ar="-10" '
        'data-sort-secondApronRoom="10"></tr>' for t in get_teams())


def parse(html: str):
    thresholds = SalaryThresholds(source_url="https://pr.nba.com/2026-27-salary-cap/",
        salary_cap=100, tax_line=150, first_apron=180, second_apron=200)
    return parse_salaryswish(html, "2026-27", datetime.now(timezone.utc), thresholds)


def test_separate_observed_bases_never_authorize_release():
    ledger = parse(page())
    assert len(ledger.teams) == 30
    team = ledger.teams[0]
    assert (team.cap_salary, team.tax_salary, team.apron_salary) == (160, 170, 190)
    assert team.gross_salary is None and team.tax_repeater is None
    assert not team.cap_verified and not team.tax_verified and not team.apron_verified
    with pytest.raises(FinanceNotReady):
        checked_team_ledger(ledger, ledger.as_of)


@pytest.mark.parametrize("before,after", [
    ("2026-27", "2025-26"), ('data-sort-cr="-60"', 'data-sort-cr="-61"'),
    ('data-sort-secondApronRoom="10"', 'data-sort-secondApronRoom="11"'),
    ('data-sort-lr="-20"', 'data-sort-lr="unknown"'),
    ('data-sort-tm="ATL"', 'data-sort-tm="BOS"'),
])
def test_inconsistent_or_incomplete_source_rejected(before, after):
    with pytest.raises(ValueError):
        parse(page().replace(before, after))
