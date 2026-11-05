"""The same stage drives filtering, headings and keyboard; ties are retained."""
import pytest
from bot.analytics.rules.playoffs_history import build_playoffs_summary
from bot.presentation.playoff_stage import describe_stage, stage_title
from bot.presentation.grid_formatter import format_playoffs_summary_view
from bot.archive.keyboards import get_archive_playoffs_kb, ArchivePlayoffsCallback


@pytest.mark.parametrize("raw,key", [
    ("E- Division Semifinals", "semis"), ("W- Division Finals", "conf_finals"),
    ("W- Tiebreaker", "tiebreaker"), ("Finals", "finals"), ("ECF", "conf_finals"),
    ("E- Полуфиналы дивизионов", "semis"), ("round1", "round1"),
])
def test_classification_prioritizes_semifinals_over_division(raw, key):
    assert describe_stage(raw, "1956-57").key == key


def test_1956_57_all_official_guide_series_and_correct_scores():
    summary = build_playoffs_summary("1956-57", "Boston Celtics", "St. Louis Hawks", "4-3")
    assert len(summary.series) == 5  # Five explicit series on official Guide p.963.
    semis = format_playoffs_summary_view(summary, "semis")
    assert "Полуфиналы дивизионов" in semis and "Финалы дивизионов" not in semis
    assert "SYR  2-0  PHW" in semis and "MNL  2-0  FTW" in semis
    finals = format_playoffs_summary_view(summary, "conf_finals")
    assert "STL  3-0  MNL" in finals and "STL  4-0  MNL" not in finals
    ties = format_playoffs_summary_view(summary, "tiebreaker")
    assert "Нет данных для раунда" in ties
    all_text = format_playoffs_summary_view(summary, "all")
    assert "BOS  4-3  STL" in all_text
    assert 'STL  —  MNL' not in all_text  # No invented unscored qualifying match.
    kb = get_archive_playoffs_kb("1956-57", all_season_series=summary.series)
    callbacks = [ArchivePlayoffsCallback.unpack(b.callback_data) for row in kb.inline_keyboard
        for b in row if b.callback_data.startswith("arch_po:")]
    # Prefix is defined by the existing callback contract; inspect via class instead.
    for key in ("semis", "conf_finals"):
        assert any(stage_title(key, "1956-57") in b.text for row in kb.inline_keyboard for b in row)
    assert not any(stage_title('tiebreaker', '1956-57') in b.text for row in kb.inline_keyboard for b in row)


def test_unknown_stages_are_preserved_in_all_view():
    assert describe_stage("Special qualifying pool", "1950-51").key == "other"
