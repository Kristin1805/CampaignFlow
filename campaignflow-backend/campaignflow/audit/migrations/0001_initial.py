import uuid
from django.contrib.postgres.fields import ArrayField
from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="AuditEvent",
            fields=[
                ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ('workspace_id', models.UUIDField()),
                ('campaign_id', models.UUIDField(null=True, blank=True)),
                ('client_id', models.UUIDField(null=True, blank=True)),
                ('actor_id', models.UUIDField(null=True, blank=True)),
                ('actor_member_id', models.UUIDField(null=True, blank=True)),
                ('actor_role', models.CharField(max_length=20, blank=True, default='')),
                ('request_id', models.UUIDField(null=True, blank=True)),
                ('source', models.CharField(max_length=12, choices=[('api', 'API'), ('admin', 'Django admin'), ('system', 'System / unattributed'), ('job', 'Background job'), ('command', 'Management command')])),
                ('resource_type', models.CharField(max_length=64)),
                ('resource_id', models.CharField(max_length=64)),
                ('action', models.CharField(max_length=24, choices=[('created', 'Created'), ('updated', 'Updated'), ('deleted', 'Deleted'), ('archived', 'Archived'), ('restored', 'Restored'), ('activated', 'Activated'), ('deactivated', 'Deactivated'), ('status_changed', 'Status changed'), ('role_changed', 'Role changed'), ('decision_recorded', 'Decision recorded'), ('version_created', 'Version created'), ('moved_out', 'Moved out of scope'), ('moved_in', 'Moved into scope'), ('exported', 'Audit log exported')])),
                ('changed_fields', ArrayField(models.CharField(max_length=64), default=list, blank=True)),
                ('before', models.JSONField(default=dict, blank=True)),
                ('after', models.JSONField(default=dict, blank=True)),
                ('occurred_at', models.DateTimeField(default=timezone.now, editable=False)),
                ('schema_version', models.PositiveSmallIntegerField(default=1, editable=False)),
            ],
            options={'ordering': ['-occurred_at', '-id'], 'indexes': [models.Index(fields=['workspace_id', '-occurred_at', '-id'], name='aud_ws_time_idx'), models.Index(fields=['workspace_id', 'resource_type', 'resource_id', '-occurred_at', '-id'], name='aud_ws_resource_idx'), models.Index(fields=['workspace_id', 'action', '-occurred_at', '-id'], name='aud_ws_action_idx'), models.Index(fields=['workspace_id', 'actor_id', '-occurred_at', '-id'], condition=Q(actor_id__isnull=False), name='aud_ws_actor_idx'), models.Index(fields=['workspace_id', 'campaign_id', '-occurred_at', '-id'], condition=Q(campaign_id__isnull=False), name='aud_ws_campaign_idx'), models.Index(fields=['workspace_id', 'client_id', '-occurred_at', '-id'], condition=Q(client_id__isnull=False), name='aud_ws_client_idx'), models.Index(fields=['workspace_id', 'request_id', '-occurred_at', '-id'], condition=Q(request_id__isnull=False), name='aud_ws_request_idx')], 'constraints': [models.CheckConstraint(condition=Q(action__in=['created', 'updated', 'deleted', 'archived', 'restored', 'activated', 'deactivated', 'status_changed', 'role_changed', 'decision_recorded', 'version_created', 'moved_out', 'moved_in', 'exported']), name='aud_action_valid'), models.CheckConstraint(condition=Q(source__in=['api', 'admin', 'system', 'job', 'command']), name='aud_source_valid'), models.CheckConstraint(condition=Q(schema_version__gte=1), name='aud_schema_valid'), models.CheckConstraint(condition=~Q(resource_type='') & ~Q(resource_id=''), name='aud_resource_present'), models.CheckConstraint(condition=Q(actor_member_id__isnull=True) | Q(actor_id__isnull=False), name='aud_actor_member_valid'), models.CheckConstraint(condition=Q(actor_member_id__isnull=True, actor_role='') | Q(actor_member_id__isnull=False, actor_role__in=['admin', 'manager', 'member', 'guest']), name='aud_actor_role_valid')]},
        ),
    ]
