"""Shared scope and metadata guards; no site initialization or connection."""
import hashlib
from pathlib import Path

from jcnp_management.services.riasec_historical_correction import RESULT_FIELDS, digest


def protected_state(frappe, assessment):
    """Fingerprint unrelated assessments, parentless bank rows and side-effect tables."""
    snapshots = {}
    student = frappe.db.get_value('RIASEC Assessment', assessment, 'student')
    for table in ('RIASEC Assessment', 'RIASEC Assessment Item', 'MI Assessment', 'MI Assessment Item',
                  'Student', 'Career Report', 'File', 'Notification Log', 'Email Queue', 'JCNP WhatsApp Delivery'):
        if not frappe.db.table_exists(table):
            continue
        if table == 'RIASEC Assessment':
            rows = frappe.db.sql('SELECT * FROM `tabRIASEC Assessment` WHERE name != %s ORDER BY name', (assessment,), as_dict=True)
        elif table == 'RIASEC Assessment Item':
            rows = frappe.db.sql(
                'SELECT * FROM `tabRIASEC Assessment Item` WHERE NOT '
                '(parent <=> %s AND parenttype <=> %s AND parentfield <=> %s) ORDER BY name',
                (assessment, 'RIASEC Assessment', 'assessment_items'), as_dict=True)
        elif table == 'Career Report':
            # This student's report is intentionally synchronized by the controller.
            rows = frappe.db.sql('SELECT * FROM `tabCareer Report` WHERE NOT (student <=> %s) ORDER BY name',
                                 (student,), as_dict=True)
        elif table == 'File':
            rows = frappe.db.sql(
                'SELECT f.* FROM `tabFile` f WHERE NOT EXISTS '
                '(SELECT 1 FROM `tabCareer Report` r WHERE r.student=%s '
                "AND f.attached_to_doctype='Career Report' AND f.attached_to_name=r.name) ORDER BY f.name",
                (student,), as_dict=True)
        else:
            rows = frappe.db.sql(f'SELECT * FROM `tab{table}` ORDER BY name', as_dict=True)
        snapshots[table] = {'count': len(rows), 'sha256': digest(rows)}
    fixtures = Path(frappe.get_app_path('jcnp_management', 'fixtures'))
    for path in sorted(fixtures.glob('*assessment_item.json')):
        snapshots[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return snapshots


def unchanged_metadata(before, after):
    ignored = set(RESULT_FIELDS) | {'assessment_items', 'modified', 'modified_by'}
    return {k: v for k, v in before.items() if k not in ignored} == {
        k: v for k, v in after.items() if k not in ignored}


def replace_items(doc, items, results):
    doc.set('assessment_items', [])
    for item in items:
        # Frappe adds doctype to the supplied dict; source triples stay immutable.
        doc.append('assessment_items', dict(item))
    doc.update(results)


def protect_effective_template(frappe, assessment):
    # New assessments use the earliest populated Completed assessment as their
    # template, before falling back to fixtures. Do not change that shared source.
    names = frappe.get_all('RIASEC Assessment', filters={'assessment_status': 'Completed'},
                           pluck='name', order_by='creation asc')
    for name in names:
        if frappe.get_doc('RIASEC Assessment', name).assessment_items:
            if name == assessment:
                raise ValueError('Selected assessment is the shared question template; preserve the shared template before correcting this assessment')
            return name
    return None


