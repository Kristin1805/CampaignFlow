from rest_framework.exceptions import ValidationError

from campaignflow.exports.enums import ExportFormat
from campaignflow.exports.generators.csv import CSVExportGenerator
from campaignflow.exports.generators.excel import ExcelExportGenerator


GENERATORS = {
    ExportFormat.XLSX: ExcelExportGenerator,
    ExportFormat.CSV: CSVExportGenerator,
}


def get_export_generator(export_format):
    generator_class = GENERATORS.get(export_format)

    if generator_class is None:
        raise ValidationError(
            "Unsupported export format."
        )

    return generator_class()