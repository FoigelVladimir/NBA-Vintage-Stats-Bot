"""Exact USD amounts; missing financial information is never a zero salary."""
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl, model_validator

Money = Annotated[int, Field(strict=True, ge=0)]


def valid_season(value: str) -> str:
    if (int(value[:4]) + 1) % 100 != int(value[5:]):
        raise ValueError("invalid consecutive financial season")
    return value


Season = Annotated[str, Field(pattern=r"^\d{4}-\d{2}$"), AfterValidator(valid_season)]


class FinanceDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ContractYear(FinanceDTO):
    season: Season
    salary: Money | None = Field(default=None, ge=0)
    cap_hit: Money | None = Field(default=None, ge=0)
    guaranteed: Money | None = Field(default=None, ge=0)
    option: Literal["player", "team", "early_termination"] | None = None

    @model_validator(mode="after")
    def validate_guarantee(self) -> Self:
        if self.guaranteed is not None and self.salary is not None and self.guaranteed > self.salary:
            raise ValueError("guarantee exceeds salary")
        return self


class PlayerContract(FinanceDTO):
    player_id: int = Field(gt=0)
    player_name: str = Field(min_length=1)
    team_id: int | None = Field(default=None, ge=1610612737, le=1610612766)
    status: Literal["active", "upcoming", "terminated"]
    kind: Literal["standard", "two_way", "ten_day", "training_camp"] = "standard"
    signed_at: datetime | None = None
    total_value: Money | None = Field(default=None, ge=0)
    total_guaranteed: Money | None = Field(default=None, ge=0)
    years: tuple[ContractYear, ...] = ()

    @model_validator(mode="after")
    def validate_years(self) -> Self:
        if len({year.season for year in self.years}) != len(self.years):
            raise ValueError("duplicate contract seasons")
        if self.total_guaranteed is not None and self.total_value is not None and self.total_guaranteed > self.total_value:
            raise ValueError("guarantee exceeds contract value")
        return self


class PayrollEntry(FinanceDTO):
    player_id: int | None = Field(default=None, gt=0)
    name: str = Field(min_length=1)
    position: str | None = None
    category: Literal["roster", "dead_money", "two_way", "cap_hold", "adjustment"]
    cap_hit: Money | None = Field(default=None, ge=0)


class TeamPayroll(FinanceDTO):
    team_id: int = Field(ge=1610612737, le=1610612766)
    team_name: str = Field(min_length=1)
    abbreviation: str = Field(min_length=2, max_length=3)
    entries: tuple[PayrollEntry, ...] = ()
    gross_salary: Money | None = None
    reported_cap_allocation: Money | None = None
    cap_adjustment: int | None = Field(default=None, strict=True)
    tax_adjustment: int | None = Field(default=None, strict=True)
    apron_adjustment: int | None = Field(default=None, strict=True)
    cap_salary: Money | None = Field(default=None, ge=0)
    cap_verified: bool = False
    tax_salary: Money | None = Field(default=None, ge=0)
    tax_verified: bool = False
    tax_repeater: bool | None = None
    tax_estimate: Decimal | None = Field(default=None, ge=0, allow_inf_nan=False)
    accounting_source_url: HttpUrl | None = None
    accounting_as_of: datetime | None = None
    accounting_components: frozenset[str] = frozenset()
    apron_salary: Money | None = Field(default=None, ge=0)
    apron_verified: bool = False
    coverage: Literal["partial", "complete"] = "partial"

    @model_validator(mode="after")
    def validate_apron(self) -> Self:
        if self.cap_verified and self.cap_salary is None:
            raise ValueError("verified cap basis is missing")
        if self.tax_verified and self.tax_salary is None:
            raise ValueError("verified tax basis is missing")
        if self.tax_estimate is not None and (not self.tax_verified or self.tax_repeater is None):
            raise ValueError("tax estimate requires verified basis and repeater status")
        if self.apron_verified and (self.apron_salary is None or self.coverage != "complete"):
            raise ValueError("apron classification requires a complete verified accounting basis")
        identities = [(entry.player_id, entry.category) for entry in self.entries if entry.player_id]
        if len(set(identities)) != len(identities):
            raise ValueError("duplicate payroll entries")
        return self


class SalaryThresholds(FinanceDTO):
    source_url: HttpUrl
    salary_cap: Money = Field(gt=0)
    tax_line: Money = Field(gt=0)
    first_apron: Money = Field(gt=0)
    second_apron: Money = Field(gt=0)
    tax_bracket_amount: Money | None = Field(default=None, gt=0)
    tax_bracket_source_url: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        if not self.salary_cap < self.tax_line < self.first_apron < self.second_apron:
            raise ValueError("invalid salary threshold order")
        return self


class FinancialLedger(FinanceDTO):
    accounting_status: Literal["verified", "estimated"] = "verified"
    source_updated_at: datetime | None = None
    season: Season
    as_of: datetime
    source_url: HttpUrl
    source_name: str = Field(min_length=1)
    thresholds: SalaryThresholds | None = None
    contracts: tuple[PlayerContract, ...] = ()
    teams: tuple[TeamPayroll, ...] = ()
    coverage: Literal["partial", "complete"] = "partial"

    @model_validator(mode="after")
    def validate_ledger(self) -> Self:
        if self.as_of.utcoffset() is None:
            raise ValueError("financial source date must include timezone")
        if self.source_updated_at is not None and self.source_updated_at.utcoffset() is None:
            raise ValueError("financial update date must include timezone")
        ids = [team.team_id for team in self.teams]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate payroll teams")
        if self.coverage == "complete" and (len(ids) != 30 or any(team.coverage != "complete" for team in self.teams)):
            raise ValueError("complete league ledger requires all thirty teams")
        active = [contract.player_id for contract in self.contracts if contract.status == "active"]
        if len(set(active)) != len(active):
            raise ValueError("ambiguous active contract")
        return self
