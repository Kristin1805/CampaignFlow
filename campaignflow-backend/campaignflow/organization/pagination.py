from rest_framework.pagination import PageNumberPagination

from .constants import ORGANIZATION_PAGE_SIZE, ORGANIZATION_MAX_PAGE_SIZE


class OrganizationBasePagination(PageNumberPagination):
    page_size = ORGANIZATION_PAGE_SIZE
    max_page_size = ORGANIZATION_MAX_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"


class WorkspacePagination(OrganizationBasePagination):
    pass


class WorkspaceMemberPagination(OrganizationBasePagination):
    pass


class WorkspaceInvitationPagination(OrganizationBasePagination):
    pass


class SkillPagination(OrganizationBasePagination):
    pass


class WorkspaceMemberSkillPagination(OrganizationBasePagination):
    pass


class WorkspaceMemberTimeOffPagination(OrganizationBasePagination):
    pass