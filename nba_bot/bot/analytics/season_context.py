"""Compatible presentation helpers; season reads belong to the repository."""

from bot.database.season_benchmarks import ADVANCED
from bot.database.season_benchmarks import get_season_context as get_season_context


def suffix(context, code):
    values = context.benchmarks.get(code, {})
    percent = code in {"FG%", "3PT%", "FT%", "TS%", "eFG%", "3PAr", "FTr"}

    def fmt(v):
        return (
            "—"
            if v is None
            else format(
                v * (100 if percent else 1), ".3f" if code == "WS/48" else ".1f"
            )
            + ("%" if percent or code.endswith("%") else "")
        )

    return f" (лига: {fmt(values.get('league'))}; {context.season_position or 'позиция'}: {fmt(values.get('position'))})"


def annotate(text, context):
    """Add context only to actual metric rows, never prose or career reports."""
    if context is None or not context.benchmarks:
        return text
    aliases = {
        "Очки (PTS)": "PTS",
        "Подборы (REB)": "REB",
        "Передачи (AST)": "AST",
        "Перехваты (STL)": "STL",
        "Блок-шоты (BLK)": "BLK",
        "Потери (TOV)": "TOV",
        "Игровые минуты (MIN)": "MIN",
        "С игры (FG%)": "FG%",
        "3-очковые (3PT%)": "3PT%",
        "Штрафные (FT%)": "FT%",
        "Матчей сыграно (GP)": "GP",
        "Подборы в нападении (OREB)": "OREB",
        "Подборы в защите (DREB)": "DREB",
        "Фолы (PF)": "PF",
        "Попадания с игры (FGM)": "FGM",
        "Попытки с игры (FGA)": "FGA",
        "Трехочковые попадания (3PM)": "3PM",
        "Трехочковые попытки (3PA)": "3PA",
        "Попадания штрафных (FTM)": "FTM",
        "Попытки штрафных (FTA)": "FTA",
        "True Shooting (TS%)": "TS%",
        "Effective FG (eFG%)": "eFG%",
        "3P Attempt Rate (3PAr)": "3PAr",
        "FT Attempt Rate (FTr)": "FTr",
        "USG% (Usage Rate)": "USG%",
        "Game Score (Hollinger)": "GmSc",
        "AST/TOV Ratio": "AST/TOV",
        "Stocks (STL + BLK)": "Stocks",
        "± за матч": "± за матч",
    }
    aliases.update(
        {
            k: k
            for k in [
                "TS%",
                "eFG%",
                "3PAr",
                "FTr",
                "USG%",
                "GmSc",
                "AST/TOV",
                "Stocks",
                "On-Court Net Rating",
                "Off-Court Net Rating",
                "On/Off Differential",
                *ADVANCED,
            ]
        }
    )
    lines = []
    for line in text.split("\n"):
        label = line.split(":", 1)[0].lstrip("•├└│─ ").strip()
        code = aliases.get(label)
        if code and "</b>" in line and "(лига:" not in line:
            line = line.replace("</b>", "</b>" + suffix(context, code), 1)
        lines.append(line)
    return "\n".join(lines)
