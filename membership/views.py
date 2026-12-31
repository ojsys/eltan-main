from django.utils import timezone
from datetime import timedelta, datetime
from django.shortcuts import render, redirect, get_object_or_404, reverse
from django.http import HttpResponse, Http404, FileResponse
from django.core.files.storage import default_storage
from django.template.loader import get_template, render_to_string
from weasyprint import HTML
from xhtml2pdf import pisa
from django.db import models
from django.db.models import Q
from django.conf import settings
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_POST
from .access import members_only
from .models import EltanConference, EltanConferenceRegistration, ConferenceCertificate, MemberProfile, Subscription, Sigs, SigsRegistration, Events, News, Resource, Certificate, CertificateSignatory, Newsletter, ELTANYearSetting, Download, ExcoMember, normalize_eltan_year
from .forms import ConferenceRegistrationForm, MemberProfileUpdateForm, SigsForm, SubscriptionForm, DownloadForm, SponsorApplicationForm
import qrcode
import os
import requests
from urllib.parse import quote
from decimal import Decimal, ROUND_HALF_UP
import logging
import uuid
import hmac
import hashlib
import json
import tempfile
import threading
import time
from io import BytesIO
from .utils import get_subscription_eltan_year
from .utils import Paystack
from .email_utils import build_html_email, send_now
from .conference_certificates import (
    CertificateTemplateError,
    certificate_filename,
    render_certificate,
)

from django.core.mail import send_mail, EmailMultiAlternatives, EmailMessage, get_connection
from django.utils.html import strip_tags
from django.templatetags.static import static
from django.db import OperationalError as DBOperationalError
from django.db import connection as db_connection




logger = logging.getLogger(__name__)

# Bulk ticket runs up to this size are sent inline so staff get a real result;
# anything larger would outlast the request and goes to a background thread.
BULK_TICKET_INLINE_LIMIT = 25
path_qr = "../static/images/qrcodes"


api_key = settings.PAYSTACK_SECRET_KEY
url = settings.PAYSTACK_INITIALIZE_PAYMENT_URL



def index(request):
    """The old home page's address. The current home page replaced it."""
    return redirect('home', permanent=True)

def home_redesigned(request):
    """The home page (React: Public/Home). Copy comes from the CMS, with defaults."""
    from core.models_cms import HomePage, Feature, FAQ, Partner, Testimonial, HeroSlide
    from account.models import CustomUser
    from frontend import serializers as ser
    from frontend.inertia import render_page
    from gallery.services import showcase

    today = timezone.localdate()
    homepage = HomePage.objects.filter(is_active=True).first()

    try:
        conferences = list(EltanConference.objects.filter(
            end_date__gte=today, is_active=True,
        ).order_by('start_date')[:2])
    except DBOperationalError:
        conferences = list(EltanConference.objects.only(
            'id', 'title', 'theme', 'image', 'start_date', 'end_date', 'venue',
            'registration_start', 'registration_end', 'is_active',
        ).filter(end_date__gte=today, is_active=True).order_by('start_date')[:2])

    running = Q(event_date__gte=today) | Q(event_end_date__gte=today)
    upcoming = Events.objects.filter(running, is_published=True).select_related(
        'setup__event_type').order_by('event_date')[:3]

    chapters = MemberProfile.objects.exclude(state__in=[None, '', 'Select']).values('state').distinct().count()
    stats = [
        {'value': CustomUser.objects.count(), 'suffix': '+', 'label': 'Members', 'icon': 'users'},
        {'value': min(chapters, 37), 'suffix': '', 'label': 'States represented', 'icon': 'map'},
        {'value': Download.objects.count(), 'suffix': '', 'label': 'Resource downloads', 'icon': 'download'},
        {'value': Subscription.objects.filter(payment_status='paid').count(), 'suffix': '', 'label': 'Paid memberships', 'icon': 'badge'},
    ]

    def text(field, default=''):
        value = getattr(homepage, field, '') if homepage else ''
        return value or default

    content = {
        'heroBadge': text('hero_badge_text', 'Professional Membership Organization'),
        'heroTitle': text('hero_title', 'Welcome to ELTAN'),
        'heroSubtitle': text('hero_subtitle', 'Join us in fostering excellence in English language teaching and learning across Nigeria.'),
        'heroCta': {'text': text('hero_cta_text', 'Get started'), 'url': text('hero_cta_link', '/accounts/register/')},
        'secondaryCta': {'text': text('secondary_cta_text', 'Learn more'), 'url': text('secondary_cta_link', '#features')},
        'featuresEyebrow': text('features_subtitle', 'What we offer'),
        'featuresTitle': strip_tags(text('features_title', 'Resources, community and professional growth for English language teachers')),
        'featuresIntro': text('features_description', "Nigeria's association for English language teachers: conferences, training, resources and a community dedicated to excellence in teaching."),
        'growth': {
            'eyebrow': text('content1_subtitle', 'Professional growth'),
            'title': text('content1_title', 'Invest in your potential'),
            'html': text('content1_description', ''),
            'cta': {'text': text('content1_button_text', 'Explore benefits'), 'url': text('content1_button_link', '#features')},
        },
        'community': {
            'eyebrow': text('content2_subtitle', 'Community impact'),
            'title': text('content2_title', 'Grow with colleagues across the country'),
            'body': text('content2_description', 'ELTAN members share opportunities, connections and resources that move careers forward.'),
            'cta': {'text': text('content2_button_text', 'Get started'), 'url': text('content2_button_link', '/accounts/register/')},
        },
        'faqTitle': strip_tags(text('faq_title', 'Frequently asked questions')),
        'faqIntro': text('faq_subtitle', ''),
        'cta': {
            'title': text('cta_title', 'Ready to grow with ELTAN?'),
            'body': text('cta_description', 'Join English language teachers across Nigeria for conferences, training and a professional network.'),
            'primary': {'text': text('cta_button_text', 'Join ELTAN'), 'url': text('cta_button_link', '/accounts/register/')},
            'secondary': {'text': text('cta_secondary_button_text', 'Contact us'), 'url': text('cta_secondary_button_link', '#contact')},
        },
        'show': {
            'features': homepage.show_features if homepage else True,
            'partners': homepage.show_partners if homepage else True,
            'faq': homepage.show_faq if homepage else True,
            'testimonials': homepage.show_testimonials if homepage else False,
            'stats': homepage.show_statistics if homepage else True,
        },
    }

    props = {
        'content': content,
        'slides': [{'image': ser.media_url(s.image), 'title': s.title, 'subtitle': s.subtitle,
                    'cta': {'text': s.cta_text, 'url': s.cta_link} if s.cta_text and s.cta_link else None}
                   for s in HeroSlide.objects.filter(is_active=True).order_by('order')],
        'stats': stats,
        'features': [{'icon': f.icon, 'title': f.title, 'body': f.description, 'url': f.link,
                      'image': ser.media_url(f.image)}
                     for f in Feature.objects.filter(is_active=True).order_by('order')[:6]],
        'faqs': [{'q': f.question, 'a': f.answer} for f in FAQ.objects.filter(is_active=True).order_by('order')[:6]],
        'partners': [{'name': p.name, 'logo': ser.media_url(p.logo), 'url': p.website}
                     for p in Partner.objects.filter(is_active=True).order_by('order')],
        'testimonials': [{'name': t.name, 'role': t.role, 'body': t.content, 'image': ser.media_url(t.image)}
                         for t in Testimonial.objects.filter(is_active=True).order_by('order')[:3]],
        'conference': ser.conference_card(conferences[0], words=30) if conferences else None,
        'events': [ser.event_card(e) for e in upcoming],
        'news': [ser.news_card(n) for n in News.objects.filter(is_published=True).order_by('-date_added')[:3]],
        'gallery': showcase(photos=9, more=3),
        'art': {
            'hero': static('images/eltan_group1.jpeg'),
            'community': static('images/eltan_group.jpeg'),
            'conference': static('illustrations/conference.svg'),
            'training': static('illustrations/training.svg'),
        },
    }
    return render_page(request, 'Public/Home', props,
                       description="ELTAN, the English Language Teachers Association of Nigeria: conferences, training, "
                                   "free teaching resources and a national network of English language teachers.")


def about(request):
    """About ELTAN with the current and past executive (React: Public/About)."""
    from frontend.inertia import render_page

    def person(member):
        return {
            'id': member.pk,
            'name': member.get_display_name(),
            'role': member.get_position_display(),
            'institution': member.institution,
            'photo': member.get_photo_url(),
            'email': member.get_email(),
            'phone': member.phone,
            'linkedin': member.linkedin_url,
            'years': member.start_date.strftime('%Y') + (f" – {member.end_date:%Y}" if member.end_date else '') if member.start_date else '',
        }

    current = ExcoMember.objects.filter(is_active=True, is_archived=False).select_related(
        'user__memberprofile').order_by('order', 'position')
    past = ExcoMember.objects.filter(is_archived=True).select_related(
        'user__memberprofile').order_by('-start_date', 'order')
    props = {
        'current': [person(m) for m in current],
        'past': [{**person(m), 'email': '', 'phone': '', 'linkedin': ''} for m in past],
        'art': {'story': static('images/eltan_group1.jpeg'), 'history': static('images/eltan_group.jpeg')},
    }
    return render_page(request, 'Public/About', props, title='About',
                       description='ELTAN brings together English language and literature teachers at every level of '
                                   "Nigeria's education system. Our vision, mission, history and leadership.")

################### Display SIGs #################################
def _sig_card(sig, joined):
    from frontend import serializers as ser
    return {
        'id': sig.pk, 'title': sig.title, 'excerpt': ser.excerpt(sig.description, 30),
        'image': ser.media_url(sig.image), 'featured': sig.is_featured,
        'moderator': sig.moderator.get_full_name() if sig.moderator_id else '',
        'members': sig.member_count, 'joined': joined,
        'url': reverse('sig_detail', args=[sig.pk]),
    }


def sigs(request):
    """All active Special Interest Groups."""
    from frontend.inertia import render_page

    joined = set()
    if request.user.is_authenticated:
        joined = set(request.user.sig_memberships.values_list('sig_id', flat=True))
    groups = Sigs.objects.filter(is_active=True).select_related('moderator')
    return render_page(request, 'Sigs/List', {
        'sigs': [_sig_card(sig, sig.pk in joined) for sig in groups],
        'canCreate': request.user.is_staff,
        'createUrl': reverse('add_sig'),
    }, title='Special Interest Groups',
        description='ELTAN Special Interest Groups: communities of teachers around a shared area of practice.')


def sig_detail(request, pk):
    """One SIG: what it is about, who moderates it, and who belongs."""
    from frontend import serializers as ser
    from frontend.inertia import render_page
    from profiles.props import person

    sig = get_object_or_404(Sigs.objects.select_related('moderator'), pk=pk)
    is_member = sig.is_member(request.user)
    members = []
    if request.user.is_authenticated:
        # Names are for fellow members of the association, not the open web.
        for user in sig.get_members().select_related('profile').order_by('first_name', 'last_name'):
            profile = getattr(user, 'profile', None)
            members.append(person(profile) if profile else {
                'name': user.get_full_name() or 'ELTAN member', 'url': None, 'photo': None,
                'initials': ((user.first_name or ' ')[0] + (user.last_name or ' ')[0]).strip().upper(),
                'headline': '',
            })
    moderator = sig.moderator
    return render_page(request, 'Sigs/Detail', {
        'sig': {
            **_sig_card(sig, is_member),
            'description': sig.description or '',
            'active': sig.is_active,
            'moderator': {'name': moderator.get_full_name(), 'email': moderator.email if request.user.is_authenticated else '',
                          'profile': person(getattr(moderator, 'profile', None))} if moderator else None,
        },
        'members': members,
        'signedIn': request.user.is_authenticated,
        'urls': {
            'join': reverse('join_sig', args=[sig.pk]), 'leave': reverse('leave_sig', args=[sig.pk]),
            'login': f"{reverse('login')}?next={reverse('sig_detail', args=[sig.pk])}", 'all': reverse('sigs'),
        },
    }, title=sig.title, description=ser.excerpt(sig.description, 30), image=ser.media_url(sig.image))


@login_required
@require_POST
@members_only('sigs')
def join_sig(request, pk):
    """Join a SIG. A POST, so that no link elsewhere can sign a member up."""
    sig = get_object_or_404(Sigs, pk=pk, is_active=True)
    if not sig.is_member(request.user):
        SigsRegistration.objects.create(user=request.user, sig=sig)
        messages.success(request, f'You have joined {sig.title}.')
    else:
        messages.info(request, f'You are already a member of {sig.title}.')
    return redirect('sig_detail', pk=pk)


@login_required
@require_POST
def leave_sig(request, pk):
    sig = get_object_or_404(Sigs, pk=pk)
    deleted, _ = SigsRegistration.objects.filter(user=request.user, sig=sig).delete()
    if deleted:
        messages.success(request, f'You have left {sig.title}.')
    else:
        messages.info(request, f'You are not a member of {sig.title}.')
    return redirect('sig_detail', pk=pk)


@login_required
def add_sigs(request):
    """Create a SIG. Staff only."""
    from frontend.forms import form_schema
    from frontend.inertia import render_page

    if not request.user.is_staff:
        messages.error(request, 'You do not have permission to create SIGs.')
        return redirect('sigs')
    form = SigsForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        sig = form.save()
        messages.success(request, f'"{sig.title}" created.')
        return redirect('sig_detail', pk=sig.pk)
    return render_page(request, 'Sigs/Create', {
        'form': form_schema(form), 'action': reverse('add_sig'), 'back': reverse('sigs'),
    }, title='Create a SIG', noindex=True)

################## Dashboard Display #######################
@login_required
def dash(request):
    user = request.user
    today = timezone.localdate()

    # Latest subscription
    subscription = Subscription.objects.filter(user=user).order_by('-end_date').first()

    # Determine active subscription
    active_subscription = None
    if subscription and subscription.payment_status == 'paid' and subscription.start_date <= today <= subscription.end_date:
        active_subscription = subscription

    # Compute membership progress and days remaining
    membership_progress = 0
    if active_subscription:
        total_days = (active_subscription.period_end - active_subscription.period_start).days or 1
        elapsed_days = max(0, (today - active_subscription.period_start).days)
        membership_progress = min(100, max(0, int((elapsed_days / total_days) * 100)))
        # Attach convenience attr for template
        active_subscription.days_remaining = max(0, (active_subscription.end_date - today).days)

    # Stats for dashboard
    try:
        events_attended = EltanConferenceRegistration.objects.filter(user=user, payment_status='completed').count()
    except Exception:
        events_attended = 0

    try:
        resources_downloaded = Download.objects.filter(email=user.email).count()
    except Exception:
        resources_downloaded = 0

    try:
        # Membership certificates plus any conference certificates already issued.
        certificates_earned = (
            Certificate.objects.filter(subscription__user=user).count()
            + ConferenceCertificate.objects.filter(registration__user=user).count()
        )
    except Exception:
        certificates_earned = 0

    # Events registered for on the site: tickets, open post-event activities,
    # and the certificates and badges they earned. Matched on the account and on
    # the email address, since someone may have registered as a guest before
    # they joined.
    my_event_registrations = []
    event_activities_due = []
    event_badges = []
    webinar_progress = None
    try:
        from events import badges as event_badge_props
        from events import certificates as event_certificates
        from events.models import EventRegistration

        my_event_registrations = list(
            EventRegistration.objects
            .filter(models.Q(user=user) | models.Q(email=(user.email or '').lower()),
                    status=EventRegistration.CONFIRMED)
            .select_related('event', 'event__setup__event_type', 'certificate', 'response')
            .order_by('-event__event_date')
        )
        for registration in my_event_registrations:
            certificate = getattr(registration, 'certificate', None)
            setup = getattr(registration.event, 'setup', None)
            if certificate and not certificate.is_revoked:
                verify_url = request.build_absolute_uri(certificate.get_verify_url())
                certificate.linkedin_url = event_certificates.linkedin_url(certificate, verify_url)
                certificate.registration_url = registration.get_absolute_url()
                event_badges.append(certificate)
            elif setup and setup.activity_available and not registration.has_completed_activity:
                event_activities_due.append(registration)
        events_attended += sum(1 for r in my_event_registrations if r.attended or r.has_completed_activity)
        certificates_earned += len(event_badges)
        for certificate in event_badges:
            certificate.badge = event_badge_props.badge(certificate)
        webinar_progress = event_badge_props.webinar_progress([c.badge for c in event_badges])
    except Exception:
        logger.exception('Could not load event registrations for the dashboard')

    # The Yearly Professional Certificate and special awards.
    award_props, professional = [], None
    try:
        from events import awards as event_awards
        from events import badges as event_badge_props
        from events import certificates as event_certificates

        for award_certificate in event_awards.awards_for(user):
            verify_url = request.build_absolute_uri(award_certificate.get_verify_url())
            award_props.append({
                **event_badge_props.award_badge(award_certificate),
                'downloadUrl': award_certificate.get_download_url(),
                'linkedinUrl': event_certificates.linkedin_url(award_certificate, verify_url),
            })
        certificates_earned += len(award_props)
        professional = event_awards.progress(user)
    except Exception:
        logger.exception('Could not load awards for the dashboard')

    stats = {
        'events_attended': events_attended,
        'resources_downloaded': resources_downloaded,
        'certificates_earned': certificates_earned,
    }

    # Sidebar items: upcoming events and latest news for the dashboard
    upcoming_events = Events.objects.filter(event_date__gte=today, is_published=True).order_by('event_date')[:3]
    latest_news = News.objects.filter(is_published=True).order_by('-date_added')[:3]

    # Get user's SIGs
    user_sigs = Sigs.objects.filter(memberships__user=user, is_active=True).order_by('title')

    # Conference certificates, surfaced on the dashboard because an attendee
    # should not have to remember which conference page to dig through to find
    # one. Conferences whose certificates are not released yet are listed too:
    # an absent section looks like a bug, whereas "not released yet" answers the
    # question the attendee actually has.
    certificate_registrations = []
    pending_certificate_registrations = []
    try:
        paid_conference_registrations = list(
            EltanConferenceRegistration.objects
            .filter(user=user, payment_status='completed')
            .select_related('conference')
            .order_by('-conference__start_date')
        )
        for registration in paid_conference_registrations:
            if registration.conference and registration.conference.certificates_released:
                certificate_registrations.append(registration)
            else:
                pending_certificate_registrations.append(registration)
    except Exception:
        certificate_registrations = []
        pending_certificate_registrations = []

    from frontend.inertia import render_page
    from .access import has_member_access

    badges_on_show = has_member_access(user)

    def membership_props(sub, progress=0):
        return {
            'type': sub.membership_type,
            'year': sub.eltan_year,
            'start': sub.period_start,
            'end': sub.period_end,
            'chapter': sub.state_chapter or '',
            'daysLeft': getattr(sub, 'days_remaining', None),
            'progress': progress,
            'verification': sub.certificate_status,
            'paymentStatus': sub.payment_status,
            'canDownloadCertificate': bool(sub.can_download_certificate),
        }

    props = {
        'member': {
            'firstName': user.first_name,
            'name': user.get_full_name() or user.email,
            'eltanNumber': user.eltan_number or '',
            'photo': _profile_photo(user),
        },
        'today': today,
        'membership': membership_props(active_subscription, membership_progress) if active_subscription else None,
        'latest': membership_props(subscription) if subscription else None,
        'stats': {**stats, 'sigs': len(user_sigs)},
        'conferenceCertificates': {
            'ready': [{'title': r.conference.title, 'year': r.conference.start_date.year,
                       'url': reverse('conference_certificate', args=[r.pk])} for r in certificate_registrations],
            'pending': [{'title': r.conference.title, 'year': r.conference.start_date.year}
                        for r in pending_certificate_registrations],
        },
        'activitiesDue': [{
            'title': r.event.event_title, 'url': r.get_absolute_url(),
            'name': r.event.setup.activity_name, 'closesAt': r.event.setup.activity_deadline,
            'needsCode': bool(r.event.setup.attendance_code),
            'earns': r.event.setup.issues_certificates and not r.event.setup.earned_by_attendance,
        } for r in event_activities_due],
        'badges': [{
            **c.badge,
            'downloadUrl': reverse('events:download_certificate', args=[c.registration.token]),
            'linkedinUrl': c.linkedin_url,
        } for c in event_badges if hasattr(c, 'badge')] if badges_on_show else [],
        'lockedBadges': 0 if badges_on_show else len(event_badges),
        'webinarProgress': webinar_progress,
        'awards': award_props,
        'professional': professional,
        'registrations': [{
            'title': r.event.event_title,
            'date': r.event.event_date,
            'url': r.get_absolute_url(),
            'ticket': r.ticket_id or '',
            'activity': 'done' if r.has_completed_activity else ('open' if r in event_activities_due else ''),
            # Guests' certificates are listed here, since they have no badge cards to carry them.
            'certificateUrl': reverse('events:download_certificate', args=[r.token])
            if not badges_on_show and getattr(r, 'certificate', None) in event_badges else None,
        } for r in my_event_registrations if not badges_on_show or not getattr(r, 'certificate', None)],
        'upcoming': [{'title': e.event_title, 'date': e.event_date, 'url': reverse('events:detail', args=[e.pk])}
                     for e in upcoming_events],
        'news': [{'headline': n.headline, 'date': n.date_added, 'url': reverse('news_detail', args=[n.pk])}
                 for n in latest_news],
        'sigs': [{'title': sig.title, 'members': sig.member_count, 'url': reverse('sig_detail', args=[sig.pk])}
                 for sig in user_sigs],
        'links': {
            'subscribe': reverse('subscribe'),
            'certificates': reverse('list_certificates'),
            'conferences': reverse('my_conferences'),
            'eprofile': reverse('profiles:me'),
            'portfolio': reverse('portfolio:overview'),
            'resources': reverse('resource'),
            'profileUpdate': reverse('profile_update'),
            'sigs': reverse('sigs'),
            'events': reverse('events'),
            'news': reverse('news'),
            'whatsapp': 'https://chat.whatsapp.com/FjROkOB9wf59UGYKPkPVIB?mode=r_t',
            'constitution': static('resources/Constitution.pdf'),
        },
    }
    return render_page(request, 'Member/Dashboard', props, title='Dashboard')


def _profile_photo(user):
    """The member's eProfile photo, or their membership profile picture, or None."""
    try:
        profile = user.profile
        if profile.photo:
            return profile.photo.url
    except Exception:
        pass
    try:
        if user.memberprofile.profile_pic:
            return user.memberprofile.profile_pic.url
    except Exception:
        pass
    return None



# -----------------------------------------------------

@login_required
def subscription(request):
    user = request.user
    subscription = Subscription.objects.filter(user=user).first()
    form = SubscriptionForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        payment_method = request.POST.get('payment_method')
        membership_type = form.cleaned_data.get('membership_type')
        state_chapter = form.cleaned_data.get('state_chapter')
        eltan_year = form.cleaned_data.get('eltan_year')
        qualification_certificate = form.cleaned_data.get('qualification_certificate')

        # The amount follows the membership type.
        payment_amount = MEMBERSHIP_FEES['New Membership'] if 'New Membership' in membership_type else MEMBERSHIP_FEES['Renew Membership']

        if payment_method == 'paystack':
            # Store subscription data in session for Paystack payment
            request.session['subscription_data'] = {
                'membership_type': membership_type,
                'state_chapter': state_chapter,
                'eltan_year': eltan_year,
                'payment_amount': payment_amount,
            }
            # Store qualification certificate in session (as file path or handle separately)
            # For now, we'll handle it after payment verification
            # Redirect to Paystack payment initiation
            return redirect('initiate_subscription_payment')

        elif payment_method == 'manual':
            # Handle manual payment with proof upload
            payment_proof = form.cleaned_data.get('payment_proof')

            if subscription and subscription.end_date < timezone.localdate():
                # Renew existing subscription
                subscription = renew_subscription(subscription, payment_proof, payment_amount, state_chapter, qualification_certificate, membership_type=membership_type, eltan_year=eltan_year)
                send_subscription_receipt(subscription)
                return redirect('subscribe_success')
            else:
                # Create new subscription
                subscription = create_subscription(user, payment_proof, payment_amount, state_chapter, qualification_certificate, payment_method='manual', membership_type=membership_type, eltan_year=eltan_year)
                # Their evidence of subscription while the transfer is verified.
                send_subscription_receipt(subscription)
                return redirect('subscription_pending')

    return _subscribe_page(request, form)


# What each membership costs, in naira. The amount charged is worked out on the
# server from the type chosen; the page only displays it.
MEMBERSHIP_FEES = {'New Membership': 5500, 'Renew Membership': 3000}

# The account for bank-transfer payments, shown on the subscribe page.
ELTAN_BANK_ACCOUNT = {'bank': 'FCMB', 'number': '2002674132', 'name': 'ELTAN'}


def _subscribe_page(request, form, completing=None):
    """The subscribe page (React: Member/Subscribe).

    Its forms are ordinary HTML posts, not Inertia visits: the Paystack step
    ends in a redirect to paystack.com, which an XHR cannot follow.
    """
    from frontend.inertia import form_errors, render_page

    def choices(field):
        return [{'value': value, 'label': label} for value, label in form.fields[field].choices
                if value and str(value).lower() != 'select']

    if completing:
        values = {
            'membership_type': completing.membership_type if completing.membership_type in MEMBERSHIP_FEES else 'Renew Membership',
            'state_chapter': completing.state_chapter or '',
            'eltan_year': completing.eltan_year,
        }
    elif form.is_bound:
        values = {key: request.POST.get(key, '') for key in ('membership_type', 'state_chapter', 'eltan_year')}
    else:
        values = {'membership_type': '', 'state_chapter': '', 'eltan_year': form.fields['eltan_year'].initial or ''}

    return render_page(request, 'Member/Subscribe', {
        'errors': form_errors(form),
        'values': values,
        'method': request.POST.get('payment_method', '') if form.is_bound else '',
        'types': [{'value': value, 'label': value, 'fee': MEMBERSHIP_FEES.get(value)} for value, _ in form.fields['membership_type'].choices if value in MEMBERSHIP_FEES],
        'states': choices('state_chapter'),
        'years': [{'value': value, 'label': label} for value, label in form.fields['eltan_year'].choices if value],
        'bank': ELTAN_BANK_ACCOUNT,
        'completing': {'id': completing.pk, 'year': completing.eltan_year} if completing else None,
        'urls': {
            'manual': reverse('complete_subscription_payment', args=[completing.pk]) if completing else reverse('subscribe'),
            'paystack': reverse('initiate_subscription_payment'),
        },
    }, title='Complete your payment' if completing else 'Membership')

def create_subscription(user, payment_proof, payment_amount, state_chapter, qualification_certificate=None, payment_method='manual', membership_type='', eltan_year=''):
    # The ELTAN year the member picked has to be carried through — previously it
    # was dropped here and the model silently substituted a date-derived year.
    eltan_year = normalize_eltan_year(eltan_year) or ELTANYearSetting.current_label()

    # end_date is left to the model: a first membership expires with the ELTAN
    # year, a member who has paid before gets 365 days from today.
    subscription = Subscription.objects.create(
        user=user,
        membership_type=membership_type,
        payment_proof=payment_proof,
        payment_amount=payment_amount,
        state_chapter=state_chapter,
        qualification_certificate=qualification_certificate,
        payment_status='pending',
        eltan_year=eltan_year,
        start_date=timezone.localdate(),
    )

    user.is_subscribed = True
    user.save()  # This will trigger the ELTAN Number assignment

    return subscription

def renew_subscription(subscription, payment_proof, payment_amount, state_chapter, qualification_certificate=None, membership_type='', eltan_year=''):
    subscription.membership_type = membership_type
    subscription.payment_proof = payment_proof
    subscription.payment_amount = payment_amount
    subscription.state_chapter = state_chapter
    subscription.qualification_certificate = qualification_certificate
    subscription.payment_status = 'pending'
    subscription.start_date = timezone.localdate()
    # Renew into the year the member selected; fall back to the current one.
    subscription.eltan_year = normalize_eltan_year(eltan_year) or ELTANYearSetting.current_label()
    # A renewal runs a full 365 days from the day it is taken out. This row is
    # the member's own history being reused, so say so outright — is_renewal()
    # cannot see a record it is in the middle of overwriting.
    subscription.renewal_override = True
    dates = subscription.calculate_eltan_dates(is_renewal=True)
    subscription.end_date = dates['end_date']
    subscription.save()

    user = subscription.user
    user.is_subscribed = True
    user.save()  # This will ensure ELTAN Number is assigned if it wasn't before

    return subscription


def send_subscription_receipt(subscription):
    """Email the member their subscription receipt.

    Sent twice over the life of a subscription, and deliberately so: once when
    they submit it (their evidence that we have it, while payment is still being
    verified) and again when the payment is confirmed. The template says which
    of the two it is.

    Returns ``(ok, error)`` and records the outcome on the subscription, so a
    member who never got their receipt is visible in the admin instead of being
    discovered by complaint. Never raises — a mail problem must not undo a
    payment that has already gone through.
    """
    try:
        recipient = subscription.user.email
        if not recipient:
            error = "No email address on this member's account."
            logger.error(f"No email for subscription {subscription.pk}; skipping receipt.")
            subscription.receipt_error = error
            subscription.save(update_fields=['receipt_error'])
            return False, error

        is_paid = subscription.payment_status == 'paid'
        context = {
            'subscription': subscription,
            'member': subscription.user,
            'is_paid': is_paid,
            'current_date': timezone.now(),
            'year': datetime.now().year,
            'contact_email': getattr(settings, 'CONTACT_EMAIL', settings.DEFAULT_FROM_EMAIL),
        }
        html_content = render_to_string('emails/subscription_receipt.html', context)

        if is_paid:
            subject = f'ELTAN Membership Receipt — {subscription.eltan_year}'
        else:
            subject = f'We received your ELTAN subscription — {subscription.eltan_year}'

        message = build_html_email(
            subject=subject,
            html_body=html_content,
            to=recipient,
            text_body=_subscription_receipt_text_body(subscription, is_paid),
        )
        # Synchronous, like the conference receipt: the member paid for this, so
        # we need the real outcome rather than a thread that may be recycled.
        ok, error = send_now(message)
    except Exception as e:
        ok, error = False, f"{type(e).__name__}: {e}"
        logger.error(f"Failed to build subscription receipt for #{subscription.pk}: {error}")

    if ok:
        subscription.receipt_sent_at = timezone.now()
        subscription.receipt_error = ''
        logger.info(f"Subscription receipt sent to {subscription.user.email} (#{subscription.pk})")
    else:
        subscription.receipt_error = (error or 'Unknown mail error.')[:2000]
        logger.error(f"Subscription receipt FAILED for #{subscription.pk}: {error}")

    subscription.save(update_fields=['receipt_sent_at', 'receipt_error'])
    return ok, error


def _subscription_receipt_text_body(subscription, is_paid):
    """Plain-text version of the receipt, for clients that don't render HTML."""
    member = subscription.user
    name = f"{member.first_name or ''} {member.last_name or ''}".strip() or 'Member'
    contact = getattr(settings, 'CONTACT_EMAIL', settings.DEFAULT_FROM_EMAIL)

    lines = [
        f"Dear {name},",
        "",
    ]
    if is_paid:
        lines += [
            f"Your ELTAN membership for {subscription.eltan_year} is confirmed. "
            "This email is your receipt.",
        ]
    else:
        lines += [
            f"We have received your ELTAN membership subscription for {subscription.eltan_year}. "
            "This email is your evidence of subscription while we verify your payment.",
        ]
    lines += [
        "",
        f"Membership type: {subscription.membership_type}",
        f"ELTAN year: {subscription.eltan_year}",
    ]
    if subscription.period_start and subscription.period_end:
        lines.append(
            f"Membership period: {subscription.period_start:%B %d, %Y} to {subscription.period_end:%B %d, %Y}"
        )
    if subscription.payment_amount is not None:
        lines.append(f"Amount: NGN {subscription.payment_amount:,.2f}")
    if subscription.state_chapter:
        lines.append(f"State chapter: {subscription.state_chapter}")
    if subscription.payment_id:
        lines.append(f"Payment reference: {subscription.payment_id}")
    if member.eltan_number:
        lines.append(f"Membership number: #00{member.eltan_number}")

    lines += [
        "",
        (
            "Your certificate becomes available on your dashboard once your qualification "
            "certificate has been approved."
            if is_paid else
            "Our team will verify your payment and confirm your membership by email."
        ),
        "",
        f"Questions? Contact us at {contact}.",
        "",
        "ELTAN — English Language Teachers Association of Nigeria",
    ]
    return "\n".join(lines)


@login_required
def subscribe_past_year(request, eltan_year):
    # Accept either spelling in the URL, look the year up canonically.
    eltan_year = normalize_eltan_year(eltan_year)
    eltan_year_setting = get_object_or_404(ELTANYearSetting, eltan_year=eltan_year)

    # Check if user already subscribed for this year
    existing = Subscription.objects.filter(user=request.user, eltan_year=eltan_year).first()
    if existing:
        if existing.payment_status != 'paid':
            return redirect('complete_subscription_payment', subscription_id=existing.id)
        
        messages.warning(request, f"You have already subscribed for ELTAN Year {eltan_year}.")
        return redirect('list_certificates')

    # Create new unpaid subscription
    Subscription.objects.create(
        user=request.user,
        eltan_year=eltan_year,
        start_date=eltan_year_setting.start_date,
        end_date=eltan_year_setting.end_date,
        payment_status='pending', 
        membership_type='Renew Membership',  
        
    )
    
    messages.success(request, f"Subscription created for ELTAN Year {eltan_year}. Please complete payment.")
    return redirect('list_certificates')


# @login_required
# def subscribe_past_year(request, eltan_year):
#     user = request.user
#     current_date = timezone.localdate()

#     # Check if the user has an active subscription for the current ELTAN Year
#     active_subscription = Subscription.objects.filter(
#         user=user,
#         start_date__lte=current_date,
#         end_date__gte=current_date,
#         payment_status='paid'
#     ).exists()

#     if not active_subscription:
#         messages.error(request, "You must have an active subscription for the current ELTAN Year before subscribing to past years.")
#         return redirect('list_certificates')

#     # Ensure the requested year is within the allowed range (up to 5 years prior)
#     latest_eltan_year = ELTANYearSetting.objects.order_by('-eltan_year').first()
#     if latest_eltan_year:
#         latest_start_year = int(latest_eltan_year.eltan_year.split('/')[0])
#         allowed_past_years = [f"{year}/{year+1}" for year in range(latest_start_year - 5, latest_start_year)]
#     else:
#         allowed_past_years = []

#     if eltan_year not in allowed_past_years:
#         messages.error(request, "You can only subscribe for past ELTAN Years up to 5 years prior.")
#         return redirect('list_certificates')

#     # Check if the user already has a subscription for this past year
#     existing_subscription = Subscription.objects.filter(user=user, eltan_year=eltan_year).first()
#     if existing_subscription:
#         if existing_subscription.payment_status != 'paid':
#             return redirect('complete_subscription_payment', subscription_id=existing_subscription.id)
#         else:
#             messages.info(request, f"You already have a subscription for ELTAN year {eltan_year}.")
#             return redirect('list_certificates')

#     # Create new subscription for past ELTAN Year
#     subscription = Subscription.objects.create(
#         user=user,
#         eltan_year=eltan_year,
#         membership_type='Renew Membership',
#         payment_status='pending',
#         start_date=calculate_start_date(eltan_year),
#         end_date=calculate_end_date(eltan_year)
#     )

#     return redirect('complete_subscription_payment', subscription_id=subscription.id)


def calculate_start_date(eltan_year):
    """Start date for an ELTAN year, from its configured row when there is one."""
    start_date, _ = ELTANYearSetting.dates_for(eltan_year)
    return start_date

def calculate_end_date(eltan_year):
    """End date for an ELTAN year, from its configured row when there is one."""
    _, end_date = ELTANYearSetting.dates_for(eltan_year)
    return end_date
    

@login_required
def complete_subscription_payment(request, subscription_id):
    """Pay for a subscription that is still pending (e.g. a past ELTAN year).

    Bank transfer is handled here and updates *this* subscription; the old page
    posted to the subscribe view instead, which could create a second record.
    Paystack goes through initiate_subscription_payment, which already updates
    the pending subscription for the same year.
    """
    subscription = Subscription.objects.filter(id=subscription_id, user=request.user).first()
    if subscription is None:
        messages.error(request, "Subscription not found or you don't have permission to access it.")
        return redirect('list_certificates')
    if subscription.payment_status == 'paid':
        messages.info(request, f"ELTAN year {subscription.eltan_year} is already paid for.")
        return redirect('list_certificates')

    form = SubscriptionForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        membership_type = form.cleaned_data.get('membership_type')
        subscription.membership_type = membership_type
        subscription.payment_proof = form.cleaned_data.get('payment_proof')
        # The amount follows the membership type, as it does for a new subscription.
        subscription.payment_amount = MEMBERSHIP_FEES.get(membership_type, subscription.payment_amount)
        subscription.state_chapter = form.cleaned_data.get('state_chapter')
        if form.cleaned_data.get('qualification_certificate'):
            subscription.qualification_certificate = form.cleaned_data['qualification_certificate']
        subscription.payment_status = 'pending'  # for admin review
        subscription.save()
        send_subscription_receipt(subscription)
        return redirect('subscription_pending')

    return _subscribe_page(request, form, completing=subscription)

# --------------------------------------------------


@login_required
def subscribe_success(request):
    from frontend.inertia import render_page
    return render_page(request, 'Member/SubscriptionOutcome', {'outcome': 'paid'}, title='Membership confirmed')


@login_required
def subscribe_pending(request):
    from frontend.inertia import render_page
    return render_page(request, 'Member/SubscriptionOutcome', {'outcome': 'pending'}, title='Application received')


# Here we wrote the logic for all conference related components



########################## Conference Views
#
# React pages (Conferences/*). The money stays on the server: the fee is worked
# out in initiate_conference_registration from the registration type, which is
# itself checked here against who is asking.

def _conference_card(conference):
    from frontend import serializers as ser
    return {
        'id': conference.pk, 'title': conference.title, 'theme': conference.theme,
        'start': conference.start_date, 'end': conference.end_date, 'venue': conference.venue,
        'image': ser.media_url(conference.image),
        'open': conference.is_open_for_registration,
        'url': reverse('conference_detail', args=[conference.pk]),
    }


def _conference_fees(conference):
    money = lambda value: float(value) if value is not None else None
    return {
        'earlyBird': conference.is_early_bird_active,
        'earlyBirdEnds': conference.early_bird_end,
        'member': money(conference.member_fee),
        'memberEarly': money(conference.member_early_bird_fee),
        'nonMember': money(conference.non_member_fee),
        'nonMemberEarly': money(conference.non_member_early_bird_fee),
        'international': money(conference.international_delegate_fee),
        'virtual': money(conference.virtual_attendee_fee),
    }


def _conference_contact(conference):
    return {'name': conference.contact_name, 'email': conference.contact_email, 'phone': conference.contact_phone}


def conference_list(request):
    """Public view for listing conferences"""
    from frontend.inertia import render_page

    today = timezone.localdate()
    active = EltanConference.objects.filter(is_active=True, end_date__gte=today).first()
    past = EltanConference.objects.filter(end_date__lt=today).order_by('-start_date')[:12]
    return render_page(request, 'Conferences/List', {
        'active': _conference_card(active) if active else None,
        'past': [_conference_card(c) for c in past],
        'lookupUrl': reverse('certificate_lookup'),
    }, title='Conferences', description='The ELTAN annual conference: dates, themes, registration and past conferences.')


def _registration_type(request):
    """Which fee applies. Only a subscribed member may take the member rate."""
    is_member = request.user.is_authenticated and getattr(request.user, 'is_subscribed', False)
    asked = request.POST.get('registration_type') or {
        'international': 'non_member2', 'virtual': 'virtual',
    }.get(request.GET.get('type'), '')
    if asked in ('non_member2', 'virtual', 'non_member'):
        return asked
    return 'member' if is_member else 'non_member'


def conference_register(request, pk):
    from frontend.forms import form_schema
    from frontend.inertia import location, render_page

    conference = get_object_or_404(EltanConference, pk=pk)
    registration_type = _registration_type(request)

    def prepared(form):
        form.order_fields(['first_name', 'last_name', 'email', 'phone', 'is_presenting'])
        for name in ('first_name', 'last_name', 'email', 'phone'):
            form.fields[name].required = True
        form.fields['is_presenting'].label = 'I will be presenting a paper'
        form.fields['is_presenting'].help_text = (
            'Your abstract or paper goes in separately, through the call for papers.'
        )
        return form

    if request.method == 'POST':
        form = prepared(ConferenceRegistrationForm(request.POST))
        if form.is_valid():
            email = form.cleaned_data.get('email') or ''
            first_name = form.cleaned_data.get('first_name') or ''
            last_name = form.cleaned_data.get('last_name') or ''
            phone = form.cleaned_data.get('phone') or ''

            # Fall back to the signed-in user's own details for anything left blank.
            if request.user.is_authenticated:
                email = email or request.user.email
                first_name = first_name or request.user.first_name
                last_name = last_name or request.user.last_name

            if not email or '@' not in email:
                messages.error(request, "A valid email address is required to proceed.")
                return redirect(request.get_full_path())

            # Kept in the session for the payment hand-off that follows.
            request.session['registration_data'] = {
                'is_presenting': form.cleaned_data['is_presenting'],
                'email': email,
                'first_name': first_name,
                'last_name': last_name,
                'phone': phone,
                'registration_type': registration_type,
            }
            request.session.modified = True
            # A full page load: the next stop is Paystack.
            return location(request, reverse('initiate_conference_registration', args=[conference.pk]))
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                'email': request.user.email,
                'first_name': request.user.first_name,
                'last_name': request.user.last_name,
            }
        form = prepared(ConferenceRegistrationForm(initial=initial))
    existing = None
    if request.user.is_authenticated:
        existing = EltanConferenceRegistration.objects.filter(
            conference=conference, user=request.user, payment_status='completed',
        ).first()
    return render_page(request, 'Conferences/Register', {
        'conference': _conference_card(conference),
        'fees': _conference_fees(conference),
        'contact': _conference_contact(conference),
        'registrationType': registration_type,
        'isMember': bool(request.user.is_authenticated and getattr(request.user, 'is_subscribed', False)),
        'form': form_schema(form),
        'action': request.get_full_path(),
        'registeredUrl': reverse('conference_registration_detail', args=[existing.pk]) if existing else None,
    }, title=f'Register: {conference.title}')


def initiate_conference_registration(request, pk):
    conference = get_object_or_404(EltanConference, pk=pk)
    registration_data = request.session.get('registration_data', {})
    
    
    # Log initial data
    logger.info(f"Starting registration with data: {registration_data}")
    
    try:
        # Validate required fields
        email = registration_data.get('email', '')
        logger.info(f"Email from registration data: {email}")
        
        if not email or '@' not in email:
            raise ValueError("Valid email address is required")

        # Get first_name and last_name
        first_name = registration_data.get('first_name', '')  
        last_name = registration_data.get('last_name', '')
        phone = registration_data.get('phone', '')
        
        logger.info(f"Processing registration for {email} ({first_name} {last_name})")
        
        # Calculate amount
        if registration_data.get('registration_type') == 'member':
            base_fee = conference.member_early_bird_fee if conference.is_early_bird_active else conference.member_fee
        elif registration_data.get('registration_type') == 'non_member2':
            base_fee = conference.international_delegate_fee
        elif registration_data.get('registration_type') == 'virtual':
            base_fee = conference.virtual_attendee_fee
        else:
            base_fee = conference.non_member_early_bird_fee if conference.is_early_bird_active else conference.non_member_fee

            
        logger.info(f"Calculated base fee: {base_fee}")
        
        amount = base_fee.quantize(Decimal('0.00'), rounding=ROUND_HALF_UP)
        if amount <= Decimal('0.00'):
            raise ValueError("Invalid fee configuration")
            
        logger.info(f"Final amount: {amount}")

        # Generate payment reference
        payment_reference = str(uuid.uuid4())
        
        # Create registration defaults
        registration_defaults = {
            'payment_reference': payment_reference,
            'amount_paid': amount,
            'payment_status': 'pending',
            'is_presenting': registration_data.get('is_presenting', False),
            'email': email,
            'phone':phone,
            'first_name': first_name,
            'last_name': last_name,
            'registration_type': registration_data.get('registration_type', 'non_member'),
        }
        
        logger.info(f"Registration defaults prepared: {registration_defaults}")

        try:
            if request.user.is_authenticated:
                registration, created = EltanConferenceRegistration.objects.update_or_create(
                    conference=conference,
                    user=request.user,
                    defaults=registration_defaults
                )
            else:
                registration, created = EltanConferenceRegistration.objects.update_or_create(
                    conference=conference,
                    email=email,
                    defaults=registration_defaults
                )
            logger.info(f"Registration {'created' if created else 'updated'} with ID: {registration.pk}")
        except Exception as e:
            logger.error(f"Database error creating registration: {str(e)}")
            raise

        # Prepare Paystack request
        success_url = request.build_absolute_uri(
            reverse('payment_success')
        )
        
        headers = {
            "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "email": email,
            "amount": int(amount * 100),
            "reference": payment_reference,
            "callback_url": success_url,
            "return_url": success_url,
            "reference": payment_reference,
            "currency": "NGN",
            "metadata": {
                "conference_id": conference.pk,
                "registration_id": registration.pk
            }
        }
        
        logger.info(f"Preparing Paystack request with payload: {payload}")

        # Initialize Paystack transaction
        response = requests.post(
            "https://api.paystack.co/transaction/initialize",
            headers=headers,
            json=payload
        )
        response.raise_for_status()
        response_data = response.json()
        
        
        logger.info(f"Success URL: {success_url}")
        logger.info(f"Paystack response: {response_data}")
        
        return redirect(response_data['data']['authorization_url'])
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Paystack API Error: {str(e)}")
        try:
            logger.error(f"Paystack response body: {e.response.text if hasattr(e, 'response') and e.response is not None else 'N/A'}")
        except Exception:
            pass
        messages.error(request, "Payment service temporarily unavailable. Please try again.")
    except KeyError as e:
        logger.error(f"Missing key in Paystack response: {str(e)}")
        messages.error(request, "Payment processing error. Please try again.")
    except ValueError as e:
        logger.error(f"Validation Error: {str(e)}")
        messages.error(request, str(e))
    except Exception as e:
        logger.critical(f"Unexpected Error: {type(e).__name__}: {str(e)}", exc_info=True)
        messages.error(request, "An unexpected error occurred. Please try again.")

    return redirect('conference_register', pk=pk)
    
############ SEnd Registration Email ####################    


def send_registration_receipt(registration, connection=None):
    """Send the ticket/receipt email for a confirmed registration.

    Returns ``(ok, error)``. The outcome is recorded on the registration so a
    failed send is visible in the admin and on the staff verification page
    instead of vanishing — previously this was fired into a background thread
    and nobody ever learned that the attendee got nothing.

    Pass ``connection`` to reuse one open SMTP connection across a bulk run.

    Never raises: a mail problem must not break a confirmed payment.
    """
    try:
        recipient = registration.contact_email
        if not recipient:
            error = "No email address on this registration."
            logger.error(f"No email address for registration {registration.pk}; skipping receipt.")
            registration.receipt_error = error
            registration.save(update_fields=['receipt_error'])
            return False, error

        # A ticket id must exist before the receipt goes out (legacy rows may not have one)
        if not registration.ticket_id:
            registration.ticket_id = registration.generate_ticket_id()
            registration.save(update_fields=['ticket_id'])

        context = {
            'registration': registration,
            'ticket_id': registration.ticket_id,
            'current_date': timezone.now(),
            'year': datetime.now().year,
            'contact_email': getattr(settings, 'CONTACT_EMAIL', settings.DEFAULT_FROM_EMAIL),
            # Built from SITE_URL rather than a request: this runs from webhooks,
            # admin actions and background threads where there is no request.
            'certificate_url': (
                getattr(settings, 'SITE_URL', '').rstrip('/') + reverse('certificate_lookup')
            ),
        }
        html_content = render_to_string('emails/conference_receipt.html', context)

        subject = f'Registration Confirmation - {registration.conference.title}'
        if registration.ticket_id:
            subject += f' — Ticket {registration.ticket_id}'

        message = build_html_email(
            subject=subject,
            html_body=html_content,
            to=recipient,
            text_body=_receipt_text_body(registration),
        )
        if connection is not None:
            message.connection = connection

        # Sent synchronously (with EMAIL_TIMEOUT as the guard) so the result is
        # real: a ticket the attendee paid for is not something to fire and forget.
        ok, error = send_now(message)
    except Exception as e:
        ok, error = False, f"{type(e).__name__}: {e}"
        logger.error(f"Failed to build registration receipt for #{registration.pk}: {error}")

    if ok:
        registration.receipt_sent_at = timezone.now()
        registration.receipt_error = ''
        logger.info(f"Registration receipt sent to {registration.contact_email} (#{registration.pk})")
    else:
        registration.receipt_error = (error or 'Unknown mail error.')[:2000]
        logger.error(f"Registration receipt FAILED for #{registration.pk}: {error}")

    registration.save(update_fields=['receipt_sent_at', 'receipt_error'])
    return ok, error


def send_receipts_bulk(registrations, throttle_seconds=0.6):
    """Email tickets/receipts to many registrations over ONE SMTP connection.

    Returns ``(sent, failed)``. Each registration records its own outcome, so a
    run that is cut short (worker recycled, provider cap hit) leaves the
    stragglers marked "not sent" and simply running it again picks up where it
    stopped — nothing is sent twice and nothing is lost.
    """
    registrations = list(registrations)
    if not registrations:
        return 0, 0

    try:
        connection = get_connection()
        connection.open()
    except Exception as e:
        error = f"Could not open SMTP connection: {type(e).__name__}: {e}"
        logger.error(error)
        EltanConferenceRegistration.objects.filter(
            pk__in=[r.pk for r in registrations]
        ).update(receipt_error=error[:2000])
        return 0, len(registrations)

    sent = failed = 0
    try:
        for registration in registrations:
            ok, _ = send_registration_receipt(registration, connection=connection)
            if ok:
                sent += 1
            else:
                failed += 1
            # Stay gentle on the provider's rate limit.
            if throttle_seconds:
                time.sleep(throttle_seconds)
    finally:
        try:
            connection.close()
        except Exception:
            pass

    logger.info(f"Bulk ticket run complete: {sent} sent, {failed} failed.")
    return sent, failed


def _send_receipts_in_background(registration_ids):
    """Run a bulk ticket send off the request thread.

    A few hundred SMTP round-trips cannot happen inside a web request without
    the worker being killed for taking too long. The per-registration status
    recorded by send_receipts_bulk() is what makes this safe: the staff page
    shows progress on refresh, and re-running finishes anything left over.
    """
    def _run():
        try:
            registrations = EltanConferenceRegistration.objects.filter(
                pk__in=registration_ids
            ).select_related('conference', 'user')
            send_receipts_bulk(registrations)
        except Exception as e:
            logger.error(f"Background ticket run failed: {type(e).__name__}: {e}", exc_info=True)
        finally:
            # This thread has its own DB connection; don't leak it.
            db_connection.close()

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return thread


@staff_member_required
@require_POST
def send_conference_tickets(request):
    """Send tickets/receipts to every confirmed registration for a conference.

    'missing' (the default) targets only those who never received one — the
    normal catch-up. 'all' re-sends to every confirmed registration, for when
    the earlier emails went out broken.
    """
    redirect_to = _staff_next(request)
    conference_id = request.POST.get('conference') or ''
    scope = request.POST.get('scope', 'missing')

    registrations = EltanConferenceRegistration.objects.filter(
        payment_status='completed'
    ).select_related('conference', 'user')

    if conference_id:
        registrations = registrations.filter(conference_id=conference_id)
    if scope != 'all':
        registrations = registrations.filter(receipt_sent_at__isnull=True)

    # Someone with no address on file can never be emailed; report them
    # separately rather than counting them as a failure on every single run.
    addressable = [r for r in registrations if r.contact_email]
    unaddressable = len(registrations) - len(addressable)

    if not addressable:
        if scope == 'all' and not unaddressable:
            messages.info(request, "There are no confirmed registrations for this selection.")
        elif scope != 'all':
            messages.success(
                request,
                "Every confirmed registration with an email address has already received its ticket.",
            )
        if unaddressable:
            messages.warning(
                request,
                f"{unaddressable} confirmed registration(s) have no email address on file and cannot be emailed.",
            )
        return redirect(redirect_to)

    # Small batches finish well inside a request, so send them inline and give
    # staff the real result instead of an unhelpful "started" message.
    if len(addressable) <= BULK_TICKET_INLINE_LIMIT:
        sent, failed = send_receipts_bulk(addressable)
        if sent:
            messages.success(request, f"{sent} ticket email(s) sent.")
        if failed:
            messages.error(
                request,
                f"{failed} ticket email(s) failed — open a row to see why, or run "
                f"'python manage.py test_email' to check the mail settings.",
            )
    else:
        _send_receipts_in_background([r.pk for r in addressable])
        messages.info(
            request,
            f"Sending {len(addressable)} ticket email(s) in the background. "
            "Refresh this page to watch the 'Ticket sent' badges update; "
            "running this again later will pick up anything that did not go out.",
        )

    if unaddressable:
        messages.warning(
            request,
            f"{unaddressable} confirmed registration(s) were skipped — no email address on file.",
        )

    return redirect(redirect_to)


def _receipt_text_body(registration):
    """Plain-text version of the receipt, for clients that don't render HTML."""
    conference = registration.conference
    name = f"{registration.first_name or ''} {registration.last_name or ''}".strip()
    if not name and registration.user:
        name = f"{registration.user.first_name} {registration.user.last_name}".strip()
    contact = getattr(settings, 'CONTACT_EMAIL', settings.DEFAULT_FROM_EMAIL)

    lines = [
        f"Dear {name or 'Participant'},",
        "",
        f"Your payment for {conference.title} is confirmed. This email is your receipt and ticket.",
        "",
        f"Ticket ID: {registration.ticket_id or '—'}",
        f"Amount paid: NGN {registration.amount_paid:,.2f}",
        f"Registration type: {registration.get_registration_type_display()}",
        f"Dates: {conference.start_date:%d %b %Y} – {conference.end_date:%d %b %Y}",
        f"Venue: {conference.venue or '—'}",
    ]
    reference = registration.paystack_ref or registration.payment_reference
    if reference:
        lines.append(f"Payment reference: {reference}")
    certificate_url = getattr(settings, 'SITE_URL', '').rstrip('/') + reverse('certificate_lookup')
    lines += [
        "",
        "Please keep your Ticket ID safe — you may be asked to present it at the event.",
        "",
        "Your Certificate of Participation will be available to download once the "
        "conference has ended.",
    ]
    if registration.user:
        lines.append("You will find it on your ELTAN dashboard.")
    else:
        lines.append(
            f"Get it at {certificate_url} using this email address and your Ticket ID."
        )
    lines += [
        "",
        f"Questions? Contact us at {contact}.",
        "",
        "English Language Teachers Association of Nigeria (ELTAN)",
    ]
    return "\n".join(lines)


################## Payment Success views
@csrf_exempt
def _payment_result(request, registration):
    """After Paystack: the attendee's ticket, or where the payment stands."""
    from frontend.inertia import render_page

    conference = registration.conference
    return render_page(request, 'Conferences/PaymentResult', {
        'conference': _conference_card(conference),
        'registration': {
            'paid': registration.payment_status == 'completed',
            'ticket': registration.ticket_id or '',
            'receiptSentTo': registration.contact_email if registration.receipt_sent_at else '',
            'reference': registration.paystack_ref or registration.payment_reference or '',
            'detailUrl': reverse('conference_registration_detail', args=[registration.pk])
            if request.user.is_authenticated and registration.user_id == request.user.pk else None,
        },
    }, title='Registration confirmed' if registration.payment_status == 'completed' else 'Registration', noindex=True)


def payment_success(request):
    payment_ref = request.GET.get('reference') or request.POST.get('reference')
    internal_ref = request.GET.get('payment_ref') or payment_ref
    
    logger.info(f"Payment success called with payment_ref: {payment_ref}, internal_ref: {internal_ref}")
    
    try:
        # Look the registration up by reference regardless of payment_status. Filtering
        # on 'pending' meant a refresh of this page (or a webhook that got there first)
        # made an already-paid registration look missing, and the attendee was shown
        # "Invalid registration reference" instead of their ticket.
        registration = None
        for ref in (internal_ref, payment_ref):
            if ref:
                registration = EltanConferenceRegistration.objects.filter(payment_reference=ref).first()
                if registration:
                    break

        if not registration:
            logger.error(f"Registration not found for refs - payment: {payment_ref}, internal: {internal_ref}")
            raise EltanConferenceRegistration.DoesNotExist()

        if registration.payment_status == 'completed':
            # Already confirmed (refresh, or the webhook beat us here). Show the
            # ticket, and send the receipt if it never actually went out.
            if registration.receipt_pending:
                send_registration_receipt(registration)
            return _payment_result(request, registration)

        # Verify transaction with Paystack
        headers = {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"}
        verify_url = f"https://api.paystack.co/transaction/verify/{payment_ref}"
        
        logger.info(f"Verifying payment with Paystack: {verify_url}")
        response = requests.get(verify_url, headers=headers)
        response.raise_for_status()
        verification = response.json()
        logger.info(f"Paystack verification response: {verification}")

        # Validate payment details
        if verification['data']['status'] != 'success':
            logger.error(f"Payment not successful: {verification['data']['status']}")
            raise ValueError("Payment not successful")

        received_amount = verification['data']['amount']
        expected_amount = int(registration.amount_paid * 100)
        # Accept overpayment: Paystack's transaction fee is often added on top, so
        # the amount received can legitimately exceed the ticket price. Only reject
        # genuine underpayment.
        if received_amount < expected_amount:
            logger.error(f"Underpayment: received {received_amount}, expected {expected_amount}")
            raise ValueError(
                f"Payment is short: received ₦{received_amount / 100:,.2f}, "
                f"expected ₦{expected_amount / 100:,.2f}."
            )

        received_email = verification['data']['customer']['email']
        if received_email.lower() != registration.email.lower():
            logger.error(f"Email mismatch: received {received_email}, registration {registration.email}")
            raise ValueError(f"Email mismatch: {received_email} vs {registration.email}")

        # Update registration (issues a ticket id, records verification timestamp)
        registration.mark_completed(paystack_ref=payment_ref)

        logger.info(f"Registration {registration.id} payment completed successfully")

        # Clear session data
        if 'registration_data' in request.session:
            del request.session['registration_data']
        
        ok, error = send_registration_receipt(registration)
        if not ok:
            # Payment is done — say so, but be honest that the email did not arrive
            # rather than leaving the attendee waiting for one that never comes.
            logger.error(f"Failed to send registration receipt for #{registration.pk}: {error}")
            messages.warning(
                request,
                f"Your payment is confirmed and your ticket is {registration.ticket_id}, but we could "
                "not email your receipt. Please save your ticket ID and contact us if you need a copy.",
            )

        messages.success(request, "Registration payment completed successfully!")
        return _payment_result(request, registration)

    except EltanConferenceRegistration.DoesNotExist:
        logger.error(f"Registration not found. Payment ref: {payment_ref}, Internal ref: {internal_ref}")
        messages.error(request, "Invalid registration reference")
    except requests.exceptions.RequestException as e:
        logger.error(f"Paystack verification failed: {str(e)}")
        messages.error(request, "Payment verification failed")
    except ValueError as e:
        logger.error(f"Payment validation error: {str(e)}")
        messages.error(request, str(e))
    except Exception as e:
        logger.critical(f"Unexpected error in payment processing: {str(e)}", exc_info=True)
        messages.error(request, "An unexpected error occurred while processing your payment")

    return redirect('conference_list')
    

    

@csrf_exempt
def paystack_webhook(request):
    if request.method == 'POST':
        payload = request.body
        signature = request.headers.get('x-paystack-signature')
        
        # Verify signature
        computed_signature = hmac.new(
            settings.PAYSTACK_SECRET_KEY.encode('utf-8'),
            payload,
            digestmod=hashlib.sha512
        ).hexdigest()

        if not hmac.compare_digest(computed_signature, signature):
            return HttpResponse(status=400)

        reference = None
        try:
            event = json.loads(payload)
            if event['event'] == 'charge.success':
                data = event['data']
                metadata = data.get('metadata') or {}

                # Paystack sends every charge on the account to this one URL, so
                # event registrations arrive here too. They are handed to the
                # events app before anything below looks for a conference.
                from events import services as event_services
                if event_services.is_event_payment(data):
                    event_services.apply_paystack_charge(data)
                    return HttpResponse(status=200)

                # JELTAN article processing charges, likewise: recorded here
                # even when the author never returns from Paystack.
                from journal import payments as journal_payments
                if journal_payments.handle_webhook(event):
                    return HttpResponse(status=200)

                # The transaction reference we send to Paystack IS the registration's
                # payment_reference. This used to read metadata['internal_ref'], a key
                # nothing ever sets, so every webhook raised KeyError and no ticket was
                # ever issued for a payer who closed the tab before the redirect.
                reference = data.get('reference')
                registration = None
                if metadata.get('registration_id'):
                    registration = EltanConferenceRegistration.objects.filter(
                        pk=metadata['registration_id']
                    ).first()
                if not registration and reference:
                    registration = EltanConferenceRegistration.objects.filter(
                        models.Q(payment_reference=reference) | models.Q(paystack_ref=reference)
                    ).first()

                if not registration:
                    logger.error(f"Webhook registration not found for reference: {reference}")
                    return HttpResponse(status=200)

                # Accept overpayment (Paystack's fee is often added on top); only a
                # genuine shortfall should block confirmation.
                if data.get('amount', 0) >= int(registration.amount_paid * 100):
                    if registration.payment_status != 'completed':
                        registration.mark_completed(paystack_ref=reference)
                        logger.info(f"Webhook completed registration #{registration.pk} ({reference})")
                    if registration.receipt_pending:
                        send_registration_receipt(registration)
                else:
                    logger.error(
                        f"Webhook underpayment for #{registration.pk}: received {data.get('amount')}, "
                        f"expected {int(registration.amount_paid * 100)}"
                    )

        except json.JSONDecodeError:
            logger.error("Invalid JSON payload")
        except KeyError as e:
            logger.error(f"Missing key in webhook payload: {str(e)}")
        except Exception as e:
            logger.error(f"Webhook processing error: {str(e)}", exc_info=True)

        return HttpResponse(status=200)
    return HttpResponse(status=405)


###### End Registration Init #####


##################### Staff Conference Payment Verification #####################

@staff_member_required
def conference_verification(request):
    """Staff page listing conference registrations so payments can be verified/confirmed."""
    # Default to the current open conference unless the staff explicitly chose one
    # (an explicit empty value means "All conferences").
    if 'conference' in request.GET:
        conference_id = request.GET.get('conference') or ''
    else:
        active_conference = EltanConference.objects.filter(
            is_active=True,
            end_date__gte=timezone.localdate(),
        ).first()
        conference_id = str(active_conference.pk) if active_conference else ''
    status = request.GET.get('status', 'pending')
    query = (request.GET.get('q') or '').strip()

    registrations = EltanConferenceRegistration.objects.select_related(
        'conference', 'user', 'verified_by'
    )

    if conference_id:
        registrations = registrations.filter(conference_id=conference_id)
    if status and status != 'all':
        registrations = registrations.filter(payment_status=status)
    if query:
        registrations = registrations.filter(
            models.Q(email__icontains=query)
            | models.Q(first_name__icontains=query)
            | models.Q(last_name__icontains=query)
            | models.Q(user__email__icontains=query)
            | models.Q(user__first_name__icontains=query)
            | models.Q(user__last_name__icontains=query)
            | models.Q(payment_reference__icontains=query)
            | models.Q(paystack_ref__icontains=query)
            | models.Q(ticket_id__icontains=query)
        )

    registrations = registrations.order_by('-registered_at')

    # Summary counts scoped to the selected conference (independent of the status filter)
    scope = EltanConferenceRegistration.objects.all()
    if conference_id:
        scope = scope.filter(conference_id=conference_id)
    summary = scope.aggregate(
        total=models.Count('id'),
        pending=models.Count('id', filter=models.Q(payment_status='pending')),
        completed=models.Count('id', filter=models.Q(payment_status='completed')),
        failed=models.Count('id', filter=models.Q(payment_status='failed')),
        revenue=models.Sum('amount_paid', filter=models.Q(payment_status='completed')),
        # Confirmed payers whose ticket email never went out — the number that
        # matters when mail has been misbehaving.
        tickets_unsent=models.Count(
            'id',
            filter=models.Q(payment_status='completed', receipt_sent_at__isnull=True),
        ),
    )

    from frontend.inertia import render_page

    def row(r):
        reference = r.paystack_ref or r.payment_reference or ''
        name = f'{r.user.first_name} {r.user.last_name}' if r.user_id else f'{r.first_name} {r.last_name}'
        return {
            'id': r.pk, 'name': name.strip() or r.contact_email, 'email': r.contact_email or '', 'phone': r.phone or '',
            'conference': r.conference.title, 'type': r.get_registration_type_display(),
            'amount': float(r.amount_paid or 0), 'reference': reference,
            'proofUrl': r.payment_proof.url if r.payment_proof else None,
            'status': r.payment_status, 'ticket': r.ticket_id or '', 'registeredAt': r.registered_at,
            'ticketSent': bool(r.receipt_sent_at), 'ticketError': (r.receipt_error or '')[:200],
            'verifiedBy': (r.verified_by.get_full_name() or r.verified_by.email) if r.verified_by_id else '',
            'urls': {
                'confirm': reverse('confirm_conference_payment', args=[r.pk]),
                'reject': reverse('reject_conference_payment', args=[r.pk]),
                'resend': reverse('resend_conference_ticket', args=[r.pk]),
            },
        }

    total = registrations.count()
    page = max(1, int(request.GET.get('page') or 1)) if (request.GET.get('page') or '1').isdigit() else 1
    per_page = 50
    rows = registrations[(page - 1) * per_page: page * per_page]
    return render_page(request, 'Staff/ConferencePayments', {
        'registrations': [row(r) for r in rows],
        'page': page, 'pages': max(1, -(-total // per_page)), 'count': total,
        'conferences': [{'id': c.pk, 'label': f'{c.title} ({c.start_date:%Y})'}
                        for c in EltanConference.objects.order_by('-start_date')],
        'filters': {'conference': conference_id, 'status': status, 'q': query},
        'summary': {key: float(value or 0) if key == 'revenue' else (value or 0) for key, value in summary.items()},
        'urls': {'sendTickets': reverse('send_conference_tickets'), 'self': reverse('conference_verification')},
    }, title='Conference payments', noindex=True)


def _staff_next(request):
    from frontend.inertia import safe_next
    return safe_next(request, reverse('conference_verification'))


def _verify_with_paystack(reference, registration):
    """Return (ok, message) after checking a reference against Paystack."""
    secret_key = (settings.PAYSTACK_SECRET_KEY or '').strip()
    if not secret_key or not secret_key.startswith('sk_'):
        logger.error("Paystack verification attempted but PAYSTACK_SECRET_KEY is not configured.")
        return False, (
            "Paystack is not configured on the server (missing/invalid secret key). "
            "Use 'Confirm Bank' to confirm a payment you have verified manually, "
            "or set PAYSTACK_SECRET_KEY and try again."
        )

    try:
        headers = {"Authorization": f"Bearer {secret_key}"}
        response = requests.get(
            f"https://api.paystack.co/transaction/verify/{reference}",
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
        data = response.json().get('data', {})
    except requests.exceptions.HTTPError as e:
        status_code = e.response.status_code if e.response is not None else None
        # Surface Paystack's own message so the cause is obvious to staff.
        gateway_msg = ''
        try:
            gateway_msg = e.response.json().get('message', '')
        except Exception:
            pass
        logger.error(f"Paystack verify HTTP {status_code} for {reference}: {gateway_msg or str(e)}")
        if status_code == 401:
            return False, (
                "Paystack rejected the server's secret key (401). The key is wrong or "
                "is a test key being used on live data. Use 'Confirm Bank' to confirm manually."
            )
        if status_code == 404:
            return False, f"Paystack has no transaction for reference '{reference}'."
        return False, (
            f"Paystack verification failed ({status_code}). "
            f"{gateway_msg or 'Please try again or use Confirm Bank.'}"
        )
    except requests.exceptions.RequestException as e:
        logger.error(f"Paystack verify failed for {reference}: {str(e)}")
        return False, "Could not reach Paystack to verify this payment. Please try again."

    if data.get('status') != 'success':
        return False, (
            f"Paystack reports this payment as '{data.get('status', 'unknown')}', so it "
            "cannot be confirmed. If you have verified it some other way, use 'Confirm Bank'."
        )

    expected_amount = int(registration.amount_paid * 100)
    received_amount = data.get('amount') or 0
    # Accept overpayment (Paystack fee is often passed to the payer); only reject
    # a genuine shortfall.
    if received_amount < expected_amount:
        return False, (
            f"Payment is short: Paystack received ₦{received_amount / 100:,.2f} "
            f"but this registration expects ₦{registration.amount_paid:,.2f}."
        )
    return True, "Payment confirmed via Paystack."


@staff_member_required
@require_POST
def confirm_conference_payment(request, pk):
    """Confirm a pending payment. Auto-verifies Paystack when a reference exists;
    confirms a bank/manual payment on staff trust otherwise."""
    registration = get_object_or_404(EltanConferenceRegistration, pk=pk)
    redirect_to = _staff_next(request)

    if registration.payment_status == 'completed':
        messages.info(request, f"This registration is already confirmed (Ticket {registration.ticket_id}).")
        return redirect(redirect_to)

    method = request.POST.get('method', 'paystack')
    reference = registration.paystack_ref or registration.payment_reference

    if method == 'paystack':
        if not reference:
            messages.error(request, "No payment reference on this registration — use 'Confirm Bank Payment' instead.")
            return redirect(redirect_to)
        ok, msg = _verify_with_paystack(reference, registration)
        if not ok:
            messages.error(request, msg)
            return redirect(redirect_to)
        registration.mark_completed(verified_by=request.user, paystack_ref=reference)
    else:
        # Manual / bank transfer — confirmed on staff trust
        registration.mark_completed(verified_by=request.user)

    ok, error = send_registration_receipt(registration)
    if ok:
        messages.success(
            request,
            f"Payment confirmed. Ticket {registration.ticket_id} issued and emailed to {registration.contact_email}.",
        )
    else:
        messages.warning(
            request,
            f"Payment confirmed and Ticket {registration.ticket_id} issued, but the email could not be "
            f"sent: {error} Use 'Resend ticket' once the mail problem is fixed.",
        )

    return redirect(redirect_to)


@staff_member_required
@require_POST
def reject_conference_payment(request, pk):
    """Mark a registration's payment as failed."""
    registration = get_object_or_404(EltanConferenceRegistration, pk=pk)
    redirect_to = _staff_next(request)
    if registration.payment_status == 'completed':
        messages.error(request, "This registration is already confirmed and cannot be rejected here.")
        return redirect(redirect_to)
    registration.payment_status = 'failed'
    registration.save(update_fields=['payment_status'])
    messages.success(request, "Registration marked as failed.")
    return redirect(redirect_to)


@staff_member_required
@require_POST
def resend_conference_ticket(request, pk):
    """Re-send the ticket/receipt email for a confirmed registration."""
    registration = get_object_or_404(EltanConferenceRegistration, pk=pk)
    redirect_to = _staff_next(request)

    if registration.payment_status != 'completed':
        messages.error(request, "A ticket can only be sent for a confirmed payment.")
        return redirect(redirect_to)

    ok, error = send_registration_receipt(registration)
    if ok:
        messages.success(request, f"Ticket {registration.ticket_id} re-sent to {registration.contact_email}.")
    else:
        messages.error(request, f"The ticket email could not be sent: {error}")

    return redirect(redirect_to)


@login_required
def registration_detail(request, pk):
    """One of the signed-in member's conference registrations."""
    from frontend.inertia import render_page

    r = get_object_or_404(EltanConferenceRegistration.objects.select_related('conference'), pk=pk, user=request.user)
    certificate = getattr(r, 'certificate', None) if r.certificate_available else None
    return render_page(request, 'Conferences/Registration', {
        'conference': _conference_card(r.conference),
        'registration': {
            'paymentStatus': r.payment_status, 'presenting': r.is_presenting, 'ticket': r.ticket_id or '',
            'registeredAt': r.registered_at, 'type': r.get_registration_type_display(),
            'amount': float(r.amount_paid or 0), 'reference': r.paystack_ref or r.payment_reference or '',
            'paperTitle': r.paper_title or '', 'paperAbstract': r.paper_abstract or '',
            'proofUrl': r.payment_proof.url if r.payment_proof else None,
            'certificate': 'ready' if r.certificate_available else ('unpaid' if r.payment_status != 'completed' else 'pending'),
            'certificateName': r.participant_name if r.certificate_available else '',
            'certificateId': certificate.certificate_id if certificate else '',
            'certificateUrl': reverse('conference_certificate', args=[r.pk]) if r.certificate_available else None,
        },
        'backUrl': reverse('my_conferences'),
    }, title=f'Registration: {r.conference.title}')



@login_required
def my_conferences(request):
    """View for users to see their conference registrations"""
    registrations = (
        EltanConferenceRegistration.objects
        .filter(user=request.user)
        .select_related('conference')
    )

    from frontend import serializers as ser
    from frontend.inertia import render_page

    def row(r):
        c = r.conference
        return {
            'id': r.pk,
            'title': c.title, 'start': c.start_date, 'end': c.end_date, 'venue': c.venue,
            'image': ser.media_url(c.image),
            'paymentStatus': r.payment_status, 'ticket': r.ticket_id or '',
            'certificate': 'ready' if r.certificate_available else ('unpaid' if r.payment_status != 'completed' else 'pending'),
            'certificateName': r.participant_name if r.certificate_available else '',
            'certificateUrl': reverse('conference_certificate', args=[r.pk]) if r.certificate_available else None,
            'detailUrl': reverse('conference_registration_detail', args=[r.pk]),
        }

    return render_page(request, 'Member/Conferences', {
        'registrations': [row(r) for r in registrations.order_by('-conference__start_date')],
        'conferencesUrl': reverse('conference_list'),
        'lookupUrl': reverse('certificate_lookup'),
    }, title='My conferences')


# ---------------------------------------------------------------------------
# Certificates of Participation
#
# Members reach theirs from the dashboard. Non-members registered with nothing
# but an email address and a ticket id, so they get a public lookup page that
# accepts either the ticket id or — for the many people who will have lost it —
# an emailed, time-limited link.
# ---------------------------------------------------------------------------

# How long an emailed certificate link stays usable. Long enough to survive a
# slow inbox or a weekend, short enough that a forwarded mail does not hand out
# a permanent credential.
CERTIFICATE_LINK_MAX_AGE = 7 * 24 * 60 * 60  # seconds
CERTIFICATE_LINK_SALT = 'membership.conference_certificate'

# The public lookup form is unauthenticated, so failed attempts are throttled to
# keep it from being used to probe which email addresses registered. Only misses
# are counted: a school or conference venue behind one shared IP can have any
# number of people collect their own certificates without locking each other out.
CERTIFICATE_LOOKUP_MAX_MISSES = 15
CERTIFICATE_LOOKUP_WINDOW = 15 * 60  # seconds


def _certificate_verify_url(request, certificate):
    return request.build_absolute_uri(
        reverse('verify_conference_certificate', args=[certificate.certificate_id])
    )


def _certificate_pdf_response(request, registration):
    """Build the PDF download response for a registration, or raise.

    Issues the certificate record on first download — there is no point creating
    rows for people who never come to collect them.
    """
    certificate = registration.issue_certificate()
    verify_url = _certificate_verify_url(request, certificate)
    # Printed on the certificate itself, so keep it short enough to read.
    printed_verify = verify_url.split('://', 1)[-1]

    pdf = render_certificate(
        registration.conference,
        certificate.participant_name,
        certificate_id=certificate.certificate_id,
        verify_url=printed_verify,
    )
    certificate.record_download()

    response = HttpResponse(pdf, content_type='application/pdf')
    filename = certificate_filename(registration.conference, certificate.participant_name)
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def _serve_certificate(request, registration, fallback_url):
    """Run the eligibility checks, then serve the PDF or bounce with a message."""
    conference = registration.conference

    if registration.payment_status != 'completed':
        messages.error(
            request,
            "Your conference payment has not been confirmed yet, so your certificate "
            "is not available. Please contact us if you believe this is a mistake.",
        )
        return redirect(fallback_url)

    if not conference.certificates_available:
        messages.info(
            request,
            f"Certificates for {conference.title} have not been released yet. "
            "You will be able to download yours here once they are.",
        )
        return redirect(fallback_url)

    existing = getattr(registration, 'certificate', None)
    if existing and existing.is_revoked:
        messages.error(
            request,
            "This certificate has been withdrawn. Please contact ELTAN if you need help.",
        )
        return redirect(fallback_url)

    if not registration.participant_name:
        messages.error(
            request,
            "We do not have a name on file for this registration, so we cannot issue a "
            "certificate. Please update your profile or contact us.",
        )
        return redirect(fallback_url)

    try:
        return _certificate_pdf_response(request, registration)
    except CertificateTemplateError as exc:
        logger.error("Certificate artwork unavailable for conference %s: %s", conference.pk, exc)
        messages.error(
            request,
            "The certificate could not be produced because the artwork is missing. "
            "Our team has been notified — please try again later.",
        )
        return redirect(fallback_url)
    except Exception as exc:  # pragma: no cover - defensive
        logger.error(
            "Failed to render certificate for registration %s: %s",
            registration.pk, exc, exc_info=True,
        )
        messages.error(
            request,
            "Something went wrong while producing your certificate. Please try again, "
            "or contact us if it keeps happening.",
        )
        return redirect(fallback_url)


@login_required
def conference_certificate(request, pk):
    """Download the signed-in member's Certificate of Participation."""
    registration = get_object_or_404(
        EltanConferenceRegistration.objects.select_related('conference'),
        pk=pk, user=request.user,
    )
    return _serve_certificate(request, registration, 'my_conferences')


def _lookup_cache_key(request):
    ip = (
        request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip()
        or request.META.get('REMOTE_ADDR', 'unknown')
    )
    return f'certlookup:{ip}'


def _lookup_throttled(request):
    """True once this caller has missed too many times recently."""
    from django.core.cache import cache

    try:
        return cache.get(_lookup_cache_key(request), 0) >= CERTIFICATE_LOOKUP_MAX_MISSES
    except Exception:
        # A cache outage must not lock people out of their own certificates.
        return False


def _record_lookup_miss(request):
    """Count a lookup that matched nothing — the signal that someone is probing."""
    from django.core.cache import cache

    try:
        key = _lookup_cache_key(request)
        cache.set(key, cache.get(key, 0) + 1, CERTIFICATE_LOOKUP_WINDOW)
    except Exception:
        pass


def _eligible_registrations_for_email(email):
    """Confirmed registrations for ``email`` whose conference has released certificates.

    Non-members are matched on the email they typed into the registration form;
    members may have registered while signed in, so the account email counts too.
    """
    email = (email or '').strip()
    if not email:
        return EltanConferenceRegistration.objects.none()
    return (
        EltanConferenceRegistration.objects
        .select_related('conference', 'user')
        .filter(
            models.Q(email__iexact=email) | models.Q(user__email__iexact=email),
            payment_status='completed',
            conference__certificates_released=True,
        )
        .distinct()
    )


def _send_certificate_link_email(request, registrations, email):
    """Email time-limited download links for each eligible registration."""
    from django.core.signing import TimestampSigner

    signer = TimestampSigner(salt=CERTIFICATE_LINK_SALT)
    items = []
    for registration in registrations:
        token = signer.sign(str(registration.pk))
        items.append({
            'conference': registration.conference,
            'ticket_id': registration.ticket_id,
            'url': request.build_absolute_uri(
                reverse('conference_certificate_link', args=[token])
            ),
        })

    html = render_to_string('emails/certificate_link.html', {
        'items': items,
        'name': registrations[0].participant_name,
        'expiry_days': CERTIFICATE_LINK_MAX_AGE // (24 * 60 * 60),
        'year': timezone.localdate().year,
        'contact_email': getattr(settings, 'CONTACT_EMAIL', settings.DEFAULT_FROM_EMAIL),
    })

    lines = [
        f"Hello {registrations[0].participant_name},",
        "",
        "Here are the download links for your ELTAN Certificate(s) of Participation:",
        "",
    ]
    for item in items:
        lines.append(f"{item['conference'].title}")
        lines.append(f"  {item['url']}")
        lines.append("")
    lines.append(
        f"These links stop working after {CERTIFICATE_LINK_MAX_AGE // (24 * 60 * 60)} days. "
        "Request a new one from the certificate page if yours expires."
    )

    message = build_html_email(
        subject='Your ELTAN Certificate of Participation',
        html_body=html,
        to=email,
        text_body='\n'.join(lines),
    )
    return send_now(message)


def certificate_lookup(request):
    """Public page where anyone who attended finds their Certificate of Participation.

    Built for the people who have no dashboard to find it on: non-members who
    paid, attended, and were sent a ticket id. Members can use it too, though
    theirs is already waiting on their dashboard.

    The ticket id alone is the key. It is a unique, unguessable reference the
    attendee was emailed when their payment was confirmed, and asking for an
    email address alongside it turned a two-second job into a support ticket for
    everyone who registered under a colleague's address or misremembered which
    one they used. Failed lookups are rate-limited, which is what stops the id
    space being swept; see CERTIFICATE_LOOKUP_MAX_MISSES.

    Whoever has lost their ticket id can give an email address instead and be
    sent a signed link. That branch answers identically whether or not the
    address is on file, so it cannot be used to discover who attended.
    """
    conferences = EltanConference.objects.filter(certificates_released=True).order_by('-start_date')
    context = {
        'conferences': conferences,
        'email': '',
        'ticket_id': '',
    }

    def page():
        from frontend.inertia import render_page
        return render_page(request, 'Conferences/CertificateLookup', {
            'conferences': [c.title for c in conferences],
            'email': context['email'],
            'ticketId': context['ticket_id'],
            'action': reverse('certificate_lookup'),
            'conferencesUrl': reverse('my_conferences'),
        }, title='Download your conference certificate')

    if request.method != 'POST':
        return page()

    email = (request.POST.get('email') or '').strip()
    ticket_id = (request.POST.get('ticket_id') or '').strip().upper()
    context['email'] = email
    context['ticket_id'] = ticket_id

    if not ticket_id and not email:
        messages.error(
            request,
            "Enter your ticket ID to download your certificate. If you no longer "
            "have it, enter your email address instead and we will send you a link.",
        )
        return page()

    if _lookup_throttled(request):
        messages.error(
            request,
            "Too many attempts. Please wait a few minutes and try again.",
        )
        return page()

    if ticket_id:
        # The ticket id is the credential. An email address, if one was typed as
        # well, narrows the match but is never required — someone who still has
        # their ticket should never be turned away for misremembering which
        # address they registered under.
        matches = EltanConferenceRegistration.objects.select_related(
            'conference', 'user',
        ).filter(ticket_id__iexact=ticket_id)
        if email:
            narrowed = matches.filter(
                models.Q(email__iexact=email) | models.Q(user__email__iexact=email),
            )
            matches = narrowed or matches

        registration = matches.first()
        if not registration:
            _record_lookup_miss(request)
            messages.error(
                request,
                f"No registration found for ticket ID {ticket_id}. Check it against "
                "your registration email — it looks like ELTAN-2026-A1B2C3. If you no "
                "longer have it, enter your email address instead and leave the ticket "
                "ID blank.",
            )
            return page()
        return _serve_certificate(request, registration, 'certificate_lookup')

    # No ticket id: email the links instead.
    #
    # "No conference has released certificates yet" is public information about
    # the conference, not about this person, so it is said plainly. Staying
    # neutral here would mean promising an email that was never going to be sent
    # — the single most confusing thing this page could do.
    if not conferences.exists():
        messages.warning(
            request,
            "Certificates have not been released for any conference yet. They are "
            "published after the conference ends — please try again then.",
        )
        return page()

    registrations = list(_eligible_registrations_for_email(email))
    if registrations:
        ok, error = _send_certificate_link_email(request, registrations, email)
        if not ok:
            # The visitor still gets the neutral message below, so this log line
            # is the only record that someone is owed an email they never got.
            logger.error(
                "Certificate link email to %s FAILED (%s registration(s)): %s",
                email, len(registrations), error,
            )
        else:
            logger.info(
                "Certificate link email sent to %s (%s registration(s)).",
                email, len(registrations),
            )
    else:
        _record_lookup_miss(request)
        logger.info("Certificate link requested for %s with no eligible registration.", email)

    messages.success(
        request,
        f"If {email} has a confirmed conference registration, we have just emailed a "
        "download link to it. Please check your inbox, and your spam folder.",
    )
    return redirect('certificate_lookup')


def conference_certificate_link(request, token):
    """Serve a certificate from a signed, time-limited emailed link."""
    from django.core.signing import BadSignature, SignatureExpired, TimestampSigner

    signer = TimestampSigner(salt=CERTIFICATE_LINK_SALT)
    try:
        registration_pk = signer.unsign(token, max_age=CERTIFICATE_LINK_MAX_AGE)
    except SignatureExpired:
        messages.error(
            request,
            "That download link has expired. Enter your email below and we will send a new one.",
        )
        return redirect('certificate_lookup')
    except BadSignature:
        messages.error(
            request,
            "That download link is not valid. Please request a new one below.",
        )
        return redirect('certificate_lookup')

    registration = get_object_or_404(
        EltanConferenceRegistration.objects.select_related('conference'),
        pk=registration_pk,
    )
    return _serve_certificate(request, registration, 'certificate_lookup')


def verify_conference_certificate(request, certificate_id):
    """Public page confirming whether a certificate id is genuine."""
    certificate = (
        ConferenceCertificate.objects
        .select_related('registration__conference')
        .filter(certificate_id__iexact=(certificate_id or '').strip())
        .first()
    )
    from frontend.inertia import render_page

    if not certificate:
        result = {'state': 'missing', 'id': certificate_id}
    elif certificate.is_revoked:
        result = {'state': 'revoked', 'id': certificate.certificate_id}
    elif not certificate.is_valid:
        result = {'state': 'unconfirmed', 'id': certificate.certificate_id}
    else:
        c = certificate.conference
        result = {'state': 'valid', 'id': certificate.certificate_id, 'name': certificate.participant_name,
                  'conference': c.title, 'start': c.start_date, 'end': c.end_date, 'venue': c.venue,
                  'issuedAt': certificate.issued_at, 'url': reverse('conference_detail', args=[c.pk])}
    return render_page(request, 'Conferences/Verify', {'result': result}, title='Verify a conference certificate', noindex=True)


@login_required
def register_for_conference(request, conference_id):
    conference = EltanConference.objects.get(pk=conference_id)
    ConferenceRegistration.objects.create(user=request.user, conference=conference)
    return redirect('my_conf')

@login_required
def user_conferences(request):
    return redirect('my_conferences')
    
    
###### Conference Page

def conference_page(request, pk):
    from frontend import serializers as ser
    from frontend.inertia import render_page
    from gallery.services import showcase
    from .models import ConferenceAccommodation, ConferenceDocument, SponsorshipPackage

    conference = get_object_or_404(EltanConference, pk=pk)
    registration = None
    if request.user.is_authenticated:
        registration = EltanConferenceRegistration.objects.filter(
            conference=conference, user=request.user,
        ).first()
    register = reverse('conference_register', args=[conference.pk])
    sponsor = reverse('sponsor_application', args=[conference.pk])
    return render_page(request, 'Conferences/Detail', {
        'conference': {
            **_conference_card(conference),
            'description': conference.description or '',
            'subThemes': conference.sub_themes or '',
            'cfp': conference.cfp_guidelines or '',
            'abstractUrl': conference.abstract_form_link or '',
            'registrationStart': conference.registration_start,
            'registrationEnd': conference.registration_end,
            'certificatesReleased': conference.certificates_released,
        },
        'fees': _conference_fees(conference),
        'contact': _conference_contact(conference),
        'registration': {
            'paid': registration.payment_status == 'completed',
            'url': reverse('conference_registration_detail', args=[registration.pk]),
        } if registration else None,
        'speakers': [{
            'name': s.name, 'title': s.title, 'talk': s.presentation_title, 'image': ser.media_url(s.image),
        } for s in conference.speakers.all()],
        'gallery': showcase(conference=conference, photos=13),
        'schedule': [{
            'date': item.date, 'start': item.start_time.strftime('%H:%M'), 'end': item.end_time.strftime('%H:%M'),
            'title': item.session_title, 'location': item.location, 'description': item.description,
            'speaker': item.speaker.name if item.speaker_id else '',
        } for item in conference.schedule.select_related('speaker').order_by('date', 'start_time')],
        'packages': [{
            'tier': p.tier, 'label': p.tier_label, 'price': p.price_range, 'benefits': p.benefits_list(),
            'featured': p.is_featured, 'cta': p.cta_label or ('Express interest' if p.tier in ('inkind', 'custom') else f'Become a {p.tier_label}'),
            'url': f'{sponsor}?level={p.tier}',
        } for p in SponsorshipPackage.objects.filter(conference=conference).order_by('order')],
        'partners': [{
            'name': sp.company_name, 'level': sp.get_level_display(), 'logo': ser.media_url(sp.logo), 'website': sp.website,
        } for sp in conference.sponsors.filter(is_approved=True)],
        'loc': [{
            'name': m.name, 'role': m.role, 'organization': m.organization, 'email': m.email, 'image': ser.media_url(m.image),
        } for m in conference.loc_members.all()],
        'accommodations': [{
            'name': a.name, 'address': a.address, 'distance': a.distance_from_venue, 'price': a.price_range,
            'rooms': a.room_types, 'deadline': a.booking_deadline, 'notes': a.notes, 'phone': a.contact_phone,
            'email': a.contact_email, 'website': a.website, 'recommended': a.is_recommended, 'image': ser.media_url(a.image),
        } for a in ConferenceAccommodation.objects.filter(conference=conference).order_by('order', 'name')],
        'documents': [{'title': d.title, 'url': ser.media_url(d.document)}
                      for d in ConferenceDocument.objects.filter(conference=conference, is_public=True).order_by('-uploaded_at')],
        'urls': {
            'member': f'{register}?type=member', 'nonMember': f'{register}?type=non-member',
            'international': f'{register}?type=international', 'virtual': f'{register}?type=virtual',
            'sponsor': sponsor, 'certificates': reverse('certificate_lookup'),
        },
    }, title=conference.title, description=f'{conference.theme} · {conference.venue}',
        image=ser.media_url(conference.image))


def sponsor_application(request, pk):
    from frontend.forms import form_schema
    from frontend.inertia import render_page

    conference = get_object_or_404(EltanConference, pk=pk)
    if request.method == 'POST':
        form = SponsorApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            sponsor = form.save(commit=False)
            sponsor.conference = conference
            sponsor.save()
            messages.success(request, 'Your sponsorship application has been submitted. We will be in touch within 2 business days.')
            return redirect('conference_detail', pk=pk)
    else:
        level = request.GET.get('level', '')
        form = SponsorApplicationForm(initial={'level': level} if level else {})

    form.order_fields(['company_name', 'website', 'contact_name', 'contact_phone', 'contact_email', 'level', 'logo'])
    from .models import SponsorshipPackage
    return render_page(request, 'Conferences/Sponsor', {
        'conference': _conference_card(conference),
        'contact': _conference_contact(conference),
        'packages': [{'tier': p.tier, 'label': p.tier_label, 'price': p.price_range}
                     for p in SponsorshipPackage.objects.filter(conference=conference).order_by('order')],
        'form': form_schema(form),
        'action': reverse('sponsor_application', args=[conference.pk]),
    }, title=f'Sponsor {conference.title}')


#-------- End of conference components ------------------------


#----------  My CPDs Views --------------------------
@login_required
def my_cpds(request):
    """CPD records now live in the CPD portfolio."""
    return redirect('portfolio:overview')




# ----------- User Update Views -------------------
@login_required
def profile_update(request):
    """Contact details and photo (React: Member/ProfileUpdate)."""
    from frontend.inertia import form_errors, render_page

    profile = request.user.memberprofile
    if request.method == 'POST':
        form = MemberProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your details are saved.')
            return redirect('dash')
    else:
        form = MemberProfileUpdateForm(instance=profile)

    def choices(field):
        # The model's choices start with a "Select …" placeholder; the page has its own.
        return [{'value': value, 'label': label} for value, label in form.fields[field].choices
                if value and str(value).lower() != 'select']

    fields = ('gender', 'phone_number', 'address', 'city', 'state', 'zip_code', 'country', 'date_of_birth')
    if form.is_bound:
        values = {name: request.POST.get(name, '') for name in fields}
    else:
        values = {name: getattr(profile, name) or '' for name in fields}
    return render_page(request, 'Member/ProfileUpdate', {
        'errors': form_errors(form),
        'values': values,
        'photo': profile.profile_pic.url if profile.profile_pic else None,
        'genders': choices('gender'),
        'states': choices('state'),
        'eprofileUrl': reverse('profiles:edit'),
    }, title='Update your details')


@login_required
def profile_update_success(request):
    # Saving now returns to the dashboard with a confirmation; old links land there too.
    return redirect('dash')

# ----------- Download Certificate Views -------------------
@login_required
def view_certs(request):
    """The old certificates address; the certificates page replaced it."""
    return redirect('list_certificates')


def makeQRcode(url):
    qr = qrcode.make(url)
    name = "m.jpg"
    qr.save(path_qr + name)

@login_required
def generate_certs(request, subscription_id):
    # Get the subscription
    subscription = get_object_or_404(Subscription, id=subscription_id, user=request.user)

    if not subscription.can_download_certificate:
        if subscription.payment_status != 'paid':
            messages.error(request, 'You need to complete payment before downloading your certificate.')
        elif subscription.certificate_status == 'pending':
            messages.warning(request, 'Your qualification certificate is still under review. You will receive an email once it has been verified.')
        elif subscription.certificate_status == 'rejected':
            messages.error(request, 'Your qualification certificate was not approved. Please contact support.')
        return redirect('list_certificates')
    
    # Get ELTAN year with fallback
    eltan_year = get_subscription_eltan_year(subscription)
    safe_year = eltan_year.replace('/', '_') 
    
    # Generate QR code for certificate verification
    code_url = request.build_absolute_uri(f'/verify-certificate/{subscription.id}/')
    qr = qrcode.make(code_url)
    
    # Define where to save the QR code images
    qr_code_dir = os.path.join('static', 'images', 'qrcodes')
    os.makedirs(qr_code_dir, exist_ok=True)
    
    # Save the QR code image
    qr_code_filename = f'qr_{subscription.user.eltan_number}_{safe_year}.png'
    qr_code_path = os.path.join(qr_code_dir, qr_code_filename)
    qr.save(qr_code_path)
    
    # Render Certificate Template
    template_path = 'membership/cert_template.html'
    context = {
        'member': subscription.user,
        'eltan_year': eltan_year,  # Using the fetched year
        'qr_code_path': qr_code_path,
        # Names and signature images are maintained in the admin. When none have
        # been set up the template keeps printing the officers it always has, so
        # certificates never come out unsigned.
        'signatories': CertificateSignatory.for_certificate(),
    }
    
    template = get_template(template_path)
    html = template.render(context)

    # Generate PDF
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="ELTAN_Certificate_{safe_year}.pdf"'

    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse('Failed to generate the certificate. Please try again.', status=500)

    # Save certificate record to database (create if doesn't exist, update if exists)
    try:
        from django.core.files.base import ContentFile

        # Get or create the certificate record
        certificate, created = Certificate.objects.get_or_create(subscription=subscription)

        # Save the PDF content to the certificate's pdf_file field
        pdf_filename = f'ELTAN_Certificate_{subscription.user.eltan_number}_{safe_year}.pdf'
        certificate.pdf_file.save(pdf_filename, ContentFile(response.content), save=True)

    except Exception as e:
        # Log the error but don't fail the download
        print(f"Error saving certificate record: {e}")

    return response




@login_required
def list_certificates(request):
    current_date = timezone.localdate()

    # Get all subscriptions for the current user
    subscriptions = Subscription.objects.filter(
        user=request.user
    ).order_by('-eltan_year')

    # Find current subscription based on active date and paid status
    current_subscription = subscriptions.filter(
        start_date__lte=current_date,
        end_date__gte=current_date,
        payment_status='paid'
    ).first()

    # Past subscriptions are all others
    if current_subscription:
        past_subscriptions = subscriptions.exclude(id=current_subscription.id)
    else:
        past_subscriptions = subscriptions

    # Determine current ELTAN year based on date
    current_eltan_year = ELTANYearSetting.objects.filter(
        start_date__lte=current_date,
        end_date__gte=current_date
    ).first()

    # Get ELTAN years within the past 5 years (including current year)
    if current_eltan_year:
        year_range = ELTANYearSetting.objects.filter(
            start_date__lte=current_eltan_year.end_date
        ).order_by('-start_date')[:5]
    else:
        year_range = ELTANYearSetting.objects.all().order_by('-start_date')[:5]

    # Get all ELTAN years the user already subscribed to
    user_years = set(subscriptions.values_list('eltan_year', flat=True))

    # Identify ELTAN years the user has not subscribed to
    missing_eltan_years = [y for y in year_range if y.eltan_year not in user_years]

    from frontend.inertia import render_page

    def row(sub):
        if sub.can_download_certificate:
            state, url = 'download', reverse('generate_certificate', args=[sub.pk])
        elif sub.payment_status == 'paid' and sub.certificate_status == 'pending':
            state, url = 'pending', None
        elif sub.payment_status == 'paid' and sub.certificate_status == 'rejected':
            state, url = 'rejected', None
        elif sub.payment_status == 'paid':
            state, url = 'unavailable', None
        else:
            state, url = 'pay', reverse('complete_subscription_payment', args=[sub.pk])
        return {
            'id': sub.pk, 'year': sub.eltan_year, 'type': sub.membership_type,
            'start': sub.period_start, 'end': sub.period_end, 'chapter': sub.state_chapter or '',
            'paymentStatus': sub.payment_status, 'state': state, 'url': url,
        }

    return render_page(request, 'Member/Certificates', {
        'current': row(current_subscription) if current_subscription else None,
        'past': [row(sub) for sub in past_subscriptions],
        'missingYears': [{'year': y.eltan_year, 'url': reverse('subscribe_past_year', args=[y.eltan_year])}
                         for y in missing_eltan_years],
        'subscribeUrl': reverse('subscribe'),
    }, title='My certificates')

    


def verify_certificate(request, subscription_id):
    """Public: is this membership certificate genuine? (The QR code on it points here.)"""
    from frontend.inertia import render_page

    subscription = Subscription.objects.select_related('user').filter(id=subscription_id).first()
    if not subscription:
        result = {'state': 'missing'}
    else:
        certificate = Certificate.objects.filter(subscription=subscription).first()
        user = subscription.user
        result = {
            'state': 'valid' if subscription.payment_status == 'paid' else 'unpaid',
            'name': f'{user.first_name} {user.last_name}'.strip(),
            'eltanNumber': f'#00{user.eltan_number}' if user.eltan_number else '',
            'year': subscription.eltan_year,
            'issuedAt': certificate.generated_date if certificate else None,
            'start': subscription.period_start, 'end': subscription.period_end,
        }
    return render_page(request, 'Member/VerifyCertificate', {'result': result},
                       title='Verify a membership certificate', noindex=True)


# Event View
def _event_filters(request):
    """The events page's filters: type, online/in person, and month (EV-3).

    Returns (context for the filter bar, a function applying them to a queryset).
    """
    from events.models import EventSetup, EventType

    chosen_type = request.GET.get('type', '')
    chosen_mode = request.GET.get('mode', '')
    chosen_month = request.GET.get('month', '')     # YYYY-MM, from <input type="month">

    def apply(queryset):
        if chosen_type:
            queryset = queryset.filter(setup__event_type__slug=chosen_type)
        if chosen_mode == EventSetup.ONLINE:
            queryset = queryset.filter(setup__mode__in=[EventSetup.ONLINE, EventSetup.HYBRID])
        elif chosen_mode == EventSetup.IN_PERSON:
            queryset = queryset.filter(setup__mode__in=[EventSetup.IN_PERSON, EventSetup.HYBRID])
        if chosen_month:
            try:
                year, month = (int(part) for part in chosen_month.split('-', 1))
                queryset = queryset.filter(event_date__year=year, event_date__month=month)
            except ValueError:
                pass
        return queryset

    return {
        # Retired categories stay while they still have events to find.
        'types': EventType.objects.filter(Q(is_active=True) | Q(setups__event__is_published=True)).distinct(),
        'type': chosen_type, 'mode': chosen_mode, 'month': chosen_month,
        'active': bool(chosen_type or chosen_mode or chosen_month),
    }, apply


def events(request):
    """Events and conferences, upcoming and past, with filters (React: Public/Events)."""
    from frontend import serializers as ser
    from frontend.inertia import render_page

    today = timezone.localdate()
    try:
        conferences = list(EltanConference.objects.filter(end_date__gte=today, is_active=True).order_by('start_date'))
        past_conferences = list(EltanConference.objects.filter(end_date__lt=today, is_active=True).order_by('-start_date')[:10])
    except DBOperationalError:
        fields = ('id', 'title', 'theme', 'image', 'start_date', 'end_date', 'venue',
                  'registration_start', 'registration_end', 'is_active', 'created_at')
        conferences = list(EltanConference.objects.only(*fields).filter(end_date__gte=today, is_active=True).order_by('start_date'))
        past_conferences = list(EltanConference.objects.only(*fields).filter(end_date__lt=today, is_active=True).order_by('-start_date')[:10])

    filters, filtered = _event_filters(request)
    published = filtered(Events.objects.filter(is_published=True).select_related('setup__event_type'))
    # Still running counts as upcoming: a three-day training is not "past" on day two.
    running = Q(event_date__gte=today) | Q(event_end_date__gte=today)
    upcoming_events = list(published.filter(running).order_by('event_date'))
    past_events = list(published.exclude(running).order_by('-event_date')[:24])

    props = {
        'conferences': [ser.conference_card(c) for c in conferences],
        'pastConferences': [ser.conference_card(c, words=0) for c in past_conferences],
        'upcoming': [ser.event_card(e) for e in upcoming_events],
        'past': [ser.event_card(e, past=True) for e in past_events],
        'filters': {
            'type': filters['type'], 'mode': filters['mode'], 'month': filters['month'],
            'active': filters['active'],
            'types': [ser.event_category(t) for t in filters['types']],
        },
    }
    return render_page(request, 'Public/Events', props, title='Events and conferences',
                       description='ELTAN conferences, trainings and webinars for English language teachers across Nigeria.')


def news(request):
    """News and announcements (React: Public/News)."""
    from frontend import serializers as ser
    from frontend.inertia import render_page

    stories = News.objects.filter(is_published=True).order_by('-date_added')
    return render_page(request, 'Public/News', {
        'stories': [ser.news_card(story) for story in stories],
        'newslettersUrl': reverse('newsletter_list'),
    }, title='News', description='News and announcements from ELTAN, the English Language Teachers Association of Nigeria.')


def news_detail(request, id):
    """One story (React: Public/NewsStory)."""
    from frontend import serializers as ser
    from frontend.inertia import render_page

    story = get_object_or_404(News, pk=id, is_published=True)
    more = News.objects.filter(is_published=True).exclude(pk=story.pk).order_by('-date_added')[:3]
    return render_page(request, 'Public/NewsStory', {
        'story': {**ser.news_card(story), 'html': story.content or '', 'shareUrl': request.build_absolute_uri()},
        'more': [ser.news_card(other) for other in more],
    }, title=story.headline, description=story.meta_description or ser.excerpt(story.short_desc or story.content, 30))


def verifiedcert(request):
    """The address printed on older membership certificates, which carry no id."""
    from frontend.inertia import render_page
    return render_page(request, 'Member/VerifyCertificate', {'result': {'state': 'legacy'}},
                       title='Certificate status', noindex=True)


def _is_member(user):
    from .access import has_member_access
    return has_member_access(user)


def _may_download(user, resource):
    """A resource marked members-only is for subscribed members (see Resource.is_public)."""
    return resource.is_public or _is_member(user)


@require_POST
def download_resource(request, resource_id):
    """Record who is downloading, then hand over the file."""
    resource = get_object_or_404(Resource, id=resource_id)
    if not _may_download(request.user, resource):
        messages.error(request, f'"{resource.title}" is for ELTAN members. Sign in with a current membership to download it.')
        return redirect('resource')
    form = DownloadForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter your name and a valid email address to download.')
        return redirect('resource')
    download = form.save(commit=False)
    download.resource = resource
    download.save()
    Resource.objects.filter(pk=resource.pk).update(download_count=models.F('download_count') + 1)
    return FileResponse(resource.file.open('rb'), as_attachment=True, filename=os.path.basename(resource.file.name))


def resource_list(request):
    from frontend import serializers as ser
    from frontend.inertia import render_page

    resources = Resource.objects.all().order_by('-is_featured', '-created_at')
    member = _is_member(request.user)
    return render_page(request, 'Resources/List', {
        'resources': [{
            'id': r.pk, 'title': r.title, 'description': r.description, 'category': r.get_category_display(),
            'categoryKey': r.category, 'thumbnail': ser.media_url(r.thumbnail), 'featured': r.is_featured,
            'size': r.file_size, 'downloads': r.download_count, 'membersOnly': not r.is_public,
            'canDownload': r.is_public or member, 'url': reverse('download-resource', args=[r.pk]),
        } for r in resources],
        'me': {'name': request.user.get_full_name(), 'email': request.user.email} if request.user.is_authenticated else None,
        'urls': {'login': f"{reverse('login')}?next={reverse('resource')}", 'join': reverse('subscribe')},
    }, title='Teaching resources', description='Free teaching resources from ELTAN for English language teachers.')


####### Newsletter

def newsletter_list(request):
    from frontend import serializers as ser
    from frontend.inertia import render_page

    newsletters = Newsletter.objects.filter(is_published=True).order_by('-year', '-month')
    years = {}
    for n in newsletters:
        years.setdefault(n.year, []).append({
            'id': n.pk, 'title': n.title, 'month': n.get_month_display(), 'description': n.description or '',
            'thumbnail': ser.media_url(n.thumbnail), 'size': n.file_size, 'featured': n.is_featured,
            'url': reverse('download_newsletter', args=[n.pk]),
        })
    return render_page(request, 'Resources/Newsletters', {
        'years': [{'year': year, 'items': items} for year, items in years.items()],
    }, title='Newsletters', description='The ELTAN newsletter archive.')


def download_newsletter(request, pk):
    newsletter = get_object_or_404(Newsletter, pk=pk, is_published=True)
    response = FileResponse(newsletter.pdf_file, as_attachment=True)
    return response


################## Subscription Paystack Payment Views ##################

@login_required
def initiate_subscription_payment(request):
    """Initialize Paystack payment for subscription"""
    try:
        user = request.user
        email = user.email
        # Accept data either from session (old flow) or POST (direct modal submit)
        subscription_data = request.session.get('subscription_data')
        qualification_certificate = None

        if not subscription_data and request.method == 'POST':
            membership_type = request.POST.get('membership_type')
            state_chapter = request.POST.get('state_chapter')
            eltan_year = normalize_eltan_year(request.POST.get('eltan_year'))
            qualification_certificate = request.FILES.get('qualification_certificate')

            if not (membership_type and state_chapter and eltan_year):
                messages.error(request, 'Please complete the form before proceeding to payment.')
                return redirect('subscribe')
            # Determine amount
            amount = MEMBERSHIP_FEES['New Membership'] if 'New Membership' in membership_type else MEMBERSHIP_FEES['Renew Membership']
            subscription_data = {
                'membership_type': membership_type,
                'state_chapter': state_chapter,
                'eltan_year': eltan_year,
                'payment_amount': amount,
            }
        elif subscription_data:
            amount = subscription_data['payment_amount']
            subscription_data['eltan_year'] = normalize_eltan_year(subscription_data.get('eltan_year'))
        else:
            messages.error(request, "Session expired. Please try again.")
            return redirect('subscribe')

        if not subscription_data['eltan_year']:
            messages.error(request, 'Please select an ELTAN year before proceeding to payment.')
            return redirect('subscribe')

        # Generate payment reference
        payment_reference = f"SUB-{user.id}-{timezone.localtime().strftime('%Y%m%d%H%M%S')}"

        # Create or update pending subscription
        defaults = {
            'membership_type': subscription_data['membership_type'],
            'state_chapter': subscription_data['state_chapter'],
            'payment_amount': amount,
            'payment_status': 'pending',
            'payment_id': payment_reference,
        }

        # Add qualification_certificate if provided
        if qualification_certificate:
            defaults['qualification_certificate'] = qualification_certificate

        subscription, created = Subscription.objects.update_or_create(
            user=user,
            eltan_year=subscription_data['eltan_year'],
            defaults=defaults
        )

        logger.info(f"Subscription {'created' if created else 'updated'} with ID: {subscription.pk}")

        # Prepare Paystack request
        success_url = request.build_absolute_uri(
            reverse('subscription_payment_success')
        )

        headers = {
            "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
            "Content-Type": "application/json",
        }

        payload = {
            "email": email,
            "amount": int(amount * 100),  # Convert to kobo
            "reference": payment_reference,
            "callback_url": success_url,
            "currency": "NGN",
            "metadata": {
                "subscription_id": subscription.pk,
                "user_id": user.id,
                "membership_type": subscription_data['membership_type'],
                "eltan_year": subscription_data['eltan_year'],
            }
        }

        logger.info(f"Preparing Paystack request with payload: {payload}")

        # Initialize Paystack transaction
        response = requests.post(
            "https://api.paystack.co/transaction/initialize",
            headers=headers,
            json=payload
        )
        response.raise_for_status()
        response_data = response.json()

        logger.info(f"Paystack response: {response_data}")

        return redirect(response_data['data']['authorization_url'])

    except requests.exceptions.RequestException as e:
        logger.error(f"Paystack API Error: {str(e)}")
        messages.error(request, "Payment service temporarily unavailable. Please try again later.")
    except KeyError as e:
        logger.error(f"Missing key in Paystack response: {str(e)}")
        messages.error(request, "Payment processing error. Please try again.")
    except Exception as e:
        logger.critical(f"Unexpected Error: {type(e).__name__}: {str(e)}")
        messages.error(request, "An unexpected error occurred. Please try again.")

    return redirect('subscribe')


@csrf_exempt
def subscription_payment_success(request):
    """Verify and process successful subscription payment"""
    payment_ref = request.GET.get('reference') or request.POST.get('reference')

    logger.info(f"Subscription payment success called with reference: {payment_ref}")

    try:
        # Find subscription using payment reference
        subscription = Subscription.objects.filter(
            payment_id=payment_ref,
            payment_status='pending'
        ).first()

        if not subscription:
            logger.error(f"Subscription not found for payment reference: {payment_ref}")
            messages.error(request, "Invalid payment reference")
            return redirect('subscribe')

        # Verify transaction with Paystack
        headers = {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"}
        verify_url = f"https://api.paystack.co/transaction/verify/{payment_ref}"

        logger.info(f"Verifying payment with Paystack: {verify_url}")
        response = requests.get(verify_url, headers=headers)
        response.raise_for_status()
        verification = response.json()
        logger.info(f"Paystack verification response: {verification}")

        # Validate payment details
        if verification['data']['status'] != 'success':
            logger.error(f"Payment not successful: {verification['data']['status']}")
            messages.error(request, "Payment verification failed")
            return redirect('subscribe')

        received_amount = verification['data']['amount']
        expected_amount = int(subscription.payment_amount * 100)
        # Accept overpayment (Paystack fee added on top); reject only underpayment.
        if received_amount < expected_amount:
            logger.error(f"Underpayment: received {received_amount}, expected {expected_amount}")
            messages.error(request, "Payment is short of the required amount")
            return redirect('subscribe')

        # Update subscription
        subscription.payment_status = 'paid'
        subscription.payment_id = payment_ref
        subscription.save()

        # Update user subscription status
        user = subscription.user
        user.is_subscribed = True
        user.save()

        logger.info(f"Subscription {subscription.id} payment completed successfully")

        # Receipt for the confirmed payment. A mail failure is recorded on the
        # subscription and retried from the admin — it must not fail the payment.
        receipt_ok, _ = send_subscription_receipt(subscription)

        # Clear session data
        if 'subscription_data' in request.session:
            del request.session['subscription_data']

        if receipt_ok:
            messages.success(
                request,
                "Subscription payment completed successfully! A receipt has been emailed to you.",
            )
        else:
            messages.success(request, "Subscription payment completed successfully!")
            messages.warning(
                request,
                "We could not email your receipt just now. Your membership is active — "
                "please contact us if you need a copy.",
            )
        return redirect('subscribe_success')

    except Subscription.DoesNotExist:
        logger.error(f"Subscription not found for payment reference: {payment_ref}")
        messages.error(request, "Invalid subscription reference")
    except requests.exceptions.RequestException as e:
        logger.error(f"Paystack verification failed: {str(e)}")
        messages.error(request, "Payment verification failed. Please contact support.")
    except ValueError as e:
        logger.error(f"Payment validation error: {str(e)}")
        messages.error(request, str(e))
    except Exception as e:
        logger.critical(f"Unexpected error in payment processing: {str(e)}", exc_info=True)
        messages.error(request, "An unexpected error occurred while processing your payment")

    return redirect('subscribe')
