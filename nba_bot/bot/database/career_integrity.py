"""Reject the legacy generated career template without inventing replacements."""
from collections.abc import Mapping
import json


CAREER_FIELDS = (
    "gp_career", "pts_career", "reb_career", "ast_career",
    "fg_pct", "fg3_pct", "ft_pct", "career_payload",
)


def is_legacy_career_template(record: Mapping[str, object]) -> bool:
    """Identify the obsolete 50/500/200/100 template with no shooting evidence."""
    return (
        tuple(record.get(field) for field in CAREER_FIELDS[:4]) == (50, 500, 200, 100)
        and all(record.get(field) in (None, 0, 0.0) for field in CAREER_FIELDS[4:7])
    )


def clean_career_record(record: Mapping[str, object]) -> dict[str, object]:
    """Keep bio data; represent unverified career totals as unavailable."""
    cleaned = dict(record)
    if is_legacy_career_template(record):
        cleaned.update({field: None for field in CAREER_FIELDS})
    elif isinstance(cleaned.get("career_payload"), str):
        payload = cleaned["career_payload"]
        try:
            for _ in range(2):
                if not isinstance(payload, str):
                    break
                payload = json.loads(payload)
            cleaned["career_payload"] = payload if isinstance(payload, dict) else None
        except (TypeError, ValueError):
            cleaned["career_payload"] = None
    return cleaned
