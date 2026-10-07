"""Draft selections from the archive embedded in the primary database."""
from bot.database.archive_read_repository import get_archive_draft
DRAFT_HISTORICAL_REGISTRY = {}

def get_historical_draft(season):
    clean = str(season).strip()
    try:
        year = int(clean.split('-')[0])
    except ValueError:
        return None
    return get_archive_draft(year, season=clean)
