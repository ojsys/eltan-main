"""The parts of the site staff can edit from the desk, one entry each.

Only what the public site shows is here. Adding a kind of content is adding an
entry: the list, the form, ordering, showing and hiding all follow from it.
"""

from dataclasses import dataclass, field

from ckeditor.fields import RichTextField
from django import forms
from django.db import models
from django.forms import modelform_factory

from core.models import SiteSettings
from core.models_cms import FAQ, Feature, HeroSlide, HomePage, Partner, SocialLink, Testimonial
from frontend.forms import RichTextarea
from membership.models import ExcoMember, News, Newsletter, Resource, Sigs

# Names the home page can draw (frontend/src/lib/icons.js).
FEATURE_ICONS = [
    ('workspace_premium', 'Award'), ('verified', 'Verified badge'), ('event', 'Calendar'), ('school', 'Graduation cap'),
    ('menu_book', 'Open book'), ('library_books', 'Library'), ('groups', 'Group of people'), ('people', 'People'),
    ('forum', 'Conversation'), ('campaign', 'Megaphone'), ('work', 'Briefcase'), ('volunteer_activism', 'Helping hand'),
    ('co_present', 'Presentation'), ('lightbulb', 'Light bulb'), ('public', 'Globe'), ('emoji_events', 'Trophy'),
    ('star', 'Star'), ('search', 'Search'), ('download', 'Download'), ('location_on', 'Map pin'),
]


@dataclass(frozen=True)
class Content:
    slug: str
    model: type
    plural: str
    single: str
    about: str
    icon: str                                   # a name in frontend/src/lib/staffIcons.js
    fields: tuple
    title: str
    subtitle: str = ''
    image: str = ''
    live: str = ''                              # the switch that shows it on the site
    where: str = ''                             # the page it appears on
    ordering: tuple = ()
    search: tuple = ()
    labels: dict = field(default_factory=dict)
    help_texts: dict = field(default_factory=dict)
    choices: dict = field(default_factory=dict)     # a list to pick from, for a plain text field
    live_labels: tuple = ('On the site', 'Hidden')
    deletable: bool = True

    @property
    def ordered(self):
        """Staff arrange these by hand (django-ordered-model)."""
        return hasattr(self.model, 'swap') and hasattr(self.model, 'up')

    def queryset(self):
        return self.model._default_manager.order_by(*(self.ordering or self.model._meta.ordering))

    def form_class(self):
        base = build_form(self.model, self.fields, self.labels, self.help_texts)
        if not self.choices:
            return base
        choices = self.choices

        class Form(base):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                for name, options in choices.items():
                    current = getattr(self.instance, name, '')
                    known = [value for value, _ in options]
                    extra = [(current, f'{current} (current)')] if current and current not in known else []
                    old = self.fields[name]
                    self.fields[name] = forms.ChoiceField(
                        choices=[('', 'Choose one'), *options, *extra], required=old.required, label=old.label)

        return Form


def _formfield(db_field, **kwargs):
    if isinstance(db_field, RichTextField):
        return forms.CharField(
            label=kwargs.get('label') or db_field.verbose_name.capitalize(), required=not (db_field.blank or db_field.null),
            help_text=kwargs.get('help_text') or '', widget=RichTextarea())
    if isinstance(db_field, models.DateField) and not isinstance(db_field, models.DateTimeField):
        kwargs['widget'] = forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')
    if isinstance(db_field, models.ImageField):
        kwargs['widget'] = forms.ClearableFileInput(attrs={'accept': 'image/*'})
    if isinstance(db_field, models.TextField):
        kwargs['widget'] = forms.Textarea(attrs={'rows': 4})
    if isinstance(db_field, models.URLField):
        kwargs['assume_scheme'] = 'https'
    return db_field.formfield(**kwargs)


def build_form(model, fields, labels=None, help_texts=None):
    return modelform_factory(model, fields=fields, labels=labels or {}, help_texts=help_texts or {},
                             formfield_callback=_formfield)


LINK_HELP = 'A page on this site, like /events/, or a full web address.'

CONTENT = [
    Content(
        'news', News, 'News', 'story', 'Stories and announcements on the News page and home page.', 'news',
        ('headline', 'category', 'author', 'short_desc', 'content', 'featured_img', 'is_published', 'is_featured'),
        title='headline', subtitle='author', image='featured_img', live='is_published', where='/news/',
        ordering=('-date_added',), search=('headline', 'author', 'short_desc'),
        labels={'short_desc': 'Summary', 'content': 'Story', 'featured_img': 'Picture', 'is_published': 'Show on the site',
                'is_featured': 'Feature this story'},
        help_texts={'short_desc': 'A sentence or two, shown on the news card.'},
    ),
    Content(
        'slides', HeroSlide, 'Home page slides', 'slide', 'The large pictures at the top of the home page.', 'slides',
        ('image', 'title', 'subtitle', 'cta_text', 'cta_link', 'is_active'),
        title='title', subtitle='subtitle', image='image', live='is_active', where='/', search=('title', 'subtitle'),
        labels={'cta_text': 'Button text', 'cta_link': 'Button link', 'is_active': 'Show on the site'},
        help_texts={'cta_link': LINK_HELP},
    ),
    Content(
        'features', Feature, 'What we offer', 'item', 'The benefit cards on the home page. The first six are shown.', 'features',
        ('title', 'icon', 'description', 'link', 'image', 'is_active'),
        title='title', subtitle='description', image='image', live='is_active', where='/', search=('title', 'description'),
        labels={'is_active': 'Show on the site'}, help_texts={'link': LINK_HELP}, choices={'icon': FEATURE_ICONS},
    ),
    Content(
        'faqs', FAQ, 'FAQs', 'question', 'Questions and answers on the home page. The first six are shown.', 'faqs',
        ('question', 'answer', 'is_active'), title='question', live='is_active', where='/', search=('question', 'answer'),
        labels={'is_active': 'Show on the site'},
    ),
    Content(
        'partners', Partner, 'Partners', 'partner', 'Partner and sponsor logos on the home page.', 'partners',
        ('name', 'logo', 'website', 'is_active'), title='name', subtitle='website', image='logo', live='is_active',
        where='/', search=('name',), labels={'is_active': 'Show on the site'},
    ),
    Content(
        'testimonials', Testimonial, 'Testimonials', 'testimonial',
        'What members say. Shown when testimonials are switched on under Home page text.', 'testimonials',
        ('name', 'role', 'content', 'image', 'is_active'), title='name', subtitle='role', image='image', live='is_active',
        where='/', search=('name', 'content'), labels={'content': 'What they said', 'image': 'Photo', 'is_active': 'Show on the site'},
    ),
    Content(
        'leaders', ExcoMember, 'Executive committee', 'member', 'Current and past leaders on the About page.', 'leaders',
        ('full_name', 'position', 'institution', 'photo', 'email', 'phone', 'linkedin_url', 'bio', 'start_date', 'end_date',
         'order', 'is_active', 'is_archived'),
        title='full_name', subtitle='position', image='photo', live='is_active', where='/about/',
        ordering=('is_archived', 'order', 'position'), search=('full_name', 'institution'),
        labels={'is_active': 'In office now', 'is_archived': 'List under past leaders', 'order': 'Position in the list'},
        help_texts={'is_active': 'Shown with the current committee.', 'is_archived': 'Shown with past leaders instead.',
                    'photo': 'Square photos work best.', 'email': 'Shown to the public.', 'phone': 'Shown to the public.'},
        live_labels=('In office', 'Not in office'),
    ),
    Content(
        'sigs', Sigs, 'Special Interest Groups', 'group', 'The groups members can join.', 'sigs',
        ('title', 'description', 'image', 'order', 'is_featured', 'is_active'), title='title', image='image',
        live='is_active', where='/sigs/', search=('title',),
        labels={'order': 'Position in the list', 'is_active': 'Show on the site', 'is_featured': 'Feature this group'},
        deletable=False,        # deleting one would drop its members; hide it instead
    ),
    Content(
        'resources', Resource, 'Resources', 'resource', 'Files teachers can download.', 'resources',
        ('title', 'category', 'description', 'file', 'thumbnail', 'is_public', 'is_featured'), title='title',
        subtitle='category', image='thumbnail', where='/resources/', ordering=('-created_at',), search=('title', 'description'),
        labels={'is_public': 'Anyone can download it', 'thumbnail': 'Cover picture', 'is_featured': 'Feature this resource'},
        help_texts={'is_public': 'Untick to keep it for members.'},
    ),
    Content(
        'newsletters', Newsletter, 'Newsletters', 'newsletter', 'The monthly newsletter archive.', 'newsletters',
        ('title', 'month', 'year', 'description', 'pdf_file', 'thumbnail', 'is_published', 'is_featured'), title='title',
        subtitle='month', image='thumbnail', live='is_published', where='/newsletters/', ordering=('-year', '-month'),
        search=('title', 'description'),
        labels={'pdf_file': 'PDF', 'thumbnail': 'Cover picture', 'is_published': 'Show on the site',
                'is_featured': 'Feature this newsletter'},
    ),
    Content(
        'social', SocialLink, 'Social links', 'link', 'The social media icons in the footer.', 'social',
        ('platform', 'url', 'is_active'), title='platform', subtitle='url', live='is_active', where='/',
        labels={'url': 'Web address', 'is_active': 'Show on the site'},
    ),
]
BY_SLUG = {content.slug: content for content in CONTENT}


@dataclass(frozen=True)
class Single:
    """Settings there is only one of, edited as a page of sections."""
    slug: str
    model: type
    title: str
    about: str
    icon: str
    sections: tuple                             # ((heading, (field, ...)), ...)
    where: str = '/'
    labels: dict = field(default_factory=dict)
    help_texts: dict = field(default_factory=dict)

    @property
    def fields(self):
        return tuple(name for _, names in self.sections for name in names)

    def instance(self):
        return self.model._default_manager.first() or self.model()

    def form_class(self):
        return build_form(self.model, self.fields, self.labels, self.help_texts)


SINGLES = [
    Single(
        'home', HomePage, 'Home page text', 'Headings, buttons and which sections the home page shows.', 'home',
        (
            ('Top of the page', ('hero_badge_text', 'hero_title', 'hero_subtitle', 'hero_cta_text', 'hero_cta_link',
                                 'secondary_cta_text', 'secondary_cta_link')),
            ('What we offer', ('show_features', 'features_subtitle', 'features_title', 'features_description')),
            ('Professional growth', ('content1_subtitle', 'content1_title', 'content1_description', 'content1_button_text',
                                     'content1_button_link')),
            ('Community', ('content2_subtitle', 'content2_title', 'content2_description', 'content2_button_text',
                           'content2_button_link')),
            ('Questions', ('show_faq', 'faq_title', 'faq_subtitle')),
            ('Last call to action', ('cta_title', 'cta_description', 'cta_button_text', 'cta_button_link',
                                     'cta_secondary_button_text', 'cta_secondary_button_link')),
            ('Other sections', ('show_statistics', 'show_partners', 'show_testimonials')),
        ),
        labels={
            'hero_badge_text': 'Small text above the title', 'hero_title': 'Title', 'hero_subtitle': 'Text under the title',
            'hero_cta_text': 'Button', 'hero_cta_link': 'Button link', 'secondary_cta_text': 'Second button',
            'secondary_cta_link': 'Second button link', 'show_features': 'Show this section',
            'features_subtitle': 'Small heading', 'features_title': 'Heading', 'features_description': 'Text',
            'content1_subtitle': 'Small heading', 'content1_title': 'Heading', 'content1_description': 'Text',
            'content1_button_text': 'Button', 'content1_button_link': 'Button link',
            'content2_subtitle': 'Small heading', 'content2_title': 'Heading', 'content2_description': 'Text',
            'content2_button_text': 'Button', 'content2_button_link': 'Button link',
            'show_faq': 'Show this section', 'faq_title': 'Heading', 'faq_subtitle': 'Text',
            'cta_title': 'Heading', 'cta_description': 'Text', 'cta_button_text': 'Button', 'cta_button_link': 'Button link',
            'cta_secondary_button_text': 'Second button', 'cta_secondary_button_link': 'Second button link',
            'show_statistics': 'Show the numbers', 'show_partners': 'Show partners', 'show_testimonials': 'Show testimonials',
        },
        help_texts={name: '' for name in (
            'hero_badge_text', 'hero_subtitle', 'hero_cta_text', 'features_subtitle', 'features_title',
            'features_description', 'faq_subtitle')} | {'hero_cta_link': LINK_HELP},
    ),
    Single(
        'site', SiteSettings, 'Contact details and logo', 'The name, logo and contact details on every page.', 'site',
        (
            ('Contact details', ('contact_email', 'contact_phone')),
            ('Identity', ('site_name', 'site_description', 'logo')),
        ),
        labels={'site_name': 'Short name', 'site_description': 'Description in the footer',
                'contact_email': 'Email', 'contact_phone': 'Phone'},
    ),
]
SINGLE_BY_SLUG = {single.slug: single for single in SINGLES}
