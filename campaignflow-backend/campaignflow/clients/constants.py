# Field limits

CLIENT_NAME_MAX_LENGTH = 255
CLIENT_SEARCH_MAX_LENGTH = 255


# Pagination

CLIENT_PAGE_SIZE = 20
CLIENT_MAX_PAGE_SIZE = 100
CLIENT_ADMIN_PAGE_SIZE = 50


# Ordering

CLIENT_DEFAULT_ORDERING = ("name", "id")


# Writable fields

CLIENT_CREATE_FIELDS = frozenset({"name", "description"})
CLIENT_UPDATE_FIELDS = frozenset({"name", "description"})

CLIENT_PROTECTED_FIELDS = frozenset({
    "id", "workspace", "workspace_id", "created_by", "created_by_id",
    "is_archived", "archived_at", "created_at", "updated_at",
})


# Archive lifecycle

CLIENT_ARCHIVE_UPDATE_FIELDS = ("is_archived", "archived_at", "updated_at")
CLIENT_DEFAULT_INCLUDE_ARCHIVED = False