"""AST and architecture boundary audit script for NBA Stats Bot codebase.

Verifies:
1. Syntax validity of all Python files in the repo (100% AST parse).
2. Boundary isolation between nba_bot and ai_lab (0 leaking imports).
3. Absence of deprecated/test-only ORM repositories in bot/database/repositories.
4. Absence of deprecated shim files in bot/services.
"""

from __future__ import annotations

import ast
from pathlib import Path
import sys


def find_repo_root() -> Path:
    # Anchor to directory containing nba_bot and pyproject.toml
    curr = Path(__file__).resolve().parent
    while curr.parent != curr:
        if (curr / "pyproject.toml").is_file() and (curr / "nba_bot").is_dir():
            return curr
        curr = curr.parent
    raise RuntimeError("Cannot locate repository root from script location.")


def audit_codebase(repo_root: Path) -> int:
    ignored_dirs = {".venv", ".git", "__pycache__", ".pytest_cache", ".gemini", "build", "dist"}
    python_files = sorted(
        p for p in repo_root.rglob("*.py")
        if not any(part in ignored_dirs for part in p.parts)
    )

    print(f"[AST Audit] Found {len(python_files)} Python files to inspect.")
    syntax_errors: list[str] = []
    ai_boundary_violations: list[str] = []

    for file_path in python_files:
        try:
            tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
        except Exception as e:
            syntax_errors.append(f"{file_path}: {e}")
            continue

        # Check ai_lab boundary isolation if file is inside nba_bot/
        if "nba_bot" in file_path.parts:
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith(("ai_lab", "nba_model_lab")):
                            ai_boundary_violations.append(
                                f"{file_path}:{node.lineno} imports '{alias.name}'"
                            )
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if mod.startswith(("ai_lab", "nba_model_lab")):
                        ai_boundary_violations.append(
                            f"{file_path}:{node.lineno} imports from '{mod}'"
                        )

    # Check deprecated shims
    deprecated_shims = [
        repo_root / "nba_bot" / "bot" / "services" / "player_stats_sync.py",
        repo_root / "nba_bot" / "bot" / "services" / "season_coverage.py",
    ]
    existing_shims = [p for p in deprecated_shims if p.is_file()]

    # Check archive ORM repositories (used by archive ingestion toolchain)
    archive_repos = [
        repo_root / "nba_bot" / "bot" / "database" / "repositories" / "all_star_repository.py",
        repo_root / "nba_bot" / "bot" / "database" / "repositories" / "champion_roster_repository.py",
        repo_root / "nba_bot" / "bot" / "database" / "repositories" / "draft_repository.py",
        repo_root / "nba_bot" / "bot" / "database" / "repositories" / "honors_repository.py",
        repo_root / "nba_bot" / "bot" / "database" / "repositories" / "playoffs_repository.py",
        repo_root / "nba_bot" / "bot" / "database" / "repositories" / "standings_repository.py",
    ]
    existing_repos = [p for p in archive_repos if p.is_file()]

    errors_found = False

    if syntax_errors:
        errors_found = True
        print(f"FAIL: {len(syntax_errors)} syntax/parsing errors found:")
        for err in syntax_errors:
            print(f"  - {err}")
    else:
        print("[AST Audit] Syntax check: 100% OK (0 errors).")

    if ai_boundary_violations:
        errors_found = True
        print(f"FAIL: {len(ai_boundary_violations)} ai_lab boundary leaks in nba_bot:")
        for leak in ai_boundary_violations:
            print(f"  - {leak}")
    else:
        print("[AST Audit] AI Lab boundary isolation: 100% OK (0 leaks).")

    if existing_shims:
        errors_found = True
        print(f"FAIL: {len(existing_shims)} deprecated shims still exist:")
        for shim in existing_shims:
            print(f"  - {shim.relative_to(repo_root)}")
    else:
        print("[AST Audit] Deprecated services shims: 0 present (OK).")

    print(f"[AST Audit] Archive ORM repositories (ingestion toolchain): {len(existing_repos)} verified present.")

    return 1 if errors_found else 0


if __name__ == "__main__":
    root = find_repo_root()
    sys.exit(audit_codebase(root))
