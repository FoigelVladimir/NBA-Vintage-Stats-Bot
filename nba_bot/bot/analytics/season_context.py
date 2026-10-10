"""Offline season benchmarks: components, participation weights and source positions."""
from collections import defaultdict
from functools import lru_cache
import math
import re
import sqlite3

POSITIONS = {'PG','SG','SF','PF','C'}
ADVANCED = {'PER':'per','ORB%':'orb_percent','DRB%':'drb_percent','TRB%':'trb_percent',
            'AST%':'ast_percent','STL%':'stl_percent','BLK%':'blk_percent','TOV%':'tov_percent',
            'OWS':'ows','DWS':'dws','WS':'ws','WS/48':'ws_48','OBPM':'obpm','DBPM':'dbpm','BPM':'bpm','VORP':'vorp','USG%':'usg_percent'}


def numeric(value):
    try:
        result=float(value)
        return result if math.isfinite(result) else None
    except (TypeError,ValueError):
        return None


def _unique(rows):
    from bot.database.archive_read_repository import _aggregate
    grouped=defaultdict(list)
    for r in rows:
        grouped[r['bref_player_id']].append(r)
    return {key:_aggregate(values)[0] for key,values in grouped.items() if key}


@lru_cache(maxsize=160)
def _season(path, mtime, year):
    db=sqlite3.connect(path+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    try:
        rows=_unique(db.execute("SELECT * FROM candidate_player_season_stats WHERE season_end_year=? AND league IN ('NBA','BAA')",(year,)).fetchall())
        # Ambiguous/hybrid source roles stay unclassified unless PBP supplies an explicit majority.
        roles={key:r['position'] if r['position'] in POSITIONS else None for key,r in rows.items()}
        advanced=defaultdict(list);pbp=defaultdict(list)
        for table,target in [('bref_advanced',advanced),('bref_player_play_by_play',pbp)]:
            if db.execute('SELECT 1 FROM sqlite_master WHERE name=?',(table,)).fetchone():
                for r in db.execute(f"SELECT * FROM {table} WHERE season=? AND lg IN ('NBA','BAA')",(str(year),)):
                    target[r['player_id']].append(r)
        def selected(records):
            totals=[r for r in records if re.fullmatch(r'\d+TM|TOT',r['team'] or '')]
            result=totals or records
            return result[0] if len(result)==1 else None
        for key,records in pbp.items():
            r=selected(records)
            if r is not None and not roles.get(key):
                weights={p:numeric(r[p.lower()+'_percent']) for p in POSITIONS}
                valid={p:v for p,v in weights.items() if v is not None}
                if valid:
                    best=max(valid,key=valid.get)
                    if valid[best] > sum(valid.values())*.5 and sum(v==valid[best] for v in valid.values())==1:
                        roles[key]=best
        result={}
        for group in ['league',*sorted(POSITIONS)]:
            population={k:r for k,r in rows.items() if r['games'] and (group=='league' or roles.get(k)==group)}
            values={}
            def total(field):
                nums=[numeric(r[field]) for r in population.values()]
                return sum(nums) if nums and all(v is not None for v in nums) else None
            gp=total('games')
            for label,field in {'PTS':'points','REB':'rebounds','AST':'assists','STL':'steals','BLK':'blocks','TOV':'turnovers','MIN':'minutes','OREB':'offensive_rebounds','DREB':'defensive_rebounds','PF':'personal_fouls','FGM':'field_goals','FGA':'field_goal_attempts','3PM':'three_pointers','3PA':'three_point_attempts','FTM':'free_throws','FTA':'free_throw_attempts'}.items():
                n=total(field);values[label]=n/gp if n is not None and gp else None
            values['GP']=gp/len(population) if population and gp is not None else None
            fg,fga,threes,threepa,ft,fta,pts,ast,tov=[total(f) for f in ('field_goals','field_goal_attempts','three_pointers','three_point_attempts','free_throws','free_throw_attempts','points','assists','turnovers')]
            def ratio(n,d):return n/d if n is not None and d else None
            values.update({'FG%':ratio(fg,fga),'3PT%':ratio(threes,threepa),'FT%':ratio(ft,fta),
                'TS%':ratio(pts,2*(fga+.44*fta)) if fga is not None and fta is not None else None,
                'eFG%':ratio(fg+.5*threes,fga) if fg is not None and threes is not None else None,
                '3PAr':ratio(threepa,fga),'FTr':ratio(fta,fga),'AST/TOV':ratio(ast,tov)})
            stl,blk=total('steals'),total('blocks')
            values['Stocks']=(stl+blk)/gp if stl is not None and blk is not None and gp else None
            # Hollinger Game Score is linear in confirmed box-score components.
            coefficients={'points':1,'field_goals':.4,'field_goal_attempts':-.7,'free_throw_attempts':-.4,'free_throws':.4,'offensive_rebounds':.7,'defensive_rebounds':.3,'steals':1,'assists':.7,'blocks':.7,'personal_fouls':-.4,'turnovers':-1}
            components=[total(f) for f in coefficients]
            values['GmSc']=sum(v*w for v,w in zip(components,coefficients.values()))/gp if gp and all(v is not None for v in components) else None
            for label,column in ADVANCED.items():
                observations=[]
                for key in population:
                    r=selected(advanced[key]);v=numeric(r[column]) if r else None
                    weight=1 if label in {'OWS','DWS','WS','VORP'} else numeric(r['mp']) if r else None
                    if v is not None and weight is not None and weight>0:
                        observations.append((v,weight))
                values[label]=sum(v*w for v,w in observations)/sum(w for _,w in observations) if observations else None
            for label,column in [('On-Court Net Rating','on_court_plus_minus_per_100_poss'),('On/Off Differential','net_plus_minus_per_100_poss')]:
                obs=[]
                for key in population:
                    r=selected(pbp[key]);v=numeric(r[column]) if r else None;mp=numeric(r['mp']) if r else None
                    if v is not None and mp and mp>0:obs.append((v,mp))
                values[label]=sum(v*w for v,w in obs)/sum(w for _,w in obs) if obs else None
            # Derive off-court per player before averaging: missing fields must
            # not subtract two averages of different populations.
            off_observations=[]
            for key in population:
                r=selected(pbp[key])
                on=numeric(r['on_court_plus_minus_per_100_poss']) if r else None
                differential=numeric(r['net_plus_minus_per_100_poss']) if r else None
                mp=numeric(r['mp']) if r else None
                if on is not None and differential is not None and mp and mp>0:
                    off_observations.append((on-differential,mp))
            values['Off-Court Net Rating']=sum(v*w for v,w in off_observations)/sum(w for _,w in off_observations) if off_observations else None
            result[group]=values
        return roles,result
    finally:db.close()


def get_season_context(player_id,season):
    from bot.database.archive_read_repository import _connect,_bref_player_id,_database_path,_season_end_year
    path=_database_path();year=_season_end_year(season)
    if path is None or not path.exists() or not year:return {}
    db=_connect(path)
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='candidate_player_season_stats'").fetchone():return {}
        bref=_bref_player_id(db,player_id)
    finally:db.close()
    roles,groups=_season(path.resolve().as_uri(),path.stat().st_mtime_ns,year)
    pos=roles.get(bref)
    return {'season_position':pos,'benchmarks':{k:{'league':v,'position':groups.get(pos,{}).get(k)} for k,v in groups['league'].items()}}


def suffix(context,code):
    values=context.benchmarks.get(code,{})
    percent=code in {'FG%','3PT%','FT%','TS%','eFG%','3PAr','FTr'}
    def fmt(v):return '—' if v is None else format(v*(100 if percent else 1), '.3f' if code=='WS/48' else '.1f')+('%' if percent or code.endswith('%') else '')
    return f" (лига: {fmt(values.get('league'))}; {context.season_position or 'позиция'}: {fmt(values.get('position'))})"


def annotate(text,context):
    """Add context only to actual metric rows, never prose or career reports."""
    if context is None or not context.benchmarks:
        return text
    aliases={'Очки (PTS)':'PTS','Подборы (REB)':'REB','Передачи (AST)':'AST',
        'Перехваты (STL)':'STL','Блок-шоты (BLK)':'BLK','Потери (TOV)':'TOV',
        'Игровые минуты (MIN)':'MIN','С игры (FG%)':'FG%','3-очковые (3PT%)':'3PT%',
        'Штрафные (FT%)':'FT%','Матчей сыграно (GP)':'GP',
        'Подборы в нападении (OREB)':'OREB','Подборы в защите (DREB)':'DREB',
        'Фолы (PF)':'PF','Попадания с игры (FGM)':'FGM','Попытки с игры (FGA)':'FGA',
        'Трехочковые попадания (3PM)':'3PM','Трехочковые попытки (3PA)':'3PA',
        'Попадания штрафных (FTM)':'FTM','Попытки штрафных (FTA)':'FTA',
        'True Shooting (TS%)':'TS%','Effective FG (eFG%)':'eFG%',
        '3P Attempt Rate (3PAr)':'3PAr','FT Attempt Rate (FTr)':'FTr',
        'USG% (Usage Rate)':'USG%','Game Score (Hollinger)':'GmSc',
        'AST/TOV Ratio':'AST/TOV','Stocks (STL + BLK)':'Stocks',
        '± за матч':'± за матч'}
    aliases.update({k:k for k in ['TS%','eFG%','3PAr','FTr','USG%','GmSc','AST/TOV','Stocks',
        'On-Court Net Rating','Off-Court Net Rating','On/Off Differential',*ADVANCED]})
    lines=[]
    for line in text.split('\n'):
        label=line.split(':',1)[0].lstrip('•├└│─ ').strip()
        code=aliases.get(label)
        if code and '</b>' in line and '(лига:' not in line:
            line=line.replace('</b>','</b>'+suffix(context,code),1)
        lines.append(line)
    return '\n'.join(lines)
