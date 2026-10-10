"""Prevent false joins, status inferences and loss of accepted review evidence."""
import importlib.util
import json
from pathlib import Path
import sqlite3


ROOT = Path(__file__).resolve().parents[2]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review = script('review_player_statuses')


def career(name='Dan Anderson', birth='1951-01-01', college='USC'):
    return {'bref_player_id': 'anderd01', 'full_name': name,
            'birth_date': birth, 'college': college}


def test_name_is_only_a_candidate_and_birth_conflict_rejects_two_other_traits():
    profile = {'birthdate': '1951-01-01 00:00:00', 'school': 'USC', 'draft_year': '1974'}
    draft = {'season_end_year': 1974, 'college_or_affiliation': 'USC'}
    matches, rejected = review.qualified_matches('Daniel Anderson', profile, [],
        [career(birth='1943-02-15'), career()], {'anderd01': [draft]})
    assert len(matches) == 1
    assert rejected[0]['conflicts'] == ['birth_date']
    assert len(rejected[0]['traits']) == 2
    assert review.qualified_matches('Daniel Anderson', None, [], [career()], {})[0] == []


def test_diacritics_nickname_and_transferred_college_need_independent_features():
    c = career('Tiny Archibald', college='Arizona Western College, Texas-El Paso')
    matches, _ = review.qualified_matches('Nate Archibald', None,
        [{'season': '1970', 'organization': 'Texas-El Paso'}], [c],
        {'anderd01': [{'season_end_year': 1970, 'college_or_affiliation': 'Texas-El Paso'}]})
    assert matches[0][1]['traits'] == ['college', 'draft_year']
    assert review.compatible_names('Ömer Aşık', 'Omer Asik')
    # A guessed university abbreviation must not create another matching feature.
    assert review.school('Southern California') != review.school('USC')


def test_two_qualified_names_are_not_collapsed_into_one_person():
    profile = {'birthdate': '1951-01-01', 'school': 'USC', 'draft_year': '1974'}
    matches, _ = review.qualified_matches('Dan Anderson', profile, [],
        [career(), dict(career(), bref_player_id='anderd02')], {})
    assert len(matches) == 2


def test_twins_are_disambiguated_by_explicit_pick_without_double_counting_draft():
    profile={'birthdate':'1989-09-02','school':'Kansas','draft_year':'2011','draft_number':'14'}
    careers=[dict(career('Marcus Morris','1989-09-02','Kansas'),bref_player_id='marcus'),
             dict(career('Markieff Morris','1989-09-02','Kansas'),bref_player_id='markieff')]
    matches,rejected=review.qualified_matches('Marcus Morris Sr.',profile,[],careers,
        {'marcus':[{'season_end_year':2011,'overall_pick':14}],
         'markieff':[{'season_end_year':2011,'overall_pick':13}]})
    assert len(matches)==1 and matches[0][0]['bref_player_id']=='marcus'
    assert rejected[0]['conflicts']==['draft_pick']
    assert matches[0][1]['traits']==['birth_date','college','draft_year']


def test_inactive_and_empty_games_do_not_mean_retired_or_never_played():
    profile = {'rosterstatus': 'Inactive', 'nba_flag': 'N', 'games_played_flag': 'N', 'to_year': 2010}
    assert review.decide(profile, None, None, False)[0] == 'unknown'


def test_recent_appearances_override_stale_inactive_profile():
    profile = {'rosterstatus': 'Inactive', 'nba_flag': 'Y', 'games_played_flag': 'Y', 'to_year': 2010}
    assert review.decide(profile, None, {'last_year': 2026}, False)[0] == 'unknown'
    assert review.decide(profile, None, None, False, nba_games={'last_year': 2026})[0] == 'unknown'
    assert review.decide(None, None, None, False, nba_games={'last_year': 2010}, nba_identity={'is_active': 0})[0] == 'historical'
    profile.update(nba_flag='Y', games_played_flag='Y')
    assert review.decide(profile, None, None, False)[0] == 'historical'
    assert review.decide(profile, None, None, True)[0] == 'active'
    profile['rosterstatus'] = 'Active'
    assert review.decide(profile, None, None, False)[0] == 'unknown'


def test_last_game_is_not_career_closure_or_free_agent_evidence():
    active={'rosterstatus':'Active','nba_flag':'Y','games_played_flag':'Y','to_year':2023}
    inactive=dict(active,rosterstatus='Inactive',to_year=2020)
    match=({'full_name':'Test Player'}, {'traits':['birth_date','college']})
    for profile,identity,last in [(active,None,2025),(inactive,None,2025),
                                  (None,{'is_active':1},2023),(None,{'is_active':0},2024)]:
        assert review.decide(profile,match,{'last_year':last},False,nba_identity=identity)[0]=='unknown'
    assert review.decide(inactive,match,{'last_year':2020},False)[0]=='historical'


def test_snapshot_reimport_is_immutable_and_preserves_rejected_proof(tmp_path):
    db = sqlite3.connect(tmp_path / 'proof.sqlite')
    db.execute('''CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,data_key,kind,payload,source,
        source_version,source_family,content_sha256,fetched_at,fresh_until,coverage_status,
        verification_status,known_fields,accepted,rejection_reason)''')
    item = {'player_id': -1, 'status': 'unknown', 'source_url': '', 'reason': 'No explicit NBA GP=0'}
    first = review.snapshot(db, item, '2026-10-10T01:00:00')
    second = review.snapshot(db, item, '2026-10-10T02:00:00')
    assert first == second
    row = db.execute('SELECT accepted,fetched_at,payload FROM data_snapshots').fetchone()
    assert row[:2] == (0, '2026-10-10T01:00:00')
    assert json.loads(row[2]) == item
    db.close()


def test_verified_historical_status_survives_catalogue_recalculation(tmp_path):
    path = tmp_path / 'catalogue.sqlite'
    db = sqlite3.connect(path)
    db.executescript('''
      CREATE TABLE players(id INTEGER PRIMARY KEY,full_name,first_name,last_name,is_active,team_id,position);
      CREATE TABLE player_status_evidence(player_id PRIMARY KEY,status,effective_at,source_url,source_sha256,fetched_at);
      CREATE TABLE candidate_player_season_stats(bref_player_id,season_end_year,league,games,source_sha256);
      INSERT INTO candidate_player_season_stats VALUES('other01',2026,'NBA',1,'source');
      CREATE TABLE archive_player_id_crosswalk(nba_person_id,bref_player_id,mapping_status);
      CREATE TABLE archive_player_identity(internal_id,bref_player_id);
      CREATE TABLE source_issues(blocks_publication,source,data_key);
      CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,data_key,kind,payload,source,
        source_version,source_family,content_sha256,fetched_at,fresh_until,coverage_status,
        verification_status,known_fields,accepted,rejection_reason);
      INSERT INTO players VALUES(123,'Test Veteran','Test','Veteran',0,NULL,NULL);
    ''')
    item = {'player_id':123, 'status':'historical', 'source_url':'https://stats.nba.com/stats/commonplayerinfo',
            'reason':'Shared source ID and confirmed historical NBA participation'}
    _, digest = review.snapshot(db,item,'2026-10-10T01:00:00')
    db.execute('INSERT INTO player_status_evidence VALUES(?,?,?,?,?,?)',
        (123,'historical','1995-06-30',item['source_url'],digest,'2026-10-10T01:00:00'))
    db.commit();db.close()
    classifier=script('classify_player_catalog')
    classifier.classify(path,tmp_path/'first.json')
    classifier.classify(path,tmp_path/'second.json')
    db=sqlite3.connect(path)
    assert db.execute('SELECT status,source_sha256,fetched_at FROM player_status_evidence').fetchone() == (
        'historical',digest,'2026-10-10T01:00:00')
    assert db.execute('SELECT is_active FROM players').fetchone()[0] == 0
    db.close()


def test_only_an_explicit_later_comeback_can_reopen_retirement():
    events=script('import_player_status_evidence')
    prior={'status':'retired','effective_at':'2026-02-13'}
    old={'status':'active','effective_at':'2026-10-09'}
    assert not events.permits(prior,old)
    assert events.permits(prior,dict(old,event_type='comeback'))
    assert not events.permits(prior,dict(old,event_type='comeback',effective_at='2026-01-01'))
    assert not events.permits({'status':'free_agent','effective_at':'2026-10-09'},dict(old,status='unknown'))
    assert events.permits({'status':'unknown','effective_at':'2026-10-10'},dict(old,status='free_agent',effective_at='2026-07-01'))
    assert not events.permits({'status':'active','effective_at':'2026-10-09'},
        {'status':'retired','effective_at':'2026-02-13'},prior_comeback=True)


def test_event_replay_preserves_comeback_and_snapshot_history(tmp_path):
    module=script('import_player_status_evidence')
    database=tmp_path/'events.sqlite';source=tmp_path/'event.json'
    db=sqlite3.connect(database)
    db.execute('CREATE TABLE players(id INTEGER PRIMARY KEY,full_name,is_active)')
    db.execute("INSERT INTO players VALUES(123,'Test Veteran',0)")
    db.commit();db.close()
    event={'player_id':123,'player_name':'Test Veteran','status':'retired',
           'effective_at':'2026-02-13','source_url':'https://www.nba.com/news/test'}
    def send(value):
        source.write_text(json.dumps({'events':[value]}),encoding='utf-8')
        module.apply(database,source)
    send(event)
    send(dict(event,status='active',effective_at='2026-10-09'))
    send(dict(event,status='active',effective_at='2026-10-09',event_type='comeback'))
    send(event)
    send(dict(event,status='active',effective_at='2026-10-09',event_type='comeback'))
    db=sqlite3.connect(database)
    assert db.execute('SELECT status,effective_at FROM player_status_evidence').fetchone()==('active','2026-10-09')
    assert db.execute('SELECT is_active FROM players').fetchone()==(1,)
    assert db.execute('SELECT count(*),sum(accepted) FROM data_snapshots').fetchone()==(3,2)
    db.close()
