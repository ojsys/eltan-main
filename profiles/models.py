"""Public professional profiles and the network around them (PRD 2027, Feature 2).

A profile is a member's public page at /members/<username>/: who they are, where
they teach, what they have studied and done, and the ELTAN certificates they have
earned. Around it sit connections between members, short updates, and reports
that let members flag content for an admin.

Privacy is decided per field. Each section has a visibility of Public (anyone),
Members only (signed-in members with a current subscription) or Private (only
the member). Email and phone start Private. A profile is created unpublished:
nothing about a member is shown until they review it and publish it themselves.
"""

import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

PUBLIC = 'public'
MEMBERS = 'members'
PRIVATE = 'private'
VISIBILITY_CHOICES = [
    (PUBLIC, 'Public'),
    (MEMBERS, 'Members only'),
    (PRIVATE, 'Only me'),
]
# Who is looking, from least to most trusted.
VIEWER_PUBLIC = 0
VIEWER_MEMBER = 1
VIEWER_OWNER = 2
_REQUIRED_LEVEL = {PUBLIC: VIEWER_PUBLIC, MEMBERS: VIEWER_MEMBER, PRIVATE: VIEWER_OWNER}

TEACHING_LEVELS = [
    ('primary', 'Primary'),
    ('junior_secondary', 'Junior secondary'),
    ('senior_secondary', 'Senior secondary'),
    ('tertiary', 'College or university'),
    ('teacher_education', 'Teacher education'),
    ('adult', 'Adult and professional'),
]
TEACHING_LEVEL_LABELS = dict(TEACHING_LEVELS)

# Nigerian states, from the membership profile but without its "Select" placeholder.
STATE_CHOICES = [
    ('FC', 'Abuja (FCT)'), ('AB', 'Abia'), ('AD', 'Adamawa'), ('AK', 'Akwa Ibom'), ('AN', 'Anambra'),
    ('BA', 'Bauchi'), ('BY', 'Bayelsa'), ('BE', 'Benue'), ('BO', 'Borno'), ('CR', 'Cross River'),
    ('DE', 'Delta'), ('EB', 'Ebonyi'), ('ED', 'Edo'), ('EK', 'Ekiti'), ('EN', 'Enugu'), ('GO', 'Gombe'),
    ('IM', 'Imo'), ('JI', 'Jigawa'), ('KD', 'Kaduna'), ('KN', 'Kano'), ('KT', 'Katsina'), ('KE', 'Kebbi'),
    ('KO', 'Kogi'), ('KW', 'Kwara'), ('LA', 'Lagos'), ('NA', 'Nasarawa'), ('NI', 'Niger'), ('OG', 'Ogun'),
    ('ON', 'Ondo'), ('OS', 'Osun'), ('OY', 'Oyo'), ('PL', 'Plateau'), ('RI', 'Rivers'), ('SO', 'Sokoto'),
    ('TA', 'Taraba'), ('YO', 'Yobe'), ('ZA', 'Zamfara'),
]
STATE_LABELS = dict(STATE_CHOICES)

# Paths under /members/ that a username must not shadow.
RESERVED_USERNAMES = {
    'me', 'edit', 'feed', 'connections', 'notifications', 'report', 'search', 'settings', 'privacy',
    'updates', 'admin', 'api', 'new', 'directory', 'eltan', 'staff', 'support', 'help',
    'posts', 'comments', 'home', 'messages', 'blocked',
}
USERNAME_PATTERN = re.compile(r'^[a-z0-9](?:[a-z0-9-]{1,38}[a-z0-9])$')

IMAGE_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp']
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def validate_web_link(value):
    """http(s) only: a profile or update link must not be javascript:, ftp: or anything else."""
    URLValidator(schemes=['http', 'https'])(value)


class NetworkSettings(models.Model):
    """The switches the PRD leaves for ELTAN to decide. A single row."""

    publishing_requires_membership = models.BooleanField(
        'Only ELTAN members can publish a profile', default=True,
        help_text=(
            'On: only accounts that have paid for membership at least once can publish a profile '
            'and appear in the directory. Off: any registered account can.'
        ),
    )
    updates_need_approval = models.BooleanField(
        'Updates need approval', default=False,
        help_text='On: new updates are hidden until an admin approves them. Off: they appear at once and can be reported.',
    )
    daily_connection_requests = models.PositiveIntegerField(default=30)
    daily_updates = models.PositiveIntegerField(default=10)
    daily_reports = models.PositiveIntegerField(default=10)
    daily_comments = models.PositiveIntegerField(default=60)
    daily_new_conversations = models.PositiveIntegerField(
        default=20, help_text='New conversations a member may start in a day. Replies are not limited by this.',
    )
    daily_messages = models.PositiveIntegerField(default=300)

    class Meta:
        verbose_name = 'Network settings'
        verbose_name_plural = 'Network settings'

    def __str__(self):
        return 'Network settings'

    @classmethod
    def load(cls):
        return cls.objects.first() or cls.objects.create()


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile')
    username = models.SlugField(
        max_length=40, unique=True,
        help_text='Your profile address: /members/<username>/. Lowercase letters, numbers and hyphens.',
    )
    photo = models.ImageField(upload_to='profiles/photos/', blank=True)
    cover = models.ImageField('Cover image', upload_to='profiles/covers/', blank=True)
    headline = models.CharField(
        max_length=160, blank=True, help_text='e.g. "English teacher, Government Secondary School, Kaduna".',
    )
    institution = models.CharField('School or institution', max_length=200, blank=True)
    state = models.CharField(max_length=2, choices=STATE_CHOICES, blank=True)
    bio = models.TextField('About', max_length=2000, blank=True)
    teaching_levels = models.CharField(max_length=200, blank=True, help_text='Stored comma-separated.')
    specializations = models.CharField(
        max_length=300, blank=True,
        help_text='Comma-separated, e.g. "Literature, ESP, Phonics, Assessment".',
    )
    phone = models.CharField(max_length=30, blank=True)

    institution_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    state_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    bio_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    teaching_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    specializations_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    qualifications_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    experience_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    certificates_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    connections_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=MEMBERS)
    updates_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PUBLIC)
    email_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PRIVATE)
    phone_visibility = models.CharField(max_length=10, choices=VISIBILITY_CHOICES, default=PRIVATE)

    # Messaging: who may start a conversation, and whether to be emailed about new messages.
    MESSAGES_FROM_MEMBERS = 'members'
    MESSAGES_FROM_CONNECTIONS = 'connections'
    MESSAGE_PRIVACY_CHOICES = [
        (MESSAGES_FROM_MEMBERS, 'Any ELTAN member'),
        (MESSAGES_FROM_CONNECTIONS, 'Only my connections'),
    ]
    message_privacy = models.CharField(
        'Who can message me', max_length=12, choices=MESSAGE_PRIVACY_CHOICES, default=MESSAGES_FROM_MEMBERS,
    )
    message_emails = models.BooleanField('Email me about new messages', default=True)

    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    is_suspended = models.BooleanField(
        default=False, help_text='Hides the profile and its updates, and stops the member posting or connecting.',
    )
    suspended_reason = models.CharField(max_length=300, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['user__first_name', 'user__last_name']

    def __str__(self):
        return f'{self.full_name} (@{self.username})'

    # --- creation ----------------------------------------------------------

    @classmethod
    def for_user(cls, user):
        """The member's profile, created unpublished and pre-filled the first time it is needed."""
        existing = cls.objects.filter(user=user).first()
        if existing:
            return existing
        profile = cls(user=user, username=cls.unique_username(user))
        profile._prefill()
        profile.save()
        return profile

    @classmethod
    def unique_username(cls, user):
        base = slugify(f'{user.first_name} {user.last_name}')[:34].strip('-') or 'member'
        if len(base) < 3 or base in RESERVED_USERNAMES:
            base = f'{base}-eltan'.strip('-')
        candidate, n = base, 1
        while cls.objects.filter(username=candidate).exists():
            n += 1
            candidate = f'{base}-{n}'
        return candidate

    def _prefill(self):
        """Start from what the member already told ELTAN, so the form is not empty."""
        from membership.models import MemberProfile

        details = MemberProfile.objects.filter(user=self.user).first()
        if details:
            self.phone = details.phone_number or ''
            if details.state in STATE_LABELS:
                self.state = details.state
            if details.profile_pic:
                self.photo = details.profile_pic.name
        portfolio = getattr(self.user, 'portfolio', None)
        if portfolio:
            self.headline = portfolio.headline
            self.bio = portfolio.bio

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # The portfolio shows the same headline and bio; this is where they are edited now.
        from portfolio.models import PortfolioProfile

        PortfolioProfile.objects.filter(user=self.user).update(headline=self.headline, bio=self.bio)

    # --- display -------------------------------------------------------------

    @property
    def full_name(self):
        return f'{self.user.first_name} {self.user.last_name}'.strip() or self.username

    @property
    def initials(self):
        return ''.join(part[:1] for part in (self.user.first_name, self.user.last_name)).upper() or '?'

    @property
    def state_label(self):
        return STATE_LABELS.get(self.state, '')

    @property
    def teaching_level_list(self):
        return [code for code in self.teaching_levels.split(',') if code in TEACHING_LEVEL_LABELS]

    @property
    def teaching_level_labels(self):
        return [TEACHING_LEVEL_LABELS[code] for code in self.teaching_level_list]

    @property
    def specialization_list(self):
        return [item.strip() for item in self.specializations.split(',') if item.strip()]

    @property
    def is_visible(self):
        """Whether the public may see the profile at all."""
        return self.is_published and not self.is_suspended and self.user.is_active

    def get_absolute_url(self):
        return reverse('profiles:detail', args=[self.username])

    # --- visibility ----------------------------------------------------------

    def can_see(self, section, viewer_level):
        """Whether a viewer at `viewer_level` may see `section` (e.g. 'institution', 'email')."""
        visibility = getattr(self, f'{section}_visibility')
        return viewer_level >= _REQUIRED_LEVEL[visibility]

    def visible_sections(self, viewer_level):
        sections = ['institution', 'state', 'bio', 'teaching', 'specializations', 'qualifications',
                    'experience', 'certificates', 'connections', 'updates', 'email', 'phone']
        return {section: self.can_see(section, viewer_level) for section in sections}

    # --- completeness (PR-7) ------------------------------------------------

    COMPLETENESS_ITEMS = [
        ('photo', 'Add a profile photo'),
        ('headline', 'Write a headline'),
        ('institution', 'Add your school or institution'),
        ('state', 'Add your state'),
        ('bio', 'Write a short "About"'),
        ('teaching_levels', 'Choose the levels you teach'),
        ('specializations', 'List your specializations'),
        ('qualifications', 'Add a qualification'),
        ('experiences', 'Add your teaching experience'),
    ]

    def completeness(self):
        """(percent, [things still to do])."""
        missing = []
        for attribute, prompt in self.COMPLETENESS_ITEMS:
            value = getattr(self, attribute)
            if hasattr(value, 'exists'):
                value = value.exists()
            if not value:
                missing.append(prompt)
        done = len(self.COMPLETENESS_ITEMS) - len(missing)
        return round(done * 100 / len(self.COMPLETENESS_ITEMS)), missing

    # --- moderation ----------------------------------------------------------

    def suspend(self, reason):
        self.is_suspended = True
        self.suspended_reason = reason
        self.suspended_at = timezone.now()
        self.save(update_fields=['is_suspended', 'suspended_reason', 'suspended_at', 'updated_at'])


def validate_username(value):
    if not USERNAME_PATTERN.match(value or ''):
        raise ValidationError(
            'Use 3–40 lowercase letters, numbers and hyphens, starting and ending with a letter or number.'
        )
    if value in RESERVED_USERNAMES:
        raise ValidationError('That address is reserved. Please choose another.')


class Qualification(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='qualifications')
    title = models.CharField(max_length=200, help_text='e.g. "B.A. (Ed) English", "PGDE", "CELTA".')
    organization = models.CharField('Awarded by', max_length=200, blank=True)
    start_year = models.PositiveSmallIntegerField(null=True, blank=True)
    end_year = models.PositiveSmallIntegerField('Year completed', null=True, blank=True)
    description = models.TextField(max_length=1000, blank=True)

    class Meta:
        ordering = ['-end_year', '-start_year', 'pk']

    def __str__(self):
        return self.title


class Experience(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='experiences')
    title = models.CharField('Role', max_length=200, help_text='e.g. "English teacher", "Head of Department".')
    organization = models.CharField('School or organization', max_length=200)
    start_year = models.PositiveSmallIntegerField()
    end_year = models.PositiveSmallIntegerField(null=True, blank=True, help_text='Leave blank if you are still there.')
    description = models.TextField(max_length=1000, blank=True)

    class Meta:
        ordering = [models.F('end_year').desc(nulls_first=True), '-start_year', 'pk']

    def __str__(self):
        return f'{self.title}, {self.organization}'


class Connection(models.Model):
    PENDING = 'pending'
    ACCEPTED = 'accepted'
    DECLINED = 'declined'
    STATUS_CHOICES = [(PENDING, 'Pending'), (ACCEPTED, 'Accepted'), (DECLINED, 'Declined')]

    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='connections_sent')
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='connections_received',
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['requester', 'recipient'], name='one_connection_per_direction'),
            models.CheckConstraint(check=~models.Q(requester=models.F('recipient')), name='no_self_connection'),
        ]

    def __str__(self):
        return f'{self.requester} → {self.recipient} ({self.status})'

    @classmethod
    def between(cls, a, b):
        """The connection between two users, whichever of them asked, or None."""
        return cls.objects.filter(
            models.Q(requester=a, recipient=b) | models.Q(requester=b, recipient=a),
        ).first()

    @classmethod
    def connected_user_ids(cls, user):
        accepted = cls.objects.filter(
            models.Q(requester=user) | models.Q(recipient=user), status=cls.ACCEPTED,
        ).values_list('requester_id', 'recipient_id')
        return {other for pair in accepted for other in pair if other != user.pk}

    def other(self, user):
        return self.recipient if self.requester_id == user.pk else self.requester


class Update(models.Model):
    """A short post: an idea, an achievement, a resource."""

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile_updates')
    text = models.TextField(max_length=2000)
    image = models.ImageField(upload_to='profiles/updates/%Y/', blank=True)
    link = models.URLField(max_length=500, blank=True, validators=[validate_web_link])
    is_approved = models.BooleanField(default=True)
    is_hidden = models.BooleanField(default=False, help_text='Hidden by an admin.')
    hidden_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.author}: {self.text[:60]}'

    def get_absolute_url(self):
        return reverse('profiles:post', args=[self.pk])

    @property
    def link_domain(self):
        from urllib.parse import urlsplit
        return urlsplit(self.link).netloc.removeprefix('www.') if self.link else ''

    @classmethod
    def shown(cls):
        """Updates anyone may be shown: approved, not hidden, from a visible profile."""
        return cls.objects.filter(
            is_approved=True, is_hidden=False, author__is_active=True,
            author__profile__is_published=True, author__profile__is_suspended=False,
        )


class Reaction(models.Model):
    """One member's reaction to a post (PR-9). One per member per post; changing it replaces it."""

    LIKE = 'like'
    CELEBRATE = 'celebrate'
    INSIGHTFUL = 'insightful'
    SUPPORT = 'support'
    KIND_CHOICES = [
        (LIKE, 'Like'),
        (CELEBRATE, 'Celebrate'),
        (INSIGHTFUL, 'Insightful'),
        (SUPPORT, 'Support'),
    ]
    ICONS = {LIKE: 'thumb_up', CELEBRATE: 'celebration', INSIGHTFUL: 'lightbulb', SUPPORT: 'volunteer_activism'}

    update = models.ForeignKey(Update, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='post_reactions')
    kind = models.CharField(max_length=12, choices=KIND_CHOICES, default=LIKE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['update', 'user'], name='one_reaction_per_member')]

    def __str__(self):
        return f'{self.user} {self.kind} {self.update_id}'


def _author_is_visible(prefix=''):
    return models.Q(**{f'{prefix}author__is_active': True, f'{prefix}author__profile__is_published': True,
                       f'{prefix}author__profile__is_suspended': False})


class Comment(models.Model):
    """A comment on a post, or a reply to one (PR-9). Reported and hidden like posts.

    Threads are one level deep: a reply to a reply joins the same thread
    (`parent` is always its first comment) and `reply_to` says who it answers.
    """

    update = models.ForeignKey(Update, on_delete=models.CASCADE, related_name='comments')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='replies')
    reply_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name='+')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='post_comments')
    text = models.TextField(max_length=1000)
    is_hidden = models.BooleanField(default=False, help_text='Hidden by an admin.')
    hidden_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'{self.author}: {self.text[:60]}'

    @classmethod
    def shown(cls):
        """Comments anyone may be shown. A reply goes when the comment it is under does."""
        return cls.objects.filter(_author_is_visible(), is_hidden=False).filter(
            models.Q(parent__isnull=True) | (_author_is_visible('parent__') & models.Q(parent__is_hidden=False)))


class CommentReaction(models.Model):
    """One member's reaction to a comment or reply, like Reaction for posts."""

    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='comment_reactions')
    kind = models.CharField(max_length=12, choices=Reaction.KIND_CHOICES, default=Reaction.LIKE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['comment', 'user'], name='one_reaction_per_comment')]

    def __str__(self):
        return f'{self.user} {self.kind} comment {self.comment_id}'


class Report(models.Model):
    """A member flagging a profile, a post or a comment for an admin to look at."""

    SPAM = 'spam'
    HARASSMENT = 'harassment'
    INAPPROPRIATE = 'inappropriate'
    IMPERSONATION = 'impersonation'
    FALSE_INFORMATION = 'false_information'
    OTHER = 'other'
    REASON_CHOICES = [
        (SPAM, 'Spam or advertising'),
        (HARASSMENT, 'Harassment or abuse'),
        (INAPPROPRIATE, 'Inappropriate content'),
        (IMPERSONATION, 'Impersonation or fake account'),
        (FALSE_INFORMATION, 'False qualifications or information'),
        (OTHER, 'Something else'),
    ]
    OPEN = 'open'
    ACTIONED = 'actioned'
    DISMISSED = 'dismissed'
    STATUS_CHOICES = [(OPEN, 'Open'), (ACTIONED, 'Action taken'), (DISMISSED, 'Dismissed')]

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='reports_made',
    )
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, null=True, blank=True, related_name='reports')
    update = models.ForeignKey(Update, on_delete=models.CASCADE, null=True, blank=True, related_name='reports')
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, null=True, blank=True, related_name='reports')
    message = models.ForeignKey('Message', on_delete=models.CASCADE, null=True, blank=True, related_name='reports')
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    details = models.TextField(max_length=1000, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=OPEN, db_index=True)
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    handled_at = models.DateTimeField(null=True, blank=True)
    action_note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                check=models.Q(profile__isnull=False, update__isnull=True, comment__isnull=True, message__isnull=True)
                | models.Q(profile__isnull=True, update__isnull=False, comment__isnull=True, message__isnull=True)
                | models.Q(profile__isnull=True, update__isnull=True, comment__isnull=False, message__isnull=True)
                | models.Q(profile__isnull=True, update__isnull=True, comment__isnull=True, message__isnull=False),
                name='report_has_one_target_v2',
            ),
        ]

    def __str__(self):
        return f'{self.get_reason_display()} — {self.target}'

    @property
    def target(self):
        return self.profile or self.update or self.comment or self.message

    @property
    def target_profile(self):
        """The profile responsible: the one reported, or the update's author's."""
        if self.profile_id:
            return self.profile
        if self.message_id:
            return getattr(self.message.sender, 'profile', None)
        author = self.update.author if self.update_id else self.comment.author
        return getattr(author, 'profile', None)


class Notification(models.Model):
    CONNECTION_REQUEST = 'connection_request'
    CONNECTION_ACCEPTED = 'connection_accepted'
    REACTION = 'reaction'
    COMMENT = 'comment'
    REPLY = 'reply'
    COMMENT_REACTION = 'comment_reaction'
    KIND_CHOICES = [
        (CONNECTION_REQUEST, 'Connection request'),
        (CONNECTION_ACCEPTED, 'Connection accepted'),
        (REACTION, 'Reaction to your post'),
        (COMMENT, 'Comment on your post'),
        (REPLY, 'Reply to your comment'),
        (COMMENT_REACTION, 'Reaction to your comment'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    kind = models.CharField(max_length=30, choices=KIND_CHOICES)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='+',
    )
    message = models.CharField(max_length=300)
    url = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.message


class DeletionRequest(models.Model):
    """A member asking for their account and data to be erased (Nigeria Data Protection Act 2023)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='deletion_requests',
    )
    email = models.EmailField(help_text='Kept so the request can still be traced after the account is gone.')
    reason = models.TextField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=300, blank=True, help_text='What was done, for the record.')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Deletion request from {self.email}'


# --- messaging -----------------------------------------------------------------------

def message_storage():
    """Attachments live outside MEDIA_ROOT and are handed out only to the two people in the conversation."""
    from django.core.files.storage import FileSystemStorage

    root = getattr(settings, 'MESSAGES_PRIVATE_ROOT', settings.BASE_DIR / 'private_media' / 'messages')
    return FileSystemStorage(location=str(root))


class Conversation(models.Model):
    """A private conversation: two members (direct) or a named group.

    A direct conversation is one per pair, whoever wrote first: user_a is always
    the one with the lower id, so the pair has a single row. A group has no pair;
    who is in it is its Participant rows (left_at empty).
    """

    MAX_GROUP_SIZE = 20

    user_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    user_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    is_group = models.BooleanField(default=False)
    title = models.CharField(max_length=100, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )

    class Meta:
        ordering = ['-last_message_at']
        constraints = [
            models.UniqueConstraint(fields=['user_a', 'user_b'], condition=models.Q(is_group=False),
                                    name='one_direct_conversation_per_pair'),
            models.CheckConstraint(
                check=models.Q(is_group=True) | models.Q(user_a__lt=models.F('user_b')),
                name='direct_conversation_pair_ordered',
            ),
        ]

    def __str__(self):
        return f'Conversation {self.pk}'

    @staticmethod
    def ordered(a, b):
        return (a, b) if a.pk < b.pk else (b, a)

    @classmethod
    def between(cls, a, b):
        first, second = cls.ordered(a, b)
        return cls.objects.filter(is_group=False, user_a=first, user_b=second).first()

    def includes(self, user):
        """Whether `user` may open it: either of a pair, or anyone who is or was in the group."""
        if not self.is_group:
            return user.pk in (self.user_a_id, self.user_b_id)
        return self.participants.filter(user=user).exists()

    def is_active_member(self, user):
        if not self.is_group:
            return self.includes(user)
        return self.participants.filter(user=user, left_at__isnull=True).exists()

    def active_users(self):
        from django.contrib.auth import get_user_model

        if not self.is_group:
            return [self.user_a, self.user_b]
        return list(get_user_model().objects.filter(
            conversation_states__conversation=self, conversation_states__left_at__isnull=True,
        ).select_related('profile').order_by('first_name', 'last_name'))

    def other(self, user):
        """The other person in a direct conversation."""
        return self.user_b if user.pk == self.user_a_id else self.user_a


class Participant(models.Model):
    """One person's side of a conversation: what they have read, archived or cleared."""

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='participants')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='conversation_states')
    last_read_at = models.DateTimeField(null=True, blank=True)
    archived = models.BooleanField(default=False)
    # "Delete conversation" hides everything up to this moment, for this person only.
    cleared_at = models.DateTimeField(null=True, blank=True)
    # One email per unread stretch: set when emailed, and nothing more is sent until they read.
    emailed_at = models.DateTimeField(null=True, blank=True)
    # Groups: when they joined (they see messages from then on), left, and whether they manage it.
    joined_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)
    is_admin = models.BooleanField(default=False)
    # "is typing…": a short lease the composer renews while the person types.
    typing_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['conversation', 'user'], name='one_state_per_person')]


class Message(models.Model):
    TEXT = 'text'
    SYSTEM = 'system'   # "Ngozi added Tunde", "Ada left the group"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    kind = models.CharField(max_length=10, default=TEXT, choices=[(TEXT, 'Message'), (SYSTEM, 'Group update')])
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='messages_sent')
    body = models.TextField(max_length=4000, blank=True)
    attachment = models.FileField(storage=message_storage, upload_to='%Y/%m/', blank=True)
    attachment_name = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at', 'pk']

    def __str__(self):
        return f'Message {self.pk}'

    @property
    def is_deleted(self):
        return self.deleted_at is not None


class Block(models.Model):
    """Neither can message the other. The blocked person is not told."""

    blocker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blocks_made')
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blocks_received')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['blocker', 'blocked'], name='one_block_per_pair')]

    @classmethod
    def between(cls, a, b):
        return cls.objects.filter(models.Q(blocker=a, blocked=b) | models.Q(blocker=b, blocked=a)).exists()
