"""Deterministic screen inputs, captured against fbcd114 before presentation edits."""
def render_cases():
    from bot.handlers.player import format_player_card_text
    from bot.keyboards.player import get_player_card_kb, get_seasons_paginator_kb
    from bot.keyboards.team import get_teams_hub_kb, get_team_ratings_kb
    from bot.keyboards.archive import get_archive_draft_kb, get_archive_playoffs_kb
    from bot.keyboards.scoreboard import get_box_score_kb, get_scoreboard_kb
    from bot.presentation.grid_formatter import (format_draft_page, format_player_rating_card,
        format_standings_grid, format_box_score_page, format_head_to_head_tables, format_scoreboard_view, format_playoffs_summary_view)
    from bot.schemas.stats import PlayerBioDTO, PlayerCareerStatsDTO, PlayerSeasonSummaryDTO
    from bot.schemas.ml_features import AIAnalyticsPayloadDTO
    from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO
    from bot.schemas.scoreboard import GameBoxScoreDTO, TeamBoxScoreDTO, BoxScorePlayerItemDTO, ScoreboardDTO, GameScoreEntryDTO
    from bot.analytics.rules.draft_history import get_historical_draft
    from bot.analytics.rules.standings_history import get_historical_standings
    from bot.services.percentile_rating_service import PercentileRatingService
    bio = PlayerBioDTO(player_id=893, name="Michael Jordan", position="G", is_active=False,
        photo_url="https://example.com/893.png")
    career = PlayerCareerStatsDTO(gp_total=1072, pts_total=32292, pts_per_game=30.1, fg_pct=.497, ft_pct=.835)
    seasons = [PlayerSeasonSummaryDTO(season_id=f"{year}-{(year+1)%100:02}", gp=70,
        team_abbreviation="CHI", pts_per_game=30.1) for year in range(1984, 2000)]
    draft = get_historical_draft("2024-25")
    players = [BoxScorePlayerItemDTO(player_id=i, player_name=f"Player {i}", minutes="12:00",
        pts=i, reb=0, ast=0, is_starter=i<=5) for i in range(1,13)]
    box = GameBoxScoreDTO(game_id="0022600001", game_date="2026-10-07", status="final",
        home_team=TeamBoxScoreDTO(game_id="0022600001", team_id=1610612741, team_name="Bulls", team_tri="CHI", is_home=True, total_score=78, all_players=players),
        away_team=TeamBoxScoreDTO(game_id="0022600001", team_id=1610612738, team_name="Celtics", team_tri="BOS", is_home=False, total_score=76))
    comparison = HeadToHeadCompareDTO(llm_ai_verdict=AIAnalyticsPayloadDTO(player_id=1, season="Career"), player_1=PlayerCompareItemDTO(player_id=1, player_name="Fixture One", pts=0, ast=0),
        player_2=PlayerCompareItemDTO(player_id=2, player_name="Fixture Two", pts=21, ast=0))
    from bot.analytics.rules.playoffs_history import build_playoffs_summary
    playoffs = build_playoffs_summary("1995-96", "Chicago Bulls", "Seattle SuperSonics", "4-2")
    board = ScoreboardDTO(date_str="2026-10-07", games=[GameScoreEntryDTO(game_id="0022600001",
        home_team_id=1610612741, home_team_name="Chicago Bulls", home_team_tri="CHI", home_score=78,
        away_team_id=1610612738, away_team_name="Boston Celtics", away_team_tri="BOS", away_score=76,
        status="final", status_text="Final")])
    cases = {"player": format_player_card_text(bio, career_stats=career),
        "rating": format_player_rating_card(PercentileRatingService().calculate_player_rating(893, "1995-96")),
        "standings": format_standings_grid(get_historical_standings("2024-25").east),
        "comparison": format_head_to_head_tables(comparison)}
    cases["scoreboard"] = format_scoreboard_view(board)
    cases["playoffs"] = format_playoffs_summary_view(playoffs)
    keyboards = {"player": get_player_card_kb(893, False, back_to="search"), "teams": get_teams_hub_kb(),
        "ratings": get_team_ratings_kb(season="2024-25")}
    keyboards["scoreboard"] = get_scoreboard_kb(board)
    keyboards["playoffs"] = get_archive_playoffs_kb("1995-96", all_season_series=playoffs.series)
    for page in (1,2,3):
        cases[f"draft{page}"] = format_draft_page(draft, round_num=1, page=page)
        cases[f"box{page}"] = format_box_score_page(box.home_team, page=page)
        keyboards[f"draft{page}"] = get_archive_draft_kb("2024-25", draft, page=page)
        keyboards[f"box{page}"] = get_box_score_kb(box, "home", page, 3, players[(page-1)*5:page*5])
        keyboards[f"seasons{page}"] = get_seasons_paginator_kb(893, seasons, page=page)
    cases["keyboards"] = {key: kb.model_dump(mode="json", exclude_none=True) for key,kb in keyboards.items()}
    return cases


if __name__ == "__main__":
    import json
    print(json.dumps(render_cases(), ensure_ascii=False, indent=2))
