"""Mix newly created MI attempts while retaining each child object's identity."""
from collections import defaultdict
from random import SystemRandom


def mixed_question_order(items, rng=None):
    rng = rng or SystemRandom()
    groups = defaultdict(list)
    for item in items:
        groups[item.get('domain')].append(item)
    for group in groups.values():
        rng.shuffle(group)
    ordered = []
    while any(groups.values()):
        domains = [domain for domain, group in groups.items() if group]
        rng.shuffle(domains)
        if len(domains) > 1 and ordered and domains[0] == ordered[-1].get('domain'):
            swap = rng.randrange(1, len(domains))
            domains[0], domains[swap] = domains[swap], domains[0]
        ordered.extend(groups[domain].pop() for domain in domains)
    return ordered
