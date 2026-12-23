from django.apps import AppConfig


class TrackerConfig(AppConfig):
    name = "tracker"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        # Django 6.1's new empty choice "- Select an option -" has no Spanish translation yet. Django's own
        # notice says to set it here. Remove when the `es` catalogue translates it.
        from django.db.models import fields

        fields.BLANK_CHOICE_LABEL = "- Elija una opción -"
