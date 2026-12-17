"""Public JELTAN pages, the author's submission area, and file access control."""

import logging

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from . import emails, payments, typeset
from .citations import to_bibtex, to_ris
from .forms import (
    CorrectedSubmissionForm,
    ProofResponseForm,
    RevisionForm,
    SubmissionAuthorFormSet,
    SubmissionForm,
)
from .models import (
    Article,
    EditorialBoardMember,
    Issue,
    JournalRole,
    JournalSettings,
    Proof,
    ReviewAssignment,
    Section,
    Submission,
    SubmissionFile,
    UndeliveredEmail,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------- public

def _page(request, component, props, *, title, description='', head_template=None, head_context=None, **kwargs):
    """A public JELTAN page (React: Journal/*), with the journal's masthead data."""
    from frontend.inertia import render_page

    from . import props as P

    head = P.head(request, **({'template': head_template} if head_template else {}), **(head_context or {}))
    return render_page(request, component, {'journal': P.chrome(request), **props},
                       title=title, description=description, head=head, **kwargs)


def _settings_props(journal):
    """The editable text and numbers the about, guidelines and policies pages show."""
    return {
        'aimsAndScope': journal.aims_and_scope,
        'authorGuidelines': journal.author_guidelines,
        'peerReviewPolicy': journal.peer_review_policy,
        'publicationEthics': journal.publication_ethics,
        'openAccessPolicy': journal.open_access_policy,
        'copyrightNotice': journal.copyright_notice,
        'reviewsRequired': journal.reviews_required,
        'reviewDays': journal.review_days,
        'contactEmail': journal.contact_email,
        'apcWaived': journal.apc_is_waived,
        'apc': f'{journal.apc_currency} {journal.apc_amount:,.2f}' if journal.apc_amount is not None else '',
    }


def home(request):
    """The journal front page: current issue and the most recent articles."""
    from . import props as P

    current_issue = Issue.objects.filter(is_published=True).first()
    recent_articles = (
        Article.objects.filter(is_published=True)
        .select_related('issue', 'section')
        .prefetch_related('authors')
        .order_by('-published_at')[:6]
    )
    journal = JournalSettings.load()
    return _page(request, 'Journal/Home', {
        'settings': _settings_props(journal),
        'currentIssue': {
            **P.issue_card(current_issue),
            'articles': [P.article_card(a) for a in current_issue.public_articles.select_related('section', 'issue').prefetch_related('authors')],
        } if current_issue else None,
        'recent': [P.article_card(a) for a in recent_articles],
        'sections': [P.section(s) for s in Section.objects.filter(is_active=True)],
        'boardCount': EditorialBoardMember.objects.filter(is_active=True).count(),
    }, title=journal.name, description=journal.tagline or f'{journal.name}, published by {journal.publisher}.')


def about(request):
    journal = JournalSettings.load()
    return _page(request, 'Journal/About', {'settings': _settings_props(journal)}, title=f'About — {journal.name}')


def editorial_board(request):
    from . import props as P

    journal = JournalSettings.load()
    return _page(request, 'Journal/Board', {
        'board': [{'name': m.name, 'position': m.position, 'affiliation': m.affiliation, 'country': m.country,
                   'orcid': m.orcid, 'bio': m.bio, 'photo': P._media(m.photo)}
                  for m in EditorialBoardMember.objects.filter(is_active=True)],
    }, title=f'Editorial board — {journal.name}')


def guidelines(request):
    from . import props as P

    journal = JournalSettings.load()
    return _page(request, 'Journal/Guidelines', {
        'settings': _settings_props(journal),
        'sections': [P.section(s) for s in Section.objects.filter(is_active=True)],
    }, title=f'Author guidelines — {journal.name}')


def policies(request):
    """Peer review, publication ethics, open access and copyright in one place."""
    journal = JournalSettings.load()
    return _page(request, 'Journal/Policies', {'settings': _settings_props(journal)}, title=f'Policies — {journal.name}')


def issue_list(request):
    from . import props as P

    journal = JournalSettings.load()
    issues = Issue.objects.filter(is_published=True).prefetch_related('articles')
    return _page(request, 'Journal/Issues', {
        'issues': [{**P.issue_card(i), 'citation': P.issue_citation(i), 'date': P.issue_date(i)} for i in issues],
        'sidebar': P.issue_sidebar(),
    },
                 title=f'Issue archive — {journal.name}')


def issue_detail(request, slug):
    from . import props as P

    issue = get_object_or_404(Issue, slug=slug, is_published=True)
    articles = issue.public_articles.select_related('section', 'issue').prefetch_related('authors')
    journal = JournalSettings.load()

    # The contents grouped by section, in the order the sections first appear in the issue.
    groups = {}
    for article in articles:
        card = P.article_card(article, full_abstract=True)
        name = article.section.name if article.section_id else 'Articles'
        groups.setdefault(card['sectionId'], {'id': card['sectionId'], 'name': name, 'articles': []})['articles'].append(card)
    sections = list(groups.values())
    if issue.editorial:
        sections.insert(0, {'id': 'editorial', 'name': 'Editorial', 'articles': [], 'editorial': issue.editorial})

    # Issues are ordered newest first, so the previous issue is the next one down.
    published = list(Issue.objects.filter(is_published=True).only('slug', 'volume', 'number', 'year'))
    index = next(i for i, other in enumerate(published) if other.pk == issue.pk)
    older = published[index + 1] if index + 1 < len(published) else None
    newer = published[index - 1] if index > 0 else None
    return _page(request, 'Journal/Issue', {
        'issue': {
            **P.issue_card(issue),
            'citation': P.issue_citation(issue),
            'date': P.issue_date(issue),
            'description': issue.description or '',
            'bookletUrl': reverse('journal:issue_booklet', args=[issue.slug]) if issue.booklet_is_downloadable else None,
        },
        'sections': sections,
        'articleCount': len(articles),
        'previous': {'label': older.label, 'url': older.get_absolute_url()} if older else None,
        'next': {'label': newer.label, 'url': newer.get_absolute_url()} if newer else None,
        'sidebar': P.issue_sidebar(issue),
    }, title=f'{issue.label} — {journal.name}', image=request.build_absolute_uri(issue.cover_image.url) if issue.cover_image else None)


def article_detail(request, slug):
    from . import props as P

    article = get_object_or_404(
        Article.objects.select_related('issue', 'section').prefetch_related('authors'),
        slug=slug,
        is_published=True,
    )
    # Counted with an UPDATE rather than a save() so two readers at once cannot
    # each write back the same stale number.
    Article.objects.filter(pk=article.pk).update(view_count=article.view_count + 1)
    journal = JournalSettings.load()
    authors = list(article.authors.all())
    return _page(request, 'Journal/Article', {
        'article': {
            **P.article_card(article),
            'authorList': [{'name': a.full_name, 'affiliation': a.affiliation, 'country': a.country, 'orcid': a.orcid}
                           for a in authors],
            'abstract': article.abstract or '',
            'keywords': article.keyword_list,
            # Built by journal/typeset.py from escaped text and a fixed set of tags,
            # never from author markup, which is what makes it safe to show as HTML.
            'bodyHtml': article.body_html if article.has_full_text else '',
            # The sections of the full text, for the contents list.
            'outline': typeset.outline_of(article.body_html) if article.has_full_text else [],
            'citation': article.citation,
            'bibUrl': reverse('journal:article_citation', args=[article.slug, 'bib']),
            'risUrl': reverse('journal:article_citation', args=[article.slug, 'ris']),
            'issueUrl': article.issue.get_absolute_url() if article.issue_id else None,
            'isTypeset': article.is_typeset,
            'views': article.view_count + 1,
            'downloads': article.download_count,
            'licence': article.licence,
            'reviewedHere': article.was_reviewed_here,
        },
    }, title=f'{article.title} — {journal.name}',
        description=' '.join((article.abstract or '').split()[:40]),
        head_template='journal/head/article_meta.html', head_context={'article': article})


def article_pdf(request, slug):
    """Serve a published article's PDF and count the download."""
    article = get_object_or_404(Article, slug=slug, is_published=True)
    if not article.pdf:
        raise Http404('This article has no PDF.')
    Article.objects.filter(pk=article.pk).update(download_count=article.download_count + 1)
    # Named for the file that is actually stored: handing a reader a .docx
    # called ".pdf" breaks it on every operating system that trusts extensions.
    return FileResponse(
        article.pdf.open('rb'),
        as_attachment=True,
        filename=f'{article.slug}{article.galley_extension or ".pdf"}',
    )


def issue_booklet(request, slug):
    """Serve a published issue's booklet — the whole issue as one PDF."""
    issue = get_object_or_404(Issue, slug=slug, is_published=True)
    if not issue.booklet_is_downloadable:
        raise Http404('This issue has no booklet yet.')
    Issue.objects.filter(pk=issue.pk).update(
        booklet_download_count=issue.booklet_download_count + 1,
    )
    return FileResponse(
        issue.booklet.open('rb'), as_attachment=True, filename=issue.booklet_filename,
    )


def article_citation(request, slug, fmt):
    """Download an article's citation for a reference manager.

    Served as a file so that Zotero, Mendeley and EndNote import it on click
    rather than showing it as text the reader has to copy.
    """
    article = get_object_or_404(
        Article.objects.prefetch_related('authors').select_related('issue'),
        slug=slug, is_published=True,
    )
    if fmt == 'bib':
        body, content_type, extension = to_bibtex(article), 'application/x-bibtex', 'bib'
    else:
        body, content_type, extension = to_ris(article), 'application/x-research-info-systems', 'ris'

    response = HttpResponse(body, content_type=f'{content_type}; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{article.slug}.{extension}"'
    return response


def search(request):
    """Search published articles by title, abstract, keywords or author."""
    query = (request.GET.get('q') or '').strip()
    articles = Article.objects.filter(is_published=True).select_related('issue').prefetch_related('authors')

    if query:
        articles = articles.filter(
            Q(title__icontains=query)
            | Q(abstract__icontains=query)
            | Q(keywords__icontains=query)
            | Q(authors__first_name__icontains=query)
            | Q(authors__last_name__icontains=query)
        ).distinct()

    page = Paginator(articles.order_by('-published_at'), 10).get_page(request.GET.get('page'))
    from . import props as P

    journal = JournalSettings.load()
    return _page(request, 'Journal/Search', {
        'query': query,
        'count': articles.count() if query else None,
        'results': [P.article_card(a, abstract_words=42) for a in page.object_list] if query or page.object_list else [],
        'pagination': {'page': page.number, 'pages': page.paginator.num_pages},
    }, title=f'Search — {journal.name}')


# ---------------------------------------------------------------- author

@login_required
def submit(request):
    """The submission form.

    Everything is written in one transaction: a manuscript recorded without its
    authors or its files is worse than a submission that failed outright, because
    an editor would have to work out what is missing.
    """
    journal = JournalSettings.load()
    if not journal.is_accepting_submissions:
        return _page(request, 'Journal/Closed', {'message': journal.closed_message}, title=f'Submissions closed — {journal.name}')

    form = SubmissionForm(request.POST or None, request.FILES or None)
    formset = SubmissionAuthorFormSet(request.POST or None, prefix='authors')

    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            submission = form.save(commit=False)
            submission.submitter = request.user
            submission.save()

            authors = _save_authors(formset, submission, request.user)
            _store_upload(submission, form.cleaned_data['anonymised_manuscript'],
                          SubmissionFile.ANONYMISED_MANUSCRIPT, request.user)
            _store_upload(submission, form.cleaned_data['title_page'],
                          SubmissionFile.TITLE_PAGE, request.user)
            if form.cleaned_data.get('supplementary_file'):
                _store_upload(submission, form.cleaned_data['supplementary_file'],
                              SubmissionFile.SUPPLEMENTARY, request.user)

            submission.log('Manuscript submitted', actor=request.user)

        emails.deliver(submission, UndeliveredEmail.SUBMISSION_RECEIVED, request=request)
        emails.send_editors_new_submission(submission, request)

        messages.success(
            request,
            f'Your manuscript has been submitted. Its reference is {submission.manuscript_id} — '
            f'we have emailed you a confirmation.',
        )
        return redirect('journal:submission_detail', pk=submission.pk)

    from frontend.forms import form_schema, formset_schema

    return _page(request, 'Journal/Submit', {
        'form': form_schema(form), 'authors': formset_schema(formset),
    }, title=f'Submit a paper — {journal.name}', noindex=True)


def _save_authors(formset, submission, user):
    """Attach the author list, guaranteeing exactly one corresponding author.

    Nobody to write to is a real failure mode — every decision email is addressed
    to the corresponding author — so if the form did not mark one, the first
    author becomes it.
    """
    formset.instance = submission
    authors = formset.save(commit=False)
    for index, author in enumerate(authors):
        author.submission = submission
        author.order = index
        author.save()
    for deleted in formset.deleted_objects:
        deleted.delete()

    saved = list(submission.authors.all())
    if saved and not any(author.is_corresponding for author in saved):
        first = saved[0]
        first.is_corresponding = True
        first.save(update_fields=['is_corresponding'])
    return saved


def _store_upload(submission, uploaded, kind, user, round_number=None):
    return SubmissionFile.objects.create(
        submission=submission,
        kind=kind,
        file=uploaded,
        round=submission.current_round if round_number is None else round_number,
        uploaded_by=user,
    )


@login_required
def my_submissions(request):
    submissions = (
        Submission.objects.filter(submitter=request.user)
        .select_related('section')
        .prefetch_related('authors')
    )
    return _page(request, 'Journal/MySubmissions', {
        'submissions': [_submission_card(sub) for sub in submissions],
    }, title='My submissions', noindex=True)


def _submission_card(sub):
    """A manuscript as its author sees it in a list, with the one thing they can do next."""
    if sub.awaiting_author:
        action = {'label': 'Upload revision', 'url': reverse('journal:upload_revision', args=[sub.pk])}
    elif sub.needs_correction:
        action = {'label': 'Correct and resubmit', 'url': reverse('journal:resubmit', args=[sub.pk])}
    elif sub.awaiting_proof_approval:
        action = {'label': 'Approve the proof', 'url': reverse('journal:proof_response', args=[sub.pk])}
    elif sub.apc_is_due:
        action = {'label': 'Pay the charge', 'url': reverse('journal:pay_apc', args=[sub.pk]), 'post': True}
    else:
        action = None
    if sub.status == Submission.PUBLISHED:
        tone = 'good'
    elif sub.status in (Submission.DESK_REJECTED, Submission.REJECTED, Submission.WITHDRAWN):
        tone = 'closed'
    elif sub.awaiting_author or sub.needs_correction or sub.awaiting_proof_approval:
        tone = 'action'
    else:
        tone = 'progress'
    return {
        'id': sub.pk, 'manuscriptId': sub.manuscript_id, 'title': sub.title,
        'section': sub.section.name if sub.section_id else '', 'submittedAt': sub.submitted_at,
        'round': sub.current_round, 'status': sub.get_status_display(), 'tone': tone,
        'url': reverse('journal:submission_detail', args=[sub.pk]), 'action': action,
    }


@login_required
def submission_detail(request, pk):
    """The author's view of one manuscript: status, history, decisions, reviews.

    Reviewer identities and confidential comments are never in this context —
    only what the editor chose to share.
    """
    submission = get_object_or_404(
        Submission.objects.prefetch_related('authors', 'files', 'decisions'), pk=pk,
    )
    if submission.submitter != request.user and not JournalRole.is_editor(request.user):
        raise Http404('No such submission.')

    journal = JournalSettings.load()
    latest_proof = submission.latest_proof
    return _page(request, 'Journal/Submission', {
        'submission': {
            **_submission_card(submission),
            'authors': submission.author_list,
            'awaitingAuthor': submission.awaiting_author,
            'needsCorrection': submission.needs_correction,
            'awaitingProof': submission.awaiting_proof_approval,
            'proofDue': latest_proof.due_date if latest_proof and submission.awaiting_proof_approval else None,
            'apcDue': submission.apc_is_due,
            'apc': f'{journal.apc_currency} {submission.apc_amount:,.2f}' if submission.apc_amount is not None else '',
            'apcStatus': submission.get_apc_status_display() if submission.apc_status != 'not_applicable' else '',
            'canWithdraw': submission.is_open and submission.submitter == request.user,
            'urls': {
                'revise': reverse('journal:upload_revision', args=[submission.pk]),
                'resubmit': reverse('journal:resubmit', args=[submission.pk]),
                'proof': reverse('journal:proof_response', args=[submission.pk]),
                'pay': reverse('journal:pay_apc', args=[submission.pk]),
                'withdraw': reverse('journal:withdraw_submission', args=[submission.pk]),
            },
        },
        'decisions': [{'round': d.round, 'decision': d.get_decision_display(), 'decidedAt': d.decided_at,
                       'letter': d.letter_to_author} for d in submission.decisions.select_related('editor')],
        # Reviewer identities and confidential comments are never in these props —
        # only what the editor chose to share.
        'reviews': [{'recommendation': r.get_recommendation_display(), 'comments': r.comments_to_author}
                    for r in submission.shared_reviews()],
        'history': [{'event': e.event, 'at': e.created_at, 'note': e.note}
                    for e in submission.events.filter(is_public=True).select_related('actor')],
        'files': [{'label': f.get_kind_display(), 'round': f.round, 'uploadedAt': f.uploaded_at,
                   'url': reverse('journal:submission_file', args=[f.pk])}
                  for f in submission.files.all() if f.kind != SubmissionFile.REVIEW_ATTACHMENT],
    }, title=submission.title, noindex=True)


def _author_form_page(request, submission, form, *, title, intro, submit, action, extra=None):
    """An author's form about one manuscript (React: Journal/AuthorForm)."""
    from frontend.forms import form_schema

    return _page(request, 'Journal/AuthorForm', {
        'heading': title, 'intro': intro, 'submit': submit, 'action': action,
        'submission': {'manuscriptId': submission.manuscript_id, 'title': submission.title,
                       'url': reverse('journal:submission_detail', args=[submission.pk])},
        'form': form_schema(form), **(extra or {}),
    }, title=title, noindex=True)


@login_required
def upload_revision(request, pk):
    """Author uploads the next round of a manuscript."""
    submission = get_object_or_404(Submission, pk=pk, submitter=request.user)
    if not submission.awaiting_author:
        messages.error(request, 'This manuscript is not awaiting a revision.')
        return redirect('journal:submission_detail', pk=submission.pk)

    form = RevisionForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            # The round advances first so the new files are stamped with it and
            # the previous round stays intact and readable.
            submission.current_round += 1
            submission.status = Submission.RESUBMITTED
            submission.save(update_fields=['current_round', 'status', 'updated_at'])

            _store_upload(submission, form.cleaned_data['revised_manuscript'],
                          SubmissionFile.ANONYMISED_MANUSCRIPT, request.user)
            _store_upload(submission, form.cleaned_data['response_to_reviewers'],
                          SubmissionFile.RESPONSE_TO_REVIEWERS, request.user)
            if form.cleaned_data.get('revised_title_page'):
                _store_upload(submission, form.cleaned_data['revised_title_page'],
                              SubmissionFile.TITLE_PAGE, request.user)

            submission.log(
                f'Revision submitted (round {submission.current_round})',
                actor=request.user,
                note=form.cleaned_data.get('note_to_editor', ''),
            )

        emails.send_editors_revision_received(submission, request)
        messages.success(request, 'Your revision has been submitted and the editor notified.')
        return redirect('journal:submission_detail', pk=submission.pk)

    return _author_form_page(
        request, submission, form, title='Upload your revision', submit='Submit revision',
        action=reverse('journal:upload_revision', args=[submission.pk]),
        intro=[f'This will become round {submission.current_round + 1}. Your earlier files stay on record — nothing is overwritten.',
               'Keep the manuscript anonymised: it may go back to the same reviewers.'],
    )


@login_required
def resubmit(request, pk):
    """Upload a corrected manuscript after it was returned at screening.

    Unlike a revision, this does not open a new round: nothing has been reviewed,
    so the corrected paper goes back into the screening queue at the same round
    with its manuscript ID and history intact.
    """
    submission = get_object_or_404(Submission, pk=pk, submitter=request.user)
    if not submission.needs_correction:
        messages.error(request, 'This manuscript has not been returned for correction.')
        return redirect('journal:submission_detail', pk=submission.pk)

    form = CorrectedSubmissionForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            _store_upload(submission, form.cleaned_data['corrected_manuscript'],
                          SubmissionFile.ANONYMISED_MANUSCRIPT, request.user)
            if form.cleaned_data.get('corrected_title_page'):
                _store_upload(submission, form.cleaned_data['corrected_title_page'],
                              SubmissionFile.TITLE_PAGE, request.user)

            submission.status = Submission.SUBMITTED
            submission.save(update_fields=['status', 'updated_at'])
            submission.log(
                'Corrected manuscript resubmitted',
                actor=request.user,
                note=form.cleaned_data['note_to_editor'],
            )

        emails.send_editors_corrected_submission(submission, request)
        messages.success(request, 'Thank you — your corrected manuscript is back with the editorial office.')
        return redirect('journal:submission_detail', pk=submission.pk)

    screening = submission.latest_screening
    return _author_form_page(
        request, submission, form, title='Correct and resubmit', submit='Resubmit',
        action=reverse('journal:resubmit', args=[submission.pk]),
        intro=['Your manuscript has not been rejected. The editorial office found a few things to put right before '
               'it goes to the editors. Your reference and history stay the same.'],
        extra={'notes': {
            'title': 'What needs correcting',
            'items': screening.failed_checks if screening else [],
            'text': screening.notes_to_author if screening else '',
        }},
    )


@login_required
def proof_response(request, pk):
    """The author approving a proof, or asking for corrections."""
    submission = get_object_or_404(Submission, pk=pk, submitter=request.user)
    proof = submission.proofs.filter(status=Proof.SENT).first()

    if not proof:
        messages.info(request, 'There is no proof waiting for your approval.')
        return redirect('journal:submission_detail', pk=submission.pk)

    form = ProofResponseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        approved = form.cleaned_data['response'] == ProofResponseForm.APPROVE
        with transaction.atomic():
            proof.status = Proof.APPROVED if approved else Proof.CORRECTIONS_REQUESTED
            proof.corrections = form.cleaned_data.get('corrections', '')
            proof.responded_at = timezone.now()
            proof.save(update_fields=['status', 'corrections', 'responded_at'])

            # Corrections put the paper back with the production team, who will
            # send a further proof; approval clears it for publication.
            submission.status = Submission.PROOF_APPROVED if approved else Submission.IN_PRODUCTION
            submission.save(update_fields=['status', 'updated_at'])
            submission.log(
                f'Proof v{proof.version} approved by the author' if approved
                else f'Corrections requested on proof v{proof.version}',
                actor=request.user,
                note='' if approved else proof.corrections,
            )

        emails.send_editors_proof_response(proof, request)
        messages.success(
            request,
            'Thank you — your approval has been recorded and your article will be published shortly.'
            if approved else
            'Thank you — your corrections have been sent to the production team.',
        )
        return redirect('journal:submission_detail', pk=submission.pk)

    earlier = submission.proofs.exclude(pk=proof.pk).order_by('-version')
    return _author_form_page(
        request, submission, form, title='Your proof is ready', submit='Send my response',
        action=reverse('journal:proof_response', args=[submission.pk]),
        intro=['This is the last point at which an error can be corrected. Please check the author names and '
               'affiliations, the abstract, all tables and figures, and every reference.',
               'Corrections at this stage are limited to errors of fact, typesetting and spelling — the text cannot be rewritten.'],
        extra={'proof': {
            'version': proof.version, 'due': proof.due_date, 'note': proof.note_to_author,
            'url': reverse('journal:proof_file', args=[proof.pk]),
            'earlier': [{'version': p.version, 'sentAt': p.sent_at, 'status': p.get_status_display(),
                         'url': reverse('journal:proof_file', args=[p.pk])} for p in earlier],
        }},
    )


@login_required
def proof_file(request, pk):
    """Download a proof — the author it was sent to, or an editor."""
    proof = get_object_or_404(Proof.objects.select_related('submission'), pk=pk)
    if proof.submission.submitter != request.user and not JournalRole.is_editor(request.user):
        raise Http404('No such file.')

    try:
        handle = proof.file.open('rb')
    except FileNotFoundError:
        raise Http404('That file is no longer on the server.')
    return FileResponse(
        handle, as_attachment=True,
        filename=proof.original_name or f'proof-v{proof.version}.pdf',
    )


@login_required
def withdraw_submission(request, pk):
    submission = get_object_or_404(Submission, pk=pk, submitter=request.user)
    if request.method != 'POST':
        return redirect('journal:submission_detail', pk=submission.pk)
    if not submission.is_open:
        messages.error(request, 'This manuscript is already closed.')
        return redirect('journal:submission_detail', pk=submission.pk)

    submission.status = Submission.WITHDRAWN
    submission.save(update_fields=['status', 'updated_at'])
    submission.log('Withdrawn by the author', actor=request.user)
    # Reviewers should not keep working on a paper that has been pulled.
    for assignment in submission.review_assignments.filter(
        status__in=[ReviewAssignment.INVITED, ReviewAssignment.ACCEPTED]
    ):
        assignment.cancel()

    messages.success(request, 'Your manuscript has been withdrawn.')
    return redirect('journal:my_submissions')


# ------------------------------------------------- article processing charge

@login_required
def pay_apc(request, pk):
    """Start payment of the article processing charge through Paystack."""
    submission = get_object_or_404(Submission, pk=pk, submitter=request.user)
    journal = JournalSettings.load()

    if not submission.apc_is_due:
        messages.info(request, 'There is nothing to pay on this manuscript.')
        return redirect('journal:submission_detail', pk=submission.pk)

    reference = submission.new_apc_reference()
    payload = {
        'email': submission.notification_email,
        'amount': int(submission.apc_amount * 100),  # kobo
        'reference': reference,
        'callback_url': request.build_absolute_uri(reverse('journal:apc_success')),
        'currency': journal.apc_currency,
        'metadata': {
            'submission_id': submission.pk,
            'manuscript_id': submission.manuscript_id,
            'purpose': 'JELTAN article processing charge',
        },
    }

    try:
        response = requests.post(
            'https://api.paystack.co/transaction/initialize',
            headers={
                'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
                'Content-Type': 'application/json',
            },
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

        submission.apc_reference = reference
        submission.save(update_fields=['apc_reference', 'updated_at'])
        from frontend.inertia import location
        return location(request, data['data']['authorization_url'])

    except (requests.exceptions.RequestException, KeyError, ValueError) as e:
        logger.error(f'JELTAN APC initialisation failed for {submission.manuscript_id}: {e}')
        messages.error(
            request,
            'We could not start the payment just now. Please try again in a few minutes.',
        )
        return redirect('journal:submission_detail', pk=submission.pk)


@csrf_exempt
def apc_success(request):
    """Verify an article processing charge with Paystack and move the paper on.

    The webhook records the same payment if the author never comes back here;
    whichever arrives first records it (see journal/payments.py).
    """
    reference = request.GET.get('reference') or request.POST.get('reference')
    submission = Submission.for_apc_reference(reference)

    if not reference or not submission:
        messages.error(request, 'That payment reference was not recognised.')
        return redirect('journal:my_submissions')

    try:
        response = requests.get(
            f'https://api.paystack.co/transaction/verify/{reference}',
            headers={'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}'},
            timeout=30,
        )
        response.raise_for_status()
        verification = response.json()['data']
    except (requests.exceptions.RequestException, KeyError, ValueError) as e:
        logger.error(f'JELTAN APC verification failed for {reference}: {e}')
        messages.error(request, 'We could not verify the payment. Please contact the editorial office.')
        return redirect('journal:submission_detail', pk=submission.pk)

    verification.setdefault('reference', reference)
    outcome = payments.record_apc_payment(submission, verification, request)

    if outcome in (payments.PAID, payments.ALREADY_PAID):
        messages.success(request, 'Payment received — your paper is now in production. A receipt is on its way.')
    elif outcome == payments.NOT_SUCCESSFUL:
        messages.error(request, 'The payment was not completed.')
    elif outcome == payments.SHORT:
        messages.error(request, 'The amount received is short of the article processing charge.')
    else:
        messages.error(
            request,
            'Your payment was received, but no charge was due on this manuscript. '
            'The editorial office has been told and will refund it.',
        )
    return redirect('journal:submission_detail', pk=submission.pk)


# ------------------------------------------------------------ file access

def submission_file(request, pk):
    """Hand out a manuscript file, but only to someone entitled to it.

    Manuscript files live outside MEDIA_ROOT precisely so that this check cannot
    be walked around (see journal/storage.py). The rules:

    * editors may read anything, except on a paper they wrote;
    * the submitting author may read everything but reviewers' attachments;
    * a reviewer with a live assignment may read the anonymised manuscript and
      the supplementary material, and never the title page.
    """
    submission_file_row = get_object_or_404(SubmissionFile.objects.select_related('submission'), pk=pk)
    submission = submission_file_row.submission

    if not _may_read_file(request, submission, submission_file_row):
        raise Http404('No such file.')

    try:
        handle = submission_file_row.file.open('rb')
    except FileNotFoundError:
        raise Http404('That file is no longer on the server.')

    return FileResponse(
        handle,
        as_attachment=True,
        filename=submission_file_row.original_name or 'manuscript',
    )


def _may_read_file(request, submission, file_row):
    user = request.user
    if user.is_authenticated:
        is_editor = JournalRole.is_editor(user)
        if is_editor and not submission.has_conflict(user):
            return True
        # The submitter reads their own files, but not a reviewer's attachment:
        # a Word file carries its author's name in its properties, so editors
        # forward it once anonymised (JL-T12). An editor who co-wrote the paper
        # is treated as its author here.
        if user == submission.submitter or is_editor:
            return file_row.kind != SubmissionFile.REVIEW_ATTACHMENT

    # Reviewers arrive with the token from their invitation email.
    token = request.GET.get('token') or request.session.get('journal_review_token')
    if token:
        assignment = ReviewAssignment.objects.filter(
            token=token, submission=submission,
        ).first()
        if assignment and assignment.status in [ReviewAssignment.ACCEPTED, ReviewAssignment.SUBMITTED]:
            return file_row.is_reviewer_visible
    return False
