from django import forms
from django.core.validators import FileExtensionValidator

from .models import (
    IMAGE_EXTENSIONS,
    MAX_IMAGE_BYTES,
    STATE_CHOICES,
    TEACHING_LEVELS,
    Experience,
    Profile,
    Qualification,
    Report,
    validate_username,
    validate_web_link,
)

VISIBILITY_FIELDS = [
    ('institution_visibility', 'School or institution'),
    ('state_visibility', 'State'),
    ('bio_visibility', 'About'),
    ('teaching_visibility', 'Teaching levels'),
    ('specializations_visibility', 'Specializations'),
    ('qualifications_visibility', 'Qualifications'),
    ('experience_visibility', 'Experience'),
    ('certificates_visibility', 'ELTAN certificates'),
    ('connections_visibility', 'Connections'),
    ('updates_visibility', 'Updates'),
    ('email_visibility', 'Email address'),
    ('phone_visibility', 'Phone number'),
]


VISIBILITY_GROUPS = [
    ('About you', 'person', ['institution', 'state', 'bio', 'teaching', 'specializations']),
    ('Career', 'work', ['experience', 'qualifications', 'certificates']),
    ('Network', 'group', ['connections', 'updates']),
    ('Contact details', 'contact_mail', ['email', 'phone']),
]

PLACEHOLDERS = {
    'headline': 'e.g. English teacher · Phonics and early literacy',
    'institution': 'e.g. Government Secondary School, Kaduna',
    'bio': 'Who you teach, what you care about, what you are working on…',
    'specializations': 'Literature, Phonics, ESP, Assessment',
    'phone': '080…',
    'title': 'e.g. English teacher',
    'organization': 'School, college or university',
    'description': 'What you did, in a sentence or two (optional)',
}


def _placeholders(form):
    for name, text in PLACEHOLDERS.items():
        if name in form.fields:
            form.fields[name].widget.attrs.setdefault('placeholder', text)


def check_image(upload):
    """Type and size, before anything is stored (NFR: uploads checked for type and size)."""
    if not upload or not hasattr(upload, 'size'):
        return upload
    FileExtensionValidator(IMAGE_EXTENSIONS)(upload)
    if upload.size > MAX_IMAGE_BYTES:
        raise forms.ValidationError('The image is larger than 5 MB. Please choose a smaller one.')
    from PIL import Image

    try:
        Image.open(upload).verify()
    except Exception:                                    # noqa: BLE001
        raise forms.ValidationError('That file is not an image we can read. Use a JPEG, PNG or WebP.')
    upload.seek(0)
    return upload


class ProfileForm(forms.ModelForm):
    teaching_levels = forms.MultipleChoiceField(
        choices=TEACHING_LEVELS, required=False, widget=forms.CheckboxSelectMultiple, label='Levels you teach',
    )
    state = forms.ChoiceField(choices=[('', 'Choose a state')] + STATE_CHOICES, required=False)

    class Meta:
        model = Profile
        fields = ['username', 'photo', 'cover', 'headline', 'institution', 'state', 'bio',
                  'teaching_levels', 'specializations', 'phone'] + [name for name, _ in VISIBILITY_FIELDS]
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 5}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
            'cover': forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
        }
        help_texts = {'phone': 'Only shown if you choose to below. Private by default.'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial['teaching_levels'] = self.instance.teaching_level_list
        for name, label in VISIBILITY_FIELDS:
            self.fields[name].label = label
        _placeholders(self)
        # clean_username explains the rule in plain words; Django's slug check
        # would otherwise answer first with "Enter a valid 'slug'…".
        self.fields['username'].validators = []

    def clean_username(self):
        value = (self.cleaned_data.get('username') or '').strip().lower()
        validate_username(value)
        if Profile.objects.filter(username=value).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('That address is taken. Please choose another.')
        return value

    def clean_photo(self):
        return check_image(self.cleaned_data.get('photo'))

    def clean_cover(self):
        return check_image(self.cleaned_data.get('cover'))

    def clean_teaching_levels(self):
        return ','.join(self.cleaned_data.get('teaching_levels') or [])

    def clean_specializations(self):
        items = [item.strip() for item in (self.cleaned_data.get('specializations') or '').split(',')]
        return ', '.join(dict.fromkeys(item for item in items if item))[:300]

    @property
    def visibility_fields(self):
        return [self[name] for name, _ in VISIBILITY_FIELDS]

    @property
    def visibility_groups(self):
        """The privacy settings in the groups the edit page shows them in."""
        return [
            (title, icon, [self[f'{name}_visibility'] for name in names])
            for title, icon, names in VISIBILITY_GROUPS
        ]


class QualificationForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['title'].widget.attrs['placeholder'] = 'e.g. B.A. (Ed) English, PGDE, CELTA'
        self.fields['organization'].widget.attrs['placeholder'] = 'University or awarding body'
        _placeholders(self)

    class Meta:
        model = Qualification
        fields = ['title', 'organization', 'start_year', 'end_year', 'description']
        widgets = {'description': forms.Textarea(attrs={'rows': 2})}

    def clean(self):
        data = super().clean()
        start, end = data.get('start_year'), data.get('end_year')
        if start and end and end < start:
            self.add_error('end_year', 'The end year is before the start year.')
        return data


class ExperienceForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _placeholders(self)

    class Meta:
        model = Experience
        fields = ['title', 'organization', 'start_year', 'end_year', 'description']
        widgets = {'description': forms.Textarea(attrs={'rows': 2})}

    def clean(self):
        data = super().clean()
        start, end = data.get('start_year'), data.get('end_year')
        if start and end and end < start:
            self.add_error('end_year', 'The end year is before the start year.')
        return data


QualificationFormSet = forms.inlineformset_factory(
    Profile, Qualification, form=QualificationForm, extra=1, can_delete=True, max_num=20,
)
ExperienceFormSet = forms.inlineformset_factory(
    Profile, Experience, form=ExperienceForm, extra=1, can_delete=True, max_num=30,
)


class UpdateForm(forms.Form):
    text = forms.CharField(
        max_length=2000, widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Share an idea, an achievement or a resource…'}),
        label='Post an update',
    )
    image = forms.ImageField(required=False, widget=forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}))
    link = forms.URLField(required=False, max_length=500, validators=[validate_web_link], assume_scheme='https')

    def clean_image(self):
        return check_image(self.cleaned_data.get('image'))


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ['reason', 'details']
        widgets = {'reason': forms.RadioSelect, 'details': forms.Textarea(attrs={'rows': 3})}
        labels = {'details': 'Anything else we should know? (optional)'}


class DeletionRequestForm(forms.Form):
    reason = forms.CharField(
        required=False, max_length=1000, widget=forms.Textarea(attrs={'rows': 3}),
        label='Why are you leaving? (optional)',
    )
    confirm = forms.BooleanField(
        label='I understand ELTAN will delete my account, profile and membership records, '
              'except what the law requires it to keep.',
    )


class DirectoryFilterForm(forms.Form):
    q = forms.CharField(required=False, label='Name, institution or specialization')
    state = forms.ChoiceField(choices=[('', 'Any state')] + STATE_CHOICES, required=False)
    level = forms.ChoiceField(choices=[('', 'Any level')] + TEACHING_LEVELS, required=False, label='Teaches')
    specialization = forms.CharField(required=False)
