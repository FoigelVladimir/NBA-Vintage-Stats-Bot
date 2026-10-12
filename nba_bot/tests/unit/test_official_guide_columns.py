"""Regression: parallel conference columns must not share round state."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from import_official_guide import parse_guide_series, parse_champion_caption


def test_rounds_and_centered_final_survive_column_crop():
    left = 'FIRST ROUND\n#1 BOSTON vs. #8 ATLANTA\n(Celtics won 4-3)\nSEMIFINALS\n#1 BOSTON vs. #4 CLEVELAND\n(Celtics won 4-3)\nFINALS\n#1 BOSTON vs. #2 DETROIT\n(Celtics won 4-2)\nNBA FI\n#1 BOSTON vs. #1 LA L\n(Celtics won 4-2)'
    right = 'SEMIFINALS\n#1 LA LAKERS vs. #4 UTAH\n(Lakers won 4-2)'
    full = '2007-08 Review: Playoffs\nNBA FINALS\n#1 BOSTON vs. #1 LA LAKERS\n(Celtics won 4-2)'
    records = list(parse_guide_series({'526': {'text': full, 'halves': [left, right]}}))
    assert len(records) == 5
    assert records[0]['round_header'] == 'NBA FINALS'
    assert not any(row['team2'] == 'LA L' for row in records)
    assert next(row for row in records if row['team2'] == 'UTAH')['round_header'] == 'SEMIFINALS'


def test_combined_two_opponent_lines_are_not_accepted():
    text = '2007-08 Review: Playoffs\nNBA FINALS\n#1 BOSTON vs. #1 LA LAKERS #1 DETROIT vs. #2 ORLANDO\n(Celtics won 4-2)'
    assert list(parse_guide_series({'526': {'text': text, 'halves': []}})) == []


def test_early_playoffs_embedded_in_regular_season_chapter():
    final = 'NBA FINALS\n#1 BOSTON vs. #1 ST. LOUIS\n(Celtics won 4-3)'
    semifinal = 'SEMIFINALS\n#2 SYRACUSE vs. #3 PHILADELPHIA\n(Nationals won 2-0)'
    table = {'text': '1956-57 Review: Regular Season/Playoffs\n' + final,
             'halves': [semifinal, '']}
    records = list(parse_guide_series({'963': table}))
    assert len(records) == 2
    assert {row['season'] for row in records} == {'1956-57'}
    assert {row['round_header'] for row in records} == {'NBA FINALS', 'SEMIFINALS'}


def test_champion_photo_keeps_staff_titles_and_explicit_dual_role():
    text = ('1967-68 NBA CHAMPION BOSTON CELTICS\n'
            'Front Row (L-R): Sam Jones, Head Coach Retired Player, Player/Coach Bill Russell.\n'
            'Back Row (L-R): Assistant Coaches Former Player, Another Former Player.\n\nFINAL STANDINGS')
    people = list(parse_champion_caption(text))
    assert [person[2] for person in people] == ['Sam Jones','Bill Russell']
    assert 'Head Coach Retired Player' not in {person[2] for person in people}
    assert all(person[0] == '1967-68' for person in people)
    assert 'Another Former Player' not in {person[2] for person in people}
