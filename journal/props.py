"""JELTAN data shaped as props for the React journal pages."""
from django.template.loader import render_to_string
from django.urls import reverse

from .models import Issue, JournalRole, JournalSettings


def _media(field):
    try:
        return field.url if field else None
    except ValueError:
        return None


def chrome(request):
    """The masthead and navigation every journal page shows."""
    journal = JournalSettings.load()
    current = Issue.objects.filter(is_published=True).first()
    return {
        'name': journal.name,
        'shortName': journal.short_name,
        'tagline': journal.tagline,
        'publisher': journal.publisher,
        'issnOnline': journal.issn_online,
        'issnPrint': journal.issn_print,
        'currentIssue': current.label if current else '',
        'accepting': journal.is_accepting_submissions,
        'closedMessage': journal.closed_message,
        'isEditor': JournalRole.is_editor(request.user),
        'isChief': JournalRole.is_chief(request.user),
        'signedIn': request.user.is_authenticated,
    }


def head(request, **context):
    """Server-rendered <head> tags for a journal page: fonts, feeds, and any extra template."""
    template = context.pop('template', 'journal/head/common.html')
    return render_to_string(template, {'journal': JournalSettings.load(), **context}, request=request)


def article_card(article, abstract_words=0):
    data = {
        'title': article.title,
        'url': article.get_absolute_url(),
        'section': article.section.name if article.section_id else '',
        'authors': article.author_list,
        'pages': article.page_range or '',
        'doi': article.doi or '',
        'issue': article.issue.label if article.issue_id else '',
        'publishedAt': article.published_at,
        'pdfUrl': reverse('journal:article_pdf', args=[article.slug]) if article.pdf else None,
    }
    if abstract_words:
        words = (article.abstract or '').split()
        data['abstract'] = ' '.join(words[:abstract_words]) + ('…' if len(words) > abstract_words else '')
    return data


def issue_card(issue):
    return {
        'label': issue.label,
        'title': issue.title,
        'volume': issue.volume,
        'number': issue.number,
        'year': issue.year,
        'publishedAt': issue.published_at,
        'cover': _media(issue.cover_image),
        'url': issue.get_absolute_url(),
        'articleCount': issue.public_articles.count(),
    }


def section(item):
    return {'name': item.name, 'peerReviewed': item.peer_reviewed, 'description': item.description}
