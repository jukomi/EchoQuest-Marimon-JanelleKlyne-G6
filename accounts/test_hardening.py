import datetime
from decimal import Decimal
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import User, ActivityType, EmissionFactor, HabitLog, CommunityQuest, QuestParticipant, Badge, UserBadge


class QuestLoggerHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            email='hardening_student@cit.edu',
            password='StudentPass123!',
            full_name='Maria Santos',
            display_name='MariaEco',
            school='CIT-U',
            role=User.Role.STUDENT,
        )
        cls.other_student = User.objects.create_user(
            email='hardening_other@cit.edu',
            password='StudentPass123!',
            full_name='Juan Luna',
            display_name='JuanEco',
            school='CIT-U',
            role=User.Role.STUDENT,
        )
        cls.admin = User.objects.create_superuser(
            email='hardening_admin@echoquest.ph',
            password='AdminPass123!',
            full_name='Admin User',
            display_name='Admin',
            school='CIT-U',
        )
        cls.sachet = ActivityType.objects.create(
            code='SACHET_AVOIDED',
            name='Single-use Sachet Avoided',
            category=ActivityType.Category.SACHET,
            unit=ActivityType.Unit.PIECE,
            max_quantity_per_log=Decimal('50.00'),
            max_quantity_per_day=Decimal('100.00'),
        )
        cls.jeepney = ActivityType.objects.create(
            code='JEEPNEY',
            name='Traditional / Modern Jeepney',
            category=ActivityType.Category.TRANSPORT,
            unit=ActivityType.Unit.KM,
            max_quantity_per_log=Decimal('50.00'),
            max_quantity_per_day=Decimal('100.00'),
        )
        cls.sachet_factor = EmissionFactor.objects.create(
            activity_type=cls.sachet,
            co2_saved_per_unit_kg=Decimal('0.01500'),
            plastic_saved_per_unit_g=Decimal('2.500'),
            source_reference='GAIA 2019',
            effective_from=datetime.date(2026, 1, 1),
        )
        cls.jeepney_factor = EmissionFactor.objects.create(
            activity_type=cls.jeepney,
            co2_saved_per_unit_kg=Decimal('0.09200'),
            plastic_saved_per_unit_g=Decimal('0.000'),
            source_reference='DOTr 2022',
            effective_from=datetime.date(2026, 1, 1),
        )

    def _create_log(self, user, activity=None, factor=None, quantity=Decimal('5.00'), log_date=None):
        activity = activity or self.sachet
        factor = factor or self.sachet_factor
        log_date = log_date or timezone.localdate()
        return HabitLog.objects.create(
            user=user,
            activity_type=activity,
            factor=factor,
            quantity=quantity,
            log_date=log_date,
            co2_saved_kg=round(quantity * factor.co2_saved_per_unit_kg, 3),
            plastic_saved_g=round(quantity * factor.plastic_saved_per_unit_g, 3),
        )

    # 1. Valid input (transport decimal km)
    def test_create_habit_log_valid_transport(self):
        self.client.force_login(self.student)
        today = timezone.localdate()
        response = self.client.post(reverse('log_create'), {
            'activity_type': self.jeepney.pk,
            'quantity': '12.50',
            'log_date': today.isoformat(),
            'notes': 'Took 10F jeepney to CIT-U',
        })
        self.assertRedirects(response, reverse('log_list'))
        log = HabitLog.objects.get(user=self.student, activity_type=self.jeepney)
        self.assertEqual(log.co2_saved_kg, Decimal('1.150'))
        self.assertEqual(log.plastic_saved_g, Decimal('0.000'))

    # 2. Invalid input: exceeds single log max limit (BR-11)
    def test_create_habit_log_exceeds_per_log_limit(self):
        self.client.force_login(self.student)
        today = timezone.localdate()
        response = self.client.post(reverse('log_create'), {
            'activity_type': self.sachet.pk,
            'quantity': '75',
            'log_date': today.isoformat(),
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('quantity', response.context['form'].errors)
        self.assertEqual(HabitLog.objects.count(), 0)

    # 3. Invalid input: exceeds daily cap across multiple logs (BR-12)
    def test_create_habit_log_exceeds_daily_limit(self):
        today = timezone.localdate()
        self._create_log(self.student, quantity=Decimal('50.00'), log_date=today)
        self._create_log(self.student, quantity=Decimal('40.00'), log_date=today)

        self.client.force_login(self.student)
        response = self.client.post(reverse('log_create'), {
            'activity_type': self.sachet.pk,
            'quantity': '20',
            'log_date': today.isoformat(),
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertEqual(HabitLog.objects.filter(user=self.student).count(), 2)

    # 4. Invalid input: future log date rejected (BR-13)
    def test_create_habit_log_future_date_rejected(self):
        self.client.force_login(self.student)
        tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        response = self.client.post(reverse('log_create'), {
            'activity_type': self.sachet.pk,
            'quantity': '5',
            'log_date': tomorrow.isoformat(),
        })
        self.assertEqual(response.status_code, 200)
        self.assertFormError(response.context['form'], 'log_date', 'Log date cannot be in the future.')

    # 5. Invalid input: date older than 7 days rejected (BR-13)
    def test_create_habit_log_older_than_7_days_rejected(self):
        self.client.force_login(self.student)
        old_date = timezone.localdate() - datetime.timedelta(days=10)
        response = self.client.post(reverse('log_create'), {
            'activity_type': self.sachet.pk,
            'quantity': '5',
            'log_date': old_date.isoformat(),
        })
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context['form'],
            'log_date',
            'Logs can only be recorded for dates within the last 7 days.',
        )

    # 6. Invalid input: non-JPG/PNG proof image rejected (BR-15 / ISS-01)
    def test_create_habit_log_invalid_proof_image_rejected(self):
        self.client.force_login(self.student)
        today = timezone.localdate()
        bad_file = SimpleUploadedFile('malware.txt', b'not an image', content_type='text/plain')
        response = self.client.post(reverse('log_create'), {
            'activity_type': self.sachet.pk,
            'quantity': '3',
            'log_date': today.isoformat(),
            'proof_image': bad_file,
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('proof_image', response.context['form'].errors)
        self.assertEqual(HabitLog.objects.count(), 0)

    # 7. Missing emission factor returns form validation error cleanly (BR-17)
    def test_create_habit_log_missing_emission_factor_rejected(self):
        no_factor_activity = ActivityType.objects.create(
            code='NO_FACTOR_BUS',
            name='Unconfigured Bus',
            category=ActivityType.Category.TRANSPORT,
            unit=ActivityType.Unit.KM,
            max_quantity_per_log=Decimal('50.00'),
            max_quantity_per_day=Decimal('100.00'),
        )
        self.client.force_login(self.student)
        today = timezone.localdate()
        response = self.client.post(reverse('log_create'), {
            'activity_type': no_factor_activity.pk,
            'quantity': '5',
            'log_date': today.isoformat(),
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertEqual(HabitLog.objects.count(), 0)

    # 8. Login required on all Quest Logger views
    def test_quest_logger_views_require_login(self):
        log = self._create_log(self.student)
        urls = [
            reverse('log_list'),
            reverse('log_create'),
            reverse('log_detail', args=[log.pk]),
            reverse('log_update', args=[log.pk]),
            reverse('log_delete', args=[log.pk]),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse('login'), response.url)

    # 9. Role check in view: ADMIN blocked (403) from student log creation (BR-07)
    def test_admin_blocked_from_student_quest_logger_create(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('log_create'))
        self.assertEqual(response.status_code, 403)

    # 10. Role check in view: STUDENT blocked (403) from admin dashboard (BR-07)
    def test_student_blocked_from_admin_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(response.status_code, 403)

    # 11. Blocked access to another user's record: view (403) (BR-14)
    def test_cannot_view_other_users_habit_log(self):
        other_log = self._create_log(self.other_student)
        self.client.force_login(self.student)
        response = self.client.get(reverse('log_detail', args=[other_log.pk]))
        self.assertEqual(response.status_code, 403)

    # 12. Blocked access to another user's record: delete (403) (BR-14)
    def test_cannot_delete_other_users_habit_log(self):
        other_log = self._create_log(self.other_student)
        self.client.force_login(self.student)
        response = self.client.post(reverse('log_delete', args=[other_log.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(HabitLog.objects.filter(pk=other_log.pk).exists())

    # 13. Delete asks confirmation on GET and only deletes on POST
    def test_delete_requires_post_and_asks_confirmation(self):
        log = self._create_log(self.student)
        self.client.force_login(self.student)

        get_resp = self.client.get(reverse('log_delete', args=[log.pk]))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, 'Confirm Deletion')
        self.assertTrue(HabitLog.objects.filter(pk=log.pk).exists())

        post_resp = self.client.post(reverse('log_delete', args=[log.pk]))
        self.assertRedirects(post_resp, reverse('log_list'))
        self.assertFalse(HabitLog.objects.filter(pk=log.pk).exists())

    # 14. Invalid log ID returns 404 via get_object_or_404 (no 500 crash)
    @override_settings(DEBUG=False)
    def test_invalid_log_id_returns_custom_404(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('log_detail', args=[999999]))
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Page Not Found', status_code=404)

    # 15. Database CheckConstraint rejects quantity <= 0 (BR-10)
    def test_database_check_constraint_rejects_non_positive_quantity(self):
        with self.assertRaises(IntegrityError):
            HabitLog.objects.create(
                user=self.student,
                activity_type=self.sachet,
                factor=self.sachet_factor,
                quantity=Decimal('0.00'),
                log_date=timezone.localdate(),
            )

    # 16. Standard PD1 features (profile view & edit) still work
    def test_standard_profile_view_and_edit(self):
        self.client.force_login(self.student)
        get_resp = self.client.get(reverse('profile'))
        self.assertEqual(get_resp.status_code, 200)
        post_resp = self.client.post(reverse('profile_edit'), {
            'full_name': 'Maria Clara Santos',
            'display_name': 'MariaEco2',
            'school': 'CIT-U',
            'show_on_leaderboard': 'on',
        })
        self.assertRedirects(post_resp, reverse('profile'))
        self.student.refresh_from_db()
        self.assertEqual(self.student.display_name, 'MariaEco2')

    # 17. Change password requires login, validates current & new password, keeps session
    def test_password_change_flow(self):
        anon_resp = self.client.get(reverse('password_change'))
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn(reverse('login'), anon_resp.url)

        self.client.force_login(self.student)
        bad_resp = self.client.post(reverse('password_change'), {
            'old_password': 'WrongPassword1!',
            'new_password1': 'NewPass123!',
            'new_password2': 'NewPass123!',
        })
        self.assertEqual(bad_resp.status_code, 200)
        self.assertIn('old_password', bad_resp.context['form'].errors)

        ok_resp = self.client.post(reverse('password_change'), {
            'old_password': 'StudentPass123!',
            'new_password1': 'NewSecurePass99!',
            'new_password2': 'NewSecurePass99!',
        })
        self.assertRedirects(ok_resp, reverse('profile'))
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password('NewSecurePass99!'))

    # 18. F-05 Dashboard date-range filter (7d / 30d / all)
    def test_dashboard_date_range_filter(self):
        self.client.force_login(self.student)
        self._create_log(self.student, quantity=Decimal('4.00'))
        for r in ('7d', '30d', 'all'):
            resp = self.client.get(reverse('student_dashboard') + f'?range={r}')
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.context['range_param'], r)

    # 19. F-06 Bayanihan Quests join & live progress (BR-24 to BR-29)
    def test_bayanihan_quest_join_and_progress(self):
        today = timezone.localdate()
        quest = CommunityQuest.objects.create(
            created_by=self.admin,
            title='Campus Sachet Sprint',
            target_metric=CommunityQuest.Metric.PLASTIC_G,
            target_value=Decimal('50.00'),
            start_date=today - datetime.timedelta(days=1),
            end_date=today + datetime.timedelta(days=5),
            status=CommunityQuest.Status.ACTIVE,
        )
        self.client.force_login(self.student)
        resp = self.client.post(reverse('quest_join', args=[quest.pk]))
        self.assertRedirects(resp, reverse('quests_list'))
        self.assertTrue(QuestParticipant.objects.filter(quest=quest, user=self.student).exists())
        self._create_log(self.student, quantity=Decimal('10.00'), log_date=today)
        total, pct = quest.compute_progress()
        self.assertEqual(total, Decimal('25.000'))
        self.assertEqual(pct, 50)

    # 20. F-07 Automatic badge awarding & retention after log deletion (BR-30, BR-31)
    def test_badge_auto_award_and_retained_on_delete(self):
        badge = Badge.objects.create(
            code='FIRST_TEST',
            name='First Step',
            description='First habit logged',
            criteria_type=Badge.CriteriaType.LOG_COUNT,
            criteria_threshold=Decimal('1.00'),
        )
        self.client.force_login(self.student)
        today = timezone.localdate()
        self.client.post(reverse('log_create'), {
            'activity_type': self.sachet.pk,
            'quantity': '4',
            'log_date': today.isoformat(),
        })
        self.assertTrue(UserBadge.objects.filter(user=self.student, badge=badge).exists())
        # BR-31: Deleting the log must NOT remove the earned badge
        log = HabitLog.objects.get(user=self.student)
        self.client.post(reverse('log_delete', args=[log.pk]))
        self.assertTrue(UserBadge.objects.filter(user=self.student, badge=badge).exists())

    # 21. F-08 Leaderboard privacy & shared rank on ties (BR-33, BR-34)
    def test_leaderboard_privacy_and_display_names_only(self):
        self.client.force_login(self.student)
        resp = self.client.get(reverse('leaderboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.student.display_name)
        self.assertNotContains(resp, self.student.email)
