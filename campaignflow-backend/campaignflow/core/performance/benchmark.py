from statistics import mean, median
from math import ceil

from .diagnostics import measure_queries


def benchmark(callback, *args, runs=5, using="default", **kwargs):
    if not isinstance(runs, int) or not 1 <= runs <= 100:
        raise ValueError("Runs must be between 1 and 100.")

    measurements = []

    for _ in range(runs):
        _, metrics = measure_queries(callback, *args, using=using, **kwargs)
        measurements.append(metrics)

    durations = sorted(item["duration_ms"] for item in measurements)
    queries = [item["query_count"] for item in measurements]

    return {
        "runs": runs,
        "min_duration_ms": min(durations),
        "max_duration_ms": max(durations),
        "avg_duration_ms": round(mean(durations), 2),
        "median_duration_ms": round(median(durations), 2),
        "p95_duration_ms": durations[ceil(len(durations) * 0.95) - 1],
        "avg_query_count": round(mean(queries), 2),
        "max_query_count": max(queries),
        "min_query_count": min(queries),
    }