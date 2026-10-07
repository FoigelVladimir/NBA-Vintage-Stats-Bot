"""Exact text, button and pagination compatibility with the fbcd114 base."""
import json
from pathlib import Path
from tests.ui_cases import render_cases


def test_main_screen_snapshots():
    expected = json.loads((Path(__file__).parents[1] / "fixtures/ui_fbcd114.json").read_text())
    actual = json.loads(json.dumps(render_cases()))
    assert actual == expected
