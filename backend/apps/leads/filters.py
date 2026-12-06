import django_filters
from .models import Lead


class LeadFilter(django_filters.FilterSet):
    unassigned = django_filters.BooleanFilter(method="filter_unassigned")
    created_after = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    created_before = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = Lead
        fields = [
            "project",
            "organization",
            "status",
            "priority",
            "owner",
            "stage",
            "lead_source",
            "campaign",
            "is_potential_duplicate",
            "is_archived",
        ]

    def filter_unassigned(self, queryset, name, value):
        if value is True:
            return queryset.filter(owner__isnull=True)
        if value is False:
            return queryset.filter(owner__isnull=False)
        return queryset
