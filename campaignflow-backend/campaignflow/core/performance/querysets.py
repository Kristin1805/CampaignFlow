from .limits import DEFAULT_BATCH_SIZE
from .batches import queryset_batches


def scoped_queryset(queryset, workspace_id, workspace_field="workspace_id"):
    if workspace_id is None:
        raise ValueError("Workspace ID is required.")

    return queryset.filter(**{workspace_field: workspace_id})


def optimized_queryset(queryset, *, related=(), prefetched=()):
    if related:
        queryset = queryset.select_related(*related)

    if prefetched:
        queryset = queryset.prefetch_related(*prefetched)

    return queryset


def iterate_queryset(queryset, batch_size=DEFAULT_BATCH_SIZE):
    yield from queryset_batches(queryset, batch_size)