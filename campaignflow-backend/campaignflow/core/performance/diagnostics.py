from time import perf_counter

from django.db import connections
from .middleware import QueryMetrics


def measure_queries(callback, *args, using="default", **kwargs):
    connection = connections[using]
    started_at = perf_counter()

    metrics = QueryMetrics()
    with connection.execute_wrapper(metrics):
        result = callback(*args, **kwargs)

    duration_ms = round((perf_counter() - started_at) * 1000, 2)

    return result, {
        "query_count": metrics.count,
        "duration_ms": duration_ms,
        "database_duration_ms": round(metrics.seconds * 1000, 2),
    }


def explain_queryset(queryset, *, analyze=False):
    return queryset.explain(format="JSON", analyze=analyze, buffers=analyze)


def get_database_statistics(using="default"):
    connection = connections[using]

    if connection.vendor != "postgresql":
        raise RuntimeError("PostgreSQL is required.")

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT relname, seq_scan, idx_scan, n_live_tup, n_dead_tup
            FROM pg_stat_user_tables
            ORDER BY n_live_tup DESC
            LIMIT 100
        """)

        columns = [column[0] for column in cursor.description]

        return [dict(zip(columns, row)) for row in cursor.fetchall()]
