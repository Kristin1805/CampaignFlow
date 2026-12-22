import re

from django.conf import settings
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill

from campaignflow.exports.exceptions import ExportLimitExceeded
from campaignflow.exports.generators.base import BaseExportGenerator
from campaignflow.exports.utils import normalize_export_value


class ExcelExportGenerator(BaseExportGenerator):
    MAX_EXCEL_ROWS = 1_048_576
    MAX_EXCEL_COLUMNS = 16_384

    @staticmethod
    def get_sheet_name(name, used_names):
        name = re.sub(r'[\\/*?:\[\]]', "_", name)
        name = name.strip("'")[:31] or "Export"

        candidate = name
        counter = 2

        while candidate.casefold() in used_names:
            suffix = f"_{counter}"
            candidate = name[:31 - len(suffix)] + suffix
            counter += 1

        used_names.add(candidate.casefold())
        return candidate

    def generate(
        self,
        *,
        destination,
        worksheets,
        timezone_name="UTC",
    ):
        workbook = Workbook(write_only=True)
        used_names = set()
        total_rows = 0

        max_records = getattr(
            settings,
            "EXPORT_MAX_RECORDS",
            100_000,
        )

        for worksheet in worksheets:
            if len(worksheet.columns) > self.MAX_EXCEL_COLUMNS:
                raise ExportLimitExceeded(
                    "Too many Excel columns."
                )

            sheet = workbook.create_sheet(
                title=self.get_sheet_name(
                    worksheet.name,
                    used_names,
                )
            )

            sheet.freeze_panes = "A2"

            headers = []

            for column in worksheet.columns:
                cell = WriteOnlyCell(
                    sheet,
                    value=str(column.label),
                )
                cell.data_type = "s"
                cell.font = Font(
                    bold=True,
                    color="FFFFFF",
                )
                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor="334155",
                )
                headers.append(cell)

            sheet.append(headers)

            sheet_rows = 1

            for row in worksheet.rows:
                if (
                    total_rows >= max_records
                    or sheet_rows >= self.MAX_EXCEL_ROWS
                ):
                    raise ExportLimitExceeded()

                values = []

                for value in row:
                    value = normalize_export_value(
                        value,
                        timezone_name=timezone_name,
                    )

                    cell = WriteOnlyCell(
                        sheet,
                        value=value,
                    )

                    if isinstance(value, str):
                        cell.data_type = "s"

                    values.append(cell)

                sheet.append(values)

                sheet_rows += 1
                total_rows += 1

        if not workbook.worksheets:
            workbook.create_sheet("Export")

        workbook.save(destination)

        return total_rows