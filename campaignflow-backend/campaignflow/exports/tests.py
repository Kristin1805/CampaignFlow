import csv
from datetime import datetime, timedelta, timezone as utc_timezone
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.campaigns.models import Campaign
from campaignflow.organization.models import Workspace, WorkspaceMember

from .enums import ExportStatus
from .exceptions import ExportLimitExceeded, ExportStateConflict, ExportExpired
from .generators.base import ExportColumn, ExportWorksheet
from .generators.csv import CSVExportGenerator
from .generators.excel import ExcelExportGenerator
from .selectors import ExportSelector
from .serializers import ExportCreateSerializer
from .services import ExportService


class ExportGeneratorTests(SimpleTestCase):
    def worksheet(self, value, name="Data"):
        return ExportWorksheet(name=name, columns=[ExportColumn("value", "Value")], rows=[(value,)])

    def test_csv_escapes_formula_and_has_bom(self):
        buffer = BytesIO()
        count = CSVExportGenerator().generate(destination=buffer, worksheets=[self.worksheet("  =1+1")])
        self.assertEqual(count, 1)
        self.assertTrue(buffer.getvalue().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(list(csv.reader(StringIO(buffer.getvalue().decode("utf-8-sig"))))[1], ["'  =1+1"])

    def test_xlsx_formula_is_literal_and_sheet_names_unique(self):
        buffer = BytesIO()
        count = ExcelExportGenerator().generate(destination=buffer, worksheets=[self.worksheet("=1+1", "Test/Sheet"), self.worksheet("Здравей", "test_sheet")])
        self.assertEqual(count, 2)
        workbook = load_workbook(BytesIO(buffer.getvalue()), read_only=True)
        try:
            self.assertEqual(len(workbook.sheetnames), 2)
            cell = list(workbook.worksheets[0].rows)[1][0]
            self.assertEqual(cell.value, "=1+1")
            self.assertEqual(cell.data_type, "s")
            self.assertEqual(list(workbook.worksheets[1].values)[1][0], "Здравей")
        finally:
            workbook.close()

    def test_oversized_excel_cell_fails(self):
        with self.assertRaises(ExportLimitExceeded):
            ExcelExportGenerator().generate(destination=BytesIO(), worksheets=[self.worksheet("a" * 32768)])

    def test_csv_datetime_keeps_workspace_offset(self):
        buffer = BytesIO()
        CSVExportGenerator().generate(destination=buffer, worksheets=[self.worksheet(datetime(2026, 12, 1, 10, tzinfo=utc_timezone.utc))], timezone_name="Europe/Sofia")
        self.assertIn("2026-12-01 12:00:00+02:00", buffer.getvalue().decode("utf-8-sig"))

    @override_settings(EXPORT_MAX_RECORDS=1)
    def test_actual_record_limit(self):
        worksheet = ExportWorksheet("Data", [ExportColumn("value", "Value")], [(1,), (2,)])
        with self.assertRaises(ExportLimitExceeded):
            CSVExportGenerator().generate(destination=BytesIO(), worksheets=[worksheet])


class ExportServiceTests(TransactionTestCase):
    def setUp(self):
        def user(name):
            return get_user_model().objects.create_user(email=f"{name}@example.test", nickname=name, first_name="Export", last_name="Test", password="Example-test-pass-98")
        self.owner, self.other, self.guest = user("owner"), user("other"), user("guest")
        self.workspace = Workspace.objects.create(name="Exports", created_by=self.owner)
        self.foreign_workspace = Workspace.objects.create(name="Other", created_by=self.other)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.owner, role=WorkspaceMember.Role.ADMIN)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.other, role=WorkspaceMember.Role.MANAGER)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.guest, role=WorkspaceMember.Role.GUEST)
        WorkspaceMember.objects.create(workspace=self.foreign_workspace, user=self.other, role=WorkspaceMember.Role.ADMIN)
        self.campaign = Campaign.objects.create(workspace=self.workspace, name="Allowed", created_by=self.owner)
        self.foreign_campaign = Campaign.objects.create(workspace=self.foreign_workspace, name="Forbidden", created_by=self.other)

    def data(self, **overrides):
        payload = {"format": "csv", "worksheets": [{"export_type": "campaigns", "columns": ["record_id", "name"]}], "request_key": str(uuid4()), "background": True, **overrides}
        serializer = ExportCreateSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @patch("campaignflow.exports.services.enqueue")
    def test_idempotency_and_cancel(self, enqueue):
        data = self.data()
        job = ExportService.create(workspace_id=self.workspace.pk, user=self.owner, data=data)
        duplicate = ExportService.create(workspace_id=self.workspace.pk, user=self.owner, data=data)
        self.assertEqual(job.pk, duplicate.pk)
        self.assertEqual(enqueue.call_count, 1)
        with self.assertRaises(ExportStateConflict):
            ExportService.create(workspace_id=self.workspace.pk, user=self.owner, data={**data, "delimiter": ";"})
        cancelled = ExportService.cancel(workspace_id=self.workspace.pk, user=self.owner, job_id=job.pk)
        self.assertEqual(cancelled.status, ExportStatus.CANCELLED)
        self.assertEqual(ExportService.run_queued(workspace_id=self.workspace.pk, job_id=job.pk).status, ExportStatus.CANCELLED)

    @patch("campaignflow.exports.services.enqueue")
    def test_scope_and_permissions(self, enqueue):
        with self.assertRaises(PermissionDenied):
            ExportService.create(workspace_id=self.workspace.pk, user=self.guest, data=self.data())
        with self.assertRaises(NotFound):
            ExportService.create(workspace_id=self.workspace.pk, user=self.owner, data=self.data(campaign_id=str(self.foreign_campaign.pk)))
        job = ExportService.create(workspace_id=self.workspace.pk, user=self.owner, data=self.data())
        with self.assertRaises(NotFound):
            ExportSelector.job(self.workspace.pk, self.other, job.pk)
        with self.assertRaises(NotFound):
            ExportSelector.job(self.foreign_workspace.pk, self.owner, job.pk)

    @patch("campaignflow.exports.services.enqueue")
    def test_worker_claim_is_exclusive(self, enqueue):
        job = ExportService.create(workspace_id=self.workspace.pk, user=self.owner, data=self.data())
        _, token = ExportService.claim(workspace_id=self.workspace.pk, job_id=job.pk)
        _, duplicate_token = ExportService.claim(workspace_id=self.workspace.pk, job_id=job.pk)
        self.assertIsNotNone(token)
        self.assertIsNone(duplicate_token)

    def test_generation_download_and_expiration(self):
        with TemporaryDirectory() as location:
            from django.core.files.storage import FileSystemStorage
            storage = FileSystemStorage(location=location)
            with patch("campaignflow.exports.storage.private_storage", return_value=storage), patch("campaignflow.exports.services.private_storage", return_value=storage):
                job = ExportService.create(workspace_id=self.workspace.pk, user=self.owner, data=self.data(background=False))
                self.assertEqual(job.status, ExportStatus.COMPLETED, job.error)
                response = ExportService.download(workspace_id=self.workspace.pk, user=self.owner, job_id=job.pk)
                try:
                    output = b"".join(response.streaming_content).decode("utf-8-sig")
                    self.assertIn("Allowed", output)
                    self.assertNotIn("Forbidden", output)
                finally:
                    response.close()
                job.expires_at = timezone.now() - timedelta(seconds=1)
                job.save(update_fields=["expires_at"])
                with self.assertRaises(ExportExpired):
                    ExportService.download(workspace_id=self.workspace.pk, user=self.owner, job_id=job.pk)
                self.assertTrue(ExportService.expire(workspace_id=self.workspace.pk, job_id=job.pk))
                job.refresh_from_db()
                self.assertEqual(job.status, ExportStatus.EXPIRED)
                self.assertIsNone(job.storage_key)
