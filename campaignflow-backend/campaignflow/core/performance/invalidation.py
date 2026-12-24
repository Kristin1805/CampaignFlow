from .cache import invalidate_on_commit
from .constants import CacheNamespace


DEPENDENT_NAMESPACES = {
    CacheNamespace.CAMPAIGNS: (CacheNamespace.TASKS, CacheNamespace.CONTENT, CacheNamespace.DASHBOARD, CacheNamespace.ANALYTICS, CacheNamespace.REPORTS, CacheNamespace.CALENDAR),
    CacheNamespace.TASKS: (CacheNamespace.DASHBOARD, CacheNamespace.ANALYTICS, CacheNamespace.REPORTS, CacheNamespace.CALENDAR),
    CacheNamespace.CONTENT: (CacheNamespace.DASHBOARD, CacheNamespace.ANALYTICS, CacheNamespace.REPORTS, CacheNamespace.CALENDAR),
    CacheNamespace.APPROVALS: (CacheNamespace.DASHBOARD, CacheNamespace.ANALYTICS, CacheNamespace.REPORTS, CacheNamespace.CONTENT, CacheNamespace.DOCUMENTS),
    CacheNamespace.CLIENTS: (CacheNamespace.CAMPAIGNS, CacheNamespace.DASHBOARD, CacheNamespace.ANALYTICS, CacheNamespace.REPORTS),
    CacheNamespace.DOCUMENTS: (CacheNamespace.DASHBOARD, CacheNamespace.REPORTS),
    CacheNamespace.MEDIA: (CacheNamespace.CONTENT, CacheNamespace.DOCUMENTS),
}


def invalidate_resource_cache(workspace_id, namespace, *, using=None):
    namespaces = {namespace, *DEPENDENT_NAMESPACES.get(namespace, ())}
    invalidate_on_commit(workspace_id, *sorted(namespaces), using=using)