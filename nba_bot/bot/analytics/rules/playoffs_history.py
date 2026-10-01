"""Historical registry and resolver for NBA Playoffs brackets and summaries."""
from typing import Optional

from bot.schemas.archive import PlayoffsSeriesEntryDTO, SeasonPlayoffsSummaryDTO

# Curated detailed series for iconic historical and modern seasons
CURATED_PLAYOFFS_SERIES: dict[str, list[PlayoffsSeriesEntryDTO]] = {
    "1995-96": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="CHI", team_2="SEA", score="4-2", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="CHI", team_2="ORL", score="4-0", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="SEA", team_2="UTA", score="4-3", winner="SEA"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CHI", team_2="NYK", score="4-1", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="ORL", team_2="ATL", score="4-1", winner="ORL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="SEA", team_2="HOU", score="4-0", winner="SEA"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="UTA", team_2="SAS", score="4-2", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CHI", team_2="MIA", score="3-0", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="ORL", team_2="DET", score="3-0", winner="ORL"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="CLE", score="3-0", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="ATL", team_2="IND", score="3-2", winner="ATL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SEA", team_2="SAC", score="3-1", winner="SEA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SAS", team_2="PHX", score="3-1", winner="SAS"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="UTA", team_2="POR", score="3-2", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="HOU", team_2="LAL", score="3-1", winner="HOU"),
    ],
    "1996-97": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="CHI", team_2="UTA", score="4-2", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="CHI", team_2="MIA", score="4-1", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="UTA", team_2="HOU", score="4-2", winner="UTA"),
    ],
    "1997-98": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="CHI", team_2="UTA", score="4-2", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="CHI", team_2="IND", score="4-3", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="UTA", team_2="LAL", score="4-0", winner="UTA"),
    ],
    "2015-16": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="CLE", team_2="GSW", score="4-3", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="CLE", team_2="TOR", score="4-2", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="GSW", team_2="OKC", score="4-3", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CLE", team_2="ATL", score="4-0", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="TOR", team_2="MIA", score="4-3", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="GSW", team_2="POR", score="4-1", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="OKC", team_2="SAS", score="4-2", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CLE", team_2="DET", score="4-0", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="TOR", team_2="IND", score="4-3", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="MIA", team_2="CHA", score="4-3", winner="MIA"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="ATL", team_2="BOS", score="4-2", winner="ATL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="GSW", team_2="HOU", score="4-1", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SAS", team_2="MEM", score="4-0", winner="SAS"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="OKC", team_2="DAL", score="4-1", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="POR", team_2="LAC", score="4-2", winner="POR"),
    ],
    "2017-18": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="GSW", team_2="CLE", score="4-0", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="CLE", team_2="BOS", score="4-3", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="GSW", team_2="HOU", score="4-3", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CLE", team_2="TOR", score="4-0", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="PHI", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="GSW", team_2="NOP", score="4-1", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="HOU", team_2="UTA", score="4-1", winner="HOU"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="TOR", team_2="WAS", score="4-2", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="BOS", team_2="MIL", score="4-3", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="PHI", team_2="MIA", score="4-1", winner="PHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CLE", team_2="IND", score="4-3", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="HOU", team_2="MIN", score="4-1", winner="HOU"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="GSW", team_2="SAS", score="4-1", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="NOP", team_2="POR", score="4-0", winner="NOP"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="UTA", team_2="OKC", score="4-2", winner="UTA"),
    ],
    "2019-20": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="LAL", team_2="MIA", score="4-2", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="MIA", team_2="BOS", score="4-2", winner="MIA"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="LAL", team_2="DEN", score="4-1", winner="LAL"),
    ],
    "2023-24": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="BOS", team_2="DAL", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="BOS", team_2="IND", score="4-0", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="DAL", team_2="MIN", score="4-1", winner="DAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="CLE", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="IND", team_2="NYK", score="4-3", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="DAL", team_2="OKC", score="4-2", winner="DAL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="MIN", team_2="DEN", score="4-3", winner="MIN"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="BOS", team_2="MIA", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="PHI", score="4-2", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="IND", team_2="MIL", score="4-2", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CLE", team_2="ORL", score="4-3", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="OKC", team_2="NOP", score="4-0", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DEN", team_2="LAL", score="4-1", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="MIN", team_2="PHX", score="4-0", winner="MIN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DAL", team_2="LAC", score="4-2", winner="DAL"),
    ],
    "2024-25": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="BOS", team_2="DAL", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="BOS", team_2="NYK", score="4-2", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="DAL", team_2="OKC", score="4-3", winner="DAL"),
    ],
}


def resolve_team_tricode(team_str: str, season: Optional[str] = None) -> str:
    """Resolve team name or string to clean 3-letter tri-code."""
    clean = str(team_str).strip()
    if len(clean) == 3 and clean.isupper():
        return clean
    from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
    t_id = FranchiseLineageRegistry.get_team_id_by_name(clean)
    if t_id:
        ident = FranchiseLineageRegistry.get_team_identity(t_id, season)
        return ident.abbreviation
    return clean[:3].upper()


def build_playoffs_summary(season: str, champion: str, runner_up: str, finals_score: str) -> SeasonPlayoffsSummaryDTO:
    """Build a playoffs summary with curated series if available, or generated Finals entry."""
    clean = str(season).strip()
    if clean in CURATED_PLAYOFFS_SERIES:
        series_list = CURATED_PLAYOFFS_SERIES[clean]
    else:
        champ_tri = resolve_team_tricode(champion, clean)
        runner_tri = resolve_team_tricode(runner_up, clean)
        winner = champ_tri if finals_score != "TBD" else "TBD"
        score = finals_score if finals_score else "4-X"
        series_list = [
            PlayoffsSeriesEntryDTO(
                round_name="Finals",
                team_1=champ_tri,
                team_2=runner_tri,
                score=score,
                winner=winner,
            )
        ]

    return SeasonPlayoffsSummaryDTO(
        season=clean,
        champion=champion,
        finals_score=finals_score,
        series=series_list,
    )
