from django.urls import path
from .apis import ClientListCreateApi, ClientDetailApi, ClientRestoreApi

urlpatterns = [
    path("workspaces/<uuid:workspace_id>/clients/", ClientListCreateApi.as_view(), name="client-list-create"),
    path("workspaces/<uuid:workspace_id>/clients/<uuid:client_id>/", ClientDetailApi.as_view(), name="client-detail"),
    path("workspaces/<uuid:workspace_id>/clients/<uuid:client_id>/restore/", ClientRestoreApi.as_view(), name="client-restore"),
]
