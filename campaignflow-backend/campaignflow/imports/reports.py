import csv
import json

from django.http import StreamingHttpResponse

from .enums import ImportAction
from .selectors import ImportSelector


class Echo:
    def write(self, value):
        return value


def safe_csv_cell(value):
    text = str(value if value is not None else "")
    # Prevent formula injection when an error CSV is opened in Excel.
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\r", "\t", "\n")):
        return "'" + text
    return text


def error_report(job, revision=None):
    revision = job.preview_revision if revision is None else revision
    writer = csv.writer(Echo())

    def lines():
        yield "\ufeff" + writer.writerow(["row", "action", "target_id", "errors"])
        for row in ImportSelector.rows(job, revision=revision).filter(action=ImportAction.ERROR).iterator(chunk_size=200):
            yield writer.writerow([safe_csv_cell(value) for value in (row.row_number, row.action, row.target_id,
                json.dumps(row.errors, ensure_ascii=False))])
        if revision == job.preview_revision and job.summary.get("execution_error"):
            details = job.summary["execution_error"]
            yield writer.writerow([safe_csv_cell(value) for value in ("execution", "error", "",
                                  json.dumps(details, ensure_ascii=False))])
    response = StreamingHttpResponse(lines(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="import-{job.pk}-errors.csv"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
