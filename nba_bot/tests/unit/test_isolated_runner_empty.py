"""The schema-only runner never scans or copies production databases."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location(
    "isolated_runner", Path(__file__).resolve().parents[3] / "scripts/run_isolated_tests.py"
)
assert spec is not None and spec.loader is not None
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_empty_schema_mode_never_reads_primary(tmp_path, monkeypatch):
    project = tmp_path / "project"
    script = project / "scripts/run_isolated_tests.py"
    script.parent.mkdir(parents=True)
    script.touch()
    primary = project / "nba_bot/nba_bot_primary.sqlite"
    primary.parent.mkdir()
    primary.write_bytes(b"not a database: must not be opened")
    (project / "nba_bot_primary-20261012.zip").write_bytes(b"received source archive")
    calls = []
    fixture_paths = []

    def run(command, *, cwd, env):
        assert not (Path(cwd) / primary.name).exists()
        assert not (Path(cwd).parent / "nba_bot_primary-20261012.zip").exists()
        assert env["NBA_TEST_NO_NETWORK"] == "1"
        if "--basetemp" in command:
            owned = Path(command[command.index("--basetemp") + 1])
            assert owned.is_relative_to(Path(cwd).parent.parent)
            owned.mkdir()
            fixture = owned / "test.sqlite"
            fixture.write_bytes(b"owned disposable test database")
            fixture_paths.append(fixture)
        calls.append((command, Path(cwd)))
        return SimpleNamespace(returncode=0)

    original_walk = runner.os.walk

    def forbidden_scan(path, *args, **kwargs):
        if Path(path).resolve() == project.resolve():
            pytest.fail("empty mode must not search for project databases")
        return original_walk(path, *args, **kwargs)  # TemporaryDirectory cleanup.

    monkeypatch.setattr(runner, "__file__", str(script))
    monkeypatch.setattr(runner.os, "walk", forbidden_scan)
    monkeypatch.setattr(runner.subprocess, "run", run)
    monkeypatch.setattr(sys, "argv", [str(script), "--empty-database", "tests/unit"])
    assert runner.main() == 0
    assert len(calls) == 2  # Additive schema initialization, then pytest.
    assert not calls[0][1].exists()  # Temporary checkout is removed.
    assert fixture_paths and not fixture_paths[0].exists()
    assert primary.read_bytes() == b"not a database: must not be opened"


def test_empty_mode_cannot_also_request_a_database_copy(monkeypatch):
    monkeypatch.setattr(
        sys, "argv", ["runner", "--empty-database", "--database-copy", "copy.sqlite"]
    )
    with pytest.raises(SystemExit) as error:
        runner.main()
    assert error.value.code == 2


def test_runner_refuses_fixture_directory_outside_its_owned_scope(monkeypatch, tmp_path):
    external = tmp_path / "keep"
    external.mkdir()
    proof = external / "primary.sqlite"
    proof.write_bytes(b"must remain untouched")
    monkeypatch.setattr(sys, "argv", ["runner", "--empty-database", "--basetemp", str(external)])
    with pytest.raises(SystemExit) as error:
        runner.main()
    assert error.value.code == 2
    assert proof.read_bytes() == b"must remain untouched"
