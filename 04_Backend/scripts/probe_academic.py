"""One anonymous metadata query per provider, no models or persistent writes."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    os.environ.update(LLM_ENABLED='0', TRUST_V5='0', APP_DEMO_ACCOUNTS='0')
    for name in ('ACADEMIC_CONTACT_EMAIL','OPENALEX_API_KEY','SEMANTIC_SCHOLAR_API_KEY'):
        os.environ.pop(name, None)
    from app import academic_service as service
    from app.database import engine
    from app.import_seed import import_seed

    parser = argparse.ArgumentParser()
    parser.add_argument('--provider', action='append', choices=[p['id'] for p in service.PROVIDERS])
    selected = parser.parse_args().provider
    params = dict(service.DEFAULT, countries=['泰国'], research_directions=['消费需求与偏好'],
                  sort='newest', from_year=2025, until_year=2026, require_abstract=False,
                  use_ai=False, auto_review=False, limit=50)
    print(service.search_queries(params), flush=True)
    for platform in service.PROVIDERS:
        provider = platform['id']
        if selected and provider not in selected:
            continue
        with TemporaryDirectory() as tmp:
            os.environ['APP_TEST_SQLITE_URL'] = 'sqlite:///' + str(Path(tmp)/'probe.db')
            try:
                import_seed()
                result = service.run_job(service.create_job(provider, 'probe', params))
                print(provider, result['status'], json.dumps(result['counts']),
                      result['notes'], flush=True)
            finally:
                engine().dispose()


if __name__ == '__main__':
    main()
