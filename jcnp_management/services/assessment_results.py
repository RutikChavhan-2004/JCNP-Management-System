"""Assessment calculations independent of item order and Frappe persistence."""
from collections import defaultdict
from decimal import Decimal, InvalidOperation

RIASEC_DOMAINS = ('Realistic', 'Investigative', 'Artistic', 'Social', 'Enterprising', 'Conventional')


def riasec_results(items):
    """Match submission rounding, RIASEC tie order and profile-band thresholds."""
    scores = defaultdict(list)
    for item in items:
        domain = item.get('domain')
        try:
            value = Decimal(str(item.get('score')))
        except InvalidOperation as exc:
            raise ValueError('Completed RIASEC items require scores 1–4') from exc
        if domain not in RIASEC_DOMAINS or not value.is_finite() or value not in (1, 2, 3, 4):
            raise ValueError('Completed RIASEC items require a valid domain and integer scores 1–4')
        scores[domain].append(int(value))
    result = {}
    for domain in RIASEC_DOMAINS:
        values = scores[domain]
        average = sum(values) / len(values) if values else 0
        result[f'{domain.lower()}_average'] = round(average, 2)
        result[f'{domain.lower()}_percentage'] = round(average / 4 * 100, 2)
    ranked = sorted(RIASEC_DOMAINS, key=lambda d: (-result[f'{d.lower()}_average'], RIASEC_DOMAINS.index(d)))
    result.update(zip(('top_riasec_domain', 'second_riasec_domain', 'third_riasec_domain'), ranked[:3]))
    result['holland_code'] = ''.join(d[0] for d in ranked[:3])
    top = result[f'{ranked[0].lower()}_average']
    result['profile_band'] = 'High' if top >= 3 else 'Moderate' if top >= 2 else 'Emerging'
    return result
