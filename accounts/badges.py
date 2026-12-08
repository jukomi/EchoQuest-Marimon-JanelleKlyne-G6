from datetime import timedelta
from decimal import Decimal
from django.db.models import Sum
from .models import Badge, UserBadge, HabitLog


def _compute_longest_streak(user):
    dates = sorted(set(HabitLog.objects.filter(user=user).values_list('log_date', flat=True)))
    if not dates:
        return 0
    longest = 1
    current = 1
    for i in range(1, len(dates)):
        if dates[i] == dates[i - 1] + timedelta(days=1):
            current += 1
            if current > longest:
                longest = current
        else:
            current = 1
    return longest


def evaluate_badges_for_user(user):
    """BR-30 & BR-31: Automatically award active milestone badges; never remove earned badges."""
    existing_ids = set(UserBadge.objects.filter(user=user).values_list('badge_id', flat=True))
    candidates = Badge.objects.filter(is_active=True).exclude(
        criteria_type=Badge.CriteriaType.QUEST_COMPLETION
    ).exclude(id__in=existing_ids)

    if not candidates.exists():
        return []

    logs = HabitLog.objects.filter(user=user)
    log_count = Decimal(logs.count())
    agg = logs.aggregate(
        plastic=Sum('plastic_saved_g'),
        co2=Sum('co2_saved_kg'),
    )
    total_plastic = agg['plastic'] or Decimal('0')
    total_co2 = agg['co2'] or Decimal('0')
    streak = None

    newly_awarded = []
    for badge in candidates:
        threshold = badge.criteria_threshold or Decimal('0')
        earned = False
        if badge.criteria_type == Badge.CriteriaType.LOG_COUNT and log_count >= threshold:
            earned = True
        elif badge.criteria_type == Badge.CriteriaType.PLASTIC_TOTAL_G and total_plastic >= threshold:
            earned = True
        elif badge.criteria_type == Badge.CriteriaType.CO2_TOTAL_KG and total_co2 >= threshold:
            earned = True
        elif badge.criteria_type == Badge.CriteriaType.STREAK_DAYS:
            if streak is None:
                streak = Decimal(_compute_longest_streak(user))
            if streak >= threshold:
                earned = True

        if earned:
            _, created = UserBadge.objects.get_or_create(user=user, badge=badge)
            if created:
                newly_awarded.append(badge)

    return newly_awarded
