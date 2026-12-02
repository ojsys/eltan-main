from django.apps import AppConfig


class FrontendConfig(AppConfig):
    """The React UI: the Inertia bridge, the page shell and the built bundle."""

    name = 'frontend'
    default_auto_field = 'django.db.models.BigAutoField'
