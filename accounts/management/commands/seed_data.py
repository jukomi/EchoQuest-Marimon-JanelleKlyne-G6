import datetime
from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import User, ActivityType, EmissionFactor, CommunityQuest, Badge


class Command(BaseCommand):
    help = 'Seeds initial Activity Types and Philippine Emission Factors'

    def handle(self, *args, **options):
        activities = [
            {
                'code': 'SACHET_AVOIDED',
                'name': 'Single-use Sachet Avoided',
                'category': ActivityType.Category.SACHET,
                'unit': ActivityType.Unit.PIECE,
                'max_quantity_per_log': 50.0,
                'max_quantity_per_day': 100.0,
                'description': 'Brought reusable containers or bought in bulk instead of single-use tingi sachets.',
                'factor': {
                    'co2_saved_per_unit_kg': 0.01500,
                    'plastic_saved_per_unit_g': 2.500,
                    'source_reference': 'GAIA Philippines Waste Assessment and Brand Audit (2019) & UNEP LCA',
                }
            },
            {
                'code': 'JEEPNEY',
                'name': 'Traditional / Modern Jeepney',
                'category': ActivityType.Category.TRANSPORT,
                'unit': ActivityType.Unit.KM,
                'max_quantity_per_log': 50.0,
                'max_quantity_per_day': 100.0,
                'description': 'Commuted by public jeepney instead of private vehicle/ride-hail.',
                'factor': {
                    'co2_saved_per_unit_kg': 0.09200,
                    'plastic_saved_per_unit_g': 0.0,
                    'source_reference': 'DOTr Clean Air Asia Philippine Transport Emissions Baseline (2022)',
                }
            },
            {
                'code': 'TRICYCLE',
                'name': 'Public Tricycle (Shared)',
                'category': ActivityType.Category.TRANSPORT,
                'unit': ActivityType.Unit.KM,
                'max_quantity_per_log': 20.0,
                'max_quantity_per_day': 50.0,
                'description': 'Shared tricycle trip for short-distance neighborhood/campus commute.',
                'factor': {
                    'co2_saved_per_unit_kg': 0.04500,
                    'plastic_saved_per_unit_g': 0.0,
                    'source_reference': 'Clean Air Asia & UP NCTS Tricycle Emission Study',
                }
            },
            {
                'code': 'BUS',
                'name': 'City / Provincial Bus',
                'category': ActivityType.Category.TRANSPORT,
                'unit': ActivityType.Unit.KM,
                'max_quantity_per_log': 100.0,
                'max_quantity_per_day': 200.0,
                'description': 'High-capacity bus commute along major thoroughfares.',
                'factor': {
                    'co2_saved_per_unit_kg': 0.10500,
                    'plastic_saved_per_unit_g': 0.0,
                    'source_reference': 'DENR EMB National Greenhouse Gas Inventory Guidebook',
                }
            },
            {
                'code': 'BRT',
                'name': 'Cebu BRT (Bus Rapid Transit)',
                'category': ActivityType.Category.TRANSPORT,
                'unit': ActivityType.Unit.KM,
                'max_quantity_per_log': 100.0,
                'max_quantity_per_day': 200.0,
                'description': 'Dedicated-lane Cebu Bus Rapid Transit commute avoiding private car congestion.',
                'factor': {
                    'co2_saved_per_unit_kg': 0.11500,
                    'plastic_saved_per_unit_g': 0.0,
                    'source_reference': 'DOTr Cebu Bus Rapid Transit (BRT) Clean Mobility Benchmark',
                }
            },
        ]

        today = datetime.date(2026, 1, 1)

        with transaction.atomic():
            for item in activities:
                factor_data = item.pop('factor')
                activity, created = ActivityType.objects.update_or_create(
                    code=item['code'],
                    defaults=item
                )
                EmissionFactor.objects.update_or_create(
                    activity_type=activity,
                    effective_from=today,
                    defaults={
                        'co2_saved_per_unit_kg': factor_data['co2_saved_per_unit_kg'],
                        'plastic_saved_per_unit_g': factor_data['plastic_saved_per_unit_g'],
                        'source_reference': factor_data['source_reference'],
                        'effective_to': None,
                    }
                )
                status_text = 'Created' if created else 'Updated'
                self.stdout.write(self.style.SUCCESS(f"{status_text} activity: {activity.name}"))

            # Seed milestone badges (F-07 / BR-30 to BR-32)
            badges_data = [
                {
                    'code': 'FIRST_LOG',
                    'name': 'First Step',
                    'description': 'Record your very first eco-habit in EchoQuest.',
                    'icon': 'bi-award',
                    'criteria_type': Badge.CriteriaType.LOG_COUNT,
                    'criteria_threshold': 1,
                },
                {
                    'code': 'SACHET_SAVER_50G',
                    'name': 'Sachet Saver',
                    'description': 'Avoid at least 50 grams of single-use sachet plastic.',
                    'icon': 'bi-recycle',
                    'criteria_type': Badge.CriteriaType.PLASTIC_TOTAL_G,
                    'criteria_threshold': 50,
                },
                {
                    'code': 'ECO_COMMUTER_1KG',
                    'name': 'Eco Commuter',
                    'description': 'Reduce at least 1 kg of CO2 through public transit.',
                    'icon': 'bi-bus-front',
                    'criteria_type': Badge.CriteriaType.CO2_TOTAL_KG,
                    'criteria_threshold': 1,
                },
                {
                    'code': 'STREAK_3_DAYS',
                    'name': '3-Day Streak',
                    'description': 'Log eco-habits for 3 consecutive days.',
                    'icon': 'bi-fire',
                    'criteria_type': Badge.CriteriaType.STREAK_DAYS,
                    'criteria_threshold': 3,
                },
                {
                    'code': 'BAYANIHAN_HERO',
                    'name': 'Bayanihan Hero',
                    'description': 'Contribute to a completed Bayanihan Community Quest.',
                    'icon': 'bi-flag',
                    'criteria_type': Badge.CriteriaType.QUEST_COMPLETION,
                    'criteria_threshold': None,
                },
            ]
            bayanihan_badge = None
            for b in badges_data:
                badge_obj, _ = Badge.objects.update_or_create(code=b['code'], defaults=b)
                if b['code'] == 'BAYANIHAN_HERO':
                    bayanihan_badge = badge_obj

            # Seed sample active Bayanihan Quests if an admin user exists
            admin_user = User.objects.filter(role=User.Role.ADMIN).first()
            if admin_user:
                quests = [
                    {
                        'title': 'CIT-U Sachet-Free Week',
                        'description': 'Collectively avoid 500 g of single-use plastic sachets across campus by bringing tumblers and buying in bulk.',
                        'target_metric': CommunityQuest.Metric.PLASTIC_G,
                        'target_value': 500.00,
                        'start_date': datetime.date(2026, 11, 1),
                        'end_date': datetime.date(2026, 12, 31),
                        'status': CommunityQuest.Status.ACTIVE,
                        'reward_badge': bayanihan_badge,
                    },
                    {
                        'title': 'Cebu Public Transit Challenge',
                        'description': 'Choose jeepneys, buses, and shared tricycles over private cars to cut 50 kg of CO2 together.',
                        'target_metric': CommunityQuest.Metric.CO2_KG,
                        'target_value': 50.00,
                        'start_date': datetime.date(2026, 11, 1),
                        'end_date': datetime.date(2026, 12, 31),
                        'status': CommunityQuest.Status.ACTIVE,
                        'reward_badge': bayanihan_badge,
                    },
                ]
                for q in quests:
                    CommunityQuest.objects.get_or_create(
                        title=q['title'],
                        defaults={**q, 'created_by': admin_user},
                    )
