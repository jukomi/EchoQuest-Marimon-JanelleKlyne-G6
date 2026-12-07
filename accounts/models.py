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
