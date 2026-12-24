from itertools import islice


def batches(iterable, size=500):
    if type(size) is not int or not 1 <= size <= 2000:
        raise ValueError("Batch size must be between 1 and 2000.")
    iterator = iter(iterable)
    while batch := list(islice(iterator, size)):
        yield batch
