"""Explicit local s1.com integration check. Dummy records are rolled back.

Run from bench root: env/bin/python apps/jcnp_management/tests/run_assessment_conversion_local.py
Native Importer.import_data is used with persisted import permissions; only commit/rollback boundaries, transport,
realtime publication and report-file storage are intercepted.
"""
import csv
import json
import importlib.util
import sys
import os
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from jcnp_management.services.assessment_conversion import (
    DOMAINS, convert, csv_columns, load_local_site_context, read_raw, write_outputs,
)

BASE = Path(__file__).resolve().parents[3]


def main():
    os.chdir(BASE / 'sites')
    frappe.init(site='s1.com', sites_path=str(BASE / 'sites'))
    assert frappe.conf.db_host in (None, 'localhost', '127.0.0.1', '::1')
    frappe.connect()
    rollback = frappe.db.rollback
    result = {}
    try:
        from frappe.core.doctype.data_import.importer import INSERT, Importer
        from frappe.core.doctype.file.file import File
        from jcnp_management import career_report_service
        from jcnp_management.services import whatsapp
        from frappe.email.doctype.email_queue.email_queue import EmailQueue
        with tempfile.TemporaryDirectory(prefix='jcnp-conversion-test-') as tmp, ExitStack() as stack:
            tmp = Path(tmp)
            stack.enter_context(patch.object(frappe.db, 'commit'))
            # The importer's per-record failure must not roll back fixture creation.
            stack.enter_context(patch.object(frappe.db, 'rollback', side_effect=lambda *a, **kw: rollback(save_point='conversion_payload')))
            send = stack.enter_context(patch.object(frappe, 'sendmail'))
            transport = stack.enter_context(patch.object(whatsapp, 'deliver'))
            queue = stack.enter_context(patch.object(EmailQueue, 'new'))
            file_sources = {}
            stack.enter_context(patch.object(File, 'get_content', autospec=True, side_effect=lambda doc: file_sources[doc.file_url].read_text(encoding='utf-8-sig')))
            publish = stack.enter_context(patch.object(frappe, 'publish_realtime'))
            frappe.flags.jcnp_suppress_email = True
            frappe.flags.jcnp_suppress_whatsapp = True
            frappe.flags.mute_emails = True
            # Verify persisted local configuration; no metadata override is allowed.
            for kind in DOMAINS:
                dt = kind + ' Assessment'
                assert frappe.get_meta(dt).allow_import == 1, f'Enable local Allow Import for {dt} first'
                for role in ('System Manager', 'JCNP Admin'):
                    assert frappe.db.exists('DocPerm', {'parent': dt, 'role': role, 'import': 1}), (dt, role)
            from frappe.utils.user import UserPermissions
            permissions = UserPermissions('Administrator')
            permissions.build_permissions()
            assert all(kind + ' Assessment' in permissions.can_import for kind in DOMAINS)
            result['data_import_selector'] = 'MI Assessment and RIASEC Assessment present in native can_import list'
            marker = frappe.generate_hash(length=12)
            parent = frappe.get_doc({'doctype': 'Parent Profile', 'first_name': 'Conversion Dummy',
                'last_name': marker, 'mobile_no': '+919876543210', 'email': f'parent-{marker}@example.test', 'relationship': 'Guardian'})
            parent.insert(ignore_permissions=True)
            student = frappe.get_doc({'doctype': 'Student', 'full_name': 'Conversion Dummy',
                'last_name': marker, 'class': '10', 'city': 'Local Test', 'parent_profile': parent.name,
                'email': f'student-{marker}@example.test'})
            student.insert(ignore_permissions=True)
            masters, students, existing = load_local_site_context([{'student': student.name}])
            assert not existing
            # Varied domain scores produce independently known MI and RIASEC rankings.
            scores = {'MI': dict(zip(DOMAINS['MI'], [4, 3, 2, 1, 2, 3, 2, 1], strict=True)),
                      'RIASEC': dict(zip(DOMAINS['RIASEC'], [2, 4, 3, 1, 2, 1], strict=True))}
            raw = [{'student': student.name, 'assessment_type': kind,
                    'question': q['text'], 'score': scores[kind][q['domain']],
                    'started_on': '2026-09-01 09:00:00', 'completed_on': '2026-09-01 10:00:00'}
                   for kind, bank in masters.items() for q in bank]
            raw_file = tmp / 'dummy_raw.csv'
            with raw_file.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(raw[0]))
                writer.writeheader(); writer.writerows(raw)
            # Exercise the CLI with the same local transaction; preserve the caller's connection.
            spec = importlib.util.spec_from_file_location('conversion_cli', BASE / 'apps/jcnp_management/tools/convert_assessments.py')
            cli = importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
            frappe.db.savepoint('conversion_payload')
            with patch.object(sys, 'argv', ['convert_assessments.py', '--site', 's1.com', '--input', str(raw_file), '--output-dir', str(tmp / 'cli-output')]), \
                 patch.object(frappe, 'init'), patch.object(frappe, 'connect'), patch.object(frappe, 'destroy'):
                assert cli.main() == 0
            assert json.loads((tmp / 'cli-output/validation_report.json').read_text())['valid']
            result['cli'] = 'CSV conversion succeeded against local dummy Student and real question masters'
            from openpyxl import Workbook
            workbook = Workbook(); worksheet = workbook.active
            worksheet.append(list(raw[0]))
            for row in raw: worksheet.append(list(row.values()))
            xlsx = tmp / 'dummy_raw.xlsx';workbook.save(xlsx)
            assert convert(read_raw(xlsx), masters, students, existing)[1]['valid']
            result['xlsx'] = '122 dummy responses converted against current masters'
            outputs, report = convert(read_raw(raw_file), masters, students, existing)
            assert report['valid'], report
            write_outputs(tmp / 'outputs', outputs, report)
            def run_import(kind, file):
                data = frappe.get_doc({'doctype': 'Data Import', 'reference_doctype': kind + ' Assessment',
                    'import_type': INSERT, 'mute_emails': 1, 'submit_after_import': 0})
                data.insert(ignore_permissions=True)
                # Validate and parse the actual CSV through the native Data Import document.
                url = '/private/files/conversion-' + frappe.generate_hash(length=12) + '.csv'
                file_sources[url] = file
                attachment = frappe.get_doc({'doctype': 'File', 'name': frappe.generate_hash(length=12),
                    'file_name': file.name, 'file_url': url, 'is_private': 1,
                    'attached_to_doctype': 'Data Import', 'attached_to_name': data.name})
                attachment.db_insert()
                data.import_file = url
                data.save(ignore_permissions=True)
                importer = Importer(kind + ' Assessment', data_import=data)
                warnings = [w for w in importer.import_file.get_warnings() if w.get('type') != 'info']
                process = importer.process_doc
                def process_payload(doc):
                    frappe.db.savepoint('conversion_payload')
                    return process(doc)
                with patch.object(importer, 'process_doc', side_effect=process_payload):
                    logs = importer.import_data()
                return data, logs, warnings
            pdfs = []
            def save_pdf(filename, content, *args, **kwargs):
                assert content.startswith(b'%PDF')
                path = tmp / filename;path.write_bytes(content);pdfs.append(path)
                return SimpleNamespace(file_url='/private/files/' + filename)
            stack.enter_context(patch.object(career_report_service, 'save_report_pdf', side_effect=save_pdf))
            imported = {}
            for kind in DOMAINS:
                data, logs, warnings = run_import(kind, tmp / 'outputs' / (kind.lower() + '_assessment.csv'))
                assert not warnings, warnings
                assert logs and len(logs) == 1 and logs[0].success, (data.template_warnings, logs)
                doc = frappe.get_doc(kind + ' Assessment', outputs[kind][0]['name'])
                imported[kind] = doc
                assert doc.student == student.name
                assert doc.name == outputs[kind][0]['name']
                assert str(doc.completed_on) == '2026-09-01 10:00:00'
                assert str(doc.started_on) == '2026-09-01 09:00:00'
                assert doc.assessment_status == 'Completed' and doc.docstatus == 0
                assert len(doc.assessment_items) == len(masters[kind])
                for domain, field in DOMAINS[kind].items():
                    assert doc.get(field + '_average') == scores[kind][domain]
                    assert doc.get(field + '_percentage') == scores[kind][domain] * 25
                for q, child in zip(masters[kind], doc.assessment_items, strict=True):
                    text_field = 'mi_assessment_item' if kind == 'MI' else 'question'
                    assert child.get(text_field) == q['text'] and child.domain == q['domain']
                    assert int(child.score) == scores[kind][q['domain']]
                assert doc.profile_band == 'High'
                result[kind] = {'import': 'Success', 'questions': len(doc.assessment_items), 'student_link': 'correct',
                                'scores': 'all correct', 'timestamps': 'preserved', 'profile_band': doc.profile_band}
            assert imported['MI'].top_mi_domain == 'Linguistic'
            assert imported['MI'].total_score == 180 and imported['MI'].percentage == 56.25
            ri = imported['RIASEC']
            assert [ri.top_riasec_domain, ri.second_riasec_domain, ri.third_riasec_domain] == ['Investigative', 'Artistic', 'Realistic']
            assert ri.holland_code == 'IAR'
            result['MI']['top_mi_domain'] = imported['MI'].top_mi_domain
            result['RIASEC']['holland_code'] = ri.holland_code
            # A second standard Insert import must reject both deterministic parent IDs.
            for kind in DOMAINS:
                data, logs, warnings = run_import(kind, tmp / 'outputs' / (kind.lower() + '_assessment.csv'))
                assert logs and not logs[0].success, logs
                assert frappe.db.count(kind + ' Assessment', {'student': student.name}) == 1
            result['duplicate_import'] = 'MI and RIASEC rejected; no second assessments'
            # Native Select validation rejects a tampered score and performs no insertion.
            invalid = tmp / 'invalid.csv'
            bad = [dict(r) for r in outputs['RIASEC']]
            bad[0]['assessment_items.score'] = '9'
            bad[0]['name'] = 'INVALID-' + marker
            with invalid.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=csv_columns('RIASEC'));writer.writeheader();writer.writerows(bad)
            data, logs, warnings = run_import('RIASEC', invalid)
            assert warnings or data.template_warnings
            assert not frappe.db.exists('RIASEC Assessment', 'INVALID-' + marker)
            result['invalid_import'] = 'rejected by native Data Import'
            # Native Student Link validation rejects a missing Student document.
            unknown = tmp / 'unknown-student.csv'
            bad = [dict(r) for r in outputs['MI']]
            bad[0]['name'] = 'UNKNOWN-' + marker
            bad[0]['student'] = 'MISSING-STUDENT-' + marker
            with unknown.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=csv_columns('MI'));writer.writeheader();writer.writerows(bad)
            data, logs, warnings = run_import('MI', unknown)
            assert warnings or data.template_warnings or (logs and not logs[0].success)
            assert not frappe.db.exists('MI Assessment', 'UNKNOWN-' + marker)
            result['unknown_student_import'] = 'rejected by native Student Link validation'
            # Native imports have already generated the report; a retry must reuse it.
            assert frappe.db.count('Career Report', {'student': student.name}) == 1
            career = career_report_service.generate_and_attach_career_report(student.name)
            assert career and career.report_status == 'Generated'
            assert career.mi_assessment == imported['MI'].name and career.riasec_assessment == ri.name
            assert career.holland_code == 'IAR' and pdfs[0].stat().st_size > 1000
            result['career_report'] = 'Generated; real PDF built; file storage intercepted'
            send.assert_not_called();transport.assert_not_called();queue.assert_not_called()
            assert not frappe.db.exists('JCNP WhatsApp Delivery', {'reference_name': imported['MI'].name})
            assert not frappe.db.exists('JCNP WhatsApp Delivery', {'reference_name': ri.name})
            _, _, now_existing = load_local_site_context([{'student': student.name}])
            assert not convert(raw, masters, students, now_existing)[1]['valid']
            result['side_effects'] = 'zero email calls, email queues, WhatsApp deliveries'
    finally:
        rollback()
        frappe.destroy()
    result['database'] = 'all dummy records rolled back; approved import permissions retained'
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
