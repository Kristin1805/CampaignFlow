from django.db import migrations, models
from django.contrib.postgres.operations import AddIndexConcurrently

class Migration(migrations.Migration):
    atomic = False
    dependencies = [('campaigns', "0001_initial")]
    operations = [AddIndexConcurrently(model_name='campaign', index=models.Index(fields=['workspace', 'is_archived', 'status', '-created_at', 'id'], name='campaign_ws_status_date_idx'))]
