"""Historical team profiles derived from dated local identities, never current-name guesses."""
from html import escape

from pydantic import BaseModel, ConfigDict

from bot.database.primary_history import rows


class TeamEra(BaseModel):
    model_config = ConfigDict(frozen=True)
    team_id: int
    name: str
    abbreviation: str
    first_season: str
    last_season: str
    city: str | None = None
    current_name: str | None = None
    sources: tuple[str, ...] = ()


def team_eras(team_id: int | None = None) -> list[TeamEra]:
    identities = rows("SELECT i.*,m.city FROM archive_team_season_identity i LEFT JOIN "
        "archive_team_season_metadata m ON m.season=i.season AND m.team_id=i.team_id "
        "AND m.team_name=i.team_name " + ("WHERE i.team_id=? " if team_id is not None else "") +
        "ORDER BY i.team_id,i.season", (team_id,) if team_id is not None else ())
    current = {r["id"]: r["full_name"] for r in rows("SELECT id,full_name FROM teams WHERE id BETWEEN 1610612737 AND 1610612766")}
    grouped: list[list[dict]] = []
    for row in identities:
        if grouped:
            previous = grouped[-1][-1]
            same = (row["team_id"], row["team_name"], row["team_tricode"]) == (
                previous["team_id"], previous["team_name"], previous["team_tricode"])
            consecutive = int(row["season"][:4]) == int(previous["season"][:4]) + 1
            if same and consecutive:
                grouped[-1].append(row)
                continue
        grouped.append([row])
    return [TeamEra(team_id=group[0]["team_id"], name=group[0]["team_name"],
        abbreviation=group[0]["team_tricode"], first_season=group[0]["season"],
        last_season=group[-1]["season"],
        city=next(iter(cities)) if len(cities := {r["city"] for r in group if r.get("city")}) == 1 else None,
        current_name=current.get(group[0]["team_id"]),
        sources=tuple(sorted({r["source_file"] for r in group if r.get("source_file")}))) for group in grouped]


def historical_eras() -> list[TeamEra]:
    eras = team_eras()
    latest = {era.team_id: max(e.last_season for e in eras if e.team_id == era.team_id) for era in eras}
    return sorted((era for era in eras if era.current_name != era.name or era.last_season != latest[era.team_id]),
        key=lambda era: (era.name.casefold(), era.first_season))


def format_team_history(team_id: int, first_season: str | None = None) -> str:
    from bot.analytics.rules.championships_history import get_team_championships
    eras = team_eras(team_id)
    if first_season:
        eras = [era for era in eras if era.first_season == first_season]
    if not eras:
        return "📜 Подтверждённая история этой команды пока не загружена."
    selected = eras[-1]
    title = selected.name if first_season else selected.current_name or selected.name
    lines = [f"📜 <b>{escape(title)}</b>", "", "<b>Периоды в архиве NBA/BAA:</b>"]
    for era in eras:
        span = era.first_season if era.first_season == era.last_season else f"{era.first_season} — {era.last_season}"
        lines.append(f"• {escape(era.name)} · {span}" + (f" · {escape(era.city)}" if era.city else ""))
    wins = get_team_championships(team_id)
    if first_season:
        wins = [year for year in wins if int(selected.first_season[:4]) + 1 <= int(year) <= int(selected.last_season[:4]) + 1]
    lines += ["", "🏆 Подтверждённые титулы: " + (", ".join(wins) if wins else "нет записей в архиве")]
    if first_season and selected.current_name and selected.current_name != selected.name:
        lines += [f"Связанный текущий профиль: {escape(selected.current_name)}."]
    elif not selected.current_name:
        lines += ["Текущего профиля команды в лиге нет."]
    lines += ["", "Источник: локальный архив датированных названий и результатов.",
        "Периоды отражают архивное покрытие; первый сезон записи не является датой основания клуба."]
    return "\n".join(lines)
