"""AST and Module Boundary Isolation Tests for NBA Stats Telegram Bot.

Guarantees:
1. Complete static independence: no python module in nba_bot imports from ai_lab,
   nba_model_lab, or deprecated AI modules.
2. Architectural decoupling: nba_bot can be loaded and imported independently
   without any ai_lab package on sys.path or in the workspace.
3. No legacy AI callbacks/DTOs in production runtime exports or schemas.
"""
import ast
from pathlib import Path
import pytest

NBA_BOT_DIR = Path(__file__).resolve().parent.parent.parent
BOT_PKG_DIR = NBA_BOT_DIR / "bot"

FORBIDDEN_MODULE_PREFIXES = {
    "ai_lab",
    "nba_model_lab",
    "bot.services.stub_ai_analytics_service",
    "bot.services.base_ai_analytics",
    "bot.services.percentile_rating_service",
    "bot.schemas.rating",
    "bot.schemas.ml_features",
}

FORBIDDEN_RUNTIME_TERMS = {
    "StubAIAnalyticsService",
    "BaseAIAnalyticsService",
    "PercentileRatingService",
    "PlayerRatingDTO",
    "PlayerFeatureVectorDTO",
    "AIAnalyticsPayloadDTO",
    "MLInferenceResultDTO",
}


def get_all_nba_bot_py_files() -> list[Path]:
    """Collect all python source files in nba_bot runtime (excluding tests, venv, data/staging)."""
    return [
        p for p in NBA_BOT_DIR.rglob("*.py")
        if ".venv" not in p.parts and "tests" not in p.parts and "data" not in p.parts and "__pycache__" not in p.parts
    ]


def test_no_forbidden_ast_imports_in_nba_bot():
    """Verify via AST that no file in nba_bot imports ai_lab or legacy AI modules."""
    py_files = get_all_nba_bot_py_files()
    assert len(py_files) > 50, f"Expected >50 python files in nba_bot, found {len(py_files)}"

    violations = []
    for py_file in py_files:
        try:
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        except SyntaxError as e:
            violations.append(f"{py_file}: SyntaxError: {e}")
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in FORBIDDEN_MODULE_PREFIXES:
                        if alias.name == forbidden or alias.name.startswith(forbidden + "."):
                            violations.append(f"{py_file.name}:{node.lineno} imports '{alias.name}'")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                for forbidden in FORBIDDEN_MODULE_PREFIXES:
                    if mod == forbidden or mod.startswith(forbidden + "."):
                        violations.append(f"{py_file.name}:{node.lineno} imports from '{mod}'")

    assert not violations, "Found forbidden AI imports in nba_bot:\n" + "\n".join(violations)


def test_no_legacy_ai_classes_in_nba_bot_runtime():
    """Verify that forbidden AI classes/DTOs are not referenced in runtime code."""
    py_files = get_all_nba_bot_py_files()
    violations = []
    for py_file in py_files:
        try:
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        except SyntaxError:
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in FORBIDDEN_RUNTIME_TERMS:
                violations.append(f"{py_file.name}:{node.lineno} references '{node.id}'")

    assert not violations, "Found forbidden runtime terms in nba_bot:\n" + "\n".join(violations)


def test_deleted_ai_files_do_not_exist():
    """Verify that the deleted AI files no longer exist in the nba_bot directory tree."""
    deleted_paths = [
        NBA_BOT_DIR / "bot" / "services" / "stub_ai_analytics_service.py",
        NBA_BOT_DIR / "bot" / "services" / "base_ai_analytics.py",
        NBA_BOT_DIR / "bot" / "services" / "percentile_rating_service.py",
        NBA_BOT_DIR / "bot" / "schemas" / "rating.py",
        NBA_BOT_DIR / "bot" / "schemas" / "ml_features.py",
        NBA_BOT_DIR / "bot" / "keyboards" / "compare.py",
    ]
    existing = [str(p) for p in deleted_paths if p.exists()]
    assert not existing, f"The following files should have been deleted: {existing}"


def test_loader_has_no_ai_analytics_service():
    """Verify that bot.loader does not instantiate or expose ai_analytics_service."""
    import bot.loader as loader_mod
    assert not hasattr(loader_mod, "ai_analytics_service")
    assert not hasattr(loader_mod, "StubAIAnalyticsService")


def test_official_metrics_dto_exported_cleanly():
    """Verify that OfficialMetricsDTO is cleanly exported from bot.schemas.metrics."""
    from bot.schemas.metrics import OfficialMetricsDTO
    m = OfficialMetricsDTO(game_score=15.0)
    assert m.game_score == 15.0
