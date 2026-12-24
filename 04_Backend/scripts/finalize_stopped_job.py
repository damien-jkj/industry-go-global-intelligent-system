"""Finalize one orphaned stopping job after its old worker was terminated."""
import argparse,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqlalchemy import select,update
from app.database import engine,academic_jobs,watches,refresh_jobs

def finalize(job_id):
    with engine().begin() as c:
        row=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id).with_for_update()).mappings().first()
        if not row:raise ValueError('TASK_NOT_FOUND')
        if row['status']!='stopping':return row['status']
        body=json.loads(row['body']);body['progress']='Task stopped; old worker terminated'
        body.setdefault('notes',[]).append('Old worker terminated; saved results retained')
        c.execute(update(academic_jobs).where(academic_jobs.c.id==job_id).values(status='stopped',body=json.dumps(body,ensure_ascii=False),finished=time.time()))
        source_id='academic:'+row['provider']
        other=c.execute(select(academic_jobs.c.id).where(academic_jobs.c.provider==row['provider'],academic_jobs.c.status.in_(['running','stopping']))).first()
        if not other:c.execute(update(watches).where(watches.c.source_id==source_id).values(lease_until=0))
        c.execute(update(refresh_jobs).where(refresh_jobs.c.id==job_id).values(status='stopped',finished=time.time()))
    return 'stopped'

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job_id');parser.add_argument('--worker-terminated',action='store_true',required=True)
    args=parser.parse_args();print(finalize(args.job_id))
