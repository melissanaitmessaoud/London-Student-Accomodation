from django.apps import AppConfig


class ResidencesConfig(AppConfig):
    name = "residences"

    def ready(self):
        from . import signals  # noqa: F401
