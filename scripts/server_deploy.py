"""Install the verified release on the server, with drift checks, graceful stop, and code rollback."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import subprocess
import tarfile
import time
from zipfile import ZipFile

ROOT = Path("/var/tmp/nba-release-20261101")
APP = Path("/opt/nba-bot")
PRIMARY_DB = Path("/var/lib/nba-bot/nba_bot_primary.sqlite")
ZIP_PATH = ROOT / "release.zip"
EXPECTED_ZIP_SHA256 = "120ce450e2bf2e696e083e88e175b11fc35733e1a2c985d05cff0c0e4ee0948c"

state = {"started_utc": datetime.now(timezone.utc).isoformat()}


def save(status: str) -> None:
    state.update(status=status, utc=datetime.now(timezone.utc).isoformat())
    (ROOT / "deployment.json").write_text(json.dumps(state, indent=2, ensure_ascii=False))


def get_service_info() -> dict[str, str]:
    text = subprocess.check_output(
        ["systemctl", "show", "nba-bot.service", "-p", "MainPID", "-p", "ActiveState", "-p", "NRestarts", "-p", "Result"],
        text=True,
    )
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line)


def get_prefs_digest() -> str:
    with sqlite3.connect(f"file:{PRIMARY_DB}?mode=ro", uri=True) as db:
        rows = db.execute("SELECT * FROM user_preferences ORDER BY 1").fetchall()
        return hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest()


def main() -> None:
    assert ZIP_PATH.exists(), f"Release zip not found: {ZIP_PATH}"
    actual_zip_sha256 = hashlib.sha256(ZIP_PATH.read_bytes()).hexdigest()
    assert actual_zip_sha256 == EXPECTED_ZIP_SHA256, f"Zip SHA mismatch: {actual_zip_sha256} != {EXPECTED_ZIP_SHA256}"
    state["zip_sha256"] = actual_zip_sha256

    state["before_service"] = get_service_info()
    assert state["before_service"]["ActiveState"] == "active", f"Service is not active: {state['before_service']}"

    # Read old and new manifests
    old_manifest_file = APP / "release-manifest.json"
    assert old_manifest_file.exists(), "Old release-manifest.json not found"
    old_manifest = json.loads(old_manifest_file.read_text())

    with ZipFile(ZIP_PATH) as z:
        assert z.testzip() is None, "Release zip testzip failed"
        new_manifest = json.loads(z.read("release-manifest.json"))
        assert not new_manifest["database_included"], "Database must not be included in release"

        old_paths = {r["path"] for r in old_manifest["files"]}
        new_paths = {r["path"] for r in new_manifest["files"]}
        removed_files = sorted(old_paths - new_paths)
        state["removed_files"] = removed_files

        # Create rollback archive
        rollback_tar = ROOT / "rollback-code.tar.gz"
        with tarfile.open(rollback_tar, "w:gz") as old_tar:
            for rel in removed_files:
                target = APP / rel
                if target.exists():
                    assert target.resolve().is_relative_to(APP) and target.is_file() and not target.is_symlink()
                    old_tar.add(target, arcname=rel, recursive=False)

            state["files"] = []
            all_target_rows = [*new_manifest["files"], {"path": "release-manifest.json"}]
            for row in all_target_rows:
                rel = row["path"]
                target = APP / rel
                assert target.resolve().is_relative_to(APP) and not target.is_symlink()
                if "sha256" in row:
                    assert hashlib.sha256(z.read(rel)).hexdigest() == row["sha256"]
                state["files"].append({"path": rel, "existed": target.exists()})
                if target.exists():
                    old_tar.add(target, arcname=rel, recursive=False)

    save("prepared")

    try:
        save("stopping")
        since = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        subprocess.run(["systemctl", "stop", "nba-bot.service"], check=True, timeout=150)

        svc = get_service_info()
        assert svc["MainPID"] == "0" and svc["Result"] == "success", f"Service did not stop cleanly: {svc}"

        journal = subprocess.check_output(
            ["journalctl", "-u", "nba-bot.service", "--since", since, "--no-pager", "-o", "json"],
            text=True,
        )
        messages = [json.loads(line).get("MESSAGE", "") for line in journal.splitlines() if line.strip()]
        assert any("AsyncDatabaseWriter stopped" in msg for msg in messages), "Writer stop message not found in journal"
        assert not any("drain timed out" in msg for msg in messages), "Writer drain timed out"

        state["writer_drained"] = True
        state["stopped_utc"] = datetime.now(timezone.utc).isoformat()

        before_prefs = get_prefs_digest()

        # Unpack new files atomically
        with ZipFile(ZIP_PATH) as z:
            for row in state["files"]:
                rel = row["path"]
                target = APP / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                temp = target.with_name(target.name + ".deploy-new")
                with temp.open("xb") as f:
                    f.write(z.read(rel))
                os.chmod(temp, 0o644)
                temp.replace(target)

        # Unlink removed files
        for rel in state["removed_files"]:
            target = APP / rel
            if target.exists():
                target.unlink()

        assert get_prefs_digest() == before_prefs, "User preferences changed during install!"
        state["preferences_unchanged_during_install"] = True

        # Ensure correct file permissions
        subprocess.run(["chown", "-R", "root:root", str(APP)], check=True)
        subprocess.run(["chown", "-R", "nba-bot:nba-bot", str(APP / "nba_bot/data")], check=True)

        save("starting")
        subprocess.run(["systemctl", "start", "nba-bot.service"], check=True)

        deadline = time.monotonic() + 210
        py = str(APP / ".venv/bin/python")
        checker = str(APP / "nba_bot/scripts/check_runtime_health.py")
        last_result = None

        while time.monotonic() < deadline:
            current_svc = get_service_info()
            if current_svc["ActiveState"] == "active" and current_svc["MainPID"] != "0":
                result = subprocess.run([py, checker, "--expected-pid", current_svc["MainPID"]], capture_output=True, text=True)
                last_result = result
                if result.returncode == 0:
                    break
            time.sleep(5)
        else:
            raise RuntimeError(f"Runtime readiness failed: code={last_result.returncode if last_result else 'None'}, out={last_result.stdout if last_result else ''}, err={last_result.stderr if last_result else ''}")

        state["process_health_exit"] = last_result.returncode

        # Refresh check
        refresh = subprocess.run([py, checker, "--expected-pid", current_svc["MainPID"], "--require-refresh"], capture_output=True, text=True)
        state["require_refresh_exit"] = refresh.returncode
        try:
            health = json.loads(refresh.stdout)
            state["after_health"] = {k: v for k, v in health.items() if k in ("pid", "heartbeat", "refresh_health", "jobs", "source_pauses", "polling", "writer_running", "worker_running")}
        except Exception as e:
            state["after_health_error"] = str(e)

        state["after_service"] = get_service_info()
        assert state["after_service"]["NRestarts"] == "0", f"Service has restarts: {state['after_service']}"

        # Verify all manifest files match on disk
        with ZipFile(ZIP_PATH) as z:
            manifest = json.loads(z.read("release-manifest.json"))
            for r in manifest["files"]:
                target = APP / r["path"]
                assert target.exists(), f"Missing file: {r['path']}"
                actual = hashlib.sha256(target.read_bytes()).hexdigest()
                assert actual == r["sha256"], f"SHA mismatch on {r['path']}: {actual} != {r['sha256']}"

        state["manifest_files"] = len(manifest["files"])
        save("installed_ready")
        print(json.dumps({"status": state["status"], "pid": state["after_service"]["MainPID"], "refresh_exit": state["require_refresh_exit"], "files": state["manifest_files"]}, indent=2))

    except BaseException as exc:
        state["failure_class"] = type(exc).__name__
        state["failure_message"] = str(exc)
        print(f"Deployment failed: {exc}, starting rollback...", flush=True)
        try:
            subprocess.run(["systemctl", "stop", "nba-bot.service"], check=True)
            rollback_tar = ROOT / "rollback-code.tar.gz"
            if rollback_tar.exists():
                with tarfile.open(rollback_tar) as old_tar:
                    for member in old_tar.getmembers():
                        target = (APP / member.name).resolve()
                        assert member.isfile() and target.is_relative_to(APP)
                        target.write_bytes(old_tar.extractfile(member).read())
                        os.chmod(target, member.mode)
            for row in state.get("files", []):
                if not row.get("existed", True):
                    (APP / row["path"]).unlink(missing_ok=True)
            subprocess.run(["systemctl", "start", "nba-bot.service"], check=True)
            save("rolled_back")
        except Exception as rb_exc:
            state["rollback_error"] = str(rb_exc)
            save("rollback_failed")
        raise


if __name__ == "__main__":
    main()
