import csv

from django import forms
from django.contrib import admin, messages
from django.db.models import Q
from django.http import HttpResponse
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from membership.models import Events

from . import awards, services
from .models import (
    Award,
    AwardCertificate,
    CertificateLog,
    CertificateTemplate,
    EventAnswer,
    EventCertificate,
    EventQuestion,
    EventRegistration,
    EventResponse,
    EventSetup,
    EventSpeaker,
    EventType,
    new_attendance_code,
)


@admin.register(EventType)
class EventTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'order', 'earned_by', 'survey_window_hours', 'default_mode', 'badge_colour', 'is_active')
    list_editable = ('order', 'badge_colour', 'is_active')
    fieldsets = (
        (None, {'fields': ('name', 'slug', 'description', 'order', 'is_active')}),
        ('How the certificate and badge are earned', {'fields': ('earned_by', 'survey_window_hours')}),
        ('What a new event starts with', {'fields': (
            'default_mode', 'default_certificate_title', 'certificate_template')}),
        ('Look', {'fields': ('icon', 'badge_colour', 'badge_image')}),
    )

    # The Yearly Professional Certificate counts events by this slug, so the
    # webinar category can be renamed but not re-slugged or deleted.
    @staticmethod
    def _is_webinar(obj):
        return bool(obj and obj.slug == awards.WEBINAR)

    def get_readonly_fields(self, request, obj=None):
        return ('slug',) if self._is_webinar(obj) else ()

    def get_prepopulated_fields(self, request, obj=None):
        return {} if obj else {'slug': ('name',)}

    def has_delete_permission(self, request, obj=None):
        return not self._is_webinar(obj) and super().has_delete_permission(request, obj)

    def get_actions(self, request):
        # Bulk deletion would go round the check above.
        actions = super().get_actions(request)
        actions.pop('delete_selected', None)
        return actions


@admin.register(CertificateTemplate)
class CertificateTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'has_artwork', 'used_by')
    filter_horizontal = ('signatories',)
    fieldsets = (
        (None, {'fields': ('name', 'statement', 'signatories')}),
        ('Designed artwork (optional)', {
            'description': 'Upload a designer\'s PDF to print names onto it instead of using the standard design.',
            'fields': ('artwork', ('name_x', 'name_baseline'), ('name_max_width', 'name_font_size')),
        }),
    )

    @admin.display(boolean=True, description='Artwork')
    def has_artwork(self, obj):
        return bool(obj.artwork)

    @admin.display(description='Event types')
    def used_by(self, obj):
        return ', '.join(t.name for t in obj.event_types.all()) or '—'


def registrants_csv(registrations, filename='event-registrants.csv'):
    """Registrants and their attendance, one row each (EV-12)."""
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(['Event', 'First name', 'Last name', 'Email', 'Phone', 'Member', 'Status',
                     'Ticket ID', 'Amount', 'Registered', 'Attended', 'Attended at', 'How recorded',
                     'Certificate ID'])
    rows = registrations.select_related('event', 'certificate').order_by('event__event_date', 'last_name')
    for r in rows:
        certificate = getattr(r, 'certificate', None)
        writer.writerow([
            r.event.event_title, r.first_name, r.last_name, r.email, r.phone,
            'yes' if r.is_member else 'no', r.get_status_display(), r.ticket_id or '', r.amount,
            timezone.localtime(r.created_at).strftime('%Y-%m-%d %H:%M'), 'yes' if r.attended else 'no',
            timezone.localtime(r.attended_at).strftime('%Y-%m-%d %H:%M') if r.attended_at else '',
            r.get_attendance_method_display() if r.attended else '',
            certificate.certificate_id if certificate else '',
        ])
    return response


def setup_of(event):
    return getattr(event, 'setup', None) if event and event.pk else None


def chosen_category(request, event=None):
    """The category a form is for: the event's own, or the one picked before adding."""
    setup = setup_of(event)
    if setup:
        return setup.event_type
    slug = request.GET.get('category')
    return EventType.objects.filter(slug=slug, is_active=True).first() if slug else None


class EventSetupForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'event_type' in self.fields:
            field = self.fields['event_type']
            field.required = True
            field.label = 'Event category'
            field.queryset = EventType.objects.filter(Q(is_active=True) | Q(pk=self.instance.event_type_id))

    def clean(self):
        data = super().clean()
        category, start, end = data.get('event_type'), data.get('starts_at'), data.get('ends_at')
        if start and end and end <= start:
            self.add_error('ends_at', 'The event must end after it starts.')
        if category and category.has_survey_window and data.get('accepts_registrations'):
            hours = category.survey_window_hours
            if not end and 'ends_at' not in self.errors:
                self.add_error('ends_at', f'Give the end time: the survey opens then and closes {hours} hours later.')
            if not (data.get('attendance_code') or '').strip():
                self.add_error('attendance_code', 'Set a code to announce during the session. '
                                                  'It is what shows that someone attended.')
        return data


class EventSetupInline(admin.StackedInline):
    model = EventSetup
    form = EventSetupForm
    template = 'events/admin/setup_inline.html'
    can_delete = False
    extra = 0
    max_num = 1
    verbose_name_plural = 'Category, registration and certificate'

    def get_min_num(self, request, obj=None, **kwargs):
        # Every new event has a category; older listings without one still save.
        return 0 if obj else 1

    def get_fieldsets(self, request, obj=None):
        category = chosen_category(request, obj)
        fieldsets = []
        for name, options in self.fieldsets:
            if name == 'Post-event activity' and category:
                if category.has_survey_window:
                    # Opened and closed by the clock, so there are no switches to show.
                    name = f'Post-{category.name.lower()} survey'
                    options = {
                        'description': category.how_it_is_earned + ' Announce the attendance code live. '
                                       'Registrants are emailed the link and the deadline.',
                        'fields': ('attendance_code', 'activity_intro'),
                    }
                elif category.earned_by == EventType.BY_ATTENDANCE:
                    name = 'Feedback form (optional)'
                    options = {
                        'description': category.how_it_is_earned + ' This form only collects feedback.',
                        'fields': ('activity_is_open', 'activity_closes_at', 'activity_intro'),
                    }
            fieldsets.append((name, options))
        return fieldsets

    fieldsets = (
        ('Event', {'fields': (
            'event_type', 'mode', 'starts_at', 'ends_at', 'is_cancelled', 'cancellation_note',
        )}),
        ('Registration', {'fields': (
            'accepts_registrations', 'registration_closes_at', 'members_only', 'waitlist_enabled',
            'member_fee', 'guest_fee', 'join_link', 'joining_instructions',
        )}),
        ('Post-event activity', {
            'description': 'Open the activity during or after the session and announce the attendance code live.',
            'fields': ('activity_is_open', 'activity_closes_at', 'attendance_code', 'activity_intro'),
        }),
        ('Certificate', {'fields': (
            'issues_certificates', 'certificate_title', 'cpd_hours', 'certificate_design', 'certificate_template',
            ('certificate_name_x', 'certificate_name_baseline'),
            ('certificate_name_max_width', 'certificate_name_font_size'),
        )}),
        ('Badge', {
            'description': (
                'Everyone who receives a certificate also gets this event\'s badge on their dashboard and eProfile. '
                'Without artwork, a badge is drawn in the event type\'s colour with the event\'s month and year.'
            ),
            'fields': ('badge_image', 'badge_label'),
        }),
    )


class EventQuestionInline(admin.TabularInline):
    model = EventQuestion
    extra = 0
    fields = ('order', 'prompt', 'kind', 'choices', 'required')
    verbose_name = 'Activity question'
    verbose_name_plural = 'Activity questions'


class EventSpeakerInline(admin.TabularInline):
    model = EventSpeaker
    extra = 0
    fields = ('order', 'name', 'role', 'photo', 'bio')


admin.site.unregister(Events)


@admin.register(Events)
class EventsAdmin(admin.ModelAdmin):
    list_display = ('event_title', 'event_date', 'event_type', 'status', 'is_published',
                    'takes_registrations', 'confirmed_registrations', 'attended', 'certificates_issued',
                    'check_in_link')
    list_filter = ('is_published', 'setup__event_type', 'setup__mode', 'setup__is_cancelled')
    search_fields = ('event_title', 'event_location')
    inlines = [EventSetupInline, EventSpeakerInline, EventQuestionInline]
    actions = ['issue_certificates', 'offer_places_to_waitlist', 'export_registrants']
    listing_fields = (
        'event_title', 'event_date', 'event_end_date', 'event_location', 'short_description', 'event_desc',
        'event_image', 'capacity', 'price', 'registration_link', 'is_published', 'is_featured',
    )

    def add_view(self, request, form_url='', extra_context=None):
        """Adding starts with the category, which decides what the form then asks."""
        if request.method == 'GET' and self.has_add_permission(request) and not chosen_category(request):
            categories = list(EventType.objects.filter(is_active=True))
            if categories:
                return self._choose_category(request, categories)
        return super().add_view(request, form_url, extra_context)

    def _choose_category(self, request, categories):
        cards = []
        for category in categories:
            query = request.GET.copy()
            query['category'] = category.slug
            cards.append({'category': category, 'url': f'?{query.urlencode()}'})
        return TemplateResponse(request, 'events/admin/choose_category.html', {
            **self.admin_site.each_context(request), 'opts': self.opts, 'cards': cards,
            'title': 'What kind of event is it?', 'is_popup': '_popup' in request.GET,
        })

    def get_fieldsets(self, request, obj=None):
        category = chosen_category(request, obj)
        options = {'fields': self.listing_fields}
        if category:
            options['description'] = format_html('<strong>{}.</strong> {}', category.name, category.how_it_is_earned)
        return ((f'{category.name} details' if category else 'Event details', options),)

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        category = chosen_category(request)
        if category and category.default_mode == EventSetup.ONLINE:
            initial.setdefault('event_location', 'Online')
        return initial

    def get_formset_kwargs(self, request, obj, inline, prefix):
        kwargs = super().get_formset_kwargs(request, obj, inline, prefix)
        # Only when first showing the form: given on submission too, an
        # unchanged preset would read as "nothing entered".
        category = chosen_category(request)
        if request.method == 'GET' and not obj.pk and category and isinstance(inline, EventSetupInline):
            preset = {
                'event_type': category.pk, 'mode': category.default_mode,
                'certificate_title': category.default_certificate_title,
            }
            if category.has_survey_window:
                preset.update(accepts_registrations=True, attendance_code=new_attendance_code())
            kwargs['initial'] = [preset]
        return kwargs

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('setup__event_type')

    @admin.display(description='Category', ordering='setup__event_type__order')
    def event_type(self, obj):
        setup = getattr(obj, 'setup', None)
        return setup.event_type if setup and setup.event_type else '—'

    @admin.display(description='Status')
    def status(self, obj):
        setup = getattr(obj, 'setup', None)
        return setup.status_label if setup else ('Published' if obj.is_published else 'Draft')

    @admin.display(description='Attended')
    def attended(self, obj):
        return obj.registrations.filter(status=EventRegistration.CONFIRMED, attended_at__isnull=False).count()

    @admin.display(description='Door')
    def check_in_link(self, obj):
        if not getattr(obj, 'setup', None):
            return '—'
        return format_html('<a href="{}" target="_blank">Check in</a>', reverse('events:check_in', args=[obj.pk]))

    @admin.action(description='Issue certificates to everyone marked as attended (and email them)')
    def issue_certificates(self, request, queryset):
        issued = emailed = 0
        for event in queryset.select_related('setup'):
            if not getattr(event, 'setup', None):
                continue
            done, sent = services.issue_certificates(event, by=request.user)
            issued, emailed = issued + done, emailed + sent
        level = messages.SUCCESS if issued == emailed else messages.WARNING
        self.message_user(
            request,
            f'{issued} certificate(s) issued, {emailed} emailed'
            + ('' if issued == emailed else ' — see "Email error" on each certificate for the rest') + '.'
            + self._survey_note(queryset),
            level,
        )

    @staticmethod
    def _survey_note(events):
        """Why some attendees got nothing: they did not do the survey their category requires."""
        without = EventRegistration.objects.filter(
            event__in=events, status=EventRegistration.CONFIRMED, attended_at__isnull=False,
            certificate__isnull=True, response__isnull=True,
            event__setup__event_type__earned_by=EventType.BY_SURVEY,
            event__setup__event_type__survey_window_hours__isnull=False,
        ).count()
        return f' {without} attendee(s) skipped: they have not completed the survey.' if without else ''

    @admin.action(description='Offer open places to the waitlist')
    def offer_places_to_waitlist(self, request, queryset):
        offered = sum(services.promote_waitlist(event) for event in queryset.select_related('setup'))
        self.message_user(request, f'{offered} place(s) offered from the waitlist.', messages.SUCCESS)

    @admin.action(description='Export registrants and attendance (CSV)')
    def export_registrants(self, request, queryset):
        return registrants_csv(EventRegistration.objects.filter(event__in=queryset))

    @admin.display(boolean=True, description='Registers here')
    def takes_registrations(self, obj):
        setup = getattr(obj, 'setup', None)
        return bool(setup and setup.accepts_registrations)

    @admin.display(description='Confirmed')
    def confirmed_registrations(self, obj):
        count = obj.registrations.filter(status=EventRegistration.CONFIRMED).count()
        url = reverse('admin:events_eventregistration_changelist') + f'?event__id__exact={obj.pk}'
        return format_html('<a href="{}">{}</a>', url, count)

    @admin.display(description='Certificates')
    def certificates_issued(self, obj):
        return EventCertificate.objects.filter(registration__event=obj).count()


class EventAnswerInline(admin.TabularInline):
    model = EventAnswer
    extra = 0
    fields = ('prompt', 'answer')
    readonly_fields = ('prompt', 'answer')
    can_delete = False


class AttendedFilter(admin.SimpleListFilter):
    title = 'attendance'
    parameter_name = 'attended'

    def lookups(self, request, model_admin):
        return [('yes', 'Attended'), ('no', 'Not marked as attended')]

    def queryset(self, request, queryset):
        if self.value() == 'yes':
            return queryset.filter(attended_at__isnull=False)
        if self.value() == 'no':
            return queryset.filter(status=EventRegistration.CONFIRMED, attended_at__isnull=True)
        return queryset


@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'email', 'event', 'is_member', 'amount', 'status', 'ticket_id',
                    'attended_flag', 'activity_done', 'has_certificate', 'confirmation_ok', 'created_at')
    list_filter = ('status', AttendedFilter, 'is_member', 'event')
    search_fields = ('first_name', 'last_name', 'email', 'ticket_id', 'payment_reference', 'paystack_reference')
    readonly_fields = ('payment_reference', 'paystack_reference', 'paid_at', 'confirmed_at', 'ticket_id',
                       'confirmation_sent_at', 'confirmation_error', 'waitlisted_at', 'reminder_sent_at',
                       'survey_invited_at',
                       'attended_at', 'attendance_method', 'attendance_marked_by', 'created_at',
                       'registration_link')
    raw_id_fields = ('user',)
    actions = ['mark_attended', 'unmark_attended', 'issue_certificates', 'export_registrants',
               'cancel_registrations', 'confirm_manually', 'resend_confirmation', 'send_activity_invitation',
               'export_responses', 'reset_code_attempts']

    @admin.display(boolean=True, description='Attended')
    def attended_flag(self, obj):
        return obj.attended if obj.is_confirmed else None

    @admin.display(boolean=True, description='Certificate')
    def has_certificate(self, obj):
        return hasattr(obj, 'certificate')

    @admin.action(description='Mark as attended')
    def mark_attended(self, request, queryset):
        marked = sum(
            services.mark_attended(registration, by=request.user)
            for registration in queryset.filter(status=EventRegistration.CONFIRMED)
        )
        skipped = queryset.count() - marked
        self.message_user(
            request, f'{marked} marked as attended'
            + (f'; {skipped} skipped (not confirmed, or already marked)' if skipped else '') + '.',
            messages.SUCCESS,
        )

    @admin.action(description='Mark as not attended')
    def unmark_attended(self, request, queryset):
        for registration in queryset.filter(attended_at__isnull=False):
            services.unmark_attended(registration)
        self.message_user(
            request, 'Attendance cleared. Certificates already issued are unchanged — revoke them separately.',
            messages.SUCCESS,
        )

    @admin.action(description='Issue certificates to the selected attendees (and email them)')
    def issue_certificates(self, request, queryset):
        issued = 0
        for registration in queryset.select_related('event__setup'):
            issued += bool(services.issue_certificate(registration, by=request.user))
        skipped = queryset.count() - issued
        self.message_user(
            request, f'{issued} certificate(s) issued'
            + (f'; {skipped} skipped (not marked as attended, survey not completed, or already have one)' if skipped else '') + '.',
            messages.SUCCESS if issued else messages.WARNING,
        )

    @admin.action(description='Export registrants and attendance (CSV)')
    def export_registrants(self, request, queryset):
        return registrants_csv(queryset)

    @admin.action(description='Cancel selected registrations (and offer their places to the waitlist)')
    def cancel_registrations(self, request, queryset):
        count = 0
        for registration in queryset.exclude(status=EventRegistration.CANCELLED):
            services.cancel(registration)
            count += 1
        self.message_user(request, f'{count} registration(s) cancelled.', messages.SUCCESS)

    @admin.display(boolean=True, description='Activity')
    def activity_done(self, obj):
        return obj.has_completed_activity

    @admin.display(boolean=True, description='Ticket emailed')
    def confirmation_ok(self, obj):
        if not obj.is_confirmed:
            return None
        return bool(obj.confirmation_sent_at)

    @admin.display(description="Attendee's page")
    def registration_link(self, obj):
        if not obj.pk:
            return '—'
        return format_html('<a href="{}" target="_blank">{}</a>', obj.get_absolute_url(), 'Open')

    @admin.action(description='Confirm selected (payment received another way) and email tickets')
    def confirm_manually(self, request, queryset):
        done = 0
        for registration in queryset.filter(status=EventRegistration.PENDING):
            if registration.confirm():
                services.send_confirmation(registration)
                done += 1
        self.message_user(request, f'{done} registration(s) confirmed.', messages.SUCCESS)

    @admin.action(description='Resend ticket email')
    def resend_confirmation(self, request, queryset):
        sent = failed = 0
        for registration in queryset.filter(status=EventRegistration.CONFIRMED):
            ok, _ = services.send_confirmation(registration)
            sent, failed = sent + ok, failed + (not ok)
        self.message_user(
            request, f'{sent} sent' + (f', {failed} failed (see each registration)' if failed else '') + '.',
            messages.SUCCESS if not failed else messages.WARNING,
        )

    @admin.action(description='Email the survey or activity link (to those who have not done it)')
    def send_activity_invitation(self, request, queryset):
        sent = failed = skipped = 0
        for registration in queryset.filter(status=EventRegistration.CONFIRMED).select_related('event__setup'):
            if registration.has_completed_activity or not registration.event.setup.activity_available:
                skipped += 1
                continue
            ok, _ = services.send_activity_invitation(registration)
            sent, failed = sent + ok, failed + (not ok)
        self.message_user(
            request,
            f'{sent} invitation(s) sent, {failed} failed, {skipped} skipped '
            '(already done, or the activity is not open).',
            messages.SUCCESS if not failed else messages.WARNING,
        )

    @admin.action(description='Export activity responses (CSV)')
    def export_responses(self, request, queryset):
        response = HttpResponse(content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = 'attachment; filename="event-responses.csv"'
        writer = csv.writer(response)
        writer.writerow(['Event', 'Name', 'Email', 'Ticket ID', 'Member', 'Submitted',
                         'Certificate ID', 'Question', 'Answer'])
        rows = (
            EventResponse.objects.filter(registration__in=queryset)
            .select_related('registration__event', 'registration__certificate')
            .prefetch_related('answers')
        )
        for item in rows:
            registration = item.registration
            certificate = getattr(registration, 'certificate', None)
            base = [registration.event.event_title, registration.full_name, registration.email,
                    registration.ticket_id, 'yes' if registration.is_member else 'no',
                    timezone.localtime(item.submitted_at).strftime('%Y-%m-%d %H:%M'),
                    certificate.certificate_id if certificate else '']
            for answer in item.answers.all():
                writer.writerow(base + [answer.prompt, answer.answer])
        return response

    @admin.action(description='Allow more attendance-code attempts')
    def reset_code_attempts(self, request, queryset):
        count = queryset.update(failed_code_attempts=0)
        self.message_user(request, f'{count} registration(s) reset.', messages.SUCCESS)


@admin.register(EventResponse)
class EventResponseAdmin(admin.ModelAdmin):
    list_display = ('registration', 'submitted_at')
    list_filter = ('registration__event',)
    search_fields = ('registration__first_name', 'registration__last_name', 'registration__email')
    readonly_fields = ('registration', 'submitted_at', 'code_entered')
    inlines = [EventAnswerInline]

    def has_add_permission(self, request):
        return False


class CertificateLogInline(admin.TabularInline):
    model = CertificateLog
    extra = 0
    fields = ('at', 'action', 'reason', 'by')
    readonly_fields = fields
    can_delete = False
    verbose_name_plural = 'History'

    def has_add_permission(self, request, obj=None):
        return False


class CertificateChangeForm(forms.ModelForm):
    """Revoking, restoring and reissuing all need a reason, which goes in the history."""

    reissue = forms.BooleanField(
        required=False, label='Reissue',
        help_text=(
            "Reprint it from the registration as it is now (for example after correcting the name), "
            "keep the same certificate ID, and email it to the attendee again."
        ),
    )
    reason = forms.CharField(
        required=False, max_length=300, widget=forms.TextInput(attrs={'size': 80}),
        help_text='Required when revoking, restoring or reissuing. Recorded in the history below.',
    )

    class Meta:
        model = EventCertificate
        fields = ('is_revoked',)

    def clean(self):
        data = super().clean()
        changing = 'is_revoked' in self.changed_data or data.get('reissue')
        if changing and not (data.get('reason') or '').strip():
            self.add_error('reason', 'Give a reason for this change.')
        if data.get('reissue') and data.get('is_revoked'):
            self.add_error('reissue', 'A reissued certificate is valid again — untick "Is revoked" to reissue.')
        return data


@admin.register(EventCertificate)
class EventCertificateAdmin(admin.ModelAdmin):
    form = CertificateChangeForm
    list_display = ('certificate_id', 'participant_name', 'event_title', 'issued_at',
                    'emailed', 'download_count', 'is_revoked')
    list_filter = ('is_revoked', 'registration__event')
    search_fields = ('certificate_id', 'participant_name', 'registration__email')
    readonly_fields = ('registration', 'certificate_id', 'participant_name', 'event_title',
                       'certificate_title', 'cpd_hours', 'issued_at', 'emailed_at', 'email_error',
                       'download_count', 'last_downloaded_at', 'revoked_reason', 'revoked_at')
    fields = readonly_fields[:9] + ('is_revoked', 'revoked_reason', 'revoked_at', 'reissue', 'reason',
                                    'download_count', 'last_downloaded_at')
    inlines = [CertificateLogInline]

    @admin.display(boolean=True, description='Emailed')
    def emailed(self, obj):
        return bool(obj.emailed_at)

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        """Route every state change through the services, so each is logged with its reason."""
        reason = form.cleaned_data.get('reason', '')
        before = EventCertificate.objects.get(pk=obj.pk)
        if form.cleaned_data.get('reissue'):
            services.reissue_certificate(before, reason, by=request.user)
        elif obj.is_revoked and not before.is_revoked:
            services.revoke_certificate(before, reason, by=request.user)
        elif not obj.is_revoked and before.is_revoked:
            services.restore_certificate(before, reason, by=request.user)


# --- awards: the Yearly Professional Certificate and special awards --------------

class AwardCertificateInlineForm(forms.ModelForm):
    class Meta:
        model = AwardCertificate
        fields = ('user', 'recipient_name', 'email', 'citation')

    def clean(self):
        data = super().clean()
        if not data.get('user') and not (data.get('recipient_name') and data.get('email')):
            raise forms.ValidationError('Choose a member, or give a name and an email address.')
        return data


class AwardCertificateInline(admin.TabularInline):
    model = AwardCertificate
    form = AwardCertificateInlineForm
    extra = 0
    autocomplete_fields = ('user',)
    fields = ('user', 'recipient_name', 'email', 'citation', 'certificate_id', 'emailed', 'is_revoked')
    readonly_fields = ('certificate_id', 'emailed', 'is_revoked')
    verbose_name = 'Recipient'
    verbose_name_plural = 'Recipients — add a row per person; each is emailed their certificate when you save'
    can_delete = False

    @admin.display(boolean=True, description='Emailed')
    def emailed(self, obj):
        return bool(obj.emailed_at)

    def has_add_permission(self, request, obj=None):
        # The yearly certificate is earned, never handed out.
        return not (obj and obj.is_professional) and super().has_add_permission(request, obj)

    def get_extra(self, request, obj=None, **kwargs):
        return 0 if obj and obj.is_professional else 1

    def has_change_permission(self, request, obj=None):
        return not (obj and obj.is_professional) and super().has_change_permission(request, obj)


@admin.register(Award)
class AwardAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'kind', 'year', 'required_badges', 'issued', 'is_active')
    list_filter = ('kind', 'year', 'is_active')
    search_fields = ('title',)
    actions = ['issue_professional']
    inlines = [AwardCertificateInline]
    fieldsets = (
        (None, {
            'description': (
                'The <strong>Yearly Professional Certificate</strong> is issued automatically to anyone with the '
                'required number of webinar badges from that year; one is created per year the first time someone '
                'qualifies, and you can create it ahead to set its wording. A <strong>special award</strong> is '
                'given to the people you add below.'
            ),
            'fields': ('kind', 'title', 'year', 'required_badges', 'is_active'),
        }),
        ('Certificate', {'fields': ('statement', 'description', 'cpd_hours', 'certificate_design')}),
        ('Badge', {'fields': ('badge_image', 'badge_label')}),
    )

    @admin.display(description='Issued')
    def issued(self, obj):
        return obj.certificates.filter(is_revoked=False).count()

    @admin.action(description='Issue the yearly certificate to everyone who qualifies')
    def issue_professional(self, request, queryset):
        total = 0
        for award in queryset.filter(kind=Award.PROFESSIONAL, year__isnull=False):
            total += awards.issue_professional_for_year(award.year, by=request.user)
        self.message_user(request, f'{total} certificate{"" if total == 1 else "s"} issued and emailed.')

    def save_formset(self, request, form, formset, change):
        rows = formset.save(commit=False)
        for row in rows:
            new = row.pk is None
            if new:
                row.issued_by = request.user
            row.save()
            if new:
                ok, error = awards.send_award(row)
                if not ok:
                    self.message_user(request, f'{row.recipient_name}: could not email the certificate ({error}).',
                                      messages.WARNING)
        formset.save_m2m()


class AwardCertificateForm(forms.ModelForm):
    reason = forms.CharField(required=False, max_length=300, widget=forms.TextInput(attrs={'size': 80}),
                             help_text='Required when revoking.')

    class Meta:
        model = AwardCertificate
        fields = ('is_revoked',)

    def clean(self):
        data = super().clean()
        if data.get('is_revoked') and 'is_revoked' in self.changed_data and not (data.get('reason') or '').strip():
            self.add_error('reason', 'Give a reason for revoking it.')
        return data


@admin.register(AwardCertificate)
class AwardCertificateAdmin(admin.ModelAdmin):
    form = AwardCertificateForm
    list_display = ('certificate_id', 'recipient_name', 'award', 'issued_at', 'emailed', 'download_count', 'is_revoked')
    list_filter = ('award__kind', 'award', 'is_revoked')
    search_fields = ('certificate_id', 'recipient_name', 'email')
    readonly_fields = ('award', 'user', 'recipient_name', 'email', 'citation', 'certificate_id', 'certificate_title',
                       'statement', 'subject', 'cpd_hours', 'webinar_count', 'issued_at', 'issued_by', 'emailed_at',
                       'email_error', 'download_count', 'revoked_reason', 'revoked_at')
    fields = readonly_fields + ('is_revoked', 'reason')
    actions = ['resend']

    @admin.display(boolean=True, description='Emailed')
    def emailed(self, obj):
        return bool(obj.emailed_at)

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        before = AwardCertificate.objects.get(pk=obj.pk)
        if obj.is_revoked and not before.is_revoked:
            awards.revoke(before, form.cleaned_data.get('reason'))
        elif not obj.is_revoked and before.is_revoked:
            AwardCertificate.objects.filter(pk=obj.pk).update(is_revoked=False, revoked_reason='', revoked_at=None)

    @admin.action(description='Email the certificate again')
    def resend(self, request, queryset):
        sent = sum(1 for certificate in queryset.filter(is_revoked=False) if awards.send_award(certificate)[0])
        self.message_user(request, f'{sent} sent.')
