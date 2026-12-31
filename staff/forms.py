"""The staff desk's event form: one page for what the admin spreads over several.

It writes the listing (membership.Events) and its settings (events.EventSetup)
together. A draft needs only a category, a title and a date; publishing asks
for whatever visitors and registrants would miss.
"""

import datetime
from decimal import Decimal

from django import forms
from django.db.models import Q
from django.forms import inlineformset_factory
from django.utils import timezone

from events.models import (
    DEFAULT_QUESTIONS, EventQuestion, EventSetup, EventSpeaker, EventType, new_attendance_code,
)
from frontend.forms import RichTextarea
from gallery.models import Album
from membership.models import EltanConference, Events

HERE, EXTERNAL, NONE = 'here', 'external', 'none'

# Fields copied straight between the form and EventSetup.
SETUP_FIELDS = (
    'event_type', 'mode', 'members_only', 'waitlist_enabled', 'registration_closes_at', 'member_fee', 'guest_fee',
    'join_link', 'joining_instructions', 'attendance_code', 'activity_is_open', 'activity_intro',
    'issues_certificates', 'certificate_title', 'cpd_hours', 'is_cancelled', 'cancellation_note',
)
# Left behind when an event is duplicated: they belong to the one occasion.
NOT_COPIED = ('registration_closes_at', 'attendance_code', 'activity_is_open', 'is_cancelled', 'cancellation_note')


def setup_of(event):
    return getattr(event, 'setup', None) if event and event.pk else None


class EventForm(forms.ModelForm):
    event_type = forms.ModelChoiceField(
        EventType.objects.none(), label='Category', error_messages={'required': 'Choose what kind of event it is.'})
    # Declared here because django-ckeditor's own form field insists on its admin widget.
    event_desc = forms.CharField(label='Full description', required=False, widget=RichTextarea())
    start_time = forms.TimeField(label='Starts at', required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    end_time = forms.TimeField(label='Ends at', required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    mode = forms.ChoiceField(label='Format', choices=EventSetup.MODE_CHOICES, initial=EventSetup.ONLINE)
    join_link = forms.URLField(
        label='Joining link', required=False, assume_scheme='https',
        help_text='Zoom, Google Meet or similar. Only confirmed registrants see it.')
    joining_instructions = forms.CharField(
        required=False, widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Passcode, directions, what to bring. Sent to registrants.')

    registration = forms.ChoiceField(
        label='How do people register?', initial=HERE,
        choices=[(HERE, 'On this site'), (EXTERNAL, 'On another website'), (NONE, 'No registration needed')])
    registration_closes_at = forms.DateTimeField(
        label='Registration closes', required=False, widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        help_text='Leave blank to keep it open until the event ends.')
    member_fee = forms.DecimalField(
        label='Fee for members (₦)', required=False, min_value=0, max_digits=10, decimal_places=2, initial=0,
        help_text='0 means free.')
    guest_fee = forms.DecimalField(
        label='Fee for everyone else (₦)', required=False, min_value=0, max_digits=10, decimal_places=2, initial=0,
        help_text='0 means free.')
    members_only = forms.BooleanField(required=False, help_text='Only members with a current subscription can register.')
    waitlist_enabled = forms.BooleanField(
        label='Keep a waitlist when full', required=False, initial=True)

    issues_certificates = forms.BooleanField(label='Give a certificate and badge', required=False, initial=True)
    certificate_title = forms.CharField(max_length=120, required=False, initial='Certificate of Participation')
    cpd_hours = forms.DecimalField(
        label='CPD hours', required=False, min_value=0, max_digits=5, decimal_places=1, help_text='Printed on the certificate.')
    attendance_code = forms.CharField(
        max_length=40, required=False,
        help_text='Announce it live: attendees type it into the survey. Leave blank and one is made for you.')
    activity_intro = forms.CharField(
        label='Message above the survey', required=False, widget=forms.Textarea(attrs={'rows': 2}))
    activity_is_open = forms.BooleanField(
        label='The form is open to attendees now', required=False,
        help_text='Tick it during or after the event. Untick it to close the form.')

    is_cancelled = forms.BooleanField(
        label='This event is cancelled', required=False,
        help_text='Closes registration and marks the page. It does not email registrants.')
    cancellation_note = forms.CharField(
        label='Reason, shown on the page', max_length=300, required=False)

    class Meta:
        model = Events
        fields = ('event_title', 'short_description', 'event_desc', 'event_image', 'event_date', 'event_end_date',
                  'event_location', 'capacity', 'registration_link', 'is_featured')
        labels = {
            'event_title': 'Title', 'short_description': 'One-line summary',
            'event_image': 'Picture', 'event_date': 'Date', 'event_end_date': 'Last day',
            'event_location': 'Venue', 'capacity': 'Number of places', 'registration_link': 'Registration web address',
            'is_featured': 'Feature this event',
        }
        help_texts = {
            'short_description': 'Shown on the event card. Up to 200 characters.',
            'event_image': 'A wide picture works best. Without one, the card uses the category colour.',
            'event_end_date': 'Only for events longer than a day.',
            'capacity': 'Leave blank for no limit.',
        }
        widgets = {
            'event_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'event_end_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'event_image': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }

    def __init__(self, *args, publishing=False, source=None, **kwargs):
        self.publishing = publishing
        self.source = source
        setup = setup_of(kwargs.get('instance'))
        copying = setup_of(source)
        initial = dict(kwargs.pop('initial', None) or {})
        if setup or copying:
            initial = {**self.from_setup(setup or copying, copying=not setup), **initial}
        elif kwargs.get('instance') is not None and kwargs['instance'].pk:
            # A listing from before events had settings.
            link = kwargs['instance'].registration_link
            initial = {'registration': EXTERNAL if link else NONE, 'issues_certificates': False,
                       'mode': EventSetup.IN_PERSON, **initial}
        if source:
            for name in ('event_title', 'short_description', 'event_desc', 'event_image', 'event_location', 'capacity',
                         'registration_link'):
                initial.setdefault(name, getattr(source, name))
        super().__init__(*args, initial=initial, **kwargs)
        self.fields['event_type'].queryset = EventType.objects.filter(
            Q(is_active=True) | Q(pk=setup.event_type_id if setup else None))
        # A draft may be unfinished; clean() asks for these when publishing.
        self.fields['event_location'].required = False
        self.fields['capacity'].min_value = 1
        self.fields['capacity'].widget.attrs['min'] = 1
        if not self.instance.pk:
            for name in ('is_cancelled', 'cancellation_note', 'activity_is_open'):
                del self.fields[name]

    @staticmethod
    def from_setup(setup, copying=False):
        values = {name: getattr(setup, name) for name in SETUP_FIELDS if not (copying and name in NOT_COPIED)}
        values['event_type'] = setup.event_type_id
        event = setup.event
        values['registration'] = HERE if setup.accepts_registrations else EXTERNAL if event.registration_link else NONE
        if setup.starts_at:
            values['start_time'] = timezone.localtime(setup.starts_at).time()
        if setup.ends_at:
            end = timezone.localtime(setup.ends_at)
            values['end_time'] = end.time()
            if not copying and end.date() > (event.event_end_date or event.event_date):
                values['event_end_date'] = end.date()      # it runs past midnight
        return values

    def clean_capacity(self):
        capacity = self.cleaned_data.get('capacity')
        if capacity is not None and capacity < 1:
            raise forms.ValidationError('Give at least one place, or leave it blank for no limit.')
        return capacity

    def clean(self):
        data = super().clean()
        day, last = data.get('event_date'), data.get('event_end_date')
        start, end = data.get('start_time'), data.get('end_time')
        if day and last and last < day:
            self.add_error('event_end_date', 'The last day is before the first.')
        elif start and end and (not last or last == day) and end <= start:
            self.add_error('end_time', 'It ends before it starts. For an event past midnight, set the last day.')
        if self.publishing:
            self._clean_for_publishing(data)
        return data

    def _clean_for_publishing(self, data):
        def need(name, message):
            if not data.get(name) and name not in self.errors:
                self.add_error(name, message)

        need('event_desc', 'Say what the event is about before publishing.')
        if data.get('mode') != EventSetup.ONLINE:
            need('event_location', 'Give the venue.')
            if (data.get('event_location') or '').strip().lower() == 'online':
                self.add_error('event_location', 'Give the venue: this event is not online only.')
        if data.get('registration') == EXTERNAL:
            need('registration_link', 'Give the web address where people register.')
        if data.get('registration') == HERE:
            need('start_time', 'Give the start time: registrants are sent it.')
            category = data.get('event_type')
            if category and category.has_survey_window:
                need('end_time', f'Give the end time: the survey opens then, for {category.survey_window_hours} hours.')

    def _moment(self, day, time):
        return timezone.make_aware(datetime.datetime.combine(day, time)) if time else None

    def save_event(self):
        """Save the listing. The settings follow once the questions are in (save_setup)."""
        data = self.cleaned_data
        event = super().save(commit=False)
        if data['mode'] == EventSetup.ONLINE:
            event.event_location = data.get('event_location') or 'Online'
        if data['registration'] != EXTERNAL:
            event.registration_link = ''
        event.save()
        return event

    def save_setup(self, event):
        data = self.cleaned_data
        setup = setup_of(event) or EventSetup(event=event)
        for name in SETUP_FIELDS:
            if name in data:
                setattr(setup, name, data[name])
        setup.member_fee = data.get('member_fee') or Decimal('0')
        setup.guest_fee = data.get('guest_fee') or Decimal('0')
        setup.certificate_title = data.get('certificate_title') or setup.event_type.default_certificate_title
        setup.accepts_registrations = data['registration'] == HERE
        if setup.mode == EventSetup.IN_PERSON:
            setup.join_link = ''
        if not setup.accepts_registrations and not event.registrations.exists():
            # Certificates go to people registered here, so the page must not promise one.
            setup.issues_certificates = False
        setup.starts_at = self._moment(event.event_date, data.get('start_time'))
        setup.ends_at = self._moment(event.event_end_date or event.event_date, data.get('end_time'))
        if setup.event_type.has_survey_window and setup.accepts_registrations and not setup.attendance_code.strip():
            setup.attendance_code = new_attendance_code()
        setup.save()
        return setup


class AlbumForm(forms.ModelForm):
    class Meta:
        model = Album
        fields = ('title', 'date', 'event', 'conference', 'category', 'description', 'layout', 'columns', 'show_captions')
        help_texts = {
            'event': 'An event from the Events page. Leave blank for the annual conference.',
            'conference': 'The conference page then shows these photos.',
            'category': "Visitors can filter by it. Leave blank to use the event's.",
        }
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['event'].queryset = Events.objects.order_by('-event_date', 'event_title')
        self.fields['event'].label_from_instance = lambda event: f'{event.event_title} ({event.event_date:%d %b %Y})'
        self.fields['event'].empty_label = 'Not from an event'
        self.fields['conference'].queryset = EltanConference.objects.order_by('-start_date')
        self.fields['conference'].label = 'Annual conference'
        self.fields['conference'].label_from_instance = lambda c: f'{c.title} ({c.start_date:%Y})'
        self.fields['conference'].empty_label = 'Not from a conference'
        self.fields['category'].empty_label = "The event's category"
        if not self.instance.pk:
            for name in ('layout', 'columns', 'show_captions'):
                del self.fields[name]


class SpeakerForm(forms.ModelForm):
    class Meta:
        model = EventSpeaker
        fields = ('name', 'role', 'photo', 'bio')
        labels = {'role': 'Role and institution'}
        help_texts = {'role': ''}
        widgets = {'bio': forms.Textarea(attrs={'rows': 2}), 'photo': forms.ClearableFileInput(attrs={'accept': 'image/*'})}


class QuestionForm(forms.ModelForm):
    class Meta:
        model = EventQuestion
        fields = ('prompt', 'kind', 'choices', 'required')
        labels = {'prompt': 'Question', 'kind': 'Answer type', 'choices': 'Options', 'required': 'Must be answered'}
        help_texts = {'choices': 'Multiple choice only: one per line.'}
        widgets = {'choices': forms.Textarea(attrs={'rows': 2})}

    def has_changed(self):
        # The suggested questions on a new event are saved even if left as they are.
        return super().has_changed() or not self.instance.pk

    def clean(self):
        data = super().clean()
        if data.get('kind') == EventQuestion.CHOICE and len(
                [line for line in (data.get('choices') or '').splitlines() if line.strip()]) < 2:
            self.add_error('choices', 'Give at least two options, one per line.')
        return data


SpeakerFormSet = inlineformset_factory(Events, EventSpeaker, form=SpeakerForm, extra=0, can_delete=True)
QuestionFormSet = inlineformset_factory(Events, EventQuestion, form=QuestionForm, extra=0, can_delete=True)


def question_formset(data=None, *, event=None, source=None):
    if data is not None or (event and event.pk and setup_of(event)):
        return QuestionFormSet(data, instance=event, prefix='questions')
    if source and source.questions.exists():
        initial = list(source.questions.values('prompt', 'kind', 'choices', 'required'))
    else:
        initial = [{'prompt': p, 'kind': k, 'required': r} for p, k, r in DEFAULT_QUESTIONS]
    formset = QuestionFormSet(instance=event, prefix='questions', initial=initial)
    formset.extra = len(initial)
    return formset


def save_in_order(formset):
    """Save an inline formset, numbering the rows as they were shown."""
    formset.save(commit=False)
    for row in formset.deleted_objects:
        row.delete()
    kept = [form for form in formset.forms if form not in formset.deleted_forms]
    kept = [form for form in kept if form.instance.pk or form.has_changed()]
    for order, form in enumerate(kept):
        form.instance.order = order
        form.instance.event = formset.instance
        form.instance.save()
