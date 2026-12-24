from django.core.exceptions import ImproperlyConfigured


def validate_task_limits(*, soft_limit, hard_limit, lease_seconds, heartbeat_seconds):
    values = (soft_limit, hard_limit, lease_seconds, heartbeat_seconds)

    if any(not isinstance(value, int) or isinstance(value, bool) or value <= 0 for value in values):
        raise ImproperlyConfigured("Task limits must be positive integers.")

    if soft_limit >= hard_limit:
        raise ImproperlyConfigured("Soft time limit must be lower than hard time limit.")

    if heartbeat_seconds * 2 >= lease_seconds:
        raise ImproperlyConfigured("Heartbeat interval must be lower than half the lease duration.")

    return True


def validate_nonrenewable_lease(*, hard_limit, lease_seconds, safety_margin=30):
    if any(type(value) is not int or value <= 0 for value in (hard_limit, lease_seconds, safety_margin)):
        raise ImproperlyConfigured("Lease, hard limit and margin must be positive integers.")
    if lease_seconds <= hard_limit + safety_margin:
        raise ImproperlyConfigured("Lease duration must exceed the hard time limit and safety margin.")

    return True
