from datetime import date
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import CustomFieldDefinition, CustomFieldDefinitionVersion, LeadFieldValue


def create_definition_version(definition: CustomFieldDefinition) -> CustomFieldDefinitionVersion:
    return CustomFieldDefinitionVersion.objects.create(
        definition=definition,
        version_number=definition.current_version_number,
        label=definition.label,
        field_type=definition.field_type,
        is_required=definition.is_required,
        options=list(definition.options or []),
        validation_rules=dict(definition.validation_rules or {}),
    )


def _validate_single_value(definition: CustomFieldDefinition, raw_value):
    if raw_value is None or raw_value == "" or raw_value == []:
        if definition.is_required:
            raise ValidationError(f"Field '{definition.label}' is required.")
        return None

    ftype = definition.field_type
    if ftype == CustomFieldDefinition.TYPE_TEXT:
        return str(raw_value)

    if ftype == CustomFieldDefinition.TYPE_NUMBER:
        try:
            return float(raw_value) if "." in str(raw_value) else int(raw_value)
        except (TypeError, ValueError):
            raise ValidationError(f"Field '{definition.label}' must be a valid number.")

    if ftype == CustomFieldDefinition.TYPE_DATE:
        try:
            date.fromisoformat(str(raw_value)[:10])
            return str(raw_value)[:10]
        except ValueError:
            raise ValidationError(f"Field '{definition.label}' must be a valid ISO date (YYYY-MM-DD).")

    if ftype == CustomFieldDefinition.TYPE_BOOLEAN:
        if isinstance(raw_value, bool):
            return raw_value
        if str(raw_value).lower() in ("true", "1", "yes"):
            return True
        if str(raw_value).lower() in ("false", "0", "no"):
            return False
        raise ValidationError(f"Field '{definition.label}' must be a boolean.")

    if ftype == CustomFieldDefinition.TYPE_SINGLE_SELECT:
        allowed = [str(opt) for opt in (definition.options or [])]
        val = str(raw_value)
        if allowed and val not in allowed:
            raise ValidationError(f"Field '{definition.label}' must be one of: {', '.join(allowed)}.")
        return val

    if ftype == CustomFieldDefinition.TYPE_MULTI_SELECT:
        if not isinstance(raw_value, list):
            raise ValidationError(f"Field '{definition.label}' must be a list of values.")
        allowed = {str(opt) for opt in (definition.options or [])}
        cleaned = [str(v) for v in raw_value]
        if allowed and any(v not in allowed for v in cleaned):
            raise ValidationError(f"Field '{definition.label}' contains invalid selection options.")
        return cleaned

    if ftype == CustomFieldDefinition.TYPE_URL:
        validator = URLValidator()
        try:
            validator(str(raw_value))
        except DjangoValidationError:
            raise ValidationError(f"Field '{definition.label}' must be a valid URL.")
        return str(raw_value)

    if ftype == CustomFieldDefinition.TYPE_DOCUMENT_REF:
        return str(raw_value)

    return raw_value


def validate_custom_field_payload(project, payload: dict, *, enforce_required: bool = True, public_only: bool = False) -> dict:
    """Validate custom field key-value dict against active project definitions."""
    payload = payload or {}
    qs = CustomFieldDefinition.objects.filter(project=project, is_active=True)
    if public_only:
        qs = qs.filter(show_in_public_form=True)
    definitions = {d.field_key: d for d in qs}

    errors = {}
    validated = {}

    for key, raw_val in payload.items():
        if key not in definitions:
            continue
        defn = definitions[key]
        try:
            cleaned = _validate_single_value(defn, raw_val)
            if cleaned is not None:
                validated[key] = cleaned
        except ValidationError as exc:
            errors[key] = exc.detail[0] if isinstance(exc.detail, list) else exc.detail

    if enforce_required:
        for key, defn in definitions.items():
            if defn.is_required and key not in validated:
                errors[key] = f"Field '{defn.label}' is required."

    if errors:
        raise ValidationError({"custom_fields": errors})
    return validated


@transaction.atomic
def save_lead_custom_fields(lead, validated_payload: dict) -> None:
    """Persist validated custom field values linked to current definition versions."""
    definitions = {
        d.field_key: d
        for d in CustomFieldDefinition.objects.filter(
            project=lead.project, field_key__in=list(validated_payload.keys()), is_active=True
        )
    }

    for key, val in validated_payload.items():
        defn = definitions.get(key)
        if not defn:
            continue
        version = defn.versions.filter(version_number=defn.current_version_number).first()
        if not version:
            version = create_definition_version(defn)
        LeadFieldValue.objects.update_or_create(
            lead=lead,
            definition=defn,
            defaults={
                "organization": lead.organization,
                "project": lead.project,
                "definition_version": version,
                "value_json": val,
            },
        )
