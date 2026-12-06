from django.db import transaction
from .constants import PERMISSION_DEFINITIONS, ROLE_PERMISSION_MAP, SYSTEM_ROLES
from .models import Permission, Role


@transaction.atomic
def seed_roles_and_permissions() -> None:
    """Idempotently ensure all system roles and granular permissions exist."""
    perm_by_code = {}
    for code, name, module in PERMISSION_DEFINITIONS:
        perm, _ = Permission.objects.update_or_create(
            code=code,
            defaults={"name": name, "module": module},
        )
        perm_by_code[code] = perm

    for role_def in SYSTEM_ROLES:
        role, _ = Role.objects.update_or_create(
            code=role_def["code"],
            defaults={
                "name": role_def["name"],
                "scope": role_def["scope"],
                "description": role_def["description"],
                "is_system": True,
            },
        )
        codes = ROLE_PERMISSION_MAP.get(role.code, [])
        role.permissions.set([perm_by_code[c] for c in codes if c in perm_by_code])
