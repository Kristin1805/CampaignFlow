import uuid
from django.db import migrations, models
from django.db.models import Q, F
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [('organization', '0001_initial')]
    operations = [
        migrations.CreateModel(
            name='NotificationEvent',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('workspace', models.ForeignKey('organization.Workspace', on_delete=models.CASCADE, related_name='notification_events', db_index=False)),
                ('event_type', models.CharField(max_length=32, choices=[('task_assigned', 'Task assigned'), ('task_status', 'Task status changed'), ('task_due', 'Task deadline approaching'), ('task_overdue', 'Task overdue'), ('campaign_milestone', 'Campaign milestone approaching'), ('campaign_overdue', 'Campaign deadline passed'), ('content_assigned', 'Content assigned'), ('content_status', 'Content status changed'), ('content_due', 'Publication approaching'), ('content_overdue', 'Publication overdue'), ('document_assigned', 'Document assigned'), ('document_version', 'New document version'), ('approval_requested', 'New approval request'), ('approval_review', 'Approval stage ready for review'), ('approval_decision', 'Approval decision recorded'), ('approval_approved', 'Approval completed'), ('approval_changes', 'Changes requested'), ('approval_cancelled', 'Approval cancelled'), ('approval_superseded', 'Approval outdated'), ('task_approval_review', 'Task ready for review'), ('task_approval_result', 'Task approval result'), ('comment', 'New comment'), ('reply', 'New reply'), ('mention', 'You were mentioned'), ('media_ready', 'Media preview ready'), ('media_failed', 'Media preview failed'), ('member_joined', 'Workspace member joined')])),
                ('resource_type', models.CharField(max_length=24, choices=[('task', 'Task'), ('campaign', 'Campaign'), ('content', 'Content'), ('document', 'Document'), ('approval', 'Approval request'), ('review', 'Review assignment'), ('task_approval', 'Task approval'), ('comment', 'Comment'), ('task_comment', 'Task comment'), ('media', 'Media version'), ('membership', 'Workspace membership')])),
                ('resource_id', models.UUIDField()),
                ('audience', models.CharField(max_length=20, choices=[('internal', 'Internal'), ('client_allowed', 'Authorized client reviewer allowed'), ('personal', 'Personal membership')], default='internal')),
                ('actor_id', models.UUIDField(null=True, blank=True)),
                ('recipient_hint', models.UUIDField(null=True, blank=True)),
                ('payload', models.JSONField(default=dict, blank=True)),
                ('dedupe_key', models.CharField(max_length=64, unique=True, null=True, blank=True)),
                ('status', models.CharField(max_length=12, choices=[('pending', 'Pending'), ('done', 'Processed'), ('failed', 'Failed')], default='pending')),
                ('attempts', models.PositiveSmallIntegerField(default=0)),
                ('available_at', models.DateTimeField(default=timezone.now)),
                ('created_at', models.DateTimeField(default=timezone.now)),
                ('processed_at', models.DateTimeField(null=True, blank=True)),
                ('error_code', models.CharField(max_length=80, blank=True, default='')),
            ],
            options={
                'indexes': [models.Index(fields=['available_at', 'id'], condition=Q(status='pending'), name='ntf_event_pending_idx'), models.Index(fields=['workspace', 'created_at'], name='ntf_event_ws_date_idx'), models.Index(fields=['processed_at', 'id'], name='ntf_event_cleanup_idx')],
                'constraints': [models.CheckConstraint(condition=Q(event_type__in=['task_assigned', 'task_status', 'task_due', 'task_overdue', 'campaign_milestone', 'campaign_overdue', 'content_assigned', 'content_status', 'content_due', 'content_overdue', 'document_assigned', 'document_version', 'approval_requested', 'approval_review', 'approval_decision', 'approval_approved', 'approval_changes', 'approval_cancelled', 'approval_superseded', 'task_approval_review', 'task_approval_result', 'comment', 'reply', 'mention', 'media_ready', 'media_failed', 'member_joined']), name='ntf_event_type_valid'), models.CheckConstraint(condition=Q(resource_type__in=['task', 'campaign', 'content', 'document', 'approval', 'review', 'task_approval', 'comment', 'task_comment', 'media', 'membership']), name='ntf_resource_type_valid'), models.CheckConstraint(condition=Q(audience__in=['internal', 'client_allowed', 'personal']), name='ntf_audience_valid'), models.CheckConstraint(condition=Q(status__in=['pending', 'done', 'failed']), name='ntf_event_status_valid'), models.CheckConstraint(condition=Q(status='pending', processed_at__isnull=True) | Q(status__in=['done', 'failed'], processed_at__isnull=False), name='ntf_event_processed_valid')],
            },
        ),
        migrations.CreateModel(
            name='NotificationPreference',
            fields=[
                ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ('member', models.ForeignKey('organization.WorkspaceMember', on_delete=models.CASCADE, related_name='notification_preferences', db_index=False)),
                ('category', models.CharField(max_length=24, choices=[('tasks', 'Tasks'), ('campaigns', 'Campaigns'), ('content', 'Content'), ('documents', 'Documents'), ('approvals', 'Approvals'), ('comments', 'Comments and mentions'), ('media', 'Media'), ('organization', 'Organization')])),
                ('in_app', models.BooleanField(default=True)),
                ('email_mode', models.CharField(max_length=12, choices=[('off', 'Disabled'), ('immediate', 'Immediate'), ('daily', 'Daily digest'), ('weekly', 'Weekly digest'), ('invitation', 'Invitation')], default='off')),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=['member', 'category'], name='ntf_member_category_uniq'), models.CheckConstraint(condition=Q(category__in=['tasks', 'campaigns', 'content', 'documents', 'approvals', 'comments', 'media', 'organization']), name='ntf_pref_category_valid'), models.CheckConstraint(condition=Q(email_mode__in=['off', 'immediate', 'daily', 'weekly']), name='ntf_pref_email_mode_valid')],
            },
        ),
        migrations.CreateModel(
            name='NotificationReminderSettings',
            fields=[
                ('member', models.OneToOneField('organization.WorkspaceMember', primary_key=True, serialize=False, on_delete=models.CASCADE, related_name='notification_reminder_settings')),
                ('enabled', models.BooleanField(default=True)),
                ('first_hours', models.PositiveSmallIntegerField(default=24, validators=[MinValueValidator(1), MaxValueValidator(168)])),
                ('second_hours', models.PositiveSmallIntegerField(default=2, null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(168)])),
                ('overdue', models.BooleanField(default=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'constraints': [models.CheckConstraint(condition=Q(first_hours__gte=1, first_hours__lte=168), name='ntf_reminder_first_valid'), models.CheckConstraint(condition=Q(second_hours__isnull=True) | Q(second_hours__gte=1, second_hours__lt=F('first_hours')), name='ntf_reminder_second_valid')],
            },
        ),
        migrations.CreateModel(
            name='EmailDelivery',
            fields=[
                ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ('workspace', models.ForeignKey('organization.Workspace', on_delete=models.CASCADE, related_name='notification_deliveries', db_index=False)),
                ('member', models.ForeignKey('organization.WorkspaceMember', on_delete=models.CASCADE, related_name='notification_deliveries', null=True, blank=True)),
                ('invitation', models.ForeignKey('organization.WorkspaceInvitation', on_delete=models.CASCADE, related_name='notification_deliveries', null=True, blank=True)),
                ('mode', models.CharField(max_length=12, choices=[('off', 'Disabled'), ('immediate', 'Immediate'), ('daily', 'Daily digest'), ('weekly', 'Weekly digest'), ('invitation', 'Invitation')])),
                ('dedupe_key', models.CharField(max_length=64, unique=True)),
                ('status', models.CharField(max_length=12, choices=[('pending', 'Pending'), ('sending', 'Sending'), ('sent', 'Sent'), ('failed', 'Failed'), ('suppressed', 'Suppressed'), ('uncertain', 'Delivery uncertain')], default='pending')),
                ('due_at', models.DateTimeField()),
                ('available_at', models.DateTimeField()),
                ('attempts', models.PositiveSmallIntegerField(default=0)),
                ('claim_id', models.UUIDField(null=True, blank=True)),
                ('lease_until', models.DateTimeField(null=True, blank=True)),
                ('encrypted_token', models.TextField(blank=True, default='', editable=False)),
                ('error_code', models.CharField(max_length=80, blank=True, default='')),
                ('created_at', models.DateTimeField(default=timezone.now)),
                ('finished_at', models.DateTimeField(null=True, blank=True)),
            ],
            options={
                'indexes': [models.Index(fields=['available_at', 'id'], condition=Q(status='pending'), name='ntf_mail_pending_idx'), models.Index(fields=['lease_until', 'id'], condition=Q(status='sending'), name='ntf_mail_lease_idx'), models.Index(fields=['workspace', 'created_at'], name='ntf_mail_ws_date_idx'), models.Index(fields=['finished_at', 'id'], name='ntf_mail_cleanup_idx')],
                'constraints': [models.CheckConstraint(condition=Q(mode='invitation', invitation__isnull=False, member__isnull=True) | Q(mode__in=['immediate', 'daily', 'weekly'], invitation__isnull=True, member__isnull=False), name='ntf_mail_recipient_valid'), models.CheckConstraint(condition=Q(status__in=['pending', 'sending', 'sent', 'failed', 'suppressed', 'uncertain']), name='ntf_mail_status_valid'), models.CheckConstraint(condition=Q(status='sending', claim_id__isnull=False, lease_until__isnull=False) | ~Q(status='sending') & Q(claim_id__isnull=True, lease_until__isnull=True), name='ntf_mail_claim_valid'), models.CheckConstraint(condition=Q(status__in=['pending', 'sending'], finished_at__isnull=True) | Q(status__in=['sent', 'failed', 'suppressed', 'uncertain'], finished_at__isnull=False), name='ntf_mail_finished_valid'), models.CheckConstraint(condition=Q(mode='invitation', status__in=['pending', 'sending']) | Q(encrypted_token=''), name='ntf_mail_secret_valid')],
            },
        ),
        migrations.CreateModel(
            name='Notification',
            fields=[
                ('id', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ('event', models.ForeignKey('notifications.NotificationEvent', on_delete=models.CASCADE, related_name='notifications')),
                ('recipient', models.ForeignKey('organization.WorkspaceMember', on_delete=models.CASCADE, related_name='notifications', db_index=False)),
                ('category', models.CharField(max_length=24, choices=[('tasks', 'Tasks'), ('campaigns', 'Campaigns'), ('content', 'Content'), ('documents', 'Documents'), ('approvals', 'Approvals'), ('comments', 'Comments and mentions'), ('media', 'Media'), ('organization', 'Organization')])),
                ('in_app', models.BooleanField(default=True)),
                ('email_delivery', models.ForeignKey('notifications.EmailDelivery', on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications')),
                ('created_at', models.DateTimeField(default=timezone.now)),
                ('read_at', models.DateTimeField(null=True, blank=True)),
            ],
            options={
                'ordering': ['-created_at', '-id'],
                'indexes': [models.Index(fields=['recipient', '-created_at', '-id'], condition=Q(in_app=True), name='ntf_inbox_member_idx'), models.Index(fields=['recipient', '-created_at', '-id'], condition=Q(in_app=True, read_at__isnull=True), name='ntf_unread_member_idx'), models.Index(fields=['created_at', 'id'], name='ntf_inbox_cleanup_idx')],
                'constraints': [models.UniqueConstraint(fields=['event', 'recipient'], name='ntf_event_recipient_uniq'), models.CheckConstraint(condition=Q(category__in=['tasks', 'campaigns', 'content', 'documents', 'approvals', 'comments', 'media', 'organization']), name='ntf_inbox_category_valid'), models.CheckConstraint(condition=Q(read_at__isnull=True) | Q(read_at__gte=F('created_at')), name='ntf_read_date_valid')],
            },
        ),
        migrations.CreateModel(
            name='EmailAttempt',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('delivery', models.ForeignKey('notifications.EmailDelivery', on_delete=models.CASCADE, related_name='attempt_history')),
                ('number', models.PositiveSmallIntegerField()),
                ('claim_id', models.UUIDField(unique=True)),
                ('status', models.CharField(max_length=12, choices=[('started', 'Started'), ('sent', 'Sent'), ('retry', 'Retry scheduled'), ('failed', 'Failed'), ('suppressed', 'Suppressed'), ('uncertain', 'Delivery uncertain')], default='started')),
                ('started_at', models.DateTimeField(default=timezone.now)),
                ('finished_at', models.DateTimeField(null=True, blank=True)),
                ('error_code', models.CharField(max_length=80, blank=True, default='')),
            ],
            options={
                'constraints': [models.UniqueConstraint(fields=['delivery', 'number'], name='ntf_mail_attempt_uniq'), models.CheckConstraint(condition=Q(status__in=['started', 'sent', 'retry', 'failed', 'suppressed', 'uncertain']), name='ntf_attempt_status_valid'), models.CheckConstraint(condition=Q(status='started', finished_at__isnull=True) | ~Q(status='started') & Q(finished_at__isnull=False), name='ntf_attempt_end_valid')],
            },
        ),
        migrations.CreateModel(
            name='ReminderCursor',
            fields=[
                ('kind', models.CharField(max_length=24, primary_key=True, serialize=False)),
                ('last_id', models.UUIDField(null=True, blank=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
