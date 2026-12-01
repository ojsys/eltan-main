"""Admin for JELTAN.

The editorial work — decisions, invitations, publishing — is done in the editor
UI, where the workflow rules are enforced. What lives here is the configuration
and the corrections: journal front matter, sections, the board, editor roles, and
a read-mostly view of manuscripts for when someone needs to look at the record.
"""

from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    Article,
    ArticleAuthor,
    EditorialBoardMember,
    EditorialDecision,
    Issue,
    JournalRole,
    JournalSettings,
    Proof,
    ReviewAssignment,
    ScreeningReport,
    Section,
    Submission,
    SubmissionAuthor,
    SubmissionEvent,
    SubmissionFile,
    UndeliveredEmail,
)


@admin.register(JournalSettings)
class JournalSettingsAdmin(admin.ModelAdmin):
    """One row of journal-wide configuration and front matter."""

    fieldsets = (
        ('Identity', {
            'fields': ('name', 'short_name', 'tagline', 'publisher', 'issn_online', 'issn_print', 'cover_image'),
        }),
        ('Front matter', {
            'fields': (
                'aims_and_scope', 'author_guidelines', 'peer_review_policy',
                'publication_ethics', 'open_access_policy', 'copyright_notice',
            ),
            'description': 'These are the pages readers and authors see on the public JELTAN site.',
        }),
        ('Article processing charge', {
            'fields': ('apc_amount', 'apc_currency'),
            'description': 'Charged to the corresponding author on acceptance. Set the amount to 0 to waive it for everyone.',
        }),
        ('Peer review', {
            'fields': ('review_days', 'reviews_required'),
        }),
        ('Submissions', {
            'fields': ('is_accepting_submissions', 'closed_message', 'contact_email'),
        }),
        ('Article titles', {
            'fields': ('title_acronyms',),
            'description': (
                'Every article title is printed in the journal\u2019s house style '
                '(Title Case) whatever the author typed, so the contents page reads '
                'as one journal. Acronyms are kept capitalised; add any this journal '
                'uses that are not already known. After changing this, run '
                '<code>manage.py restyle_titles</code> to apply it to existing articles.'
            ),
        }),
    )

    readonly_fields = ('portal_link',)

    def get_fieldsets(self, request, obj=None):
        return (
            ('Editorial portal', {
                'fields': ('portal_link',),
                'description': (
                    'Decisions, the editorial queue and the record of what this '
                    'journal has published are worked in the portal, not here — '
                    'that is where the workflow rules and the author emails live.'
                ),
            }),
        ) + self.fieldsets

    def portal_link(self, obj=None):
        return format_html(
            '<a class="button" href="{}" target="_blank">Open the editorial portal</a>',
            reverse('journal:editor_portal'),
        )
    portal_link.short_description = 'Portal'

    def has_add_permission(self, request):
        # A second settings row would silently take effect or be ignored
        # depending on ordering; neither is a good surprise.
        return not JournalSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(JournalRole)
class JournalRoleAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'is_active', 'created_at')
    list_filter = ('role', 'is_active')
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    autocomplete_fields = ('user',)


@admin.register(EditorialBoardMember)
class EditorialBoardMemberAdmin(admin.ModelAdmin):
    list_display = ('name', 'position', 'affiliation', 'country', 'is_active', 'order')
    list_editable = ('is_active', 'order')
    list_filter = ('is_active', 'country')
    search_fields = ('name', 'position', 'affiliation')


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'peer_reviewed', 'is_active', 'order')
    list_editable = ('peer_reviewed', 'is_active', 'order')
    prepopulated_fields = {'slug': ('name',)}


class SubmissionAuthorInline(admin.TabularInline):
    model = SubmissionAuthor
    extra = 0


class SubmissionFileInline(admin.TabularInline):
    model = SubmissionFile
    extra = 0
    readonly_fields = ('uploaded_at', 'uploaded_by', 'original_name')


class ReviewAssignmentInline(admin.TabularInline):
    model = ReviewAssignment
    extra = 0
    fields = ('reviewer_name', 'reviewer_email', 'round', 'status', 'recommendation', 'due_date')
    readonly_fields = fields
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


class EditorialDecisionInline(admin.TabularInline):
    model = EditorialDecision
    extra = 0
    readonly_fields = ('decision', 'editor', 'round', 'decided_at', 'letter_to_author')

    def has_add_permission(self, request, obj=None):
        return False


class ScreeningReportInline(admin.TabularInline):
    model = ScreeningReport
    extra = 0
    readonly_fields = ('passed', 'screened_by', 'screened_at', 'notes_to_author', 'internal_notes')
    fields = readonly_fields

    def has_add_permission(self, request, obj=None):
        return False


class ProofInline(admin.TabularInline):
    model = Proof
    extra = 0
    readonly_fields = ('version', 'status', 'sent_by', 'sent_at', 'responded_at', 'corrections')
    fields = readonly_fields + ('file', 'due_date')

    def has_add_permission(self, request, obj=None):
        return False


class SubmissionEventInline(admin.TabularInline):
    model = SubmissionEvent
    extra = 0
    readonly_fields = ('event', 'note', 'round', 'actor', 'is_public', 'created_at')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = (
        'manuscript_id', 'short_title', 'section', 'status_badge', 'current_round',
        'handling_editor', 'apc_status', 'submitted_at', 'editor_link',
    )
    list_filter = ('status', 'section', 'apc_status', 'submitted_at')
    search_fields = (
        'manuscript_id', 'title', 'abstract', 'keywords',
        'submitter__email', 'authors__last_name', 'authors__email',
    )
    readonly_fields = ('manuscript_id', 'submitted_at', 'updated_at', 'decided_at', 'editor_link')
    inlines = [
        SubmissionAuthorInline, SubmissionFileInline, ScreeningReportInline,
        ReviewAssignmentInline, EditorialDecisionInline, ProofInline, SubmissionEventInline,
    ]
    date_hierarchy = 'submitted_at'

    def short_title(self, obj):
        return obj.title[:70] + ('…' if len(obj.title) > 70 else '')
    short_title.short_description = 'Title'

    def status_badge(self, obj):
        colours = {
            Submission.SUBMITTED: '#f59e0b',
            Submission.UNDER_REVIEW: '#2563eb',
            Submission.MINOR_REVISION: '#a855f7',
            Submission.MAJOR_REVISION: '#a855f7',
            Submission.RESUBMITTED: '#0891b2',
            Submission.ACCEPTED: '#16a34a',
            Submission.IN_PRODUCTION: '#16a34a',
            Submission.PUBLISHED: '#15803d',
        }
        colour = colours.get(obj.status, '#6b7280')
        return format_html(
            '<span style="color:{}; font-weight:600; font-size:12px;">{}</span>',
            colour, obj.get_status_display(),
        )
    status_badge.short_description = 'Status'

    def editor_link(self, obj):
        """Straight through to the editorial workflow, where the rules apply."""
        if not obj.pk:
            return '—'
        return format_html(
            '<a href="/jeltan/editor/submissions/{}/" target="_blank">Open in editor workflow</a>',
            obj.pk,
        )
    editor_link.short_description = 'Workflow'


@admin.register(EditorialDecision)
class EditorialDecisionAdmin(admin.ModelAdmin):
    """The decision record, for searching and for corrections.

    Read-only on purpose: recording a decision here would move nothing and send
    no letter, so the author would never learn of it. Decisions are made in the
    portal.
    """

    list_display = ('submission', 'decision', 'round', 'editor', 'decided_at', 'portal_link')
    list_filter = ('decision', 'decided_at', 'submission__section')
    search_fields = ('submission__manuscript_id', 'submission__title', 'letter_to_author')
    readonly_fields = ('submission', 'decision', 'round', 'editor', 'letter_to_author',
                       'share_reviews_with_author', 'decided_at')
    date_hierarchy = 'decided_at'

    def has_add_permission(self, request):
        return False

    def portal_link(self, obj):
        return format_html(
            '<a href="{}" target="_blank">Open the manuscript</a>',
            reverse('journal:editor_submission', args=[obj.submission_id]),
        )
    portal_link.short_description = 'Workflow'


@admin.register(ReviewAssignment)
class ReviewAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        'reviewer_name', 'submission', 'round', 'status', 'recommendation',
        'due_date', 'overdue_flag', 'invited_at',
    )
    list_filter = ('status', 'recommendation', 'due_date')
    search_fields = ('reviewer_name', 'reviewer_email', 'submission__manuscript_id')
    readonly_fields = ('token', 'invited_at', 'responded_at', 'completed_at')

    def overdue_flag(self, obj):
        if obj.is_overdue:
            return format_html('<span style="color:#dc2626; font-weight:600;">Overdue</span>')
        return '—'
    overdue_flag.short_description = 'Overdue'


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ('label', 'title', 'is_published', 'published_at', 'article_count',
                    'booklet_built_at', 'booklet_is_public')
    list_filter = ('is_published', 'booklet_is_public', 'year')
    search_fields = ('title', 'description')
    readonly_fields = ('booklet', 'booklet_built_at', 'booklet_note', 'booklet_download_count')
    actions = ['build_booklets', 'show_booklets', 'hide_booklets', 'delete_booklets']

    def article_count(self, obj):
        return obj.articles.count()
    article_count.short_description = 'Articles'

    def build_booklets(self, request, queryset):
        from . import booklet
        for issue in queryset:
            try:
                note = booklet.build(issue)
            except booklet.BookletError as exc:
                self.message_user(request, f'{issue.label}: {exc}', messages.ERROR)
            else:
                self.message_user(request, f'{issue.label}: {note}', messages.SUCCESS)
    build_booklets.short_description = 'Build the issue booklet (re-paginates the issue)'

    def show_booklets(self, request, queryset):
        shown = queryset.exclude(booklet='').update(booklet_is_public=True)
        self.message_user(request, f'{shown} booklet{"s" if shown != 1 else ""} shown to readers.')
    show_booklets.short_description = 'Show the booklet to readers'

    def hide_booklets(self, request, queryset):
        hidden = queryset.update(booklet_is_public=False)
        self.message_user(request, f'{hidden} booklet{"s" if hidden != 1 else ""} hidden from readers.')
    hide_booklets.short_description = 'Hide the booklet from readers'

    def delete_booklets(self, request, queryset):
        deleted = 0
        for issue in queryset.exclude(booklet=''):
            issue.delete_booklet()
            deleted += 1
        self.message_user(request, f'{deleted} booklet{"s" if deleted != 1 else ""} deleted.')
    delete_booklets.short_description = 'Delete the issue booklet'


class ArticleAuthorInline(admin.TabularInline):
    model = ArticleAuthor
    extra = 1


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Published articles.

    Adding one by hand is supported on purpose: it is how the back catalogue —
    issues published before this system existed — gets into the archive.
    """

    list_display = ('title', 'issue', 'issue_order', 'author_list', 'typeset_state',
                    'is_published', 'published_at', 'view_count', 'download_count')
    list_filter = ('is_published', 'issue', 'section', 'typeset_mode')
    search_fields = ('title', 'abstract', 'keywords', 'doi', 'authors__last_name')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('view_count', 'download_count', 'created_at', 'updated_at',
                       'typeset_at', 'typeset_note')
    inlines = [ArticleAuthorInline]
    autocomplete_fields = ('submission',)
    actions = ['retypeset_selected', 'set_jeltan_type', 'keep_original_pages']

    def typeset_state(self, obj):
        """Whether this article is set in the journal's own type.

        The column exists so a uniform-looking archive can be confirmed at a
        glance instead of by opening PDFs: anything not marked JELTAN is an
        article a reader will see in somebody else's fonts.
        """
        if not obj.typeset_at:
            return format_html('<span style="color:#9ca3af;">not typeset</span>')
        if obj.body_html:
            return format_html(
                '<span style="background:#f0fdf4; color:#16a34a; border:1px solid #16a34a; '
                'padding:2px 9px; border-radius:12px; font-size:11px; font-weight:600;" '
                'title="{}">JELTAN type</span>', obj.typeset_note or '',
            )
        return format_html(
            '<span style="background:#fffbeb; color:#b45309; border:1px solid #b45309; '
            'padding:2px 9px; border-radius:12px; font-size:11px; font-weight:600;" '
            'title="{}">author pages</span>', obj.typeset_note or '',
        )
    typeset_state.short_description = 'Typesetting'

    def _run_typeset(self, request, queryset, label):
        from .typeset import typeset as run_typeset
        done = failed = 0
        for article in queryset:
            if run_typeset(article):
                done += 1
            else:
                failed += 1
        self.message_user(
            request,
            f'{label}: {done} article(s) re-typeset'
            + (f', {failed} could not be (see each article\u2019s note).' if failed else '.'),
            messages.SUCCESS if done else messages.WARNING,
        )

    def retypeset_selected(self, request, queryset):
        self._run_typeset(request, queryset, 'Re-typeset')
    retypeset_selected.short_description = 'Re-typeset selected articles'

    def set_jeltan_type(self, request, queryset):
        queryset.update(typeset_mode=Article.TYPESET_JELTAN)
        self._run_typeset(request, queryset, 'Set in JELTAN type')
    set_jeltan_type.short_description = "Always set in JELTAN type, then re-typeset"

    def keep_original_pages(self, request, queryset):
        queryset.update(typeset_mode=Article.TYPESET_ORIGINAL)
        self._run_typeset(request, queryset, "Keep the author's pages")
    keep_original_pages.short_description = "Keep the author's own pages, then re-typeset"


@admin.register(UndeliveredEmail)
class UndeliveredEmailAdmin(admin.ModelAdmin):
    """Author emails that failed (JL-T9). Resend them from the manuscript page."""

    list_display = ('submission', 'kind', 'attempts', 'created_at', 'delivered_at')
    list_filter = ('kind', ('delivered_at', admin.EmptyFieldListFilter))
    search_fields = ('submission__manuscript_id', 'submission__title')
    readonly_fields = ('submission', 'kind', 'object_id', 'error', 'attempts', 'created_at', 'delivered_at')
