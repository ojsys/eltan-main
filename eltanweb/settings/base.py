"""
Base settings for ELTAN project.
These settings are common to both development and production environments.
"""

import warnings
import os
from pathlib import Path

# Try to import cryptography for warnings, but don't fail if not available
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings('ignore', category=CryptographyDeprecationWarning)
except ImportError:
    pass

# Try to import decouple, fallback to os.environ if not available
try:
    from decouple import config
except ImportError:
    # Fallback: use os.environ.get if decouple is not installed
    def config(key, default=None, cast=None):
        value = os.environ.get(key, default)
        if cast and value:
            return cast(value)
        return value

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = config('SECRET_KEY')

# Paystack Configuration
PAYSTACK_SECRET_KEY = config('PAYSTACK_SECRET_KEY', default='')
PAYSTACK_PUBLIC_KEY = config('PAYSTACK_PUBLIC_KEY', default='')
PAYSTACK_TEST_SECRET_KEY = 'sk_test_1ccdb1ad0a8a19c53492781336ad15390760afd8'
PAYSTACK_TEST_PUBLIC_KEY = 'pk_test_96b9995fbf552beec8da11acbb821aa5c1d06341'
PAYSTACK_INITIALIZE_PAYMENT_URL = 'https://api.paystack.co/transaction/initialize'

# Custom User Model
AUTH_USER_MODEL = 'account.CustomUser'

# Application definition
INSTALLED_APPS = [
    # Jazzmin Admin (must be before django.contrib.admin)
    'jazzmin',

    # Forms and UI
    'crispy_forms',
    'crispy_bootstrap5',

    # Django Core
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sitemaps',

    # Third-party
    'ckeditor',
    'ordered_model',

    # Project Apps
    'account',
    'mainapp',
    'membership',
    'core',
    'journal',
    'events',
    'portfolio',
    'profiles',
    'gallery',
    'staff',
    'frontend',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    # Placement matters. On the way in it needs request.user (Authentication) and
    # request._messages (Messages), so it sits after both. On the way out
    # middleware runs in reverse, so sitting after CsrfViewMiddleware means it
    # still runs before it — and the CSRF token it puts in the banner's "stop"
    # form gets its cookie set.
    'account.middleware.ImpersonationMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'eltanweb.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.site_settings',
                'core.context_processors.social_links',
                'journal.context_processors.journal_chrome',
                'profiles.context_processors.network',
            ],
        },
    },
]

# CKEditor configuration
CKEDITOR_CONFIGS = {
    'default': {
        'toolbar': 'full',
        'height': 300,
        'width': '100%',
    },
}

CKEDITOR_UPLOAD_PATH = "uploads/"

CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap5"
CRISPY_TEMPLATE_PACK = "bootstrap5"

WSGI_APPLICATION = 'eltanweb.wsgi.application'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
# Times typed in the admin and shown in emails are Nigerian. Stored as UTC.
TIME_ZONE = 'Africa/Lagos'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]

STATICFILES_FINDERS = [
    'django.contrib.staticfiles.finders.FileSystemFinder',
    'django.contrib.staticfiles.finders.AppDirectoriesFinder',
]

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Manuscripts under peer review are NOT served from MEDIA_ROOT: they are handed
# out only by a view that checks the requester, so that a title page cannot be
# reached by guessing a URL and double-blind review actually holds.
JOURNAL_PRIVATE_ROOT = BASE_DIR / 'private_media' / 'journal'
# Members' portfolio evidence: kept out of MEDIA_ROOT, served only to its owner.
PORTFOLIO_PRIVATE_ROOT = BASE_DIR / 'private_media' / 'portfolio'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Authentication URLs
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dash'
LOGOUT_REDIRECT_URL = 'login'

# =============================================================================
# EMAIL / SMTP
# =============================================================================
# Every value here is environment-driven so a transactional SMTP provider
# (SendGrid, Mailgun, Zoho, cPanel mail, ...) can be dropped in by editing .env
# only — no code change. See .env.example for the full list of variables.


def _env_flag(key, default):
    """Read a boolean env var. The decouple fallback in this file does not cast,
    and bool('False') is True, so parse the string ourselves."""
    raw = config(key, default=None)
    if raw is None or str(raw).strip() == '':
        return default
    return str(raw).strip().lower() in ('1', 'true', 'yes', 'on')


EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = int(config('EMAIL_PORT', default=587))
EMAIL_USE_SSL = _env_flag('EMAIL_USE_SSL', False)
# TLS and SSL are mutually exclusive in Django — SSL (port 465) wins if both are set.
EMAIL_USE_TLS = False if EMAIL_USE_SSL else _env_flag('EMAIL_USE_TLS', True)

# EMAIL_HOST_USER / EMAIL_HOST_PASSWORD are the canonical names; USER_EMAIL and
# USER_PASSWORD are kept as fallbacks so existing .env files keep working.
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='') or config('USER_EMAIL', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='') or config('USER_PASSWORD', default='')

# Never let a slow/hanging mail server tie up a web worker indefinitely.
EMAIL_TIMEOUT = int(config('EMAIL_TIMEOUT', default=20))

# Address members should reply to / contact for support (used in receipt emails).
CONTACT_EMAIL = config('CONTACT_EMAIL', default='info@eltanigeria.org')

# Canonical public address of the site. Emails are built outside a request, so
# there is no HttpRequest to derive an absolute URL from — links in them would
# otherwise come out relative and dead in the recipient's inbox.
SITE_URL = config('SITE_URL', default='https://web.eltanigeria.org').rstrip('/')

# Hosts whose SMTP *login* is an account identifier, not a mailbox you can send
# from. Brevo issues logins like 'b479b8001@smtp-brevo.com'; SendGrid's login is
# literally 'apikey'; SES uses an IAM-style key. Using any of them as the From:
# address gets the mail rejected ("the sender you used ... is not valid").
_RELAY_LOGIN_DOMAINS = (
    'smtp-brevo.com', 'sendinblue.com', 'smtp-relay.brevo.com',
    'sendgrid.net', 'amazonses.com', 'mailtrap.io', 'postmarkapp.com',
)


def _is_usable_sender(address):
    """True when `address` looks like a real mailbox we could send from."""
    if not address or address.count('@') != 1:
        return False
    domain = address.rsplit('@', 1)[1].lower()
    return not any(domain == relay or domain.endswith('.' + relay) for relay in _RELAY_LOGIN_DOMAINS)


# The From: address MUST be one the provider has authorised. Two different rules
# apply depending on the provider:
#   * Mailbox providers (Gmail, Zoho, cPanel mail) accept the authenticated
#     account itself, so that is a safe default.
#   * Relay providers (Brevo, SendGrid, SES) authenticate with an account id and
#     require a separately *verified* sender or domain — the login is never valid
#     as a From: address.
# So set DEFAULT_FROM_EMAIL explicitly to your verified sender whenever you use a
# relay. When it is unset we fall back to the login only if that login looks like
# a real mailbox, and otherwise to CONTACT_EMAIL, which at least belongs to ELTAN.
_configured_from = config('DEFAULT_FROM_EMAIL', default='')
if _configured_from:
    DEFAULT_FROM_EMAIL = _configured_from
elif _is_usable_sender(EMAIL_HOST_USER):
    DEFAULT_FROM_EMAIL = f'ELTAN <{EMAIL_HOST_USER}>'
else:
    DEFAULT_FROM_EMAIL = f'ELTAN <{CONTACT_EMAIL}>'

# The envelope sender (bounces). Must also be authorised — never the relay login.
_configured_server_email = config('SERVER_EMAIL', default='')
if _configured_server_email:
    SERVER_EMAIL = _configured_server_email
elif _is_usable_sender(EMAIL_HOST_USER):
    SERVER_EMAIL = EMAIL_HOST_USER
else:
    SERVER_EMAIL = CONTACT_EMAIL

# =============================================================================
# JAZZMIN SETTINGS
# =============================================================================

JAZZMIN_SETTINGS = {
    # title of the window (Will default to current_admin_site.site_title if absent or None)
    "site_title": "ELTAN Admin",

    # Title on the login screen (19 chars max) (defaults to current_admin_site.site_header if absent or None)
    "site_header": "ELTAN",

    # Title on the brand (19 chars max) (defaults to current_admin_site.site_header if absent or None)
    "site_brand": "ELTAN Admin",

    # Logo to use for your site, must be present in static files, used for brand on top left
    # "site_logo": "images/logo-eltan.jpeg",

    # Logo to use for your site, must be present in static files, used for login form logo (defaults to site_logo)
    "login_logo": None,

    # Logo to use for login form in dark themes (defaults to login_logo)
    "login_logo_dark": None,

    # CSS classes that are applied to the logo above
    "site_logo_classes": "img-circle",

    # Relative path to a favicon for your site, will default to site_logo if absent (ideally 32x32 px)
    "site_icon": None,

    # Welcome text on the login screen
    "welcome_sign": "Welcome to ELTAN Admin Portal",

    # Copyright on the footer
    "copyright": "ELTAN - English Language Teachers Association of Nigeria",

    # List of model admins to search from the search bar, search bar omitted if excluded
    "search_model": ["account.CustomUser", "membership.Subscription", "membership.EltanConference"],

    # Field name on user model that contains avatar ImageField/URLField/Charfield or a callable that receives the user
    "user_avatar": None,

    ############
    # Top Menu #
    ############

    # Links to put along the top menu
    "topmenu_links": [
        # Url that gets reversed (Permissions can be added)
        {"name": "Home", "url": "admin:index", "permissions": ["auth.view_user"]},
        # external url that opens in a new window (Permissions can be added)
        {"name": "View Site", "url": "/", "new_window": True},
        # model admin to link to (Permissions checked against model)
        {"model": "account.CustomUser"},
        # App with dropdown menu to all its models pages (Permissions checked against models)
        {"app": "membership"},
    ],

    #############
    # User Menu #
    #############

    # Additional links to include in the user menu on the top right ("app" url type is not allowed)
    "usermenu_links": [
        {"name": "View Site", "url": "/", "new_window": True},
        {"model": "account.customuser"}
    ],

    #############
    # Side Menu #
    #############

    # Whether to display the side menu
    "show_sidebar": True,

    # Whether to aut expand the menu
    "navigation_expanded": True,

    # Hide these apps when generating side menu e.g (auth)
    "hide_apps": [],

    # Hide these models when generating side menu (e.g auth.user)
    "hide_models": [],

    # List of apps (and/or models) to base side menu ordering off of (does not need to contain all apps/models)
    "order_with_respect_to": ["account", "membership", "core", "auth"],

    # Custom links to append to app groups, keyed on app name
    "custom_links": {
        "membership": [{
            "name": "View Conferences",
            "url": "/conferences/",
            "icon": "fas fa-calendar",
            "permissions": ["membership.view_eltanconference"]
        }]
    },

    # Custom icons for side menu apps/models See https://fontawesome.com/icons?d=gallery&m=free&v=5.0.0,5.0.1,5.0.10,5.0.11,5.0.12,5.0.13,5.0.2,5.0.3,5.0.4,5.0.5,5.0.6,5.0.7,5.0.8,5.0.9,5.1.0,5.1.1,5.2.0,5.3.0,5.3.1,5.4.0,5.4.1,5.4.2,5.13.0,5.12.0,5.11.2,5.11.1,5.10.0,5.9.0,5.8.2,5.8.1,5.7.2,5.7.1,5.7.0,5.6.3,5.5.0,5.4.2
    # for the full list of 5.13.0 free icon classes
    "icons": {
        "auth": "fas fa-users-cog",
        "account.CustomUser": "fas fa-user",
        "account.Group": "fas fa-users",
        "membership.Subscription": "fas fa-credit-card",
        "membership.MemberProfile": "fas fa-id-card",
        "membership.EltanConference": "fas fa-calendar-alt",
        "membership.EltanConferenceRegistration": "fas fa-ticket-alt",
        "membership.ConferenceSpeaker": "fas fa-microphone",
        "membership.ConferenceSchedule": "fas fa-clock",
        "membership.ConferenceSponsor": "fas fa-handshake",
        "membership.ConferenceLocMember": "fas fa-user-tie",
        "membership.Sigs": "fas fa-users",
        "membership.SigsRegistration": "fas fa-user-check",
        "membership.Events": "fas fa-calendar",
        "membership.News": "fas fa-newspaper",
        "membership.Resource": "fas fa-book",
        "membership.Newsletter": "fas fa-envelope",
        "membership.Certificate": "fas fa-certificate",
        "membership.MembershipType": "fas fa-tags",
        "core.HeroSlide": "fas fa-images",
        "core.Feature": "fas fa-star",
        "core.Statistic": "fas fa-chart-line",
        "core.Partner": "fas fa-building",
        "core.FAQ": "fas fa-question-circle",
    },
    # Icons that are used when one is not manually specified
    "default_icon_parents": "fas fa-chevron-circle-right",
    "default_icon_children": "fas fa-circle",

    #################
    # Related Modal #
    #################
    # Use modals instead of popups
    "related_modal_active": False,

    #############
    # UI Tweaks #
    #############
    # Relative paths to custom CSS/JS scripts (must be present in static files)
    "custom_css": None,
    "custom_js": None,
    # Whether to link font from fonts.googleapis.com (use custom_css to supply font otherwise)
    "use_google_fonts_cdn": True,
    # Whether to show the UI customizer on the sidebar
    "show_ui_builder": False,

    ###############
    # Change view #
    ###############
    # Render out the change view as a single form, or in tabs, current options are
    # - single
    # - horizontal_tabs (default)
    # - vertical_tabs
    # - collapsible
    # - carousel
    "changeform_format": "horizontal_tabs",
    # override change forms on a per modeladmin basis
    "changeform_format_overrides": {"account.customuser": "collapsible", "auth.group": "vertical_tabs"},
    # Add a language dropdown into the admin
    "language_chooser": False,
}

JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": False,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": "navbar-orange",
    "accent": "accent-primary",
    "navbar": "navbar-white navbar-light",
    "no_navbar_border": False,
    "navbar_fixed": False,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": False,
    "sidebar": "sidebar-dark-orange",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_compact_style": False,
    "sidebar_nav_child_indent": False,
    "sidebar_nav_flat_style": False,
    "theme": "default",
    "dark_mode_theme": None,
    "button_classes": {
        "primary": "btn-primary",
        "secondary": "btn-secondary",
        "info": "btn-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-success"
    },
    "actions_sticky_top": False
}
