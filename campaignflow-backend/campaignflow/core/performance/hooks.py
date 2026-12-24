from .constants import CacheNamespace
from .invalidation import invalidate_resource_cache


def campaign_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.CAMPAIGNS)


def task_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.TASKS)


def content_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.CONTENT)


def document_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.DOCUMENTS)


def approval_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.APPROVALS)


def client_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.CLIENTS)


def media_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.MEDIA)


def analytics_changed(workspace_id):
    invalidate_resource_cache(workspace_id, CacheNamespace.ANALYTICS)