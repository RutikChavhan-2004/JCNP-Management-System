"""No network, email or live business-record mutations in this suite."""
import json
from contextlib import ExitStack
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch
import frappe
from jcnp_management.services import whatsapp as wa, communication_events as events


def settings(**changes):
    value = frappe._dict(whatsapp_enabled=1, whatsapp_account=wa.ACCOUNT,
                        whatsapp_country_code='91', whatsapp_opted_in_numbers='+919876543210')
    for event, (field, _, _) in wa.EVENTS.items():
        value[field] = 1
        value['wa_template_' + event] = 'approved-template'
    value.update(changes)
    return value


class Base(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(wa, "now_datetime", return_value=__import__("datetime").datetime(2026, 9, 18)))
        self.cfg = settings()
        self.db = MagicMock()
        self.db.get_single_value.return_value = 1
        self.db.exists.return_value = False
        self.db.get_value.return_value = 'Active'
        self.stack.enter_context(patch.object(frappe, 'db', self.db))
        self.stack.enter_context(patch.object(frappe, 'flags', frappe._dict()))
        self.stack.enter_context(patch.object(frappe, 'generate_hash', return_value='savepoint'))
        self.stack.enter_context(patch.object(frappe, 'get_single', return_value=self.cfg))
        self.stack.enter_context(patch.object(frappe, 'log_error'))

    def tearDown(self):
        self.stack.close()


class QueueTests(Base):
    def test_global_and_event_matrix(self):
        for global_flag, event_flag, expected in [(0,0,False),(0,1,False),(1,0,False),(1,1,True)]:
            self.assertEqual(wa.allowed(settings(whatsapp_enabled=global_flag, whatsapp_parent_consent=event_flag), 'consent_request'), expected)

    def test_off_makes_no_document_or_queue(self):
        self.db.get_single_value.return_value = '0'
        with patch.object(frappe, 'get_doc') as doc, patch.object(frappe, 'enqueue') as enqueue:
            events.registration(frappe._dict(name='R'))
            doc.assert_not_called()
            enqueue.assert_not_called()

    def test_event_off_no_row(self):
        self.cfg.whatsapp_parent_consent = 0
        with patch.object(frappe, 'get_doc') as get_doc:
            wa.queue_event('consent_request', frappe._dict(doctype='Guardian Consent', name='C'), 'Parent', 'P')
            get_doc.assert_not_called()

    def test_duplicate_and_after_commit(self):
        source = frappe._dict(doctype='Guardian Consent', name='C')
        with patch.object(frappe, 'get_doc', return_value=MagicMock()) as get_doc, patch.object(frappe, 'enqueue') as enqueue:
            key = wa.queue_event('consent_request', source, 'Parent', 'P')
            self.assertEqual(len(key), 64)
            get_doc.return_value.insert.assert_called_once_with(ignore_permissions=True, set_name=key)
            enqueue.assert_not_called()
            self.db.after_commit.add.assert_called_once()
            self.db.exists.return_value = True
            self.assertEqual(wa.queue_event('consent_request', source, 'Parent', 'P'), key)
            get_doc.return_value.insert.assert_called_once()

    def test_database_failure_isolated(self):
        self.db.exists.side_effect = RuntimeError('private details')
        wa.queue_event('registration', frappe._dict(doctype='Interest Registration', name='R'), 'Student', 'R')
        self.db.rollback.assert_called_once()
        self.assertNotIn('private details', str(frappe.log_error.call_args))

    def test_broker_failure_isolated(self):
        with patch.object(frappe, 'enqueue', side_effect=RuntimeError('offline')):
            wa.enqueue_delivery('D')

    def test_dispatcher_requeues_durable_queued_deliveries(self):
        self.db.exists.return_value = True
        with patch.object(frappe, 'get_all', return_value=['D1', 'D2']), \
             patch.object(wa, 'enqueue_delivery') as enqueue:
            wa.dispatch_pending()
        self.assertEqual([call.args[0] for call in enqueue.call_args_list], ['D1', 'D2'])

    def test_import_suppression_restored(self):
        with wa.suppress_notifications(), patch.object(events, 'queue_event') as queue:
            events.registration(frappe._dict(name='R'))
            queue.assert_not_called()
        self.assertFalse(frappe.flags.jcnp_suppress_whatsapp)

    def test_key_recipient_and_occurrence(self):
        values = ['event', 'Doc', 'id', 'Student', 'S', 'T']
        self.assertEqual(wa.delivery_key(*values), wa.delivery_key(*values))
        self.assertNotEqual(wa.delivery_key(*values, '24h'), wa.delivery_key(*values, '1h'))

    def test_registration_roles_have_distinct_idempotency_keys(self):
        student = wa.delivery_key('registration', 'Interest Registration', 'R', 'Student', 'R', 'jcnp_registration_received-en')
        parent = wa.delivery_key('registration', 'Interest Registration', 'R', 'Parent', 'R', 'jcnp_registration_received-en')
        self.assertNotEqual(student, parent)
        self.assertEqual(student, wa.delivery_key('registration', 'Interest Registration', 'R', 'Student', 'R', 'jcnp_registration_received-en'))

    def test_registration_roles_use_existing_registration_template(self):
        self.cfg.wa_template_registration = 'jcnp_registration_received-en'
        rows = []

        def get_doc(value):
            rows.append(value)
            return MagicMock()

        with patch.object(frappe, 'get_doc', side_effect=get_doc):
            source = frappe._dict(doctype='Interest Registration', name='R')
            wa.queue_event('registration', source, 'Student', 'R')
            wa.queue_event('registration', source, 'Parent', 'R')

        self.assertEqual([row['recipient_role'] for row in rows], ['Student', 'Parent'])
        self.assertEqual([row['template'] for row in rows], ['jcnp_registration_received-en'] * 2)

    def test_repeated_registration_does_not_insert_duplicate_rows(self):
        inserted = set()
        self.db.exists.side_effect = lambda doctype, name: name in inserted
        self.db.get_value.return_value = None

        def get_doc(value):
            inserted.add(value['name'])
            return MagicMock()

        with patch.object(frappe, 'get_doc', side_effect=get_doc) as make_row:
            source = frappe._dict(doctype='Interest Registration', name='R')
            events.registration(source)
            events.registration(source)

        self.assertEqual(make_row.call_count, 2)
        self.assertEqual(len(inserted), 2)


class DeliveryTests(Base):
    def setUp(self):
        super().setUp()
        self.row = frappe._dict(name='D', event='navigator_assignment', status='Queued',
            reference_doctype='Navigator Assignment', reference_name='A', recipient_role='Student',
            recipient_document='S', template='approved-template', whatsapp_account=wa.ACCOUNT, attempts=0)
        self.source = frappe._dict(doctype='Navigator Assignment', name='A', assignment_status='Active')
        self.message = MagicMock(message_id='wamid.test')
        self.message.name = 'MSG'
        self.db.sql.return_value = [frappe._dict(status='Queued')]
        self.payload = None
        def get_doc(*args):
            if isinstance(args[0], dict):
                self.payload = args[0]
                return self.message
            return self.row if args[0] == wa.LOG else self.source
        self.stack.enter_context(patch.object(frappe, 'get_doc', side_effect=get_doc))
        self.stack.enter_context(patch.object(wa, 'validate_template'))
        self.build = self.stack.enter_context(patch.object(wa, 'build_payload', return_value=('9876543210', ['Recipient','Student','Assigned','https://test.local'])))
        self.update = self.stack.enter_context(patch.object(wa, '_update'))

    def status(self):
        return self.update.call_args.kwargs['status']

    def test_existing_account_transport(self):
        wa.deliver('D')
        self.assertEqual(self.status(), 'Accepted')
        self.assertEqual(self.payload['doctype'], 'WhatsApp Message')
        self.assertEqual(self.payload['whatsapp_account'], 'JCNP WhatsApp')
        self.assertEqual(list(json.loads(self.payload['body_param']).values()), ['Recipient','Student','Assigned','https://test.local'])
        self.assertEqual(self.payload['to'], '919876543210')
        self.assertNotIn('919876543210', str(self.update.call_args_list))
        self.message.insert.assert_called_once_with(ignore_permissions=True)

    def test_missing_opt_in(self):
        self.cfg.whatsapp_opted_in_numbers = ''
        wa.deliver('D')
        self.assertEqual(self.status(), 'Skipped')
        self.message.insert.assert_not_called()

    def test_missing_phone(self):
        self.build.return_value = ('', ['x']*4)
        wa.deliver('D')
        self.assertEqual(self.status(), 'Skipped')
        self.message.insert.assert_not_called()

    def test_worker_rechecks_global(self):
        self.cfg.whatsapp_enabled = 0
        wa.deliver('D')
        self.assertEqual(self.status(), 'Skipped')
        self.message.insert.assert_not_called()

    def test_worker_rechecks_event(self):
        self.cfg.whatsapp_navigator_assignment = 0
        wa.deliver('D')
        self.assertEqual(self.status(), 'Skipped')

    def test_api_failure_is_unknown_not_raised(self):
        self.message.insert.side_effect = RuntimeError('secret-token')
        wa.deliver('D')
        self.assertEqual(self.status(), 'Unknown')
        self.assertNotIn('secret-token', str(self.update.call_args_list))
        self.db.rollback.assert_called_once()

    def test_duplicate_worker_no_send(self):
        self.db.sql.return_value = [frappe._dict(status='Accepted')]
        wa.deliver('D')
        self.message.insert.assert_not_called()

    def test_template_failure_no_send(self):
        wa.validate_template.side_effect = ValueError('not approved')
        wa.deliver('D')
        self.assertEqual(self.status(), 'Failed')
        self.message.insert.assert_not_called()

    def test_reminder_no_longer_eligible(self):
        self.row.event = 'session_reminder'
        self.source.doctype = 'Navigation Session'
        self.source.status = 'Cancelled'
        wa.deliver('D')
        self.assertEqual(self.status(), 'Failed')
        self.message.insert.assert_not_called()

    def test_retry_requires_admin(self):
        with patch.object(wa, 'require_admin', side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                wa.retry('D')

    def test_registration_opt_in_is_independent_per_recipient(self):
        student_phone = '919972593235'
        parent_phone = '918788650743'
        cases = [
            ('student only', student_phone, ['Accepted', 'Skipped']),
            ('parent only', parent_phone, ['Skipped', 'Accepted']),
            ('both', f'{student_phone}\n{parent_phone}', ['Accepted', 'Accepted']),
            ('neither', '', ['Skipped', 'Skipped']),
        ]

        for label, opted_in, expected in cases:
            with self.subTest(label=label):
                self.cfg.whatsapp_opted_in_numbers = opted_in
                statuses = []
                self.message.insert.reset_mock()
                for role, phone in [('Student', student_phone), ('Parent', parent_phone)]:
                    self.row.event = 'registration'
                    self.row.recipient_role = role
                    self.build.return_value = (phone, [role, 'Student Name', 'Registered', 'https://test.local'])
                    self.update.reset_mock()
                    wa.deliver(f'D-{role}')
                    statuses.append(self.status())

                self.assertEqual(statuses, expected)
                self.assertEqual(self.message.insert.call_count, expected.count('Accepted'))


class EventTests(Base):
    def setUp(self):
        super().setUp()
        self.queue = self.stack.enter_context(patch.object(events, 'queue_event'))

    def test_registration_queues_student_and_parent(self):
        self.db.get_value.return_value = None
        events.registration(frappe._dict(doctype='Interest Registration', name='R'))
        self.assertEqual(
            [(call.args[0], call.args[2], call.args[3]) for call in self.queue.call_args_list],
            [('registration', 'Student', 'R'), ('registration', 'Parent', 'R')],
        )

    def test_registration_also_queues_parent_consent_request_when_enabled(self):
        consent = frappe._dict(doctype='Guardian Consent', name='C')
        self.db.get_value.return_value = 'C'
        with patch.object(frappe, 'get_doc', return_value=consent) as get_doc:
            events.registration(frappe._dict(doctype='Interest Registration', name='R'))
        get_doc.assert_called_once_with('Guardian Consent', 'C')
        self.assertEqual(
            [(call.args[0], call.args[2], call.args[3]) for call in self.queue.call_args_list],
            [
                ('registration', 'Student', 'R'),
                ('registration', 'Parent', 'R'),
                ('consent_request', 'Parent', 'R'),
            ],
        )

    def test_one_registration_recipient_does_not_block_the_other(self):
        self.db.get_value.return_value = None
        self.queue.side_effect = [None, 'parent-delivery']
        events.registration(frappe._dict(doctype='Interest Registration', name='R'))
        self.assertEqual(self.queue.call_count, 2)
        self.assertEqual(self.queue.call_args_list[1].args[2], 'Parent')

    def test_registration_whatsapp_error_does_not_break_email_flow(self):
        from jcnp_management import api

        doc = frappe._dict(
            name='R', email_id='student@example.com', parent_email_id='parent@example.com',
            db_set=MagicMock(),
        )
        consent = frappe._dict(consent_token='token')
        with patch.object(api, 'create_guardian_consent_token', return_value=consent), \
             patch.object(api, 'get_student_name', return_value='Student Name'), \
             patch.object(api, 'get_parent_name', return_value='Parent Name'), \
             patch.object(api, 'send_student_interest_confirmation') as student_email, \
             patch.object(api, 'send_parent_consent_email') as parent_email:
            self.queue.side_effect = RuntimeError('worker unavailable')
            api.process_interest_registration(doc)

        student_email.assert_called_once()
        parent_email.assert_called_once()
        doc.db_set.assert_called_once_with('status', 'Consent Sent', update_modified=False)

    def test_onboarding_role_and_generic_do_not_duplicate(self):
        for role in ['Student','Parent','Navigator']:
            self.queue.reset_mock()
            events.account_ready(frappe._dict(name='P'), role, True)
            self.assertEqual(self.queue.call_args.args[0], role.lower()+'_account')
            self.queue.assert_called_once()
        self.cfg.whatsapp_student_account = 0
        events.account_ready(frappe._dict(name='S'), 'Student', True)
        self.assertEqual(self.queue.call_args.args[0], 'account_setup')

    def test_consent_approved_recipients(self):
        events.consent_approved(frappe._dict(name='C'),frappe._dict(name='S'),frappe._dict(name='P'),True,True)
        self.assertEqual(
            [(c.args[0], c.args[2]) for c in self.queue.call_args_list],
            [
                ('consent_approved', 'Student'),
                ('consent_approved', 'Parent'),
                ('student_account', 'Student'),
                ('parent_account', 'Parent'),
            ],
        )

    def test_assignment_three_roles(self):
        student = frappe._dict(name='S',parent_profile='P')
        nav = frappe._dict(name='N',navigator_name='Nav')
        with patch.object(frappe,'get_doc',side_effect=[student,nav]):
            events.navigator_assignment(frappe._dict(assignment_status='Assigned',student='S',navigator_profile='N'))
        self.assertEqual([(c.args[2],c.args[3]) for c in self.queue.call_args_list], [('Student','S'),('Parent','P'),('Navigator','N')])

    def test_assessments_only_completion(self):
        for doctype,key in [('MI Assessment','mi_completed'),('RIASEC Assessment','riasec_completed')]:
            doc = MagicMock(doctype=doctype,assessment_status='Completed',student='S')
            doc.get_doc_before_save.return_value = None
            events.assessment_completed(doc)
            self.assertEqual(self.queue.call_args.args[0],key)
            self.queue.reset_mock()
            doc.get_doc_before_save.return_value = frappe._dict(assessment_status='Completed')
            events.assessment_completed(doc)
            self.queue.assert_not_called()
            doc.assessment_status = 'In Progress'
            events.assessment_completed(doc)
            self.queue.assert_not_called()

    def test_report_requires_generated_pdf(self):
        doc = frappe._dict(report_status='Generating',student='S')
        events.report_ready(doc)
        self.queue.assert_not_called()
        doc.update(report_status='Generated',report_pdf='/private/files/result.pdf',report_version=1)
        events.report_ready(doc)
        self.assertEqual(self.queue.call_args.args[0], 'report_ready')

    def test_session_action_recipients(self):
        doc = MagicMock(student='S',navigator='N',session_date='2026-10-01',session_mode='Online',status='Proposed')
        doc.get_doc_before_save.return_value = None
        for action,event,roles in [('proposed_by_student','session_proposed',['Navigator']),('proposed_by_navigator','session_proposed',['Student']),('rescheduled','session_rescheduled',['Student','Navigator']),('admin_cancelled','session_cancelled',['Student','Navigator']),('navigator_log_updated','session_completed',['Student']),('student_log_updated','session_log_updated',['Navigator']),('admin_log_updated','session_log_updated',['Student','Navigator'])]:
            self.queue.reset_mock()
            events.session_event(doc,action)
            self.assertEqual([c.args[0] for c in self.queue.call_args_list],[event]*len(roles))
            self.assertEqual([c.args[2] for c in self.queue.call_args_list],roles)
        self.queue.reset_mock()
        doc.status='In Progress'
        events.session_event(doc,'navigator_status')
        self.queue.assert_not_called()

    def test_session_response_status_events(self):
        doc = frappe._dict(
            student='S', navigator='N', session_date='2026-10-01',
            session_mode='Online', status='Confirmed',
        )
        events.session_event(doc, 'student_response')
        self.assertEqual(self.queue.call_args.args[:4], ('session_confirmed', doc, 'Navigator', 'N'))
        self.queue.reset_mock()
        doc.status = 'Cancelled'
        events.session_event(doc, 'navigator_response')
        self.assertEqual(self.queue.call_args.args[:4], ('session_cancelled', doc, 'Student', 'S'))

    def test_reminder_both_parties_and_occurrence(self):
        doc=frappe._dict(name='X',student='S',navigator='N',session_date='2026-10-01',session_mode='Online')
        with patch.object(frappe,'get_doc',return_value=doc):
            events.session_reminder(doc,'24 hours')
        self.assertEqual([c.args[2] for c in self.queue.call_args_list],['Student','Navigator'])
        self.assertEqual(self.queue.call_args.kwargs['occurrence'],'24 hours')


class AdditionalContracts(Base):
    def test_account_payload_no_password(self):
        for event in ['student_account','parent_account','navigator_account','account_setup']:
            row=frappe._dict(event=event,recipient_role='Student')
            source=frappe._dict(doctype='Student',password='must-never-leave')
            with patch.object(wa,'recipient_context',return_value=('Student','9876543210','Student')), patch.object(frappe.utils,'get_url',side_effect=lambda path: 'https://test.local'+path):
                phone,params=wa.build_payload(row,source)
                self.assertEqual(params[-1],'https://test.local/jcnp-login')
                self.assertNotIn('must-never-leave',str(params))

    def test_retry_blocks_uncertain_or_accepted(self):
        for status in ['Accepted','Unknown','Sending','Queued']:
            with patch.object(wa,'require_admin'), patch.object(frappe,'get_doc',return_value=frappe._dict(status=status)), patch.object(frappe,'throw',side_effect=ValueError):
                with self.assertRaises(ValueError):
                    wa.retry('D')

    def test_retry_preserves_identity(self):
        row=MagicMock(status='Failed',event='navigator_assignment',template='approved-template')
        row.name='D'
        with patch.object(wa,'require_admin'), patch.object(frappe,'get_doc',return_value=row):
            self.assertEqual(wa.retry('D'),{'status':'Queued'})
            self.assertEqual(row.template,'approved-template')
            self.db.sql.assert_called_once()
            self.db.after_commit.add.assert_called_once()

    def test_retry_rejects_changed_mapping(self):
        row=frappe._dict(status='Failed',event='navigator_assignment',template='old-template')
        with patch.object(wa,'require_admin'), patch.object(frappe,'get_doc',return_value=row), patch.object(frappe,'throw',side_effect=ValueError):
            with self.assertRaises(ValueError):
                wa.retry('D')


class ContractTests(unittest.TestCase):
    def test_settings_no_credentials_and_admin_access(self):
        path=Path(__file__).resolve().parents[1]/'jcnp_management/doctype/jcnp_settings/jcnp_settings.json'
        schema=json.loads(path.read_text())
        fields={f['fieldname'] for f in schema['fields']}
        for name in ['whatsapp_access_token','whatsapp_phone_number_id','whatsapp_api_version','whatsapp_waba_id','whatsapp_app_id']:
            self.assertNotIn(name,fields)
        for event,(field,_,_) in wa.EVENTS.items():
            self.assertIn(field,fields)
            self.assertIn('wa_template_'+event,fields)
        self.assertTrue(next(p for p in schema['permissions'] if p['role']=='JCNP Admin')['write'])

    def test_whatsapp_checkboxes_default_off(self):
        path=Path(__file__).resolve().parents[1]/'jcnp_management/doctype/jcnp_settings/jcnp_settings.json'
        schema=json.loads(path.read_text())
        fields={field['fieldname']: field for field in schema['fields']}
        self.assertEqual(fields['whatsapp_enabled'].get('default'), '0')
        for switch, _, _ in wa.EVENTS.values():
            self.assertEqual(fields[switch].get('default'), '0')

    def test_no_direct_transport(self):
        source=Path(wa.__file__).read_text()
        for value in ['graph.facebook.com','requests.post','requests.get','get_password(']:
            self.assertNotIn(value,source)

    def test_actual_phone_resolution(self):
        for role,(doctype,name,phone) in wa.PROFILE_FIELDS.items():
            profile=frappe._dict({name: 'Recipient',phone:'+919876543210'})
            with patch.object(frappe,'db',MagicMock(exists=MagicMock(return_value=True))), patch.object(frappe,'get_doc',return_value=profile) as get_doc:
                result=wa.recipient_context(frappe._dict(recipient_role=role,recipient_document='P',event='navigator_assignment'),frappe._dict(doctype='Navigator Assignment'))
                self.assertEqual(result[1],'+919876543210')
                get_doc.assert_called_once_with(doctype,'P')

    def test_registration_uses_actual_names_and_phone_fields(self):
        registration = frappe._dict(
            doctype='Interest Registration', first_name='Student', last_name='Surname',
            mobile_no='+919972593235', parent_first_name='Parent', parent_last_name='Surname',
            parent_mobile_no='+918788650743',
        )
        student = wa.recipient_context(
            frappe._dict(event='registration', recipient_role='Student'), registration
        )
        parent = wa.recipient_context(
            frappe._dict(event='registration', recipient_role='Parent'), registration
        )
        self.assertEqual(student, ('Student Surname', '+919972593235', 'Student Surname'))
        self.assertEqual(parent, ('Parent Surname', '+918788650743', 'Student Surname'))

    def test_consent_request_uses_parent_registration_contact(self):
        registration = frappe._dict(
            first_name='Student', last_name='Surname',
            parent_first_name='Parent', parent_last_name='Surname',
            parent_mobile_no='+918788650743',
        )
        row = frappe._dict(event='consent_request', recipient_role='Parent')
        source = frappe._dict(doctype='Guardian Consent', interest_registration='R')
        with patch.object(frappe, 'get_doc', return_value=registration) as get_doc:
            context = wa.recipient_context(row, source)
        self.assertEqual(context, ('Parent Surname', '+918788650743', 'Student Surname'))
        get_doc.assert_called_once_with('Interest Registration', 'R')

    def test_template_shape_and_approval(self):
        template=frappe._dict(status='APPROVED',whatsapp_account=wa.ACCOUNT,language_code='en',actual_name='template',sample_values='a,b,c,d',template='Hello {{1}} {{2}} {{3}} {{4}}',buttons=[])
        with patch.object(frappe,'db',MagicMock(exists=MagicMock(return_value=True))), patch.object(frappe,'get_doc',return_value=template):
            self.assertIs(wa.validate_template('T',wa.ACCOUNT),template)
            template.status='PENDING'
            with self.assertRaises(ValueError):
                wa.validate_template('T',wa.ACCOUNT)
            template.status='APPROVED'
            template.whatsapp_account='Another Account'
            with self.assertRaises(ValueError):
                wa.validate_template('T',wa.ACCOUNT)
