import logging
from urllib.parse import urlencode

from django.contrib import messages
from django.db import models
from django.contrib.auth.decorators import permission_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from frontend.inertia import form_errors, location, render_page
from frontend.serializers import event_category, media_url
from django.views.decorators.http import require_POST

from membership.models import Events

from . import badges, certificates, services
from .forms import ActivityForm, RegistrationForm, ResendLinkForm
from .models import AwardCertificate, EventCertificate, EventRegistration, EventSetup

logger = logging.getLogger(__name__)


def _event_or_404(pk):
    return get_object_or_404(Events.objects.select_related('setup'), pk=pk, is_published=True)


def _setup(event):
    try:
        return event.setup
    except EventSetup.DoesNotExist:
        return None


def _album_for(event):
    """The event's published album, with a few photos for the page (GA-7)."""
    from gallery.models import Album

    album = Album.objects.filter(event=event, is_published=True, photos__isnull=False).distinct().first()
    if album is None:
        return None
    return {'album': album, 'photos': list(album.photos.all()[:8]), 'count': album.photos.count()}


def event_detail(request, pk):
    """An event's own page: what it is, and the way to register."""
    if request.user.is_staff and request.user.has_perm('membership.change_events'):
        # Staff preview a draft at the address it will have.
        event = get_object_or_404(Events.objects.select_related('setup'), pk=pk)
    else:
        event = _event_or_404(pk)
    setup = _setup(event)

    mine = None
    initial = {}
    if request.user.is_authenticated:
        user = request.user
        mine = EventRegistration.objects.filter(event=event, email=(user.email or '').lower()).first()
        initial = {
            'first_name': user.first_name, 'last_name': user.last_name, 'email': user.email,
            'phone': getattr(user, 'phone', '') or '',
        }

    is_member = services.is_current_member(request.user)
    return render_page(request, 'Events/Detail', {
        'event': _event_props(event, setup),
        'speakers': [{'name': sp.name, 'role': sp.role, 'bio': sp.bio, 'photo': media_url(sp.photo)}
                     for sp in event.speakers.all()],
        'album': _album_props(_album_for(event)),
        'signup': {
            'here': bool(setup and setup.accepts_registrations),
            'externalUrl': event.registration_link or '',
            'isFree': bool(setup and setup.is_free),
            'isMember': is_member,
            'myFee': float(setup.fee_for(is_member) or 0) if setup else None,
            'memberFee': float(setup.member_fee or 0) if setup else None,
            'guestFee': float(setup.guest_fee or 0) if setup else None,
            'closedReason': setup.registration_closed_reason() if setup else '',
            'membersOnlyBlocked': bool(setup and setup.members_only and not is_member),
            'waitlisting': bool(setup and setup.is_waitlisting),
            'openPlaces': setup.open_places if setup else None,
        },
        'mine': {
            'status': mine.status, 'confirmed': mine.is_confirmed, 'ticket': mine.ticket_id or '',
            'url': mine.get_absolute_url(),
        } if mine else None,
        'initial': initial,
        'urls': {
            'register': reverse('events:register', args=[event.pk]),
            'resend': reverse('events:resend_link', args=[event.pk]),
        },
    }, title=event.event_title, description=event.short_description or '',
        image=request.build_absolute_uri(event.event_image.url) if event.event_image else None)


def _event_props(event, setup):
    """An event's public facts. The joining link is for registrants only and never goes here."""
    mode = setup.mode if setup else ''
    return {
        'id': event.pk,
        'title': event.event_title,
        'summary': event.short_description or '',
        'image': media_url(event.event_image),
        'html': event.event_desc or '',
        'type': setup.event_type.name if setup and setup.event_type_id else 'Event',
        'category': event_category(setup.event_type) if setup else None,
        'surveyDeadline': setup.activity_deadline if setup and setup.has_survey_window else None,
        'mode': setup.get_mode_display() if setup else '',
        'online': bool(setup and mode != EventSetup.IN_PERSON),
        'location': '' if mode == EventSetup.ONLINE else event.event_location,
        'status': setup.status() if setup else '',
        'statusLabel': setup.status_label if setup else '',
        'startsAt': setup.starts_at if setup and setup.starts_at else None,
        'endsAt': setup.ends_at if setup and setup.ends_at else None,
        'date': event.event_date,
        'endDate': event.event_end_date if event.event_end_date and event.event_end_date != event.event_date else None,
        'cpdHours': float(setup.cpd_hours) if setup and setup.cpd_hours else None,
        'cancelled': bool(setup and setup.is_cancelled),
        'cancellationNote': setup.cancellation_note if setup else '',
        'issuesCertificates': bool(setup and setup.issues_certificates),
        'url': reverse('events:detail', args=[event.pk]),
    }


def _album_props(album):
    if not album:
        return None
    return {
        'url': album['album'].get_absolute_url(),
        'count': album['count'],
        'photos': [{'url': photo.get_absolute_url(), 'thumb': media_url(photo.thumbnail), 'alt': photo.alt_text}
                   for photo in album['photos']],
    }


@require_POST
def register(request, pk):
    event = _event_or_404(pk)
    setup = _setup(event)
    if not setup:
        raise Http404('This event does not take registrations here.')

    form = RegistrationForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Please check the registration details and try again.')
        return redirect('events:detail', pk=pk)

    try:
        registration, _ = services.register(
            event, user=request.user, **form.cleaned_data,
        )
    except services.RegistrationError as exc:
        messages.error(request, str(exc))
        return redirect('events:detail', pk=pk)

    if registration.is_confirmed:
        messages.success(request, f'You are registered. Your ticket ID is {registration.ticket_id}.')
        return redirect(registration.get_absolute_url())
    if registration.status == EventRegistration.WAITLISTED:
        messages.info(request, 'The event is full, so you are on the waitlist. We will email you if a place opens.')
        return redirect(registration.get_absolute_url())
    return _send_to_paystack(request, registration)


def _send_to_paystack(request, registration):
    try:
        # A full page load to Paystack's checkout, also when the React page asked.
        return location(request, services.start_payment(registration))
    except services.RegistrationError as exc:
        messages.error(request, str(exc))
        return redirect(registration.get_absolute_url())


@require_POST
def pay(request, token):
    """Retry an unpaid registration's payment."""
    registration = _registration_or_404(token)
    if registration.status != EventRegistration.PENDING:
        # Confirmed already, on the waitlist, or cancelled: nothing to pay for.
        return redirect(registration.get_absolute_url())
    return _send_to_paystack(request, registration)


def payment_return(request):
    """Where Paystack sends the payer back. The webhook may already have confirmed it."""
    reference = request.GET.get('reference') or request.GET.get('trxref') or ''
    registration = services.verify_and_apply(reference) if reference else None
    if registration is None:
        messages.error(request, 'We could not find that payment. If you were charged, please contact us.')
        return redirect('events')
    if registration.is_confirmed:
        messages.success(request, f'Payment received. Your ticket ID is {registration.ticket_id}.')
    else:
        messages.warning(
            request,
            'Your payment has not been confirmed yet. If you completed it, this page will update '
            'shortly — refresh in a minute.',
        )
    return redirect(registration.get_absolute_url())


def _registration_or_404(token):
    registration = EventRegistration.from_token(token)
    if registration is None:
        raise Http404('That registration link is not valid.')
    return registration


def registration_page(request, token):
    """The attendee's own page: ticket, joining details, activity, certificate."""
    registration = _registration_or_404(token)
    setup = _setup(registration.event)
    certificate = getattr(registration, 'certificate', None)

    form = None
    if (setup and registration.is_confirmed and setup.activity_available
            and not registration.has_completed_activity):
        form = ActivityForm(setup=setup, questions=registration.event.questions.all())

    return _registration_page(request, registration, setup, certificate, form)


def _registration_page(request, registration, setup, certificate, form):
    """The attendee's page (React: Events/Registration). Private link: noindex."""
    event = registration.event
    verify_url = request.build_absolute_uri(certificate.get_verify_url()) if certificate else ''
    valid_certificate = certificate if certificate and not certificate.is_revoked else None
    token = registration.token

    if registration.is_confirmed and setup and not valid_certificate:
        if registration.has_completed_activity:
            activity = {'state': 'done', 'submittedAt': registration.response.submitted_at}
        elif form is not None:
            activity = {'state': 'open', 'intro': setup.activity_intro, 'fields': _activity_fields(form),
                        'values': {name: request.POST.get(name, '') for name in form.fields} if form.is_bound else {},
                        'url': reverse('events:submit_activity', args=[token])}
        elif setup.activity_missed:
            activity = {'state': 'missed'}
        else:
            activity = {'state': 'later'}
        activity.update({
            'name': setup.activity_name,
            'issuesCertificates': setup.issues_certificates,
            'byAttendance': setup.earned_by_attendance,
            'opensAt': setup.activity_opens_at,
            'closesAt': setup.activity_deadline,
            'windowHours': setup.event_type.survey_window_hours if setup.has_survey_window else None,
        })
    else:
        activity = None

    joining = None
    if registration.is_confirmed and setup and (setup.join_link or setup.joining_instructions or setup.mode != EventSetup.ONLINE):
        joining = {
            'location': event.event_location if setup.mode != EventSetup.ONLINE else '',
            'link': setup.join_link if setup.mode != EventSetup.IN_PERSON else '',
            'instructions': setup.joining_instructions,
        }

    return render_page(request, 'Events/Registration', {
        'errors': form_errors(form) if form is not None else {},
        'event': {'title': event.event_title, 'startsAt': setup.starts_at if setup else None, 'date': event.event_date,
                  'location': event.event_location, 'url': reverse('events:detail', args=[event.pk])},
        'registration': {
            'name': registration.full_name, 'ticket': registration.ticket_id or '', 'status': registration.status,
            'statusLabel': registration.get_status_display(), 'confirmed': registration.is_confirmed,
            'offered': bool(registration.waitlisted_at), 'amount': float(registration.amount) if registration.amount else None,
            'paid': bool(registration.paid_at), 'attended': bool(registration.attended), 'canCancel': registration.can_cancel,
        },
        'joining': joining,
        'certificate': {
            'id': valid_certificate.certificate_id, 'issuedAt': valid_certificate.issued_at,
            'title': valid_certificate.event_title, 'certificateTitle': valid_certificate.certificate_title,
            'cpdHours': float(valid_certificate.cpd_hours) if valid_certificate.cpd_hours else None,
            'downloadUrl': reverse('events:download_certificate', args=[token]),
            'linkedinUrl': certificates.linkedin_url(certificate, verify_url),
            'verifyUrl': verify_url,
            'badge': badges.badge(valid_certificate) if badges.on_show(badges.holder_of(valid_certificate)) else None,
        } if valid_certificate else None,
        'revoked': bool(certificate and certificate.is_revoked),
        'activity': activity,
        'urls': {'pay': reverse('events:pay', args=[token]), 'cancel': reverse('events:cancel_registration', args=[token])},
    }, title=f'Your registration — {event.event_title}', noindex=True)


def _activity_fields(form):
    """The activity form's fields, described for the page to draw."""
    from .models import EventQuestion

    kinds = {}
    for question in form.questions:
        kinds[f'q{question.pk}'] = question.kind
    fields = []
    for name, field in form.fields.items():
        kind = 'code' if name == 'attendance_code' else kinds.get(name, EventQuestion.LONG_TEXT)
        fields.append({
            'name': name, 'label': str(field.label), 'kind': kind, 'required': field.required,
            'help': str(field.help_text or ''),
            'choices': [value for value, _ in getattr(field, 'choices', [])],
        })
    return fields


@require_POST
def submit_activity(request, token):
    registration = _registration_or_404(token)
    setup = _setup(registration.event)
    if not setup:
        raise Http404()

    form = ActivityForm(request.POST, setup=setup, questions=registration.event.questions.all())
    if form.is_valid():
        try:
            certificate = services.complete_activity(
                registration, form.cleaned_data.get('attendance_code', ''), form.answers(),
            )
        except services.RegistrationError as exc:
            messages.error(request, str(exc))
        else:
            if certificate:
                messages.success(request, 'Thank you. Your certificate is ready below.')
            else:
                messages.success(request, 'Thank you — your responses have been recorded.')
            return redirect(registration.get_absolute_url())

    registration.refresh_from_db()
    return _registration_page(request, registration, setup, None, form)


def download_certificate(request, token):
    registration = _registration_or_404(token)
    certificate = getattr(registration, 'certificate', None)
    if certificate is None or certificate.is_revoked:
        raise Http404('There is no certificate for this registration.')

    verify_url = request.build_absolute_uri(certificate.get_verify_url())
    pdf = certificates.render(certificate, verify_url)
    certificate.record_download()
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{certificates.filename(certificate)}"'
    return response


def verify_certificate(request, certificate_id):
    """Public: is this certificate genuine, and who was it issued to?"""
    certificate = (
        EventCertificate.objects.select_related('registration__event')
        .filter(certificate_id__iexact=(certificate_id or '').strip()).first()
    )
    return _verify_page(request, certificate, certificate_id)


def badge(request, certificate_id):
    """Public: a badge someone earned, the page they share.

    It says no more than the certificate's verification page already does —
    the name, the event, the date — and links to the holder's eProfile only
    when that profile shows its certificates to everyone.
    """
    certificate = (
        EventCertificate.objects.select_related('registration__event__setup__event_type', 'registration__user')
        .filter(certificate_id__iexact=(certificate_id or '').strip(), is_revoked=False).first()
    )
    if certificate is None:
        return _award_badge(request, certificate_id)
    registration = certificate.registration
    holder = badges.holder_of(certificate)
    is_holder = request.user.is_authenticated and (
        registration.user_id == request.user.pk or registration.email == (request.user.email or '').lower()
    )
    if not badges.on_show(holder):
        return _badge_not_on_show(request, is_holder)
    profile_url = _holder_profile_url(holder)
    page_url = request.build_absolute_uri(certificate.get_badge_url())
    data = badges.badge(certificate)
    return render_page(request, 'Events/Badge', {
        'badge': data,
        'holder': {'name': certificate.participant_name, 'profileUrl': profile_url},
        'issuedAt': certificate.issued_at,
        'isHolder': is_holder,
        'shareUrl': page_url,
        'linkedinShareUrl': 'https://www.linkedin.com/sharing/share-offsite/?' + urlencode({'url': page_url}),
        'linkedinAddUrl': certificates.linkedin_url(
            certificate, request.build_absolute_uri(certificate.get_verify_url()),
        ) if is_holder else None,
        'dashboardUrl': reverse('dash') if is_holder else None,
    }, title=f'{certificate.participant_name} earned the {data["label"]} badge',
        description=f'{certificate.participant_name} took part in {certificate.event_title}, an ELTAN {data["kind"].lower()}.',
        image=request.build_absolute_uri(data['image']) if data['image'] else None, noindex=True)


def _badge_not_on_show(request, is_holder):
    """Badges are shown for members. The holder is told how to show it; anyone else finds nothing."""
    if is_holder:
        from membership.access import members_only_page
        return members_only_page(request, 'badges')
    raise Http404('There is no such badge.')


def _holder_profile_url(user):
    profile = getattr(user, 'profile', None) if user else None
    if profile and profile.username and profile.is_visible and profile.certificates_visibility == 'public':
        return profile.get_absolute_url()
    return None


def _award_badge(request, certificate_id):
    award_certificate = (
        AwardCertificate.objects.select_related('award', 'user')
        .filter(certificate_id__iexact=(certificate_id or '').strip(), is_revoked=False).first()
    )
    if award_certificate is None:
        raise Http404('There is no such badge.')
    is_holder = request.user.is_authenticated and (
        award_certificate.user_id == request.user.pk or award_certificate.email == (request.user.email or '').lower()
    )
    if not badges.on_show(badges.holder_of(award_certificate)):
        return _badge_not_on_show(request, is_holder)
    page_url = request.build_absolute_uri(award_certificate.get_badge_url())
    data = badges.award_badge(award_certificate)
    return render_page(request, 'Events/Badge', {
        'badge': data,
        'award': {'description': award_certificate.award.description, 'professional': award_certificate.award.is_professional,
                  'year': award_certificate.award.year},
        'holder': {'name': award_certificate.recipient_name, 'profileUrl': _holder_profile_url(award_certificate.user)},
        'issuedAt': award_certificate.issued_at,
        'isHolder': is_holder,
        'shareUrl': page_url,
        'linkedinShareUrl': 'https://www.linkedin.com/sharing/share-offsite/?' + urlencode({'url': page_url}),
        'linkedinAddUrl': certificates.linkedin_url(
            award_certificate, request.build_absolute_uri(award_certificate.get_verify_url()),
        ) if is_holder else None,
        'downloadUrl': award_certificate.get_download_url() if is_holder else None,
        'dashboardUrl': reverse('dash') if is_holder else None,
    }, title=f'{award_certificate.recipient_name}: {data["title"]}',
        description=f'{award_certificate.recipient_name} holds the ELTAN {data["title"]}.',
        image=request.build_absolute_uri(data['image']) if data['image'] else None, noindex=True)


def download_award(request, token):
    certificate = AwardCertificate.from_token(token)
    if certificate is None or certificate.is_revoked:
        raise Http404('There is no such certificate.')
    pdf = certificates.render_award(certificate, request.build_absolute_uri(certificate.get_verify_url()))
    AwardCertificate.objects.filter(pk=certificate.pk).update(download_count=models.F('download_count') + 1)
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{certificates.filename(certificate)}"'
    return response


def _verify_page(request, certificate, certificate_id, lookup=False):
    if lookup:
        result = None
    elif certificate and not certificate.is_revoked:
        event = certificate.registration.event
        result = {
            'state': 'valid', 'id': certificate.certificate_id, 'name': certificate.participant_name,
            'event': certificate.event_title, 'eventUrl': reverse('events:detail', args=[event.pk]) if event.is_published else None,
            'held': event.event_date, 'cpdHours': float(certificate.cpd_hours) if certificate.cpd_hours else None,
            'issuedAt': certificate.issued_at, 'certificateTitle': certificate.certificate_title,
            'badge': badges.badge(certificate) if badges.on_show(badges.holder_of(certificate)) else None,
        }
    elif certificate:
        result = {'state': 'revoked', 'id': certificate.certificate_id}
    else:
        award_certificate = (
            AwardCertificate.objects.select_related('award')
            .filter(certificate_id__iexact=(certificate_id or '').strip()).first()
        )
        if award_certificate and not award_certificate.is_revoked:
            data = badges.award_badge(award_certificate)
            result = {
                'state': 'valid', 'kind': 'award', 'id': award_certificate.certificate_id,
                'name': award_certificate.recipient_name, 'event': data['title'], 'eventUrl': None,
                'held': None, 'cpdHours': data['cpdHours'], 'issuedAt': award_certificate.issued_at,
                'certificateTitle': award_certificate.subject or data['kind'],
                'badge': data if badges.on_show(badges.holder_of(award_certificate)) else None,
            }
        elif award_certificate:
            result = {'state': 'revoked', 'id': award_certificate.certificate_id}
        else:
            result = {'state': 'missing', 'id': certificate_id}
    return render_page(request, 'Events/Verify', {'result': result, 'lookupUrl': reverse('events:verify_lookup')},
                       title='Verify an event certificate')


@require_POST
def resend_link(request, pk):
    """Email a registrant their page again. Answers the same whether or not they exist."""
    event = _event_or_404(pk)
    form = ResendLinkForm(request.POST)
    if form.is_valid():
        registration = EventRegistration.objects.filter(
            event=event, email=form.cleaned_data['email'].strip().lower(),
            status=EventRegistration.CONFIRMED,
        ).first()
        if registration:
            services.send_confirmation(registration)
    messages.info(
        request,
        'If that address is registered for this event, we have emailed it a link to your registration page.',
    )
    return redirect('events:detail', pk=pk)


@require_POST
def cancel_registration(request, token):
    registration = _registration_or_404(token)
    if not registration.can_cancel:
        messages.error(
            request,
            'This registration cannot be cancelled here. Please contact ELTAN, '
            'who can also arrange any refund.',
        )
    else:
        services.cancel(registration)
        messages.success(request, 'Your registration has been cancelled.')
    return redirect(registration.get_absolute_url())


def verify_lookup(request):
    """The verification page's front door: type the id printed on a certificate."""
    code = (request.GET.get('code') or '').strip()
    if code:
        return redirect('events:verify_certificate', certificate_id=code)
    return _verify_page(request, None, '', lookup=True)


@permission_required('events.change_eventregistration', raise_exception=True)
def check_in(request, pk):
    """Staff at the door: check registrants in by the ticket ID they show."""
    event = get_object_or_404(Events.objects.select_related('setup'), pk=pk)
    result = None
    if request.method == 'POST':
        registration, message = services.check_in_by_ticket(
            event, request.POST.get('ticket_id', ''), by=request.user,
        )
        result = {'registration': registration, 'message': message,
                  'ok': bool(registration and registration.attended)}
    confirmed = event.registrations.filter(status=EventRegistration.CONFIRMED)
    return render_page(request, 'Events/CheckIn', {
        'event': {'title': event.event_title, 'id': event.pk},
        'result': {'message': result['message'], 'ok': result['ok'],
                   'name': result['registration'].full_name if result['registration'] else ''} if result else None,
        'confirmedCount': confirmed.count(),
        'attendedCount': confirmed.filter(attended_at__isnull=False).count(),
        'recent': [{'name': r.full_name, 'at': r.attended_at, 'ticket': r.ticket_id}
                   for r in confirmed.filter(attended_at__isnull=False).order_by('-attended_at')[:10]],
        'adminUrl': reverse('admin:events_eventregistration_changelist') + f'?event__id__exact={event.pk}',
    }, title=f'Check-in — {event.event_title}', noindex=True)
