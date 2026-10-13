"""Original-workbook mapping and calculations for explicit historical corrections.

No Frappe connection or writes occur in this module. The reviewed column manifest
belongs to this migration, never to the application's global question fixtures.
"""
import hashlib
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from jcnp_management.services.assessment_results import riasec_results

DOMAINS = ('Realistic', 'Investigative', 'Artistic', 'Social', 'Enterprising', 'Conventional')
RESULT_FIELDS = tuple(f'{d.lower()}_{suffix}' for d in DOMAINS for suffix in ('average', 'percentage')) + (
    'holland_code', 'top_riasec_domain', 'second_riasec_domain', 'third_riasec_domain', 'profile_band',
)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def timestamp(value):
    if not isinstance(value, datetime):
        value = datetime.fromisoformat(str(value))
    if value.tzinfo is not None:
        raise ValueError('Expected a verified site-local timestamp without timezone conversion')
    return value.isoformat(sep=' ', timespec='microseconds' if value.microsecond else 'seconds')


def score(value):
    if isinstance(value, bool) or value is None:
        raise ValueError('Scores must be integers 1–4')
    try:
        parsed = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError('Scores must be integers 1–4') from exc
    if not parsed.is_finite() or parsed not in (1, 2, 3, 4):
        raise ValueError('Scores must be integers 1–4')
    return str(int(parsed))


def read_workbook(path):
    from openpyxl import load_workbook

    manifest = json.loads(Path(__file__).with_name('riasec_historical_columns.json').read_text())
    book = load_workbook(path, read_only=True, data_only=False)
    try:
        sheet = book[manifest['sheet']]
        rows = list(sheet.iter_rows())
        headers = [c.value for c in rows[0]]
        if headers != manifest['headers']:
            raise ValueError('Workbook columns differ from the reviewed original mapping; stop for review')
        attempts = []
        for cells in rows[1:]:
            values = [c.value for c in cells]
            if not any(v is not None for v in values):
                continue
            if len(values) != 45 or any(c.data_type in ('f', 'e') for c in cells):
                raise ValueError(f'Invalid/formula/error row: {cells[0].row}')
            if not isinstance(values[2], str) or not values[2].strip():
                raise ValueError(f'Missing student identity: row {cells[0].row}')
            items = [{'question': headers[i], 'domain': DOMAINS[(i - 3) // 7], 'score': score(values[i])}
                     for i in range(3, 45)]
            attempts.append({'excel_row': cells[0].row, 'student': values[2],
                             'completed_on': timestamp(values[0]), 'items': items})
        if not attempts:
            raise ValueError('Workbook contains no attempts')
        counts = Counter(a['student'] for a in attempts)
        return attempts, {s: n for s, n in counts.items() if n > 1}
    finally:
        book.close()


def select_attempt(attempts, student, completed_on, excel_row=None, local_dummy_test=False):
    if local_dummy_test:
        if excel_row is None:
            raise ValueError('Local dummy testing requires an explicit --excel-row')
        matches = [a for a in attempts if a['student'] == student and a['excel_row'] == excel_row]
    else:
        matches = [a for a in attempts if a['student'] == student and a['completed_on'] == timestamp(completed_on)]
    if len(matches) != 1:
        raise ValueError(f'Expected one verified attempt; found {len(matches)}. No changes allowed.')
    attempt = matches[0]
    if excel_row is not None and attempt['excel_row'] != excel_row:
        raise ValueError('Excel row does not match the assessment identity and timestamp')
    if sum(a['student'] == student and a['completed_on'] == attempt['completed_on'] for a in attempts) != 1:
        raise ValueError('Duplicate student/timestamp pair; stop for identity review')
    return attempt


def calculate_results(items):
    """Effective api.submit_riasec_assessment rules, without completion/submission.

    Averages and percentages round independently to two decimals. Rank rounded
    averages, breaking ties in RIASEC order; profile band uses the top average.
    Equivalence with the effective API calculation block is tested directly.
    """
    if len(items) != 42 or Counter(i['domain'] for i in items) != Counter({d: 7 for d in DOMAINS}):
        raise ValueError('Expected exactly 42 items and seven per domain')
    # Reuse the live controller calculation so migration and ordinary saves agree.
    return riasec_results(items)
