from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html, format_html_join

from . import services
from .models import (
    Comment,
    Connection,
    DeletionRequest,
    Experience,
    NetworkSettings,
    Notification,
    Profile,
    Qualification,
    Report,
    Update,
)


@admin.register(NetworkSettings)
class NetworkSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not NetworkSettings.objects.exists()


class QualificationInline(admin.TabularInline):
    model = Qualification
    extra = 0


class ExperienceInline(admin.TabularInline):
    model = Experience
    extra = 0


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'username', 'institution', 'state', 'is_published', 'is_suspended', 'updated_at')
    list_filter = ('is_published', 'is_suspended', 'state')
    search_fields = ('username', 'user__first_name', 'user__last_name', 'user__email', 'institution')
    raw_id_fields = ('user',)
    readonly_fields = ('published_at', 'suspended_at', 'created_at', 'updated_at', 'view_link')
    inlines = [QualificationInline, ExperienceInline]
    actions = ['suspend', 'unsuspend', 'unpublish']

    @admin.display(description='Profile page')
    def view_link(self, obj):
        return format_html('<a href="{}" target="_blank">Open</a>', obj.get_absolute_url()) if obj.pk else '—'

    @admin.action(description='Suspend (hide profile and updates, block posting and connecting)')
    def suspend(self, request, queryset):
        for profile in queryset:
            profile.suspend('Suspended by an admin')
        self.message_user(request, f'{queryset.count()} profile(s) suspended.', messages.SUCCESS)

    @admin.action(description='Lift suspension')
    def unsuspend(self, request, queryset):
        count = queryset.update(is_suspended=False, suspended_reason='', suspended_at=None)
        self.message_user(request, f'{count} suspension(s) lifted.', messages.SUCCESS)

    @admin.action(description='Unpublish')
    def unpublish(self, request, queryset):
        count = queryset.update(is_published=False)
        self.message_user(request, f'{count} profile(s) unpublished.', messages.SUCCESS)


@admin.register(Update)
class UpdateAdmin(admin.ModelAdmin):
    list_display = ('author', 'short_text', 'created_at', 'is_approved', 'is_hidden', 'open_reports')
    list_filter = ('is_approved', 'is_hidden')
    search_fields = ('text', 'author__email', 'author__first_name', 'author__last_name')
    raw_id_fields = ('author',)
    actions = ['approve', 'hide', 'unhide']

    @admin.display(description='Update')
    def short_text(self, obj):
        return obj.text[:80]

    @admin.display(description='Open reports')
    def open_reports(self, obj):
        return obj.reports.filter(status=Report.OPEN).count()

    @admin.action(description='Approve')
    def approve(self, request, queryset):
        self.message_user(request, f'{queryset.update(is_approved=True)} approved.', messages.SUCCESS)

    @admin.action(description='Hide')
    def hide(self, request, queryset):
        count = queryset.update(is_hidden=True, hidden_reason='Hidden by an admin')
        self.message_user(request, f'{count} hidden.', messages.SUCCESS)

    @admin.action(description='Unhide')
    def unhide(self, request, queryset):
        self.message_user(request, f'{queryset.update(is_hidden=False, hidden_reason="")} restored.', messages.SUCCESS)


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('author', 'short_text', 'update', 'created_at', 'is_hidden', 'open_reports')
    list_filter = ('is_hidden',)
    search_fields = ('text', 'author__email', 'author__first_name', 'author__last_name')
    raw_id_fields = ('author', 'update', 'parent', 'reply_to')
    actions = ['hide', 'unhide']

    @admin.display(description='Comment')
    def short_text(self, obj):
        return obj.text[:80]

    @admin.display(description='Open reports')
    def open_reports(self, obj):
        return obj.reports.filter(status=Report.OPEN).count()

    @admin.action(description='Hide')
    def hide(self, request, queryset):
        count = queryset.update(is_hidden=True, hidden_reason='Hidden by an admin')
        self.message_user(request, f'{count} hidden.', messages.SUCCESS)

    @admin.action(description='Unhide')
    def unhide(self, request, queryset):
        self.message_user(request, f'{queryset.update(is_hidden=False, hidden_reason="")} restored.', messages.SUCCESS)


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    """The moderation queue: open reports first."""

    list_display = ('created_at', 'reason', 'target_link', 'reporter', 'status', 'handled_by')
    list_filter = ('status', 'reason')
    readonly_fields = ('reporter', 'profile', 'update', 'comment', 'message', 'reason', 'details', 'created_at',
                       'handled_by', 'handled_at', 'target_link', 'update_text')
    fields = ('target_link', 'update_text', 'reason', 'details', 'reporter', 'created_at',
              'status', 'action_note', 'handled_by', 'handled_at')
    actions = ['hide_update', 'hide_comment', 'suspend_profile', 'dismiss']

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('profile__user', 'update__author', 'comment__author', 'message__sender', 'reporter')

    def get_ordering(self, request):
        return ['-status', '-created_at']   # descending, 'open' comes before 'dismissed' and 'actioned'

    def has_add_permission(self, request):
        return False

    @admin.display(description='Reported')
    def target_link(self, obj):
        if obj.message_id:
            return format_html('Private message from {}', obj.message.sender)
        if obj.profile_id:
            return format_html('Profile: <a href="{}" target="_blank">{}</a>',
                               obj.profile.get_absolute_url(), obj.profile.full_name)
        if obj.comment_id:
            return format_html('Comment by {} (<a href="{}">open</a>)', obj.comment.author,
                               f'../../comment/{obj.comment_id}/change/')
        return format_html('Post by {} (<a href="{}">open</a>)', obj.update.author,
                           f'../../update/{obj.update_id}/change/')

    @admin.display(description='Reported text')
    def update_text(self, obj):
        if obj.message_id:
            # Private messages are shown to moderators only when reported, with the
            # few before it for context. Nothing else of a conversation is visible here.
            message = obj.message
            earlier = list(message.conversation.messages.filter(created_at__lte=message.created_at)
                           .exclude(pk=message.pk).select_related('sender').order_by('-created_at')[:4])[::-1]
            def text(m):
                shown = m.body or (f'[file: {m.attachment_name}]' if m.attachment_name else '[deleted]')
                return shown + (' (unsent by the sender)' if m.deleted_at else '')

            rows = [(m.sender.get_full_name() or m.sender.email, text(m), False) for m in earlier]
            rows.append((message.sender.get_full_name() or message.sender.email, text(message), True))
            return format_html_join('', '<p style="margin:0 0 6px;{}"><strong>{}:</strong> {}</p>',
                                    (('background:#fff3cd;padding:4px;' if hit else '', who, text)
                                     for who, text, hit in rows))
        if obj.comment_id:
            return obj.comment.text
        return obj.update.text if obj.update_id else '—'

    def save_model(self, request, obj, form, change):
        if 'status' in form.changed_data and obj.status != Report.OPEN:
            obj.handled_by = request.user
            obj.handled_at = timezone.now()
        super().save_model(request, obj, form, change)

    @admin.action(description='Hide the reported update and close the report')
    def hide_update(self, request, queryset):
        done = 0
        for report in queryset.filter(update__isnull=False):
            Update.objects.filter(pk=report.update_id).update(
                is_hidden=True, hidden_reason=f'Report: {report.get_reason_display()}',
            )
            services.resolve_report(report, by=request.user, status=Report.ACTIONED, note='Update hidden')
            done += 1
        self.message_user(request, f'{done} update(s) hidden.', messages.SUCCESS)

    @admin.action(description='Hide the reported comment and close the report')
    def hide_comment(self, request, queryset):
        done = 0
        for report in queryset.filter(comment__isnull=False):
            Comment.objects.filter(pk=report.comment_id).update(
                is_hidden=True, hidden_reason=f'Report: {report.get_reason_display()}',
            )
            services.resolve_report(report, by=request.user, status=Report.ACTIONED, note='Comment hidden')
            done += 1
        self.message_user(request, f'{done} comment(s) hidden.', messages.SUCCESS)

    @admin.action(description='Suspend the member responsible and close the report')
    def suspend_profile(self, request, queryset):
        done = 0
        for report in queryset:
            profile = report.target_profile
            if profile:
                profile.suspend(f'Report: {report.get_reason_display()}')
                services.resolve_report(report, by=request.user, status=Report.ACTIONED, note='Member suspended')
                done += 1
        self.message_user(request, f'{done} member(s) suspended.', messages.SUCCESS)

    @admin.action(description='Dismiss (no action needed)')
    def dismiss(self, request, queryset):
        for report in queryset:
            services.resolve_report(report, by=request.user, status=Report.DISMISSED)
        self.message_user(request, 'Dismissed.', messages.SUCCESS)


@admin.register(Connection)
class ConnectionAdmin(admin.ModelAdmin):
    list_display = ('requester', 'recipient', 'status', 'created_at', 'responded_at')
    list_filter = ('status',)
    search_fields = ('requester__email', 'recipient__email')
    raw_id_fields = ('requester', 'recipient')


@admin.register(DeletionRequest)
class DeletionRequestAdmin(admin.ModelAdmin):
    list_display = ('email', 'created_at', 'completed_at')
    list_filter = (('completed_at', admin.EmptyFieldListFilter),)
    readonly_fields = ('user', 'email', 'reason', 'created_at')
    actions = ['mark_completed']

    def has_add_permission(self, request):
        return False

    @admin.action(description='Mark as completed')
    def mark_completed(self, request, queryset):
        count = queryset.filter(completed_at__isnull=True).update(completed_at=timezone.now())
        self.message_user(request, f'{count} marked as completed.', messages.SUCCESS)


admin.site.register(Notification, list_display=('user', 'kind', 'message', 'created_at', 'read_at'),
                    raw_id_fields=('user', 'actor'))
