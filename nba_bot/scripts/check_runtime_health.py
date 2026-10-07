"""Exit nonzero on stale heartbeat, failed workers or insufficient free storage."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path


def check(path, max_age=180):
    try:
        state=json.loads(Path(path).read_text(encoding='utf-8'))
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(state['heartbeat'])).total_seconds()
        ready=0 <= age <= max_age and state['writer_running'] and state['worker_running'] and state['free_bytes']>=5*1024**3
        return ready,dict(state,heartbeat_age_seconds=round(age))
    except (OSError,ValueError,KeyError):
        return False,{'status':'missing_or_invalid_heartbeat'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--file',type=Path,default=Path(__file__).resolve().parents[1]/'data/runtime-health.json')
    a=p.parse_args()
    healthy,state=check(a.file)
    print(json.dumps(state))
    raise SystemExit(0 if healthy else 1)
