"""Run one scheduler process with the SAME MySQL/model environment as the API."""
import argparse,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.refresh_service import due_sources,check_source
from app.discovery_service import scan
from app.academic_service import create_job,run_job
p=argparse.ArgumentParser();p.add_argument('--once',action='store_true');p.add_argument('--poll-seconds',type=int,default=60);args=p.parse_args()
if args.poll_seconds<30:p.error('poll-seconds must be at least 30')
try:
    while True:
        for source_id in due_sources():
            try:
                if source_id.startswith('academic:'):
                    job=create_job(source_id.split(':',1)[1],'scheduler',scheduled=True)
                    result=run_job(job) if job else {'status':'busy'}
                else:result=scan(source_id,'scheduler',False,scheduled=True) if source_id.startswith('discovery:') else check_source(source_id,'scheduler',False,scheduled=True)
                print(source_id,result['status'],flush=True)
            except Exception as exc:print('Check failed:',type(exc).__name__,flush=True)
            time.sleep(2)
        if args.once:break
        time.sleep(args.poll_seconds)
except KeyboardInterrupt:print('Scheduler stopped')
