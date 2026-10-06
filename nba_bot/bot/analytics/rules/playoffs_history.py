"""Historical registry and resolver for NBA Playoffs brackets and summaries."""
import json
import logging
from pathlib import Path
from typing import Optional

from bot.schemas.archive import PlayoffsSeriesEntryDTO, SeasonPlayoffsSummaryDTO

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).resolve().parent / "data"

# Curated detailed series for iconic historical and modern seasons
CURATED_PLAYOFFS_SERIES: dict[str, list[PlayoffsSeriesEntryDTO]] = {
    "1954-55": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="SYR", team_2="FTW", score="4-3", winner="SYR"),
        PlayoffsSeriesEntryDTO(round_name="EDF", team_1="SYR", team_2="BOS", score="3-1", winner="SYR"),
        PlayoffsSeriesEntryDTO(round_name="WDF", team_1="FTW", team_2="MNL", score="3-1", winner="FTW"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="NYK", score="2-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="MNL", team_2="ROC", score="2-1", winner="MNL"),
    ],
    "1960-61": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="BOS", team_2="STL", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="EDF", team_1="BOS", team_2="SYR", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WDF", team_1="STL", team_2="LAL", score="4-3", winner="STL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="SYR", team_2="PHW", score="3-0", winner="SYR"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="DET", score="3-2", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="BOS", team_2="BYE", score="Bye", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="STL", team_2="BYE", score="Bye", winner="STL"),
    ],
    "1967-68": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="BOS", team_2="LAL", score="4-2", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="EDF", team_1="BOS", team_2="PHI", score="4-3", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WDF", team_1="LAL", team_2="SFW", score="4-0", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="DET", score="4-2", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="PHI", team_2="NYK", score="4-2", winner="PHI"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="CHI", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="SFW", team_2="STL", score="4-2", winner="SFW"),
    ],
    "1968-69": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="BOS", team_2="LAL", score="4-3", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="BOS", team_2="NYK", score="4-2", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="LAL", team_2="ATL", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="PHI", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="NYK", team_2="BAL", score="4-0", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="SFW", score="4-2", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="ATL", team_2="SDR", score="4-1", winner="ATL"),
    ],
    "1969-70": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="NYK", team_2="LAL", score="4-3", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="EDF", team_1="NYK", team_2="MIL", score="4-1", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="WDF", team_1="LAL", team_2="ATL", score="4-0", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="NYK", team_2="BAL", score="4-3", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="MIL", team_2="PHI", score="4-1", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="PHX", score="4-3", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="ATL", team_2="CHI", score="4-1", winner="ATL"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="BYE", score="Bye", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAL", team_2="BYE", score="Bye", winner="LAL"),
    ],
    "1970-71": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="MIL", team_2="BAL", score="4-0", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="BAL", team_2="NYK", score="4-3", winner="BAL"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="MIL", team_2="LAL", score="4-1", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BAL", team_2="PHI", score="4-3", winner="BAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="NYK", team_2="ATL", score="4-1", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="MIL", team_2="SFW", score="4-1", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="CHI", score="4-3", winner="LAL"),
    ],
    "1973-74": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="BOS", team_2="MIL", score="4-3", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="BOS", team_2="NYK", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="MIL", team_2="CHI", score="4-0", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="BUF", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="NYK", team_2="CAP", score="4-3", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="MIL", team_2="LAL", score="4-1", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="CHI", team_2="DET", score="4-3", winner="CHI"),
    ],
    "1974-75": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="GSW", team_2="WAS", score="4-0", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="WAS", team_2="BOS", score="4-2", winner="WAS"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="GSW", team_2="CHI", score="4-3", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="WAS", team_2="BUF", score="4-3", winner="WAS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="HOU", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="GSW", team_2="SEA", score="4-2", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="CHI", team_2="KCK", score="4-2", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="HOU", team_2="NYK", score="2-1", winner="HOU"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="WAS", team_2="BYE", score="Bye", winner="WAS"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SEA", team_2="DET", score="2-1", winner="SEA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="GSW", team_2="BYE", score="Bye", winner="GSW"),
    ],
    "1984-85": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="LAL", team_2="BOS", score="4-2", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="BOS", team_2="PHI", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="LAL", team_2="DEN", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="DET", score="4-2", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="PHI", team_2="MIL", score="4-0", winner="PHI"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="POR", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="DEN", team_2="UTA", score="4-1", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="BOS", team_2="CLE", score="3-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="MIL", team_2="CHI", score="3-1", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="PHI", team_2="WAS", score="3-1", winner="PHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="DET", team_2="NJN", score="3-0", winner="DET"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAL", team_2="PHX", score="3-0", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DEN", team_2="SAS", score="3-2", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="UTA", team_2="HOU", score="3-2", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="POR", team_2="DAL", score="3-1", winner="POR"),
    ],
    "1989-90": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="DET", team_2="POR", score="4-1", winner="DET"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="DET", team_2="CHI", score="4-3", winner="DET"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="POR", team_2="PHX", score="4-2", winner="POR"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="DET", team_2="NYK", score="4-1", winner="DET"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CHI", team_2="PHI", score="4-1", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="POR", team_2="SAS", score="4-3", winner="POR"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="PHX", team_2="LAL", score="4-1", winner="PHX"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="DET", team_2="IND", score="3-0", winner="DET"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="BOS", score="3-2", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CHI", team_2="MIL", score="3-1", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="PHI", team_2="CLE", score="3-2", winner="PHI"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAL", team_2="HOU", score="3-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="PHX", team_2="UTA", score="3-2", winner="PHX"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SAS", team_2="DEN", score="3-0", winner="SAS"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="POR", team_2="DAL", score="3-0", winner="POR"),
    ],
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
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CHI", team_2="ATL", score="4-1", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="MIA", team_2="NYK", score="4-3", winner="MIA"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="UTA", team_2="LAL", score="4-1", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="HOU", team_2="SEA", score="4-3", winner="HOU"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CHI", team_2="WAS", score="3-0", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="MIA", team_2="ORL", score="3-2", winner="MIA"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="CHH", score="3-0", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="ATL", team_2="DET", score="3-2", winner="ATL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="UTA", team_2="LAC", score="3-0", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="HOU", team_2="MIN", score="3-0", winner="HOU"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SEA", team_2="PHX", score="3-2", winner="SEA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAL", team_2="POR", score="3-1", winner="LAL"),
    ],
    "1997-98": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="CHI", team_2="UTA", score="4-2", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="CHI", team_2="IND", score="4-3", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="UTA", team_2="LAL", score="4-0", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CHI", team_2="CHH", score="4-1", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="IND", team_2="NYK", score="4-1", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="UTA", team_2="SAS", score="4-1", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="SEA", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CHI", team_2="NJN", score="3-0", winner="CHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="IND", team_2="CLE", score="3-0", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CHH", team_2="ATL", score="3-1", winner="CHH"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="MIA", score="3-2", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="UTA", team_2="HOU", score="3-2", winner="UTA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SEA", team_2="MIN", score="3-2", winner="SEA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAL", team_2="POR", score="3-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SAS", team_2="PHX", score="3-1", winner="SAS"),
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
    "2018-19": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="TOR", team_2="GSW", score="4-2", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="TOR", team_2="MIL", score="4-2", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="GSW", team_2="POR", score="4-0", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="MIL", team_2="BOS", score="4-1", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="TOR", team_2="PHI", score="4-3", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="GSW", team_2="HOU", score="4-2", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="POR", team_2="DEN", score="4-3", winner="POR"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="MIL", team_2="DET", score="4-0", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="TOR", team_2="ORL", score="4-1", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="PHI", team_2="BKN", score="4-1", winner="PHI"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="BOS", team_2="IND", score="4-0", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="GSW", team_2="LAC", score="4-2", winner="GSW"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DEN", team_2="SAS", score="4-3", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="POR", team_2="OKC", score="4-1", winner="POR"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="HOU", team_2="UTA", score="4-1", winner="HOU"),
    ],
    "2019-20": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="LAL", team_2="MIA", score="4-2", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="MIA", team_2="BOS", score="4-2", winner="MIA"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="LAL", team_2="DEN", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="MIA", team_2="MIL", score="4-1", winner="MIA"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="BOS", team_2="TOR", score="4-3", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="LAL", team_2="HOU", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="DEN", team_2="LAC", score="4-3", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="MIL", team_2="ORL", score="4-1", winner="MIL"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="TOR", team_2="BKN", score="4-0", winner="TOR"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="BOS", team_2="PHI", score="4-0", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="MIA", team_2="IND", score="4-0", winner="MIA"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAL", team_2="POR", score="4-1", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAC", team_2="DAL", score="4-2", winner="LAC"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DEN", team_2="UTA", score="4-3", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="HOU", team_2="OKC", score="4-3", winner="HOU"),
    ],
"2023-24": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="DAL", team_2="BOS", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="BOS", team_2="IND", score="4-0", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="MIN", team_2="DAL", score="4-1", winner="DAL"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CLE", team_2="BOS", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="IND", team_2="NYK", score="4-3", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="OKC", team_2="DAL", score="4-2", winner="DAL"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="DEN", team_2="MIN", score="4-3", winner="MIN"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="MIA", team_2="BOS", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="PHI", team_2="NYK", score="4-2", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="IND", team_2="MIL", score="4-2", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CLE", team_2="ORL", score="4-3", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="NOP", team_2="OKC", score="4-0", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DEN", team_2="LAL", score="4-1", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="MIN", team_2="PHX", score="4-0", winner="MIN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DAL", team_2="LAC", score="4-2", winner="DAL"),
    ],
    "2024-25": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="OKC", team_2="IND", score="4-3", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="IND", team_2="NYK", score="4-2", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="OKC", team_2="MIN", score="4-1", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="IND", team_2="CLE", score="4-1", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="NYK", team_2="BOS", score="4-2", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="OKC", team_2="DEN", score="4-3", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="MIN", team_2="GSW", score="4-1", winner="MIN"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CLE", team_2="MIA", score="4-0", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="IND", team_2="MIL", score="4-1", winner="IND"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="DET", score="4-2", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="BOS", team_2="ORL", score="4-1", winner="BOS"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="OKC", team_2="MEM", score="4-0", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="DEN", team_2="LAC", score="4-3", winner="DEN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="MIN", team_2="LAL", score="4-1", winner="MIN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="GSW", team_2="HOU", score="4-3", winner="GSW"),
    ],
    "2025-26": [
        PlayoffsSeriesEntryDTO(round_name="Finals", team_1="NYK", team_2="SAS", score="4-1", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="ECF", team_1="NYK", team_2="CLE", score="4-0", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="WCF", team_1="SAS", team_2="OKC", score="4-3", winner="SAS"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="CLE", team_2="DET", score="4-3", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="E-Sem", team_1="NYK", team_2="PHI", score="4-0", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="OKC", team_2="LAL", score="4-0", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="W-Sem", team_1="SAS", team_2="MIN", score="4-2", winner="SAS"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="DET", team_2="ORL", score="4-3", winner="DET"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="CLE", team_2="TOR", score="4-3", winner="CLE"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="NYK", team_2="ATL", score="4-2", winner="NYK"),
        PlayoffsSeriesEntryDTO(round_name="E-R1", team_1="PHI", team_2="BOS", score="4-3", winner="PHI"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="OKC", team_2="PHX", score="4-0", winner="OKC"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="LAL", team_2="HOU", score="4-2", winner="LAL"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="MIN", team_2="DEN", score="4-2", winner="MIN"),
        PlayoffsSeriesEntryDTO(round_name="W-R1", team_1="SAS", team_2="POR", score="4-1", winner="SAS"),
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
    """Build a playoffs summary strictly from curated series, SQLite DB, or JSON registry.
    
    Zero-Hallucination and Honest Archive: If no physical protocol records exist, returns empty series.
    """
    clean = str(season).strip()
    repair_path = DATA_DIR / "verified_playoffs_repairs.json"
    if repair_path.exists():
        with repair_path.open(encoding="utf-8") as source:
            repair = json.load(source).get(clean)
        if repair:
            return SeasonPlayoffsSummaryDTO(season=clean, champion=champion,
                finals_score=finals_score, series=[PlayoffsSeriesEntryDTO(**r) for r in repair["series"]])
    if clean in CURATED_PLAYOFFS_SERIES:
        return SeasonPlayoffsSummaryDTO(
            season=clean,
            champion=champion,
            finals_score=finals_score,
            series=CURATED_PLAYOFFS_SERIES[clean],
        )

    # 1. Query local SQLite table historical_playoffs_series
    try:
        from bot.config import BASE_DIR
        import sqlite3
        db_path = BASE_DIR / "nba_bot.db"
        if db_path.exists():
            with sqlite3.connect(str(db_path)) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()
                rows = cur.execute(
                    "SELECT round_name, team_home_tri, team_away_tri, score, winner_tri "
                    "FROM historical_playoffs_series WHERE season = ? ORDER BY round_order ASC, id ASC",
                    (clean,)
                ).fetchall()
                if rows:
                    series = [
                        PlayoffsSeriesEntryDTO(
                            round_name=str(r["round_name"]),
                            team_1=str(r["team_home_tri"]),
                            team_2=str(r["team_away_tri"]),
                            score=str(r["score"]),
                            winner=str(r["winner_tri"]),
                        )
                        for r in rows
                    ]
                    return SeasonPlayoffsSummaryDTO(
                        season=clean,
                        champion=champion,
                        finals_score=finals_score,
                        series=series,
                    )
    except Exception as exc:
        logger.debug("SQLite playoffs lookup failed: %s", exc)

    # 2. Check full historical JSON registry (all 80 seasons)
    all_json_path = DATA_DIR / "all_playoffs_series.json"
    if all_json_path.exists():
        try:
            with open(all_json_path, "r", encoding="utf-8") as f:
                all_data = json.load(f)
            if clean in all_data and all_data[clean]:
                series = [
                    PlayoffsSeriesEntryDTO(
                        round_name=str(s["round_name"]),
                        team_1=str(s["team_home_tri"]),
                        team_2=str(s["team_away_tri"]),
                        score=str(s["score"]),
                        winner=str(s["winner_tri"]),
                    )
                    for s in all_data[clean]
                ]
                return SeasonPlayoffsSummaryDTO(
                    season=clean,
                    champion=champion,
                    finals_score=finals_score,
                    series=series,
                )
        except Exception as e:
            logger.warning("Error loading all_playoffs_series.json for %s: %s", clean, e)

    # 3. Check legacy playoffs_registry.json
    json_path = DATA_DIR / "playoffs_registry.json"
    if json_path.exists():
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if clean in data and data[clean] is not None:
                return SeasonPlayoffsSummaryDTO(**data[clean])
        except Exception as e:
            logger.warning("Error loading ingested playoffs for %s: %s", clean, e)

    # Honest Archive principle: strictly empty series if no verified protocol exists
    return SeasonPlayoffsSummaryDTO(
        season=clean,
        champion=champion,
        finals_score=finals_score,
        series=[],
    )
