from .models import Client


class ClientSelector:
    DEFAULT_ORDERING = ("name", "id")

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False):
        queryset = Client.objects.filter(workspace_id=workspace_id)

        if not include_archived:
            queryset = queryset.filter(is_archived=False)

        return queryset

    @classmethod
    def get_clients(cls, *, workspace, search=None, include_archived=False):
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived)

        if search:
            search = search.strip()

            if search:
                queryset = queryset.filter(name__icontains=search)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace, client_id, include_archived=False, lock=False):
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived).filter(pk=client_id)

        if lock:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.order_by().first()

    @classmethod
    def get_for_update(cls, *, workspace, client_id, include_archived=False):
        return cls.get_by_id(workspace=workspace, client_id=client_id, include_archived=include_archived, lock=True)

    @classmethod
    def get_reference_clients(cls, *, workspace_id, client_ids, include_archived=False):
        return cls.get_scoped_queryset(workspace_id=workspace_id, include_archived=include_archived).filter(id__in=client_ids).order_by()

    @classmethod
    def get_clients_by_ids(cls, *, workspace_id, client_ids, include_archived=False):
        client_ids = set(client_ids)

        if not client_ids:
            return {}

        queryset = cls.get_reference_clients(workspace_id=workspace_id, client_ids=client_ids, include_archived=include_archived)

        return {str(client.id): client for client in queryset}

    @classmethod
    def exists(cls, *, workspace_id, client_id, include_archived=False):
        return cls.get_scoped_queryset(workspace_id=workspace_id, include_archived=include_archived).filter(pk=client_id).exists()

    @classmethod
    def count_clients(cls, *, workspace_id, include_archived=False):
        return cls.get_scoped_queryset(workspace_id=workspace_id, include_archived=include_archived).count()