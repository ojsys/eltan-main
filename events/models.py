"""Registration, post-event activity and certificates for ELTAN events.

An event is still the `membership.Events` row the site has always listed. What
this app adds hangs off it rather than widening that table, because the
homepage and the events page both query it: an unapplied migration here can
only break the new pages, never the front door.

The path an attendee takes:

1. **Register** on the site — a member from their account, a guest with a name
   and an email. Free events confirm at once; paid ones go through Paystack and
   confirm when the payment does.
2. **Attend.** Confirmed registrants are sent the joining link. During the
   session the facilitator announces an attendance code.
3. **Earn it**, in the way the event's category (EventType) sets. A webinar is
   earned with the post-webinar survey — the code, plus a short feedback and
   reflection form — which opens when the webinar ends and closes 48 hours
   later for good. Workshops and special programmes are earned by attendance
   the organisers record. Other types keep an activity the organisers open.
4. **Receive the certificate**, with an id anyone can verify, a badge on their
   dashboard and a link that adds it to their LinkedIn profile.
"""

import datetime
import secrets
import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.signing import BadSignature, Signer
from django.core.validators import MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from membership.models import CertificateSignatory, Events

TOKEN_SALT = 'events.registration'
MAX_CODE_ATTEMPTS = 8

# Created with every new event, so an admin starts from a sensible activity and
# edits it rather than facing an empty form. Each is (prompt, kind, required).
DEFAULT_QUESTIONS = [
    ('How useful was this session for your teaching?', 'rating', True),
    ('What is the most important idea you are taking away from the session?', 'long_text', True),
    ('How will you apply it in your classroom in the next month?', 'long_text', True),
]


def _readable_code(prefix):
    """PREFIX-YYYY-XXXXXX — short enough to read out, long enough not to guess."""
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    tail = ''.join(secrets.choice(alphabet) for _ in range(6))
    return f'{prefix}-{timezone.localdate().year}-{tail}'


def new_attendance_code():
    """Short enough to read out twice in a webinar, with no look-alike characters."""
    return ''.join(secrets.choice('ABCDEFGHJKMNPQRSTUVWXYZ23456789') for _ in range(6))


class CertificateTemplate(models.Model):
    """A certificate design shared by many events, usually one per event type.

    An event's certificate is drawn from the first of: artwork uploaded on the
    event itself, the template chosen on the event, its event type's template,
    and finally the standard ELTAN design.
    """

    name = models.CharField(max_length=120, unique=True)
    artwork = models.FileField(
        upload_to='event_certificate_templates/', blank=True,
        help_text=(
            'Optional: a single-page PDF of the certificate artwork with the name left blank. '
            'Leave empty to use the standard ELTAN design with the signatories below.'
        ),
    )
    statement = models.CharField(
        max_length=160, default='attended and took part in',
        help_text='The line between the name and the event title on the standard design.',
    )
    signatories = models.ManyToManyField(
        CertificateSignatory, blank=True, related_name='event_certificate_templates',
        help_text='Who signs, in order, on the standard design. Leave empty to use the active signatories.',
    )
    name_x = models.FloatField(default=0.5, help_text='With artwork: horizontal centre of the name, as a fraction of page width.')
    name_baseline = models.FloatField(default=0.47, help_text='With artwork: baseline of the name, as a fraction of page height from the top.')
    name_max_width = models.FloatField(default=0.55, help_text='With artwork: widest the name may run, as a fraction of page width.')
    name_font_size = models.FloatField(default=30, help_text='With artwork: point size of the name on an A4 landscape page.')

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


BADGE_COLOURS = [
    ('orange', 'ELTAN orange'), ('teal', 'Teal'), ('indigo', 'Indigo'),
    ('rose', 'Rose'), ('emerald', 'Emerald'), ('plum', 'Plum'), ('slate', 'Slate'),
]

# Names the React pages know (frontend/src/lib/categories.js).
CATEGORY_ICONS = [
    ('screen', 'Screen (webinars)'), ('tools', 'Tools (workshops)'), ('sparkles', 'Sparkles (special programmes)'),
    ('presentation', 'Presentation (seminars)'), ('graduation', 'Graduation cap (trainings)'),
    ('people', 'People (conferences)'), ('calendar', 'Calendar (anything else)'),
]

EVENT_MODES = [('online', 'Online'), ('in_person', 'In person'), ('hybrid', 'Hybrid')]


class EventType(models.Model):
    """An event category: Webinar, Workshop, Special Programme… — the list admins can edit.

    A category is more than a label. It decides how the certificate and badge
    are earned, how the event looks on the site, and what a new event starts with.
    """

    BY_SURVEY = 'survey'
    BY_ATTENDANCE = 'attendance'
    EARNED_BY_CHOICES = [
        (BY_SURVEY, 'Completing the survey after the event'),
        (BY_ATTENDANCE, 'Attendance recorded by the organisers'),
    ]

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(
        'Offered for new events', default=True, help_text='Untick to retire a category without touching its past events.',
    )
    description = models.CharField(
        max_length=200, blank=True, help_text='One sentence on what this kind of event is. Shown to admins and visitors.',
    )
    icon = models.CharField(max_length=20, choices=CATEGORY_ICONS, default='calendar')
    earned_by = models.CharField(
        'Certificate and badge earned by', max_length=20, choices=EARNED_BY_CHOICES, default=BY_SURVEY,
    )
    survey_window_hours = models.PositiveSmallIntegerField(
        'Survey window (hours)', null=True, blank=True, validators=[MinValueValidator(1)],
        help_text=(
            'With a window, the survey opens by itself when the event ends and closes this many hours later. '
            'After that the certificate and badge can no longer be earned. '
            'Leave blank for organisers to open and close the survey by hand.'
        ),
    )
    default_mode = models.CharField(
        'Usual format', max_length=20, choices=EVENT_MODES, default='online', help_text='What a new event starts with.',
    )
    default_certificate_title = models.CharField(
        'Usual certificate title', max_length=120, default='Certificate of Participation',
        help_text='What a new event starts with.',
    )
    badge_colour = models.CharField(
        max_length=10, choices=BADGE_COLOURS, default='orange',
        help_text='The colour of the badge attendees of this type of event receive, unless it has its own artwork.',
    )
    badge_image = models.ImageField(
        'Badge artwork', upload_to='event_badges/', blank=True,
        help_text='Optional: a square image (PNG, at least 400 × 400) used as the badge for every event of this type.',
    )
    certificate_template = models.ForeignKey(
        CertificateTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='event_types',
        help_text='The certificate design used by events of this type, unless an event chooses its own.',
    )

    class Meta:
        ordering = ['order', 'name']
        verbose_name = 'Event category'
        verbose_name_plural = 'Event categories'

    def __str__(self):
        return self.name

    def clean(self):
        if self.survey_window_hours and self.earned_by != self.BY_SURVEY:
            raise ValidationError({'survey_window_hours': 'A survey window only applies when the survey earns the certificate.'})

    @property
    def has_survey_window(self):
        return self.earned_by == self.BY_SURVEY and bool(self.survey_window_hours)

    @property
    def how_it_is_earned(self):
        """The rule in a sentence, for admins."""
        if self.has_survey_window:
            return (f'A survey opens when the event ends and closes {self.survey_window_hours} hours later. '
                    'Completing it in time earns the certificate and badge; after that they are forfeited.')
        if self.earned_by == self.BY_ATTENDANCE:
            return 'Organisers check people in or mark attendance, then issue the certificates and badges.'
        return 'Organisers open an activity after the event; completing it earns the certificate and badge.'


class EventSetup(models.Model):
    """What an event needs beyond its listing: type, registration, activity, certificate."""

    ONLINE = 'online'
    IN_PERSON = 'in_person'
    HYBRID = 'hybrid'
    MODE_CHOICES = EVENT_MODES

    # Status is worked out from the dates and two switches, never stored, so it
    # cannot fall out of step with the clock.
    DRAFT = 'draft'
    UPCOMING = 'published'
    ONGOING = 'ongoing'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'
    STATUS_LABELS = {
        DRAFT: 'Draft', UPCOMING: 'Upcoming', ONGOING: 'Happening now',
        COMPLETED: 'Completed', CANCELLED: 'Cancelled',
    }

    event = models.OneToOneField(Events, on_delete=models.CASCADE, related_name='setup')

    # --- what kind of event ------------------------------------------------
    event_type = models.ForeignKey(
        EventType, on_delete=models.SET_NULL, null=True, blank=True, related_name='setups',
    )
    mode = models.CharField(max_length=20, choices=MODE_CHOICES, default=ONLINE)
    is_cancelled = models.BooleanField(
        'Event is cancelled', default=False,
        help_text='Closes registration and marks the event as cancelled on its page.',
    )
    cancellation_note = models.CharField(
        max_length=300, blank=True, help_text='Shown on the event page when it is cancelled.',
    )

    # --- registration ------------------------------------------------------
    accepts_registrations = models.BooleanField(
        'Take registrations on this site', default=False,
        help_text='Tick to register attendees here instead of through the external registration link.',
    )
    starts_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the session starts. Leave blank to use the event date.",
    )
    ends_at = models.DateTimeField(
        null=True, blank=True,
        help_text='When the session ends. Leave blank to use the end of the last event day.',
    )
    members_only = models.BooleanField(
        'Members only', default=False,
        help_text='Only ELTAN members with a current subscription may register.',
    )
    waitlist_enabled = models.BooleanField(
        'Waitlist when full', default=True,
        help_text='When the event is full, take further registrations onto a waitlist instead of refusing them.',
    )
    registration_closes_at = models.DateTimeField(
        null=True, blank=True,
        help_text='Leave blank to keep registration open until the event ends.',
    )
    member_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0'),
        help_text='Fee in naira for ELTAN members with a current subscription. 0 makes it free.',
    )
    guest_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('0'),
        help_text='Fee in naira for everyone else. 0 makes it free.',
    )
    join_link = models.URLField(
        blank=True,
        help_text='Zoom, Google Meet or similar. Shown only to confirmed registrants.',
    )
    joining_instructions = models.TextField(
        blank=True, help_text='Anything else registrants need: venue directions, meeting passcode, what to bring.',
    )

    # --- the post-event activity ------------------------------------------
    activity_is_open = models.BooleanField(
        'Post-event activity is open', default=False,
        help_text='Tick once the session is under way to let registrants submit the activity and receive certificates.',
    )
    activity_closes_at = models.DateTimeField(
        null=True, blank=True, help_text='Leave blank to keep the activity open until it is unticked.',
    )
    attendance_code = models.CharField(
        max_length=40, blank=True,
        help_text=(
            'A word or short code announced live during the session. Attendees must enter it '
            'to complete the activity. Not case-sensitive. Leave blank to not ask for one.'
        ),
    )
    activity_intro = models.TextField(
        blank=True, help_text='Shown above the activity questions.',
    )

    # --- the certificate --------------------------------------------------
    issues_certificates = models.BooleanField(
        default=True, help_text='Issue a certificate to everyone who completes the activity.',
    )
    certificate_title = models.CharField(max_length=120, default='Certificate of Participation')
    cpd_hours = models.DecimalField(
        'CPD hours', max_digits=5, decimal_places=1, null=True, blank=True,
        help_text='Continuing professional development hours, printed on the certificate.',
    )
    certificate_design = models.ForeignKey(
        CertificateTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='setups',
        help_text="Leave blank to use the event type's certificate template.",
    )
    certificate_template = models.FileField(
        'Artwork for this event only', upload_to='event_certificate_templates/', null=True, blank=True,
        help_text=(
            "Optional: a single-page PDF of the certificate artwork with the name left blank. "
            "Overrides any template. Leave empty to use the template or the standard ELTAN design."
        ),
    )
    certificate_name_x = models.FloatField(
        default=0.5, help_text="With uploaded artwork: horizontal centre of the name, as a fraction of page width.",
    )
    certificate_name_baseline = models.FloatField(
        default=0.47, help_text='With uploaded artwork: baseline of the name, as a fraction of page height from the top.',
    )
    certificate_name_max_width = models.FloatField(
        default=0.55, help_text='With uploaded artwork: widest the name may run, as a fraction of page width.',
    )
    certificate_name_font_size = models.FloatField(
        default=30, help_text='With uploaded artwork: point size of the name on an A4 landscape page.',
    )

    # --- the badge ----------------------------------------------------------
    # Everyone with a certificate also holds the event's badge, shown on their
    # dashboard and eProfile. Without artwork a badge is drawn in the event
    # type's colour with the event's month and year.
    badge_image = models.ImageField(
        'Badge artwork for this event', upload_to='event_badges/', blank=True,
        help_text="Optional: a square image (PNG, at least 400 × 400). Leave empty to use the event type's badge.",
    )
    badge_label = models.CharField(
        max_length=40, blank=True,
        help_text='Optional: a short name printed on the drawn badge, e.g. "Assessment". Leave blank to use the event type.',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Registration and certificate settings'
        verbose_name_plural = 'Registration and certificate settings'

    def __str__(self):
        return f'Setup for {self.event.event_title}'

    @property
    def title(self):
        return self.event.event_title

    # --- when things are open ---------------------------------------------

    @property
    def start(self):
        if self.starts_at:
            return self.starts_at
        return timezone.make_aware(
            datetime.datetime.combine(self.event.event_date, datetime.time.min)
        )

    @property
    def end(self):
        if self.ends_at:
            return self.ends_at
        last_day = self.event.event_end_date or self.event.event_date
        return timezone.make_aware(
            datetime.datetime.combine(last_day, datetime.time.max)
        )

    def status(self, now=None):
        now = now or timezone.now()
        if not self.event.is_published:
            return self.DRAFT
        if self.is_cancelled:
            return self.CANCELLED
        if now > self.end:
            return self.COMPLETED
        if now >= self.start:
            return self.ONGOING
        return self.UPCOMING

    @property
    def status_label(self):
        return self.STATUS_LABELS[self.status()]

    @property
    def template(self):
        """The CertificateTemplate this event's certificates use, if any."""
        if self.certificate_design_id:
            return self.certificate_design
        if self.event_type_id:
            return self.event_type.certificate_template
        return None

    @property
    def is_free(self):
        return not self.member_fee and not self.guest_fee

    def fee_for(self, is_member):
        return self.member_fee if is_member else self.guest_fee

    @property
    def confirmed_count(self):
        return self.event.registrations.filter(status=EventRegistration.CONFIRMED).count()

    @property
    def is_full(self):
        capacity = self.event.capacity
        return bool(capacity) and self.confirmed_count >= capacity

    @property
    def open_places(self):
        """Places left, or None when there is no capacity limit."""
        capacity = self.event.capacity
        if not capacity:
            return None
        return max(capacity - self.confirmed_count, 0)

    @property
    def is_waitlisting(self):
        """Full, but still taking names for the waitlist."""
        return self.is_full and self.waitlist_enabled

    def registration_closed_reason(self, now=None):
        """Why registration is closed right now, or '' when it is open."""
        now = now or timezone.now()
        if not self.accepts_registrations:
            return 'Registration for this event is not taken on this site.'
        if self.is_cancelled:
            return 'This event has been cancelled.'
        if self.registration_closes_at and now > self.registration_closes_at:
            return 'Registration for this event has closed.'
        if now > self.end:
            return 'This event has ended.'
        if self.is_full and not self.waitlist_enabled:
            return 'This event is fully booked.'
        return ''

    @property
    def registration_is_open(self):
        return not self.registration_closed_reason()

    # A category with a survey window runs on the clock alone: the two activity
    # fields above are for the other categories and are ignored here, so the
    # window can be neither opened early nor held open.

    @property
    def has_survey_window(self):
        return bool(self.event_type_id and self.event_type.has_survey_window)

    @property
    def earned_by_attendance(self):
        return bool(self.event_type_id and self.event_type.earned_by == EventType.BY_ATTENDANCE)

    @property
    def activity_name(self):
        if self.has_survey_window:
            return f'Post-{self.event_type.name.lower()} survey'
        return 'Feedback form' if self.earned_by_attendance else 'Post-event activity'

    @property
    def activity_opens_at(self):
        """When the survey opens by itself, or None when organisers open it."""
        return self.end if self.has_survey_window else None

    @property
    def activity_deadline(self):
        """The last moment the survey is accepted, or None when there is no limit."""
        if self.has_survey_window:
            return self.end + datetime.timedelta(hours=self.event_type.survey_window_hours)
        return self.activity_closes_at

    @property
    def activity_available(self):
        now = timezone.now()
        if self.has_survey_window:
            return not self.is_cancelled and self.end <= now <= self.activity_deadline
        return self.activity_is_open and (not self.activity_closes_at or now <= self.activity_closes_at)

    @property
    def activity_missed(self):
        """The survey window has closed for good."""
        return self.has_survey_window and timezone.now() > self.activity_deadline

    def code_matches(self, entered):
        if not self.attendance_code:
            return True
        return (entered or '').strip().casefold() == self.attendance_code.strip().casefold()

    def save(self, *args, **kwargs):
        creating = self.pk is None
        super().save(*args, **kwargs)
        if creating and not self.event.questions.exists():
            EventQuestion.objects.bulk_create([
                EventQuestion(event=self.event, prompt=prompt, kind=kind, required=required, order=index)
                for index, (prompt, kind, required) in enumerate(DEFAULT_QUESTIONS)
            ])


class EventQuestion(models.Model):
    """One question on an event's post-event activity."""

    SHORT_TEXT = 'text'
    LONG_TEXT = 'long_text'
    RATING = 'rating'
    CHOICE = 'choice'
    KIND_CHOICES = [
        (SHORT_TEXT, 'Short answer'),
        (LONG_TEXT, 'Paragraph'),
        (RATING, 'Rating, 1 to 5'),
        (CHOICE, 'Multiple choice'),
    ]

    event = models.ForeignKey(Events, on_delete=models.CASCADE, related_name='questions')
    prompt = models.CharField(max_length=300)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=LONG_TEXT)
    choices = models.TextField(blank=True, help_text='Multiple choice only: one option per line.')
    required = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'pk']

    def __str__(self):
        return self.prompt

    @property
    def choice_list(self):
        return [line.strip() for line in self.choices.splitlines() if line.strip()]


class EventSpeaker(models.Model):
    event = models.ForeignKey(Events, on_delete=models.CASCADE, related_name='speakers')
    name = models.CharField(max_length=150)
    role = models.CharField(
        max_length=200, blank=True, help_text='e.g. "Senior Lecturer, University of Ibadan" or "Facilitator".',
    )
    photo = models.ImageField(upload_to='event_speakers/', blank=True)
    bio = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'pk']

    def __str__(self):
        return self.name


class EventRegistration(models.Model):
    """One person's place at an event, member or guest."""

    PENDING = 'pending'
    CONFIRMED = 'confirmed'
    WAITLISTED = 'waitlisted'
    CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (PENDING, 'Awaiting payment'),
        (CONFIRMED, 'Confirmed'),
        (WAITLISTED, 'On the waitlist'),
        (CANCELLED, 'Cancelled'),
    ]

    SELF_CHECK_IN = 'self'
    STAFF = 'staff'
    DOOR = 'door'
    ATTENDANCE_METHODS = [
        (SELF_CHECK_IN, 'Attendance code (post-event activity)'),
        (STAFF, 'Marked by staff'),
        (DOOR, 'Checked in with ticket ID'),
    ]

    event = models.ForeignKey(Events, on_delete=models.CASCADE, related_name='registrations')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='event_registrations',
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    is_member = models.BooleanField(default=False, help_text='Registered at the member rate.')

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING, db_index=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0'))
    payment_reference = models.CharField(max_length=60, unique=True, editable=False)
    paystack_reference = models.CharField(max_length=100, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    ticket_id = models.CharField(max_length=30, unique=True, null=True, blank=True, editable=False)

    confirmation_sent_at = models.DateTimeField(null=True, blank=True)
    confirmation_error = models.CharField(max_length=500, blank=True)
    # Wrong attendance codes entered. Capped so the code cannot be guessed by
    # someone who registered but did not attend; staff can reset it.
    failed_code_attempts = models.PositiveSmallIntegerField(default=0)
    waitlisted_at = models.DateTimeField(null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    survey_invited_at = models.DateTimeField(null=True, blank=True)

    # Attendance: a certificate is only ever issued against this.
    attended_at = models.DateTimeField(null=True, blank=True)
    attendance_method = models.CharField(max_length=10, choices=ATTENDANCE_METHODS, blank=True)
    attendance_marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['event', 'email'], name='one_registration_per_email'),
        ]

    def __str__(self):
        return f'{self.full_name} — {self.event.event_title}'

    def save(self, *args, **kwargs):
        self.email = (self.email or '').strip().lower()
        if not self.payment_reference:
            self.payment_reference = f'EVT-{uuid.uuid4().hex}'
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()

    @property
    def is_confirmed(self):
        return self.status == self.CONFIRMED

    @property
    def attended(self):
        return self.attended_at is not None

    @property
    def can_cancel(self):
        """What attendees may cancel themselves. Paid places go through ELTAN, for refunds."""
        if self.status in (self.PENDING, self.WAITLISTED):
            return True
        return self.status == self.CONFIRMED and not self.amount and not hasattr(self, 'certificate')

    def confirm(self, paystack_reference=''):
        """Confirm the place and issue a ticket. Returns True only for the call that did it.

        A Paystack payment is reported twice — the browser's return and the
        webhook — often within the same second. The update is conditional on
        the row still being pending, so exactly one of them confirms it and only
        that one goes on to send the confirmation email.
        """
        now = timezone.now()
        fields = {'status': self.CONFIRMED, 'confirmed_at': now}
        if paystack_reference:
            fields.update(paystack_reference=paystack_reference, paid_at=now)
        updated = EventRegistration.objects.filter(pk=self.pk, status=self.PENDING).update(**fields)
        self.refresh_from_db()
        if updated and not self.ticket_id:
            while True:
                candidate = _readable_code('EVT')
                if not EventRegistration.objects.filter(ticket_id=candidate).exists():
                    break
            EventRegistration.objects.filter(pk=self.pk).update(ticket_id=candidate)
            self.ticket_id = candidate
        return bool(updated)

    # --- the attendee's own link -------------------------------------------

    @property
    def token(self):
        """A link credential: the registration page opens for whoever holds it.

        Guests have no account, so their emailed link has to be the way back in.
        It is signed, not stored, and does not expire — it is their ticket.
        """
        return Signer(salt=TOKEN_SALT).sign(str(self.pk))

    @classmethod
    def from_token(cls, token):
        try:
            pk = Signer(salt=TOKEN_SALT).unsign(token)
        except BadSignature:
            return None
        return cls.objects.select_related('event', 'event__setup').filter(pk=pk).first()

    def get_absolute_url(self):
        return reverse('events:registration', args=[self.token])

    @property
    def has_completed_activity(self):
        return hasattr(self, 'response')


class EventResponse(models.Model):
    """A completed post-event activity — the record behind a certificate."""

    registration = models.OneToOneField(EventRegistration, on_delete=models.CASCADE, related_name='response')
    submitted_at = models.DateTimeField(auto_now_add=True)
    code_entered = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self):
        return f'Activity by {self.registration.full_name}'


class EventAnswer(models.Model):
    response = models.ForeignKey(EventResponse, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(EventQuestion, on_delete=models.SET_NULL, null=True, blank=True)
    # The question as it was asked, so an answer still reads correctly after
    # the question is reworded or deleted.
    prompt = models.CharField(max_length=300)
    answer = models.TextField(blank=True)

    class Meta:
        ordering = ['pk']


class EventCertificate(models.Model):
    """A certificate earned by completing an event's activity."""

    registration = models.OneToOneField(EventRegistration, on_delete=models.CASCADE, related_name='certificate')
    certificate_id = models.CharField(max_length=40, unique=True, editable=False)
    # Snapshotted, so what verification reports always matches what was printed.
    participant_name = models.CharField(max_length=255)
    event_title = models.CharField(max_length=255)
    certificate_title = models.CharField(max_length=120)
    cpd_hours = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    download_count = models.PositiveIntegerField(default=0)
    last_downloaded_at = models.DateTimeField(null=True, blank=True)
    is_revoked = models.BooleanField(
        default=False, help_text='Tick to withdraw the certificate. Verification will report it as revoked.',
    )
    revoked_reason = models.CharField(max_length=300, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    emailed_at = models.DateTimeField(null=True, blank=True)
    email_error = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ['-issued_at']

    def __str__(self):
        return f'{self.certificate_id} — {self.participant_name}'

    def save(self, *args, **kwargs):
        if not self.certificate_id:
            while True:
                candidate = _readable_code('ELTAN-EVT')
                if not EventCertificate.objects.filter(certificate_id=candidate).exists():
                    break
            self.certificate_id = candidate
        super().save(*args, **kwargs)

    @property
    def event(self):
        return self.registration.event

    def record_download(self):
        EventCertificate.objects.filter(pk=self.pk).update(
            download_count=models.F('download_count') + 1, last_downloaded_at=timezone.now(),
        )

    def get_verify_url(self):
        return reverse('events:verify_certificate', args=[self.certificate_id])

    def get_badge_url(self):
        return reverse('events:badge', args=[self.certificate_id])


class CertificateLog(models.Model):
    """Every revoke, restore and reissue, with who did it and why."""

    ISSUED = 'issued'
    REVOKED = 'revoked'
    RESTORED = 'restored'
    REISSUED = 'reissued'
    ACTION_CHOICES = [
        (ISSUED, 'Issued'), (REVOKED, 'Revoked'), (RESTORED, 'Restored'), (REISSUED, 'Reissued'),
    ]

    certificate = models.ForeignKey(EventCertificate, on_delete=models.CASCADE, related_name='log')
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    reason = models.CharField(max_length=300, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-at', '-pk']

    def __str__(self):
        return f'{self.get_action_display()} {self.certificate.certificate_id}'


AWARD_TOKEN_SALT = 'events.award'


class Award(models.Model):
    """A certificate ELTAN gives for something other than one event.

    Two kinds. The **Yearly Professional Certificate** is earned, not given: it
    is issued by itself to anyone holding the set number of webinar badges from
    one calendar year, and there is one of these awards per year, created the
    first time someone qualifies (or ahead of time by an admin who wants to set
    its wording). A **special award** is given by an admin to the people they
    choose — outstanding service, a competition, a role well done.
    """

    PROFESSIONAL = 'professional'
    SPECIAL = 'special'
    KIND_CHOICES = [(PROFESSIONAL, 'Yearly Professional Certificate'), (SPECIAL, 'Special award')]

    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=SPECIAL)
    title = models.CharField(
        max_length=120, help_text='Printed as the certificate heading, e.g. "Award for Outstanding Service".',
    )
    year = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text='Yearly Professional Certificate: the year whose webinars count. Special awards: optional.',
    )
    required_badges = models.PositiveSmallIntegerField(
        'Webinar badges required', default=9,
        help_text='Yearly Professional Certificate only: webinar badges from the year needed to earn it.',
    )
    statement = models.CharField(
        max_length=200, blank=True,
        help_text='The line under the name. Leave blank for the standard wording.',
    )
    description = models.TextField(
        blank=True, help_text='Shown on the award page, e.g. what it recognises.',
    )
    cpd_hours = models.DecimalField(
        'CPD hours', max_digits=5, decimal_places=1, null=True, blank=True,
        help_text='Special awards only. The yearly certificate adds up the hours of the webinars behind it.',
    )
    certificate_design = models.ForeignKey(
        CertificateTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='awards',
        help_text='Artwork and signatories. Leave blank for the standard ELTAN design.',
    )
    badge_image = models.ImageField(
        'Badge artwork', upload_to='event_badges/', blank=True,
        help_text='Optional: a square image (PNG, at least 400 × 400). Leave empty for the gold ELTAN seal.',
    )
    badge_label = models.CharField(
        max_length=40, blank=True, help_text='Optional: a short name printed on the drawn badge, e.g. "Service".',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Yearly Professional Certificate: untick to stop issuing it automatically for this year.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-year', 'kind', 'title']
        constraints = [
            models.UniqueConstraint(fields=['kind', 'year'], condition=models.Q(kind='professional'),
                                    name='one_professional_award_per_year'),
        ]

    def __str__(self):
        return f'{self.title} {self.year}' if self.year and self.kind == self.PROFESSIONAL else self.title

    @property
    def is_professional(self):
        return self.kind == self.PROFESSIONAL

    @classmethod
    def professional_for(cls, year):
        award, _ = cls.objects.get_or_create(
            kind=cls.PROFESSIONAL, year=year,
            defaults={'title': 'Yearly Professional Certificate', 'badge_label': 'Professional'},
        )
        return award


class AwardCertificate(models.Model):
    """One person's award, with its own verifiable id. Snapshotted like event certificates."""

    award = models.ForeignKey(Award, on_delete=models.PROTECT, related_name='certificates')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='award_certificates',
        help_text='The member it is for. Or leave blank and give a name and email.',
    )
    recipient_name = models.CharField(max_length=255, blank=True, help_text="Leave blank to use the member's name.")
    email = models.EmailField(blank=True, help_text="Leave blank to use the member's email.")
    citation = models.CharField(
        max_length=300, blank=True,
        help_text='Special awards: what it is for, printed on the certificate, e.g. "for coordinating the Kano chapter, 2024–2026".',
    )
    certificate_id = models.CharField(max_length=40, unique=True, editable=False)
    # Snapshotted, so verification always reports what was printed.
    certificate_title = models.CharField(max_length=120, editable=False)
    statement = models.CharField(max_length=200, editable=False)
    subject = models.CharField(max_length=300, editable=False)
    cpd_hours = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True, editable=False)
    webinar_count = models.PositiveSmallIntegerField(null=True, blank=True, editable=False)
    issued_at = models.DateTimeField(auto_now_add=True)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    download_count = models.PositiveIntegerField(default=0, editable=False)
    is_revoked = models.BooleanField(default=False, help_text='Tick to withdraw it. Verification will report it as revoked.')
    revoked_reason = models.CharField(max_length=300, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True, editable=False)
    emailed_at = models.DateTimeField(null=True, blank=True, editable=False)
    email_error = models.CharField(max_length=500, blank=True, editable=False)

    class Meta:
        ordering = ['-issued_at']
        constraints = [models.UniqueConstraint(fields=['award', 'email'], name='one_award_per_email')]

    def __str__(self):
        return f'{self.certificate_id} — {self.participant_name}'

    @property
    def participant_name(self):
        return self.recipient_name

    @property
    def event_title(self):
        """What the PDF metadata and LinkedIn call the subject."""
        return self.subject

    def save(self, *args, **kwargs):
        if self.user_id:
            self.recipient_name = self.recipient_name or self.user.get_full_name() or self.user.email
            self.email = self.email or self.user.email
        self.email = (self.email or '').strip().lower()
        if not self.certificate_title:
            self.certificate_title = self.award.title
        if not self.statement:
            self.statement = self.award.statement or (
                'has completed the ELTAN professional development programme, attending' if self.award.is_professional
                else 'is presented with this award'
            )
        if not self.subject:
            self.subject = self.citation or (str(self.award.year) if self.award.year else '')
        if self.cpd_hours is None and not self.award.is_professional:
            self.cpd_hours = self.award.cpd_hours
        if not self.certificate_id:
            prefix = 'ELTAN-PRO' if self.award.is_professional else 'ELTAN-AWD'
            while True:
                candidate = _readable_code(prefix)
                if not AwardCertificate.objects.filter(certificate_id=candidate).exists():
                    break
            self.certificate_id = candidate
        super().save(*args, **kwargs)

    @property
    def token(self):
        """The download link's credential, as for event registrations: the recipient may have no account."""
        return Signer(salt=AWARD_TOKEN_SALT).sign(str(self.pk))

    @classmethod
    def from_token(cls, token):
        try:
            pk = Signer(salt=AWARD_TOKEN_SALT).unsign(token)
        except BadSignature:
            return None
        return cls.objects.select_related('award').filter(pk=pk).first()

    def get_download_url(self):
        return reverse('events:download_award', args=[self.token])

    def get_badge_url(self):
        return reverse('events:badge', args=[self.certificate_id])

    def get_verify_url(self):
        return reverse('events:verify_certificate', args=[self.certificate_id])
