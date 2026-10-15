"""Accepted source→SQLite→player/team screens, with restart-safe recovery plans."""
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import func, select, update

from test_durable_sync_storage import storage
from bot.database.models import Player, PlayerGameLogRecord, SourceIssue, SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.player_game_batch import GAME_STAT_FIELDS, PlayerGameBatch, PlayerGameRow
from bot.schemas.stats import GameLogEntryDTO
from bot.schemas.sync import SnapshotInput
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.services.local_stats_provider import LocalStatsProvider, current_season, request_key
from bot.services.postgame_refresh import PostGameRefreshScheduler


def make_batch(points=20):
    season = current_season()
    day = date(int(season[:4]), 10, 7)
    entry = GameLogEntryDTO(game_id="002" + season[2:4] + "00001", game_date=day.isoformat(),
        matchup="LAL vs. GSW", pts=points, min=20, season_id=season)
    stats = dict.fromkeys(GAME_STAT_FIELDS, None)
    stats.update(pts=points, seconds=1200)
    return PlayerGameBatch(season=season, competition="Regular Season", date_from=day, date_to=day,
        rows=[PlayerGameRow(player_id=2544, team_id=1610612747, season=season,
              competition="Regular Season", entry=entry, statistics=stats)])


def observed(batch, stamp=None):
    args = batch.model_dump(mode="json", exclude={"rows"})
    return SnapshotInput(data_key=request_key("get_player_game_batch", args), kind="get_player_game_batch",
        payload={"value": batch.model_dump(mode="json")}, source="test", source_family="nba",
        source_version="1", fetched_at=stamp or datetime.now(timezone.utc), known_fields={"value"})


@pytest.mark.asyncio
async def test_confirmed_empty_days_complete_without_competition_fanout(storage):
    day = date.today() - timedelta(days=1)
    for offset in range(3):
        target = (day - timedelta(days=offset)).isoformat()
        async with storage() as session:
            await SyncRepository(session).publish(SnapshotInput(
                data_key=request_key("get_scoreboard", {"game_date": target}), kind="get_scoreboard",
                payload={"value": {"date_str": target, "games": []}}, source="nba_stats:scoreboardv3",
                source_family="nba", source_version="1", fetched_at=datetime.now(timezone.utc),
                coverage_status="complete"))
    local = LocalStatsProvider(session_factory=storage)
    assert await PostGameRefreshScheduler(local).schedule(day.isoformat(), delay=0)
    async with storage() as session:
        assert not list(await session.scalars(select(SyncJob)))
    empty = make_batch().model_copy(update={"rows": [], "date_from": day, "date_to": day})
    from bot.services.player_batch_validation import validate_daily_games
    assert await validate_daily_games(empty, storage)


@pytest.mark.asyncio
async def test_current_roster_projects_catalog_and_membership(storage):
    from bot.database.projections.player_status_sync import apply_roster_status
    async with storage() as session:
        observation = SnapshotInput(data_key="test-roster", kind="get_team_roster",
            source_family="nba", source="test", source_version="1", coverage_status="complete",
            fetched_at=datetime.now(timezone.utc), payload={"value": {"season": current_season(),
                "team_id": 1610612747, "players": [{"player_id": 42, "full_name": "New Player"}]}})
        await apply_roster_status(session, observation, 1, "a" * 64)
        await session.commit()
        player = await session.get(Player, 42)
        assert player.full_name == "New Player" and player.team_id == 1610612747


@pytest.mark.asyncio
async def test_league_rows_appear_without_individual_player_job_and_correct_in_place(storage, monkeypatch):
    import bot.database.primary_history as archive
    import bot.database.archive_read_repository as summaries
    monkeypatch.setattr(archive, "game_log", lambda *args: [])
    monkeypatch.setattr(summaries, "get_player_season_summaries", lambda *args: [])
    async with storage() as session:
        session.add(Player(id=2544, full_name="LeBron James", first_name="LeBron", last_name="James", is_active=True))
        await session.commit()
        first = observed(make_batch())
        await SyncRepository(session).publish(first)
        await SyncRepository(session).publish(observed(make_batch(23), first.fetched_at + timedelta(seconds=1)))
    local = LocalStatsProvider(session_factory=storage)
    games = await local.get_game_log(2544)
    assert len(games) == 1 and games[0].pts == 23
    async with storage() as session:
        assert await session.scalar(select(func.count()).select_from(PlayerGameLogRecord)) == 1
        assert not list(await session.scalars(select(SyncJob).where(SyncJob.operation == "get_game_log")))


@pytest.mark.asyncio
async def test_explicit_season_does_not_fallback_but_default_latest_does(storage, monkeypatch):
    import bot.database.primary_history as archive
    import bot.database.archive_read_repository as summaries
    from bot.schemas.stats import PlayerSeasonSummaryDTO
    year = int(current_season()[:4]) - 1
    prior = f"{year}-{(year + 1) % 100:02d}"
    entry = GameLogEntryDTO(game_id="002" + prior[2:4] + "00001", game_date=f"{year + 1}-04-10",
                            matchup="LAL vs. GSW", season_id=prior)
    monkeypatch.setattr(summaries, "get_player_season_summaries", lambda *args:
                        [PlayerSeasonSummaryDTO(season_id=prior, team_abbreviation="LAL", gp=1)])
    monkeypatch.setattr(archive, "game_log", lambda pid, season, *args: [entry] if season == prior else [])
    local = LocalStatsProvider(session_factory=storage)
    assert (await local.get_game_log(2544))[0].season_id == prior
    assert await local.get_game_log(2544, season=current_season()) == []


@pytest.mark.asyncio
async def test_quarantined_rows_are_not_visible(storage, monkeypatch):
    import bot.database.primary_history as archive
    import bot.database.archive_read_repository as summaries
    monkeypatch.setattr(archive, "game_log", lambda *args: [])
    monkeypatch.setattr(summaries, "get_player_season_summaries", lambda *args: [])
    async with storage() as session:
        observation = observed(make_batch())
        await SyncRepository(session).publish(observation)
        await SyncRepository(session).quarantine(issue_key="bad", source="test", source_sha256="a" * 64,
                                                evidence={"reason": "mismatch"}, data_key=observation.data_key)
    assert await LocalStatsProvider(session_factory=storage).get_game_log(2544) == []


@pytest.mark.asyncio
async def test_daily_plan_requeues_failed_job_after_restart_and_respects_backoff(storage):
    local = LocalStatsProvider(session_factory=storage)
    day = date.today().isoformat()
    assert not await PostGameRefreshScheduler(local).schedule(day, delay=0)
    async with storage() as session:
        job = await SyncRepository(session).claim("test")
        await SyncRepository(session).finish(job, error_code="timeout", max_attempts=1, retry_seconds=3600)
        old = await session.get(SyncJob, job.job_id)
        deadline = old.next_attempt_at
    assert not await PostGameRefreshScheduler(local).schedule(day, delay=0)
    async with storage() as session:
        failed = await session.get(SyncJob, job.job_id)
        assert failed.state == "failed" and failed.next_attempt_at == deadline
        operations = set(await session.scalars(select(SyncJob.operation)))
        assert operations == {"get_scoreboard"}
        assert await session.scalar(select(func.count()).select_from(SyncJob)) == 3


@pytest.mark.asyncio
async def test_team_cards_share_accepted_league_batch(storage):
    args = {"season": current_season(), "force_refresh": False}
    team = TeamAdvancedStatsDTO(team_id=1610612747, team_name="Lakers", season=current_season(),
                               ortg=115.0, drtg=110.0, net_rating=5.0, pts_per_game=112.0)
    async with storage() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_league_team_ratings", args), kind="get_league_team_ratings",
            payload={"value": [team.model_dump(mode="json")]}, source="test", source_family="nba",
            source_version="1", fetched_at=datetime.now(timezone.utc),
            fresh_until=datetime.now(timezone.utc) + timedelta(hours=18)))
    actual = await LocalStatsProvider(session_factory=storage).get_team_stats(1610612747)
    assert actual.pts_per_game == 112.0
    async with storage() as session:
        assert not list(await session.scalars(select(SyncJob)))


@pytest.mark.asyncio
async def test_current_season_requests_use_one_league_totals_job(storage):
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    local = LocalStatsProvider(session_factory=storage)
    for player_id in (2544, 201939):
        with pytest.raises(StatsServiceUnavailableError):
            await local.get_current_season_stats(player_id)
    async with storage() as session:
        jobs = list(await session.scalars(select(SyncJob)))
        assert len(jobs) == 1 and jobs[0].operation == "get_active_player_stats"


@pytest.mark.asyncio
async def test_empty_league_response_cannot_replace_known_final_rows(storage, monkeypatch):
    from bot.schemas.scoreboard import ScoreboardDTO, GameScoreEntryDTO
    from bot.services.player_batch_validation import validate_daily_games
    batch = make_batch()
    game = GameScoreEntryDTO(game_id=batch.rows[0].entry.game_id,
        home_team_id=1610612747, away_team_id=1610612744,
        home_team_name="Lakers", away_team_name="Warriors", home_team_tri="LAL", away_team_tri="GSW",
        home_score=20, away_score=15, status="final")
    board = ScoreboardDTO(date_str=batch.date_to.isoformat(), games=[game], total_games=1)
    async with storage() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_scoreboard", {"game_date": batch.date_to.isoformat()}),
            kind="get_scoreboard", payload={"value": board.model_dump(mode="json")},
            source="test", source_family="nba", source_version="1", fetched_at=datetime.now(timezone.utc)))
        await SyncRepository(session).publish(observed(batch))
    report = await validate_daily_games(batch.model_copy(update={"rows": []}), storage)
    assert not report.complete
    assert report.decisions[0].status == "incomplete"
    assert report.decisions[0].reason == "missing_game"
    async with storage() as session:
        assert await session.scalar(select(func.count()).select_from(PlayerGameLogRecord)) == 1


@pytest.mark.asyncio
async def test_cursor_does_not_advance_on_enqueue_only(storage):
    day = date.today()
    scheduler = PostGameRefreshScheduler(LocalStatsProvider(session_factory=storage))
    await scheduler.catch_up(day)
    async with storage() as session:
        assert await SyncRepository(session).latest("player-day-cursor:" + current_season()) is None
        jobs_before = await session.scalar(select(func.count()).select_from(SyncJob))
    await PostGameRefreshScheduler(scheduler.local).catch_up(day)
    async with storage() as session:
        assert await session.scalar(select(func.count()).select_from(SyncJob)) == jobs_before == 5
        jobs = list(await session.scalars(select(SyncJob)))
        assert {row.operation for row in jobs} == {"get_scoreboard"}
        assert {row.arguments["game_date"] for row in jobs} == {
            (day - timedelta(days=offset)).isoformat() for offset in range(1, 6)}


@pytest.mark.asyncio
async def test_exhausted_daily_job_recovers_after_backoff_deadline(storage):
    local = LocalStatsProvider(session_factory=storage)
    day = date.today().isoformat()
    scheduler = PostGameRefreshScheduler(local)
    await scheduler.schedule(day, delay=0)
    async with storage() as session:
        job = await SyncRepository(session).claim("test")
        await SyncRepository(session).finish(job, error_code="timeout", max_attempts=1, retry_seconds=1)
        await session.execute(update(SyncJob).where(SyncJob.id == job.job_id).values(
            next_attempt_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)))
        await session.commit()
    await PostGameRefreshScheduler(local).schedule(day, delay=0)
    async with storage() as session:
        recovered = await session.get(SyncJob, job.job_id)
        assert recovered.state == "pending" and recovered.attempts == 0


@pytest.mark.asyncio
async def test_zero_game_season_does_not_redownload_league_on_every_player_card(storage):
    async with storage() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_active_player_stats", {"season": current_season()}),
            kind="get_active_player_stats", payload={"value": {}}, source="test", source_family="nba",
            source_version="1", fetched_at=datetime.now(timezone.utc),
            fresh_until=datetime.now(timezone.utc) + timedelta(hours=18)))
    local = LocalStatsProvider(session_factory=storage)
    assert await local.get_current_season_stats(2544) is None
    assert await local.get_current_season_stats(201939) is None
    async with storage() as session:
        assert not list(await session.scalars(select(SyncJob)))


@pytest.mark.asyncio
async def test_upgrade_bootstrap_reuses_final_evidence_and_excludes_dnp(storage, monkeypatch):
    from bot.database.repositories.player_game_logs import PlayerGameLogRepository
    from bot.schemas.scoreboard import GameBoxScoreDTO, TeamBoxScoreDTO, BoxScorePlayerItemDTO
    import bot.database.primary_history as archive
    monkeypatch.setattr(archive, "game_log", lambda *args: [])
    now = datetime.now(timezone.utc)
    season = current_season()
    game_id = "001" + season[2:4] + "00002"
    home = TeamBoxScoreDTO(game_id=game_id, team_id=1610612747, team_name="Lakers", team_tri="LAL",
        is_home=True, total_score=20, starters=[BoxScorePlayerItemDTO(player_id=2544, player_name="LeBron",
        minutes="20:00", pts=20)], bench=[BoxScorePlayerItemDTO(player_id=99, player_name="DNP", is_dnp=True)])
    away = TeamBoxScoreDTO(game_id=game_id, team_id=1610612744, team_name="Warriors", team_tri="GSW",
        is_home=False, total_score=15, starters=[BoxScorePlayerItemDTO(player_id=201939, player_name="Curry",
        minutes="20:00", pts=15)])
    box = GameBoxScoreDTO(game_id=game_id, game_date=now.date().isoformat(), status="final",
                         home_team=home, away_team=away)
    async with storage() as session:
        observation = SnapshotInput(data_key=request_key("get_game_box_score", {"game_id": game_id}),
            kind="get_game_box_score", payload={"value": box.model_dump(mode="json")},
            source="test", source_family="nba", source_version="1", fetched_at=now,
            coverage_status="complete", game_status="final")
        await SyncRepository(session).publish(observation)
        from sqlalchemy import delete
        await session.execute(delete(PlayerGameLogRecord))
        await session.commit()
    assert await PlayerGameLogRepository.bootstrap_recent(storage) == 1
    assert await PlayerGameLogRepository.bootstrap_recent(storage) == 1
    async with storage() as session:
        rows = list(await session.scalars(select(PlayerGameLogRecord)))
        assert {row.player_id for row in rows} == {2544, 201939}
        assert all(row.fetched_at == now.replace(tzinfo=None) for row in rows)
    games = await LocalStatsProvider(session_factory=storage).get_game_log(2544, season_type="Pre Season")
    assert games[0].pts == 20 and games[0].season_type == "Pre Season"


@pytest.mark.asyncio
async def test_external_preseason_opponent_is_verified_but_not_projected(storage):
    from pydantic import ValidationError
    from bot.database.repositories.player_game_logs import PlayerGameLogRepository
    b = make_batch()
    base = b.rows[0].model_dump()
    base.update(competition="Pre Season")
    base['entry'].update(game_id="0012600001",season_type="Pre Season")
    nba = PlayerGameRow.model_validate(base)
    foreign = PlayerGameRow.model_validate(base | {'team_id':50015,'player_id':196700056})
    pre = PlayerGameBatch(season=b.season,competition="Pre Season",date_from=b.date_from,date_to=b.date_to,rows=[nba,foreign])
    with pytest.raises(ValidationError):
        PlayerGameRow.model_validate(base | {'competition':'Regular Season','team_id':50015})
    async with storage() as session:
        observation = observed(pre)
        snapshot_id, accepted, reason = await SyncRepository(session).publish(observation)
        assert accepted, reason
        assert len(await PlayerGameLogRepository(session).recent(nba.player_id,'Pre Season')) == 1
        assert await PlayerGameLogRepository(session).recent(foreign.player_id,'Pre Season') == []
