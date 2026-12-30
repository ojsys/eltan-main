"""JELTAN data shaped as props for the React journal pages."""
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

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


def issue_date(issue):
    return timezone.localtime(issue.published_at).strftime('%B %Y') if issue.published_at else str(issue.year)


def issue_citation(issue):
    """"Volume 2, Issue 1, March 2026" — how an issue is cited on the contents page."""
    if issue is None:
        return 'Online first'
    return f'Volume {issue.volume}, Issue {issue.number}, {issue_date(issue)}'


def article_card(article, abstract_words=0, full_abstract=False):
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
    data['citation'] = issue_citation(article.issue if article.issue_id else None)
    data['sectionId'] = (article.section.slug or f'section-{article.section_id}') if article.section_id else 'articles'
    if full_abstract:
        data['abstractFull'] = article.abstract or ''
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


def issue_sidebar(current=None):
    """What the right-hand column of the issue pages shows: the issue picker, latest and most-read."""
    published = list(Issue.objects.filter(is_published=True).only('volume', 'number', 'year', 'slug', 'published_at'))
    years = {}
    for issue in published:
        years.setdefault(issue.year, []).append({
            'label': f'Volume {issue.volume}, Issue {issue.number}', 'url': issue.get_absolute_url(),
            'current': bool(current and issue.pk == current.pk),
        })
    from .models import Article

    live = Article.objects.filter(is_published=True).select_related('issue', 'section').prefetch_related('authors')
    brief = lambda a: {'title': a.title, 'url': a.get_absolute_url(), 'authors': a.author_list,
                       'publishedAt': a.published_at}
    return {
        'years': [{'year': year, 'issues': issues} for year, issues in sorted(years.items(), reverse=True)],
        'latest': [brief(a) for a in live.order_by('-published_at')[:5]],
        'mostRead': [brief(a) for a in live.order_by('-view_count', '-published_at')[:5]],
        'feeds': {'articles': reverse('journal:articles_feed'), 'issues': reverse('journal:issues_feed')},
    }


def section(item):
    return {'name': item.name, 'peerReviewed': item.peer_reviewed, 'description': item.description}
