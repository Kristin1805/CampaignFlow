from itertools import islice

from .limits import DEFAULT_BATCH_SIZE, MAX_BATCH_SIZE


def validate_batch_size(batch_size):
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError(f"Batch size must be between 1 and {MAX_BATCH_SIZE}.")
    return batch_size


def batches(iterable, batch_size=DEFAULT_BATCH_SIZE):
    batch_size = validate_batch_size(batch_size)
    iterator = iter(iterable)

    while batch := list(islice(iterator, batch_size)):
        yield batch


def queryset_batches(queryset, batch_size=DEFAULT_BATCH_SIZE):
    batch_size = validate_batch_size(batch_size)
    yield from batches(queryset.iterator(chunk_size=batch_size), batch_size)


def bulk_create_batched(model, objects, batch_size=DEFAULT_BATCH_SIZE, *, using="default"):
    total = 0

    for batch in batches(objects, batch_size):
        model.objects.using(using).bulk_create(batch, batch_size=batch_size)
        total += len(batch)

    return total


def bulk_update_batched(model, objects, fields, batch_size=DEFAULT_BATCH_SIZE, *, using="default"):
    total = 0

    for batch in batches(objects, batch_size):
        total += model.objects.using(using).bulk_update(batch, fields, batch_size=batch_size)

    return total