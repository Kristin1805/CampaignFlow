import re
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from campaignflow.exports.exceptions import ExportLimitExceeded
from campaignflow.exports.generators.base import BaseExportGenerator
from campaignflow.exports.generators.limits import GenerationLimits
from campaignflow.exports.utils import normalize_export_value, ILLEGAL_XML


class ExcelExportGenerator(BaseExportGenerator):
    @staticmethod
    def get_sheet_name(name, used_names):
        name = ILLEGAL_XML.sub("_", re.sub(r'[\\/*?:\[\]]', "_", name)).strip("'")[:31].rstrip("'") or "Export"
        if name.casefold() == "history":
            name = "History_"
        candidate, counter = name, 2
        while candidate.casefold() in used_names:
            suffix = f"_{counter}"
            candidate = name[:31 - len(suffix)] + suffix
            counter += 1
        used_names.add(candidate.casefold())
        return candidate

    def generate(self, *, destination, worksheets, timezone_name="UTC"):
        workbook, used_names, limits = Workbook(write_only=True), set(), GenerationLimits()
        try:
            for worksheet in worksheets:
                sheet = workbook.create_sheet(title=self.get_sheet_name(worksheet.name, used_names))
                sheet.freeze_panes = "A2"
                headers = [normalize_export_value(str(column.label), timezone_name=timezone_name, xlsx=True) for column in worksheet.columns]
                limits.add(headers, header=True)
                for index, label in enumerate(headers, 1):
                    sheet.column_dimensions[get_column_letter(index)].width = min(45, max(14, len(label) + 2))
                header_cells = []
                for label in headers:
                    cell = WriteOnlyCell(sheet, value=label)
                    cell.data_type = "s"
                    cell.font = Font(bold=True, color="FFFFFF")
                    cell.fill = PatternFill(fill_type="solid", fgColor="334155")
                    header_cells.append(cell)
                sheet.append(header_cells)
                count = 1
                for row in worksheet.rows:
                    if len(row) != len(headers):
                        raise ExportLimitExceeded("Export row does not match the worksheet columns.")
                    values = [normalize_export_value(value, timezone_name=timezone_name, xlsx=True) for value in row]
                    limits.add(values)
                    cells = []
                    for value in values:
                        cell = WriteOnlyCell(sheet, value=value)
                        if isinstance(value, str):
                            cell.data_type = "s"
                        cells.append(cell)
                    sheet.append(cells)
                    count += 1
                sheet.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{count}"
            if not workbook.worksheets:
                raise ExportLimitExceeded("At least one worksheet is required.")
            workbook.save(destination)
            return limits.rows
        finally:
            # Write-only workbooks spool XML to temporary files. Close and remove
            # unfinished writer files on errors (openpyxl implementation detail).
            for sheet in workbook.worksheets:
                try:
                    if not sheet.closed:
                        sheet.close()
                    writer = getattr(sheet, "_writer", None)
                    if writer is not None:
                        import os
                        if os.path.exists(writer.out):
                            writer.cleanup()
                except Exception:
                    pass
            workbook.close()
