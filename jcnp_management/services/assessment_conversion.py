"""Read-only conversion of question/answer files to Frappe Data Import CSVs.

No API, migration, notification service, or document insertion is used here.
"""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

MI_DOMAINS = {
    'Linguistic': 'linguistic', 'Logical Mathematical': 'logical_mathematical',
    'Spatial': 'spatial', 'Bodily Kinesthetic': 'bodily_kinesthetic', 'Musical': 'musical',
    'Interpersonal': 'interpersonal', 'Intrapersonal': 'intrapersonal', 'Naturalistic': 'naturalistic',
}
RIASEC_DOMAINS = {
    'Realistic': 'realistic', 'Investigative': 'investigative', 'Artistic': 'artistic',
    'Social': 'social', 'Enterprising': 'enterprising', 'Conventional': 'conventional',
}
DOMAINS = {'MI': MI_DOMAINS, 'RIASEC': RIASEC_DOMAINS}
TEXT_FIELDS = {'MI': 'mi_assessment_item', 'RIASEC': 'question'}
CODES = dict(zip(RIASEC_DOMAINS, 'RIASEC', strict=True))
REQUIRED_COLUMNS = {'student', 'assessment_type', 'question'}
OPTIONAL_COLUMNS = {'completed_on', 'started_on'}


def normalize_question(value):
    """Only case and whitespace are normalized; punctuation is significant."""
    return ' '.join(str(value or '').split()).casefold()


def csv_columns(kind):
    fields = ['name', 'student', 'naming_series', 'assessment_status', 'started_on', 'completed_on']
    if kind == 'MI':
        fields += ['total_score', 'percentage']
    for key in DOMAINS[kind].values():
        fields += [key + '_average', key + '_percentage']
    fields += (['top_mi_domain', 'profile_band'] if kind == 'MI' else [
        'top_riasec_domain', 'second_riasec_domain', 'third_riasec_domain', 'holland_code', 'profile_band'])
    return fields + ['assessment_items.' + TEXT_FIELDS[kind], 'assessment_items.domain', 'assessment_items.score']


def read_raw(path, sheet=None):
    path = Path(path)
    if path.suffix.lower() == '.csv':
        if sheet:
            raise ValueError('--sheet is only supported for XLSX')
        with path.open(encoding='utf-8-sig', newline='') as stream:
            data = list(csv.reader(stream))
    elif path.suffix.lower() == '.xlsx':
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=False)
        try:
            sheets = [s for s in book if any(any(c.value is not None for c in r) for r in s.iter_rows())]
            if sheet:
                if sheet not in book.sheetnames:
                    raise ValueError(f'Worksheet not found: {sheet}')
                selected = book[sheet]
            elif len(sheets) == 1:
                selected = sheets[0]
            else:
                raise ValueError('XLSX must have one nonempty worksheet, or specify --sheet')
            data = []
            for row in selected.iter_rows():
                if any(c.data_type in ('f', 'e') for c in row):
                    raise ValueError(f'Formula/error cells are not allowed: worksheet row {row[0].row}')
                data.append([c.value for c in row])
        finally:
            book.close()
    else:
        raise ValueError('Only UTF-8 CSV and .xlsx input files are supported')
    if not data:
        raise ValueError('Input is empty')
    headers = [str(v or '').strip() for v in data[0]]
    if len(set(headers)) != len(headers):
        raise ValueError('Duplicate input column headers')
    expected = REQUIRED_COLUMNS | OPTIONAL_COLUMNS | {'score', 'answer'}
    if REQUIRED_COLUMNS - set(headers) or set(headers) - expected:
        raise ValueError(f'Expected student, assessment_type, question, score (or answer), optional completed_on/started_on; received {headers}')
    if ('score' in headers) == ('answer' in headers):
        raise ValueError('Provide exactly one score or answer column; use numeric scores 1–4')
    rows = []
    for number, values in enumerate(data[1:], 2):
        if not any(v not in (None, '') for v in values):
            continue
        if len(values) > len(headers) and any(v not in (None, '') for v in values[len(headers):]):
            raise ValueError(f'Extra values beyond the header at row {number}')
        row = dict(zip(headers, values[:len(headers)], strict=False))
        row['_row'] = number
        if 'answer' in row:
            row['score'] = row.pop('answer')
        rows.append(row)
    if not rows:
        raise ValueError('No response rows found')
    return rows


def parse_timestamp(value):
    if value in (None, ''):
        return ''
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime.combine(value, datetime.min.time())
    else:
        parsed = datetime.fromisoformat(str(value).strip())
    if parsed.tzinfo is not None:
        raise ValueError('Use site-local timestamps without a timezone offset')
    return parsed.isoformat(sep=' ', timespec='microseconds' if parsed.microsecond else 'seconds')


def convert(rows, masters, students, existing=None, allow_historical_mi_79=False):
    """Return parent/child CSV rows and an error report; any error blocks all CSVs.

    masters[kind]: ordered dictionaries with id, text, domain.
    students: exact existing Student document IDs, not login emails.
    existing: (student, kind) pairs already having any assessment.
    """
    existing = set(existing or ())
    students = set(students)
    report = {'schema_version': 1, 'valid': False, 'source_rows': len(rows), 'errors': [],
              'incomplete_assessments': [], 'assessments': [], 'question_masters': {}}
    groups = defaultdict(list)
    indexes = {}
    def error(code, **context):
        report['errors'].append({'code': code, **context})
    for kind in DOMAINS:
        bank = masters.get(kind, [])
        index = defaultdict(list)
        for q in bank:
            index[normalize_question(q['text'])].append(q)
            if not normalize_question(q['text']) or q['domain'] not in DOMAINS[kind]:
                error('invalid_master_question', assessment_type=kind, master_id=q['id'], domain=q['domain'])
        if not bank:
            error('empty_question_master', assessment_type=kind)
        counts = Counter(q['domain'] for q in bank)
        missing = sorted(set(DOMAINS[kind]) - set(counts))
        if missing:
            error('master_missing_domains', assessment_type=kind, domains=missing)
        for text, matches in index.items():
            if len(matches) > 1:
                error('ambiguous_question', assessment_type=kind, question=text, master_ids=[q['id'] for q in matches])
        indexes[kind] = index
        report['question_masters'][kind] = {'question_count': len(bank), 'domain_counts': dict(counts),
            'sha256': hashlib.sha256(json.dumps(bank, sort_keys=True, ensure_ascii=False).encode()).hexdigest()}
    for number, row in enumerate(rows, 2):
        row = dict(row)
        row['_row'] = row.get('_row', number)
        student = str(row.get('student') or '').strip()
        kind = str(row.get('assessment_type') or '').strip().upper()
        if not student:
            error('missing_student', row=row['_row'])
        if kind not in DOMAINS:
            error('invalid_assessment_type', row=row['_row'], student=student, value=row.get('assessment_type'))
            continue
        groups[(student, kind)].append(row)
    outputs = {'MI': [], 'RIASEC': []}
    for (student, kind), responses in groups.items():
        context = {'student': student, 'assessment_type': kind}
        error_start = len(report['errors'])
        if student not in students:
            error('unknown_student', **context)
        if (student, kind) in existing:
            error('existing_assessment', **context, message='Insert would duplicate an existing assessment; resolve it before conversion')
        seen = set()
        matched = {}
        timestamps = {'started_on': set(), 'completed_on': set()}
        for row in responses:
            source = {**context, 'row': row['_row']}
            key = normalize_question(row.get('question'))
            if key in seen:
                error('duplicate_response', **source, question=row.get('question'))
            seen.add(key)
            candidates = indexes[kind].get(key, [])
            if not candidates:
                error('unmatched_question', **source, question=row.get('question'))
            elif len(candidates) > 1:
                error('ambiguous_response', **source, question=row.get('question'), master_ids=[q['id'] for q in candidates])
            try:
                score = Decimal(str(row.get('score')).strip())
                if not score.is_finite() or score != score.to_integral_value() or not 1 <= score <= 4:
                    raise ValueError
                score = int(score)
            except (InvalidOperation, ValueError):
                error('invalid_score', **source, value=str(row.get('score')), expected='Integer 1, 2, 3 or 4')
                score = None
            if len(candidates) == 1 and score is not None:
                matched[key] = (candidates[0], score)
            for field in timestamps:
                try:
                    stamp = parse_timestamp(row.get(field))
                    if stamp:
                        timestamps[field].add(stamp)
                except (ValueError, TypeError):
                    error('invalid_timestamp', **source, field=field, value=str(row.get(field)))
        dates = {}
        for field, values in timestamps.items():
            if len(values) > 1:
                error('conflicting_timestamps', **context, field=field, values=sorted(values))
            dates[field] = next(iter(values)) if len(values) == 1 else ''
        if dates['started_on'] and dates['completed_on'] and datetime.fromisoformat(dates['started_on']) > datetime.fromisoformat(dates['completed_on']):
            error('invalid_time_order', **context)
        missing_questions = [q['text'] for q in masters.get(kind, []) if normalize_question(q['text']) not in matched]
        present_domains = {q['domain'] for q, score in matched.values()}
        missing_domains = sorted(set(DOMAINS[kind]) - present_domains)

        historical_mi_79_question = (
            "I enjoy observing and learning about plants, animals, and the natural world."
        )
        historical_mi_79 = (
            allow_historical_mi_79
            and kind == 'MI'
            and len(matched) == 79
            and missing_questions == [historical_mi_79_question]
            and not missing_domains
            and len(report['errors']) == error_start
        )

        if missing_domains:
            error('missing_domains', **context, domains=missing_domains)

        if missing_questions and not historical_mi_79:
            error('incomplete_assessment', **context, missing_questions=missing_questions)

        if (
            (missing_questions and not historical_mi_79)
            or missing_domains
            or len(report['errors']) > error_start
        ):
            report['incomplete_assessments'].append({
                **context,
                'valid_questions': len(matched),
                'required_questions': len(masters.get(kind, [])),
                'missing_questions': missing_questions,
                'missing_domains': missing_domains,
            })
            continue

        if historical_mi_79:
            report['historical_mi_79_mode'] = True
            report['historical_mi_79_missing_question'] = historical_mi_79_question
        domain_scores = defaultdict(list)
        for q, score in matched.values():
            domain_scores[q['domain']].append(score)
        parent = {'name': kind + '-RAW-' + hashlib.sha256(student.encode()).hexdigest()[:24], 'student': student, 'naming_series': kind + '-Assessment-.#####',
                  'assessment_status': 'Completed', **dates}
        averages = {}
        for domain, field in DOMAINS[kind].items():
            values = domain_scores[domain]
            average = sum(values) / len(values)
            averages[domain] = round(average, 2)
            parent[field + '_average'] = averages[domain]
            parent[field + '_percentage'] = round(average / 4 * 100, 2)
        order = list(DOMAINS[kind])
        ranked = sorted(order, key=lambda d: (-averages[d], order.index(d)))
        parent['profile_band'] = 'High' if averages[ranked[0]] >= 3 else ('Moderate' if averages[ranked[0]] >= 2 else 'Emerging')
        if kind == 'MI':
            parent['top_mi_domain'] = ranked[0]
            parent['total_score'] = sum(score for q, score in matched.values())
            parent['percentage'] = round(parent['total_score'] / (len(matched) * 4) * 100, 2)
        else:
            parent.update(dict(zip(['top_riasec_domain', 'second_riasec_domain', 'third_riasec_domain'], ranked[:3], strict=True)))
            parent['holland_code'] = ''.join(CODES[d] for d in ranked[:3])
        # Blank parent columns mark continuation child rows in the native importer.
        output_questions = [
            q for q in masters[kind]
            if normalize_question(q['text']) in matched
        ]
        for i, q in enumerate(output_questions):
            record = dict(parent) if i == 0 else {}
            record.update({'assessment_items.' + TEXT_FIELDS[kind]: q['text'],
                           'assessment_items.domain': q['domain'],
                           'assessment_items.score': matched[normalize_question(q['text'])][1]})
            outputs[kind].append(record)
        report['assessments'].append({**context, 'response_count': len(matched), 'derived': parent})
    report['valid'] = not report['errors'] and bool(groups)
    if not groups:
        error('no_assessments')
    if not report['valid']:
        outputs = {'MI': [], 'RIASEC': []}
    return outputs, report


def read_student_reference(path):
    """Read exact Student IDs from an exported UTF-8 CSV, without database access."""
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []
        if 'student' not in headers or len(set(headers)) != len(headers):
            raise ValueError('Student reference CSV requires an exact student column and unique headers')
        students = set()
        for number, row in enumerate(reader, 2):
            student = row.get('student')
            if None in row or student is None or not student or student != student.strip():
                raise ValueError(f'Invalid Student ID or malformed row in student reference CSV at row {number}')
            students.add(student)
    if not students:
        raise ValueError('Student reference CSV must contain at least one Student ID')
    return students


def load_local_site_context(rows, student_reference=None):
    """Read active banks exactly as populate_assessment_questions does, without API import."""
    import frappe
    if not getattr(frappe.local, 'site', None):
        raise ValueError('An explicitly initialized Frappe site is required')
    if frappe.conf.db_host not in (None, 'localhost', '127.0.0.1', '::1'):
        raise ValueError('This utility requires a local database connection')
    masters = {}
    for kind in DOMAINS:
        dt = kind + ' Assessment'
        names = frappe.get_all(dt, filters={'assessment_status': 'Completed'}, pluck='name', order_by='creation asc')
        if not names:
            names = frappe.get_all(dt, pluck='name', order_by='creation asc')
        bank = []
        for name in names:
            bank = frappe.get_all(kind + ' Assessment Item', filters={
                'parent': name, 'parenttype': dt, 'parentfield': 'assessment_items'},
                fields=['name', TEXT_FIELDS[kind], 'domain'], order_by='idx asc')
            if bank:
                break
        if not bank:
            bank = json.loads(Path(frappe.get_app_path('jcnp_management', 'fixtures',
                kind.lower() + '_assessment_item.json')).read_text())
        masters[kind] = [{'id': q['name'], 'text': q[TEXT_FIELDS[kind]], 'domain': q['domain']} for q in bank]
        # Assert all emitted headers still refer to actual fields, including child fields.
        parent_meta = frappe.get_meta(dt)
        child_meta = frappe.get_meta(kind + ' Assessment Item')
        for field in csv_columns(kind):
            meta, name = (child_meta, field.split('.')[1]) if '.' in field else (parent_meta, field)
            if name != 'name' and not meta.has_field(name):
                raise ValueError(f'{dt} does not support output field {field}')
    if student_reference is not None:
        # Local assessments supply question masters, never destination duplicate protection.
        return masters, set(student_reference), set()
    requested = {str(row.get('student') or '').strip() for row in rows}
    students = {s for s in requested if frappe.db.exists('Student', s)}
    existing = {(s, kind) for s in students for kind in DOMAINS if frappe.db.exists(kind + ' Assessment', {'student': s})}
    return masters, students, existing


def write_outputs(output_dir, outputs, report):
    """Use a fresh directory so rejected runs cannot leave old import CSVs behind."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / 'validation_report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    if report['valid']:
        for kind in DOMAINS:
            with (output_dir / (kind.lower() + '_assessment.csv')).open('w', encoding='utf-8-sig', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=csv_columns(kind))
                writer.writeheader()
                writer.writerows(outputs[kind])
