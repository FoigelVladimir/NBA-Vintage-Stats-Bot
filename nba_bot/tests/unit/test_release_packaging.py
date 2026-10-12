"""Deployment output has a closed file list and verifiable source hashes."""

import hashlib
import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

spec = importlib.util.spec_from_file_location(
    "build_release", Path(__file__).resolve().parents[3] / "scripts/build_release.py"
)
assert spec is not None and spec.loader is not None
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "project"
    for name in (*builder.REQUIRED_FILES, "nba_bot/bot/config.py"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("runtime fixture", encoding="utf-8")
    for name in (
        "nba_bot/.env",
        "nba_bot/nba_bot_primary.sqlite",
        "nba_bot/nba_bot_primary.sqlite-wal",
        "nba_bot/data/runtime-health.json",
        "nba_bot/tests/test_example.py",
        "ai_lab/secret.py",
        "nba_bot/data/staging/copy.sqlite",
        "docs/old_report.md",
    ):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("must never ship", encoding="utf-8")
    return root


def test_release_omits_secrets_databases_tests_lab_and_temporary_files(
    project, tmp_path
):
    destination = tmp_path / "release.zip"
    result = builder.build_release(project, destination)
    with ZipFile(destination) as archive:
        names = set(archive.namelist())
        assert names == {
            *builder.REQUIRED_FILES,
            "nba_bot/bot/config.py",
            "release-manifest.json",
        }
        manifest = json.loads(archive.read("release-manifest.json"))
        assert not manifest["database_included"]
        assert len(manifest["files"]) == result["files"]
        for entry in manifest["files"]:
            body = archive.read(entry["path"])
            assert hashlib.sha256(body).hexdigest() == entry["sha256"]
            assert b"must never ship" not in body


def test_missing_runtime_asset_aborts_without_publishing(project, tmp_path):
    (project / "nba_bot/data/sources/team-finance-thresholds.json").unlink()
    destination = tmp_path / "release.zip"
    with pytest.raises(FileNotFoundError):
        builder.build_release(project, destination)
    assert not destination.exists()


def test_existing_release_is_preserved(project, tmp_path):
    destination = tmp_path / "release.zip"
    destination.write_bytes(b"previous release")
    with pytest.raises(FileExistsError):
        builder.build_release(project, destination)
    assert destination.read_bytes() == b"previous release"
