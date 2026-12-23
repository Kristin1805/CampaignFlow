import csv
import io

from campaignflow.exports.constants import CSV_DELIMITERS
from campaignflow.exports.exceptions import ExportLimitExceeded
from campaignflow.exports.generators.base import BaseExportGenerator
from campaignflow.exports.generators.limits import GenerationLimits
from campaignflow.exports.utils import normalize_export_value


class CSVExportGenerator(BaseExportGenerator):
    def generate(self, *, destination, worksheets, timezone_name="UTC", delimiter=","):
        worksheets = list(worksheets)
        if len(worksheets) != 1 or delimiter not in CSV_DELIMITERS:
            raise ExportLimitExceeded("CSV supports one worksheet and a supported delimiter.")
        worksheet, limits = worksheets[0], GenerationLimits()
        stream = io.TextIOWrapper(destination, encoding="utf-8-sig", newline="")
        try:
            writer = csv.writer(stream, delimiter=delimiter, quoting=csv.QUOTE_MINIMAL)
            headers = [normalize_export_value(column.label) for column in worksheet.columns]
            limits.add(headers, header=True)
            writer.writerow(headers)
            for row in worksheet.rows:
                if len(row) != len(headers):
                    raise ExportLimitExceeded("Export row does not match the worksheet columns.")
                values = [normalize_export_value(value, timezone_name=timezone_name) for value in row]
                limits.add(values)
                writer.writerow(values)
            stream.flush()
        finally:
            stream.detach()
        return limits.rows
