#!/usr/bin/env python3
"""Offline reconciliation only: reads a supplied export and workbook, never Frappe.

No cloud connection, record creation, database update, or submission is possible.
"""
import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from jcnp_management.services.riasec_historical_correction import (
    calculate_results, read_workbook, score, timestamp,
)


def reconcile(records, attempts):
    names = [r.get('name') for r in records]
    if any(not isinstance(n, str) or not n for n in names) or len(set(names)) != len(names):
        raise ValueError('Export needs unique nonempty assessment IDs')
    identities = []
    for record in records:
        try:
            if not isinstance(record['student'], str) or not record['student'].strip():
                raise ValueError('Missing student ID')
            identities.append((record['student'], timestamp(record['completed_on'])))
        except (ValueError, TypeError, KeyError):
            identities.append(None)
    counts = Counter(i for i in identities if i is not None)
    report = []
    matched_rows = set()
    for record, identity in zip(records, identities):
        row = {'assessment': record['name'], 'student': record.get('student'),
               'export_completed_on': record.get('completed_on')}
        if identity is None:
            row.update(status='invalid_identity', reason='Missing or invalid student/completion timestamp')
        else:
            matches = [a for a in attempts if (a['student'], a['completed_on']) == identity]
            if counts[identity] > 1 or len(matches) > 1:
                row.update(status='ambiguous', reason='Duplicate student/timestamp identity',
                           candidate_excel_rows=[a['excel_row'] for a in matches])
            elif not matches:
                row.update(status='unmatched', reason='No exact student + timestamp match; no fuzzy matching permitted')
            else:
                attempt = matches[0]
                matched_rows.add(attempt['excel_row'])
                row.update(excel_row=attempt['excel_row'], proposed_items=attempt['items'],
                           proposed_results=calculate_results(attempt['items']))
                try:
                    existing = [{'question': i['question'], 'domain': i['domain'], 'score': score(i['score'])}
                                for i in record['assessment_items']]
                    wanted = attempt['items']
                    # Counts make duplicate pairs visible; never compare old idx with new Excel position.
                    triples = lambda items: Counter((i['question'], i['domain'], i['score']) for i in items)
                    row['question_answer_pairs_differ'] = triples(existing) != triples(wanted)
                    row['derived_fields_differ'] = {k: {'export': record.get(k), 'excel': v}
                                                   for k, v in row['proposed_results'].items()
                                                   if record.get(k) != v}
                    row['existing_item_count'] = len(existing)
                    row['before_items'] = existing
                    row['status'] = 'mismatch' if row['question_answer_pairs_differ'] or row['derived_fields_differ'] else 'already_correct'
                    if record.get('docstatus') != 0:
                        row.update(status='blocked_document_status', reason='Draft-only normal-save utility; submitted/cancelled records require a separately reviewed approach')
                    elif record.get('assessment_status') != 'Completed':
                        row.update(status='blocked_assessment_status', reason='Only already Completed historical assessments are eligible')
                except (KeyError, TypeError, ValueError) as exc:
                    row.update(status='invalid_items', reason=str(exc))
        report.append(row)
    return {'records': report, 'summary': dict(Counter(r['status'] for r in report)),
            'excel_attempts_not_matched': [{'excel_row': a['excel_row'], 'student': a['student'],
                                          'completed_on': a['completed_on']} for a in attempts
                                         if a['excel_row'] not in matched_rows]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--excel', required=True)
    parser.add_argument('--export', required=True, help='Fresh JSON export file supplied locally; this script never fetches it')
    parser.add_argument('--report', required=True, help='New private JSON report')
    args = parser.parse_args()
    try:
        source, exported = Path(args.excel), Path(args.export)
        attempts, duplicates = read_workbook(source)
        data = json.loads(exported.read_text())
        if data.get('source_site') != 'jcnpblr.frappe.cloud' or not data.get('exported_at') or not isinstance(data.get('assessments'), list):
            raise ValueError('Export envelope requires source_site, exported_at and assessments list')
        report = reconcile(data['assessments'], attempts)
        report.update(mode='offline_read_only', source_site=data['source_site'], exported_at=data['exported_at'],
                      export_sha256=hashlib.sha256(exported.read_bytes()).hexdigest(),
                      excel_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                      duplicate_students_in_excel=duplicates)
        with os.fdopen(os.open(args.report, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
            json.dump(report, stream, indent=2, default=str, ensure_ascii=False)
            stream.write('\n')
        print(json.dumps(report['summary']))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, f'Reconciliation stopped: {exc}\n')


if __name__ == '__main__':
    main()
