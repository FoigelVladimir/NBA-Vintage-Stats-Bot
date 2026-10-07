"""Injected clients exercise normal source selection and evidence paths."""
from types import SimpleNamespace
import pytest
from bot.services.nba_api_adapter import NBAApiAdapter, NBA_HEADERS
from bot.services.nba_transport import NBATransport
from bot.services.source_observation import TransportEvidence, transport_evidence


async def test_live_client_timeout_headers_and_provenance():
    calls = []
    payload = {"scoreboard": {"gameDate": "2026-10-07", "games": []}}
    def client(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(get_dict=lambda: payload)
    transport = NBATransport(headers=NBA_HEADERS, scoreboard_client=client)
    adapter = NBAApiAdapter(transport=transport)
    evidence = TransportEvidence()
    token = transport_evidence.set(evidence)
    try:
        assert await adapter._fetch_cdn_live_scoreboard() == {}
    finally:
        transport_evidence.reset(token)
    assert calls[0]["timeout"] == 5
    assert calls[0]["headers"]["Origin"] == "https://www.nba.com"
    assert "Host" not in calls[0]["headers"]
    assert [r["source"] for r in evidence.responses] == ["nba_cdn_scoreboard"]
    assert adapter._cdn_board_date == "2026-10-07"


async def test_unavailable_live_clients_do_not_publish_evidence():
    def unavailable(**kwargs):
        raise RuntimeError("CDN unavailable")
    adapter = NBAApiAdapter(transport=NBATransport(
        scoreboard_client=unavailable, boxscore_client=unavailable))
    evidence = TransportEvidence()
    token = transport_evidence.set(evidence)
    try:
        assert await adapter._fetch_cdn_live_scoreboard() == {}
        assert await adapter._fetch_cdn_live_box_score("0022600001") is None
    finally:
        transport_evidence.reset(token)
    assert evidence.responses == []


async def test_injected_local_player_does_not_call_transport():
    class ForbiddenTransport:
        circuit_breaker = None
        async def execute(self, *args, **kwargs):
            pytest.fail("retired local player must not use transport")
    adapter = NBAApiAdapter(transport=ForbiddenTransport(), local_player_reader=lambda _: {
        "full_name": "Local Fixture", "height": "6-8", "weight": "220", "position": "F", "is_active": False, "fg_pct": 0.0,
        "ft_pct": None, "gp_career": 12, "pts_career": 0,
    })
    bio = await adapter.get_player_bio(999999)
    stats = await adapter.get_career_stats(999999)
    assert bio.name == "Local Fixture"
    assert stats.gp_total == 12
    assert stats.fg_pct == 0.0
    assert stats.ft_pct is None
