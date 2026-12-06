import os
from rest_framework import serializers
from .models import Document

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".xlsx", ".txt", ".csv"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


class DocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True, default="")

    class Meta:
        model = Document
        fields = [
            "id",
            "organization",
            "project",
            "lead",
            "uploaded_by",
            "uploaded_by_name",
            "file",
            "original_filename",
            "content_type",
            "file_size",
            "description",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "organization",
            "project",
            "uploaded_by",
            "original_filename",
            "content_type",
            "file_size",
            "created_at",
        ]

    def validate_file(self, value):
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise serializers.ValidationError(f"Unsupported file extension '{ext}'.")
        if value.size > MAX_FILE_SIZE:
            raise serializers.ValidationError("File size must not exceed 10 MB.")
        return value
