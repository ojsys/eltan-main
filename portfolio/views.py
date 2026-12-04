import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import sources
from .forms import AchievementForm, ProfileForm
from membership.access import has_member_access, members_only

from .models import Achievement, PortfolioProfile, PortfolioSettings, has_premium
from frontend.inertia import form_errors, render_page


def _entry(entry, owner=False):
    """One line of the record as props. Evidence and edit links only for the owner."""
    achievement = entry.achievement if owner else None
    return {
        'title': entry.title,
        'category': entry.category,
        'categoryLabel': entry.category_label,
        'when': entry.when,
        'provider': entry.provider,
        'hours': float(entry.cpd_hours) if entry.cpd_hours else None,
        'verified': entry.verified,
        'description': entry.description,
        'link': entry.link,
        'isPublic': entry.is_public,
        'id': achievement.pk if achievement else None,
        'editUrl': reverse('portfolio:edit', args=[achievement.pk]) if achievement else None,
        'evidenceUrl': reverse('portfolio:evidence', args=[achievement.pk]) if achievement and achievement.evidence else None,
    }


def _summary(summary):
    return {
        'count': len(summary.entries),
        'totalHours': float(summary.total_hours),
        'verifiedHours': float(summary.verified_hours),
        'selfReportedHours': float(summary.self_reported_hours),
        'byCategory': [{'label': label, 'count': count} for label, count in summary.by_category],
        'goalHours': float(summary.goal_hours) if summary.goal_hours else None,
        'goalPercent': summary.goal_percent,
    }


def _profile(user):
    profile, _ = PortfolioProfile.objects.get_or_create(user=user)
    return profile


def _upload_allowance(user):
    """How many more self-reported entries this member may add; None for no limit."""
    if has_premium(user):
        return None
    limit = PortfolioSettings.load().free_upload_limit
    return max(0, limit - user.achievements.count())


@members_only('portfolio')
def overview(request):
    user = request.user
    profile = _profile(user)
    premium = has_premium(user)

    # Without premium the portfolio is the full record, newest first; choosing a
    # period and seeing it summarised is the premium part.
    if premium:
        period, period_label, start, end = sources.resolve_period(request.GET)
    else:
        period, period_label, start, end = 'all', 'All time', None, None

    entries = sources.entries_for(user, start, end)
    category = request.GET.get('category', '')
    shown = [entry for entry in entries if entry.category == category] if category else entries

    goal = profile.cpd_goal_hours if period == 'this_year' else None
    summary = sources.summarise(entries, start, end, goal_hours=goal)

    settings_row = PortfolioSettings.load()
    return render_page(request, 'Portfolio/Overview', {
        'premium': premium,
        'headline': profile.headline,
        'premiumDescription': settings_row.premium_description,
        'summary': _summary(summary),
        'entries': [_entry(entry, owner=True) for entry in shown],
        'categories': [{'value': key, 'label': label} for key, label in sorted({(e.category, e.category_label) for e in entries})],
        'filters': {'category': category, 'period': period, 'from': request.GET.get('from', ''), 'to': request.GET.get('to', '')},
        'periodLabel': period_label,
        'uploadAllowance': _upload_allowance(user),
        'shareEnabled': profile.share_enabled,
        'reportUrl': reverse('portfolio:report') + ('?' + request.GET.urlencode() if request.GET else ''),
    }, title='My portfolio')


@members_only('portfolio')
def add(request):
    allowance = _upload_allowance(request.user)
    if allowance == 0:
        messages.info(request, 'You have reached the number of entries included without premium.')
        return redirect('portfolio:overview')

    form = AchievementForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        achievement = form.save(commit=False)
        achievement.user = request.user
        achievement.save()
        messages.success(request, f'"{achievement.title}" added to your portfolio.')
        return redirect('portfolio:overview')
    return _achievement_page(request, form)


@members_only('portfolio')
def edit(request, pk):
    achievement = get_object_or_404(Achievement, pk=pk, user=request.user)
    old_evidence = achievement.evidence.name if achievement.evidence else ''
    form = AchievementForm(request.POST or None, request.FILES or None, instance=achievement)
    if request.method == 'POST' and form.is_valid():
        saved = form.save()
        if old_evidence and old_evidence != (saved.evidence.name if saved.evidence else ''):
            achievement.evidence.storage.delete(old_evidence)
        messages.success(request, 'Entry updated.')
        return redirect('portfolio:overview')
    return _achievement_page(request, form, achievement)


def _achievement_page(request, form, achievement=None):
    """Add or edit a self-reported entry (React: Portfolio/AchievementForm)."""
    fields = ('title', 'category', 'provider', 'completed_on', 'cpd_hours', 'description', 'credential_url')
    if form.is_bound:
        values = {name: request.POST.get(name, '') for name in fields}
        values['is_public'] = bool(request.POST.get('is_public'))
    elif achievement:
        values = {name: getattr(achievement, name) if getattr(achievement, name) is not None else '' for name in fields}
        values['cpd_hours'] = str(achievement.cpd_hours) if achievement.cpd_hours is not None else ''
        values['is_public'] = achievement.is_public
    else:
        values = {name: form.fields[name].initial or '' for name in fields}
        values['category'] = values['category'] or Achievement.WORKSHOP
        values['is_public'] = form.fields['is_public'].initial if form.fields['is_public'].initial is not None else True
    return render_page(request, 'Portfolio/AchievementForm', {
        'errors': form_errors(form),
        'values': values,
        'categories': [{'value': value, 'label': label} for value, label in Achievement.CATEGORY_CHOICES],
        'help': {name: str(form.fields[name].help_text) for name in form.fields if form.fields[name].help_text},
        'editing': {
            'id': achievement.pk,
            'evidence': os.path.basename(achievement.evidence.name) if achievement.evidence else '',
            'evidenceUrl': reverse('portfolio:evidence', args=[achievement.pk]) if achievement.evidence else None,
            'deleteUrl': reverse('portfolio:delete', args=[achievement.pk]),
        } if achievement else None,
    }, title='Edit entry' if achievement else 'Add an achievement')


@login_required
@require_POST
def delete(request, pk):
    achievement = get_object_or_404(Achievement, pk=pk, user=request.user)
    if achievement.evidence:
        achievement.evidence.delete(save=False)
    achievement.delete()
    messages.success(request, 'Entry removed from your portfolio.')
    return redirect('portfolio:overview')


@login_required
def evidence(request, pk):
    """The evidence file, to its owner only."""
    achievement = get_object_or_404(Achievement, pk=pk, user=request.user)
    if not achievement.evidence:
        raise Http404('No evidence file.')
    return FileResponse(
        achievement.evidence.open('rb'),
        filename=os.path.basename(achievement.evidence.name),
    )


@members_only('portfolio')
def settings_view(request):
    profile = _profile(request.user)
    form = ProfileForm(request.POST or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Portfolio settings saved.')
        return redirect('portfolio:overview')
    return render_page(request, 'Portfolio/Settings', {
        'errors': form_errors(form),
        'goal': request.POST.get('cpd_goal_hours', '') if form.is_bound else (str(profile.cpd_goal_hours) if profile.cpd_goal_hours is not None else ''),
        'goalHelp': str(form.fields['cpd_goal_hours'].help_text),
        'premium': has_premium(request.user),
        'shareEnabled': profile.share_enabled,
        'shareUrl': request.build_absolute_uri(profile.get_share_url()) if profile.share_token else '',
        'eprofileEditUrl': reverse('profiles:edit'),
    }, title='Portfolio settings')


@members_only('portfolio')
@require_POST
def sharing(request):
    """Turn the public link on or off, or replace it with a new one."""
    profile = _profile(request.user)
    action = request.POST.get('action')
    if action in ('enable', 'regenerate') and not has_premium(request.user):
        messages.info(request, 'Sharing your portfolio is a premium feature.')
        return redirect('portfolio:settings')

    if action == 'enable':
        if not profile.share_token:
            profile.new_share_token()
        profile.share_enabled = True
        messages.success(request, 'Your portfolio link is on. Anyone with the link can view it.')
    elif action == 'regenerate':
        profile.new_share_token()
        profile.share_enabled = True
        messages.success(request, 'A new link has been made. The old one no longer works.')
    else:
        profile.share_enabled = False
        messages.success(request, 'Your portfolio link is off.')
    profile.save()
    return redirect('portfolio:settings')


def shared(request, token):
    """The portfolio as someone the member shared it with sees it."""
    profile = get_object_or_404(
        PortfolioProfile.objects.select_related('user'), share_token=token, share_enabled=True,
    )
    # Sharing lapses with premium: the link stops working rather than showing
    # the record to the world on a plan that no longer includes it.
    if not has_premium(profile.user) or not has_member_access(profile.user):
        raise Http404()
    entries = sources.entries_for(profile.user, public_only=True)
    member = profile.user
    return render_page(request, 'Portfolio/Shared', {
        'member': {'name': f'{member.first_name} {member.last_name}'.strip() or 'ELTAN member'},
        'headline': profile.headline,
        'bio': profile.bio,
        'entries': [_entry(entry) for entry in entries],
        'summary': _summary(sources.summarise(entries, None, None)),
    }, title=f'{member.first_name} {member.last_name} — Portfolio', noindex=True)


@members_only('portfolio')
def report(request):
    """The period's portfolio as a PDF, for an appraisal file or a promotion panel."""
    if not has_premium(request.user):
        messages.info(request, 'The portfolio report is a premium feature.')
        return redirect('portfolio:overview')

    from journal import typeset

    profile = _profile(request.user)
    period, period_label, start, end = sources.resolve_period(request.GET)
    entries = sources.entries_for(request.user, start, end)
    goal = profile.cpd_goal_hours if period == 'this_year' else None
    html = render_to_string('portfolio/report_pdf.html', {
        'member': request.user,
        'profile': profile,
        'summary': sources.summarise(entries, start, end, goal_hours=goal),
        'period_label': period_label,
        'generated_at': timezone.now(),
        'share_url': (request.build_absolute_uri(profile.get_share_url())
                      if profile.share_enabled and profile.share_token else ''),
        'font_faces': typeset.font_faces(),
        'body_font': typeset.BODY_FONT,
        'ui_font': typeset.UI_FONT,
    })
    pdf = typeset.html_to_pdf(html)
    full_name = f'{request.user.first_name} {request.user.last_name}'.strip() or 'member'
    name = '_'.join(part for part in ''.join(ch if ch.isalnum() else '_' for ch in full_name).split('_') if part)
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="ELTAN_Portfolio_{name}.pdf"'
    return response
