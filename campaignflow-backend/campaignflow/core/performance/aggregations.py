from django.db.models import Count, Q


def count_by_field(queryset, field):
    rows = queryset.order_by().values(field).annotate(total=Count("pk"))

    return {row[field]: row["total"] for row in rows}


def count_by_status(queryset, statuses, field="status"):
    return queryset.aggregate(**{str(status): Count("pk", filter=Q(**{field: status})) for status in statuses})


def count_distinct(queryset, field):
    return queryset.order_by().aggregate(total=Count(field, distinct=True))["total"]


def exists_in_scope(queryset, **filters):
    return queryset.filter(**filters).exists()