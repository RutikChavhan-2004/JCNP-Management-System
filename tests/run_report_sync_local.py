#!/usr/bin/env python3
"""Run rollback-only assessment/report regression tests on s1.com, never cloud."""
import json
import os
import sys
import unittest
from pathlib import Path


def main():
    import frappe

    bench = Path(__file__).resolve().parents[3]
    os.chdir(bench / 'sites')
    frappe.init(site='s1.com', sites_path=str(bench / 'sites'))
    if frappe.conf.db_host not in (None, 'localhost', '127.0.0.1', '::1'):
        raise RuntimeError('Local database only')
    frappe.connect()
    frappe.set_user('Administrator')
    try:
        if not frappe.db.has_column('Career Report', 'assessment_fingerprint'):
            raise RuntimeError('Synchronize the local Career Report DocType first')
        modules = (
            'jcnp_management.tests.test_assessment_report_sync',
            'jcnp_management.tests.test_riasec_historical_correction',
            'jcnp_management.tests.test_career_report_import',
            'jcnp_management.tests.test_riasec_correction_admin',
            'jcnp_management.tests.test_riasec_question_bank',
        )
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in modules)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        summary = {'site': 's1.com', 'tests': result.testsRun, 'failures': len(result.failures),
                   'errors': len(result.errors), 'skipped': len(result.skipped),
                   'successful': result.wasSuccessful(), 'fixture_transactions': 'rolled back'}
        print(json.dumps(summary))
        return 0 if result.wasSuccessful() and not result.skipped else 1
    finally:
        frappe.db.rollback()
        frappe.destroy()


if __name__ == '__main__':
    sys.exit(main())
