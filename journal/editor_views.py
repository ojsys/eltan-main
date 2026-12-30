"""The editorial office: the queue, peer review management, decisions, publishing."""

import logging
import uuid
from datetime import datetime, time
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.template.defaultfilters import pluralize
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode

from . import booklet, emails, ingest, typeset
from .forms import (
    ArticleAuthorFormSet,
    ArticleImportForm,
    CopyeditForm,
    DecisionForm,
    DirectArticleForm,
    DocumentUploadForm,
    GeneratedArticleForm,
    ImportedArticleFormSet,
    IssueForm,
    ProofForm,
    PublishArticleForm,
    ReviewerInviteForm,
    ScreeningForm,
)
from .models import (
    Article,
    ArticleAuthor,
    EditorialDecision,
    Issue,
    JournalRole,
    JournalSettings,
    Proof,
    ReviewAssignment,
    Section,
    Submission,
    SubmissionEvent,
    SubmissionFile,
    UndeliveredEmail,
)

logger = logging.getLogger(__name__)


def editor_required(view):
    """Only journal editors get in — not every member of website staff."""
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not JournalRole.is_editor(request.user):
            raise Http404('Not found.')
        return view(request, *args, **kwargs)
    return wrapper


def chief_required(view):
    """Editors-in-chief, managing editors and site administrators only.

    Publishing an article without review, and editing the published record after
    the fact, are the two things in this system that no peer reviewer and no
    author ever checks. They belong to the people who answer for the journal.
    """
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not JournalRole.is_chief(request.user):
            raise Http404('Not found.')
        return view(request, *args, **kwargs)
    return wrapper


def _handled_submission(request, pk, queryset=None):
    """The manuscript, unless this editor is one of its authors (conflict of interest)."""
    submission_row = get_object_or_404(queryset if queryset is not None else Submission, pk=pk)
    _refuse_conflict(request, submission_row)
    return submission_row


def _handled_assignment(request, pk):
    assignment = get_object_or_404(ReviewAssignment.objects.select_related('submission'), pk=pk)
    _refuse_conflict(request, assignment.submission)
    return assignment


def _refuse_conflict(request, submission_row):
    if submission_row.has_conflict(request.user):
        raise PermissionDenied(
            'You are an author of this manuscript, so another editor must handle it.'
        )


def _conflicted_ids(user):
    """Manuscripts this editor wrote — left out of their queue entirely."""
    mine = Q(submitter=user)
    if user.email:
        mine |= Q(authors__email__iexact=user.email)
    return Submission.objects.filter(mine).values('pk')


def _editor_page(request, component, props, title):
    """An editorial office page (React: Journal/Editor/*). Always noindex."""
    from .views import _page

    return _page(request, component, props, title=title, noindex=True)


@editor_required
def dashboard(request):
    """The editorial queue, ordered by what is actually waiting on someone."""
    submissions = (
        Submission.objects.select_related('section', 'handling_editor').prefetch_related('authors')
        .exclude(pk__in=_conflicted_ids(request.user))
    )

    status_filter = request.GET.get('status', 'open')
    if status_filter == 'open':
        queryset = submissions.in_progress()
    elif status_filter == 'mine':
        queryset = submissions.in_progress().filter(handling_editor=request.user)
    elif status_filter == 'all':
        queryset = submissions
    else:
        queryset = submissions.filter(status=status_filter)

    counts = {
        'awaiting_screening': submissions.filter(status=Submission.SUBMITTED).count(),
        'awaiting_decision': submissions.filter(
            status__in=[Submission.EDITORIAL_SCREENING, Submission.RESUBMITTED]
        ).count(),
        'under_review': submissions.filter(status=Submission.UNDER_REVIEW).count(),
        'awaiting_revision': submissions.filter(
            status__in=Submission.AUTHOR_ACTION_STATUSES + [Submission.RETURNED]
        ).count(),
        'in_production': submissions.filter(
            status__in=Submission.PRODUCTION_STATUSES + [Submission.ACCEPTED]
        ).count(),
        'overdue_reviews': ReviewAssignment.objects.filter(
            status=ReviewAssignment.ACCEPTED, due_date__lt=timezone.localdate(),
        ).count(),
    }

    from . import editor_props as EP

    rows = queryset.annotate(
        review_count=Count('review_assignments', filter=Q(review_assignments__status=ReviewAssignment.SUBMITTED)),
    )[:100]
    return _editor_page(request, 'Journal/Editor/Dashboard', {
        'submissions': [{**EP.manuscript(r), 'authors': r.author_list, 'reviews': r.review_count,
                         'editor': EP._person(r.handling_editor)} for r in rows],
        'counts': counts,
        'filter': status_filter,
        'statuses': [{'value': v, 'label': str(l)} for v, l in Submission.STATUS_CHOICES],
    }, 'Editorial office')


@editor_required
def submission(request, pk):
    """Everything an editor needs on one manuscript, including author identities."""
    submission_row = _handled_submission(
        request, pk,
        Submission.objects.select_related('section', 'handling_editor')
        .prefetch_related('authors', 'files', 'review_assignments', 'decisions'),
    )

    return _workspace(request, submission_row)


def _workspace(request, submission_row, decision_form=None):
    from . import editor_props as EP

    form = decision_form or DecisionForm(submission=submission_row)
    return _editor_page(request, 'Journal/Editor/Submission', EP.workspace(request, submission_row, form),
                        f'{submission_row.manuscript_id} — editorial')


def _files_by_round(submission_row):
    """Files grouped by round, newest round first — the shape the page reads in."""
    grouped = {}
    for file_row in submission_row.files.all():
        grouped.setdefault(file_row.round, []).append(file_row)
    return sorted(grouped.items(), reverse=True)


# New and resubmitted papers are screened as they arrive.
SCREENING_ENTRY_STATUSES = [Submission.SUBMITTED, Submission.RESUBMITTED]
# A revision sent straight to another round of review still has to be screened
# before reviewers are invited, which can only happen once per round.
SCREENING_CATCH_UP_STATUSES = [Submission.EDITORIAL_SCREENING, Submission.UNDER_REVIEW]


def _may_screen(submission_row):
    """Once per round, and never after the paper has moved on to a decision."""
    return (
        submission_row.status in SCREENING_ENTRY_STATUSES + SCREENING_CATCH_UP_STATUSES
        and not submission_row.is_screened
    )


def _told_author(request, result, done):
    """Report an editorial step, and say so plainly when the author was not emailed."""
    ok, error = result
    if ok:
        messages.success(request, done)
    else:
        messages.warning(
            request,
            f'{done} But the email to the author failed ({error}). '
            'It is listed on the manuscript page so you can resend it.',
        )


def _refuse_outside_production(request, submission_row):
    """Copyedits and proofs belong to accepted papers whose charge is settled."""
    if submission_row.status in Submission.PRODUCTION_STATUSES:
        return None
    messages.error(
        request,
        'Copyedits and proofs are for accepted manuscripts in production, '
        'after the charge is paid or waived.',
    )
    return redirect('journal:editor_submission', pk=submission_row.pk)


@editor_required
def screen(request, pk):
    """Administrative screening: the technical check before an editor sees it.

    Passing sends the manuscript on to editorial screening; failing returns it to
    the author for correction, which is not a rejection and keeps the same
    manuscript record.
    """
    submission_row = _handled_submission(request, pk)
    if not _may_screen(submission_row):
        messages.error(
            request,
            'Screening is for new and resubmitted manuscripts. This one has already '
            'been screened for this round, or has moved past that stage.',
        )
        return redirect('journal:editor_submission', pk=pk)
    form = ScreeningForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        passed = form.cleaned_data['outcome'] == 'pass'
        with transaction.atomic():
            report = form.save(commit=False)
            report.submission = submission_row
            report.round = submission_row.current_round
            report.passed = passed
            report.screened_by = request.user
            report.save()

            if not passed:
                submission_row.status = Submission.RETURNED
            elif submission_row.status in SCREENING_ENTRY_STATUSES:
                submission_row.status = Submission.EDITORIAL_SCREENING
            submission_row.save(update_fields=['status', 'updated_at'])
            submission_row.log(
                'Passed administrative screening' if passed
                else 'Returned to the author for correction',
                actor=request.user,
                note=report.notes_to_author if not passed else '',
            )

        if passed:
            _told_author(request, emails.deliver(submission_row, UndeliveredEmail.SCREENING_PASSED, request=request),
                         'Screening passed — the manuscript is ready for an editorial decision.')
        else:
            _told_author(request, emails.deliver(submission_row, UndeliveredEmail.RETURNED, report.pk, request),
                         'Returned to the author with your notes.')
        return redirect('journal:editor_submission', pk=pk)

    from . import editor_props as EP

    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        submission_row, heading='Administrative screening', submit='Record the screening',
        action=reverse('journal:screen', args=[pk]),
        intro=['This is the technical check, not a judgement on the work.',
               'The anonymity check matters most: open the manuscript and confirm it does not identify its authors — '
               'it is the only thing standing between an author’s name and the reviewer judging them.'],
        parts=[{'form': form, 'columns': 1}],
        side=[{'title': 'Files to check', 'links': [{'label': f.get_kind_display(), 'url': reverse('journal:submission_file', args=[f.pk])}
                                                    for f in submission_row.files_for_round()],
               'empty': 'No files were uploaded — this alone is grounds to return the manuscript.'},
              {'title': 'Earlier screenings', 'items': [
                  f"{'Passed' if r.passed else 'Returned'} · round {r.round} · {timezone.localtime(r.screened_at):%d %b %Y}"
                  for r in submission_row.screening_reports.all()]}],
    ), f'Screening — {submission_row.manuscript_id}')


@editor_required
def upload_copyedit(request, pk):
    """Store the copyedited manuscript against the paper."""
    submission_row = _handled_submission(request, pk)
    refused = _refuse_outside_production(request, submission_row)
    if refused:
        return refused
    form = CopyeditForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        SubmissionFile.objects.create(
            submission=submission_row,
            kind=SubmissionFile.PRODUCTION,
            file=form.cleaned_data['copyedited_file'],
            round=submission_row.current_round,
            uploaded_by=request.user,
        )
        submission_row.log(
            'Copyedited manuscript uploaded',
            actor=request.user,
            note=form.cleaned_data.get('note', ''),
        )
        messages.success(request, 'Copyedited manuscript saved. You can now send a proof to the author.')
        return redirect('journal:editor_submission', pk=pk)

    from . import editor_props as EP

    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        submission_row, heading='Upload the copyedited manuscript', submit='Save',
        action=reverse('journal:upload_copyedit', args=[pk]),
        intro=['Kept on file as the production record. The author sees the typeset proof, which you send from the '
               'manuscript page once the file is ready.'],
        parts=[{'form': form, 'columns': 1}],
    ), f'Copyediting — {submission_row.manuscript_id}')


@editor_required
def send_proof(request, pk):
    """Send a typeset proof to the author for approval."""
    submission_row = _handled_submission(request, pk)
    refused = _refuse_outside_production(request, submission_row)
    if refused:
        return refused
    form = ProofForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            # Any earlier proof is superseded — only one is ever live, so an
            # author cannot approve a version that has been replaced.
            submission_row.proofs.filter(status=Proof.SENT).update(status=Proof.SUPERSEDED)

            proof = form.save(commit=False)
            proof.submission = submission_row
            proof.version = submission_row.proofs.count() + 1
            proof.sent_by = request.user
            proof.save()

            submission_row.status = Submission.PROOF_REVIEW
            submission_row.save(update_fields=['status', 'updated_at'])
            submission_row.log(f'Proof v{proof.version} sent to the author', actor=request.user)

        _told_author(request, emails.deliver(submission_row, UndeliveredEmail.PROOF, proof.pk, request),
                     'The proof has been saved and sent to the author for approval.')
        return redirect('journal:editor_submission', pk=pk)

    from . import editor_props as EP

    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        submission_row, heading='Send a proof to the author', submit='Send the proof',
        action=reverse('journal:send_proof', args=[pk]),
        intro=['The author is emailed a link to download the proof and either approve it or list corrections.',
               'Sending a new proof supersedes any earlier one still awaiting a response.'],
        parts=[{'form': form, 'columns': 1}],
        side=[{'title': 'Proof history', 'items': [
            f'Version {p.version} — {p.get_status_display()}, sent {timezone.localtime(p.sent_at):%d %b %Y}' + (f': {p.corrections}' if p.corrections else '')
            for p in submission_row.proofs.all()]}],
    ), f'Send a proof — {submission_row.manuscript_id}')


@chief_required
def assign_editor(request, pk):
    """Hand a manuscript to a handling editor. A chief's task (JL-T14)."""
    submission_row = _handled_submission(request, pk)
    if request.method != 'POST':
        return redirect('journal:editor_submission', pk=pk)

    editor_id = request.POST.get('editor')
    if not editor_id:
        submission_row.handling_editor = None
        submission_row.save(update_fields=['handling_editor', 'updated_at'])
        messages.success(request, 'Handling editor cleared.')
        return redirect('journal:editor_submission', pk=pk)

    role = get_object_or_404(JournalRole, pk=editor_id, is_active=True)
    if submission_row.has_conflict(role.user):
        messages.error(request, 'That editor is an author of this manuscript. Choose another editor.')
        return redirect('journal:editor_submission', pk=pk)
    submission_row.handling_editor = role.user
    submission_row.save(update_fields=['handling_editor', 'updated_at'])
    submission_row.log(
        f'Assigned to {role.user.get_full_name() or role.user.email}',
        actor=request.user,
        is_public=False,
    )
    messages.success(request, f'Assigned to {role.user.get_full_name() or role.user.email}.')
    return redirect('journal:editor_submission', pk=pk)


@editor_required
def invite_reviewer(request, pk):
    """Invite a reviewer for the current round."""
    submission_row = _handled_submission(request, pk)

    # The screening gate. Administrative screening is where a manuscript's
    # anonymity is verified, so inviting a reviewer before it has passed would
    # put an un-checked paper in front of the person judging it.
    if not submission_row.is_screened:
        messages.error(
            request,
            'This manuscript has not passed administrative screening for the current round. '
            'Screen it first — that check is what confirms it is properly anonymised.',
        )
        return redirect('journal:editor_submission', pk=pk)

    form = ReviewerInviteForm(request.POST or None, submission=submission_row)

    if request.method == 'POST' and form.is_valid():
        assignment = form.save(commit=False)
        assignment.submission = submission_row
        assignment.round = submission_row.current_round
        assignment.invited_by = request.user
        # A reviewer who already has an account gets their history linked.
        assignment.reviewer_user = _find_user(assignment.reviewer_email)
        assignment.save()

        ok, error = emails.send_review_invitation(
            assignment, form.cleaned_data.get('personal_message', ''), request,
        )
        submission_row.log(
            f'Review invitation sent to {assignment.reviewer_name}',
            actor=request.user,
            is_public=False,
        )
        # Moving to 'under review' on the first invitation saves the editor a
        # second click and keeps the queue honest about where the paper is.
        if submission_row.status in [
            Submission.SUBMITTED, Submission.EDITORIAL_SCREENING, Submission.RESUBMITTED,
        ]:
            submission_row.status = Submission.UNDER_REVIEW
            submission_row.save(update_fields=['status', 'updated_at'])

        if ok:
            messages.success(request, f'Invitation sent to {assignment.reviewer_email}.')
        else:
            messages.warning(
                request,
                f'The reviewer was added, but the invitation email failed: {error}. '
                f'You can resend it from the manuscript page.',
            )
        return redirect('journal:editor_submission', pk=pk)

    from . import editor_props as EP

    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        submission_row, heading='Invite a reviewer', submit='Send the invitation',
        action=reverse('journal:invite_reviewer', args=[pk]),
        intro=['The reviewer gets an email with a private link. They do not need an account, and they will only ever '
               'see the anonymised manuscript — never the title page or the author list.'],
        parts=[{'form': form}],
    ), f'Invite a reviewer — {submission_row.manuscript_id}')


def _find_user(email):
    from account.models import CustomUser
    return CustomUser.objects.filter(email__iexact=email).first()


@editor_required
def resend_invitation(request, pk):
    assignment = _handled_assignment(request, pk)
    if request.method != 'POST':
        return redirect('journal:editor_submission', pk=assignment.submission_id)

    ok, error = emails.send_review_invitation(assignment, '', request)
    if ok:
        messages.success(request, f'Invitation resent to {assignment.reviewer_email}.')
    else:
        messages.error(request, f'The email failed: {error}')
    return redirect('journal:editor_submission', pk=assignment.submission_id)


@editor_required
def remind_reviewer(request, pk):
    assignment = _handled_assignment(request, pk)
    if request.method != 'POST':
        return redirect('journal:editor_submission', pk=assignment.submission_id)

    ok, error = emails.send_review_reminder(assignment, request)
    if ok:
        assignment.reminder_sent_at = timezone.now()
        assignment.save(update_fields=['reminder_sent_at'])
        messages.success(request, f'Reminder sent to {assignment.reviewer_email}.')
    else:
        messages.error(request, f'The reminder failed: {error}')
    return redirect('journal:editor_submission', pk=assignment.submission_id)


@editor_required
def cancel_review(request, pk):
    assignment = _handled_assignment(request, pk)
    if request.method != 'POST':
        return redirect('journal:editor_submission', pk=assignment.submission_id)

    assignment.cancel()
    assignment.submission.log(
        f'Review request to {assignment.reviewer_name} cancelled',
        actor=request.user,
        is_public=False,
    )
    messages.success(request, 'Review request cancelled — their link no longer works.')
    return redirect('journal:editor_submission', pk=assignment.submission_id)


@editor_required
def record_decision(request, pk):
    """Record an editorial decision and send the letter.

    The decision drives the manuscript's status through
    ``EditorialDecision.RESULTING_STATUS``, so a decision can never be recorded
    without the paper actually moving.
    """
    submission_row = _handled_submission(request, pk)
    form = DecisionForm(request.POST or None, submission=submission_row)

    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            decision = form.save(commit=False)
            decision.submission = submission_row
            decision.round = submission_row.current_round
            decision.editor = request.user
            if decision.decision in EditorialDecision.INTERNAL_DECISIONS:
                # The author is not written to about an internal move, and the
                # reviews that arrive later must wait for the real decision.
                decision.share_reviews_with_author = False
            decision.save()

            submission_row.status = EditorialDecision.RESULTING_STATUS[decision.decision]
            submission_row.decided_at = timezone.now()
            submission_row.save(update_fields=['status', 'decided_at', 'updated_at'])
            submission_row.log(
                f'Editorial decision: {decision.get_decision_display()}',
                actor=request.user,
            )

            if decision.decision == EditorialDecision.ACCEPT:
                # Acceptance raises the article processing charge, or clears it
                # straight to production when the journal has waived the fee.
                submission_row.start_apc()
            elif decision.decision == EditorialDecision.WITHDRAW:
                # Reviewers must not keep working on a paper that has been pulled.
                for assignment in submission_row.review_assignments.filter(
                    status__in=[ReviewAssignment.INVITED, ReviewAssignment.ACCEPTED]
                ):
                    assignment.cancel()

        done = f'Decision recorded: {decision.get_decision_display()}.'
        # Sending a paper for review is an internal move — the author is told
        # when the outcome arrives, not every time it changes desk.
        if decision.decision == EditorialDecision.ACCEPT and submission_row.apc_is_due:
            _told_author(request, emails.deliver(submission_row, UndeliveredEmail.ACCEPTANCE, request=request), done)
        elif decision.decision not in EditorialDecision.INTERNAL_DECISIONS:
            _told_author(request, emails.deliver(submission_row, UndeliveredEmail.DECISION, decision.pk, request), done)
        else:
            messages.success(request, done)
        return redirect('journal:editor_submission', pk=pk)

    messages.error(request, 'Please correct the decision form.')
    return _workspace(request, submission_row, decision_form=form)


@editor_required
def resend_email(request, pk):
    """Try an author email that failed again (JL-T9)."""
    failure = get_object_or_404(UndeliveredEmail.objects.select_related('submission'), pk=pk)
    _refuse_conflict(request, failure.submission)
    if request.method == 'POST' and failure.delivered_at is None:
        ok, error = emails.deliver(failure.submission, failure.kind, failure.object_id, request)
        if ok:
            messages.success(request, f'{failure.get_kind_display()} sent.')
        else:
            messages.error(request, f'It failed again: {error}')
    return redirect('journal:editor_submission', pk=failure.submission_id)


@chief_required
def waive_apc(request, pk):
    """Waive the charge for one paper — hardship, invited papers, editorials.

    A chief's task (JL-T14): it is the journal giving up money.
    """
    submission_row = _handled_submission(request, pk)
    if request.method != 'POST':
        return redirect('journal:editor_submission', pk=pk)
    if not submission_row.apc_is_due:
        messages.error(request, 'There is no charge waiting to be paid on this manuscript.')
        return redirect('journal:editor_submission', pk=pk)

    submission_row.apc_status = Submission.APC_WAIVED
    if submission_row.status == Submission.ACCEPTED:
        submission_row.status = Submission.IN_PRODUCTION
    submission_row.save(update_fields=['apc_status', 'status', 'updated_at'])
    submission_row.log('Article processing charge waived', actor=request.user)
    messages.success(request, 'The charge has been waived and the paper moved to production.')
    return redirect('journal:editor_submission', pk=pk)


PUBLISHABLE_STATUSES = Submission.PRODUCTION_STATUSES + [Submission.PUBLISHED]


@chief_required
def publish(request, pk):
    """Turn an accepted manuscript into a published article.

    The form is pre-filled from the manuscript — title, abstract, keywords and
    the author list — because retyping metadata at the last step is where
    published records pick up errors.

    Only editors-in-chief and managing editors publish, and only a paper in
    production: accepted, with its charge paid or waived. A published article
    stays editable here for corrections.
    """
    submission_row = _handled_submission(request, pk)
    if submission_row.status not in PUBLISHABLE_STATUSES:
        messages.error(
            request,
            'Only an accepted manuscript in production can be published — '
            'it needs an acceptance decision and its charge paid or waived first.',
        )
        return redirect('journal:editor_submission', pk=pk)
    article = getattr(submission_row, 'article', None)
    # Read before the form touches the instance: only the first publication
    # emails the author, never a later correction (JL-T11).
    was_published = bool(article and article.pk and article.is_published)

    if article is None:
        article = Article(
            submission=submission_row,
            section=submission_row.section,
            title=submission_row.title,
            abstract=submission_row.abstract,
            keywords=submission_row.keywords,
        )

    form = PublishArticleForm(request.POST or None, request.FILES or None, instance=article)
    formset = ArticleAuthorFormSet(
        request.POST or None,
        instance=article if article.pk else None,
        prefix='authors',
        initial=[] if article.pk else [
            {
                'first_name': author.first_name,
                'last_name': author.last_name,
                'affiliation': author.affiliation,
                'country': author.country,
                'email': author.email,
                'orcid': author.orcid,
            }
            for author in submission_row.authors.all()
        ],
    )
    if not article.pk:
        formset.extra = max(submission_row.authors.count(), 1)

    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            published_article = form.save(commit=False)
            published_article.submission = submission_row
            published_article.section = submission_row.section
            published_article.save()

            formset.instance = published_article
            for index, author in enumerate(formset.save(commit=False)):
                author.article = published_article
                author.order = index
                author.save()
            for deleted in formset.deleted_objects:
                deleted.delete()

            if published_article.is_published:
                submission_row.status = Submission.PUBLISHED
                submission_row.save(update_fields=['status', 'updated_at'])
                submission_row.log('Published', actor=request.user)

        if published_article.is_published and not was_published:
            _told_author(request, emails.deliver(submission_row, UndeliveredEmail.PUBLISHED, request=request),
                         'The article is published and the author has been told.')
        elif published_article.is_published:
            messages.success(request, 'Correction saved. The author was not emailed again.')
        else:
            messages.success(request, 'Saved. The article is not public until you tick "Publish now".')
        return redirect('journal:editor_submission', pk=pk)

    from . import editor_props as EP

    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        submission_row, heading='Edit the published article' if was_published else 'Publish this article', submit='Save',
        action=reverse('journal:publish', args=[pk]),
        intro=['The metadata is pre-filled from the manuscript. Upload the typeset PDF, set the pages and the issue, '
               'then tick "Publish now" when it should become public — the author is emailed as soon as it does.'],
        parts=[{'form': form, 'title': 'Article'},
               {'formset': formset, 'title': 'Authors as they should be credited', 'itemLabel': 'Author'}],
    ), f'Publish — {submission_row.manuscript_id}')


# ------------------------------------------------------------------ issues

@editor_required
def issue_list(request):
    return _editor_page(request, 'Journal/Editor/Issues', {
        'issues': [{'label': i.label, 'title': i.title, 'articles': i.article_count, 'published': i.is_published,
                    'url': reverse('journal:issue_edit', args=[i.pk])}
                   for i in Issue.objects.annotate(article_count=Count('articles'))],
    }, 'Issues')


@editor_required
def issue_create(request):
    form = IssueForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        issue = form.save()
        messages.success(request, f'{issue.label} created.')
        return redirect('journal:editor_issues')
    return _issue_page(request, form)


@editor_required
def issue_edit(request, pk):
    issue = get_object_or_404(Issue, pk=pk)
    form = IssueForm(request.POST or None, request.FILES or None, instance=issue)
    if request.method == 'POST' and form.is_valid():
        form.save()
        if issue.booklet:
            messages.success(
                request, f'{issue.label} updated. Rebuild the booklet to include the changes.',
            )
        else:
            messages.success(request, f'{issue.label} updated.')
        return redirect('journal:issue_edit', pk=issue.pk)
    return _issue_page(request, form, issue)


def _issue_page(request, form, issue=None):
    """Create or edit an issue, with its booklet and article order (React: Journal/Editor/Issue)."""
    from frontend.forms import form_schema

    props = {
        'form': form_schema(form),
        'action': reverse('journal:issue_edit', args=[issue.pk]) if issue else reverse('journal:issue_create'),
        'issue': None,
    }
    if issue:
        props['issue'] = {
            'label': issue.label,
            'published': issue.is_published,
            'autoPaginate': issue.paginate_automatically,
            'hasCover': bool(issue.cover_image),
            'booklet': {
                'stale': issue.booklet_is_stale, 'public': issue.booklet_is_public, 'builtAt': issue.booklet_built_at,
                'note': issue.booklet_note, 'downloads': issue.booklet_download_count,
                'previewUrl': reverse('journal:issue_booklet_preview', args=[issue.pk]),
            } if issue.booklet else None,
            'urls': {
                'build': reverse('journal:issue_build_booklet', args=[issue.pk]),
                'visibility': reverse('journal:issue_booklet_visibility', args=[issue.pk]),
                'delete': reverse('journal:issue_delete_booklet', args=[issue.pk]),
                'order': reverse('journal:issue_order', args=[issue.pk]),
            },
            'articles': [{
                'id': a.pk, 'title': a.title, 'order': a.issue_order or index, 'section': a.section.name if a.section_id else '',
                'authors': a.author_list, 'pages': a.page_range or '', 'published': a.is_published,
                'ownPages': bool(a.pdf and not a.body_html), 'typesetNote': a.typeset_note,
            } for index, a in enumerate(issue.articles.select_related('section').prefetch_related('authors'), start=1)],
        }
    return _editor_page(request, 'Journal/Editor/Issue', props, f'Edit {issue.label}' if issue else 'Create an issue')


@editor_required
def issue_order(request, pk):
    """Save the order of an issue's articles — the order its pages will follow.

    Each article gets a position box; whatever numbers the editor types, they
    are read as a ranking and stored as 1, 2, 3… so a later insertion never has
    to find room between two equal numbers.
    """
    issue = get_object_or_404(Issue, pk=pk)
    if request.method != 'POST':
        return redirect('journal:issue_edit', pk=pk)

    articles = list(issue.articles.all())
    current = {article.pk: index for index, article in enumerate(articles)}

    def position(article):
        raw = request.POST.get(f'order_{article.pk}', '').strip()
        try:
            return (int(raw), current[article.pk])
        except ValueError:
            return (10 ** 6, current[article.pk])

    changed = 0
    for rank, article in enumerate(sorted(articles, key=position), start=1):
        if article.issue_order != rank:
            Article.objects.filter(pk=article.pk).update(
                issue_order=rank, updated_at=timezone.now(),
            )
            changed += 1

    if changed:
        messages.success(
            request,
            'Article order saved. Build the booklet to number the pages in this order.',
        )
    else:
        messages.info(request, 'The order was unchanged.')
    return redirect('journal:issue_edit', pk=pk)


@chief_required
def issue_build_booklet(request, pk):
    """Paginate the issue and bind its booklet.

    Can rewrite the page numbers of published articles, so it is the chief's
    action, and a POST.
    """
    issue = get_object_or_404(Issue, pk=pk)
    if request.method != 'POST':
        return redirect('journal:issue_edit', pk=pk)

    try:
        note = booklet.build(issue)
    except booklet.BookletError as exc:
        messages.error(request, str(exc))
    except Exception:                                    # noqa: BLE001
        logger.exception('Building the booklet for issue %s failed', issue.pk)
        messages.error(
            request,
            'The booklet could not be built. The error has been logged; '
            'try `manage.py build_issue_booklet` for the full message.',
        )
    else:
        messages.success(
            request,
            f'Booklet built: {note} It is hidden from readers until you choose to show it.',
        )
    return redirect('journal:issue_edit', pk=pk)


@chief_required
def issue_booklet_visibility(request, pk):
    """Show the booklet to readers on the issue page, or hide it again."""
    issue = get_object_or_404(Issue, pk=pk)
    if request.method != 'POST':
        return redirect('journal:issue_edit', pk=pk)
    if not issue.booklet:
        messages.error(request, 'There is no booklet to show. Build one first.')
        return redirect('journal:issue_edit', pk=pk)

    issue.booklet_is_public = request.POST.get('public') == '1'
    issue.save(update_fields=['booklet_is_public'])
    if not issue.booklet_is_public:
        messages.success(request, 'The booklet is hidden from readers.')
    elif issue.is_published:
        messages.success(request, 'Readers can now download the booklet from the issue page.')
    else:
        messages.success(
            request, 'The booklet will be offered to readers once the issue is published.',
        )
    return redirect('journal:issue_edit', pk=pk)


@chief_required
def issue_delete_booklet(request, pk):
    """Delete the stored booklet, so a new one can be built in its place."""
    issue = get_object_or_404(Issue, pk=pk)
    if request.method != 'POST':
        return redirect('journal:issue_edit', pk=pk)
    if issue.booklet:
        issue.delete_booklet()
        messages.success(request, 'The booklet was deleted. Build it again when you are ready.')
    return redirect('journal:issue_edit', pk=pk)


@editor_required
def issue_booklet_preview(request, pk):
    """The stored booklet, for editors — before the issue is public, too."""
    issue = get_object_or_404(Issue, pk=pk)
    if not issue.booklet:
        raise Http404('This issue has no booklet yet.')
    return FileResponse(issue.booklet.open('rb'), filename=issue.booklet_filename)


# ------------------------------------------------------------------ portal

def _median(values):
    """Median of a list of numbers, or None when there is nothing to average.

    The mean is the wrong summary for editorial turnaround: one manuscript that
    sat for two years drags it somewhere no paper actually went.
    """
    ordered = sorted(values)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def _action_lanes(submissions):
    """What the editorial office owes someone, in the order it should be cleared.

    Each lane is work that stops if nobody picks it up. Things waiting on an
    author or a reviewer are not lanes — chasing those is a different job, and
    mixing them in is how a queue stops meaning anything.
    """
    today = timezone.localdate()

    overdue_review_ids = list(
        ReviewAssignment.objects.filter(
            status=ReviewAssignment.ACCEPTED, due_date__lt=today,
        ).values_list('submission_id', flat=True)
    )

    lanes = [
        {
            'key': 'screening',
            'title': 'Awaiting administrative screening',
            'blurb': 'Nothing may go to a reviewer until anonymity has been checked.',
            'tone': 'warn',
            'rows': submissions.filter(status=Submission.SUBMITTED),
        },
        {
            'key': 'decision',
            'title': 'Awaiting an editorial decision',
            'blurb': 'Screened or revised, and now waiting on an editor.',
            'tone': 'warn',
            'rows': submissions.filter(
                status__in=[Submission.EDITORIAL_SCREENING, Submission.RESUBMITTED]
            ),
        },
        {
            'key': 'unassigned',
            'title': 'No handling editor',
            'blurb': 'Open manuscripts nobody owns.',
            'tone': 'alert',
            'rows': submissions.in_progress().filter(handling_editor__isnull=True),
        },
        {
            'key': 'overdue',
            'title': 'Overdue reviews',
            'blurb': 'A reviewer accepted and the date has passed.',
            'tone': 'alert',
            'rows': submissions.filter(pk__in=overdue_review_ids),
        },
        {
            'key': 'apc',
            'title': 'Awaiting the article processing charge',
            'blurb': 'Accepted, but the charge is unpaid and production has not started.',
            'tone': 'info',
            'rows': submissions.filter(
                status=Submission.ACCEPTED, apc_status=Submission.APC_PENDING,
            ),
        },
        {
            'key': 'production',
            'title': 'In production',
            'blurb': 'Copyediting, proofs and papers ready to be published.',
            'tone': 'info',
            'rows': submissions.filter(status__in=Submission.PRODUCTION_STATUSES),
        },
    ]

    for lane in lanes:
        rows = list(lane['rows'][:25])
        lane['rows'] = rows
        lane['count'] = len(rows)
    return lanes


def _decision_statistics(decisions):
    """Headline numbers for the filtered decision log."""
    by_decision = []
    labels = dict(EditorialDecision.DECISION_CHOICES)
    counts = dict(
        decisions.values_list('decision').annotate(total=Count('id'))
    )
    total = sum(counts.values())
    for value, label in EditorialDecision.DECISION_CHOICES:
        if counts.get(value):
            by_decision.append({
                'label': label,
                'count': counts[value],
                'share': round(counts[value] * 100 / total) if total else 0,
            })

    # Acceptance rate is counted over decisions that settled a paper, so a
    # revision request is not read as a rejection while the paper is still live.
    accepted = counts.get(EditorialDecision.ACCEPT, 0)
    settled = accepted + sum(
        counts.get(value, 0) for value in EditorialDecision.CLOSING_DECISIONS
        if value != EditorialDecision.WITHDRAW
    )

    turnarounds = [
        (timezone.localtime(decision.decided_at).date() - timezone.localtime(decision.submission.submitted_at).date()).days
        for decision in decisions.select_related('submission')[:500]
        if decision.submission.submitted_at
    ]

    return {
        'total': total,
        'by_decision': by_decision,
        'labels': labels,
        'accepted': accepted,
        'settled': settled,
        'acceptance_rate': round(accepted * 100 / settled) if settled else None,
        'median_days': _median(turnarounds),
    }


@editor_required
def portal(request):
    """The editorial portal: every decision, and everything still owed one.

    The dashboard answers 'what is in the pipeline'. This answers the questions
    that span manuscripts — what has this journal decided, how fast, by whom,
    and what is stuck — which is what an editor-in-chief or an administrator is
    actually looking for, and what no per-manuscript page can show.
    """
    conflicted = _conflicted_ids(request.user)
    submissions = Submission.objects.select_related('section', 'handling_editor').exclude(pk__in=conflicted)

    decisions = EditorialDecision.objects.select_related(
        'submission', 'submission__section', 'editor',
    ).exclude(submission__in=conflicted)

    filters = {
        'decision': request.GET.get('decision', ''),
        'section': request.GET.get('section', ''),
        'editor': request.GET.get('editor', ''),
        'q': request.GET.get('q', '').strip(),
    }
    if filters['decision']:
        decisions = decisions.filter(decision=filters['decision'])
    if filters['section']:
        decisions = decisions.filter(submission__section__slug=filters['section'])
    if filters['editor']:
        decisions = decisions.filter(editor_id=filters['editor'])
    if filters['q']:
        decisions = decisions.filter(
            Q(submission__manuscript_id__icontains=filters['q'])
            | Q(submission__title__icontains=filters['q'])
        )

    statistics = _decision_statistics(decisions)
    page = Paginator(decisions, 25).get_page(request.GET.get('page'))

    # The querystring minus `page`, so paging does not drop the filters.
    query = request.GET.copy()
    query.pop('page', None)

    from . import editor_props as EP

    lanes = _action_lanes(submissions)
    return _editor_page(request, 'Journal/Editor/Portal', {
        'role': JournalRole.describe(request.user) or '',
        'isSiteAdmin': JournalRole.is_site_admin(request.user),
        'totals': {
            'submissions': submissions.count(),
            'open': submissions.in_progress().count(),
            'published': Article.objects.filter(is_published=True).count(),
            'sections': Section.objects.filter(is_active=True).count(),
        },
        'lanes': [{'key': lane['key'], 'title': lane['title'], 'blurb': lane['blurb'], 'tone': lane['tone'],
                   'count': lane['count'],
                   'rows': [{**EP.manuscript(r), 'editor': EP._person(r.handling_editor)} for r in lane['rows']]}
                  for lane in lanes],
        'decisions': [{'manuscript': EP.manuscript(d.submission), 'decision': d.get_decision_display(),
                       'decisionKey': d.decision, 'round': d.round, 'at': d.decided_at, 'editor': EP._person(d.editor)}
                      for d in page.object_list],
        'pagination': {'page': page.number, 'pages': page.paginator.num_pages},
        'filters': filters,
        'choices': {
            'decision': [{'value': v, 'label': str(l)} for v, l in EditorialDecision.DECISION_CHOICES],
            'section': [{'value': sec.slug, 'label': sec.name} for sec in Section.objects.all()],
            'editor': [{'value': str(r.user_id), 'label': EP._person(r.user)}
                       for r in JournalRole.objects.filter(is_active=True).select_related('user')],
        },
        'statistics': {
            'total': statistics['total'], 'accepted': statistics['accepted'], 'settled': statistics['settled'],
            'acceptanceRate': statistics['acceptance_rate'], 'medianDays': statistics['median_days'],
            'byDecision': statistics['by_decision'],
        },
        'events': [{'event': e.event, 'at': e.created_at, 'actor': EP._person(e.actor),
                    'manuscriptId': e.submission.manuscript_id,
                    'url': reverse('journal:editor_submission', args=[e.submission_id])}
                   for e in SubmissionEvent.objects.select_related('submission', 'actor')
                   .exclude(submission__in=conflicted).order_by('-created_at')[:30]],
        'issues': [{'label': i.label, 'published': i.is_published, 'url': reverse('journal:issue_edit', args=[i.pk])}
                   for i in Issue.objects.all()[:8]],
    }, 'Editorial portal')


# ------------------------------------------------------ articles loaded by hand

def _article_authors_formset(request, article, prefix='authors'):
    return ArticleAuthorFormSet(
        request.POST or None, prefix=prefix,
        instance=article if article.pk else None,
    )


def _save_article_authors(formset, article):
    """Save the byline, numbered by the order the forms appear on the page.

    ``formset.save(commit=False)`` hands back only the forms that changed, so
    numbering *those* would push a single edited author to position one and
    scramble a byline that nobody touched. The order has to come from the whole
    formset, every time.
    """
    formset.instance = article
    formset.save()

    position = 0
    for author_form in formset.forms:
        author = author_form.instance
        if author.pk is None or author_form in formset.deleted_forms:
            continue
        if author.order != position:
            author.order = position
            author.save(update_fields=['order'])
        position += 1


@chief_required
def article_list(request):
    """Everything in the published record, whatever route it took to get there."""
    articles = Article.objects.select_related('issue', 'section', 'added_by').prefetch_related('authors')

    view = request.GET.get('show', 'all')
    if view == 'published':
        articles = articles.filter(is_published=True)
    elif view == 'draft':
        articles = articles.filter(is_published=False)
    elif view == 'online_first':
        articles = articles.filter(is_published=True, issue__isnull=True)
    elif view == 'direct':
        articles = articles.filter(submission__isnull=True)

    search = request.GET.get('q', '').strip()
    if search:
        articles = articles.filter(
            Q(title__icontains=search) | Q(doi__icontains=search)
            | Q(authors__last_name__icontains=search)
        ).distinct()

    return _editor_page(request, 'Journal/Editor/Articles', {
        'articles': [{
            'title': a.title, 'authors': a.author_list, 'publishedAt': a.published_at,
            'section': a.section.name if a.section_id else '',
            'issue': a.issue.label if a.issue_id else ('Online first' if a.is_published else ''),
            'pages': a.page_range or '', 'reviewedHere': a.was_reviewed_here, 'published': a.is_published,
            'url': reverse('journal:article_edit', args=[a.pk]),
            # A staged article generated from a document goes back to the page it came from.
            'checkUrl': reverse('journal:article_generated', args=[a.pk]) if not a.is_published and a.source_file else None,
            'viewUrl': a.get_absolute_url() if a.is_published else None,
            'galleyUrl': None if a.is_published else reverse('journal:article_galley', args=[a.pk]),
        } for a in articles.order_by('-published_at', '-created_at')[:200]],
        'counts': {
            'all': Article.objects.count(),
            'published': Article.objects.filter(is_published=True).count(),
            'draft': Article.objects.filter(is_published=False).count(),
            'direct': Article.objects.filter(submission__isnull=True).count(),
        },
        'view': view,
        'search': search,
    }, 'Articles')


@chief_required
def article_create(request):
    """Publish an article that has already been reviewed, without a manuscript.

    Papers reviewed elsewhere, invited pieces, and the back catalogue all arrive
    ready to typeset. Forcing them through the submission pipeline would mean
    inventing a review that never happened, so they are loaded here instead —
    and ``added_by`` records who did it, since nothing else in the record can.
    """
    article = Article()

    # Loading an issue is loading a run of articles, so the section and issue
    # of the last one carry over to the next.
    initial = {}
    for field in ('section', 'issue'):
        if request.GET.get(field):
            initial[field] = request.GET[field]

    form = DirectArticleForm(request.POST or None, request.FILES or None, initial=initial)
    formset = _article_authors_formset(request, article)

    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            saved = form.save(commit=False)
            saved.added_by = request.user
            saved.save()
            _save_article_authors(formset, saved)

        # After the byline is stored, never before: the galley prints the
        # authors, so typesetting first would set a paper with no names on it.
        typeset.typeset(saved)

        if saved.is_published and form.cleaned_data.get('notify_authors'):
            _announce_published(request, saved)
        messages.success(
            request,
            f'"{saved.title[:60]}" published.' if saved.is_published
            else f'"{saved.title[:60]}" saved as a draft — it is not public until you tick "Publish now".',
        )

        if 'save_and_add' in request.POST:
            carry = {'section': saved.section_id or '', 'issue': saved.issue_id or ''}
            return redirect(
                reverse('journal:article_create') + '?'
                + urlencode({key: value for key, value in carry.items() if value})
            )
        return redirect('journal:editor_articles')

    return _article_form_page(request, form, formset, None)


def _announce_published(request, article):
    """Email the author that the article is live; warn the editor if it fails."""
    if article.submission_id:
        ok, error = emails.deliver(article.submission, UndeliveredEmail.PUBLISHED, request=request)
    else:
        ok, error = emails.send_published(article, request)
    if not ok:
        messages.warning(request, f'The "published" email to the author failed ({error}).')
    return ok


@chief_required
def article_edit(request, pk):
    """Correct a published article — metadata, PDF, authors, issue placement.

    Corrections have to be possible without the Django admin, because the admin
    does not run the slug, page-range or publication-date rules that keep the
    published record citable.
    """
    article = get_object_or_404(
        Article.objects.select_related('submission', 'issue', 'section'), pk=pk,
    )
    was_published = article.is_published

    form = DirectArticleForm(request.POST or None, request.FILES or None, instance=article)
    formset = _article_authors_formset(request, article)

    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            saved = form.save()
            _save_article_authors(formset, saved)

            # An article published from a manuscript has to keep the manuscript
            # in step, or the author's own page still says "in production".
            if saved.is_published and saved.submission_id:
                submission_row = saved.submission
                if submission_row.status != Submission.PUBLISHED:
                    submission_row.status = Submission.PUBLISHED
                    submission_row.save(update_fields=['status', 'updated_at'])
                    submission_row.log('Published', actor=request.user)

        # The galley prints the title, byline and front matter, so a correction
        # to any of them means the PDF readers download is now out of date.
        if saved.source_file or saved.pdf:
            typeset.typeset(saved)

        # Only on the transition: editing the pages of a live article must not
        # email its authors again.
        if saved.is_published and not was_published and form.cleaned_data.get('notify_authors'):
            if _announce_published(request, saved):
                messages.success(request, 'The article is published and the authors have been told.')
        else:
            messages.success(request, 'Saved.')
        return redirect('journal:editor_articles')

    return _article_form_page(request, form, formset, article)


def _article_form_page(request, form, formset, article):
    """Enter an article by hand, or correct one already in the record."""
    from . import editor_props as EP

    notices, side = [], []
    if not article:
        notices.append({'tone': 'warn', 'title': 'This bypasses peer review.', 'body':
                        'Nothing here is screened, sent to a reviewer or decided on — the article goes into the published '
                        'record as it stands, and your name is recorded against it. Use it for papers reviewed elsewhere, '
                        'invited pieces, and the back catalogue. A paper still to be reviewed belongs in the manuscript queue.'})
    elif article.submission_id:
        notices.append({'tone': 'info', 'title': f'Published from {article.submission.manuscript_id}', 'body':
                        'The manuscript carries the review history. Changing the title or authors here does not change it.',
                        'url': reverse('journal:editor_submission', args=[article.submission_id])})
    elif article.added_by_id:
        notices.append({'tone': 'info', 'title': 'Loaded by hand', 'body':
                        f'By {article.added_by.get_full_name() or article.added_by.email} on {timezone.localtime(article.created_at):%d %b %Y}. '
                        'This article has no review history in the system.'})
    if article:
        side.append({'title': 'The galley readers download', 'items': [
            'Typeset in the JELTAN template' if article.is_typeset else 'Not typeset — the supplied file is served as it is',
            *([f'Last run: {article.typeset_note}'] if article.typeset_note else []),
            *([f'Source: {article.source_file.name.replace("journal/sources/", "")}'] if article.source_file else []),
            'Full text on the page: ' + ('yes, read from the Word manuscript' if article.has_full_text else 'no — the PDF is the only full text'),
        ], 'links': [{'label': 'Open the galley', 'url': reverse('journal:article_galley', args=[article.pk])}] if article.pdf else [],
            'post': {'label': 'Generate the galley again', 'url': reverse('journal:article_retypeset', args=[article.pk])}
            if article.source_file or article.pdf else None,
            'text': 'The galley prints the title, byline and front matter, so it is generated again whenever you save this form.'})
    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        None, eyebrow='Editorial', heading='Edit article' if article else 'Publish an article', submit='Save',
        action=reverse('journal:article_edit', args=[article.pk]) if article else request.get_full_path(),
        intro=['Corrections to the published record — metadata, PDF, authors and issue placement.'] if article
        else ['For a paper that has already been reviewed and is ready to typeset.'],
        parts=[{'form': form}, {'formset': formset, 'title': 'Authors', 'itemLabel': 'Author'}],
        notices=notices, side=side, back=reverse('journal:editor_articles'),
        alternate=None if article else {'label': 'Save and add another', 'name': 'save_and_add'},
    ), 'Edit article' if article else 'Publish an article')


# ------------------------------------------------------------- bulk import

def _apply_byline(article, names):
    """Replace an article's byline with the names given, in order.

    Rewritten rather than reconciled: on the import screen the text field *is*
    the byline, so what it says is what the article should credit.
    """
    existing = list(article.authors.all())
    for position, (first_name, last_name) in enumerate(names):
        if position < len(existing):
            author = existing[position]
            author.first_name, author.last_name, author.order = first_name, last_name, position
            author.save(update_fields=['first_name', 'last_name', 'order'])
        else:
            ArticleAuthor.objects.create(
                article=article, first_name=first_name, last_name=last_name, order=position,
            )
    for surplus in existing[len(names):]:
        surplus.delete()


@chief_required
def article_import(request):
    """Step one: take a folder of ready papers and stage one article per file.

    Each file becomes a staged article straight away rather than sitting in a
    temporary area, so a browser crash between the upload and the review screen
    costs nothing — the batch is already in the database, just not public.
    """
    form = ArticleImportForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        batch = uuid.uuid4()
        date = form.cleaned_data.get('publication_date')
        unreadable = []

        with transaction.atomic():
            for uploaded in form.cleaned_data['files']:
                metadata = ingest.extract(uploaded)
                if metadata.error:
                    unreadable.append(uploaded.name)

                article = Article.objects.create(
                    section=form.cleaned_data['section'],
                    issue=form.cleaned_data.get('issue'),
                    licence=form.cleaned_data['licence'],
                    title=metadata.title or ingest.title_from_filename(uploaded.name),
                    abstract=metadata.abstract,
                    keywords=metadata.keywords,
                    source_file=uploaded,
                    is_published=False,
                    added_by=request.user,
                    import_batch=batch,
                    published_at=_publication_datetime(date),
                )
                _apply_byline(article, metadata.authors)

        count = len(form.cleaned_data['files'])
        messages.success(
            request,
            f'{count} file{pluralize(count)} staged. Nothing is public yet — '
            'check the details below, then publish.',
        )
        if unreadable:
            messages.warning(
                request,
                'Could not read the details out of: ' + ', '.join(unreadable[:5])
                + ('…' if len(unreadable) > 5 else '')
                + '. Their titles come from the filenames — type the rest in.',
            )
        return redirect('journal:article_import_review', batch=batch)

    from . import editor_props as EP

    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        None, eyebrow='Editorial', heading='Import articles', submit='Upload and read the files',
        action=reverse('journal:article_import'), back=reverse('journal:editor_articles'),
        intro=['A folder of ready-to-publish papers, in one go.'],
        notices=[{'tone': 'warn', 'title': 'This bypasses peer review.', 'body':
                  'Every file becomes an article in the published record, with your name against it. Nothing goes public '
                  'in this step — you check each one on the next screen first.'}],
        parts=[{'form': form, 'columns': 1}],
        side=[{'title': 'What happens next', 'items': [
            'Each file is read for its title, byline, abstract and keywords.',
            'One staged article is created per file — none of them public.',
            'You get a screen listing all of them, with what was found in each, to correct where the reading went wrong.',
            'Tick the ones to publish. Anything you leave unticked stays staged until you come back to it.']},
              {'title': 'On reading the files', 'text':
               'A paper is laid out for a human eye, so what comes back is a good guess and no more — a scanned PDF with no '
               'text layer yields nothing but its filename. An article with no byline cannot be ticked to publish at all.'}],
    ), 'Import articles')


def _publication_datetime(date):
    """Midnight on the chosen day, or nothing at all.

    A staged article with no date shows none; ``Article.save`` stamps one the
    moment it is actually published.
    """
    if not date:
        return None
    return timezone.make_aware(
        datetime.combine(date, time.min), timezone.get_current_timezone(),
    )


@chief_required
def article_import_review(request, batch):
    """Step two: check what was read out of the files, then publish the batch.

    Extraction guesses. This screen is where the guesses become the published
    record or get corrected, and nothing in the batch is public until an editor
    has ticked it here.
    """
    articles = (
        Article.objects.filter(import_batch=batch)
        .select_related('section', 'issue').prefetch_related('authors')
        .order_by('created_at', 'pk')
    )
    if not articles.exists():
        messages.error(request, 'That import batch no longer exists.')
        return redirect('journal:editor_articles')

    formset = ImportedArticleFormSet(request.POST or None, queryset=articles, prefix='rows')

    if request.method == 'POST' and formset.is_valid():
        published, discarded, saved = 0, 0, 0
        deleted_rows = formset.deleted_forms
        with transaction.atomic():
            for row in formset.forms:
                if row in deleted_rows:
                    # The galley goes with the record: a discarded import must
                    # not leave its file behind on disk.
                    row.instance.pdf.delete(save=False)
                    row.instance.delete()
                    discarded += 1
                    continue

                article = row.save(commit=False)
                if row.cleaned_data.get('publish'):
                    article.is_published = True
                    published += 1
                article.save()
                _apply_byline(article, ingest.names_to_pairs(row.cleaned_data.get('authors', '')))
                # Now, not at upload: the galley prints the metadata that was
                # just corrected on this screen.
                typeset.typeset(article)
                saved += 1

        parts = []
        if published:
            parts.append(f'{published} article{pluralize(published)} published')
        if saved - published:
            parts.append(f'{saved - published} still staged')
        if discarded:
            parts.append(f'{discarded} discarded')
        messages.success(request, ', '.join(parts).capitalize() + '.' if parts else 'Nothing to do.')

        # Authors imported this way have no email address on file, so nobody was
        # written to. Saying so beats leaving an editor to assume otherwise.
        if published:
            messages.info(
                request,
                'No emails were sent: imported articles carry no author addresses. '
                'Add them on an article if you want to write to its authors.',
            )

        if Article.objects.filter(import_batch=batch).exists():
            return redirect('journal:article_import_review', batch=batch)
        return redirect('journal:editor_articles')

    from . import editor_props as EP

    staged = articles.filter(is_published=False).count()
    live = articles.filter(is_published=True).count()
    headers = [{
        'title': f'{n}. {(a.source_filename or a.galley_filename or "")[:70]}',
        'meta': ('Word manuscript — typeset in full' if a.source_extension == '.docx' else 'PDF — cover page only')
        + (' · Public' if a.is_published else ' · Staged'),
        'url': reverse('journal:article_edit', args=[a.pk]),
    } for n, a in enumerate(articles, start=1)]
    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        None, eyebrow='Editorial · import', heading='Check before publishing', submit='Save this batch',
        action=reverse('journal:article_import_review', args=[batch]), back=reverse('journal:editor_articles'),
        intro=[f'{len(headers)} article{"s" if len(headers) != 1 else ""} in this batch — {staged} staged, {live} already public. '
               'What is shown was read out of the files, so read it back before you tick anything.',
               'Saving generates each article’s galley in the JELTAN template — so make the titles and bylines right '
               'first, because that is what gets printed on them.'],
        parts=[{'formset': formset, 'itemLabel': 'Article', 'rowHeaders': headers, 'fixedRows': True}],
    ), 'Check before publishing')

@chief_required
def article_retypeset(request, pk):
    """Generate the JELTAN galley again from the source manuscript.

    Needed whenever something outside an article's own form changes what its
    galley should say — the journal's name, its ISSN, the template itself — none
    of which touch the article record, and all of which are printed on the page.
    """
    article = get_object_or_404(Article, pk=pk)
    if request.method != 'POST':
        return redirect('journal:article_edit', pk=pk)

    if not (article.source_file or article.pdf):
        messages.error(request, 'There is no file to typeset for this article.')
        return redirect('journal:article_edit', pk=pk)

    if typeset.typeset(article):
        messages.success(request, article.typeset_note or 'The galley has been generated again.')
    else:
        messages.error(request, article.typeset_note or 'The galley could not be generated.')
    return redirect('journal:article_edit', pk=pk)


@chief_required
def article_retypeset_batch(request, batch):
    """Re-typeset a whole import batch, for when a template change lands."""
    articles = list(Article.objects.filter(import_batch=batch))
    if request.method != 'POST' or not articles:
        return redirect('journal:article_import_review', batch=batch)

    done = sum(1 for article in articles if typeset.typeset(article))
    messages.success(
        request,
        f'{done} of {len(articles)} galley{pluralize(len(articles))} generated again.',
    )
    return redirect('journal:article_import_review', batch=batch)


# ------------------------------------------- one document, whole article

@chief_required
def article_from_document(request):
    """Generate an article from a single manuscript.

    The other two doors into the record ask for different things: the manual
    form asks an editor to type metadata that is already in the file, and the
    bulk importer is built for a run of twenty and never shows what it read.
    This is the one-file case — hand over the document, and read back the
    article that came out of it before anything is published.
    """
    form = DocumentUploadForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        uploaded = form.cleaned_data['document']
        metadata = ingest.extract(uploaded)

        with transaction.atomic():
            article = Article.objects.create(
                section=form.cleaned_data['section'],
                issue=form.cleaned_data.get('issue'),
                licence=form.cleaned_data['licence'],
                title=metadata.title or ingest.title_from_filename(uploaded.name),
                abstract=metadata.abstract,
                keywords=metadata.keywords,
                source_file=uploaded,
                is_published=False,
                added_by=request.user,
            )
            _apply_byline(article, metadata.authors)

        # Typeset now, unlike a bulk import: the whole point of this page is to
        # show what came out, and what came out is the typeset article.
        typeset.typeset(article)

        if metadata.error:
            messages.warning(request, metadata.error)
        messages.success(
            request,
            'The article has been generated. Nothing is public yet — check it below.',
        )
        return redirect('journal:article_generated', pk=article.pk)

    from . import editor_props as EP

    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        None, eyebrow='Editorial', heading='Generate from a document', submit='Generate the article',
        action=reverse('journal:article_from_document'), back=reverse('journal:editor_articles'),
        intro=['Give it the manuscript. The title, authors, abstract, keywords and every section are read out of the file '
               'and set in the JELTAN template.'],
        notices=[{'tone': 'warn', 'title': 'This bypasses peer review.', 'body':
                  'The article goes into the published record with your name against it. Nothing becomes public in this '
                  'step — you read the generated article back first.'}],
        parts=[{'form': form, 'columns': 1}],
        side=[{'title': 'What is read out of a Word file', 'items': [
            'Title — from the title style or the first line', 'Authors — from the byline under the title',
            'Abstract — from the Abstract heading to Keywords or the introduction', 'Keywords — from the keywords line',
            'Sections — headings, paragraphs, lists, tables, quotes and figures', 'References — a hanging-indent list']},
              {'title': 'Where it needs your eye', 'text':
               'Headings written in Word’s heading styles, in bold, or numbered are all found; one that is none of those '
               'is read as an ordinary paragraph. The next screen lists every section that was detected.'}],
    ), 'Generate from a document')


@chief_required
def article_generated(request, pk):
    """Read back the article that came out of the document, then publish it."""
    article = get_object_or_404(
        Article.objects.select_related('section', 'issue').prefetch_related('authors'), pk=pk,
    )
    # Which button was pressed. Publishing is an action here, not a field, so
    # that the choice sits next to the thing that carries it out.
    publishing = 'publish' in request.POST
    form = GeneratedArticleForm(
        request.POST or None, instance=article, publishing=publishing,
    )

    # Before validation, not after: a document whose title could not be read is
    # exactly the one an editor wants to throw away, and refusing to discard it
    # until they have typed a title in would be a trap.
    if request.method == 'POST' and 'discard' in request.POST:
        article.source_file.delete(save=False)
        article.pdf.delete(save=False)
        typeset.clear_figures(article)
        article.delete()
        messages.success(request, 'Discarded, along with its files.')
        return redirect('journal:editor_articles')

    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            saved = form.save(commit=False)
            if publishing:
                saved.is_published = True
            saved.save()
            _apply_byline(saved, ingest.names_to_pairs(form.cleaned_data.get('authors', '')))

        # The galley prints the title and byline that were just corrected.
        typeset.typeset(saved)

        if saved.is_published:
            messages.success(request, 'Published.')
            return redirect('journal:article_detail', slug=saved.slug)
        messages.success(request, 'Saved. It stays out of public view until you publish it.')
        return redirect('journal:article_generated', pk=pk)

    from . import editor_props as EP

    outline = typeset.outline_of(article.body_html)
    if article.has_full_text:
        preview = {'title': 'The article as it will read', 'intro': 'Typeset from the manuscript. This is the full text '
                   'readers see on the article page, and what the PDF galley prints.', 'html': article.body_html}
    elif article.source_extension == '.pdf':
        preview = {'title': 'No full text was read', 'intro': 'This is a PDF, so its own pages are kept as they are and a '
                   'JELTAN cover page goes in front of them. Only a Word manuscript can be typeset into the template in full.', 'html': ''}
    else:
        preview = {'title': 'No full text was read', 'intro': 'The document’s text could not be read. The galley falls back to '
                   'the file as supplied, and the details above need typing in.', 'html': ''}
    return _editor_page(request, 'Journal/Editor/FormPage', EP.form_page(
        None, eyebrow='Editorial · generated', heading='Check before publishing', submit='Save as draft',
        action=reverse('journal:article_generated', args=[article.pk]), back=reverse('journal:editor_articles'),
        intro=[f'Read out of {article.source_filename}. ' + ('It is public.' if article.is_published else 'Staged — not public.'),
               'Correct anything the file got wrong. Saving sets the galley again, so what you write here is what gets printed on it.'],
        notices=[{'tone': 'info', 'title': 'Last typesetting', 'body': article.typeset_note}] if article.typeset_note else [],
        parts=[{'form': form, 'columns': 1}],
        preview=preview,
        # Publishing is a button here, not a tickbox, so the choice sits next to the action.
        alternate={'label': 'Save and keep it public' if article.is_published else 'Publish this article', 'name': 'publish'},
        side=[{'title': 'Byline', 'items': [a.full_name + (f' — {a.affiliation}' if a.affiliation else '') for a in article.authors.all()],
               'text': 'Affiliations and ORCIDs are added on the full edit page.' if article.authors.exists()
               else 'No byline was found in the document. Add it in the Authors field — an article cannot be published without one.'},
              {'title': 'If it is not right', 'text': 'Saving keeps it staged, so you can come back to this page from Articles and finish later.',
               'post': {'label': 'Discard it and its file', 'url': reverse('journal:article_generated', args=[article.pk]),
                        'data': {'discard': '1'}, 'confirm': 'Delete this article and its uploaded file?', 'danger': True}},
              {'title': 'Sections found', 'items': [h['text'] for h in outline],
               'text': f'{len(outline)} heading{"s" if len(outline) != 1 else ""} detected. If a section is missing here, it was '
                       'written without a heading style, bold or a number.' if outline else 'No headings were detected.'},
              {'title': 'Links', 'links': ([{'label': 'The galley (PDF)', 'url': reverse('journal:article_galley', args=[article.pk])}]
                                           if article.pdf else [])
               + [{'label': 'Full edit', 'url': reverse('journal:article_edit', args=[article.pk])},
                  {'label': 'Another document', 'url': reverse('journal:article_from_document')}]}],
    ) | {'outline': outline}, 'Check before publishing')

@chief_required
def article_galley(request, pk):
    """Serve an article's galley to an editor, published or not.

    The public view refuses anything unpublished, which is right for readers and
    useless for the person deciding whether to publish it: checking the galley
    is the last thing you do before saying yes. This is the same file, without
    that gate, behind the editor check.
    """
    article = get_object_or_404(Article, pk=pk)
    if not article.pdf:
        messages.error(request, 'This article has no galley yet.')
        return redirect('journal:article_edit', pk=pk)

    return FileResponse(
        article.pdf.open('rb'),
        content_type='application/pdf' if article.galley_is_pdf else None,
        filename=f'{article.slug}{article.galley_extension or ".pdf"}',
    )
