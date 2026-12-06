from django.utils.text import slugify
from rest_framework import serializers
from .models import Project


class ProjectSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    organization_code = serializers.CharField(source="organization.code", read_only=True)
    lead_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Project
        fields = [
            "id",
            "organization",
            "organization_name",
            "organization_code",
            "name",
            "slug",
            "code",
            "description",
            "public_key",
            "is_active",
            "assignment_mode",
            "default_assignee",
            "settings",
            "lead_capture_settings",
            "lead_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "public_key", "created_at", "updated_at", "lead_count"]
        validators = []
        extra_kwargs = {
            "slug": {"required": False, "allow_blank": True},
        }

    def validate(self, attrs):
        org = attrs.get("organization") or (self.instance.organization if self.instance else None)
        name = attrs.get("name") or (self.instance.name if self.instance else "")
        code = (attrs.get("code") or (self.instance.code if self.instance else "")).upper().strip()
        slug = attrs.get("slug") or (self.instance.slug if self.instance else "")
        if not slug and name:
            slug = slugify(name)
        attrs["slug"] = slug
        if code:
            attrs["code"] = code

        if org and code:
            qs = Project.objects.filter(organization=org, code=code)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({"code": "A project with this code already exists in this organization."})

        if org and slug:
            qs = Project.objects.filter(organization=org, slug=slug)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError({"slug": "A project with this slug already exists in this organization."})

        return attrs


class ProjectSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = [
            "name",
            "description",
            "is_active",
            "assignment_mode",
            "default_assignee",
            "settings",
            "lead_capture_settings",
        ]
