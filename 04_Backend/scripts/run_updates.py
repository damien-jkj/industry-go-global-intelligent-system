"""Run one scheduler process with the SAME MySQL/model environment as the API."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
import sys
import time
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.refresh_service import due_sources, check_source
from app.discovery_service import scan
from app.academic_service import create_job, run_job


def run_cycle():
    # A broken poll must not terminate the only long-lived scheduler.
    try:
        due = due_sources()
    except SQLAlchemyError as exc:
        print('Scheduler poll failed:', type(exc).__name__, flush=True)
        return None
    statuses = {}
    for source_id in due:
        try:
            if source_id.startswith('academic:'):
                job = create_job(source_id.split(':', 1)[1], 'scheduler', scheduled=True)
                result = run_job(job) if job else {'status': 'busy'}
            else:
                check = scan if source_id.startswith('discovery:') else check_source
                result = check(source_id, 'scheduler', False, scheduled=True)
            statuses[source_id] = result['status']
            print(source_id, result['status'], flush=True)
        except Exception as exc:
            statuses[source_id] = 'failed'
            print(source_id, 'Check failed:', type(exc).__name__, flush=True)
        time.sleep(2)
    return statuses


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--poll-seconds', type=int, default=60)
    args = parser.parse_args()
    if args.poll_seconds < 30:
        parser.error('poll-seconds must be at least 30')
    task = None
    worker = None
    if os.getenv('TARIFF_SYNC') == '1':
        from app.tariff_monitor import scheduled
        worker = ThreadPoolExecutor(max_workers=1)
    try:
        while True:
            if worker and (task is None or task.done()):
                if task and task.exception():
                    print('Tariff poll failed:', type(task.exception()).__name__, flush=True)
                task = worker.submit(scheduled)
                if args.once:
                    task.result()
            result = run_cycle()
            if args.once:
                return int(result is None or 'failed' in result.values())
            time.sleep(args.poll_seconds)
    except KeyboardInterrupt:
        print('Scheduler stopped')
        return 0
    finally:
        if worker:
            worker.shutdown(wait=True)


if __name__ == '__main__':
    sys.exit(main())
