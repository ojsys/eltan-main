"""The editorial office as props for the React pages (React: Journal/Editor/*).

Editors see author identities and confidential reviewer comments; these props
are only ever built inside views guarded by editor_required / chief_required.
"""
from django.urls import reverse

from frontend.forms import form_schema, formset_schema

from .models import JournalRole, JournalSettings, Submission


def _person(user):
    return (user.get_full_name() or user.email) if user else ''


def manuscript(row):
    return {
        'id': row.pk,
        'manuscriptId': row.manuscript_id,
        'title': row.title,
        'status': row.get_status_display(),
        'statusKey': row.status,
        'section': row.section.name if row.section_id else '',
        'round': row.current_round,
        'submittedAt': row.submitted_at,
        'url': reverse('journal:editor_submission', args=[row.pk]),
    }


def workspace(request, row, decision_form):
    """Everything on one manuscript's page."""
    from .editor_views import PUBLISHABLE_STATUSES, _files_by_round, _may_screen
    from .forms import DecisionForm  # noqa: F401  (the form passed in is one of these)

    journal = JournalSettings.load()
    is_chief = JournalRole.is_chief(request.user)
    latest_proof = row.latest_proof
    article = getattr(row, 'article', None)
    can_publish = row.status in PUBLISHABLE_STATUSES and is_chief
    show_production = row.status in (Submission.PRODUCTION_STATUSES + [Submission.ACCEPTED])
    return {
        'manuscript': {
            **manuscript(row),
            'abstract': row.abstract,
            'keywords': row.keywords,
            'open': row.is_open,
            'handlingEditorId': row.handling_editor_id,
            'handlingEditor': _person(row.handling_editor),
            'declarations': [
                ['Original work', 'Yes' if row.is_original_work else 'No'],
                ['Not elsewhere', 'Yes' if row.not_under_review_elsewhere else 'No'],
                ['Competing interests', row.conflict_of_interest or '—'],
                ['Funding', row.funding_statement or '—'],
                ['Ethics', row.ethics_statement or '—'],
            ],
            'coverLetter': row.cover_letter,
            'apc': {
                'status': row.get_apc_status_display(),
                'amount': f'{journal.apc_currency} {row.apc_amount:,.2f}' if row.apc_amount else '',
                'due': row.apc_is_due,
            } if row.apc_status != 'not_applicable' else None,
            'enoughReviews': row.has_enough_reviews,
            'reviewsRequired': journal.reviews_required,
        },
        'isChief': is_chief,
        'mayScreen': _may_screen(row),
        'isScreened': row.is_screened,
        'undelivered': [{
            'kind': f.get_kind_display(), 'at': f.created_at, 'attempts': f.attempts, 'error': (f.error or '')[:160],
            'resendUrl': reverse('journal:resend_email', args=[f.pk]),
        } for f in row.undelivered_emails.filter(delivered_at__isnull=True)],
        'screenings': [{
            'passed': r.passed, 'round': r.round, 'at': r.screened_at, 'by': _person(r.screened_by),
            'failed': r.failed_checks, 'notes': r.notes_to_author, 'internal': r.internal_notes,
        } for r in row.screening_reports.select_related('screened_by')],
        'reviews': [{
            'id': a.pk, 'name': a.reviewer_name, 'email': a.reviewer_email, 'affiliation': a.reviewer_affiliation,
            'round': a.round, 'invitedAt': a.invited_at, 'due': a.due_date, 'status': a.status,
            'statusLabel': a.get_status_display(), 'overdue': a.is_overdue, 'open': a.is_open,
            'recommendation': a.get_recommendation_display() if a.recommendation else '',
            'ratings': [['Originality', a.rating_originality], ['Methodology', a.rating_methodology],
                        ['Clarity', a.rating_clarity], ['Relevance', a.rating_relevance]],
            'toAuthor': a.comments_to_author, 'confidential': a.confidential_comments, 'declineReason': a.decline_reason,
            'urls': {'resend': reverse('journal:resend_invitation', args=[a.pk]),
                     'remind': reverse('journal:remind_reviewer', args=[a.pk]),
                     'cancel': reverse('journal:cancel_review', args=[a.pk])},
        } for a in row.review_assignments.all()],
        'decisionForm': form_schema(decision_form),
        'decisions': [{'decision': d.get_decision_display(), 'round': d.round, 'at': d.decided_at,
                       'editor': _person(d.editor), 'letter': d.letter_to_author}
                      for d in row.decisions.select_related('editor')],
        'authors': [{'name': a.full_name, 'email': a.email, 'affiliation': a.affiliation, 'corresponding': a.is_corresponding}
                    for a in row.authors.all()],
        'editors': [{'id': r.pk, 'userId': r.user_id, 'label': f'{_person(r.user)} ({r.get_role_display()})'}
                    for r in JournalRole.objects.filter(is_active=True).select_related('user')],
        'files': [{'round': rnd, 'files': [{'label': f.get_kind_display(), 'url': reverse('journal:submission_file', args=[f.pk])}
                                           for f in files]} for rnd, files in _files_by_round(row)],
        'production': {
            'show': show_production or can_publish,
            'inProduction': row.status in Submission.PRODUCTION_STATUSES,
            'accepted': row.status == Submission.ACCEPTED,
            'canPublish': can_publish,
            'proofApproved': row.status == Submission.PROOF_APPROVED,
            'published': bool(article),
            'latestProof': {
                'version': latest_proof.version, 'status': latest_proof.get_status_display(),
                'overdue': latest_proof.is_overdue, 'due': latest_proof.due_date if latest_proof.is_open else None,
                'corrections': latest_proof.corrections, 'url': reverse('journal:proof_file', args=[latest_proof.pk]),
            } if latest_proof else None,
        },
        'history': [{'event': e.event, 'at': e.created_at, 'actor': _person(e.actor), 'note': e.note, 'public': e.is_public}
                    for e in row.events.select_related('actor')],
        'urls': {
            'screen': reverse('journal:screen', args=[row.pk]),
            'invite': reverse('journal:invite_reviewer', args=[row.pk]),
            'decide': reverse('journal:record_decision', args=[row.pk]),
            # Chiefs' tasks: the doors are not drawn for anyone who would only meet a refusal.
            'assign': reverse('journal:assign_editor', args=[row.pk]) if is_chief else None,
            'waive': reverse('journal:waive_apc', args=[row.pk]) if is_chief else None,
            'publish': reverse('journal:publish', args=[row.pk]) if can_publish else None,
            'copyedit': reverse('journal:upload_copyedit', args=[row.pk]),
            'proof': reverse('journal:send_proof', args=[row.pk]),
            'queue': reverse('journal:editor_dashboard'),
        },
    }


def form_page(row, *, heading, intro, action, submit, parts, side=None, back=None,
              notices=None, alternate=None, preview=None, eyebrow=''):
    """A form about one manuscript, issue or article (React: Journal/Editor/FormPage).

    notices: [{tone, title, body}] shown above the form; alternate: a second
    submit button {label, name}; preview: {'html', 'title', 'intro'} trusted
    typeset HTML shown below the form; a part may carry 'rowHeaders' (one
    [{title, meta, url}] per formset row).
    """
    return {
        'eyebrow': eyebrow,
        'notices': notices or [],
        'alternate': alternate,
        'preview': preview,
        'manuscript': manuscript(row) if row else None,
        'heading': heading, 'intro': intro, 'action': action, 'submit': submit,
        'parts': [{**part, 'form': form_schema(part['form'])} if 'form' in part
                  else {**part, 'formset': formset_schema(part['formset'])} for part in parts],
        'side': side or [],
        'back': back or (reverse('journal:editor_submission', args=[row.pk]) if row else reverse('journal:editor_dashboard')),
    }
