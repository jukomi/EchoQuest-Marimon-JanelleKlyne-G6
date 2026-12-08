from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Sum, Count, Value, DecimalField
from django.db.models.functions import Coalesce
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .badges import evaluate_badges_for_user
from .decorators import role_required
from .forms import RegisterForm, ProfileForm, HabitLogForm, CustomPasswordChangeForm
from .models import User, HabitLog, CommunityQuest, QuestParticipant, UserBadge


def home(request):
    return redirect('dashboard_redirect' if request.user.is_authenticated else 'login')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
                messages.success(request, 'Account created! You can now log in.')
                return redirect('login')
            except IntegrityError:
                form.add_error('email', 'This email is already registered.')
        messages.error(request, 'Please fix the errors below.')
    return render(request, 'accounts/register.html', {'form': form})


@login_required
def dashboard_redirect(request):
    if request.user.role == User.Role.ADMIN:
        return redirect('admin_dashboard')
    return redirect('student_dashboard')


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    # BR-07: Only ADMIN can access administrator console
    all_logs = HabitLog.objects.select_related('user', 'activity_type')
    total_plastic = all_logs.aggregate(total=Sum('plastic_saved_g'))['total'] or 0
    total_co2 = all_logs.aggregate(total=Sum('co2_saved_kg'))['total'] or 0
    total_logs = all_logs.count()
    return render(request, 'accounts/admin_dashboard.html', {
        'total_users': User.objects.count(),
        'total_students': User.objects.filter(role=User.Role.STUDENT).count(),
        'inactive_users': User.objects.filter(is_active=False).count(),
        'recent_users': User.objects.order_by('-created_at')[:5],
        'total_logs': total_logs,
        'total_plastic': total_plastic,
        'total_co2': total_co2,
        'recent_logs': all_logs.order_by('-created_at')[:8],
    })


@role_required(User.Role.STUDENT)
def student_dashboard(request):
    # F-05 & BR-35: Personal totals + 2 Chart.js charts with date-range filter (7d / 30d / all)
    range_param = request.GET.get('range', '7d')
    if range_param not in ('7d', '30d', 'all'):
        range_param = '7d'

    all_user_logs = request.user.habit_logs.select_related('activity_type')
    today = timezone.localdate()
    if range_param == '7d':
        filtered_logs = all_user_logs.filter(log_date__gte=today - timedelta(days=6))
        days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    elif range_param == '30d':
        filtered_logs = all_user_logs.filter(log_date__gte=today - timedelta(days=29))
        days = [today - timedelta(days=i) for i in range(29, -1, -1)]
    else:
        filtered_logs = all_user_logs
        days = [today - timedelta(days=i) for i in range(6, -1, -1)]

    total_plastic = filtered_logs.aggregate(total=Sum('plastic_saved_g'))['total'] or 0
    total_co2 = filtered_logs.aggregate(total=Sum('co2_saved_kg'))['total'] or 0
    total_logs = filtered_logs.count()
    recent_logs = filtered_logs[:6]

    sachet_count = filtered_logs.filter(activity_type__category='SACHET').count()
    transport_count = filtered_logs.filter(activity_type__category='TRANSPORT').count()
    sachet_pct = int((sachet_count / total_logs) * 100) if total_logs > 0 else 0
    transport_pct = int((transport_count / total_logs) * 100) if total_logs > 0 else 0

    # Chart 1: Daily impact over selected date range
    chart_labels = [d.strftime('%b %d') if range_param == '30d' else d.strftime('%a') for d in days]
    chart_plastic = []
    chart_co2 = []
    for d in days:
        day_qs = filtered_logs.filter(log_date=d)
        chart_plastic.append(float(day_qs.aggregate(s=Sum('plastic_saved_g'))['s'] or 0))
        chart_co2.append(float(day_qs.aggregate(s=Sum('co2_saved_kg'))['s'] or 0))

    # Chart 2: Breakdown by Activity Type (Doughnut)
    by_activity = (
        filtered_logs.values('activity_type__name')
        .annotate(cnt=Count('id'))
        .order_by('-cnt')
    )
    activity_labels = [row['activity_type__name'] for row in by_activity]
    activity_counts = [row['cnt'] for row in by_activity]

    # Featured active Bayanihan Quest (prefer one the student joined)
    featured_quest = None
    joined_part = QuestParticipant.objects.filter(
        user=request.user, quest__status=CommunityQuest.Status.ACTIVE
    ).select_related('quest').first()
    q = joined_part.quest if joined_part else CommunityQuest.objects.filter(status=CommunityQuest.Status.ACTIVE).first()
    if q:
        cur, pct = q.compute_progress()
        featured_quest = {'quest': q, 'current': cur, 'pct': pct}

    return render(request, 'accounts/student_dashboard.html', {
        'range_param': range_param,
        'total_plastic': total_plastic,
        'total_co2': total_co2,
        'total_logs': total_logs,
        'recent_logs': recent_logs,
        'sachet_count': sachet_count,
        'transport_count': transport_count,
        'sachet_pct': sachet_pct,
        'transport_pct': transport_pct,
        'chart_labels': chart_labels,
        'chart_plastic': chart_plastic,
        'chart_co2': chart_co2,
        'activity_labels': activity_labels,
        'activity_counts': activity_counts,
        'featured_quest': featured_quest,
    })


@role_required(User.Role.STUDENT)
def log_list_view(request):
    # BR-14 & BR-35: Students only view their own habit logs
    user_logs = request.user.habit_logs.select_related('activity_type', 'factor')
    total_plastic = user_logs.aggregate(total=Sum('plastic_saved_g'))['total'] or 0
    total_co2 = user_logs.aggregate(total=Sum('co2_saved_kg'))['total'] or 0
    total_logs = user_logs.count()
    return render(request, 'accounts/log_list.html', {
        'logs': user_logs,
        'total_plastic': total_plastic,
        'total_co2': total_co2,
        'total_logs': total_logs,
    })


@role_required(User.Role.STUDENT)
def log_create_view(request):
    # BR-09 to BR-17: Only STUDENT role can create habit logs; atomic write + PRG redirect
    form = HabitLogForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == 'POST':
        with transaction.atomic():
            if form.is_valid():
                log = form.save()
                new_badges = evaluate_badges_for_user(request.user)
                messages.success(
                    request,
                    f"Logged {log.quantity} {log.activity_type.unit} of {log.activity_type.name}! Saved {log.plastic_saved_g}g plastic and reduced {log.co2_saved_kg}kg CO2."
                )
                for b in new_badges:
                    messages.success(request, f'Badge unlocked: {b.name}!')
                return redirect('log_list')
        messages.error(request, 'Please correct the errors in the form.')
    return render(request, 'accounts/log_form.html', {'form': form, 'is_edit': False})


@login_required
def log_detail_view(request, pk):
    # BR-14: Student can view only their own log; Admin may inspect any log; 403 otherwise
    log = get_object_or_404(HabitLog.objects.select_related('activity_type', 'factor', 'user'), pk=pk)
    if log.user != request.user and request.user.role != User.Role.ADMIN:
        raise PermissionDenied("You do not have permission to view this habit log.")
    can_edit = (log.user == request.user) and (log.log_date >= timezone.localdate() - timedelta(days=7))
    return render(request, 'accounts/log_detail.html', {'log': log, 'can_edit': can_edit})


@role_required(User.Role.STUDENT)
def log_update_view(request, pk):
    # BR-14 & BR-21: Student can edit only their own log within 7 days; POST only for mutation
    log = get_object_or_404(HabitLog, pk=pk)
    if log.user != request.user:
        raise PermissionDenied("You can only edit your own habit logs.")
    if log.log_date < timezone.localdate() - timedelta(days=7):
        messages.error(request, "Logs older than 7 days can no longer be edited.")
        return redirect('log_detail', pk=pk)

    form = HabitLogForm(request.POST or None, request.FILES or None, instance=log, user=request.user)
    if request.method == 'POST':
        with transaction.atomic():
            if form.is_valid():
                log = form.save()
                new_badges = evaluate_badges_for_user(request.user)
                messages.success(request, f"Updated log for {log.activity_type.name}. New savings: {log.plastic_saved_g}g plastic, {log.co2_saved_kg}kg CO2.")
                for b in new_badges:
                    messages.success(request, f'Badge unlocked: {b.name}!')
                return redirect('log_detail', pk=pk)
        messages.error(request, 'Please fix the errors below.')
    return render(request, 'accounts/log_form.html', {'form': form, 'is_edit': True, 'log': log})


@role_required(User.Role.STUDENT)
def log_delete_view(request, pk):
    # BR-14: Student can delete only their own log within 7 days; confirmation on GET, delete on POST
    log = get_object_or_404(HabitLog, pk=pk)
    if log.user != request.user:
        raise PermissionDenied("You can only delete your own habit logs.")
    if log.log_date < timezone.localdate() - timedelta(days=7):
        messages.error(request, "Logs older than 7 days can no longer be deleted.")
        return redirect('log_detail', pk=pk)

    if request.method == 'POST':
        with transaction.atomic():
            activity_name = log.activity_type.name
            log.delete()
        messages.success(request, f"Habit log for {activity_name} was deleted.")
        return redirect('log_list')
    return render(request, 'accounts/log_confirm_delete.html', {'log': log})


@login_required
def profile_view(request):
    user_logs = request.user.habit_logs.select_related('activity_type')
    total_logs = user_logs.count()
    sachet_logs_count = user_logs.filter(activity_type__category='SACHET').count()
    transport_logs_count = user_logs.filter(activity_type__category='TRANSPORT').count()
    total_plastic = user_logs.aggregate(total=Sum('plastic_saved_g'))['total'] or 0
    total_co2 = user_logs.aggregate(total=Sum('co2_saved_kg'))['total'] or 0
    sachet_pct = int((sachet_logs_count / total_logs) * 100) if total_logs > 0 else 0

    participations = QuestParticipant.objects.filter(user=request.user).select_related('quest')
    joined_quests = []
    for p in participations:
        cur, pct = p.quest.compute_progress()
        joined_quests.append({'quest': p.quest, 'current': cur, 'pct': pct, 'joined_at': p.joined_at})

    earned_badges = UserBadge.objects.filter(user=request.user).select_related('badge')

    return render(request, 'accounts/profile.html', {
        'profile_user': request.user,
        'total_logs': total_logs,
        'sachet_logs_count': sachet_logs_count,
        'transport_logs_count': transport_logs_count,
        'total_plastic': total_plastic,
        'total_co2': total_co2,
        'sachet_pct': sachet_pct,
        'recent_logs': user_logs[:6],
        'joined_quests': joined_quests,
        'earned_badges': earned_badges,
    })


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST':
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, 'Profile updated.')
            return redirect('profile')
        messages.error(request, 'Please fix the errors below.')
    return render(request, 'accounts/profile_edit.html', {'form': form})


@login_required
def password_change_view(request):
    form = CustomPasswordChangeForm(user=request.user, data=request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password updated successfully.')
            return redirect('profile')
        messages.error(request, 'Please fix the errors below.')
    return render(request, 'accounts/password_change.html', {'form': form})


@login_required
def quests_list_view(request):
    # F-06 / BR-25 to BR-29: Live collective progress for active & completed quests
    quests = CommunityQuest.objects.exclude(status=CommunityQuest.Status.DRAFT).prefetch_related('participants')
    joined_ids = set(
        QuestParticipant.objects.filter(user=request.user).values_list('quest_id', flat=True)
    )
    quest_cards = []
    for q in quests:
        current_total, pct = q.compute_progress()
        quest_cards.append({
            'quest': q,
            'current_total': current_total,
            'pct': pct,
            'participant_count': q.participants.count(),
            'is_joined': q.pk in joined_ids,
        })
    return render(request, 'accounts/quests_list.html', {'quest_cards': quest_cards})


@role_required(User.Role.STUDENT)
def quest_join_view(request, pk):
    # BR-24 & BR-28: Join an ACTIVE quest once on or before end_date (POST only)
    quest = get_object_or_404(CommunityQuest, pk=pk)
    if request.method != 'POST':
        return redirect('quests_list')

    today = timezone.localdate()
    if quest.status != CommunityQuest.Status.ACTIVE or today > quest.end_date:
        messages.error(request, 'This quest is no longer accepting new participants.')
        return redirect('quests_list')

    with transaction.atomic():
        _, created = QuestParticipant.objects.get_or_create(quest=quest, user=request.user)
    if created:
        messages.success(request, f'You joined "{quest.title}"! Qualifying logs now count toward this quest.')
    else:
        messages.info(request, f'You are already participating in "{quest.title}".')
    return redirect('quests_list')


@login_required
def leaderboard_view(request):
    # F-08 / BR-33 & BR-34: Active opted-in students ranked by total plastic or CO2 (display names only)
    metric = request.GET.get('metric', 'plastic')
    if metric not in ('plastic', 'co2'):
        metric = 'plastic'

    zero = Value(0, output_field=DecimalField(max_digits=12, decimal_places=3))
    students = (
        User.objects.filter(role=User.Role.STUDENT, is_active=True, show_on_leaderboard=True)
        .annotate(
            total_plastic=Coalesce(Sum('habit_logs__plastic_saved_g'), zero),
            total_co2=Coalesce(Sum('habit_logs__co2_saved_kg'), zero),
        )
    )
    order_field = '-total_plastic' if metric == 'plastic' else '-total_co2'
    students = students.order_by(order_field, 'display_name')

    # BR-33: users with equal totals share the same rank
    ranked = []
    prev_val = None
    current_rank = 0
    for idx, s in enumerate(students, start=1):
        val = s.total_plastic if metric == 'plastic' else s.total_co2
        if prev_val is None or val != prev_val:
            current_rank = idx
            prev_val = val
        ranked.append({
            'rank': current_rank,
            'display_name': s.display_name,
            'school': s.school,
            'total_plastic': s.total_plastic,
            'total_co2': s.total_co2,
            'is_me': s.pk == request.user.pk,
        })

    return render(request, 'accounts/leaderboard.html', {
        'ranked': ranked,
        'metric': metric,
    })
