from celery import shared_task

from .preview_services import process_preview


@shared_task(ignore_result=True)
def generate_media_preview(blob_id):
    return process_preview(blob_id)
