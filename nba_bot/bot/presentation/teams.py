"""Shared presentation identities for current franchises."""
from typing import Final
from bot.analytics.rules.franchise_lineage import TEAM_ID_TO_ABBR

TEAM_EMOJIS: Final[dict[str, str]] = {
    "ATL": "🦅", "BOS": "☘️", "BKN": "⚪️", "CHA": "🐝", "CHI": "🐂",
    "CLE": "⚔️", "DAL": "🐴", "DEN": "⛏", "DET": "🔧", "GSW": "🌉",
    "HOU": "🚀", "IND": "🏎", "LAC": "⛵️", "LAL": "👑", "MEM": "🐻",
    "MIA": "🔥", "MIL": "🦌", "MIN": "🐺", "NOP": "⚜️", "NYK": "🟠",
    "OKC": "⚡️", "ORL": "🪄", "PHI": "🔵", "PHX": "☀️", "POR": "🌲",
    "SAC": "👑", "SAS": "🤠", "TOR": "🦖", "UTA": "🎷", "WAS": "🧙",
}

