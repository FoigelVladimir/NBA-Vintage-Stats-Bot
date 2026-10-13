from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest
from bot.domain.boxscore_identity import attest_roster_id_changes, roster_id_changes
from bot.domain.publication import observed_fields, rejection_reason
from bot.schemas.sync import SnapshotInput, StoredSnapshot


def pair():
    player = dict(
        player_id=196700043,
        player_name="DeVante Jones",
        jersey_number="3",
        minutes="07:38",
        is_starter=False,
        is_dnp=False,
        pts=0,
        reb=1,
        ast=3,
        stl=1,
        blk=0,
        fgm=0,
        fga=1,
        fg3m=0,
        fg3a=1,
        ftm=0,
        fta=0,
        tov=2,
        oreb=0,
        dreb=1,
        pf=1,
    )
    value = dict(
        game_id="0012600042",
        game_date="2026-10-12",
        status="live",
        home_team=dict(team_id=1610612757, all_players=[]),
        away_team=dict(team_id=50015, all_players=[player]),
    )
    now = datetime.now(timezone.utc)

    def observation(body, at):
        return SnapshotInput(
            data_key="box",
            kind="get_game_box_score",
            payload={
                "value": body,
                "responses": [
                    {
                        "source": "nba_web_boxscore",
                        "http_status": 200,
                        "sha256": "a" * 64,
                    }
                ],
            },
            source="nba:upstream",
            source_family="nba",
            source_version="stats-web-v3",
            fetched_at=at,
            known_fields=observed_fields(body),
            game_status="live",
            coverage_status="complete",
        )

    original = observation(value, now)
    old = StoredSnapshot(
        **original.model_dump(), snapshot_id=1, content_sha256="b" * 64
    )
    body = deepcopy(value)
    body["away_team"]["all_players"][0].update(
        player_id=196700056, minutes="09:49", pts=2, ast=4, fga=2, fgm=1
    )
    return old, observation(body, now + timedelta(seconds=60))


def test_game_local_external_id_correction_preserves_actual_new_id_and_audit():
    old, new = pair()
    assert rejection_reason(new, old) is None
    attested = attest_roster_id_changes(new, old)
    assert (
        attested.payload["value"]["away_team"]["all_players"][0]["player_id"]
        == 196700056
    )
    assert attested.payload["boxscore_identity_transitions"][0]["old_id"] == 196700043
    assert (
        attested.payload["boxscore_identity_transitions"][0]["scope"]
        == "game_roster_only"
    )
    assert "boxscore_identity_transitions" not in new.payload
    assert (
        rejection_reason(new.model_copy(update={"fetched_at": old.fetched_at}), old)
        == "older_observation"
    )


@pytest.mark.parametrize(
    "bad",
    [
        "name",
        "jersey",
        "minutes",
        "stats",
        "team",
        "nba_team",
        "nba_id",
        "duplicate",
        "provenance",
        "missing_stat",
        "forged_alias",
    ],
)
def test_identity_correction_is_not_a_general_loss_bypass(bad):
    old, new = pair()
    body = deepcopy(new.payload)
    p = body["value"]["away_team"]["all_players"][0]
    if bad == "name":
        p["player_name"] = "Someone Else"
    elif bad == "jersey":
        p["jersey_number"] = "03"
    elif bad == "minutes":
        p["minutes"] = "01:00"
    elif bad == "stats":
        p["ast"] = 2
    elif bad == "team":
        body["value"]["away_team"]["team_id"] = 50016
    elif bad == "nba_team":
        ov = deepcopy(old.payload)
        ov["value"]["away_team"]["team_id"] = 1610612747
        old = old.model_copy(update={"payload": ov})
        body["value"]["away_team"]["team_id"] = 1610612747
    elif bad == "nba_id":
        p["player_id"] = 203999
    elif bad == "duplicate":
        body["value"]["away_team"]["all_players"].append(dict(p, player_id=196700057))
    elif bad == "provenance":
        body["responses"] = []
    elif bad == "missing_stat":
        p["reb"] = None
    elif bad == "forged_alias":
        p["player_name"] = "Someone Else"
        body["boxscore_identity_transitions"] = [
            {"old_id": 196700043, "new_id": 196700056}
        ]
    new = new.model_copy(
        update={"payload": body, "known_fields": observed_fields(body["value"])}
    )
    assert not roster_id_changes(new, old)
    assert rejection_reason(new, old) == "lost_known_fields"
