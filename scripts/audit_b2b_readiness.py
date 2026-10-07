"""Read-only DB and route inventory; output is a machine manifest, not a readiness verdict."""
import argparse
import ast
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def inventory(database, root):
    db = sqlite3.connect(database.resolve().as_uri()+'?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    routes = []
    buttons = []
    for folder in ('handlers', 'keyboards'):
        for path in sorted((root/'nba_bot/bot'/folder).glob('*.py')):
            tree = ast.parse(path.read_text(encoding='utf-8-sig'))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    calls = sorted({n.func.attr for n in ast.walk(node) if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute) and n.func.attr.startswith('get_')})
                    if folder == 'handlers':
                        routes.append({'file':str(path.relative_to(root)), 'function':node.name,
                            'decorators':[ast.unparse(d) for d in node.decorator_list], 'reads':calls})
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'InlineKeyboardButton':
                    buttons.append({'file':str(path.relative_to(root)), 'line':node.lineno,
                        'arguments':{k.arg:ast.unparse(k.value) for k in node.keywords}})
    sections = []
    targets = {'players':'', 'candidate_player_season_stats':'season_end_year',
        'candidate_draft_pick':'season_end_year', 'historical_standings':'season',
        'historical_playoffs_series':'season', 'historical_honors_rosters':'season',
        'historical_season_awards':'season', 'archive_event_awards':'season',
        'historical_champion_rosters':'season', 'archive_all_star_selections':'season',
        'archive_all_star_results':'season', 'team_ratings':'season', 'season_archives':'season_id',
        'archive_official_finals':'season', 'archive_champion_evidence':'season'}
    for table, period in targets.items():
        if table not in tables:
            sections.append({'table':table,'status':'missing_table'})
            continue
        columns = [r[1] for r in db.execute(f'PRAGMA table_info("{table}")')]
        count = db.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
        gaps = {col:db.execute(f'SELECT count(*) FROM "{table}" WHERE "{col}" IS NULL OR CAST("{col}" AS TEXT)=\'\'').fetchone()[0]
            for col in columns if col not in ('raw_values_json','career_payload','advanced_payload')}
        periods = [dict(r) for r in db.execute(f'SELECT "{period}" AS season,count(*) AS rows FROM "{table}" GROUP BY "{period}" ORDER BY "{period}"')] if period else []
        sections.append({'table':table,'rows':count,'periods':periods,'missing_by_field':gaps,
            'status':'available_with_field_gaps' if count and any(gaps.values()) else 'available' if count else 'empty'})
    result = {'generated_at':datetime.now(timezone.utc).isoformat(), 'database':str(database),
        'routes':routes,'buttons':buttons,'sections':sections,
        'coverage':[dict(r) for r in db.execute('SELECT * FROM section_import_coverage ORDER BY season,section')] if 'section_import_coverage' in tables else [],
        'issues_by_reason':[dict(r) for r in db.execute('SELECT section,reason,count(*) AS rows FROM section_import_issues GROUP BY section,reason')] if 'section_import_issues' in tables else [],
        'release_ready':False,'external_gates':['manual Telegram acceptance','partner configuration','server deployment','72-hour pilot observation']}
    db.close()
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    result = inventory(args.database,Path(__file__).resolve().parents[1])
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'routes':len(result['routes']),'buttons':len(result['buttons']),'sections':len(result['sections'])}))
