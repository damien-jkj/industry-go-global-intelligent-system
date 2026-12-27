"""Import a downloaded document or refresh official feeds without a model."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.tariff_collect import FEEDS, LIMIT, parse
from app.tariff_monitor import claim, import_document, status, sync


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--feed',choices=sorted(FEEDS))
    parser.add_argument('--file',type=Path,help='Official PDF or IDB coverage CSV')
    parser.add_argument('--preview',action='store_true',help='Parse locally without a database')
    parser.add_argument('--refresh',action='store_true',help='Download one feed or all')
    a=parser.parse_args()
    if a.file:
        if not a.feed or a.refresh or a.file.stat().st_size>LIMIT:
            parser.error('Choose one feed and a file up to 64 MiB')
        if a.preview:
            print(json.dumps(parse(a.feed,a.file.read_bytes()),ensure_ascii=False))
        else:
            print(a.feed,import_document(a.feed,a.file))
        return
    if a.preview:
        parser.error('--preview requires --file')
    failed=False
    if a.refresh:
        for key in ([a.feed] if a.feed else FEEDS):
            start=claim(key)
            result=sync(key,start) if start else 'recent_or_running'
            print(key,result,flush=True)
            failed |= result!='ok'
    else:
        print(json.dumps(status(),ensure_ascii=False,indent=2))
    if failed:
        sys.exit(1)


if __name__=='__main__':
    main()
