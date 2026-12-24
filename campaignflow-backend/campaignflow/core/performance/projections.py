from .limits import DEFAULT_BATCH_SIZE


def iterate_values(queryset, *fields, chunk_size=DEFAULT_BATCH_SIZE):
    if not fields:
        raise ValueError("At least one field is required.")

    yield from queryset.values(*fields).iterator(chunk_size=chunk_size)


def iterate_ids(queryset, chunk_size=DEFAULT_BATCH_SIZE):
    yield from queryset.values_list("pk", flat=True).iterator(chunk_size=chunk_size)