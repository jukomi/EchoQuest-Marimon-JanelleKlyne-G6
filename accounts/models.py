from decimal import Decimal
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError('Email is required')
        user = self.model(email=email.lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault('role', 'ADMIN')
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        STUDENT = 'STUDENT', 'Student'
        ADMIN = 'ADMIN', 'Administrator'

    full_name = models.CharField(max_length=100)
    display_name = models.CharField(max_length=50)
    email = models.EmailField(max_length=255, unique=True)
    school = models.CharField(max_length=100)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)
    profile_photo = models.ImageField(upload_to='profiles/', null=True, blank=True)
    show_on_leaderboard = models.BooleanField(default=True)
    failed_login_count = models.PositiveIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name', 'display_name', 'school']

    objects = UserManager()

    def __str__(self):
        return self.display_name


class ActivityType(models.Model):
    class Category(models.TextChoices):
        SACHET = 'SACHET', 'Sachet Plastic'
        TRANSPORT = 'TRANSPORT', 'Public Transport'

    class Unit(models.TextChoices):
        PIECE = 'PIECE', 'Piece'
        KM = 'KM', 'Kilometre'

    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    category = models.CharField(max_length=20, choices=Category.choices)
    unit = models.CharField(max_length=10, choices=Unit.choices)
    max_quantity_per_log = models.DecimalField(
        max_digits=7, decimal_places=2, default=Decimal('50.00'),
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    max_quantity_per_day = models.DecimalField(
        max_digits=7, decimal_places=2, default=Decimal('100.00'),
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    description = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            # BR-11: max per log must be > 0
            models.CheckConstraint(
                condition=Q(max_quantity_per_log__gt=0),
                name='activity_max_per_log_gt_zero',
            ),
            # BR-12: max per day must be >= max per log
            models.CheckConstraint(
                condition=Q(max_quantity_per_day__gte=F('max_quantity_per_log')),
                name='activity_max_per_day_gte_per_log',
            ),
            # BR-16: sachet uses PIECE, transport uses KM
            models.CheckConstraint(
                condition=(
                    Q(category='SACHET', unit='PIECE') |
                    Q(category='TRANSPORT', unit='KM')
                ),
                name='activity_category_unit_match',
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_unit_display()})"


class EmissionFactor(models.Model):
    # BR-22: PROTECT prevents deleting an activity type referenced by factors
    activity_type = models.ForeignKey(ActivityType, on_delete=models.PROTECT, related_name='emission_factors')
    co2_saved_per_unit_kg = models.DecimalField(
        max_digits=10, decimal_places=5, default=Decimal('0.00000'),
        validators=[MinValueValidator(Decimal('0'))],
    )
    plastic_saved_per_unit_g = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal('0.000'),
        validators=[MinValueValidator(Decimal('0'))],
    )
    source_reference = models.CharField(max_length=255)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            # BR-20: CO2 and plastic factor values cannot be negative; at least one > 0
            models.CheckConstraint(
                condition=Q(co2_saved_per_unit_kg__gte=0),
                name='factor_co2_gte_zero',
            ),
            models.CheckConstraint(
                condition=Q(plastic_saved_per_unit_g__gte=0),
                name='factor_plastic_gte_zero',
            ),
            models.CheckConstraint(
                condition=Q(co2_saved_per_unit_kg__gt=0) | Q(plastic_saved_per_unit_g__gt=0),
                name='factor_at_least_one_positive',
            ),
            # BR-19: effective_to (if set) must be >= effective_from
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True) | Q(effective_to__gte=F('effective_from')),
                name='factor_effective_range_valid',
            ),
        ]

    def __str__(self):
        return f"{self.activity_type.name} Factor (From {self.effective_from})"


class HabitLog(models.Model):
    # BR-09 & BR-22: every log belongs to one student and references active activity/factor (PROTECT)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='habit_logs')
    activity_type = models.ForeignKey(ActivityType, on_delete=models.PROTECT, related_name='logs')
    factor = models.ForeignKey(EmissionFactor, on_delete=models.PROTECT, related_name='logs')
    quantity = models.DecimalField(
        max_digits=7, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    log_date = models.DateField()
    notes = models.CharField(max_length=255, blank=True, null=True)
    proof_image = models.ImageField(upload_to='proofs/', blank=True, null=True)
    co2_saved_kg = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal('0.000'),
        validators=[MinValueValidator(Decimal('0'))],
    )
    plastic_saved_g = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal('0.000'),
        validators=[MinValueValidator(Decimal('0'))],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-log_date', '-created_at']
        indexes = [
            models.Index(fields=['user', 'log_date', 'activity_type']),
        ]
        constraints = [
            # BR-10: quantity must be > 0
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name='habitlog_quantity_gt_zero',
            ),
            # BR-17: computed savings cannot be negative
            models.CheckConstraint(
                condition=Q(co2_saved_kg__gte=0),
                name='habitlog_co2_gte_zero',
            ),
            models.CheckConstraint(
                condition=Q(plastic_saved_g__gte=0),
                name='habitlog_plastic_gte_zero',
            ),
        ]

    def __str__(self):
        return f"{self.user.display_name} - {self.activity_type.name} ({self.quantity} {self.activity_type.unit}) on {self.log_date}"


class CommunityQuest(models.Model):
    class Metric(models.TextChoices):
        PLASTIC_G = 'PLASTIC_G', 'Plastic Saved (g)'
        CO2_KG = 'CO2_KG', 'CO₂ Reduced (kg)'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        ACTIVE = 'ACTIVE', 'Active'
        COMPLETED = 'COMPLETED', 'Completed'
        EXPIRED = 'EXPIRED', 'Expired'

    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='created_quests')
    reward_badge = models.ForeignKey('Badge', on_delete=models.SET_NULL, null=True, blank=True, related_name='rewarded_quests')
    title = models.CharField(max_length=100)
    description = models.CharField(max_length=500, blank=True, null=True)
    target_metric = models.CharField(max_length=20, choices=Metric.choices, default=Metric.PLASTIC_G)
    target_value = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.ACTIVE)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', '-created_at']
        constraints = [
            # BR-23: target_value > 0 and end_date >= start_date
            models.CheckConstraint(
                condition=Q(target_value__gt=0),
                name='quest_target_value_gt_zero',
            ),
            models.CheckConstraint(
                condition=Q(end_date__gte=F('start_date')),
                name='quest_end_date_gte_start_date',
            ),
        ]

    def __str__(self):
        return self.title

    def compute_progress(self):
        """BR-25 & BR-26: Live sum of qualifying logs from participants; never stored."""
        from django.db.models import Sum
        from django.utils import timezone

        field = 'plastic_saved_g' if self.target_metric == self.Metric.PLASTIC_G else 'co2_saved_kg'
        total = Decimal('0')
        for part in self.participants.select_related('user'):
            effective_start = max(self.start_date, timezone.localdate(part.joined_at))
            agg = HabitLog.objects.filter(
                user=part.user,
                log_date__gte=effective_start,
                log_date__lte=self.end_date,
            ).aggregate(s=Sum(field))['s'] or Decimal('0')
            total += agg

        # BR-27 & BR-28: lifecycle status transition
        today = timezone.localdate()
        if self.status == self.Status.ACTIVE:
            if total >= self.target_value and today <= self.end_date:
                self.status = self.Status.COMPLETED
                self.completed_at = timezone.now()
                self.save(update_fields=['status', 'completed_at', 'updated_at'])
                # BR-32: award reward badge to every participant with >= 1 qualifying log
                if self.reward_badge_id and self.reward_badge.is_active:
                    for part in self.participants.select_related('user'):
                        eff_start = max(self.start_date, timezone.localdate(part.joined_at))
                        if HabitLog.objects.filter(
                            user=part.user, log_date__gte=eff_start, log_date__lte=self.end_date
                        ).exists():
                            UserBadge.objects.get_or_create(user=part.user, badge=self.reward_badge)
            elif today > self.end_date:
                self.status = self.Status.EXPIRED
                self.save(update_fields=['status', 'updated_at'])

        # BR-29: progress bar displays at most 100%
        if self.target_value > 0:
            raw_pct = float((total / self.target_value) * 100)
            pct = min(100.0, round(raw_pct, 1))
        else:
            pct = 0.0
        return total, pct


class QuestParticipant(models.Model):
    quest = models.ForeignKey(CommunityQuest, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='quest_participations')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # BR-24: a student may join a quest only once
            models.UniqueConstraint(fields=['quest', 'user'], name='unique_quest_participant'),
        ]

    def __str__(self):
        return f"{self.user.display_name} -> {self.quest.title}"


class Badge(models.Model):
    class CriteriaType(models.TextChoices):
        LOG_COUNT = 'LOG_COUNT', 'Log Count'
        PLASTIC_TOTAL_G = 'PLASTIC_TOTAL_G', 'Total Plastic Saved (g)'
        CO2_TOTAL_KG = 'CO2_TOTAL_KG', 'Total CO₂ Reduced (kg)'
        STREAK_DAYS = 'STREAK_DAYS', 'Consecutive Days Streak'
        QUEST_COMPLETION = 'QUEST_COMPLETION', 'Quest Completion'

    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=60)
    description = models.CharField(max_length=255)
    icon = models.CharField(max_length=50, default='bi-award')
    criteria_type = models.CharField(max_length=25, choices=CriteriaType.choices)
    criteria_threshold = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['criteria_type', 'criteria_threshold', 'name']
        constraints = [
            models.CheckConstraint(
                condition=Q(criteria_threshold__isnull=True) | Q(criteria_threshold__gt=0),
                name='badge_threshold_gt_zero',
            ),
        ]

    def __str__(self):
        return self.name


class UserBadge(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='earned_badges')
    badge = models.ForeignKey(Badge, on_delete=models.PROTECT, related_name='awards')
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-awarded_at']
        constraints = [
            # BR-30: a user can receive a given badge only once
            models.UniqueConstraint(fields=['user', 'badge'], name='unique_user_badge'),
        ]

    def __str__(self):
        return f"{self.user.display_name} - {self.badge.name}"
