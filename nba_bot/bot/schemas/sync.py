"""Validated immutable storage contracts; observation time is never UI edit time."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SnapshotInput(BaseModel):
    model_config = ConfigDict(frozen=True)
    data_key: str = Field(min_length=1, max_length=300)
    kind: str = Field(min_length=1, max_length=50)
    payload: dict
    source: str = Field(min_length=1, max_length=300)
    source_version: str = Field(min_length=1, max_length=100)
    source_family: str = Field(min_length=1, max_length=100)
    fetched_at: datetime
    fresh_until: datetime | None = None
    coverage_status: Literal["unknown", "partial", "complete"] = "partial"
    verification_status: Literal["source_matched", "independent", "insufficient", "disputed"] = "insufficient"
    known_fields: frozenset[str] = frozenset()
    game_status: Literal["scheduled", "live", "final"] | None = None

    @field_validator("fetched_at", "fresh_until")
    @classmethod
    def require_timezone(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("observation times must be timezone-aware")
        return value

    @model_validator(mode="after")
    def validate_freshness(self):
        if self.fresh_until is not None and self.fresh_until < self.fetched_at:
            raise ValueError("fresh_until precedes fetched_at")
        return self


class StoredSnapshot(SnapshotInput):
    snapshot_id: int
    content_sha256: str


class ClaimedJob(BaseModel):
    model_config = ConfigDict(frozen=True)
    job_id: int
    data_key: str
    operation: str
    arguments: dict
    attempts: int
    network_attempts: int = Field(default=0, ge=0)
    priority: int = 10
    lease_owner: str
    scheduled_at: datetime | None = None


class RetentionPolicy(BaseModel):
    model_config = ConfigDict(frozen=True)
    live_hours: int = Field(default=6, ge=1)
    live_versions_per_key: int = Field(default=20, ge=1)
    final_versions_per_key: int = Field(default=2, ge=1)
    ordinary_versions_per_key: int = Field(default=2, ge=1)
    diagnostic_days: int = Field(default=7, ge=1)
    diagnostic_limit: int = Field(default=1000, ge=1)
    completed_job_days: int = Field(default=7, ge=1)
    failed_job_days: int = Field(default=14, ge=1)
    max_payload_bytes: int = Field(default=2_000_000, ge=1000)
