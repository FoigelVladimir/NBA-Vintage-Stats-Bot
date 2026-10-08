"""One historic stage vocabulary shared by filtering, headings and navigation."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PlayoffStage:
    key: str
    title: str
    group: str
    order: int


def stage_title(key: str, season: str) -> str:
    early = int(season[:4]) < 1970 if season[:4].isdigit() else False
    return {"finals": "Финал NBA", "conf_finals": "Финалы дивизионов" if early else "Финалы конференций",
        "semis": "Полуфиналы дивизионов" if early else "Полуфиналы конференций",
        "round1": "Первый раунд", "group": "Круговой этап", "tiebreaker": "Тайбрейки", "all": "Все раунды"}.get(key, "Другой этап")


def describe_stage(raw: str, season: str) -> PlayoffStage:
    text = raw.strip().lower()
    early = int(season[:4]) < 1970 if season[:4].isdigit() else False
    side = ("Восточный" if text.startswith(("e-", "e ", "east")) or text in ("ecf", "edf")
        else "Западный" if text.startswith(("w-", "w ", "west")) or text in ("wcf", "wdf") else "")
    group = side + " дивизион" if side and early else (
        ("Восточная" if side == "Восточный" else "Западная") + " конференция" if side else "")
    if any(k in text for k in ("tiebreak", "tie-break", "тайбрейк")):
        key, order = "tiebreaker", 0
    elif 'quarterfinal' in text:
        key, order = "round1", 1
    elif any(k in text for k in ("sem", "1/2", "cs", "2nd", "полуфинал", "раунды дивизион")):
        key, order = "semis", 2
    elif any(k in text for k in ("r1", "round 1", "round1", "first round", "1-й раунд", "1st")):
        key, order = "round1", 1
    elif text in ("ecf", "wcf", "edf", "wdf", "cf", "df") or any(k in text for k in (
            "conf f", "conf. finals", "conference final", "division final", "финал конф", "финалы конф", "финалы дивизион", "дифинал")):
        key, order = "conf_finals", 3
    elif "final" in text or "финал" in text:
        key, order = "finals", 4
        group = ""
    else:
        return PlayoffStage("other", raw or "Другой этап", group, 5)
    return PlayoffStage(key, stage_title(key, season), group, order)
