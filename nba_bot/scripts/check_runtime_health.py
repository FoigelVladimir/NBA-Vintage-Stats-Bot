"""Exit nonzero on stale heartbeat, failed workers or insufficient free storage."""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot.services.process_identity import process_identity


def check(path, max_age=180, *, require_refresh=False, expected_pid=None):
    try:
        state=json.loads(Path(path).read_text(encoding='utf-8'))
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(state['heartbeat'])).total_seconds()
        identity = process_identity(state.get('pid'))
        process_ready = (identity is not None and identity == state.get('process_identity')
                         and (expected_pid is None or state.get('pid') == expected_pid))
        ready=process_ready and state.get('polling', {}).get('ready') is True and 0 <= age <= max_age and state['writer_running'] and state['worker_running'] and state['free_bytes']>=5*1024**3
        state['process_ready'] = process_ready
        state['runtime_ready'] = bool(ready)
        if require_refresh:
            ready = ready and state.get('refresh_health') == 'ready'
        return ready,dict(state,heartbeat_age_seconds=round(age))
    except (OSError,ValueError,KeyError,TypeError):
        return False,{'status':'missing_or_invalid_heartbeat'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--file',type=Path,default=Path(__file__).resolve().parents[1]/'data/runtime-health.json')
    p.add_argument('--require-refresh', action='store_true', help='Also require healthy data refreshes, not just a running process')
    p.add_argument('--expected-pid', type=int, help='Expected service MainPID')
    a=p.parse_args()
    healthy,state=check(a.file,require_refresh=a.require_refresh,expected_pid=a.expected_pid)
    print(json.dumps(state))
    raise SystemExit(0 if healthy else 1)
