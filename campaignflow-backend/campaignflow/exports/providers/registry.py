from campaignflow.exports.enums import ExportType
from .data import DataProvider


class ExportProviderRegistry:
    providers = {export_type: DataProvider for export_type in ExportType.values}

    @classmethod
    def get(cls, *, workspace, membership, spec, campaign_id=None, client_id=None):
        return cls.providers[spec["export_type"]](workspace=workspace, membership=membership, spec=spec, campaign_id=campaign_id, client_id=client_id)
