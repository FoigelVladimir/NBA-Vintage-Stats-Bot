"""Per-job transport evidence: a local fallback never receives a new source timestamp."""
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json


@dataclass
class TransportEvidence:
    responses: list[dict] = field(default_factory=list)


transport_evidence: ContextVar[TransportEvidence | None] = ContextVar("transport_evidence", default=None)


def observe_response(source: str, value) -> None:
    evidence = transport_evidence.get()
    if evidence is not None:
        body = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str, allow_nan=False)
        evidence.responses.append({"source": source, "sha256": hashlib.sha256(body.encode()).hexdigest(),
            "fetched_at": datetime.now(timezone.utc).isoformat()})
