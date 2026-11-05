"""An empty fallback screen cannot stand in for available archive data under load."""
import random

from bot.archive.keyboards import ArchiveStandingsCallback
from bot.players.keyboards import PlayerNavCallback
from tests.load.scenarios import flows


def test_archive_load_checks_available_navigation_and_requested_player_period():
    checked = set()
    for seed in range(200):
        actions = flows(random.Random(seed), "2026-10-16", "0012600018")
        for action in actions:
            if action.group == "archive" and action.payload.startswith("arch_stnd:"):
                selected = ArchiveStandingsCallback.unpack(action.payload)
                assert action.expected == ArchiveStandingsCallback(
                    season_id=selected.season_id, conf="West").pack()
                checked.add("standings")
            if action.group == "player_stats" and action.payload.startswith("pnav:"):
                selected = PlayerNavCallback.unpack(action.payload)
                if selected.action in ("advanced", "season_detail"):
                    assert action.expected == selected.sub_key == "2015-16"
                    checked.add(selected.action)
    assert checked == {"standings", "advanced", "season_detail"}
