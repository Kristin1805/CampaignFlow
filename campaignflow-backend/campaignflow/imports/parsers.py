import csv
import hashlib
import io
import re
import tempfile
import zipfile
from contextlib import contextmanager
from datetime import date, datetime, time
from pathlib import PurePosixPath

from rest_framework.exceptions import ValidationError

from .constants import (
    MAX_FILE_BYTES, MAX_EXPANDED_BYTES, MAX_ZIP_ENTRIES, MAX_SHEETS, MAX_ROWS,
    MAX_COLUMNS, MAX_CELLS, MAX_SHEET_SCAN_ROWS, MAX_HEADER_SCAN, MAX_HEADER_LENGTH,
    MAX_CELL_LENGTH, MAX_PAYLOAD_BYTES, CSV_DELIMITERS, CSV_ENCODINGS,
)


def invalid(message):
    return ValidationError({"file": message})


def safe_filename(name):
    name = PurePosixPath(str(name).replace("\\", "/")).name
    if not name or len(name) > 255 or any(ord(char) < 32 for char in name):
        raise invalid("Invalid filename.")
    ext = PurePosixPath(name).suffix.lower()
    if ext not in (".xlsx", ".csv"):
        raise invalid("Only XLSX and CSV files are supported.")
    return name, ext[1:]


@contextmanager
def copy_source(source, *, expected_hash=None, expected_size=None):
    """Bounded, seekable input; never trusts declared file size."""
    digest = hashlib.sha256()
    size = 0
    with tempfile.SpooledTemporaryFile(max_size=2 * 1024 * 1024, mode="w+b") as output:
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_FILE_BYTES:
                raise invalid("Import file exceeds 20 MiB.")
            digest.update(chunk)
            output.write(chunk)
        if not size:
            raise invalid("The file is empty.")
        checksum = digest.hexdigest()
        if (expected_hash is not None and checksum != expected_hash) or (
            expected_size is not None and size != expected_size
        ):
            raise invalid("Stored import file integrity check failed.")
        output.seek(0)
        yield output, checksum, size


def check_xlsx(stream):
    """Preflight ZIP sizes and worksheet cell/row addresses before openpyxl."""
    from defusedxml.ElementTree import iterparse
    from defusedxml.common import DefusedXmlException

    stream.seek(0)
    try:
        with zipfile.ZipFile(stream) as archive:
            members = archive.infolist()
            names = {m.filename for m in members}
            if len(members) > MAX_ZIP_ENTRIES or len(names) != len(members):
                raise invalid("Invalid or oversized Excel archive.")
            if sum(m.file_size for m in members) > MAX_EXPANDED_BYTES:
                raise invalid("Excel archive expands beyond 100 MiB.")
            if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
                raise invalid("Invalid XLSX workbook.")
            for member in members:
                path = PurePosixPath(member.filename)
                lower = member.filename.lower()
                if (path.is_absolute() or ".." in path.parts or "\\" in member.filename
                        or member.flag_bits & 1 or "vbaproject" in lower
                        or lower.startswith("xl/externallinks/")):
                    raise invalid("Unsafe or unsupported workbook structure.")
            worksheets = [m for m in members if re.fullmatch(r"xl/worksheets/[^/]+\.xml", m.filename)]
            if not worksheets or len(worksheets) > MAX_SHEETS:
                raise invalid("Unsupported number of worksheets.")
            for worksheet in worksheets:
                count = 0
                rows = 0
                with archive.open(worksheet) as xml:
                    for _, element in iterparse(xml, events=("end",)):
                        tag = element.tag.rsplit("}", 1)[-1]
                        if tag == "row":
                            rows += 1
                            if rows > MAX_SHEET_SCAN_ROWS or int(element.get("r", rows)) > MAX_SHEET_SCAN_ROWS:
                                raise invalid("Worksheet exceeds the row limit.")
                        elif tag == "c":
                            count += 1
                            addr = element.get("r", "")
                            match = re.fullmatch(r"([A-Z]+)([1-9][0-9]*)", addr)
                            if not match or count > MAX_CELLS:
                                raise invalid("Worksheet contains too many or invalid cells.")
                            col = 0
                            for char in match[1]:
                                col = col * 26 + ord(char) - 64
                            if col > MAX_COLUMNS or int(match[2]) > MAX_SHEET_SCAN_ROWS:
                                raise invalid("Worksheet exceeds the supported dimensions.")
                        element.clear()
    except (zipfile.BadZipFile, OSError, ValueError, DefusedXmlException, SyntaxError) as exc:
        raise invalid("Invalid or unsafe XLSX file.") from exc
    finally:
        stream.seek(0)


@contextmanager
def workbook(stream):
    from openpyxl import load_workbook
    check_xlsx(stream)
    try:
        book = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
    except Exception as exc:
        raise invalid("Unable to read XLSX workbook.") from exc
    try:
        if len(book.sheetnames) > MAX_SHEETS or not book.worksheets:
            raise invalid("Unsupported number of worksheets.")
        yield book
    finally:
        book.close()


def inspect_file(stream, file_type):
    if file_type == "xlsx":
        with workbook(stream) as book:
            return [sheet.title for sheet in book.worksheets if sheet.sheet_state == "visible"]
    # Decode strictly later using the user-selected encoding. Reject binary NULs now.
    stream.seek(0)
    if b"\x00" in stream.read(MAX_FILE_BYTES + 1):
        raise invalid("CSV must be a supported text encoding, not binary data.")
    stream.seek(0)
    return ["CSV"]


def normalize_cell(value):
    if value is None:
        return None
    if isinstance(value, (date, datetime, time)):
        value = value.isoformat()
    elif isinstance(value, bool):
        return value
    elif isinstance(value, (int, float)):
        # Keep numeric IDs and values as strings (no JSON NaN/Infinity).
        value = str(value)
    elif not isinstance(value, str):
        raise invalid("Unsupported cell value.")
    if "\x00" in value or len(value) > MAX_CELL_LENGTH:
        raise invalid("A cell contains invalid or excessively long text.")
    return value


def csv_rows(stream, *, encoding, delimiter):
    if encoding not in CSV_ENCODINGS or delimiter not in CSV_DELIMITERS:
        raise invalid("Unsupported CSV encoding or delimiter.")
    stream.seek(0)
    wrapper = io.TextIOWrapper(stream, encoding=encoding, errors="strict", newline="")
    try:
        reader = csv.reader(wrapper, delimiter=delimiter, strict=True)
        for number, row in enumerate(reader, 1):
            if len(row) > MAX_COLUMNS:
                raise invalid("CSV exceeds the column limit.")
            yield number, [normalize_cell(value) for value in row], {}
    except (UnicodeError, csv.Error) as exc:
        raise invalid("Malformed CSV or incorrect encoding/delimiter.") from exc
    finally:
        wrapper.detach()


def xlsx_rows(stream, sheet_name):
    from openpyxl.styles.numbers import is_datetime
    with workbook(stream) as book:
        if sheet_name not in [sheet.title for sheet in book.worksheets if sheet.sheet_state == "visible"]:
            raise invalid("Select a visible worksheet.")
        sheet = book[sheet_name]
        # XML was bounded in check_xlsx; dimensions reported by Excel may be stale.
        sheet.reset_dimensions()
        for number, cells in enumerate(sheet.iter_rows(), 1):
            values, errors = [], {}
            for index, cell in enumerate(cells, 1):
                if cell.data_type in ("f", "e"):
                    errors[f"column_{index}"] = "Formula/error cells cannot be imported; paste values instead."
                    values.append(None)
                else:
                    value = cell.value
                    if isinstance(value, datetime) and is_datetime(cell.number_format) == "date":
                        value = value.date()
                    values.append(normalize_cell(value))
            yield number, values, errors


def header_key(value):
    return re.sub(r"[\s_]+", " ", str(value or "").strip().casefold())


def read_sheet(stream, *, file_type, sheet, header_row=None, encoding="utf-8-sig", delimiter=","):
    iterator = (xlsx_rows(stream, sheet) if file_type == "xlsx"
                else csv_rows(stream, encoding=encoding, delimiter=delimiter))
    headers, records, total_cells, payload_bytes = None, [], 0, 0
    for number, values, errors in iterator:
        if number > MAX_SHEET_SCAN_ROWS:
            raise invalid("Sheet exceeds the import row limit.")
        total_cells += len(values)
        if total_cells > MAX_CELLS:
            raise invalid("Sheet exceeds the cell limit.")
        blank = not errors and all(value is None or value == "" for value in values)
        if headers is None:
            if header_row is not None and number < header_row:
                continue
            if header_row is None and blank and number < MAX_HEADER_SCAN:
                continue
            if blank or errors or len(values) > MAX_COLUMNS:
                raise invalid("Invalid header row.")
            headers = [str(value).strip() if value is not None and value != "" else f"Column {i}"
                       for i, value in enumerate(values, 1)]
            if any(len(h) > MAX_HEADER_LENGTH for h in headers) or len({header_key(h) for h in headers}) != len(headers):
                raise invalid("Headers must be unique and at most 255 characters.")
            continue
        if blank:
            continue
        if len(records) >= MAX_ROWS:
            raise invalid("Maximum 2,000 data rows per import.")
        if len(values) > len(headers) and any(value is not None and value != "" for value in values[len(headers):]):
            errors["row"] = "Row contains values outside the header columns."
        data = {header: values[i] if i < len(values) else None for i, header in enumerate(headers)}
        payload_bytes += sum(len(str(v).encode("utf-8")) for v in data.values() if v is not None)
        if payload_bytes > MAX_PAYLOAD_BYTES:
            raise invalid("Decoded sheet exceeds the import payload limit.")
        records.append((number, data, errors))
    if headers is None or not records:
        raise invalid("No data rows found.")
    return headers, records
