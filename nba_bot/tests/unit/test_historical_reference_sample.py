"""Offline external-document values on the isolated, repaired database copy."""
import importlib.util
import json
from pathlib import Path
import pytest

pytestmark = pytest.mark.archive_data

ROOT = Path(__file__).resolve().parents[3]
FACTS = json.loads((ROOT / "docs/historical_reference_facts.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sampled(archive_database):
    spec = importlib.util.spec_from_file_location("sample_audit", ROOT / "scripts/audit_historical_sample.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.audit(archive_database)


@pytest.mark.parametrize("key", [item["key"] for item in FACTS["sets"] if item["kind"] != "gap"])
def test_external_document_fields_and_screen(sampled, key):
    result = next(row for row in sampled["results"] if row["key"] == key)
    assert result["status"] == "source_matched", result
    assert all(field["status"] == "source_matched" for field in result["fields"])
    assert result.get("screen_values_present", True)


def test_missing_references_are_not_called_verified(sampled):
    assert len(sampled["results"]) == 16
    assert sampled["status_counts"]["insufficient_data"] == 6
    assert sampled["archive_certified"] is False
