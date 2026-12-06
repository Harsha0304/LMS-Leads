from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _seed_roles_after_migrate(sender, **kwargs):
    from .services import seed_roles_and_permissions
    seed_roles_and_permissions()


class RolesPermissionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.roles_permissions"

    def ready(self):
        post_migrate.connect(_seed_roles_after_migrate, sender=self)
