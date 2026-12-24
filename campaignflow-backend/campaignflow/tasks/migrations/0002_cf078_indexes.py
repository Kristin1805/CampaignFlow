from django.db import migrations, models
from django.contrib.postgres.operations import AddIndexConcurrently

class Migration(migrations.Migration):
    atomic = False
    dependencies = [('tasks', "0001_initial")]
    operations = [AddIndexConcurrently(model_name='task', index=models.Index(fields=['campaign', 'due_at', 'id'], name='task_campaign_due_idx'))]
