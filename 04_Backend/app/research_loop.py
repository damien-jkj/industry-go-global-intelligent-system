"""Bounded, deterministic research policy for decision-lab jobs."""
from .market_agent import FIELDS
from .discovery_service import has_term

# The second search broadens vocabulary but retains geography and the EV filter.
TERMS = [
    ('vehicle sales', ['sales', 'cars sold', 'vehicles sold']),
    ('EV penetration', ['market share', 'sales share', 'penetration', 'share of sales']),
    ('EV charging infrastructure', ['charging station', 'charging stations', 'charging infrastructure',
                                    'charging point', 'charging points', 'chargers', 'charging ports']),
    ('battery electric new registrations', ['registration', 'registrations', 'registered']),
    ('EV fleet size', ['stock','fleet','cars in use','vehicles in use']),
    ('electric share of car fleet', ['fleet share','share of cars','fleet penetration','share of vehicles']),
    ('electric vehicle imports',['imports','import value','trade flows','870380']),
]


class ResearchLoop:
    def __init__(self, params, body):
        self.targets = params['agent_targets']
        self.steps = body['steps'] = []
        self.queue = [(p, False) for p in self.targets]
        self.quota = params['limit'] // len(self.targets)

    def begin(self, index, query):
        target, retry = self.queue[index]
        self.step = dict(**target, query=query, retry=retry, added=0, titles=[], decision='正在检索')
        self.steps.append(self.step)

    def relevant(self, text):
        return any(has_term(text, term) for term in TERMS[self.step['field']][1])

    def added(self, title):
        self.step['added'] += 1
        self.step['titles'].append(title[:160])

    def finish(self, queries, example, received):
        s = self.step
        s['received'] = received
        if s['added']:
            s['decision'] = '已找到候选，转人工核对年份与口径'
        elif s['retry']:
            s['decision'] = '两轮均无新增，建议查阅当地官方统计'
        else:
            s['decision'] = '无新增候选，排队改用同义词检索'
            country, industry, direction, _ = example
            from .discovery_service import COUNTRIES
            term = TERMS[s['field']][0]
            queries.append((country, industry, direction, f'{COUNTRIES[country][0]} electric vehicle {term}'))
            self.queue.append((self.queue[len(self.steps)-1][0], True))
        s['metric'] = FIELDS[s['field']][0]
