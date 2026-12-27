"""Preview by default. --apply adds missing annual rows through the statistics writer."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.markets import ISO
from app.snapshot_evidence import FILES, MARKETS, measurements
from app.statistics_agent import save


def sync(apply=False):
    batches = {field: measurements(field) for field in FILES}
    countries = [ISO[code] for code in MARKETS]
    if not apply:
        return batches
    return {field: save(field, values, countries, 'report_snapshot_sync')
            for field, values in batches.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    result = sync(args.apply)
    print(result)
    if args.apply and any(batch['conflicts'] for batch in result.values()):
        sys.exit(1)
