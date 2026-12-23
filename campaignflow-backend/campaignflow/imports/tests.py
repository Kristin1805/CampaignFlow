from datetime import datetime
from io import BytesIO

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from .mapping import fingerprint, parse_datetime, document_value, suggested_mapping
from .parsers import read_sheet
from .enums import ImportTarget
from .reports import safe_csv_cell


class ParserTests(SimpleTestCase):
    def csv(self, data, **kwargs):
        return read_sheet(BytesIO(data.encode("utf-8")), file_type="csv", sheet="CSV", **kwargs)

    def test_csv_quoted_caption_and_blank_row(self):
        headers, rows = self.csv('Title,Copy\nPost 1,"Hello, world"\n\nPost 2,Caption\n')
        self.assertEqual(headers, ["Title", "Copy"])
        self.assertEqual(rows[0][1]["Copy"], "Hello, world")
        self.assertEqual([row[0] for row in rows], [2, 4])

    def test_duplicate_headers(self):
        with self.assertRaises(ValidationError):
            self.csv("Title,title\nA,B\n")

    def test_semicolon(self):
        headers, rows = self.csv("Date;Title\n01.12.2026;Post 1\n", delimiter=";")
        self.assertEqual(headers, ["Date", "Title"])
        self.assertEqual(rows[0][1]["Title"], "Post 1")

    def test_xlsx_date_and_formula(self):
        from openpyxl import Workbook

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "December"
        sheet.append(["Date", "Title"])
        sheet.append([datetime(2026, 12, 1), "Post 1"])
        sheet["A2"].number_format = "dd.mm.yyyy"
        sheet.append(["2026-12-02", "=1+1"])
        stream = BytesIO()
        workbook.save(stream)
        workbook.close()
        headers, rows = read_sheet(stream, file_type="xlsx", sheet="December")
        self.assertEqual(headers, ["Date", "Title"])
        self.assertEqual(rows[0][1]["Date"], "2026-12-01")
        self.assertIn("column_2", rows[1][2])


class MappingTests(SimpleTestCase):
    def test_automatic_mapping(self):
        self.assertEqual(suggested_mapping(ImportTarget.CONTENT, ["Дата", "Копирайтинг", "Visual"]),
                         {"Дата": "publication_at", "Копирайтинг": "copy", "Visual": "media_version_ids"})

    def test_date_only(self):
        value = parse_datetime("01.12.2026", "dmy_dot", "Europe/Sofia")
        self.assertEqual(value.isoformat(), "2026-12-01T09:00:00+02:00")

    def test_ambiguous_time(self):
        with self.assertRaises(ValidationError):
            parse_datetime("2026-10-25T03:30:00", "iso", "Europe/Sofia")

    def test_integer(self):
        config = {"date_format": "iso", "default_time": "09:00"}
        self.assertEqual(document_value({"type": "integer"}, "2.0", config, "Europe/Sofia"), 2)
        with self.assertRaises(ValidationError):
            document_value({"type": "integer"}, "2.5", config, "Europe/Sofia")

    def test_digest_is_order_independent_for_dicts(self):
        self.assertEqual(fingerprint({"x": 1, "y": True}), fingerprint({"y": True, "x": 1}))

    def test_csv_formula_escaping(self):
        self.assertEqual(safe_csv_cell(" =1+1"), "' =1+1")
        self.assertEqual(safe_csv_cell("normal text"), "normal text")
