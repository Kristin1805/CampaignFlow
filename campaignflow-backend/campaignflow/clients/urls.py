from django.urls import path

from .apis import ClientListCreateApi, ClientDetailApi, ClientRestoreApi


CLIENT_PREFIX = "workspaces/<uuid:workspace_id>/clients/"
CLIENT_DETAIL_PREFIX = f"{CLIENT_PREFIX}<uuid:client_id>/"


urlpatterns = [
    path(CLIENT_PREFIX, ClientListCreateApi.as_view(), name="client-list-create"),
    path(CLIENT_DETAIL_PREFIX, ClientDetailApi.as_view(), name="client-detail"),
    path(f"{CLIENT_DETAIL_PREFIX}restore/", ClientRestoreApi.as_view(), name="client-restore"),
]