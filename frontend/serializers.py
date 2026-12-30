"""Model instances shaped as plain props for the React pages.

Kept in one place so a card looks the same wherever it appears (home page,
events page) and so nothing private leaks out by passing a whole object.
"""
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils.text import Truncator


def media_url(field):
    try:
        return field.url if field else None
    except ValueError:
        return None


def excerpt(html, words=40):
    return Truncator(strip_tags(html or '')).words(words, html=False, truncate='…')


def event_category(event_type):
    """An event's category: how it looks, and how its certificate is earned."""
    if event_type is None:
        return None
    return {
        'name': event_type.name,
        'slug': event_type.slug,
        'colour': event_type.badge_colour,
        'icon': event_type.icon,
        'description': event_type.description,
        'earnedBy': event_type.earned_by,
        'surveyHours': event_type.survey_window_hours if event_type.has_survey_window else None,
    }


def event_card(event, past=False):
    from events.models import EventSetup

    try:
        setup = event.setup
    except EventSetup.DoesNotExist:
        setup = None
    url = reverse('events:detail', args=[event.pk])
    register_url = None
    if not past and not (setup and setup.is_cancelled):
        if setup and setup.accepts_registrations:
            register_url = url
        elif event.registration_link:
            register_url = event.registration_link
    return {
        'id': event.pk,
        'title': event.event_title,
        'url': url,
        'registerUrl': register_url,
        'registerExternal': bool(register_url and register_url != url),
        'image': media_url(event.event_image),
        'start': event.event_date,
        'end': event.event_end_date if event.event_end_date and event.event_end_date != event.event_date else None,
        'location': '' if setup and setup.mode == EventSetup.ONLINE else event.event_location,
        'summary': event.short_description or '',
        'type': setup.event_type.name if setup and setup.event_type_id else '',
        'category': event_category(setup.event_type) if setup else None,
        'issuesCertificates': bool(setup and setup.issues_certificates),
        'mode': setup.get_mode_display() if setup else '',
        'cancelled': bool(setup and setup.is_cancelled),
        'live': bool(setup and not setup.is_cancelled and setup.status() == EventSetup.ONGOING),
        'membersOnly': bool(setup and setup.members_only),
        'past': past,
    }


def conference_card(conference, words=50):
    return {
        'id': conference.pk,
        'title': conference.title,
        'theme': conference.theme or '',
        'url': reverse('conference_detail', args=[conference.pk]),
        'image': media_url(conference.image),
        'start': conference.start_date,
        'end': conference.end_date,
        'venue': conference.venue,
        'summary': excerpt(getattr(conference, 'description', ''), words) if words else '',
        'open': conference.is_open_for_registration,
    }


def news_card(story):
    return {
        'id': story.pk,
        'headline': story.headline,
        'url': reverse('news_detail', args=[story.pk]),
        'image': media_url(story.featured_img),
        'date': story.date_added,
        'author': story.author,
        'category': story.get_category_display() if story.category else '',
        'summary': excerpt(story.short_desc, 32),
    }


def static_url(path):
    return static(path)
