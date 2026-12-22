import csv
import io

from django.conf import settings
from rest_framework.exceptions import ValidationError

from campaignflow.exports.exceptions import ExportLimitExceeded
from campaignflow.exports.generators.base import BaseExportGenerator
from campaignflow.exports.utils import normalize_export_value


class CSVExportGenerator(BaseExportGenerator):
    def generate(
        self,
        *,
        destination,
        worksheets,
        timezone_name="UTC",
    ):
        worksheets = list(worksheets)

        if len(worksheets) != 1:
            raise ValidationError(
                "CSV exports support exactly one worksheet."
            )

        worksheet = worksheets[0]

        max_records = getattr(
            settings,
            "EXPORT_MAX_RECORDS",
            100_000,
        )

        stream = io.TextIOWrapper(
            destination,
            encoding="utf-8-sig",
            newline="",
        )

        total_rows = 0

        try:
            writer = csv.writer(
                stream,
                quoting=csv.QUOTE_MINIMAL,
            )

            writer.writerow([
                normalize_export_value(column.label)
                for column in worksheet.columns
            ])

            for row in worksheet.rows:
                if total_rows >= max_records:
                    raise ExportLimitExceeded()

                writer.writerow([
                    normalize_export_value(
                        value,
                        timezone_name=timezone_name,
                    )
                    for value in row
                ])

                total_rows += 1

            stream.flush()

        finally:
            stream.detach()

        return total_rows