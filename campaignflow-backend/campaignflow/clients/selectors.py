from .models import Client


class ClientSelector:
    @staticmethod
    def get_clients(*, workspace, search=None, include_archived=False):
        queryset = Client.objects.filter(workspace=workspace)
        if not include_archived:
            queryset = queryset.filter(is_archived=False)
        if search:
            queryset = queryset.filter(name__icontains=search.strip())
        return queryset.order_by("name", "id")

    @staticmethod
    def get_by_id(*, workspace, client_id, include_archived=False, lock=False):
        queryset = ClientSelector.get_clients(workspace=workspace, include_archived=include_archived).filter(pk=client_id)
        if lock:
            queryset = queryset.select_for_update()
        return queryset.first()
