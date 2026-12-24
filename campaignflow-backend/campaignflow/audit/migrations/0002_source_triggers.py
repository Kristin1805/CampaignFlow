"""Frozen CF-076 trigger definitions; never import current models into this migration."""
from django.db import migrations

REQUIRED_COLUMNS = {'organization_workspace': ['id', 'timezone', 'working_hours_per_day', 'name', 'working_days'],
 'organization_workspacemember': ['id', 'workspace_id', 'user_id', 'role'],
 'organization_workspaceinvitation': ['id',
                                      'workspace_id',
                                      'role',
                                      'status',
                                      'invited_by_id',
                                      'accepted_by_id',
                                      'expires_at',
                                      'accepted_at',
                                      'revoked_at',
                                      'email'],
 'organization_workspacememberskill': ['id', 'workspace_member_id', 'skill_id'],
 'organization_workspacememberavailability': ['id', 'workspace_member_id', 'working_hours_per_day', 'working_days'],
 'organization_workspacemembertimeoff': ['id', 'workspace_member_id', 'start_date', 'end_date', 'reason'],
 'clients_client': ['id', 'workspace_id', 'is_archived', 'archived_at', 'created_by_id', 'name', 'description'],
 'campaigns_campaign': ['id',
                        'workspace_id',
                        'client_id',
                        'status',
                        'starts_on',
                        'ends_on',
                        'launch_at',
                        'revision',
                        'is_archived',
                        'archived_at',
                        'created_by_id',
                        'name',
                        'description',
                        'goal',
                        'budget_total'],
 'tasks_task': ['id',
                'campaign_id',
                'assignee_id',
                'required_skill_id',
                'status',
                'priority',
                'estimated_hours',
                'actual_hours',
                'due_at',
                'planned_start',
                'planned_end',
                'latest_start_at',
                'is_critical',
                'slack_hours',
                'title',
                'description'],
 'tasks_taskdependency': ['id', 'task_id', 'depends_on_task_id', 'lag_hours'],
 'tasks_taskcomment': ['id', 'task_id', 'author_id', 'is_deleted', 'deleted_at', 'content'],
 'content_contentplatform': ['id', 'workspace_id', 'is_default', 'code', 'name'],
 'content_contentformat': ['id', 'workspace_id', 'is_default', 'code', 'name'],
 'content_contentitem': ['id',
                         'campaign_id',
                         'platform_id',
                         'content_format_id',
                         'assignee_id',
                         'related_task_id',
                         'status',
                         'approval_revision',
                         'publication_at',
                         'published_at',
                         'is_archived',
                         'archived_at',
                         'created_by_id',
                         'updated_by_id',
                         'title',
                         'topic',
                         'description',
                         'copy',
                         'creative_instructions',
                         'cta',
                         'destination_url',
                         'utm_url',
                         'hashtags',
                         'internal_notes'],
 'documents_taskattachment': ['id',
                              'task_id',
                              'uploaded_by_id',
                              'file_size',
                              'is_deleted',
                              'deleted_at',
                              'original_filename'],
 'documents_documenttemplate': ['id',
                                'workspace_id',
                                'category',
                                'is_system',
                                'is_archived',
                                'latest_version',
                                'created_by_id',
                                'updated_by_id',
                                'archived_at',
                                'name',
                                'code',
                                'description',
                                'draft_structure'],
 'documents_documenttemplateversion': ['id',
                                       'template_id',
                                       'version',
                                       'category',
                                       'published_by_id',
                                       'published_at',
                                       'name',
                                       'description',
                                       'structure',
                                       'change_summary'],
 'documents_document': ['id',
                        'campaign_id',
                        'template_version_id',
                        'owner_id',
                        'status',
                        'period_start',
                        'period_end',
                        'revision',
                        'latest_version',
                        'is_archived',
                        'archived_at',
                        'category',
                        'created_by_id',
                        'updated_by_id',
                        'title',
                        'description',
                        'structure_snapshot',
                        'content'],
 'documents_documenttable': ['id', 'document_id', 'schema_revision', 'section_id', 'columns', 'settings'],
 'documents_documenttablerow': ['id', 'table_id', 'position', 'revision', 'values'],
 'documents_documentversion': ['id',
                               'document_id',
                               'version_number',
                               'document_revision',
                               'storage_type',
                               'operation_type',
                               'change_count',
                               'schema_version',
                               'created_by_id',
                               'restored_from_id',
                               'summary',
                               'description'],
 'approvals_taskapproval': ['id',
                            'task_id',
                            'requested_by_id',
                            'reviewer_id',
                            'status',
                            'decided_by_id',
                            'decided_at',
                            'cancelled_at',
                            'submission_message',
                            'decision_comment'],
 'approvals_clientrevieweraccess': ['id', 'client_id', 'member_id', 'granted_by_id', 'is_active', 'revoked_at'],
 'approvals_approvalworkflow': ['id',
                                'workspace_id',
                                'client_id',
                                'target_type',
                                'revision',
                                'is_active',
                                'created_by_id',
                                'name',
                                'description'],
 'approvals_approvalworkflowstage': ['id', 'workflow_id', 'position', 'stage_type', 'policy', 'name'],
 'approvals_approvalworkflowstagereviewer': ['id', 'stage_id', 'member_id'],
 'approvals_approvalrequest': ['id',
                               'workspace_id',
                               'campaign_id',
                               'client_id',
                               'workflow_id',
                               'workflow_revision',
                               'target_type',
                               'content_item_id',
                               'content_revision',
                               'document_id',
                               'document_version_id',
                               'previous_request_id',
                               'status',
                               'requested_by_id',
                               'cancelled_by_id',
                               'completed_at',
                               'workflow_name',
                               'submission_message',
                               'cancellation_reason'],
 'approvals_approvalrequeststage': ['id',
                                    'request_id',
                                    'source_stage_id',
                                    'position',
                                    'stage_type',
                                    'policy',
                                    'status',
                                    'started_at',
                                    'completed_at',
                                    'name'],
 'approvals_approvalrequestreviewer': ['id', 'stage_id', 'member_id', 'status', 'activated_at', 'completed_at'],
 'approvals_approvaldecision': ['id', 'reviewer_id', 'decided_by_id', 'decision', 'comment'],
 'comments_commentthread': ['id',
                            'workspace_id',
                            'campaign_id',
                            'target_type',
                            'content_item_id',
                            'content_revision',
                            'document_id',
                            'document_version_id',
                            'approval_request_id',
                            'visibility',
                            'anchor_type',
                            'status',
                            'resolved_by_id',
                            'resolved_at',
                            'revision',
                            'created_by_id',
                            'content_field',
                            'section_id',
                            'table_id',
                            'row_id',
                            'column_id',
                            'start_offset',
                            'end_offset',
                            'quoted_text'],
 'comments_comment': ['id',
                      'thread_id',
                      'author_id',
                      'is_initial',
                      'edited_at',
                      'is_deleted',
                      'deleted_by_id',
                      'deleted_at',
                      'revision',
                      'body'],
 'media_mediablob': ['id', 'workspace_id', 'kind', 'size', 'preview_status'],
 'media_mediaasset': ['id',
                      'workspace_id',
                      'campaign_id',
                      'client_id',
                      'created_by_id',
                      'latest_revision',
                      'is_archived',
                      'archived_at',
                      'name'],
 'media_mediaassetversion': ['id', 'asset_id', 'blob_id', 'revision', 'uploaded_by_id', 'original_filename'],
 'media_mediacollection': ['id',
                           'content_item_id',
                           'document_id',
                           'document_version_id',
                           'target_revision',
                           'created_by_id'],
 'media_mediacollectionentry': ['id', 'collection_id', 'version_id', 'position'],
 'media_mediapostingplan': ['id', 'campaign_id', 'client_id', 'created_by_id', 'name'],
 'media_mediapostingplanslot': ['id', 'plan_id', 'content_item_id', 'number'],
 'media_creativetaskmapping': ['id', 'task_id', 'plan_id', 'created_by_id'],
 'media_taskmediaattachment': ['id',
                               'task_id',
                               'version_id',
                               'uploaded_by_id',
                               'is_archived',
                               'archived_at',
                               'mapping_status',
                               'mapped_content_id',
                               'mapped_position',
                               'mapping_reason'],
 'imports_importjob': ['id',
                       'workspace_id',
                       'campaign_id',
                       'client_id',
                       'document_id',
                       'table_id',
                       'target',
                       'status',
                       'source_size',
                       'file_type',
                       'preview_revision',
                       'target_schema_revision',
                       'created_by_id',
                       'executed_by_id',
                       'cancelled_by_id',
                       'queued_at',
                       'finished_at',
                       'source_filename',
                       'config',
                       'sheets'],
 'exports_exportjob': ['id',
                       'workspace_id',
                       'campaign_id',
                       'client_id',
                       'requested_by_id',
                       'format',
                       'status',
                       'expiry_hours',
                       'started_at',
                       'finished_at',
                       'expires_at',
                       'file_size',
                       'config'],
 'optimizer_optimizationrun': ['id',
                               'campaign_id',
                               'requested_by_id',
                               'feasible',
                               'makespan_hours',
                               'risk',
                               'duration_ms',
                               'campaign_revision',
                               'applied_campaign_revision',
                               'applied_at',
                               'engine_version'],
 'utm_utmtemplate': ['id',
                     'workspace_id',
                     'revision',
                     'is_archived',
                     'archived_at',
                     'created_by_id',
                     'updated_by_id',
                     'name',
                     'description',
                     'parameters',
                     'naming_convention'],
 'utm_utmlink': ['id',
                 'workspace_id',
                 'campaign_id',
                 'client_id',
                 'content_item_id',
                 'template_id',
                 'template_revision',
                 'revision',
                 'is_archived',
                 'archived_at',
                 'created_by_id',
                 'updated_by_id',
                 'name',
                 'destination_url',
                 'tracking_url',
                 'parameters',
                 'naming_convention'],
 'utm_utmlinkversion': ['id',
                        'link_id',
                        'revision',
                        'action',
                        'template_id_snapshot',
                        'template_revision',
                        'is_archived',
                        'applied_content_revision',
                        'created_by_id',
                        'name',
                        'destination_url',
                        'tracking_url',
                        'parameters',
                        'naming_convention'],
 'analytics_financesettings': ['id', 'workspace_id', 'currency', 'created_by_id'],
 'analytics_expensecategory': ['id',
                               'workspace_id',
                               'kind',
                               'revision',
                               'is_archived',
                               'archived_at',
                               'created_by_id',
                               'updated_by_id',
                               'code',
                               'name'],
 'analytics_expense': ['id',
                       'workspace_id',
                       'campaign_id',
                       'client_id',
                       'category_id',
                       'task_id',
                       'content_item_id',
                       'currency',
                       'planned_on',
                       'incurred_on',
                       'revision',
                       'is_archived',
                       'archived_at',
                       'created_by_id',
                       'updated_by_id',
                       'title',
                       'description',
                       'external_reference',
                       'planned_amount',
                       'actual_amount'],
 'analytics_memberhourlyrate': ['id',
                                'workspace_id',
                                'member_id',
                                'member_user_id',
                                'currency',
                                'effective_from',
                                'revision',
                                'created_by_id',
                                'hourly_rate'],
 'analytics_tasklaborcost': ['id',
                             'workspace_id',
                             'campaign_id',
                             'client_id',
                             'task_id',
                             'rate_id',
                             'currency',
                             'assignee_id_snapshot',
                             'revision',
                             'baseline_confirmed',
                             'created_by_id',
                             'updated_by_id',
                             'hourly_rate',
                             'estimated_hours',
                             'actual_hours',
                             'estimated_cost',
                             'actual_cost'],
 'analytics_performancerecord': ['id',
                                 'workspace_id',
                                 'campaign_id',
                                 'client_id',
                                 'platform_id',
                                 'content_item_id',
                                 'utm_version_id',
                                 'grain',
                                 'date',
                                 'currency',
                                 'revision',
                                 'is_archived',
                                 'archived_at',
                                 'created_by_id',
                                 'updated_by_id',
                                 'impressions',
                                 'reach',
                                 'clicks',
                                 'engagements',
                                 'conversions',
                                 'ad_spend',
                                 'revenue',
                                 'attributed_cost'],
 'notifications_notificationpreference': ['id', 'member_id', 'category', 'in_app', 'email_mode'],
 'notifications_notificationremindersettings': ['member_id', 'enabled', 'first_hours', 'second_hours', 'overdue'],
 'reports_reporttemplate': ['id',
                            'workspace_id',
                            'client_id',
                            'campaign_id',
                            'created_by_id',
                            'report_type',
                            'audience',
                            'revision',
                            'is_active',
                            'name',
                            'config'],
 'reports_reportschedule': ['id',
                            'template_id',
                            'created_by_id',
                            'format',
                            'frequency',
                            'timezone_name',
                            'local_time',
                            'weekday',
                            'month_day',
                            'period_mode',
                            'rolling_days',
                            'is_active',
                            'name'],
 'reports_reportschedulerecipient': ['id', 'schedule_id', 'member_id', 'granted_as_guest'],
 'reports_reportrun': ['id',
                       'workspace_id',
                       'template_id',
                       'template_revision',
                       'schedule_id',
                       'scheduled_for',
                       'client_id',
                       'campaign_id',
                       'requested_by_id',
                       'report_type',
                       'audience',
                       'date_from',
                       'date_to',
                       'format',
                       'status',
                       'manual_retries',
                       'finished_at',
                       'expires_at',
                       'file_size'],
 'reports_reportrecipient': ['id', 'run_id', 'member_id', 'granted_as_guest']}

FORWARD = [
    r"""
CREATE FUNCTION cf076_emit(
    p_workspace uuid, p_campaign uuid, p_client uuid, p_resource_type text,
    p_resource_id text, p_action text, p_fields text[], p_before jsonb, p_after jsonb
) RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    v_actor uuid;
    v_member uuid;
    v_role text;
    v_request uuid;
    v_source text;
BEGIN
    IF p_workspace IS NULL THEN
        RAISE EXCEPTION USING MESSAGE = 'Cannot determine workspace for audited resource ' || p_resource_type, ERRCODE = 'check_violation';
    END IF;
    v_actor := NULLIF(current_setting('cf076.actor_id', true), '')::uuid;
    v_request := NULLIF(current_setting('cf076.request_id', true), '')::uuid;
    v_source := COALESCE(NULLIF(current_setting('cf076.source', true), ''), 'system');
    IF v_source NOT IN ('api','admin','system','job','command') THEN
        RAISE EXCEPTION 'Invalid audit source' USING ERRCODE = 'check_violation';
    END IF;
    IF v_actor IS NOT NULL THEN
        SELECT id, role INTO v_member, v_role
        FROM organization_workspacemember WHERE workspace_id=p_workspace AND user_id=v_actor;
    END IF;
    INSERT INTO audit_auditevent
        (id,workspace_id,campaign_id,client_id,actor_id,actor_member_id,actor_role,request_id,
         source,resource_type,resource_id,action,changed_fields,"before","after",occurred_at,schema_version)
    VALUES
        (gen_random_uuid(),p_workspace,p_campaign,p_client,v_actor,v_member,COALESCE(v_role,''),v_request,
         v_source,p_resource_type,p_resource_id,p_action,p_fields::varchar(64)[],p_before,p_after,clock_timestamp(),1);
END;
$$;
""",
    r"""
CREATE FUNCTION cf076_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Audit events are append-only' USING ERRCODE = 'check_violation';
END;
$$;
""",
    r"""CREATE TRIGGER cf076_immutable_row BEFORE UPDATE OR DELETE ON audit_auditevent
FOR EACH ROW EXECUTE FUNCTION cf076_immutable();
""",
    r"""CREATE FUNCTION cf076_source_01() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.id,NULL::uuid,NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace',NEW."id"::text,'created',ARRAY['timezone','working_hours_per_day','name','working_days']::text[],'{}'::jsonb,jsonb_build_object('timezone',NEW."timezone",'working_hours_per_day',NEW."working_hours_per_day"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.id,NULL::uuid,NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'workspace',OLD."id"::text,'deleted',ARRAY['timezone','working_hours_per_day','name','working_days']::text[],jsonb_build_object('timezone',OLD."timezone",'working_hours_per_day',OLD."working_hours_per_day"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."timezone" IS DISTINCT FROM NEW."timezone" THEN
        v_fields := array_append(v_fields, 'timezone');
        v_before := v_before || jsonb_build_object('timezone', OLD."timezone");
        v_after := v_after || jsonb_build_object('timezone', NEW."timezone");
    END IF;
    IF OLD."working_hours_per_day" IS DISTINCT FROM NEW."working_hours_per_day" THEN
        v_fields := array_append(v_fields, 'working_hours_per_day');
        v_before := v_before || jsonb_build_object('working_hours_per_day', OLD."working_hours_per_day");
        v_after := v_after || jsonb_build_object('working_hours_per_day', NEW."working_hours_per_day");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."working_days" IS DISTINCT FROM NEW."working_days" THEN
        v_fields := array_append(v_fields, 'working_days');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.id,NULL::uuid,NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.id,NULL::uuid,NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'workspace',OLD."id"::text,'moved_out',ARRAY['timezone','working_hours_per_day','name','working_days']::text[],jsonb_build_object('timezone',OLD."timezone",'working_hours_per_day',OLD."working_hours_per_day"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace',NEW."id"::text,'moved_in',ARRAY['timezone','working_hours_per_day','name','working_days']::text[],'{}'::jsonb,jsonb_build_object('timezone',NEW."timezone",'working_hours_per_day',NEW."working_hours_per_day"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "timezone", "working_hours_per_day", "name", "working_days" OR DELETE ON organization_workspace FOR EACH ROW EXECUTE FUNCTION cf076_source_01();""",
    r"""CREATE FUNCTION cf076_source_02() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace_member',NEW."id"::text,'created',ARRAY['workspace_id','user_id','role']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'user_id',NEW."user_id",'role',NEW."role"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'workspace_member',OLD."id"::text,'deleted',ARRAY['workspace_id','user_id','role']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'user_id',OLD."user_id",'role',OLD."role"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."user_id" IS DISTINCT FROM NEW."user_id" THEN
        v_fields := array_append(v_fields, 'user_id');
        v_before := v_before || jsonb_build_object('user_id', OLD."user_id");
        v_after := v_after || jsonb_build_object('user_id', NEW."user_id");
    END IF;
    IF OLD."role" IS DISTINCT FROM NEW."role" THEN
        v_fields := array_append(v_fields, 'role');
        v_before := v_before || jsonb_build_object('role', OLD."role");
        v_after := v_after || jsonb_build_object('role', NEW."role");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'workspace_member',OLD."id"::text,'moved_out',ARRAY['workspace_id','user_id','role']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'user_id',OLD."user_id",'role',OLD."role"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace_member',NEW."id"::text,'moved_in',ARRAY['workspace_id','user_id','role']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'user_id',NEW."user_id",'role',NEW."role"));
        RETURN NEW;
    END IF;
    IF OLD.role IS DISTINCT FROM NEW.role THEN v_action := 'role_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace_member',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "user_id", "role" OR DELETE ON organization_workspacemember FOR EACH ROW EXECUTE FUNCTION cf076_source_02();""",
    r"""CREATE FUNCTION cf076_source_03() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace_invitation',NEW."id"::text,'created',ARRAY['workspace_id','role','status','invited_by_id','accepted_by_id','expires_at','accepted_at','revoked_at','email']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'role',NEW."role",'status',NEW."status",'invited_by_id',NEW."invited_by_id",'accepted_by_id',NEW."accepted_by_id",'expires_at',NEW."expires_at",'accepted_at',NEW."accepted_at",'revoked_at',NEW."revoked_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'workspace_invitation',OLD."id"::text,'deleted',ARRAY['workspace_id','role','status','invited_by_id','accepted_by_id','expires_at','accepted_at','revoked_at','email']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'role',OLD."role",'status',OLD."status",'invited_by_id',OLD."invited_by_id",'accepted_by_id',OLD."accepted_by_id",'expires_at',OLD."expires_at",'accepted_at',OLD."accepted_at",'revoked_at',OLD."revoked_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."role" IS DISTINCT FROM NEW."role" THEN
        v_fields := array_append(v_fields, 'role');
        v_before := v_before || jsonb_build_object('role', OLD."role");
        v_after := v_after || jsonb_build_object('role', NEW."role");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."invited_by_id" IS DISTINCT FROM NEW."invited_by_id" THEN
        v_fields := array_append(v_fields, 'invited_by_id');
        v_before := v_before || jsonb_build_object('invited_by_id', OLD."invited_by_id");
        v_after := v_after || jsonb_build_object('invited_by_id', NEW."invited_by_id");
    END IF;
    IF OLD."accepted_by_id" IS DISTINCT FROM NEW."accepted_by_id" THEN
        v_fields := array_append(v_fields, 'accepted_by_id');
        v_before := v_before || jsonb_build_object('accepted_by_id', OLD."accepted_by_id");
        v_after := v_after || jsonb_build_object('accepted_by_id', NEW."accepted_by_id");
    END IF;
    IF OLD."expires_at" IS DISTINCT FROM NEW."expires_at" THEN
        v_fields := array_append(v_fields, 'expires_at');
        v_before := v_before || jsonb_build_object('expires_at', OLD."expires_at");
        v_after := v_after || jsonb_build_object('expires_at', NEW."expires_at");
    END IF;
    IF OLD."accepted_at" IS DISTINCT FROM NEW."accepted_at" THEN
        v_fields := array_append(v_fields, 'accepted_at');
        v_before := v_before || jsonb_build_object('accepted_at', OLD."accepted_at");
        v_after := v_after || jsonb_build_object('accepted_at', NEW."accepted_at");
    END IF;
    IF OLD."revoked_at" IS DISTINCT FROM NEW."revoked_at" THEN
        v_fields := array_append(v_fields, 'revoked_at');
        v_before := v_before || jsonb_build_object('revoked_at', OLD."revoked_at");
        v_after := v_after || jsonb_build_object('revoked_at', NEW."revoked_at");
    END IF;
    IF OLD."email" IS DISTINCT FROM NEW."email" THEN
        v_fields := array_append(v_fields, 'email');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'workspace_invitation',OLD."id"::text,'moved_out',ARRAY['workspace_id','role','status','invited_by_id','accepted_by_id','expires_at','accepted_at','revoked_at','email']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'role',OLD."role",'status',OLD."status",'invited_by_id',OLD."invited_by_id",'accepted_by_id',OLD."accepted_by_id",'expires_at',OLD."expires_at",'accepted_at',OLD."accepted_at",'revoked_at',OLD."revoked_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace_invitation',NEW."id"::text,'moved_in',ARRAY['workspace_id','role','status','invited_by_id','accepted_by_id','expires_at','accepted_at','revoked_at','email']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'role',NEW."role",'status',NEW."status",'invited_by_id',NEW."invited_by_id",'accepted_by_id',NEW."accepted_by_id",'expires_at',NEW."expires_at",'accepted_at',NEW."accepted_at",'revoked_at',NEW."revoked_at"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    IF OLD.role IS DISTINCT FROM NEW.role THEN v_action := 'role_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'workspace_invitation',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "role", "status", "invited_by_id", "accepted_by_id", "expires_at", "accepted_at", "revoked_at", "email" OR DELETE ON organization_workspaceinvitation FOR EACH ROW EXECUTE FUNCTION cf076_source_03();""",
    r"""CREATE FUNCTION cf076_source_04() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.workspace_member_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_skill',NEW."id"::text,'created',ARRAY['workspace_member_id','skill_id']::text[],'{}'::jsonb,jsonb_build_object('workspace_member_id',NEW."workspace_member_id",'skill_id',NEW."skill_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.workspace_member_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_skill',OLD."id"::text,'deleted',ARRAY['workspace_member_id','skill_id']::text[],jsonb_build_object('workspace_member_id',OLD."workspace_member_id",'skill_id',OLD."skill_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_member_id" IS DISTINCT FROM NEW."workspace_member_id" THEN
        v_fields := array_append(v_fields, 'workspace_member_id');
        v_before := v_before || jsonb_build_object('workspace_member_id', OLD."workspace_member_id");
        v_after := v_after || jsonb_build_object('workspace_member_id', NEW."workspace_member_id");
    END IF;
    IF OLD."skill_id" IS DISTINCT FROM NEW."skill_id" THEN
        v_fields := array_append(v_fields, 'skill_id');
        v_before := v_before || jsonb_build_object('skill_id', OLD."skill_id");
        v_after := v_after || jsonb_build_object('skill_id', NEW."skill_id");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.workspace_member_id;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.workspace_member_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_skill',OLD."id"::text,'moved_out',ARRAY['workspace_member_id','skill_id']::text[],jsonb_build_object('workspace_member_id',OLD."workspace_member_id",'skill_id',OLD."skill_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_skill',NEW."id"::text,'moved_in',ARRAY['workspace_member_id','skill_id']::text[],'{}'::jsonb,jsonb_build_object('workspace_member_id',NEW."workspace_member_id",'skill_id',NEW."skill_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_skill',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_member_id", "skill_id" OR DELETE ON organization_workspacememberskill FOR EACH ROW EXECUTE FUNCTION cf076_source_04();""",
    r"""CREATE FUNCTION cf076_source_05() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.workspace_member_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_availability',NEW."id"::text,'created',ARRAY['workspace_member_id','working_hours_per_day','working_days']::text[],'{}'::jsonb,jsonb_build_object('workspace_member_id',NEW."workspace_member_id",'working_hours_per_day',NEW."working_hours_per_day"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.workspace_member_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_availability',OLD."id"::text,'deleted',ARRAY['workspace_member_id','working_hours_per_day','working_days']::text[],jsonb_build_object('workspace_member_id',OLD."workspace_member_id",'working_hours_per_day',OLD."working_hours_per_day"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_member_id" IS DISTINCT FROM NEW."workspace_member_id" THEN
        v_fields := array_append(v_fields, 'workspace_member_id');
        v_before := v_before || jsonb_build_object('workspace_member_id', OLD."workspace_member_id");
        v_after := v_after || jsonb_build_object('workspace_member_id', NEW."workspace_member_id");
    END IF;
    IF OLD."working_hours_per_day" IS DISTINCT FROM NEW."working_hours_per_day" THEN
        v_fields := array_append(v_fields, 'working_hours_per_day');
        v_before := v_before || jsonb_build_object('working_hours_per_day', OLD."working_hours_per_day");
        v_after := v_after || jsonb_build_object('working_hours_per_day', NEW."working_hours_per_day");
    END IF;
    IF OLD."working_days" IS DISTINCT FROM NEW."working_days" THEN
        v_fields := array_append(v_fields, 'working_days');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.workspace_member_id;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.workspace_member_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_availability',OLD."id"::text,'moved_out',ARRAY['workspace_member_id','working_hours_per_day','working_days']::text[],jsonb_build_object('workspace_member_id',OLD."workspace_member_id",'working_hours_per_day',OLD."working_hours_per_day"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_availability',NEW."id"::text,'moved_in',ARRAY['workspace_member_id','working_hours_per_day','working_days']::text[],'{}'::jsonb,jsonb_build_object('workspace_member_id',NEW."workspace_member_id",'working_hours_per_day',NEW."working_hours_per_day"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_availability',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_member_id", "working_hours_per_day", "working_days" OR DELETE ON organization_workspacememberavailability FOR EACH ROW EXECUTE FUNCTION cf076_source_05();""",
    r"""CREATE FUNCTION cf076_source_06() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.workspace_member_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_time_off',NEW."id"::text,'created',ARRAY['workspace_member_id','start_date','end_date','reason']::text[],'{}'::jsonb,jsonb_build_object('workspace_member_id',NEW."workspace_member_id",'start_date',NEW."start_date",'end_date',NEW."end_date"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.workspace_member_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_time_off',OLD."id"::text,'deleted',ARRAY['workspace_member_id','start_date','end_date','reason']::text[],jsonb_build_object('workspace_member_id',OLD."workspace_member_id",'start_date',OLD."start_date",'end_date',OLD."end_date"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_member_id" IS DISTINCT FROM NEW."workspace_member_id" THEN
        v_fields := array_append(v_fields, 'workspace_member_id');
        v_before := v_before || jsonb_build_object('workspace_member_id', OLD."workspace_member_id");
        v_after := v_after || jsonb_build_object('workspace_member_id', NEW."workspace_member_id");
    END IF;
    IF OLD."start_date" IS DISTINCT FROM NEW."start_date" THEN
        v_fields := array_append(v_fields, 'start_date');
        v_before := v_before || jsonb_build_object('start_date', OLD."start_date");
        v_after := v_after || jsonb_build_object('start_date', NEW."start_date");
    END IF;
    IF OLD."end_date" IS DISTINCT FROM NEW."end_date" THEN
        v_fields := array_append(v_fields, 'end_date');
        v_before := v_before || jsonb_build_object('end_date', OLD."end_date");
        v_after := v_after || jsonb_build_object('end_date', NEW."end_date");
    END IF;
    IF OLD."reason" IS DISTINCT FROM NEW."reason" THEN
        v_fields := array_append(v_fields, 'reason');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.workspace_member_id;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.workspace_member_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_time_off',OLD."id"::text,'moved_out',ARRAY['workspace_member_id','start_date','end_date','reason']::text[],jsonb_build_object('workspace_member_id',OLD."workspace_member_id",'start_date',OLD."start_date",'end_date',OLD."end_date"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_time_off',NEW."id"::text,'moved_in',ARRAY['workspace_member_id','start_date','end_date','reason']::text[],'{}'::jsonb,jsonb_build_object('workspace_member_id',NEW."workspace_member_id",'start_date',NEW."start_date",'end_date',NEW."end_date"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_time_off',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_member_id", "start_date", "end_date", "reason" OR DELETE ON organization_workspacemembertimeoff FOR EACH ROW EXECUTE FUNCTION cf076_source_06();""",
    r"""CREATE FUNCTION cf076_source_07() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id,NULL::uuid,NEW.id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'client',NEW."id"::text,'created',ARRAY['workspace_id','is_archived','archived_at','created_by_id','name','description']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id,NULL::uuid,OLD.id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'client',OLD."id"::text,'deleted',ARRAY['workspace_id','is_archived','archived_at','created_by_id','name','description']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id,NULL::uuid,OLD.id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id,NULL::uuid,NEW.id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'client',OLD."id"::text,'moved_out',ARRAY['workspace_id','is_archived','archived_at','created_by_id','name','description']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'client',NEW."id"::text,'moved_in',ARRAY['workspace_id','is_archived','archived_at','created_by_id','name','description']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'client',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "is_archived", "archived_at", "created_by_id", "name", "description" OR DELETE ON clients_client FOR EACH ROW EXECUTE FUNCTION cf076_source_07();""",
    r"""CREATE FUNCTION cf076_source_08() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id,NEW.id,NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'campaign',NEW."id"::text,'created',ARRAY['workspace_id','client_id','status','starts_on','ends_on','launch_at','revision','is_archived','archived_at','created_by_id','name','description','goal','budget_total']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'client_id',NEW."client_id",'status',NEW."status",'starts_on',NEW."starts_on",'ends_on',NEW."ends_on",'launch_at',NEW."launch_at",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id,OLD.id,OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'campaign',OLD."id"::text,'deleted',ARRAY['workspace_id','client_id','status','starts_on','ends_on','launch_at','revision','is_archived','archived_at','created_by_id','name','description','goal','budget_total']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'client_id',OLD."client_id",'status',OLD."status",'starts_on',OLD."starts_on",'ends_on',OLD."ends_on",'launch_at',OLD."launch_at",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."starts_on" IS DISTINCT FROM NEW."starts_on" THEN
        v_fields := array_append(v_fields, 'starts_on');
        v_before := v_before || jsonb_build_object('starts_on', OLD."starts_on");
        v_after := v_after || jsonb_build_object('starts_on', NEW."starts_on");
    END IF;
    IF OLD."ends_on" IS DISTINCT FROM NEW."ends_on" THEN
        v_fields := array_append(v_fields, 'ends_on');
        v_before := v_before || jsonb_build_object('ends_on', OLD."ends_on");
        v_after := v_after || jsonb_build_object('ends_on', NEW."ends_on");
    END IF;
    IF OLD."launch_at" IS DISTINCT FROM NEW."launch_at" THEN
        v_fields := array_append(v_fields, 'launch_at');
        v_before := v_before || jsonb_build_object('launch_at', OLD."launch_at");
        v_after := v_after || jsonb_build_object('launch_at', NEW."launch_at");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF OLD."goal" IS DISTINCT FROM NEW."goal" THEN
        v_fields := array_append(v_fields, 'goal');
    END IF;
    IF OLD."budget_total" IS DISTINCT FROM NEW."budget_total" THEN
        v_fields := array_append(v_fields, 'budget_total');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id,OLD.id,OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id,NEW.id,NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'campaign',OLD."id"::text,'moved_out',ARRAY['workspace_id','client_id','status','starts_on','ends_on','launch_at','revision','is_archived','archived_at','created_by_id','name','description','goal','budget_total']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'client_id',OLD."client_id",'status',OLD."status",'starts_on',OLD."starts_on",'ends_on',OLD."ends_on",'launch_at',OLD."launch_at",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'campaign',NEW."id"::text,'moved_in',ARRAY['workspace_id','client_id','status','starts_on','ends_on','launch_at','revision','is_archived','archived_at','created_by_id','name','description','goal','budget_total']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'client_id',NEW."client_id",'status',NEW."status",'starts_on',NEW."starts_on",'ends_on',NEW."ends_on",'launch_at',NEW."launch_at",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'campaign',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "client_id", "status", "starts_on", "ends_on", "launch_at", "revision", "is_archived", "archived_at", "created_by_id", "name", "description", "goal", "budget_total" OR DELETE ON campaigns_campaign FOR EACH ROW EXECUTE FUNCTION cf076_source_08();""",
    r"""CREATE FUNCTION cf076_source_09() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task',NEW."id"::text,'created',ARRAY['campaign_id','assignee_id','required_skill_id','status','priority','estimated_hours','actual_hours','due_at','planned_start','planned_end','latest_start_at','is_critical','slack_hours','title','description']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'assignee_id',NEW."assignee_id",'required_skill_id',NEW."required_skill_id",'status',NEW."status",'priority',NEW."priority",'estimated_hours',NEW."estimated_hours",'actual_hours',NEW."actual_hours",'due_at',NEW."due_at",'planned_start',NEW."planned_start",'planned_end',NEW."planned_end",'latest_start_at',NEW."latest_start_at",'is_critical',NEW."is_critical",'slack_hours',NEW."slack_hours"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task',OLD."id"::text,'deleted',ARRAY['campaign_id','assignee_id','required_skill_id','status','priority','estimated_hours','actual_hours','due_at','planned_start','planned_end','latest_start_at','is_critical','slack_hours','title','description']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'assignee_id',OLD."assignee_id",'required_skill_id',OLD."required_skill_id",'status',OLD."status",'priority',OLD."priority",'estimated_hours',OLD."estimated_hours",'actual_hours',OLD."actual_hours",'due_at',OLD."due_at",'planned_start',OLD."planned_start",'planned_end',OLD."planned_end",'latest_start_at',OLD."latest_start_at",'is_critical',OLD."is_critical",'slack_hours',OLD."slack_hours"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."assignee_id" IS DISTINCT FROM NEW."assignee_id" THEN
        v_fields := array_append(v_fields, 'assignee_id');
        v_before := v_before || jsonb_build_object('assignee_id', OLD."assignee_id");
        v_after := v_after || jsonb_build_object('assignee_id', NEW."assignee_id");
    END IF;
    IF OLD."required_skill_id" IS DISTINCT FROM NEW."required_skill_id" THEN
        v_fields := array_append(v_fields, 'required_skill_id');
        v_before := v_before || jsonb_build_object('required_skill_id', OLD."required_skill_id");
        v_after := v_after || jsonb_build_object('required_skill_id', NEW."required_skill_id");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."priority" IS DISTINCT FROM NEW."priority" THEN
        v_fields := array_append(v_fields, 'priority');
        v_before := v_before || jsonb_build_object('priority', OLD."priority");
        v_after := v_after || jsonb_build_object('priority', NEW."priority");
    END IF;
    IF OLD."estimated_hours" IS DISTINCT FROM NEW."estimated_hours" THEN
        v_fields := array_append(v_fields, 'estimated_hours');
        v_before := v_before || jsonb_build_object('estimated_hours', OLD."estimated_hours");
        v_after := v_after || jsonb_build_object('estimated_hours', NEW."estimated_hours");
    END IF;
    IF OLD."actual_hours" IS DISTINCT FROM NEW."actual_hours" THEN
        v_fields := array_append(v_fields, 'actual_hours');
        v_before := v_before || jsonb_build_object('actual_hours', OLD."actual_hours");
        v_after := v_after || jsonb_build_object('actual_hours', NEW."actual_hours");
    END IF;
    IF OLD."due_at" IS DISTINCT FROM NEW."due_at" THEN
        v_fields := array_append(v_fields, 'due_at');
        v_before := v_before || jsonb_build_object('due_at', OLD."due_at");
        v_after := v_after || jsonb_build_object('due_at', NEW."due_at");
    END IF;
    IF OLD."planned_start" IS DISTINCT FROM NEW."planned_start" THEN
        v_fields := array_append(v_fields, 'planned_start');
        v_before := v_before || jsonb_build_object('planned_start', OLD."planned_start");
        v_after := v_after || jsonb_build_object('planned_start', NEW."planned_start");
    END IF;
    IF OLD."planned_end" IS DISTINCT FROM NEW."planned_end" THEN
        v_fields := array_append(v_fields, 'planned_end');
        v_before := v_before || jsonb_build_object('planned_end', OLD."planned_end");
        v_after := v_after || jsonb_build_object('planned_end', NEW."planned_end");
    END IF;
    IF OLD."latest_start_at" IS DISTINCT FROM NEW."latest_start_at" THEN
        v_fields := array_append(v_fields, 'latest_start_at');
        v_before := v_before || jsonb_build_object('latest_start_at', OLD."latest_start_at");
        v_after := v_after || jsonb_build_object('latest_start_at', NEW."latest_start_at");
    END IF;
    IF OLD."is_critical" IS DISTINCT FROM NEW."is_critical" THEN
        v_fields := array_append(v_fields, 'is_critical');
        v_before := v_before || jsonb_build_object('is_critical', OLD."is_critical");
        v_after := v_after || jsonb_build_object('is_critical', NEW."is_critical");
    END IF;
    IF OLD."slack_hours" IS DISTINCT FROM NEW."slack_hours" THEN
        v_fields := array_append(v_fields, 'slack_hours');
        v_before := v_before || jsonb_build_object('slack_hours', OLD."slack_hours");
        v_after := v_after || jsonb_build_object('slack_hours', NEW."slack_hours");
    END IF;
    IF OLD."title" IS DISTINCT FROM NEW."title" THEN
        v_fields := array_append(v_fields, 'title');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task',OLD."id"::text,'moved_out',ARRAY['campaign_id','assignee_id','required_skill_id','status','priority','estimated_hours','actual_hours','due_at','planned_start','planned_end','latest_start_at','is_critical','slack_hours','title','description']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'assignee_id',OLD."assignee_id",'required_skill_id',OLD."required_skill_id",'status',OLD."status",'priority',OLD."priority",'estimated_hours',OLD."estimated_hours",'actual_hours',OLD."actual_hours",'due_at',OLD."due_at",'planned_start',OLD."planned_start",'planned_end',OLD."planned_end",'latest_start_at',OLD."latest_start_at",'is_critical',OLD."is_critical",'slack_hours',OLD."slack_hours"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task',NEW."id"::text,'moved_in',ARRAY['campaign_id','assignee_id','required_skill_id','status','priority','estimated_hours','actual_hours','due_at','planned_start','planned_end','latest_start_at','is_critical','slack_hours','title','description']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'assignee_id',NEW."assignee_id",'required_skill_id',NEW."required_skill_id",'status',NEW."status",'priority',NEW."priority",'estimated_hours',NEW."estimated_hours",'actual_hours',NEW."actual_hours",'due_at',NEW."due_at",'planned_start',NEW."planned_start",'planned_end',NEW."planned_end",'latest_start_at',NEW."latest_start_at",'is_critical',NEW."is_critical",'slack_hours',NEW."slack_hours"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'task',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "campaign_id", "assignee_id", "required_skill_id", "status", "priority", "estimated_hours", "actual_hours", "due_at", "planned_start", "planned_end", "latest_start_at", "is_critical", "slack_hours", "title", "description" OR DELETE ON tasks_task FOR EACH ROW EXECUTE FUNCTION cf076_source_09();""",
    r"""CREATE FUNCTION cf076_source_10() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_dependency',NEW."id"::text,'created',ARRAY['task_id','depends_on_task_id','lag_hours']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'depends_on_task_id',NEW."depends_on_task_id",'lag_hours',NEW."lag_hours"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_dependency',OLD."id"::text,'deleted',ARRAY['task_id','depends_on_task_id','lag_hours']::text[],jsonb_build_object('task_id',OLD."task_id",'depends_on_task_id',OLD."depends_on_task_id",'lag_hours',OLD."lag_hours"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."depends_on_task_id" IS DISTINCT FROM NEW."depends_on_task_id" THEN
        v_fields := array_append(v_fields, 'depends_on_task_id');
        v_before := v_before || jsonb_build_object('depends_on_task_id', OLD."depends_on_task_id");
        v_after := v_after || jsonb_build_object('depends_on_task_id', NEW."depends_on_task_id");
    END IF;
    IF OLD."lag_hours" IS DISTINCT FROM NEW."lag_hours" THEN
        v_fields := array_append(v_fields, 'lag_hours');
        v_before := v_before || jsonb_build_object('lag_hours', OLD."lag_hours");
        v_after := v_after || jsonb_build_object('lag_hours', NEW."lag_hours");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_dependency',OLD."id"::text,'moved_out',ARRAY['task_id','depends_on_task_id','lag_hours']::text[],jsonb_build_object('task_id',OLD."task_id",'depends_on_task_id',OLD."depends_on_task_id",'lag_hours',OLD."lag_hours"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_dependency',NEW."id"::text,'moved_in',ARRAY['task_id','depends_on_task_id','lag_hours']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'depends_on_task_id',NEW."depends_on_task_id",'lag_hours',NEW."lag_hours"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_dependency',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "task_id", "depends_on_task_id", "lag_hours" OR DELETE ON tasks_taskdependency FOR EACH ROW EXECUTE FUNCTION cf076_source_10();""",
    r"""CREATE FUNCTION cf076_source_11() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_comment',NEW."id"::text,'created',ARRAY['task_id','author_id','is_deleted','deleted_at','content']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'author_id',NEW."author_id",'is_deleted',NEW."is_deleted",'deleted_at',NEW."deleted_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_comment',OLD."id"::text,'deleted',ARRAY['task_id','author_id','is_deleted','deleted_at','content']::text[],jsonb_build_object('task_id',OLD."task_id",'author_id',OLD."author_id",'is_deleted',OLD."is_deleted",'deleted_at',OLD."deleted_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."author_id" IS DISTINCT FROM NEW."author_id" THEN
        v_fields := array_append(v_fields, 'author_id');
        v_before := v_before || jsonb_build_object('author_id', OLD."author_id");
        v_after := v_after || jsonb_build_object('author_id', NEW."author_id");
    END IF;
    IF OLD."is_deleted" IS DISTINCT FROM NEW."is_deleted" THEN
        v_fields := array_append(v_fields, 'is_deleted');
        v_before := v_before || jsonb_build_object('is_deleted', OLD."is_deleted");
        v_after := v_after || jsonb_build_object('is_deleted', NEW."is_deleted");
    END IF;
    IF OLD."deleted_at" IS DISTINCT FROM NEW."deleted_at" THEN
        v_fields := array_append(v_fields, 'deleted_at');
        v_before := v_before || jsonb_build_object('deleted_at', OLD."deleted_at");
        v_after := v_after || jsonb_build_object('deleted_at', NEW."deleted_at");
    END IF;
    IF OLD."content" IS DISTINCT FROM NEW."content" THEN
        v_fields := array_append(v_fields, 'content');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_comment',OLD."id"::text,'moved_out',ARRAY['task_id','author_id','is_deleted','deleted_at','content']::text[],jsonb_build_object('task_id',OLD."task_id",'author_id',OLD."author_id",'is_deleted',OLD."is_deleted",'deleted_at',OLD."deleted_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_comment',NEW."id"::text,'moved_in',ARRAY['task_id','author_id','is_deleted','deleted_at','content']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'author_id',NEW."author_id",'is_deleted',NEW."is_deleted",'deleted_at',NEW."deleted_at"));
        RETURN NEW;
    END IF;
    IF OLD."is_deleted" IS DISTINCT FROM NEW."is_deleted" THEN
        v_action := CASE WHEN NEW."is_deleted" THEN 'deleted' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_comment',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "task_id", "author_id", "is_deleted", "deleted_at", "content" OR DELETE ON tasks_taskcomment FOR EACH ROW EXECUTE FUNCTION cf076_source_11();""",
    r"""CREATE FUNCTION cf076_source_12() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_platform',NEW."id"::text,'created',ARRAY['workspace_id','is_default','code','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'is_default',NEW."is_default"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'content_platform',OLD."id"::text,'deleted',ARRAY['workspace_id','is_default','code','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'is_default',OLD."is_default"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."is_default" IS DISTINCT FROM NEW."is_default" THEN
        v_fields := array_append(v_fields, 'is_default');
        v_before := v_before || jsonb_build_object('is_default', OLD."is_default");
        v_after := v_after || jsonb_build_object('is_default', NEW."is_default");
    END IF;
    IF OLD."code" IS DISTINCT FROM NEW."code" THEN
        v_fields := array_append(v_fields, 'code');
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'content_platform',OLD."id"::text,'moved_out',ARRAY['workspace_id','is_default','code','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'is_default',OLD."is_default"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_platform',NEW."id"::text,'moved_in',ARRAY['workspace_id','is_default','code','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'is_default',NEW."is_default"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_platform',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "is_default", "code", "name" OR DELETE ON content_contentplatform FOR EACH ROW EXECUTE FUNCTION cf076_source_12();""",
    r"""CREATE FUNCTION cf076_source_13() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_format',NEW."id"::text,'created',ARRAY['workspace_id','is_default','code','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'is_default',NEW."is_default"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'content_format',OLD."id"::text,'deleted',ARRAY['workspace_id','is_default','code','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'is_default',OLD."is_default"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."is_default" IS DISTINCT FROM NEW."is_default" THEN
        v_fields := array_append(v_fields, 'is_default');
        v_before := v_before || jsonb_build_object('is_default', OLD."is_default");
        v_after := v_after || jsonb_build_object('is_default', NEW."is_default");
    END IF;
    IF OLD."code" IS DISTINCT FROM NEW."code" THEN
        v_fields := array_append(v_fields, 'code');
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'content_format',OLD."id"::text,'moved_out',ARRAY['workspace_id','is_default','code','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'is_default',OLD."is_default"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_format',NEW."id"::text,'moved_in',ARRAY['workspace_id','is_default','code','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'is_default',NEW."is_default"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_format',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "is_default", "code", "name" OR DELETE ON content_contentformat FOR EACH ROW EXECUTE FUNCTION cf076_source_13();""",
    r"""CREATE FUNCTION cf076_source_14() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_item',NEW."id"::text,'created',ARRAY['campaign_id','platform_id','content_format_id','assignee_id','related_task_id','status','approval_revision','publication_at','published_at','is_archived','archived_at','created_by_id','updated_by_id','title','topic','description','copy','creative_instructions','cta','destination_url','utm_url','hashtags','internal_notes']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'platform_id',NEW."platform_id",'content_format_id',NEW."content_format_id",'assignee_id',NEW."assignee_id",'related_task_id',NEW."related_task_id",'status',NEW."status",'approval_revision',NEW."approval_revision",'publication_at',NEW."publication_at",'published_at',NEW."published_at",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'content_item',OLD."id"::text,'deleted',ARRAY['campaign_id','platform_id','content_format_id','assignee_id','related_task_id','status','approval_revision','publication_at','published_at','is_archived','archived_at','created_by_id','updated_by_id','title','topic','description','copy','creative_instructions','cta','destination_url','utm_url','hashtags','internal_notes']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'platform_id',OLD."platform_id",'content_format_id',OLD."content_format_id",'assignee_id',OLD."assignee_id",'related_task_id',OLD."related_task_id",'status',OLD."status",'approval_revision',OLD."approval_revision",'publication_at',OLD."publication_at",'published_at',OLD."published_at",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."platform_id" IS DISTINCT FROM NEW."platform_id" THEN
        v_fields := array_append(v_fields, 'platform_id');
        v_before := v_before || jsonb_build_object('platform_id', OLD."platform_id");
        v_after := v_after || jsonb_build_object('platform_id', NEW."platform_id");
    END IF;
    IF OLD."content_format_id" IS DISTINCT FROM NEW."content_format_id" THEN
        v_fields := array_append(v_fields, 'content_format_id');
        v_before := v_before || jsonb_build_object('content_format_id', OLD."content_format_id");
        v_after := v_after || jsonb_build_object('content_format_id', NEW."content_format_id");
    END IF;
    IF OLD."assignee_id" IS DISTINCT FROM NEW."assignee_id" THEN
        v_fields := array_append(v_fields, 'assignee_id');
        v_before := v_before || jsonb_build_object('assignee_id', OLD."assignee_id");
        v_after := v_after || jsonb_build_object('assignee_id', NEW."assignee_id");
    END IF;
    IF OLD."related_task_id" IS DISTINCT FROM NEW."related_task_id" THEN
        v_fields := array_append(v_fields, 'related_task_id');
        v_before := v_before || jsonb_build_object('related_task_id', OLD."related_task_id");
        v_after := v_after || jsonb_build_object('related_task_id', NEW."related_task_id");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."approval_revision" IS DISTINCT FROM NEW."approval_revision" THEN
        v_fields := array_append(v_fields, 'approval_revision');
        v_before := v_before || jsonb_build_object('approval_revision', OLD."approval_revision");
        v_after := v_after || jsonb_build_object('approval_revision', NEW."approval_revision");
    END IF;
    IF OLD."publication_at" IS DISTINCT FROM NEW."publication_at" THEN
        v_fields := array_append(v_fields, 'publication_at');
        v_before := v_before || jsonb_build_object('publication_at', OLD."publication_at");
        v_after := v_after || jsonb_build_object('publication_at', NEW."publication_at");
    END IF;
    IF OLD."published_at" IS DISTINCT FROM NEW."published_at" THEN
        v_fields := array_append(v_fields, 'published_at');
        v_before := v_before || jsonb_build_object('published_at', OLD."published_at");
        v_after := v_after || jsonb_build_object('published_at', NEW."published_at");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."title" IS DISTINCT FROM NEW."title" THEN
        v_fields := array_append(v_fields, 'title');
    END IF;
    IF OLD."topic" IS DISTINCT FROM NEW."topic" THEN
        v_fields := array_append(v_fields, 'topic');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF OLD."copy" IS DISTINCT FROM NEW."copy" THEN
        v_fields := array_append(v_fields, 'copy');
    END IF;
    IF OLD."creative_instructions" IS DISTINCT FROM NEW."creative_instructions" THEN
        v_fields := array_append(v_fields, 'creative_instructions');
    END IF;
    IF OLD."cta" IS DISTINCT FROM NEW."cta" THEN
        v_fields := array_append(v_fields, 'cta');
    END IF;
    IF OLD."destination_url" IS DISTINCT FROM NEW."destination_url" THEN
        v_fields := array_append(v_fields, 'destination_url');
    END IF;
    IF OLD."utm_url" IS DISTINCT FROM NEW."utm_url" THEN
        v_fields := array_append(v_fields, 'utm_url');
    END IF;
    IF OLD."hashtags" IS DISTINCT FROM NEW."hashtags" THEN
        v_fields := array_append(v_fields, 'hashtags');
    END IF;
    IF OLD."internal_notes" IS DISTINCT FROM NEW."internal_notes" THEN
        v_fields := array_append(v_fields, 'internal_notes');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'content_item',OLD."id"::text,'moved_out',ARRAY['campaign_id','platform_id','content_format_id','assignee_id','related_task_id','status','approval_revision','publication_at','published_at','is_archived','archived_at','created_by_id','updated_by_id','title','topic','description','copy','creative_instructions','cta','destination_url','utm_url','hashtags','internal_notes']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'platform_id',OLD."platform_id",'content_format_id',OLD."content_format_id",'assignee_id',OLD."assignee_id",'related_task_id',OLD."related_task_id",'status',OLD."status",'approval_revision',OLD."approval_revision",'publication_at',OLD."publication_at",'published_at',OLD."published_at",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_item',NEW."id"::text,'moved_in',ARRAY['campaign_id','platform_id','content_format_id','assignee_id','related_task_id','status','approval_revision','publication_at','published_at','is_archived','archived_at','created_by_id','updated_by_id','title','topic','description','copy','creative_instructions','cta','destination_url','utm_url','hashtags','internal_notes']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'platform_id',NEW."platform_id",'content_format_id',NEW."content_format_id",'assignee_id',NEW."assignee_id",'related_task_id',NEW."related_task_id",'status',NEW."status",'approval_revision',NEW."approval_revision",'publication_at',NEW."publication_at",'published_at',NEW."published_at",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'content_item',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "campaign_id", "platform_id", "content_format_id", "assignee_id", "related_task_id", "status", "approval_revision", "publication_at", "published_at", "is_archived", "archived_at", "created_by_id", "updated_by_id", "title", "topic", "description", "copy", "creative_instructions", "cta", "destination_url", "utm_url", "hashtags", "internal_notes" OR DELETE ON content_contentitem FOR EACH ROW EXECUTE FUNCTION cf076_source_14();""",
    r"""CREATE FUNCTION cf076_source_15() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_attachment',NEW."id"::text,'created',ARRAY['task_id','uploaded_by_id','file_size','is_deleted','deleted_at','original_filename']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'uploaded_by_id',NEW."uploaded_by_id",'file_size',NEW."file_size",'is_deleted',NEW."is_deleted",'deleted_at',NEW."deleted_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_attachment',OLD."id"::text,'deleted',ARRAY['task_id','uploaded_by_id','file_size','is_deleted','deleted_at','original_filename']::text[],jsonb_build_object('task_id',OLD."task_id",'uploaded_by_id',OLD."uploaded_by_id",'file_size',OLD."file_size",'is_deleted',OLD."is_deleted",'deleted_at',OLD."deleted_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."uploaded_by_id" IS DISTINCT FROM NEW."uploaded_by_id" THEN
        v_fields := array_append(v_fields, 'uploaded_by_id');
        v_before := v_before || jsonb_build_object('uploaded_by_id', OLD."uploaded_by_id");
        v_after := v_after || jsonb_build_object('uploaded_by_id', NEW."uploaded_by_id");
    END IF;
    IF OLD."file_size" IS DISTINCT FROM NEW."file_size" THEN
        v_fields := array_append(v_fields, 'file_size');
        v_before := v_before || jsonb_build_object('file_size', OLD."file_size");
        v_after := v_after || jsonb_build_object('file_size', NEW."file_size");
    END IF;
    IF OLD."is_deleted" IS DISTINCT FROM NEW."is_deleted" THEN
        v_fields := array_append(v_fields, 'is_deleted');
        v_before := v_before || jsonb_build_object('is_deleted', OLD."is_deleted");
        v_after := v_after || jsonb_build_object('is_deleted', NEW."is_deleted");
    END IF;
    IF OLD."deleted_at" IS DISTINCT FROM NEW."deleted_at" THEN
        v_fields := array_append(v_fields, 'deleted_at');
        v_before := v_before || jsonb_build_object('deleted_at', OLD."deleted_at");
        v_after := v_after || jsonb_build_object('deleted_at', NEW."deleted_at");
    END IF;
    IF OLD."original_filename" IS DISTINCT FROM NEW."original_filename" THEN
        v_fields := array_append(v_fields, 'original_filename');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_attachment',OLD."id"::text,'moved_out',ARRAY['task_id','uploaded_by_id','file_size','is_deleted','deleted_at','original_filename']::text[],jsonb_build_object('task_id',OLD."task_id",'uploaded_by_id',OLD."uploaded_by_id",'file_size',OLD."file_size",'is_deleted',OLD."is_deleted",'deleted_at',OLD."deleted_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_attachment',NEW."id"::text,'moved_in',ARRAY['task_id','uploaded_by_id','file_size','is_deleted','deleted_at','original_filename']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'uploaded_by_id',NEW."uploaded_by_id",'file_size',NEW."file_size",'is_deleted',NEW."is_deleted",'deleted_at',NEW."deleted_at"));
        RETURN NEW;
    END IF;
    IF OLD."is_deleted" IS DISTINCT FROM NEW."is_deleted" THEN
        v_action := CASE WHEN NEW."is_deleted" THEN 'deleted' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_attachment',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "task_id", "uploaded_by_id", "file_size", "is_deleted", "deleted_at", "original_filename" OR DELETE ON documents_taskattachment FOR EACH ROW EXECUTE FUNCTION cf076_source_15();""",
    r"""CREATE FUNCTION cf076_source_16() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_template',NEW."id"::text,'created',ARRAY['workspace_id','category','is_system','is_archived','latest_version','created_by_id','updated_by_id','archived_at','name','code','description','draft_structure']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'category',NEW."category",'is_system',NEW."is_system",'is_archived',NEW."is_archived",'latest_version',NEW."latest_version",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id",'archived_at',NEW."archived_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_template',OLD."id"::text,'deleted',ARRAY['workspace_id','category','is_system','is_archived','latest_version','created_by_id','updated_by_id','archived_at','name','code','description','draft_structure']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'category',OLD."category",'is_system',OLD."is_system",'is_archived',OLD."is_archived",'latest_version',OLD."latest_version",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id",'archived_at',OLD."archived_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."category" IS DISTINCT FROM NEW."category" THEN
        v_fields := array_append(v_fields, 'category');
        v_before := v_before || jsonb_build_object('category', OLD."category");
        v_after := v_after || jsonb_build_object('category', NEW."category");
    END IF;
    IF OLD."is_system" IS DISTINCT FROM NEW."is_system" THEN
        v_fields := array_append(v_fields, 'is_system');
        v_before := v_before || jsonb_build_object('is_system', OLD."is_system");
        v_after := v_after || jsonb_build_object('is_system', NEW."is_system");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."latest_version" IS DISTINCT FROM NEW."latest_version" THEN
        v_fields := array_append(v_fields, 'latest_version');
        v_before := v_before || jsonb_build_object('latest_version', OLD."latest_version");
        v_after := v_after || jsonb_build_object('latest_version', NEW."latest_version");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."code" IS DISTINCT FROM NEW."code" THEN
        v_fields := array_append(v_fields, 'code');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF OLD."draft_structure" IS DISTINCT FROM NEW."draft_structure" THEN
        v_fields := array_append(v_fields, 'draft_structure');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_template',OLD."id"::text,'moved_out',ARRAY['workspace_id','category','is_system','is_archived','latest_version','created_by_id','updated_by_id','archived_at','name','code','description','draft_structure']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'category',OLD."category",'is_system',OLD."is_system",'is_archived',OLD."is_archived",'latest_version',OLD."latest_version",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id",'archived_at',OLD."archived_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_template',NEW."id"::text,'moved_in',ARRAY['workspace_id','category','is_system','is_archived','latest_version','created_by_id','updated_by_id','archived_at','name','code','description','draft_structure']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'category',NEW."category",'is_system',NEW."is_system",'is_archived',NEW."is_archived",'latest_version',NEW."latest_version",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id",'archived_at',NEW."archived_at"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_template',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "category", "is_system", "is_archived", "latest_version", "created_by_id", "updated_by_id", "archived_at", "name", "code", "description", "draft_structure" OR DELETE ON documents_documenttemplate FOR EACH ROW EXECUTE FUNCTION cf076_source_16();""",
    r"""CREATE FUNCTION cf076_source_17() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT t.workspace_id,NULL::uuid,NULL::uuid INTO n_ws,n_campaign,n_client FROM documents_documenttemplate t WHERE t.id=NEW.template_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_template_version',NEW."id"::text,'version_created',ARRAY['template_id','version','category','published_by_id','published_at','name','description','structure','change_summary']::text[],'{}'::jsonb,jsonb_build_object('template_id',NEW."template_id",'version',NEW."version",'category',NEW."category",'published_by_id',NEW."published_by_id",'published_at',NEW."published_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT t.workspace_id,NULL::uuid,NULL::uuid INTO o_ws,o_campaign,o_client FROM documents_documenttemplate t WHERE t.id=OLD.template_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_template_version',OLD."id"::text,'deleted',ARRAY['template_id','version','category','published_by_id','published_at','name','description','structure','change_summary']::text[],jsonb_build_object('template_id',OLD."template_id",'version',OLD."version",'category',OLD."category",'published_by_id',OLD."published_by_id",'published_at',OLD."published_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."template_id" IS DISTINCT FROM NEW."template_id" THEN
        v_fields := array_append(v_fields, 'template_id');
        v_before := v_before || jsonb_build_object('template_id', OLD."template_id");
        v_after := v_after || jsonb_build_object('template_id', NEW."template_id");
    END IF;
    IF OLD."version" IS DISTINCT FROM NEW."version" THEN
        v_fields := array_append(v_fields, 'version');
        v_before := v_before || jsonb_build_object('version', OLD."version");
        v_after := v_after || jsonb_build_object('version', NEW."version");
    END IF;
    IF OLD."category" IS DISTINCT FROM NEW."category" THEN
        v_fields := array_append(v_fields, 'category');
        v_before := v_before || jsonb_build_object('category', OLD."category");
        v_after := v_after || jsonb_build_object('category', NEW."category");
    END IF;
    IF OLD."published_by_id" IS DISTINCT FROM NEW."published_by_id" THEN
        v_fields := array_append(v_fields, 'published_by_id');
        v_before := v_before || jsonb_build_object('published_by_id', OLD."published_by_id");
        v_after := v_after || jsonb_build_object('published_by_id', NEW."published_by_id");
    END IF;
    IF OLD."published_at" IS DISTINCT FROM NEW."published_at" THEN
        v_fields := array_append(v_fields, 'published_at');
        v_before := v_before || jsonb_build_object('published_at', OLD."published_at");
        v_after := v_after || jsonb_build_object('published_at', NEW."published_at");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF OLD."structure" IS DISTINCT FROM NEW."structure" THEN
        v_fields := array_append(v_fields, 'structure');
    END IF;
    IF OLD."change_summary" IS DISTINCT FROM NEW."change_summary" THEN
        v_fields := array_append(v_fields, 'change_summary');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT t.workspace_id,NULL::uuid,NULL::uuid INTO o_ws,o_campaign,o_client FROM documents_documenttemplate t WHERE t.id=OLD.template_id;
    SELECT t.workspace_id,NULL::uuid,NULL::uuid INTO n_ws,n_campaign,n_client FROM documents_documenttemplate t WHERE t.id=NEW.template_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_template_version',OLD."id"::text,'moved_out',ARRAY['template_id','version','category','published_by_id','published_at','name','description','structure','change_summary']::text[],jsonb_build_object('template_id',OLD."template_id",'version',OLD."version",'category',OLD."category",'published_by_id',OLD."published_by_id",'published_at',OLD."published_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_template_version',NEW."id"::text,'moved_in',ARRAY['template_id','version','category','published_by_id','published_at','name','description','structure','change_summary']::text[],'{}'::jsonb,jsonb_build_object('template_id',NEW."template_id",'version',NEW."version",'category',NEW."category",'published_by_id',NEW."published_by_id",'published_at',NEW."published_at"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_template_version',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "template_id", "version", "category", "published_by_id", "published_at", "name", "description", "structure", "change_summary" OR DELETE ON documents_documenttemplateversion FOR EACH ROW EXECUTE FUNCTION cf076_source_17();""",
    r"""CREATE FUNCTION cf076_source_18() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document',NEW."id"::text,'created',ARRAY['campaign_id','template_version_id','owner_id','status','period_start','period_end','revision','latest_version','is_archived','archived_at','category','created_by_id','updated_by_id','title','description','structure_snapshot','content']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'template_version_id',NEW."template_version_id",'owner_id',NEW."owner_id",'status',NEW."status",'period_start',NEW."period_start",'period_end',NEW."period_end",'revision',NEW."revision",'latest_version',NEW."latest_version",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'category',NEW."category",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document',OLD."id"::text,'deleted',ARRAY['campaign_id','template_version_id','owner_id','status','period_start','period_end','revision','latest_version','is_archived','archived_at','category','created_by_id','updated_by_id','title','description','structure_snapshot','content']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'template_version_id',OLD."template_version_id",'owner_id',OLD."owner_id",'status',OLD."status",'period_start',OLD."period_start",'period_end',OLD."period_end",'revision',OLD."revision",'latest_version',OLD."latest_version",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'category',OLD."category",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."template_version_id" IS DISTINCT FROM NEW."template_version_id" THEN
        v_fields := array_append(v_fields, 'template_version_id');
        v_before := v_before || jsonb_build_object('template_version_id', OLD."template_version_id");
        v_after := v_after || jsonb_build_object('template_version_id', NEW."template_version_id");
    END IF;
    IF OLD."owner_id" IS DISTINCT FROM NEW."owner_id" THEN
        v_fields := array_append(v_fields, 'owner_id');
        v_before := v_before || jsonb_build_object('owner_id', OLD."owner_id");
        v_after := v_after || jsonb_build_object('owner_id', NEW."owner_id");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."period_start" IS DISTINCT FROM NEW."period_start" THEN
        v_fields := array_append(v_fields, 'period_start');
        v_before := v_before || jsonb_build_object('period_start', OLD."period_start");
        v_after := v_after || jsonb_build_object('period_start', NEW."period_start");
    END IF;
    IF OLD."period_end" IS DISTINCT FROM NEW."period_end" THEN
        v_fields := array_append(v_fields, 'period_end');
        v_before := v_before || jsonb_build_object('period_end', OLD."period_end");
        v_after := v_after || jsonb_build_object('period_end', NEW."period_end");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."latest_version" IS DISTINCT FROM NEW."latest_version" THEN
        v_fields := array_append(v_fields, 'latest_version');
        v_before := v_before || jsonb_build_object('latest_version', OLD."latest_version");
        v_after := v_after || jsonb_build_object('latest_version', NEW."latest_version");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."category" IS DISTINCT FROM NEW."category" THEN
        v_fields := array_append(v_fields, 'category');
        v_before := v_before || jsonb_build_object('category', OLD."category");
        v_after := v_after || jsonb_build_object('category', NEW."category");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."title" IS DISTINCT FROM NEW."title" THEN
        v_fields := array_append(v_fields, 'title');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF OLD."structure_snapshot" IS DISTINCT FROM NEW."structure_snapshot" THEN
        v_fields := array_append(v_fields, 'structure_snapshot');
    END IF;
    IF OLD."content" IS DISTINCT FROM NEW."content" THEN
        v_fields := array_append(v_fields, 'content');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document',OLD."id"::text,'moved_out',ARRAY['campaign_id','template_version_id','owner_id','status','period_start','period_end','revision','latest_version','is_archived','archived_at','category','created_by_id','updated_by_id','title','description','structure_snapshot','content']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'template_version_id',OLD."template_version_id",'owner_id',OLD."owner_id",'status',OLD."status",'period_start',OLD."period_start",'period_end',OLD."period_end",'revision',OLD."revision",'latest_version',OLD."latest_version",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'category',OLD."category",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document',NEW."id"::text,'moved_in',ARRAY['campaign_id','template_version_id','owner_id','status','period_start','period_end','revision','latest_version','is_archived','archived_at','category','created_by_id','updated_by_id','title','description','structure_snapshot','content']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'template_version_id',NEW."template_version_id",'owner_id',NEW."owner_id",'status',NEW."status",'period_start',NEW."period_start",'period_end',NEW."period_end",'revision',NEW."revision",'latest_version',NEW."latest_version",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'category',NEW."category",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'document',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "campaign_id", "template_version_id", "owner_id", "status", "period_start", "period_end", "revision", "latest_version", "is_archived", "archived_at", "category", "created_by_id", "updated_by_id", "title", "description", "structure_snapshot", "content" OR DELETE ON documents_document FOR EACH ROW EXECUTE FUNCTION cf076_source_18();""",
    r"""CREATE FUNCTION cf076_source_19() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=NEW.document_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_table',NEW."id"::text,'created',ARRAY['document_id','schema_revision','section_id','columns','settings']::text[],'{}'::jsonb,jsonb_build_object('document_id',NEW."document_id",'schema_revision',NEW."schema_revision"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=OLD.document_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_table',OLD."id"::text,'deleted',ARRAY['document_id','schema_revision','section_id','columns','settings']::text[],jsonb_build_object('document_id',OLD."document_id",'schema_revision',OLD."schema_revision"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."document_id" IS DISTINCT FROM NEW."document_id" THEN
        v_fields := array_append(v_fields, 'document_id');
        v_before := v_before || jsonb_build_object('document_id', OLD."document_id");
        v_after := v_after || jsonb_build_object('document_id', NEW."document_id");
    END IF;
    IF OLD."schema_revision" IS DISTINCT FROM NEW."schema_revision" THEN
        v_fields := array_append(v_fields, 'schema_revision');
        v_before := v_before || jsonb_build_object('schema_revision', OLD."schema_revision");
        v_after := v_after || jsonb_build_object('schema_revision', NEW."schema_revision");
    END IF;
    IF OLD."section_id" IS DISTINCT FROM NEW."section_id" THEN
        v_fields := array_append(v_fields, 'section_id');
    END IF;
    IF OLD."columns" IS DISTINCT FROM NEW."columns" THEN
        v_fields := array_append(v_fields, 'columns');
    END IF;
    IF OLD."settings" IS DISTINCT FROM NEW."settings" THEN
        v_fields := array_append(v_fields, 'settings');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=OLD.document_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=NEW.document_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_table',OLD."id"::text,'moved_out',ARRAY['document_id','schema_revision','section_id','columns','settings']::text[],jsonb_build_object('document_id',OLD."document_id",'schema_revision',OLD."schema_revision"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_table',NEW."id"::text,'moved_in',ARRAY['document_id','schema_revision','section_id','columns','settings']::text[],'{}'::jsonb,jsonb_build_object('document_id',NEW."document_id",'schema_revision',NEW."schema_revision"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_table',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "document_id", "schema_revision", "section_id", "columns", "settings" OR DELETE ON documents_documenttable FOR EACH ROW EXECUTE FUNCTION cf076_source_19();""",
    r"""CREATE FUNCTION cf076_source_20() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM documents_documenttable t JOIN documents_document d ON d.id=t.document_id JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE t.id=NEW.table_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_table_row',NEW."id"::text,'created',ARRAY['table_id','position','revision','values']::text[],'{}'::jsonb,jsonb_build_object('table_id',NEW."table_id",'position',NEW."position",'revision',NEW."revision"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM documents_documenttable t JOIN documents_document d ON d.id=t.document_id JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE t.id=OLD.table_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_table_row',OLD."id"::text,'deleted',ARRAY['table_id','position','revision','values']::text[],jsonb_build_object('table_id',OLD."table_id",'position',OLD."position",'revision',OLD."revision"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."table_id" IS DISTINCT FROM NEW."table_id" THEN
        v_fields := array_append(v_fields, 'table_id');
        v_before := v_before || jsonb_build_object('table_id', OLD."table_id");
        v_after := v_after || jsonb_build_object('table_id', NEW."table_id");
    END IF;
    IF OLD."position" IS DISTINCT FROM NEW."position" THEN
        v_fields := array_append(v_fields, 'position');
        v_before := v_before || jsonb_build_object('position', OLD."position");
        v_after := v_after || jsonb_build_object('position', NEW."position");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."values" IS DISTINCT FROM NEW."values" THEN
        v_fields := array_append(v_fields, 'values');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM documents_documenttable t JOIN documents_document d ON d.id=t.document_id JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE t.id=OLD.table_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM documents_documenttable t JOIN documents_document d ON d.id=t.document_id JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE t.id=NEW.table_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_table_row',OLD."id"::text,'moved_out',ARRAY['table_id','position','revision','values']::text[],jsonb_build_object('table_id',OLD."table_id",'position',OLD."position",'revision',OLD."revision"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_table_row',NEW."id"::text,'moved_in',ARRAY['table_id','position','revision','values']::text[],'{}'::jsonb,jsonb_build_object('table_id',NEW."table_id",'position',NEW."position",'revision',NEW."revision"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_table_row',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "table_id", "position", "revision", "values" OR DELETE ON documents_documenttablerow FOR EACH ROW EXECUTE FUNCTION cf076_source_20();""",
    r"""CREATE FUNCTION cf076_source_21() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=NEW.document_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_version',NEW."id"::text,'version_created',ARRAY['document_id','version_number','document_revision','storage_type','operation_type','change_count','schema_version','created_by_id','restored_from_id','summary','description']::text[],'{}'::jsonb,jsonb_build_object('document_id',NEW."document_id",'version_number',NEW."version_number",'document_revision',NEW."document_revision",'storage_type',NEW."storage_type",'operation_type',NEW."operation_type",'change_count',NEW."change_count",'schema_version',NEW."schema_version",'created_by_id',NEW."created_by_id",'restored_from_id',NEW."restored_from_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=OLD.document_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_version',OLD."id"::text,'deleted',ARRAY['document_id','version_number','document_revision','storage_type','operation_type','change_count','schema_version','created_by_id','restored_from_id','summary','description']::text[],jsonb_build_object('document_id',OLD."document_id",'version_number',OLD."version_number",'document_revision',OLD."document_revision",'storage_type',OLD."storage_type",'operation_type',OLD."operation_type",'change_count',OLD."change_count",'schema_version',OLD."schema_version",'created_by_id',OLD."created_by_id",'restored_from_id',OLD."restored_from_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."document_id" IS DISTINCT FROM NEW."document_id" THEN
        v_fields := array_append(v_fields, 'document_id');
        v_before := v_before || jsonb_build_object('document_id', OLD."document_id");
        v_after := v_after || jsonb_build_object('document_id', NEW."document_id");
    END IF;
    IF OLD."version_number" IS DISTINCT FROM NEW."version_number" THEN
        v_fields := array_append(v_fields, 'version_number');
        v_before := v_before || jsonb_build_object('version_number', OLD."version_number");
        v_after := v_after || jsonb_build_object('version_number', NEW."version_number");
    END IF;
    IF OLD."document_revision" IS DISTINCT FROM NEW."document_revision" THEN
        v_fields := array_append(v_fields, 'document_revision');
        v_before := v_before || jsonb_build_object('document_revision', OLD."document_revision");
        v_after := v_after || jsonb_build_object('document_revision', NEW."document_revision");
    END IF;
    IF OLD."storage_type" IS DISTINCT FROM NEW."storage_type" THEN
        v_fields := array_append(v_fields, 'storage_type');
        v_before := v_before || jsonb_build_object('storage_type', OLD."storage_type");
        v_after := v_after || jsonb_build_object('storage_type', NEW."storage_type");
    END IF;
    IF OLD."operation_type" IS DISTINCT FROM NEW."operation_type" THEN
        v_fields := array_append(v_fields, 'operation_type');
        v_before := v_before || jsonb_build_object('operation_type', OLD."operation_type");
        v_after := v_after || jsonb_build_object('operation_type', NEW."operation_type");
    END IF;
    IF OLD."change_count" IS DISTINCT FROM NEW."change_count" THEN
        v_fields := array_append(v_fields, 'change_count');
        v_before := v_before || jsonb_build_object('change_count', OLD."change_count");
        v_after := v_after || jsonb_build_object('change_count', NEW."change_count");
    END IF;
    IF OLD."schema_version" IS DISTINCT FROM NEW."schema_version" THEN
        v_fields := array_append(v_fields, 'schema_version');
        v_before := v_before || jsonb_build_object('schema_version', OLD."schema_version");
        v_after := v_after || jsonb_build_object('schema_version', NEW."schema_version");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."restored_from_id" IS DISTINCT FROM NEW."restored_from_id" THEN
        v_fields := array_append(v_fields, 'restored_from_id');
        v_before := v_before || jsonb_build_object('restored_from_id', OLD."restored_from_id");
        v_after := v_after || jsonb_build_object('restored_from_id', NEW."restored_from_id");
    END IF;
    IF OLD."summary" IS DISTINCT FROM NEW."summary" THEN
        v_fields := array_append(v_fields, 'summary');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=OLD.document_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=NEW.document_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'document_version',OLD."id"::text,'moved_out',ARRAY['document_id','version_number','document_revision','storage_type','operation_type','change_count','schema_version','created_by_id','restored_from_id','summary','description']::text[],jsonb_build_object('document_id',OLD."document_id",'version_number',OLD."version_number",'document_revision',OLD."document_revision",'storage_type',OLD."storage_type",'operation_type',OLD."operation_type",'change_count',OLD."change_count",'schema_version',OLD."schema_version",'created_by_id',OLD."created_by_id",'restored_from_id',OLD."restored_from_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_version',NEW."id"::text,'moved_in',ARRAY['document_id','version_number','document_revision','storage_type','operation_type','change_count','schema_version','created_by_id','restored_from_id','summary','description']::text[],'{}'::jsonb,jsonb_build_object('document_id',NEW."document_id",'version_number',NEW."version_number",'document_revision',NEW."document_revision",'storage_type',NEW."storage_type",'operation_type',NEW."operation_type",'change_count',NEW."change_count",'schema_version',NEW."schema_version",'created_by_id',NEW."created_by_id",'restored_from_id',NEW."restored_from_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'document_version',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "document_id", "version_number", "document_revision", "storage_type", "operation_type", "change_count", "schema_version", "created_by_id", "restored_from_id", "summary", "description" OR DELETE ON documents_documentversion FOR EACH ROW EXECUTE FUNCTION cf076_source_21();""",
    r"""CREATE FUNCTION cf076_source_22() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_approval',NEW."id"::text,'created',ARRAY['task_id','requested_by_id','reviewer_id','status','decided_by_id','decided_at','cancelled_at','submission_message','decision_comment']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'requested_by_id',NEW."requested_by_id",'reviewer_id',NEW."reviewer_id",'status',NEW."status",'decided_by_id',NEW."decided_by_id",'decided_at',NEW."decided_at",'cancelled_at',NEW."cancelled_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_approval',OLD."id"::text,'deleted',ARRAY['task_id','requested_by_id','reviewer_id','status','decided_by_id','decided_at','cancelled_at','submission_message','decision_comment']::text[],jsonb_build_object('task_id',OLD."task_id",'requested_by_id',OLD."requested_by_id",'reviewer_id',OLD."reviewer_id",'status',OLD."status",'decided_by_id',OLD."decided_by_id",'decided_at',OLD."decided_at",'cancelled_at',OLD."cancelled_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."requested_by_id" IS DISTINCT FROM NEW."requested_by_id" THEN
        v_fields := array_append(v_fields, 'requested_by_id');
        v_before := v_before || jsonb_build_object('requested_by_id', OLD."requested_by_id");
        v_after := v_after || jsonb_build_object('requested_by_id', NEW."requested_by_id");
    END IF;
    IF OLD."reviewer_id" IS DISTINCT FROM NEW."reviewer_id" THEN
        v_fields := array_append(v_fields, 'reviewer_id');
        v_before := v_before || jsonb_build_object('reviewer_id', OLD."reviewer_id");
        v_after := v_after || jsonb_build_object('reviewer_id', NEW."reviewer_id");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."decided_by_id" IS DISTINCT FROM NEW."decided_by_id" THEN
        v_fields := array_append(v_fields, 'decided_by_id');
        v_before := v_before || jsonb_build_object('decided_by_id', OLD."decided_by_id");
        v_after := v_after || jsonb_build_object('decided_by_id', NEW."decided_by_id");
    END IF;
    IF OLD."decided_at" IS DISTINCT FROM NEW."decided_at" THEN
        v_fields := array_append(v_fields, 'decided_at');
        v_before := v_before || jsonb_build_object('decided_at', OLD."decided_at");
        v_after := v_after || jsonb_build_object('decided_at', NEW."decided_at");
    END IF;
    IF OLD."cancelled_at" IS DISTINCT FROM NEW."cancelled_at" THEN
        v_fields := array_append(v_fields, 'cancelled_at');
        v_before := v_before || jsonb_build_object('cancelled_at', OLD."cancelled_at");
        v_after := v_after || jsonb_build_object('cancelled_at', NEW."cancelled_at");
    END IF;
    IF OLD."submission_message" IS DISTINCT FROM NEW."submission_message" THEN
        v_fields := array_append(v_fields, 'submission_message');
    END IF;
    IF OLD."decision_comment" IS DISTINCT FROM NEW."decision_comment" THEN
        v_fields := array_append(v_fields, 'decision_comment');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_approval',OLD."id"::text,'moved_out',ARRAY['task_id','requested_by_id','reviewer_id','status','decided_by_id','decided_at','cancelled_at','submission_message','decision_comment']::text[],jsonb_build_object('task_id',OLD."task_id",'requested_by_id',OLD."requested_by_id",'reviewer_id',OLD."reviewer_id",'status',OLD."status",'decided_by_id',OLD."decided_by_id",'decided_at',OLD."decided_at",'cancelled_at',OLD."cancelled_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_approval',NEW."id"::text,'moved_in',ARRAY['task_id','requested_by_id','reviewer_id','status','decided_by_id','decided_at','cancelled_at','submission_message','decision_comment']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'requested_by_id',NEW."requested_by_id",'reviewer_id',NEW."reviewer_id",'status',NEW."status",'decided_by_id',NEW."decided_by_id",'decided_at',NEW."decided_at",'cancelled_at',NEW."cancelled_at"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_approval',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "task_id", "requested_by_id", "reviewer_id", "status", "decided_by_id", "decided_at", "cancelled_at", "submission_message", "decision_comment" OR DELETE ON approvals_taskapproval FOR EACH ROW EXECUTE FUNCTION cf076_source_22();""",
    r"""CREATE FUNCTION cf076_source_23() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, NULL::uuid, c.id INTO n_ws,n_campaign,n_client FROM clients_client c WHERE c.id=NEW.client_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'client_reviewer_access',NEW."id"::text,'created',ARRAY['client_id','member_id','granted_by_id','is_active','revoked_at']::text[],'{}'::jsonb,jsonb_build_object('client_id',NEW."client_id",'member_id',NEW."member_id",'granted_by_id',NEW."granted_by_id",'is_active',NEW."is_active",'revoked_at',NEW."revoked_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, NULL::uuid, c.id INTO o_ws,o_campaign,o_client FROM clients_client c WHERE c.id=OLD.client_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'client_reviewer_access',OLD."id"::text,'deleted',ARRAY['client_id','member_id','granted_by_id','is_active','revoked_at']::text[],jsonb_build_object('client_id',OLD."client_id",'member_id',OLD."member_id",'granted_by_id',OLD."granted_by_id",'is_active',OLD."is_active",'revoked_at',OLD."revoked_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF OLD."granted_by_id" IS DISTINCT FROM NEW."granted_by_id" THEN
        v_fields := array_append(v_fields, 'granted_by_id');
        v_before := v_before || jsonb_build_object('granted_by_id', OLD."granted_by_id");
        v_after := v_after || jsonb_build_object('granted_by_id', NEW."granted_by_id");
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_fields := array_append(v_fields, 'is_active');
        v_before := v_before || jsonb_build_object('is_active', OLD."is_active");
        v_after := v_after || jsonb_build_object('is_active', NEW."is_active");
    END IF;
    IF OLD."revoked_at" IS DISTINCT FROM NEW."revoked_at" THEN
        v_fields := array_append(v_fields, 'revoked_at');
        v_before := v_before || jsonb_build_object('revoked_at', OLD."revoked_at");
        v_after := v_after || jsonb_build_object('revoked_at', NEW."revoked_at");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, NULL::uuid, c.id INTO o_ws,o_campaign,o_client FROM clients_client c WHERE c.id=OLD.client_id;
    SELECT c.workspace_id, NULL::uuid, c.id INTO n_ws,n_campaign,n_client FROM clients_client c WHERE c.id=NEW.client_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'client_reviewer_access',OLD."id"::text,'moved_out',ARRAY['client_id','member_id','granted_by_id','is_active','revoked_at']::text[],jsonb_build_object('client_id',OLD."client_id",'member_id',OLD."member_id",'granted_by_id',OLD."granted_by_id",'is_active',OLD."is_active",'revoked_at',OLD."revoked_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'client_reviewer_access',NEW."id"::text,'moved_in',ARRAY['client_id','member_id','granted_by_id','is_active','revoked_at']::text[],'{}'::jsonb,jsonb_build_object('client_id',NEW."client_id",'member_id',NEW."member_id",'granted_by_id',NEW."granted_by_id",'is_active',NEW."is_active",'revoked_at',NEW."revoked_at"));
        RETURN NEW;
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_action := CASE WHEN NEW."is_active" THEN 'activated' ELSE 'deactivated' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'client_reviewer_access',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "client_id", "member_id", "granted_by_id", "is_active", "revoked_at" OR DELETE ON approvals_clientrevieweraccess FOR EACH ROW EXECUTE FUNCTION cf076_source_23();""",
    r"""CREATE FUNCTION cf076_source_24() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow',NEW."id"::text,'created',ARRAY['workspace_id','client_id','target_type','revision','is_active','created_by_id','name','description']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'client_id',NEW."client_id",'target_type',NEW."target_type",'revision',NEW."revision",'is_active',NEW."is_active",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_workflow',OLD."id"::text,'deleted',ARRAY['workspace_id','client_id','target_type','revision','is_active','created_by_id','name','description']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'client_id',OLD."client_id",'target_type',OLD."target_type",'revision',OLD."revision",'is_active',OLD."is_active",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."target_type" IS DISTINCT FROM NEW."target_type" THEN
        v_fields := array_append(v_fields, 'target_type');
        v_before := v_before || jsonb_build_object('target_type', OLD."target_type");
        v_after := v_after || jsonb_build_object('target_type', NEW."target_type");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_fields := array_append(v_fields, 'is_active');
        v_before := v_before || jsonb_build_object('is_active', OLD."is_active");
        v_after := v_after || jsonb_build_object('is_active', NEW."is_active");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_workflow',OLD."id"::text,'moved_out',ARRAY['workspace_id','client_id','target_type','revision','is_active','created_by_id','name','description']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'client_id',OLD."client_id",'target_type',OLD."target_type",'revision',OLD."revision",'is_active',OLD."is_active",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow',NEW."id"::text,'moved_in',ARRAY['workspace_id','client_id','target_type','revision','is_active','created_by_id','name','description']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'client_id',NEW."client_id",'target_type',NEW."target_type",'revision',NEW."revision",'is_active',NEW."is_active",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_action := CASE WHEN NEW."is_active" THEN 'activated' ELSE 'deactivated' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "client_id", "target_type", "revision", "is_active", "created_by_id", "name", "description" OR DELETE ON approvals_approvalworkflow FOR EACH ROW EXECUTE FUNCTION cf076_source_24();""",
    r"""CREATE FUNCTION cf076_source_25() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT w.workspace_id, NULL::uuid, w.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalworkflow w WHERE w.id=NEW.workflow_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow_stage',NEW."id"::text,'created',ARRAY['workflow_id','position','stage_type','policy','name']::text[],'{}'::jsonb,jsonb_build_object('workflow_id',NEW."workflow_id",'position',NEW."position",'stage_type',NEW."stage_type",'policy',NEW."policy"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT w.workspace_id, NULL::uuid, w.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalworkflow w WHERE w.id=OLD.workflow_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_workflow_stage',OLD."id"::text,'deleted',ARRAY['workflow_id','position','stage_type','policy','name']::text[],jsonb_build_object('workflow_id',OLD."workflow_id",'position',OLD."position",'stage_type',OLD."stage_type",'policy',OLD."policy"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workflow_id" IS DISTINCT FROM NEW."workflow_id" THEN
        v_fields := array_append(v_fields, 'workflow_id');
        v_before := v_before || jsonb_build_object('workflow_id', OLD."workflow_id");
        v_after := v_after || jsonb_build_object('workflow_id', NEW."workflow_id");
    END IF;
    IF OLD."position" IS DISTINCT FROM NEW."position" THEN
        v_fields := array_append(v_fields, 'position');
        v_before := v_before || jsonb_build_object('position', OLD."position");
        v_after := v_after || jsonb_build_object('position', NEW."position");
    END IF;
    IF OLD."stage_type" IS DISTINCT FROM NEW."stage_type" THEN
        v_fields := array_append(v_fields, 'stage_type');
        v_before := v_before || jsonb_build_object('stage_type', OLD."stage_type");
        v_after := v_after || jsonb_build_object('stage_type', NEW."stage_type");
    END IF;
    IF OLD."policy" IS DISTINCT FROM NEW."policy" THEN
        v_fields := array_append(v_fields, 'policy');
        v_before := v_before || jsonb_build_object('policy', OLD."policy");
        v_after := v_after || jsonb_build_object('policy', NEW."policy");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT w.workspace_id, NULL::uuid, w.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalworkflow w WHERE w.id=OLD.workflow_id;
    SELECT w.workspace_id, NULL::uuid, w.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalworkflow w WHERE w.id=NEW.workflow_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_workflow_stage',OLD."id"::text,'moved_out',ARRAY['workflow_id','position','stage_type','policy','name']::text[],jsonb_build_object('workflow_id',OLD."workflow_id",'position',OLD."position",'stage_type',OLD."stage_type",'policy',OLD."policy"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow_stage',NEW."id"::text,'moved_in',ARRAY['workflow_id','position','stage_type','policy','name']::text[],'{}'::jsonb,jsonb_build_object('workflow_id',NEW."workflow_id",'position',NEW."position",'stage_type',NEW."stage_type",'policy',NEW."policy"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow_stage',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workflow_id", "position", "stage_type", "policy", "name" OR DELETE ON approvals_approvalworkflowstage FOR EACH ROW EXECUTE FUNCTION cf076_source_25();""",
    r"""CREATE FUNCTION cf076_source_26() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT w.workspace_id, NULL::uuid, w.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalworkflowstage s JOIN approvals_approvalworkflow w ON w.id=s.workflow_id WHERE s.id=NEW.stage_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow_reviewer',NEW."id"::text,'created',ARRAY['stage_id','member_id']::text[],'{}'::jsonb,jsonb_build_object('stage_id',NEW."stage_id",'member_id',NEW."member_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT w.workspace_id, NULL::uuid, w.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalworkflowstage s JOIN approvals_approvalworkflow w ON w.id=s.workflow_id WHERE s.id=OLD.stage_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_workflow_reviewer',OLD."id"::text,'deleted',ARRAY['stage_id','member_id']::text[],jsonb_build_object('stage_id',OLD."stage_id",'member_id',OLD."member_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."stage_id" IS DISTINCT FROM NEW."stage_id" THEN
        v_fields := array_append(v_fields, 'stage_id');
        v_before := v_before || jsonb_build_object('stage_id', OLD."stage_id");
        v_after := v_after || jsonb_build_object('stage_id', NEW."stage_id");
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT w.workspace_id, NULL::uuid, w.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalworkflowstage s JOIN approvals_approvalworkflow w ON w.id=s.workflow_id WHERE s.id=OLD.stage_id;
    SELECT w.workspace_id, NULL::uuid, w.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalworkflowstage s JOIN approvals_approvalworkflow w ON w.id=s.workflow_id WHERE s.id=NEW.stage_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_workflow_reviewer',OLD."id"::text,'moved_out',ARRAY['stage_id','member_id']::text[],jsonb_build_object('stage_id',OLD."stage_id",'member_id',OLD."member_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow_reviewer',NEW."id"::text,'moved_in',ARRAY['stage_id','member_id']::text[],'{}'::jsonb,jsonb_build_object('stage_id',NEW."stage_id",'member_id',NEW."member_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_workflow_reviewer',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "stage_id", "member_id" OR DELETE ON approvals_approvalworkflowstagereviewer FOR EACH ROW EXECUTE FUNCTION cf076_source_26();""",
    r"""CREATE FUNCTION cf076_source_27() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_request',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','workflow_id','workflow_revision','target_type','content_item_id','content_revision','document_id','document_version_id','previous_request_id','status','requested_by_id','cancelled_by_id','completed_at','workflow_name','submission_message','cancellation_reason']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'workflow_id',NEW."workflow_id",'workflow_revision',NEW."workflow_revision",'target_type',NEW."target_type",'content_item_id',NEW."content_item_id",'content_revision',NEW."content_revision",'document_id',NEW."document_id",'document_version_id',NEW."document_version_id",'previous_request_id',NEW."previous_request_id",'status',NEW."status",'requested_by_id',NEW."requested_by_id",'cancelled_by_id',NEW."cancelled_by_id",'completed_at',NEW."completed_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_request',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','workflow_id','workflow_revision','target_type','content_item_id','content_revision','document_id','document_version_id','previous_request_id','status','requested_by_id','cancelled_by_id','completed_at','workflow_name','submission_message','cancellation_reason']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'workflow_id',OLD."workflow_id",'workflow_revision',OLD."workflow_revision",'target_type',OLD."target_type",'content_item_id',OLD."content_item_id",'content_revision',OLD."content_revision",'document_id',OLD."document_id",'document_version_id',OLD."document_version_id",'previous_request_id',OLD."previous_request_id",'status',OLD."status",'requested_by_id',OLD."requested_by_id",'cancelled_by_id',OLD."cancelled_by_id",'completed_at',OLD."completed_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."workflow_id" IS DISTINCT FROM NEW."workflow_id" THEN
        v_fields := array_append(v_fields, 'workflow_id');
        v_before := v_before || jsonb_build_object('workflow_id', OLD."workflow_id");
        v_after := v_after || jsonb_build_object('workflow_id', NEW."workflow_id");
    END IF;
    IF OLD."workflow_revision" IS DISTINCT FROM NEW."workflow_revision" THEN
        v_fields := array_append(v_fields, 'workflow_revision');
        v_before := v_before || jsonb_build_object('workflow_revision', OLD."workflow_revision");
        v_after := v_after || jsonb_build_object('workflow_revision', NEW."workflow_revision");
    END IF;
    IF OLD."target_type" IS DISTINCT FROM NEW."target_type" THEN
        v_fields := array_append(v_fields, 'target_type');
        v_before := v_before || jsonb_build_object('target_type', OLD."target_type");
        v_after := v_after || jsonb_build_object('target_type', NEW."target_type");
    END IF;
    IF OLD."content_item_id" IS DISTINCT FROM NEW."content_item_id" THEN
        v_fields := array_append(v_fields, 'content_item_id');
        v_before := v_before || jsonb_build_object('content_item_id', OLD."content_item_id");
        v_after := v_after || jsonb_build_object('content_item_id', NEW."content_item_id");
    END IF;
    IF OLD."content_revision" IS DISTINCT FROM NEW."content_revision" THEN
        v_fields := array_append(v_fields, 'content_revision');
        v_before := v_before || jsonb_build_object('content_revision', OLD."content_revision");
        v_after := v_after || jsonb_build_object('content_revision', NEW."content_revision");
    END IF;
    IF OLD."document_id" IS DISTINCT FROM NEW."document_id" THEN
        v_fields := array_append(v_fields, 'document_id');
        v_before := v_before || jsonb_build_object('document_id', OLD."document_id");
        v_after := v_after || jsonb_build_object('document_id', NEW."document_id");
    END IF;
    IF OLD."document_version_id" IS DISTINCT FROM NEW."document_version_id" THEN
        v_fields := array_append(v_fields, 'document_version_id');
        v_before := v_before || jsonb_build_object('document_version_id', OLD."document_version_id");
        v_after := v_after || jsonb_build_object('document_version_id', NEW."document_version_id");
    END IF;
    IF OLD."previous_request_id" IS DISTINCT FROM NEW."previous_request_id" THEN
        v_fields := array_append(v_fields, 'previous_request_id');
        v_before := v_before || jsonb_build_object('previous_request_id', OLD."previous_request_id");
        v_after := v_after || jsonb_build_object('previous_request_id', NEW."previous_request_id");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."requested_by_id" IS DISTINCT FROM NEW."requested_by_id" THEN
        v_fields := array_append(v_fields, 'requested_by_id');
        v_before := v_before || jsonb_build_object('requested_by_id', OLD."requested_by_id");
        v_after := v_after || jsonb_build_object('requested_by_id', NEW."requested_by_id");
    END IF;
    IF OLD."cancelled_by_id" IS DISTINCT FROM NEW."cancelled_by_id" THEN
        v_fields := array_append(v_fields, 'cancelled_by_id');
        v_before := v_before || jsonb_build_object('cancelled_by_id', OLD."cancelled_by_id");
        v_after := v_after || jsonb_build_object('cancelled_by_id', NEW."cancelled_by_id");
    END IF;
    IF OLD."completed_at" IS DISTINCT FROM NEW."completed_at" THEN
        v_fields := array_append(v_fields, 'completed_at');
        v_before := v_before || jsonb_build_object('completed_at', OLD."completed_at");
        v_after := v_after || jsonb_build_object('completed_at', NEW."completed_at");
    END IF;
    IF OLD."workflow_name" IS DISTINCT FROM NEW."workflow_name" THEN
        v_fields := array_append(v_fields, 'workflow_name');
    END IF;
    IF OLD."submission_message" IS DISTINCT FROM NEW."submission_message" THEN
        v_fields := array_append(v_fields, 'submission_message');
    END IF;
    IF OLD."cancellation_reason" IS DISTINCT FROM NEW."cancellation_reason" THEN
        v_fields := array_append(v_fields, 'cancellation_reason');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_request',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','workflow_id','workflow_revision','target_type','content_item_id','content_revision','document_id','document_version_id','previous_request_id','status','requested_by_id','cancelled_by_id','completed_at','workflow_name','submission_message','cancellation_reason']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'workflow_id',OLD."workflow_id",'workflow_revision',OLD."workflow_revision",'target_type',OLD."target_type",'content_item_id',OLD."content_item_id",'content_revision',OLD."content_revision",'document_id',OLD."document_id",'document_version_id',OLD."document_version_id",'previous_request_id',OLD."previous_request_id",'status',OLD."status",'requested_by_id',OLD."requested_by_id",'cancelled_by_id',OLD."cancelled_by_id",'completed_at',OLD."completed_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_request',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','workflow_id','workflow_revision','target_type','content_item_id','content_revision','document_id','document_version_id','previous_request_id','status','requested_by_id','cancelled_by_id','completed_at','workflow_name','submission_message','cancellation_reason']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'workflow_id',NEW."workflow_id",'workflow_revision',NEW."workflow_revision",'target_type',NEW."target_type",'content_item_id',NEW."content_item_id",'content_revision',NEW."content_revision",'document_id',NEW."document_id",'document_version_id',NEW."document_version_id",'previous_request_id',NEW."previous_request_id",'status',NEW."status",'requested_by_id',NEW."requested_by_id",'cancelled_by_id',NEW."cancelled_by_id",'completed_at',NEW."completed_at"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_request',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "workflow_id", "workflow_revision", "target_type", "content_item_id", "content_revision", "document_id", "document_version_id", "previous_request_id", "status", "requested_by_id", "cancelled_by_id", "completed_at", "workflow_name", "submission_message", "cancellation_reason" OR DELETE ON approvals_approvalrequest FOR EACH ROW EXECUTE FUNCTION cf076_source_27();""",
    r"""CREATE FUNCTION cf076_source_28() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalrequest a WHERE a.id=NEW.request_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_stage',NEW."id"::text,'created',ARRAY['request_id','source_stage_id','position','stage_type','policy','status','started_at','completed_at','name']::text[],'{}'::jsonb,jsonb_build_object('request_id',NEW."request_id",'source_stage_id',NEW."source_stage_id",'position',NEW."position",'stage_type',NEW."stage_type",'policy',NEW."policy",'status',NEW."status",'started_at',NEW."started_at",'completed_at',NEW."completed_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalrequest a WHERE a.id=OLD.request_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_stage',OLD."id"::text,'deleted',ARRAY['request_id','source_stage_id','position','stage_type','policy','status','started_at','completed_at','name']::text[],jsonb_build_object('request_id',OLD."request_id",'source_stage_id',OLD."source_stage_id",'position',OLD."position",'stage_type',OLD."stage_type",'policy',OLD."policy",'status',OLD."status",'started_at',OLD."started_at",'completed_at',OLD."completed_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."request_id" IS DISTINCT FROM NEW."request_id" THEN
        v_fields := array_append(v_fields, 'request_id');
        v_before := v_before || jsonb_build_object('request_id', OLD."request_id");
        v_after := v_after || jsonb_build_object('request_id', NEW."request_id");
    END IF;
    IF OLD."source_stage_id" IS DISTINCT FROM NEW."source_stage_id" THEN
        v_fields := array_append(v_fields, 'source_stage_id');
        v_before := v_before || jsonb_build_object('source_stage_id', OLD."source_stage_id");
        v_after := v_after || jsonb_build_object('source_stage_id', NEW."source_stage_id");
    END IF;
    IF OLD."position" IS DISTINCT FROM NEW."position" THEN
        v_fields := array_append(v_fields, 'position');
        v_before := v_before || jsonb_build_object('position', OLD."position");
        v_after := v_after || jsonb_build_object('position', NEW."position");
    END IF;
    IF OLD."stage_type" IS DISTINCT FROM NEW."stage_type" THEN
        v_fields := array_append(v_fields, 'stage_type');
        v_before := v_before || jsonb_build_object('stage_type', OLD."stage_type");
        v_after := v_after || jsonb_build_object('stage_type', NEW."stage_type");
    END IF;
    IF OLD."policy" IS DISTINCT FROM NEW."policy" THEN
        v_fields := array_append(v_fields, 'policy');
        v_before := v_before || jsonb_build_object('policy', OLD."policy");
        v_after := v_after || jsonb_build_object('policy', NEW."policy");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."started_at" IS DISTINCT FROM NEW."started_at" THEN
        v_fields := array_append(v_fields, 'started_at');
        v_before := v_before || jsonb_build_object('started_at', OLD."started_at");
        v_after := v_after || jsonb_build_object('started_at', NEW."started_at");
    END IF;
    IF OLD."completed_at" IS DISTINCT FROM NEW."completed_at" THEN
        v_fields := array_append(v_fields, 'completed_at');
        v_before := v_before || jsonb_build_object('completed_at', OLD."completed_at");
        v_after := v_after || jsonb_build_object('completed_at', NEW."completed_at");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalrequest a WHERE a.id=OLD.request_id;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalrequest a WHERE a.id=NEW.request_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_stage',OLD."id"::text,'moved_out',ARRAY['request_id','source_stage_id','position','stage_type','policy','status','started_at','completed_at','name']::text[],jsonb_build_object('request_id',OLD."request_id",'source_stage_id',OLD."source_stage_id",'position',OLD."position",'stage_type',OLD."stage_type",'policy',OLD."policy",'status',OLD."status",'started_at',OLD."started_at",'completed_at',OLD."completed_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_stage',NEW."id"::text,'moved_in',ARRAY['request_id','source_stage_id','position','stage_type','policy','status','started_at','completed_at','name']::text[],'{}'::jsonb,jsonb_build_object('request_id',NEW."request_id",'source_stage_id',NEW."source_stage_id",'position',NEW."position",'stage_type',NEW."stage_type",'policy',NEW."policy",'status',NEW."status",'started_at',NEW."started_at",'completed_at',NEW."completed_at"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_stage',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "request_id", "source_stage_id", "position", "stage_type", "policy", "status", "started_at", "completed_at", "name" OR DELETE ON approvals_approvalrequeststage FOR EACH ROW EXECUTE FUNCTION cf076_source_28();""",
    r"""CREATE FUNCTION cf076_source_29() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalrequeststage s JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE s.id=NEW.stage_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_reviewer',NEW."id"::text,'created',ARRAY['stage_id','member_id','status','activated_at','completed_at']::text[],'{}'::jsonb,jsonb_build_object('stage_id',NEW."stage_id",'member_id',NEW."member_id",'status',NEW."status",'activated_at',NEW."activated_at",'completed_at',NEW."completed_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalrequeststage s JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE s.id=OLD.stage_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_reviewer',OLD."id"::text,'deleted',ARRAY['stage_id','member_id','status','activated_at','completed_at']::text[],jsonb_build_object('stage_id',OLD."stage_id",'member_id',OLD."member_id",'status',OLD."status",'activated_at',OLD."activated_at",'completed_at',OLD."completed_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."stage_id" IS DISTINCT FROM NEW."stage_id" THEN
        v_fields := array_append(v_fields, 'stage_id');
        v_before := v_before || jsonb_build_object('stage_id', OLD."stage_id");
        v_after := v_after || jsonb_build_object('stage_id', NEW."stage_id");
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."activated_at" IS DISTINCT FROM NEW."activated_at" THEN
        v_fields := array_append(v_fields, 'activated_at');
        v_before := v_before || jsonb_build_object('activated_at', OLD."activated_at");
        v_after := v_after || jsonb_build_object('activated_at', NEW."activated_at");
    END IF;
    IF OLD."completed_at" IS DISTINCT FROM NEW."completed_at" THEN
        v_fields := array_append(v_fields, 'completed_at');
        v_before := v_before || jsonb_build_object('completed_at', OLD."completed_at");
        v_after := v_after || jsonb_build_object('completed_at', NEW."completed_at");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalrequeststage s JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE s.id=OLD.stage_id;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalrequeststage s JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE s.id=NEW.stage_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_reviewer',OLD."id"::text,'moved_out',ARRAY['stage_id','member_id','status','activated_at','completed_at']::text[],jsonb_build_object('stage_id',OLD."stage_id",'member_id',OLD."member_id",'status',OLD."status",'activated_at',OLD."activated_at",'completed_at',OLD."completed_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_reviewer',NEW."id"::text,'moved_in',ARRAY['stage_id','member_id','status','activated_at','completed_at']::text[],'{}'::jsonb,jsonb_build_object('stage_id',NEW."stage_id",'member_id',NEW."member_id",'status',NEW."status",'activated_at',NEW."activated_at",'completed_at',NEW."completed_at"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_reviewer',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "stage_id", "member_id", "status", "activated_at", "completed_at" OR DELETE ON approvals_approvalrequestreviewer FOR EACH ROW EXECUTE FUNCTION cf076_source_29();""",
    r"""CREATE FUNCTION cf076_source_30() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalrequestreviewer rr JOIN approvals_approvalrequeststage s ON s.id=rNEW.stage_id JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE rNEW.id=NEW.reviewer_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_decision',NEW."id"::text,'decision_recorded',ARRAY['reviewer_id','decided_by_id','decision','comment']::text[],'{}'::jsonb,jsonb_build_object('reviewer_id',NEW."reviewer_id",'decided_by_id',NEW."decided_by_id",'decision',NEW."decision"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalrequestreviewer rr JOIN approvals_approvalrequeststage s ON s.id=rOLD.stage_id JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE rOLD.id=OLD.reviewer_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_decision',OLD."id"::text,'deleted',ARRAY['reviewer_id','decided_by_id','decision','comment']::text[],jsonb_build_object('reviewer_id',OLD."reviewer_id",'decided_by_id',OLD."decided_by_id",'decision',OLD."decision"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."reviewer_id" IS DISTINCT FROM NEW."reviewer_id" THEN
        v_fields := array_append(v_fields, 'reviewer_id');
        v_before := v_before || jsonb_build_object('reviewer_id', OLD."reviewer_id");
        v_after := v_after || jsonb_build_object('reviewer_id', NEW."reviewer_id");
    END IF;
    IF OLD."decided_by_id" IS DISTINCT FROM NEW."decided_by_id" THEN
        v_fields := array_append(v_fields, 'decided_by_id');
        v_before := v_before || jsonb_build_object('decided_by_id', OLD."decided_by_id");
        v_after := v_after || jsonb_build_object('decided_by_id', NEW."decided_by_id");
    END IF;
    IF OLD."decision" IS DISTINCT FROM NEW."decision" THEN
        v_fields := array_append(v_fields, 'decision');
        v_before := v_before || jsonb_build_object('decision', OLD."decision");
        v_after := v_after || jsonb_build_object('decision', NEW."decision");
    END IF;
    IF OLD."comment" IS DISTINCT FROM NEW."comment" THEN
        v_fields := array_append(v_fields, 'comment');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM approvals_approvalrequestreviewer rr JOIN approvals_approvalrequeststage s ON s.id=rOLD.stage_id JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE rOLD.id=OLD.reviewer_id;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM approvals_approvalrequestreviewer rr JOIN approvals_approvalrequeststage s ON s.id=rNEW.stage_id JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE rNEW.id=NEW.reviewer_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'approval_decision',OLD."id"::text,'moved_out',ARRAY['reviewer_id','decided_by_id','decision','comment']::text[],jsonb_build_object('reviewer_id',OLD."reviewer_id",'decided_by_id',OLD."decided_by_id",'decision',OLD."decision"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_decision',NEW."id"::text,'moved_in',ARRAY['reviewer_id','decided_by_id','decision','comment']::text[],'{}'::jsonb,jsonb_build_object('reviewer_id',NEW."reviewer_id",'decided_by_id',NEW."decided_by_id",'decision',NEW."decision"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'approval_decision',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "reviewer_id", "decided_by_id", "decision", "comment" OR DELETE ON approvals_approvaldecision FOR EACH ROW EXECUTE FUNCTION cf076_source_30();""",
    r"""CREATE FUNCTION cf076_source_31() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id,NEW.campaign_id,c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id AND c.workspace_id=NEW.workspace_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'comment_thread',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','target_type','content_item_id','content_revision','document_id','document_version_id','approval_request_id','visibility','anchor_type','status','resolved_by_id','resolved_at','revision','created_by_id','content_field','section_id','table_id','row_id','column_id','start_offset','end_offset','quoted_text']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'target_type',NEW."target_type",'content_item_id',NEW."content_item_id",'content_revision',NEW."content_revision",'document_id',NEW."document_id",'document_version_id',NEW."document_version_id",'approval_request_id',NEW."approval_request_id",'visibility',NEW."visibility",'anchor_type',NEW."anchor_type",'status',NEW."status",'resolved_by_id',NEW."resolved_by_id",'resolved_at',NEW."resolved_at",'revision',NEW."revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id,OLD.campaign_id,c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id AND c.workspace_id=OLD.workspace_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'comment_thread',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','target_type','content_item_id','content_revision','document_id','document_version_id','approval_request_id','visibility','anchor_type','status','resolved_by_id','resolved_at','revision','created_by_id','content_field','section_id','table_id','row_id','column_id','start_offset','end_offset','quoted_text']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'target_type',OLD."target_type",'content_item_id',OLD."content_item_id",'content_revision',OLD."content_revision",'document_id',OLD."document_id",'document_version_id',OLD."document_version_id",'approval_request_id',OLD."approval_request_id",'visibility',OLD."visibility",'anchor_type',OLD."anchor_type",'status',OLD."status",'resolved_by_id',OLD."resolved_by_id",'resolved_at',OLD."resolved_at",'revision',OLD."revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."target_type" IS DISTINCT FROM NEW."target_type" THEN
        v_fields := array_append(v_fields, 'target_type');
        v_before := v_before || jsonb_build_object('target_type', OLD."target_type");
        v_after := v_after || jsonb_build_object('target_type', NEW."target_type");
    END IF;
    IF OLD."content_item_id" IS DISTINCT FROM NEW."content_item_id" THEN
        v_fields := array_append(v_fields, 'content_item_id');
        v_before := v_before || jsonb_build_object('content_item_id', OLD."content_item_id");
        v_after := v_after || jsonb_build_object('content_item_id', NEW."content_item_id");
    END IF;
    IF OLD."content_revision" IS DISTINCT FROM NEW."content_revision" THEN
        v_fields := array_append(v_fields, 'content_revision');
        v_before := v_before || jsonb_build_object('content_revision', OLD."content_revision");
        v_after := v_after || jsonb_build_object('content_revision', NEW."content_revision");
    END IF;
    IF OLD."document_id" IS DISTINCT FROM NEW."document_id" THEN
        v_fields := array_append(v_fields, 'document_id');
        v_before := v_before || jsonb_build_object('document_id', OLD."document_id");
        v_after := v_after || jsonb_build_object('document_id', NEW."document_id");
    END IF;
    IF OLD."document_version_id" IS DISTINCT FROM NEW."document_version_id" THEN
        v_fields := array_append(v_fields, 'document_version_id');
        v_before := v_before || jsonb_build_object('document_version_id', OLD."document_version_id");
        v_after := v_after || jsonb_build_object('document_version_id', NEW."document_version_id");
    END IF;
    IF OLD."approval_request_id" IS DISTINCT FROM NEW."approval_request_id" THEN
        v_fields := array_append(v_fields, 'approval_request_id');
        v_before := v_before || jsonb_build_object('approval_request_id', OLD."approval_request_id");
        v_after := v_after || jsonb_build_object('approval_request_id', NEW."approval_request_id");
    END IF;
    IF OLD."visibility" IS DISTINCT FROM NEW."visibility" THEN
        v_fields := array_append(v_fields, 'visibility');
        v_before := v_before || jsonb_build_object('visibility', OLD."visibility");
        v_after := v_after || jsonb_build_object('visibility', NEW."visibility");
    END IF;
    IF OLD."anchor_type" IS DISTINCT FROM NEW."anchor_type" THEN
        v_fields := array_append(v_fields, 'anchor_type');
        v_before := v_before || jsonb_build_object('anchor_type', OLD."anchor_type");
        v_after := v_after || jsonb_build_object('anchor_type', NEW."anchor_type");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."resolved_by_id" IS DISTINCT FROM NEW."resolved_by_id" THEN
        v_fields := array_append(v_fields, 'resolved_by_id');
        v_before := v_before || jsonb_build_object('resolved_by_id', OLD."resolved_by_id");
        v_after := v_after || jsonb_build_object('resolved_by_id', NEW."resolved_by_id");
    END IF;
    IF OLD."resolved_at" IS DISTINCT FROM NEW."resolved_at" THEN
        v_fields := array_append(v_fields, 'resolved_at');
        v_before := v_before || jsonb_build_object('resolved_at', OLD."resolved_at");
        v_after := v_after || jsonb_build_object('resolved_at', NEW."resolved_at");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."content_field" IS DISTINCT FROM NEW."content_field" THEN
        v_fields := array_append(v_fields, 'content_field');
    END IF;
    IF OLD."section_id" IS DISTINCT FROM NEW."section_id" THEN
        v_fields := array_append(v_fields, 'section_id');
    END IF;
    IF OLD."table_id" IS DISTINCT FROM NEW."table_id" THEN
        v_fields := array_append(v_fields, 'table_id');
    END IF;
    IF OLD."row_id" IS DISTINCT FROM NEW."row_id" THEN
        v_fields := array_append(v_fields, 'row_id');
    END IF;
    IF OLD."column_id" IS DISTINCT FROM NEW."column_id" THEN
        v_fields := array_append(v_fields, 'column_id');
    END IF;
    IF OLD."start_offset" IS DISTINCT FROM NEW."start_offset" THEN
        v_fields := array_append(v_fields, 'start_offset');
    END IF;
    IF OLD."end_offset" IS DISTINCT FROM NEW."end_offset" THEN
        v_fields := array_append(v_fields, 'end_offset');
    END IF;
    IF OLD."quoted_text" IS DISTINCT FROM NEW."quoted_text" THEN
        v_fields := array_append(v_fields, 'quoted_text');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id,OLD.campaign_id,c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id AND c.workspace_id=OLD.workspace_id;
    SELECT NEW.workspace_id,NEW.campaign_id,c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id AND c.workspace_id=NEW.workspace_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'comment_thread',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','target_type','content_item_id','content_revision','document_id','document_version_id','approval_request_id','visibility','anchor_type','status','resolved_by_id','resolved_at','revision','created_by_id','content_field','section_id','table_id','row_id','column_id','start_offset','end_offset','quoted_text']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'target_type',OLD."target_type",'content_item_id',OLD."content_item_id",'content_revision',OLD."content_revision",'document_id',OLD."document_id",'document_version_id',OLD."document_version_id",'approval_request_id',OLD."approval_request_id",'visibility',OLD."visibility",'anchor_type',OLD."anchor_type",'status',OLD."status",'resolved_by_id',OLD."resolved_by_id",'resolved_at',OLD."resolved_at",'revision',OLD."revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'comment_thread',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','target_type','content_item_id','content_revision','document_id','document_version_id','approval_request_id','visibility','anchor_type','status','resolved_by_id','resolved_at','revision','created_by_id','content_field','section_id','table_id','row_id','column_id','start_offset','end_offset','quoted_text']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'target_type',NEW."target_type",'content_item_id',NEW."content_item_id",'content_revision',NEW."content_revision",'document_id',NEW."document_id",'document_version_id',NEW."document_version_id",'approval_request_id',NEW."approval_request_id",'visibility',NEW."visibility",'anchor_type',NEW."anchor_type",'status',NEW."status",'resolved_by_id',NEW."resolved_by_id",'resolved_at',NEW."resolved_at",'revision',NEW."revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'comment_thread',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "target_type", "content_item_id", "content_revision", "document_id", "document_version_id", "approval_request_id", "visibility", "anchor_type", "status", "resolved_by_id", "resolved_at", "revision", "created_by_id", "content_field", "section_id", "table_id", "row_id", "column_id", "start_offset", "end_offset", "quoted_text" OR DELETE ON comments_commentthread FOR EACH ROW EXECUTE FUNCTION cf076_source_31();""",
    r"""CREATE FUNCTION cf076_source_32() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT t.workspace_id, t.campaign_id, c.client_id INTO n_ws,n_campaign,n_client FROM comments_commentthread t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.thread_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'comment',NEW."id"::text,'created',ARRAY['thread_id','author_id','is_initial','edited_at','is_deleted','deleted_by_id','deleted_at','revision','body']::text[],'{}'::jsonb,jsonb_build_object('thread_id',NEW."thread_id",'author_id',NEW."author_id",'is_initial',NEW."is_initial",'edited_at',NEW."edited_at",'is_deleted',NEW."is_deleted",'deleted_by_id',NEW."deleted_by_id",'deleted_at',NEW."deleted_at",'revision',NEW."revision"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT t.workspace_id, t.campaign_id, c.client_id INTO o_ws,o_campaign,o_client FROM comments_commentthread t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.thread_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'comment',OLD."id"::text,'deleted',ARRAY['thread_id','author_id','is_initial','edited_at','is_deleted','deleted_by_id','deleted_at','revision','body']::text[],jsonb_build_object('thread_id',OLD."thread_id",'author_id',OLD."author_id",'is_initial',OLD."is_initial",'edited_at',OLD."edited_at",'is_deleted',OLD."is_deleted",'deleted_by_id',OLD."deleted_by_id",'deleted_at',OLD."deleted_at",'revision',OLD."revision"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."thread_id" IS DISTINCT FROM NEW."thread_id" THEN
        v_fields := array_append(v_fields, 'thread_id');
        v_before := v_before || jsonb_build_object('thread_id', OLD."thread_id");
        v_after := v_after || jsonb_build_object('thread_id', NEW."thread_id");
    END IF;
    IF OLD."author_id" IS DISTINCT FROM NEW."author_id" THEN
        v_fields := array_append(v_fields, 'author_id');
        v_before := v_before || jsonb_build_object('author_id', OLD."author_id");
        v_after := v_after || jsonb_build_object('author_id', NEW."author_id");
    END IF;
    IF OLD."is_initial" IS DISTINCT FROM NEW."is_initial" THEN
        v_fields := array_append(v_fields, 'is_initial');
        v_before := v_before || jsonb_build_object('is_initial', OLD."is_initial");
        v_after := v_after || jsonb_build_object('is_initial', NEW."is_initial");
    END IF;
    IF OLD."edited_at" IS DISTINCT FROM NEW."edited_at" THEN
        v_fields := array_append(v_fields, 'edited_at');
        v_before := v_before || jsonb_build_object('edited_at', OLD."edited_at");
        v_after := v_after || jsonb_build_object('edited_at', NEW."edited_at");
    END IF;
    IF OLD."is_deleted" IS DISTINCT FROM NEW."is_deleted" THEN
        v_fields := array_append(v_fields, 'is_deleted');
        v_before := v_before || jsonb_build_object('is_deleted', OLD."is_deleted");
        v_after := v_after || jsonb_build_object('is_deleted', NEW."is_deleted");
    END IF;
    IF OLD."deleted_by_id" IS DISTINCT FROM NEW."deleted_by_id" THEN
        v_fields := array_append(v_fields, 'deleted_by_id');
        v_before := v_before || jsonb_build_object('deleted_by_id', OLD."deleted_by_id");
        v_after := v_after || jsonb_build_object('deleted_by_id', NEW."deleted_by_id");
    END IF;
    IF OLD."deleted_at" IS DISTINCT FROM NEW."deleted_at" THEN
        v_fields := array_append(v_fields, 'deleted_at');
        v_before := v_before || jsonb_build_object('deleted_at', OLD."deleted_at");
        v_after := v_after || jsonb_build_object('deleted_at', NEW."deleted_at");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."body" IS DISTINCT FROM NEW."body" THEN
        v_fields := array_append(v_fields, 'body');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT t.workspace_id, t.campaign_id, c.client_id INTO o_ws,o_campaign,o_client FROM comments_commentthread t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.thread_id;
    SELECT t.workspace_id, t.campaign_id, c.client_id INTO n_ws,n_campaign,n_client FROM comments_commentthread t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.thread_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'comment',OLD."id"::text,'moved_out',ARRAY['thread_id','author_id','is_initial','edited_at','is_deleted','deleted_by_id','deleted_at','revision','body']::text[],jsonb_build_object('thread_id',OLD."thread_id",'author_id',OLD."author_id",'is_initial',OLD."is_initial",'edited_at',OLD."edited_at",'is_deleted',OLD."is_deleted",'deleted_by_id',OLD."deleted_by_id",'deleted_at',OLD."deleted_at",'revision',OLD."revision"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'comment',NEW."id"::text,'moved_in',ARRAY['thread_id','author_id','is_initial','edited_at','is_deleted','deleted_by_id','deleted_at','revision','body']::text[],'{}'::jsonb,jsonb_build_object('thread_id',NEW."thread_id",'author_id',NEW."author_id",'is_initial',NEW."is_initial",'edited_at',NEW."edited_at",'is_deleted',NEW."is_deleted",'deleted_by_id',NEW."deleted_by_id",'deleted_at',NEW."deleted_at",'revision',NEW."revision"));
        RETURN NEW;
    END IF;
    IF OLD."is_deleted" IS DISTINCT FROM NEW."is_deleted" THEN
        v_action := CASE WHEN NEW."is_deleted" THEN 'deleted' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'comment',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "thread_id", "author_id", "is_initial", "edited_at", "is_deleted", "deleted_by_id", "deleted_at", "revision", "body" OR DELETE ON comments_comment FOR EACH ROW EXECUTE FUNCTION cf076_source_32();""",
    r"""CREATE FUNCTION cf076_source_33() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_blob',NEW."id"::text,'created',ARRAY['workspace_id','kind','size','preview_status']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'kind',NEW."kind",'size',NEW."size",'preview_status',NEW."preview_status"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_blob',OLD."id"::text,'deleted',ARRAY['workspace_id','kind','size','preview_status']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'kind',OLD."kind",'size',OLD."size",'preview_status',OLD."preview_status"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."kind" IS DISTINCT FROM NEW."kind" THEN
        v_fields := array_append(v_fields, 'kind');
        v_before := v_before || jsonb_build_object('kind', OLD."kind");
        v_after := v_after || jsonb_build_object('kind', NEW."kind");
    END IF;
    IF OLD."size" IS DISTINCT FROM NEW."size" THEN
        v_fields := array_append(v_fields, 'size');
        v_before := v_before || jsonb_build_object('size', OLD."size");
        v_after := v_after || jsonb_build_object('size', NEW."size");
    END IF;
    IF OLD."preview_status" IS DISTINCT FROM NEW."preview_status" THEN
        v_fields := array_append(v_fields, 'preview_status');
        v_before := v_before || jsonb_build_object('preview_status', OLD."preview_status");
        v_after := v_after || jsonb_build_object('preview_status', NEW."preview_status");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_blob',OLD."id"::text,'moved_out',ARRAY['workspace_id','kind','size','preview_status']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'kind',OLD."kind",'size',OLD."size",'preview_status',OLD."preview_status"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_blob',NEW."id"::text,'moved_in',ARRAY['workspace_id','kind','size','preview_status']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'kind',NEW."kind",'size',NEW."size",'preview_status',NEW."preview_status"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_blob',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "kind", "size", "preview_status" OR DELETE ON media_mediablob FOR EACH ROW EXECUTE FUNCTION cf076_source_33();""",
    r"""CREATE FUNCTION cf076_source_34() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_asset',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','created_by_id','latest_revision','is_archived','archived_at','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'created_by_id',NEW."created_by_id",'latest_revision',NEW."latest_revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_asset',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','created_by_id','latest_revision','is_archived','archived_at','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'created_by_id',OLD."created_by_id",'latest_revision',OLD."latest_revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."latest_revision" IS DISTINCT FROM NEW."latest_revision" THEN
        v_fields := array_append(v_fields, 'latest_revision');
        v_before := v_before || jsonb_build_object('latest_revision', OLD."latest_revision");
        v_after := v_after || jsonb_build_object('latest_revision', NEW."latest_revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_asset',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','created_by_id','latest_revision','is_archived','archived_at','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'created_by_id',OLD."created_by_id",'latest_revision',OLD."latest_revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_asset',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','created_by_id','latest_revision','is_archived','archived_at','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'created_by_id',NEW."created_by_id",'latest_revision',NEW."latest_revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_asset',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "created_by_id", "latest_revision", "is_archived", "archived_at", "name" OR DELETE ON media_mediaasset FOR EACH ROW EXECUTE FUNCTION cf076_source_34();""",
    r"""CREATE FUNCTION cf076_source_35() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM media_mediaasset a WHERE a.id=NEW.asset_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_version',NEW."id"::text,'version_created',ARRAY['asset_id','blob_id','revision','uploaded_by_id','original_filename']::text[],'{}'::jsonb,jsonb_build_object('asset_id',NEW."asset_id",'blob_id',NEW."blob_id",'revision',NEW."revision",'uploaded_by_id',NEW."uploaded_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM media_mediaasset a WHERE a.id=OLD.asset_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_version',OLD."id"::text,'deleted',ARRAY['asset_id','blob_id','revision','uploaded_by_id','original_filename']::text[],jsonb_build_object('asset_id',OLD."asset_id",'blob_id',OLD."blob_id",'revision',OLD."revision",'uploaded_by_id',OLD."uploaded_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."asset_id" IS DISTINCT FROM NEW."asset_id" THEN
        v_fields := array_append(v_fields, 'asset_id');
        v_before := v_before || jsonb_build_object('asset_id', OLD."asset_id");
        v_after := v_after || jsonb_build_object('asset_id', NEW."asset_id");
    END IF;
    IF OLD."blob_id" IS DISTINCT FROM NEW."blob_id" THEN
        v_fields := array_append(v_fields, 'blob_id');
        v_before := v_before || jsonb_build_object('blob_id', OLD."blob_id");
        v_after := v_after || jsonb_build_object('blob_id', NEW."blob_id");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."uploaded_by_id" IS DISTINCT FROM NEW."uploaded_by_id" THEN
        v_fields := array_append(v_fields, 'uploaded_by_id');
        v_before := v_before || jsonb_build_object('uploaded_by_id', OLD."uploaded_by_id");
        v_after := v_after || jsonb_build_object('uploaded_by_id', NEW."uploaded_by_id");
    END IF;
    IF OLD."original_filename" IS DISTINCT FROM NEW."original_filename" THEN
        v_fields := array_append(v_fields, 'original_filename');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO o_ws,o_campaign,o_client FROM media_mediaasset a WHERE a.id=OLD.asset_id;
    SELECT a.workspace_id, a.campaign_id, a.client_id INTO n_ws,n_campaign,n_client FROM media_mediaasset a WHERE a.id=NEW.asset_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_version',OLD."id"::text,'moved_out',ARRAY['asset_id','blob_id','revision','uploaded_by_id','original_filename']::text[],jsonb_build_object('asset_id',OLD."asset_id",'blob_id',OLD."blob_id",'revision',OLD."revision",'uploaded_by_id',OLD."uploaded_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_version',NEW."id"::text,'moved_in',ARRAY['asset_id','blob_id','revision','uploaded_by_id','original_filename']::text[],'{}'::jsonb,jsonb_build_object('asset_id',NEW."asset_id",'blob_id',NEW."blob_id",'revision',NEW."revision",'uploaded_by_id',NEW."uploaded_by_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_version',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "asset_id", "blob_id", "revision", "uploaded_by_id", "original_filename" OR DELETE ON media_mediaassetversion FOR EACH ROW EXECUTE FUNCTION cf076_source_35();""",
    r"""CREATE FUNCTION cf076_source_36() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=NEW.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=NEW.document_id));
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_collection',NEW."id"::text,'version_created',ARRAY['content_item_id','document_id','document_version_id','target_revision','created_by_id']::text[],'{}'::jsonb,jsonb_build_object('content_item_id',NEW."content_item_id",'document_id',NEW."document_id",'document_version_id',NEW."document_version_id",'target_revision',NEW."target_revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=OLD.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=OLD.document_id));
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_collection',OLD."id"::text,'deleted',ARRAY['content_item_id','document_id','document_version_id','target_revision','created_by_id']::text[],jsonb_build_object('content_item_id',OLD."content_item_id",'document_id',OLD."document_id",'document_version_id',OLD."document_version_id",'target_revision',OLD."target_revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."content_item_id" IS DISTINCT FROM NEW."content_item_id" THEN
        v_fields := array_append(v_fields, 'content_item_id');
        v_before := v_before || jsonb_build_object('content_item_id', OLD."content_item_id");
        v_after := v_after || jsonb_build_object('content_item_id', NEW."content_item_id");
    END IF;
    IF OLD."document_id" IS DISTINCT FROM NEW."document_id" THEN
        v_fields := array_append(v_fields, 'document_id');
        v_before := v_before || jsonb_build_object('document_id', OLD."document_id");
        v_after := v_after || jsonb_build_object('document_id', NEW."document_id");
    END IF;
    IF OLD."document_version_id" IS DISTINCT FROM NEW."document_version_id" THEN
        v_fields := array_append(v_fields, 'document_version_id');
        v_before := v_before || jsonb_build_object('document_version_id', OLD."document_version_id");
        v_after := v_after || jsonb_build_object('document_version_id', NEW."document_version_id");
    END IF;
    IF OLD."target_revision" IS DISTINCT FROM NEW."target_revision" THEN
        v_fields := array_append(v_fields, 'target_revision');
        v_before := v_before || jsonb_build_object('target_revision', OLD."target_revision");
        v_after := v_after || jsonb_build_object('target_revision', NEW."target_revision");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=OLD.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=OLD.document_id));
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=NEW.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=NEW.document_id));
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_collection',OLD."id"::text,'moved_out',ARRAY['content_item_id','document_id','document_version_id','target_revision','created_by_id']::text[],jsonb_build_object('content_item_id',OLD."content_item_id",'document_id',OLD."document_id",'document_version_id',OLD."document_version_id",'target_revision',OLD."target_revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_collection',NEW."id"::text,'moved_in',ARRAY['content_item_id','document_id','document_version_id','target_revision','created_by_id']::text[],'{}'::jsonb,jsonb_build_object('content_item_id',NEW."content_item_id",'document_id',NEW."document_id",'document_version_id',NEW."document_version_id",'target_revision',NEW."target_revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_collection',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "content_item_id", "document_id", "document_version_id", "target_revision", "created_by_id" OR DELETE ON media_mediacollection FOR EACH ROW EXECUTE FUNCTION cf076_source_36();""",
    r"""CREATE FUNCTION cf076_source_37() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id,c.id,c.client_id INTO n_ws,n_campaign,n_client FROM media_mediacollection mc JOIN campaigns_campaign c ON c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=mc.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=mc.document_id)) WHERE mc.id=NEW.collection_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_collection_entry',NEW."id"::text,'created',ARRAY['collection_id','version_id','position']::text[],'{}'::jsonb,jsonb_build_object('collection_id',NEW."collection_id",'version_id',NEW."version_id",'position',NEW."position"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id,c.id,c.client_id INTO o_ws,o_campaign,o_client FROM media_mediacollection mc JOIN campaigns_campaign c ON c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=mc.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=mc.document_id)) WHERE mc.id=OLD.collection_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_collection_entry',OLD."id"::text,'deleted',ARRAY['collection_id','version_id','position']::text[],jsonb_build_object('collection_id',OLD."collection_id",'version_id',OLD."version_id",'position',OLD."position"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."collection_id" IS DISTINCT FROM NEW."collection_id" THEN
        v_fields := array_append(v_fields, 'collection_id');
        v_before := v_before || jsonb_build_object('collection_id', OLD."collection_id");
        v_after := v_after || jsonb_build_object('collection_id', NEW."collection_id");
    END IF;
    IF OLD."version_id" IS DISTINCT FROM NEW."version_id" THEN
        v_fields := array_append(v_fields, 'version_id');
        v_before := v_before || jsonb_build_object('version_id', OLD."version_id");
        v_after := v_after || jsonb_build_object('version_id', NEW."version_id");
    END IF;
    IF OLD."position" IS DISTINCT FROM NEW."position" THEN
        v_fields := array_append(v_fields, 'position');
        v_before := v_before || jsonb_build_object('position', OLD."position");
        v_after := v_after || jsonb_build_object('position', NEW."position");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id,c.id,c.client_id INTO o_ws,o_campaign,o_client FROM media_mediacollection mc JOIN campaigns_campaign c ON c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=mc.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=mc.document_id)) WHERE mc.id=OLD.collection_id;
    SELECT c.workspace_id,c.id,c.client_id INTO n_ws,n_campaign,n_client FROM media_mediacollection mc JOIN campaigns_campaign c ON c.id=COALESCE((SELECT campaign_id FROM content_contentitem WHERE id=mc.content_item_id),(SELECT campaign_id FROM documents_document WHERE id=mc.document_id)) WHERE mc.id=NEW.collection_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_collection_entry',OLD."id"::text,'moved_out',ARRAY['collection_id','version_id','position']::text[],jsonb_build_object('collection_id',OLD."collection_id",'version_id',OLD."version_id",'position',OLD."position"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_collection_entry',NEW."id"::text,'moved_in',ARRAY['collection_id','version_id','position']::text[],'{}'::jsonb,jsonb_build_object('collection_id',NEW."collection_id",'version_id',NEW."version_id",'position',NEW."position"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_collection_entry',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "collection_id", "version_id", "position" OR DELETE ON media_mediacollectionentry FOR EACH ROW EXECUTE FUNCTION cf076_source_37();""",
    r"""CREATE FUNCTION cf076_source_38() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_posting_plan',NEW."id"::text,'created',ARRAY['campaign_id','client_id','created_by_id','name']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_posting_plan',OLD."id"::text,'deleted',ARRAY['campaign_id','client_id','created_by_id','name']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_posting_plan',OLD."id"::text,'moved_out',ARRAY['campaign_id','client_id','created_by_id','name']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_posting_plan',NEW."id"::text,'moved_in',ARRAY['campaign_id','client_id','created_by_id','name']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_posting_plan',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "campaign_id", "client_id", "created_by_id", "name" OR DELETE ON media_mediapostingplan FOR EACH ROW EXECUTE FUNCTION cf076_source_38();""",
    r"""CREATE FUNCTION cf076_source_39() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM media_mediapostingplan p JOIN campaigns_campaign c ON c.id=p.campaign_id WHERE p.id=NEW.plan_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_posting_plan_slot',NEW."id"::text,'created',ARRAY['plan_id','content_item_id','number']::text[],'{}'::jsonb,jsonb_build_object('plan_id',NEW."plan_id",'content_item_id',NEW."content_item_id",'number',NEW."number"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM media_mediapostingplan p JOIN campaigns_campaign c ON c.id=p.campaign_id WHERE p.id=OLD.plan_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_posting_plan_slot',OLD."id"::text,'deleted',ARRAY['plan_id','content_item_id','number']::text[],jsonb_build_object('plan_id',OLD."plan_id",'content_item_id',OLD."content_item_id",'number',OLD."number"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."plan_id" IS DISTINCT FROM NEW."plan_id" THEN
        v_fields := array_append(v_fields, 'plan_id');
        v_before := v_before || jsonb_build_object('plan_id', OLD."plan_id");
        v_after := v_after || jsonb_build_object('plan_id', NEW."plan_id");
    END IF;
    IF OLD."content_item_id" IS DISTINCT FROM NEW."content_item_id" THEN
        v_fields := array_append(v_fields, 'content_item_id');
        v_before := v_before || jsonb_build_object('content_item_id', OLD."content_item_id");
        v_after := v_after || jsonb_build_object('content_item_id', NEW."content_item_id");
    END IF;
    IF OLD."number" IS DISTINCT FROM NEW."number" THEN
        v_fields := array_append(v_fields, 'number');
        v_before := v_before || jsonb_build_object('number', OLD."number");
        v_after := v_after || jsonb_build_object('number', NEW."number");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM media_mediapostingplan p JOIN campaigns_campaign c ON c.id=p.campaign_id WHERE p.id=OLD.plan_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM media_mediapostingplan p JOIN campaigns_campaign c ON c.id=p.campaign_id WHERE p.id=NEW.plan_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'media_posting_plan_slot',OLD."id"::text,'moved_out',ARRAY['plan_id','content_item_id','number']::text[],jsonb_build_object('plan_id',OLD."plan_id",'content_item_id',OLD."content_item_id",'number',OLD."number"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_posting_plan_slot',NEW."id"::text,'moved_in',ARRAY['plan_id','content_item_id','number']::text[],'{}'::jsonb,jsonb_build_object('plan_id',NEW."plan_id",'content_item_id',NEW."content_item_id",'number',NEW."number"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'media_posting_plan_slot',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "plan_id", "content_item_id", "number" OR DELETE ON media_mediapostingplanslot FOR EACH ROW EXECUTE FUNCTION cf076_source_39();""",
    r"""CREATE FUNCTION cf076_source_40() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'creative_task_mapping',NEW."id"::text,'created',ARRAY['task_id','plan_id','created_by_id']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'plan_id',NEW."plan_id",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'creative_task_mapping',OLD."id"::text,'deleted',ARRAY['task_id','plan_id','created_by_id']::text[],jsonb_build_object('task_id',OLD."task_id",'plan_id',OLD."plan_id",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."plan_id" IS DISTINCT FROM NEW."plan_id" THEN
        v_fields := array_append(v_fields, 'plan_id');
        v_before := v_before || jsonb_build_object('plan_id', OLD."plan_id");
        v_after := v_after || jsonb_build_object('plan_id', NEW."plan_id");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'creative_task_mapping',OLD."id"::text,'moved_out',ARRAY['task_id','plan_id','created_by_id']::text[],jsonb_build_object('task_id',OLD."task_id",'plan_id',OLD."plan_id",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'creative_task_mapping',NEW."id"::text,'moved_in',ARRAY['task_id','plan_id','created_by_id']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'plan_id',NEW."plan_id",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'creative_task_mapping',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "task_id", "plan_id", "created_by_id" OR DELETE ON media_creativetaskmapping FOR EACH ROW EXECUTE FUNCTION cf076_source_40();""",
    r"""CREATE FUNCTION cf076_source_41() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_media_attachment',NEW."id"::text,'created',ARRAY['task_id','version_id','uploaded_by_id','is_archived','archived_at','mapping_status','mapped_content_id','mapped_position','mapping_reason']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'version_id',NEW."version_id",'uploaded_by_id',NEW."uploaded_by_id",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'mapping_status',NEW."mapping_status",'mapped_content_id',NEW."mapped_content_id",'mapped_position',NEW."mapped_position"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_media_attachment',OLD."id"::text,'deleted',ARRAY['task_id','version_id','uploaded_by_id','is_archived','archived_at','mapping_status','mapped_content_id','mapped_position','mapping_reason']::text[],jsonb_build_object('task_id',OLD."task_id",'version_id',OLD."version_id",'uploaded_by_id',OLD."uploaded_by_id",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'mapping_status',OLD."mapping_status",'mapped_content_id',OLD."mapped_content_id",'mapped_position',OLD."mapped_position"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."version_id" IS DISTINCT FROM NEW."version_id" THEN
        v_fields := array_append(v_fields, 'version_id');
        v_before := v_before || jsonb_build_object('version_id', OLD."version_id");
        v_after := v_after || jsonb_build_object('version_id', NEW."version_id");
    END IF;
    IF OLD."uploaded_by_id" IS DISTINCT FROM NEW."uploaded_by_id" THEN
        v_fields := array_append(v_fields, 'uploaded_by_id');
        v_before := v_before || jsonb_build_object('uploaded_by_id', OLD."uploaded_by_id");
        v_after := v_after || jsonb_build_object('uploaded_by_id', NEW."uploaded_by_id");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."mapping_status" IS DISTINCT FROM NEW."mapping_status" THEN
        v_fields := array_append(v_fields, 'mapping_status');
        v_before := v_before || jsonb_build_object('mapping_status', OLD."mapping_status");
        v_after := v_after || jsonb_build_object('mapping_status', NEW."mapping_status");
    END IF;
    IF OLD."mapped_content_id" IS DISTINCT FROM NEW."mapped_content_id" THEN
        v_fields := array_append(v_fields, 'mapped_content_id');
        v_before := v_before || jsonb_build_object('mapped_content_id', OLD."mapped_content_id");
        v_after := v_after || jsonb_build_object('mapped_content_id', NEW."mapped_content_id");
    END IF;
    IF OLD."mapped_position" IS DISTINCT FROM NEW."mapped_position" THEN
        v_fields := array_append(v_fields, 'mapped_position');
        v_before := v_before || jsonb_build_object('mapped_position', OLD."mapped_position");
        v_after := v_after || jsonb_build_object('mapped_position', NEW."mapped_position");
    END IF;
    IF OLD."mapping_reason" IS DISTINCT FROM NEW."mapping_reason" THEN
        v_fields := array_append(v_fields, 'mapping_reason');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=OLD.task_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_media_attachment',OLD."id"::text,'moved_out',ARRAY['task_id','version_id','uploaded_by_id','is_archived','archived_at','mapping_status','mapped_content_id','mapped_position','mapping_reason']::text[],jsonb_build_object('task_id',OLD."task_id",'version_id',OLD."version_id",'uploaded_by_id',OLD."uploaded_by_id",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'mapping_status',OLD."mapping_status",'mapped_content_id',OLD."mapped_content_id",'mapped_position',OLD."mapped_position"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_media_attachment',NEW."id"::text,'moved_in',ARRAY['task_id','version_id','uploaded_by_id','is_archived','archived_at','mapping_status','mapped_content_id','mapped_position','mapping_reason']::text[],'{}'::jsonb,jsonb_build_object('task_id',NEW."task_id",'version_id',NEW."version_id",'uploaded_by_id',NEW."uploaded_by_id",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'mapping_status',NEW."mapping_status",'mapped_content_id',NEW."mapped_content_id",'mapped_position',NEW."mapped_position"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_media_attachment',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "task_id", "version_id", "uploaded_by_id", "is_archived", "archived_at", "mapping_status", "mapped_content_id", "mapped_position", "mapping_reason" OR DELETE ON media_taskmediaattachment FOR EACH ROW EXECUTE FUNCTION cf076_source_41();""",
    r"""CREATE FUNCTION cf076_source_42() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'import_job',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','document_id','table_id','target','status','source_size','file_type','preview_revision','target_schema_revision','created_by_id','executed_by_id','cancelled_by_id','queued_at','finished_at','source_filename','config','sheets']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'document_id',NEW."document_id",'table_id',NEW."table_id",'target',NEW."target",'status',NEW."status",'source_size',NEW."source_size",'file_type',NEW."file_type",'preview_revision',NEW."preview_revision",'target_schema_revision',NEW."target_schema_revision",'created_by_id',NEW."created_by_id",'executed_by_id',NEW."executed_by_id",'cancelled_by_id',NEW."cancelled_by_id",'queued_at',NEW."queued_at",'finished_at',NEW."finished_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'import_job',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','document_id','table_id','target','status','source_size','file_type','preview_revision','target_schema_revision','created_by_id','executed_by_id','cancelled_by_id','queued_at','finished_at','source_filename','config','sheets']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'document_id',OLD."document_id",'table_id',OLD."table_id",'target',OLD."target",'status',OLD."status",'source_size',OLD."source_size",'file_type',OLD."file_type",'preview_revision',OLD."preview_revision",'target_schema_revision',OLD."target_schema_revision",'created_by_id',OLD."created_by_id",'executed_by_id',OLD."executed_by_id",'cancelled_by_id',OLD."cancelled_by_id",'queued_at',OLD."queued_at",'finished_at',OLD."finished_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."document_id" IS DISTINCT FROM NEW."document_id" THEN
        v_fields := array_append(v_fields, 'document_id');
        v_before := v_before || jsonb_build_object('document_id', OLD."document_id");
        v_after := v_after || jsonb_build_object('document_id', NEW."document_id");
    END IF;
    IF OLD."table_id" IS DISTINCT FROM NEW."table_id" THEN
        v_fields := array_append(v_fields, 'table_id');
        v_before := v_before || jsonb_build_object('table_id', OLD."table_id");
        v_after := v_after || jsonb_build_object('table_id', NEW."table_id");
    END IF;
    IF OLD."target" IS DISTINCT FROM NEW."target" THEN
        v_fields := array_append(v_fields, 'target');
        v_before := v_before || jsonb_build_object('target', OLD."target");
        v_after := v_after || jsonb_build_object('target', NEW."target");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."source_size" IS DISTINCT FROM NEW."source_size" THEN
        v_fields := array_append(v_fields, 'source_size');
        v_before := v_before || jsonb_build_object('source_size', OLD."source_size");
        v_after := v_after || jsonb_build_object('source_size', NEW."source_size");
    END IF;
    IF OLD."file_type" IS DISTINCT FROM NEW."file_type" THEN
        v_fields := array_append(v_fields, 'file_type');
        v_before := v_before || jsonb_build_object('file_type', OLD."file_type");
        v_after := v_after || jsonb_build_object('file_type', NEW."file_type");
    END IF;
    IF OLD."preview_revision" IS DISTINCT FROM NEW."preview_revision" THEN
        v_fields := array_append(v_fields, 'preview_revision');
        v_before := v_before || jsonb_build_object('preview_revision', OLD."preview_revision");
        v_after := v_after || jsonb_build_object('preview_revision', NEW."preview_revision");
    END IF;
    IF OLD."target_schema_revision" IS DISTINCT FROM NEW."target_schema_revision" THEN
        v_fields := array_append(v_fields, 'target_schema_revision');
        v_before := v_before || jsonb_build_object('target_schema_revision', OLD."target_schema_revision");
        v_after := v_after || jsonb_build_object('target_schema_revision', NEW."target_schema_revision");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."executed_by_id" IS DISTINCT FROM NEW."executed_by_id" THEN
        v_fields := array_append(v_fields, 'executed_by_id');
        v_before := v_before || jsonb_build_object('executed_by_id', OLD."executed_by_id");
        v_after := v_after || jsonb_build_object('executed_by_id', NEW."executed_by_id");
    END IF;
    IF OLD."cancelled_by_id" IS DISTINCT FROM NEW."cancelled_by_id" THEN
        v_fields := array_append(v_fields, 'cancelled_by_id');
        v_before := v_before || jsonb_build_object('cancelled_by_id', OLD."cancelled_by_id");
        v_after := v_after || jsonb_build_object('cancelled_by_id', NEW."cancelled_by_id");
    END IF;
    IF OLD."queued_at" IS DISTINCT FROM NEW."queued_at" THEN
        v_fields := array_append(v_fields, 'queued_at');
        v_before := v_before || jsonb_build_object('queued_at', OLD."queued_at");
        v_after := v_after || jsonb_build_object('queued_at', NEW."queued_at");
    END IF;
    IF OLD."finished_at" IS DISTINCT FROM NEW."finished_at" THEN
        v_fields := array_append(v_fields, 'finished_at');
        v_before := v_before || jsonb_build_object('finished_at', OLD."finished_at");
        v_after := v_after || jsonb_build_object('finished_at', NEW."finished_at");
    END IF;
    IF OLD."source_filename" IS DISTINCT FROM NEW."source_filename" THEN
        v_fields := array_append(v_fields, 'source_filename');
    END IF;
    IF OLD."config" IS DISTINCT FROM NEW."config" THEN
        v_fields := array_append(v_fields, 'config');
    END IF;
    IF OLD."sheets" IS DISTINCT FROM NEW."sheets" THEN
        v_fields := array_append(v_fields, 'sheets');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'import_job',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','document_id','table_id','target','status','source_size','file_type','preview_revision','target_schema_revision','created_by_id','executed_by_id','cancelled_by_id','queued_at','finished_at','source_filename','config','sheets']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'document_id',OLD."document_id",'table_id',OLD."table_id",'target',OLD."target",'status',OLD."status",'source_size',OLD."source_size",'file_type',OLD."file_type",'preview_revision',OLD."preview_revision",'target_schema_revision',OLD."target_schema_revision",'created_by_id',OLD."created_by_id",'executed_by_id',OLD."executed_by_id",'cancelled_by_id',OLD."cancelled_by_id",'queued_at',OLD."queued_at",'finished_at',OLD."finished_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'import_job',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','document_id','table_id','target','status','source_size','file_type','preview_revision','target_schema_revision','created_by_id','executed_by_id','cancelled_by_id','queued_at','finished_at','source_filename','config','sheets']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'document_id',NEW."document_id",'table_id',NEW."table_id",'target',NEW."target",'status',NEW."status",'source_size',NEW."source_size",'file_type',NEW."file_type",'preview_revision',NEW."preview_revision",'target_schema_revision',NEW."target_schema_revision",'created_by_id',NEW."created_by_id",'executed_by_id',NEW."executed_by_id",'cancelled_by_id',NEW."cancelled_by_id",'queued_at',NEW."queued_at",'finished_at',NEW."finished_at"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'import_job',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "document_id", "table_id", "target", "status", "source_size", "file_type", "preview_revision", "target_schema_revision", "created_by_id", "executed_by_id", "cancelled_by_id", "queued_at", "finished_at", "source_filename", "config", "sheets" OR DELETE ON imports_importjob FOR EACH ROW EXECUTE FUNCTION cf076_source_42();""",
    r"""CREATE FUNCTION cf076_source_43() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'export_job',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','requested_by_id','format','status','expiry_hours','started_at','finished_at','expires_at','file_size','config']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'requested_by_id',NEW."requested_by_id",'format',NEW."format",'status',NEW."status",'expiry_hours',NEW."expiry_hours",'started_at',NEW."started_at",'finished_at',NEW."finished_at",'expires_at',NEW."expires_at",'file_size',NEW."file_size"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'export_job',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','requested_by_id','format','status','expiry_hours','started_at','finished_at','expires_at','file_size','config']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'requested_by_id',OLD."requested_by_id",'format',OLD."format",'status',OLD."status",'expiry_hours',OLD."expiry_hours",'started_at',OLD."started_at",'finished_at',OLD."finished_at",'expires_at',OLD."expires_at",'file_size',OLD."file_size"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."requested_by_id" IS DISTINCT FROM NEW."requested_by_id" THEN
        v_fields := array_append(v_fields, 'requested_by_id');
        v_before := v_before || jsonb_build_object('requested_by_id', OLD."requested_by_id");
        v_after := v_after || jsonb_build_object('requested_by_id', NEW."requested_by_id");
    END IF;
    IF OLD."format" IS DISTINCT FROM NEW."format" THEN
        v_fields := array_append(v_fields, 'format');
        v_before := v_before || jsonb_build_object('format', OLD."format");
        v_after := v_after || jsonb_build_object('format', NEW."format");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."expiry_hours" IS DISTINCT FROM NEW."expiry_hours" THEN
        v_fields := array_append(v_fields, 'expiry_hours');
        v_before := v_before || jsonb_build_object('expiry_hours', OLD."expiry_hours");
        v_after := v_after || jsonb_build_object('expiry_hours', NEW."expiry_hours");
    END IF;
    IF OLD."started_at" IS DISTINCT FROM NEW."started_at" THEN
        v_fields := array_append(v_fields, 'started_at');
        v_before := v_before || jsonb_build_object('started_at', OLD."started_at");
        v_after := v_after || jsonb_build_object('started_at', NEW."started_at");
    END IF;
    IF OLD."finished_at" IS DISTINCT FROM NEW."finished_at" THEN
        v_fields := array_append(v_fields, 'finished_at');
        v_before := v_before || jsonb_build_object('finished_at', OLD."finished_at");
        v_after := v_after || jsonb_build_object('finished_at', NEW."finished_at");
    END IF;
    IF OLD."expires_at" IS DISTINCT FROM NEW."expires_at" THEN
        v_fields := array_append(v_fields, 'expires_at');
        v_before := v_before || jsonb_build_object('expires_at', OLD."expires_at");
        v_after := v_after || jsonb_build_object('expires_at', NEW."expires_at");
    END IF;
    IF OLD."file_size" IS DISTINCT FROM NEW."file_size" THEN
        v_fields := array_append(v_fields, 'file_size');
        v_before := v_before || jsonb_build_object('file_size', OLD."file_size");
        v_after := v_after || jsonb_build_object('file_size', NEW."file_size");
    END IF;
    IF OLD."config" IS DISTINCT FROM NEW."config" THEN
        v_fields := array_append(v_fields, 'config');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'export_job',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','requested_by_id','format','status','expiry_hours','started_at','finished_at','expires_at','file_size','config']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'requested_by_id',OLD."requested_by_id",'format',OLD."format",'status',OLD."status",'expiry_hours',OLD."expiry_hours",'started_at',OLD."started_at",'finished_at',OLD."finished_at",'expires_at',OLD."expires_at",'file_size',OLD."file_size"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'export_job',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','requested_by_id','format','status','expiry_hours','started_at','finished_at','expires_at','file_size','config']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'requested_by_id',NEW."requested_by_id",'format',NEW."format",'status',NEW."status",'expiry_hours',NEW."expiry_hours",'started_at',NEW."started_at",'finished_at',NEW."finished_at",'expires_at',NEW."expires_at",'file_size',NEW."file_size"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'export_job',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "requested_by_id", "format", "status", "expiry_hours", "started_at", "finished_at", "expires_at", "file_size", "config" OR DELETE ON exports_exportjob FOR EACH ROW EXECUTE FUNCTION cf076_source_43();""",
    r"""CREATE FUNCTION cf076_source_44() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'optimization_run',NEW."id"::text,'created',ARRAY['campaign_id','requested_by_id','feasible','makespan_hours','risk','duration_ms','campaign_revision','applied_campaign_revision','applied_at','engine_version']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'requested_by_id',NEW."requested_by_id",'feasible',NEW."feasible",'makespan_hours',NEW."makespan_hours",'risk',NEW."risk",'duration_ms',NEW."duration_ms",'campaign_revision',NEW."campaign_revision",'applied_campaign_revision',NEW."applied_campaign_revision",'applied_at',NEW."applied_at"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'optimization_run',OLD."id"::text,'deleted',ARRAY['campaign_id','requested_by_id','feasible','makespan_hours','risk','duration_ms','campaign_revision','applied_campaign_revision','applied_at','engine_version']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'requested_by_id',OLD."requested_by_id",'feasible',OLD."feasible",'makespan_hours',OLD."makespan_hours",'risk',OLD."risk",'duration_ms',OLD."duration_ms",'campaign_revision',OLD."campaign_revision",'applied_campaign_revision',OLD."applied_campaign_revision",'applied_at',OLD."applied_at"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."requested_by_id" IS DISTINCT FROM NEW."requested_by_id" THEN
        v_fields := array_append(v_fields, 'requested_by_id');
        v_before := v_before || jsonb_build_object('requested_by_id', OLD."requested_by_id");
        v_after := v_after || jsonb_build_object('requested_by_id', NEW."requested_by_id");
    END IF;
    IF OLD."feasible" IS DISTINCT FROM NEW."feasible" THEN
        v_fields := array_append(v_fields, 'feasible');
        v_before := v_before || jsonb_build_object('feasible', OLD."feasible");
        v_after := v_after || jsonb_build_object('feasible', NEW."feasible");
    END IF;
    IF OLD."makespan_hours" IS DISTINCT FROM NEW."makespan_hours" THEN
        v_fields := array_append(v_fields, 'makespan_hours');
        v_before := v_before || jsonb_build_object('makespan_hours', OLD."makespan_hours");
        v_after := v_after || jsonb_build_object('makespan_hours', NEW."makespan_hours");
    END IF;
    IF OLD."risk" IS DISTINCT FROM NEW."risk" THEN
        v_fields := array_append(v_fields, 'risk');
        v_before := v_before || jsonb_build_object('risk', OLD."risk");
        v_after := v_after || jsonb_build_object('risk', NEW."risk");
    END IF;
    IF OLD."duration_ms" IS DISTINCT FROM NEW."duration_ms" THEN
        v_fields := array_append(v_fields, 'duration_ms');
        v_before := v_before || jsonb_build_object('duration_ms', OLD."duration_ms");
        v_after := v_after || jsonb_build_object('duration_ms', NEW."duration_ms");
    END IF;
    IF OLD."campaign_revision" IS DISTINCT FROM NEW."campaign_revision" THEN
        v_fields := array_append(v_fields, 'campaign_revision');
        v_before := v_before || jsonb_build_object('campaign_revision', OLD."campaign_revision");
        v_after := v_after || jsonb_build_object('campaign_revision', NEW."campaign_revision");
    END IF;
    IF OLD."applied_campaign_revision" IS DISTINCT FROM NEW."applied_campaign_revision" THEN
        v_fields := array_append(v_fields, 'applied_campaign_revision');
        v_before := v_before || jsonb_build_object('applied_campaign_revision', OLD."applied_campaign_revision");
        v_after := v_after || jsonb_build_object('applied_campaign_revision', NEW."applied_campaign_revision");
    END IF;
    IF OLD."applied_at" IS DISTINCT FROM NEW."applied_at" THEN
        v_fields := array_append(v_fields, 'applied_at');
        v_before := v_before || jsonb_build_object('applied_at', OLD."applied_at");
        v_after := v_after || jsonb_build_object('applied_at', NEW."applied_at");
    END IF;
    IF OLD."engine_version" IS DISTINCT FROM NEW."engine_version" THEN
        v_fields := array_append(v_fields, 'engine_version');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT c.workspace_id, c.id, c.client_id INTO o_ws,o_campaign,o_client FROM campaigns_campaign c WHERE c.id=OLD.campaign_id;
    SELECT c.workspace_id, c.id, c.client_id INTO n_ws,n_campaign,n_client FROM campaigns_campaign c WHERE c.id=NEW.campaign_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'optimization_run',OLD."id"::text,'moved_out',ARRAY['campaign_id','requested_by_id','feasible','makespan_hours','risk','duration_ms','campaign_revision','applied_campaign_revision','applied_at','engine_version']::text[],jsonb_build_object('campaign_id',OLD."campaign_id",'requested_by_id',OLD."requested_by_id",'feasible',OLD."feasible",'makespan_hours',OLD."makespan_hours",'risk',OLD."risk",'duration_ms',OLD."duration_ms",'campaign_revision',OLD."campaign_revision",'applied_campaign_revision',OLD."applied_campaign_revision",'applied_at',OLD."applied_at"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'optimization_run',NEW."id"::text,'moved_in',ARRAY['campaign_id','requested_by_id','feasible','makespan_hours','risk','duration_ms','campaign_revision','applied_campaign_revision','applied_at','engine_version']::text[],'{}'::jsonb,jsonb_build_object('campaign_id',NEW."campaign_id",'requested_by_id',NEW."requested_by_id",'feasible',NEW."feasible",'makespan_hours',NEW."makespan_hours",'risk',NEW."risk",'duration_ms',NEW."duration_ms",'campaign_revision',NEW."campaign_revision",'applied_campaign_revision',NEW."applied_campaign_revision",'applied_at',NEW."applied_at"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'optimization_run',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "campaign_id", "requested_by_id", "feasible", "makespan_hours", "risk", "duration_ms", "campaign_revision", "applied_campaign_revision", "applied_at", "engine_version" OR DELETE ON optimizer_optimizationrun FOR EACH ROW EXECUTE FUNCTION cf076_source_44();""",
    r"""CREATE FUNCTION cf076_source_45() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_template',NEW."id"::text,'created',ARRAY['workspace_id','revision','is_archived','archived_at','created_by_id','updated_by_id','name','description','parameters','naming_convention']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'utm_template',OLD."id"::text,'deleted',ARRAY['workspace_id','revision','is_archived','archived_at','created_by_id','updated_by_id','name','description','parameters','naming_convention']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF OLD."parameters" IS DISTINCT FROM NEW."parameters" THEN
        v_fields := array_append(v_fields, 'parameters');
    END IF;
    IF OLD."naming_convention" IS DISTINCT FROM NEW."naming_convention" THEN
        v_fields := array_append(v_fields, 'naming_convention');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'utm_template',OLD."id"::text,'moved_out',ARRAY['workspace_id','revision','is_archived','archived_at','created_by_id','updated_by_id','name','description','parameters','naming_convention']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_template',NEW."id"::text,'moved_in',ARRAY['workspace_id','revision','is_archived','archived_at','created_by_id','updated_by_id','name','description','parameters','naming_convention']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_template',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "revision", "is_archived", "archived_at", "created_by_id", "updated_by_id", "name", "description", "parameters", "naming_convention" OR DELETE ON utm_utmtemplate FOR EACH ROW EXECUTE FUNCTION cf076_source_45();""",
    r"""CREATE FUNCTION cf076_source_46() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_link',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','content_item_id','template_id','template_revision','revision','is_archived','archived_at','created_by_id','updated_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'content_item_id',NEW."content_item_id",'template_id',NEW."template_id",'template_revision',NEW."template_revision",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'utm_link',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','content_item_id','template_id','template_revision','revision','is_archived','archived_at','created_by_id','updated_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'content_item_id',OLD."content_item_id",'template_id',OLD."template_id",'template_revision',OLD."template_revision",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."content_item_id" IS DISTINCT FROM NEW."content_item_id" THEN
        v_fields := array_append(v_fields, 'content_item_id');
        v_before := v_before || jsonb_build_object('content_item_id', OLD."content_item_id");
        v_after := v_after || jsonb_build_object('content_item_id', NEW."content_item_id");
    END IF;
    IF OLD."template_id" IS DISTINCT FROM NEW."template_id" THEN
        v_fields := array_append(v_fields, 'template_id');
        v_before := v_before || jsonb_build_object('template_id', OLD."template_id");
        v_after := v_after || jsonb_build_object('template_id', NEW."template_id");
    END IF;
    IF OLD."template_revision" IS DISTINCT FROM NEW."template_revision" THEN
        v_fields := array_append(v_fields, 'template_revision');
        v_before := v_before || jsonb_build_object('template_revision', OLD."template_revision");
        v_after := v_after || jsonb_build_object('template_revision', NEW."template_revision");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."destination_url" IS DISTINCT FROM NEW."destination_url" THEN
        v_fields := array_append(v_fields, 'destination_url');
    END IF;
    IF OLD."tracking_url" IS DISTINCT FROM NEW."tracking_url" THEN
        v_fields := array_append(v_fields, 'tracking_url');
    END IF;
    IF OLD."parameters" IS DISTINCT FROM NEW."parameters" THEN
        v_fields := array_append(v_fields, 'parameters');
    END IF;
    IF OLD."naming_convention" IS DISTINCT FROM NEW."naming_convention" THEN
        v_fields := array_append(v_fields, 'naming_convention');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'utm_link',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','content_item_id','template_id','template_revision','revision','is_archived','archived_at','created_by_id','updated_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'content_item_id',OLD."content_item_id",'template_id',OLD."template_id",'template_revision',OLD."template_revision",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_link',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','content_item_id','template_id','template_revision','revision','is_archived','archived_at','created_by_id','updated_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'content_item_id',NEW."content_item_id",'template_id',NEW."template_id",'template_revision',NEW."template_revision",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_link',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "content_item_id", "template_id", "template_revision", "revision", "is_archived", "archived_at", "created_by_id", "updated_by_id", "name", "destination_url", "tracking_url", "parameters", "naming_convention" OR DELETE ON utm_utmlink FOR EACH ROW EXECUTE FUNCTION cf076_source_46();""",
    r"""CREATE FUNCTION cf076_source_47() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT l.workspace_id,l.campaign_id,l.client_id INTO n_ws,n_campaign,n_client FROM utm_utmlink l WHERE l.id=NEW.link_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_version',NEW."id"::text,'version_created',ARRAY['link_id','revision','action','template_id_snapshot','template_revision','is_archived','applied_content_revision','created_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],'{}'::jsonb,jsonb_build_object('link_id',NEW."link_id",'revision',NEW."revision",'action',NEW."action",'template_id_snapshot',NEW."template_id_snapshot",'template_revision',NEW."template_revision",'is_archived',NEW."is_archived",'applied_content_revision',NEW."applied_content_revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT l.workspace_id,l.campaign_id,l.client_id INTO o_ws,o_campaign,o_client FROM utm_utmlink l WHERE l.id=OLD.link_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'utm_version',OLD."id"::text,'deleted',ARRAY['link_id','revision','action','template_id_snapshot','template_revision','is_archived','applied_content_revision','created_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],jsonb_build_object('link_id',OLD."link_id",'revision',OLD."revision",'action',OLD."action",'template_id_snapshot',OLD."template_id_snapshot",'template_revision',OLD."template_revision",'is_archived',OLD."is_archived",'applied_content_revision',OLD."applied_content_revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."link_id" IS DISTINCT FROM NEW."link_id" THEN
        v_fields := array_append(v_fields, 'link_id');
        v_before := v_before || jsonb_build_object('link_id', OLD."link_id");
        v_after := v_after || jsonb_build_object('link_id', NEW."link_id");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."action" IS DISTINCT FROM NEW."action" THEN
        v_fields := array_append(v_fields, 'action');
        v_before := v_before || jsonb_build_object('action', OLD."action");
        v_after := v_after || jsonb_build_object('action', NEW."action");
    END IF;
    IF OLD."template_id_snapshot" IS DISTINCT FROM NEW."template_id_snapshot" THEN
        v_fields := array_append(v_fields, 'template_id_snapshot');
        v_before := v_before || jsonb_build_object('template_id_snapshot', OLD."template_id_snapshot");
        v_after := v_after || jsonb_build_object('template_id_snapshot', NEW."template_id_snapshot");
    END IF;
    IF OLD."template_revision" IS DISTINCT FROM NEW."template_revision" THEN
        v_fields := array_append(v_fields, 'template_revision');
        v_before := v_before || jsonb_build_object('template_revision', OLD."template_revision");
        v_after := v_after || jsonb_build_object('template_revision', NEW."template_revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."applied_content_revision" IS DISTINCT FROM NEW."applied_content_revision" THEN
        v_fields := array_append(v_fields, 'applied_content_revision');
        v_before := v_before || jsonb_build_object('applied_content_revision', OLD."applied_content_revision");
        v_after := v_after || jsonb_build_object('applied_content_revision', NEW."applied_content_revision");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."destination_url" IS DISTINCT FROM NEW."destination_url" THEN
        v_fields := array_append(v_fields, 'destination_url');
    END IF;
    IF OLD."tracking_url" IS DISTINCT FROM NEW."tracking_url" THEN
        v_fields := array_append(v_fields, 'tracking_url');
    END IF;
    IF OLD."parameters" IS DISTINCT FROM NEW."parameters" THEN
        v_fields := array_append(v_fields, 'parameters');
    END IF;
    IF OLD."naming_convention" IS DISTINCT FROM NEW."naming_convention" THEN
        v_fields := array_append(v_fields, 'naming_convention');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT l.workspace_id,l.campaign_id,l.client_id INTO o_ws,o_campaign,o_client FROM utm_utmlink l WHERE l.id=OLD.link_id;
    SELECT l.workspace_id,l.campaign_id,l.client_id INTO n_ws,n_campaign,n_client FROM utm_utmlink l WHERE l.id=NEW.link_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'utm_version',OLD."id"::text,'moved_out',ARRAY['link_id','revision','action','template_id_snapshot','template_revision','is_archived','applied_content_revision','created_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],jsonb_build_object('link_id',OLD."link_id",'revision',OLD."revision",'action',OLD."action",'template_id_snapshot',OLD."template_id_snapshot",'template_revision',OLD."template_revision",'is_archived',OLD."is_archived",'applied_content_revision',OLD."applied_content_revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_version',NEW."id"::text,'moved_in',ARRAY['link_id','revision','action','template_id_snapshot','template_revision','is_archived','applied_content_revision','created_by_id','name','destination_url','tracking_url','parameters','naming_convention']::text[],'{}'::jsonb,jsonb_build_object('link_id',NEW."link_id",'revision',NEW."revision",'action',NEW."action",'template_id_snapshot',NEW."template_id_snapshot",'template_revision',NEW."template_revision",'is_archived',NEW."is_archived",'applied_content_revision',NEW."applied_content_revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'utm_version',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "link_id", "revision", "action", "template_id_snapshot", "template_revision", "is_archived", "applied_content_revision", "created_by_id", "name", "destination_url", "tracking_url", "parameters", "naming_convention" OR DELETE ON utm_utmlinkversion FOR EACH ROW EXECUTE FUNCTION cf076_source_47();""",
    r"""CREATE FUNCTION cf076_source_48() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'finance_settings',NEW."id"::text,'created',ARRAY['workspace_id','currency','created_by_id']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'currency',NEW."currency",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'finance_settings',OLD."id"::text,'deleted',ARRAY['workspace_id','currency','created_by_id']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'currency',OLD."currency",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."currency" IS DISTINCT FROM NEW."currency" THEN
        v_fields := array_append(v_fields, 'currency');
        v_before := v_before || jsonb_build_object('currency', OLD."currency");
        v_after := v_after || jsonb_build_object('currency', NEW."currency");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'finance_settings',OLD."id"::text,'moved_out',ARRAY['workspace_id','currency','created_by_id']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'currency',OLD."currency",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'finance_settings',NEW."id"::text,'moved_in',ARRAY['workspace_id','currency','created_by_id']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'currency',NEW."currency",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'finance_settings',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "currency", "created_by_id" OR DELETE ON analytics_financesettings FOR EACH ROW EXECUTE FUNCTION cf076_source_48();""",
    r"""CREATE FUNCTION cf076_source_49() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'expense_category',NEW."id"::text,'created',ARRAY['workspace_id','kind','revision','is_archived','archived_at','created_by_id','updated_by_id','code','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'kind',NEW."kind",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'expense_category',OLD."id"::text,'deleted',ARRAY['workspace_id','kind','revision','is_archived','archived_at','created_by_id','updated_by_id','code','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'kind',OLD."kind",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."kind" IS DISTINCT FROM NEW."kind" THEN
        v_fields := array_append(v_fields, 'kind');
        v_before := v_before || jsonb_build_object('kind', OLD."kind");
        v_after := v_after || jsonb_build_object('kind', NEW."kind");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."code" IS DISTINCT FROM NEW."code" THEN
        v_fields := array_append(v_fields, 'code');
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'expense_category',OLD."id"::text,'moved_out',ARRAY['workspace_id','kind','revision','is_archived','archived_at','created_by_id','updated_by_id','code','name']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'kind',OLD."kind",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'expense_category',NEW."id"::text,'moved_in',ARRAY['workspace_id','kind','revision','is_archived','archived_at','created_by_id','updated_by_id','code','name']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'kind',NEW."kind",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'expense_category',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "kind", "revision", "is_archived", "archived_at", "created_by_id", "updated_by_id", "code", "name" OR DELETE ON analytics_expensecategory FOR EACH ROW EXECUTE FUNCTION cf076_source_49();""",
    r"""CREATE FUNCTION cf076_source_50() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'expense',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','category_id','task_id','content_item_id','currency','planned_on','incurred_on','revision','is_archived','archived_at','created_by_id','updated_by_id','title','description','external_reference','planned_amount','actual_amount']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'category_id',NEW."category_id",'task_id',NEW."task_id",'content_item_id',NEW."content_item_id",'currency',NEW."currency",'planned_on',NEW."planned_on",'incurred_on',NEW."incurred_on",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'expense',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','category_id','task_id','content_item_id','currency','planned_on','incurred_on','revision','is_archived','archived_at','created_by_id','updated_by_id','title','description','external_reference','planned_amount','actual_amount']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'category_id',OLD."category_id",'task_id',OLD."task_id",'content_item_id',OLD."content_item_id",'currency',OLD."currency",'planned_on',OLD."planned_on",'incurred_on',OLD."incurred_on",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."category_id" IS DISTINCT FROM NEW."category_id" THEN
        v_fields := array_append(v_fields, 'category_id');
        v_before := v_before || jsonb_build_object('category_id', OLD."category_id");
        v_after := v_after || jsonb_build_object('category_id', NEW."category_id");
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."content_item_id" IS DISTINCT FROM NEW."content_item_id" THEN
        v_fields := array_append(v_fields, 'content_item_id');
        v_before := v_before || jsonb_build_object('content_item_id', OLD."content_item_id");
        v_after := v_after || jsonb_build_object('content_item_id', NEW."content_item_id");
    END IF;
    IF OLD."currency" IS DISTINCT FROM NEW."currency" THEN
        v_fields := array_append(v_fields, 'currency');
        v_before := v_before || jsonb_build_object('currency', OLD."currency");
        v_after := v_after || jsonb_build_object('currency', NEW."currency");
    END IF;
    IF OLD."planned_on" IS DISTINCT FROM NEW."planned_on" THEN
        v_fields := array_append(v_fields, 'planned_on');
        v_before := v_before || jsonb_build_object('planned_on', OLD."planned_on");
        v_after := v_after || jsonb_build_object('planned_on', NEW."planned_on");
    END IF;
    IF OLD."incurred_on" IS DISTINCT FROM NEW."incurred_on" THEN
        v_fields := array_append(v_fields, 'incurred_on');
        v_before := v_before || jsonb_build_object('incurred_on', OLD."incurred_on");
        v_after := v_after || jsonb_build_object('incurred_on', NEW."incurred_on");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."title" IS DISTINCT FROM NEW."title" THEN
        v_fields := array_append(v_fields, 'title');
    END IF;
    IF OLD."description" IS DISTINCT FROM NEW."description" THEN
        v_fields := array_append(v_fields, 'description');
    END IF;
    IF OLD."external_reference" IS DISTINCT FROM NEW."external_reference" THEN
        v_fields := array_append(v_fields, 'external_reference');
    END IF;
    IF OLD."planned_amount" IS DISTINCT FROM NEW."planned_amount" THEN
        v_fields := array_append(v_fields, 'planned_amount');
    END IF;
    IF OLD."actual_amount" IS DISTINCT FROM NEW."actual_amount" THEN
        v_fields := array_append(v_fields, 'actual_amount');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'expense',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','category_id','task_id','content_item_id','currency','planned_on','incurred_on','revision','is_archived','archived_at','created_by_id','updated_by_id','title','description','external_reference','planned_amount','actual_amount']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'category_id',OLD."category_id",'task_id',OLD."task_id",'content_item_id',OLD."content_item_id",'currency',OLD."currency",'planned_on',OLD."planned_on",'incurred_on',OLD."incurred_on",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'expense',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','category_id','task_id','content_item_id','currency','planned_on','incurred_on','revision','is_archived','archived_at','created_by_id','updated_by_id','title','description','external_reference','planned_amount','actual_amount']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'category_id',NEW."category_id",'task_id',NEW."task_id",'content_item_id',NEW."content_item_id",'currency',NEW."currency",'planned_on',NEW."planned_on",'incurred_on',NEW."incurred_on",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'expense',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "category_id", "task_id", "content_item_id", "currency", "planned_on", "incurred_on", "revision", "is_archived", "archived_at", "created_by_id", "updated_by_id", "title", "description", "external_reference", "planned_amount", "actual_amount" OR DELETE ON analytics_expense FOR EACH ROW EXECUTE FUNCTION cf076_source_50();""",
    r"""CREATE FUNCTION cf076_source_51() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_hourly_rate',NEW."id"::text,'created',ARRAY['workspace_id','member_id','member_user_id','currency','effective_from','revision','created_by_id','hourly_rate']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'member_id',NEW."member_id",'member_user_id',NEW."member_user_id",'currency',NEW."currency",'effective_from',NEW."effective_from",'revision',NEW."revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_hourly_rate',OLD."id"::text,'deleted',ARRAY['workspace_id','member_id','member_user_id','currency','effective_from','revision','created_by_id','hourly_rate']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'member_id',OLD."member_id",'member_user_id',OLD."member_user_id",'currency',OLD."currency",'effective_from',OLD."effective_from",'revision',OLD."revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF OLD."member_user_id" IS DISTINCT FROM NEW."member_user_id" THEN
        v_fields := array_append(v_fields, 'member_user_id');
        v_before := v_before || jsonb_build_object('member_user_id', OLD."member_user_id");
        v_after := v_after || jsonb_build_object('member_user_id', NEW."member_user_id");
    END IF;
    IF OLD."currency" IS DISTINCT FROM NEW."currency" THEN
        v_fields := array_append(v_fields, 'currency');
        v_before := v_before || jsonb_build_object('currency', OLD."currency");
        v_after := v_after || jsonb_build_object('currency', NEW."currency");
    END IF;
    IF OLD."effective_from" IS DISTINCT FROM NEW."effective_from" THEN
        v_fields := array_append(v_fields, 'effective_from');
        v_before := v_before || jsonb_build_object('effective_from', OLD."effective_from");
        v_after := v_after || jsonb_build_object('effective_from', NEW."effective_from");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."hourly_rate" IS DISTINCT FROM NEW."hourly_rate" THEN
        v_fields := array_append(v_fields, 'hourly_rate');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'member_hourly_rate',OLD."id"::text,'moved_out',ARRAY['workspace_id','member_id','member_user_id','currency','effective_from','revision','created_by_id','hourly_rate']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'member_id',OLD."member_id",'member_user_id',OLD."member_user_id",'currency',OLD."currency",'effective_from',OLD."effective_from",'revision',OLD."revision",'created_by_id',OLD."created_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_hourly_rate',NEW."id"::text,'moved_in',ARRAY['workspace_id','member_id','member_user_id','currency','effective_from','revision','created_by_id','hourly_rate']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'member_id',NEW."member_id",'member_user_id',NEW."member_user_id",'currency',NEW."currency",'effective_from',NEW."effective_from",'revision',NEW."revision",'created_by_id',NEW."created_by_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'member_hourly_rate',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "member_id", "member_user_id", "currency", "effective_from", "revision", "created_by_id", "hourly_rate" OR DELETE ON analytics_memberhourlyrate FOR EACH ROW EXECUTE FUNCTION cf076_source_51();""",
    r"""CREATE FUNCTION cf076_source_52() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_labor_cost',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','task_id','rate_id','currency','assignee_id_snapshot','revision','baseline_confirmed','created_by_id','updated_by_id','hourly_rate','estimated_hours','actual_hours','estimated_cost','actual_cost']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'task_id',NEW."task_id",'rate_id',NEW."rate_id",'currency',NEW."currency",'assignee_id_snapshot',NEW."assignee_id_snapshot",'revision',NEW."revision",'baseline_confirmed',NEW."baseline_confirmed",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_labor_cost',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','task_id','rate_id','currency','assignee_id_snapshot','revision','baseline_confirmed','created_by_id','updated_by_id','hourly_rate','estimated_hours','actual_hours','estimated_cost','actual_cost']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'task_id',OLD."task_id",'rate_id',OLD."rate_id",'currency',OLD."currency",'assignee_id_snapshot',OLD."assignee_id_snapshot",'revision',OLD."revision",'baseline_confirmed',OLD."baseline_confirmed",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."task_id" IS DISTINCT FROM NEW."task_id" THEN
        v_fields := array_append(v_fields, 'task_id');
        v_before := v_before || jsonb_build_object('task_id', OLD."task_id");
        v_after := v_after || jsonb_build_object('task_id', NEW."task_id");
    END IF;
    IF OLD."rate_id" IS DISTINCT FROM NEW."rate_id" THEN
        v_fields := array_append(v_fields, 'rate_id');
        v_before := v_before || jsonb_build_object('rate_id', OLD."rate_id");
        v_after := v_after || jsonb_build_object('rate_id', NEW."rate_id");
    END IF;
    IF OLD."currency" IS DISTINCT FROM NEW."currency" THEN
        v_fields := array_append(v_fields, 'currency');
        v_before := v_before || jsonb_build_object('currency', OLD."currency");
        v_after := v_after || jsonb_build_object('currency', NEW."currency");
    END IF;
    IF OLD."assignee_id_snapshot" IS DISTINCT FROM NEW."assignee_id_snapshot" THEN
        v_fields := array_append(v_fields, 'assignee_id_snapshot');
        v_before := v_before || jsonb_build_object('assignee_id_snapshot', OLD."assignee_id_snapshot");
        v_after := v_after || jsonb_build_object('assignee_id_snapshot', NEW."assignee_id_snapshot");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."baseline_confirmed" IS DISTINCT FROM NEW."baseline_confirmed" THEN
        v_fields := array_append(v_fields, 'baseline_confirmed');
        v_before := v_before || jsonb_build_object('baseline_confirmed', OLD."baseline_confirmed");
        v_after := v_after || jsonb_build_object('baseline_confirmed', NEW."baseline_confirmed");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."hourly_rate" IS DISTINCT FROM NEW."hourly_rate" THEN
        v_fields := array_append(v_fields, 'hourly_rate');
    END IF;
    IF OLD."estimated_hours" IS DISTINCT FROM NEW."estimated_hours" THEN
        v_fields := array_append(v_fields, 'estimated_hours');
    END IF;
    IF OLD."actual_hours" IS DISTINCT FROM NEW."actual_hours" THEN
        v_fields := array_append(v_fields, 'actual_hours');
    END IF;
    IF OLD."estimated_cost" IS DISTINCT FROM NEW."estimated_cost" THEN
        v_fields := array_append(v_fields, 'estimated_cost');
    END IF;
    IF OLD."actual_cost" IS DISTINCT FROM NEW."actual_cost" THEN
        v_fields := array_append(v_fields, 'actual_cost');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'task_labor_cost',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','task_id','rate_id','currency','assignee_id_snapshot','revision','baseline_confirmed','created_by_id','updated_by_id','hourly_rate','estimated_hours','actual_hours','estimated_cost','actual_cost']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'task_id',OLD."task_id",'rate_id',OLD."rate_id",'currency',OLD."currency",'assignee_id_snapshot',OLD."assignee_id_snapshot",'revision',OLD."revision",'baseline_confirmed',OLD."baseline_confirmed",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_labor_cost',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','task_id','rate_id','currency','assignee_id_snapshot','revision','baseline_confirmed','created_by_id','updated_by_id','hourly_rate','estimated_hours','actual_hours','estimated_cost','actual_cost']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'task_id',NEW."task_id",'rate_id',NEW."rate_id",'currency',NEW."currency",'assignee_id_snapshot',NEW."assignee_id_snapshot",'revision',NEW."revision",'baseline_confirmed',NEW."baseline_confirmed",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'task_labor_cost',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "task_id", "rate_id", "currency", "assignee_id_snapshot", "revision", "baseline_confirmed", "created_by_id", "updated_by_id", "hourly_rate", "estimated_hours", "actual_hours", "estimated_cost", "actual_cost" OR DELETE ON analytics_tasklaborcost FOR EACH ROW EXECUTE FUNCTION cf076_source_52();""",
    r"""CREATE FUNCTION cf076_source_53() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'performance_record',NEW."id"::text,'created',ARRAY['workspace_id','campaign_id','client_id','platform_id','content_item_id','utm_version_id','grain','date','currency','revision','is_archived','archived_at','created_by_id','updated_by_id','impressions','reach','clicks','engagements','conversions','ad_spend','revenue','attributed_cost']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'platform_id',NEW."platform_id",'content_item_id',NEW."content_item_id",'utm_version_id',NEW."utm_version_id",'grain',NEW."grain",'date',NEW."date",'currency',NEW."currency",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'performance_record',OLD."id"::text,'deleted',ARRAY['workspace_id','campaign_id','client_id','platform_id','content_item_id','utm_version_id','grain','date','currency','revision','is_archived','archived_at','created_by_id','updated_by_id','impressions','reach','clicks','engagements','conversions','ad_spend','revenue','attributed_cost']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'platform_id',OLD."platform_id",'content_item_id',OLD."content_item_id",'utm_version_id',OLD."utm_version_id",'grain',OLD."grain",'date',OLD."date",'currency',OLD."currency",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."platform_id" IS DISTINCT FROM NEW."platform_id" THEN
        v_fields := array_append(v_fields, 'platform_id');
        v_before := v_before || jsonb_build_object('platform_id', OLD."platform_id");
        v_after := v_after || jsonb_build_object('platform_id', NEW."platform_id");
    END IF;
    IF OLD."content_item_id" IS DISTINCT FROM NEW."content_item_id" THEN
        v_fields := array_append(v_fields, 'content_item_id');
        v_before := v_before || jsonb_build_object('content_item_id', OLD."content_item_id");
        v_after := v_after || jsonb_build_object('content_item_id', NEW."content_item_id");
    END IF;
    IF OLD."utm_version_id" IS DISTINCT FROM NEW."utm_version_id" THEN
        v_fields := array_append(v_fields, 'utm_version_id');
        v_before := v_before || jsonb_build_object('utm_version_id', OLD."utm_version_id");
        v_after := v_after || jsonb_build_object('utm_version_id', NEW."utm_version_id");
    END IF;
    IF OLD."grain" IS DISTINCT FROM NEW."grain" THEN
        v_fields := array_append(v_fields, 'grain');
        v_before := v_before || jsonb_build_object('grain', OLD."grain");
        v_after := v_after || jsonb_build_object('grain', NEW."grain");
    END IF;
    IF OLD."date" IS DISTINCT FROM NEW."date" THEN
        v_fields := array_append(v_fields, 'date');
        v_before := v_before || jsonb_build_object('date', OLD."date");
        v_after := v_after || jsonb_build_object('date', NEW."date");
    END IF;
    IF OLD."currency" IS DISTINCT FROM NEW."currency" THEN
        v_fields := array_append(v_fields, 'currency');
        v_before := v_before || jsonb_build_object('currency', OLD."currency");
        v_after := v_after || jsonb_build_object('currency', NEW."currency");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_fields := array_append(v_fields, 'is_archived');
        v_before := v_before || jsonb_build_object('is_archived', OLD."is_archived");
        v_after := v_after || jsonb_build_object('is_archived', NEW."is_archived");
    END IF;
    IF OLD."archived_at" IS DISTINCT FROM NEW."archived_at" THEN
        v_fields := array_append(v_fields, 'archived_at');
        v_before := v_before || jsonb_build_object('archived_at', OLD."archived_at");
        v_after := v_after || jsonb_build_object('archived_at', NEW."archived_at");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."updated_by_id" IS DISTINCT FROM NEW."updated_by_id" THEN
        v_fields := array_append(v_fields, 'updated_by_id');
        v_before := v_before || jsonb_build_object('updated_by_id', OLD."updated_by_id");
        v_after := v_after || jsonb_build_object('updated_by_id', NEW."updated_by_id");
    END IF;
    IF OLD."impressions" IS DISTINCT FROM NEW."impressions" THEN
        v_fields := array_append(v_fields, 'impressions');
    END IF;
    IF OLD."reach" IS DISTINCT FROM NEW."reach" THEN
        v_fields := array_append(v_fields, 'reach');
    END IF;
    IF OLD."clicks" IS DISTINCT FROM NEW."clicks" THEN
        v_fields := array_append(v_fields, 'clicks');
    END IF;
    IF OLD."engagements" IS DISTINCT FROM NEW."engagements" THEN
        v_fields := array_append(v_fields, 'engagements');
    END IF;
    IF OLD."conversions" IS DISTINCT FROM NEW."conversions" THEN
        v_fields := array_append(v_fields, 'conversions');
    END IF;
    IF OLD."ad_spend" IS DISTINCT FROM NEW."ad_spend" THEN
        v_fields := array_append(v_fields, 'ad_spend');
    END IF;
    IF OLD."revenue" IS DISTINCT FROM NEW."revenue" THEN
        v_fields := array_append(v_fields, 'revenue');
    END IF;
    IF OLD."attributed_cost" IS DISTINCT FROM NEW."attributed_cost" THEN
        v_fields := array_append(v_fields, 'attributed_cost');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'performance_record',OLD."id"::text,'moved_out',ARRAY['workspace_id','campaign_id','client_id','platform_id','content_item_id','utm_version_id','grain','date','currency','revision','is_archived','archived_at','created_by_id','updated_by_id','impressions','reach','clicks','engagements','conversions','ad_spend','revenue','attributed_cost']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'campaign_id',OLD."campaign_id",'client_id',OLD."client_id",'platform_id',OLD."platform_id",'content_item_id',OLD."content_item_id",'utm_version_id',OLD."utm_version_id",'grain',OLD."grain",'date',OLD."date",'currency',OLD."currency",'revision',OLD."revision",'is_archived',OLD."is_archived",'archived_at',OLD."archived_at",'created_by_id',OLD."created_by_id",'updated_by_id',OLD."updated_by_id"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'performance_record',NEW."id"::text,'moved_in',ARRAY['workspace_id','campaign_id','client_id','platform_id','content_item_id','utm_version_id','grain','date','currency','revision','is_archived','archived_at','created_by_id','updated_by_id','impressions','reach','clicks','engagements','conversions','ad_spend','revenue','attributed_cost']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'campaign_id',NEW."campaign_id",'client_id',NEW."client_id",'platform_id',NEW."platform_id",'content_item_id',NEW."content_item_id",'utm_version_id',NEW."utm_version_id",'grain',NEW."grain",'date',NEW."date",'currency',NEW."currency",'revision',NEW."revision",'is_archived',NEW."is_archived",'archived_at',NEW."archived_at",'created_by_id',NEW."created_by_id",'updated_by_id',NEW."updated_by_id"));
        RETURN NEW;
    END IF;
    IF OLD."is_archived" IS DISTINCT FROM NEW."is_archived" THEN
        v_action := CASE WHEN NEW."is_archived" THEN 'archived' ELSE 'restored' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'performance_record',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "campaign_id", "client_id", "platform_id", "content_item_id", "utm_version_id", "grain", "date", "currency", "revision", "is_archived", "archived_at", "created_by_id", "updated_by_id", "impressions", "reach", "clicks", "engagements", "conversions", "ad_spend", "revenue", "attributed_cost" OR DELETE ON analytics_performancerecord FOR EACH ROW EXECUTE FUNCTION cf076_source_53();""",
    r"""CREATE FUNCTION cf076_source_54() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.member_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'notification_preference',NEW."id"::text,'created',ARRAY['member_id','category','in_app','email_mode']::text[],'{}'::jsonb,jsonb_build_object('member_id',NEW."member_id",'category',NEW."category",'in_app',NEW."in_app",'email_mode',NEW."email_mode"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.member_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'notification_preference',OLD."id"::text,'deleted',ARRAY['member_id','category','in_app','email_mode']::text[],jsonb_build_object('member_id',OLD."member_id",'category',OLD."category",'in_app',OLD."in_app",'email_mode',OLD."email_mode"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF OLD."category" IS DISTINCT FROM NEW."category" THEN
        v_fields := array_append(v_fields, 'category');
        v_before := v_before || jsonb_build_object('category', OLD."category");
        v_after := v_after || jsonb_build_object('category', NEW."category");
    END IF;
    IF OLD."in_app" IS DISTINCT FROM NEW."in_app" THEN
        v_fields := array_append(v_fields, 'in_app');
        v_before := v_before || jsonb_build_object('in_app', OLD."in_app");
        v_after := v_after || jsonb_build_object('in_app', NEW."in_app");
    END IF;
    IF OLD."email_mode" IS DISTINCT FROM NEW."email_mode" THEN
        v_fields := array_append(v_fields, 'email_mode');
        v_before := v_before || jsonb_build_object('email_mode', OLD."email_mode");
        v_after := v_after || jsonb_build_object('email_mode', NEW."email_mode");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.member_id;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.member_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'notification_preference',OLD."id"::text,'moved_out',ARRAY['member_id','category','in_app','email_mode']::text[],jsonb_build_object('member_id',OLD."member_id",'category',OLD."category",'in_app',OLD."in_app",'email_mode',OLD."email_mode"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'notification_preference',NEW."id"::text,'moved_in',ARRAY['member_id','category','in_app','email_mode']::text[],'{}'::jsonb,jsonb_build_object('member_id',NEW."member_id",'category',NEW."category",'in_app',NEW."in_app",'email_mode',NEW."email_mode"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'notification_preference',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "member_id", "category", "in_app", "email_mode" OR DELETE ON notifications_notificationpreference FOR EACH ROW EXECUTE FUNCTION cf076_source_54();""",
    r"""CREATE FUNCTION cf076_source_55() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.member_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'notification_reminder_settings',NEW."member_id"::text,'created',ARRAY['member_id','enabled','first_hours','second_hours','overdue']::text[],'{}'::jsonb,jsonb_build_object('member_id',NEW."member_id",'enabled',NEW."enabled",'first_hours',NEW."first_hours",'second_hours',NEW."second_hours",'overdue',NEW."overdue"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.member_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'notification_reminder_settings',OLD."member_id"::text,'deleted',ARRAY['member_id','enabled','first_hours','second_hours','overdue']::text[],jsonb_build_object('member_id',OLD."member_id",'enabled',OLD."enabled",'first_hours',OLD."first_hours",'second_hours',OLD."second_hours",'overdue',OLD."overdue"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF OLD."enabled" IS DISTINCT FROM NEW."enabled" THEN
        v_fields := array_append(v_fields, 'enabled');
        v_before := v_before || jsonb_build_object('enabled', OLD."enabled");
        v_after := v_after || jsonb_build_object('enabled', NEW."enabled");
    END IF;
    IF OLD."first_hours" IS DISTINCT FROM NEW."first_hours" THEN
        v_fields := array_append(v_fields, 'first_hours');
        v_before := v_before || jsonb_build_object('first_hours', OLD."first_hours");
        v_after := v_after || jsonb_build_object('first_hours', NEW."first_hours");
    END IF;
    IF OLD."second_hours" IS DISTINCT FROM NEW."second_hours" THEN
        v_fields := array_append(v_fields, 'second_hours');
        v_before := v_before || jsonb_build_object('second_hours', OLD."second_hours");
        v_after := v_after || jsonb_build_object('second_hours', NEW."second_hours");
    END IF;
    IF OLD."overdue" IS DISTINCT FROM NEW."overdue" THEN
        v_fields := array_append(v_fields, 'overdue');
        v_before := v_before || jsonb_build_object('overdue', OLD."overdue");
        v_after := v_after || jsonb_build_object('overdue', NEW."overdue");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."member_id" IS NOT DISTINCT FROM NEW."member_id" THEN RETURN NEW; END IF;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO o_ws,o_campaign,o_client FROM organization_workspacemember m WHERE m.id=OLD.member_id;
    SELECT m.workspace_id, NULL::uuid, NULL::uuid INTO n_ws,n_campaign,n_client FROM organization_workspacemember m WHERE m.id=NEW.member_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."member_id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."member_id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'notification_reminder_settings',OLD."member_id"::text,'moved_out',ARRAY['member_id','enabled','first_hours','second_hours','overdue']::text[],jsonb_build_object('member_id',OLD."member_id",'enabled',OLD."enabled",'first_hours',OLD."first_hours",'second_hours',OLD."second_hours",'overdue',OLD."overdue"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'notification_reminder_settings',NEW."member_id"::text,'moved_in',ARRAY['member_id','enabled','first_hours','second_hours','overdue']::text[],'{}'::jsonb,jsonb_build_object('member_id',NEW."member_id",'enabled',NEW."enabled",'first_hours',NEW."first_hours",'second_hours',NEW."second_hours",'overdue',NEW."overdue"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'notification_reminder_settings',NEW."member_id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "member_id", "enabled", "first_hours", "second_hours", "overdue" OR DELETE ON notifications_notificationremindersettings FOR EACH ROW EXECUTE FUNCTION cf076_source_55();""",
    r"""CREATE FUNCTION cf076_source_56() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_template',NEW."id"::text,'created',ARRAY['workspace_id','client_id','campaign_id','created_by_id','report_type','audience','revision','is_active','name','config']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'client_id',NEW."client_id",'campaign_id',NEW."campaign_id",'created_by_id',NEW."created_by_id",'report_type',NEW."report_type",'audience',NEW."audience",'revision',NEW."revision",'is_active',NEW."is_active"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_template',OLD."id"::text,'deleted',ARRAY['workspace_id','client_id','campaign_id','created_by_id','report_type','audience','revision','is_active','name','config']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'client_id',OLD."client_id",'campaign_id',OLD."campaign_id",'created_by_id',OLD."created_by_id",'report_type',OLD."report_type",'audience',OLD."audience",'revision',OLD."revision",'is_active',OLD."is_active"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."report_type" IS DISTINCT FROM NEW."report_type" THEN
        v_fields := array_append(v_fields, 'report_type');
        v_before := v_before || jsonb_build_object('report_type', OLD."report_type");
        v_after := v_after || jsonb_build_object('report_type', NEW."report_type");
    END IF;
    IF OLD."audience" IS DISTINCT FROM NEW."audience" THEN
        v_fields := array_append(v_fields, 'audience');
        v_before := v_before || jsonb_build_object('audience', OLD."audience");
        v_after := v_after || jsonb_build_object('audience', NEW."audience");
    END IF;
    IF OLD."revision" IS DISTINCT FROM NEW."revision" THEN
        v_fields := array_append(v_fields, 'revision');
        v_before := v_before || jsonb_build_object('revision', OLD."revision");
        v_after := v_after || jsonb_build_object('revision', NEW."revision");
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_fields := array_append(v_fields, 'is_active');
        v_before := v_before || jsonb_build_object('is_active', OLD."is_active");
        v_after := v_after || jsonb_build_object('is_active', NEW."is_active");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF OLD."config" IS DISTINCT FROM NEW."config" THEN
        v_fields := array_append(v_fields, 'config');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_template',OLD."id"::text,'moved_out',ARRAY['workspace_id','client_id','campaign_id','created_by_id','report_type','audience','revision','is_active','name','config']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'client_id',OLD."client_id",'campaign_id',OLD."campaign_id",'created_by_id',OLD."created_by_id",'report_type',OLD."report_type",'audience',OLD."audience",'revision',OLD."revision",'is_active',OLD."is_active"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_template',NEW."id"::text,'moved_in',ARRAY['workspace_id','client_id','campaign_id','created_by_id','report_type','audience','revision','is_active','name','config']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'client_id',NEW."client_id",'campaign_id',NEW."campaign_id",'created_by_id',NEW."created_by_id",'report_type',NEW."report_type",'audience',NEW."audience",'revision',NEW."revision",'is_active',NEW."is_active"));
        RETURN NEW;
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_action := CASE WHEN NEW."is_active" THEN 'activated' ELSE 'deactivated' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_template',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "client_id", "campaign_id", "created_by_id", "report_type", "audience", "revision", "is_active", "name", "config" OR DELETE ON reports_reporttemplate FOR EACH ROW EXECUTE FUNCTION cf076_source_56();""",
    r"""CREATE FUNCTION cf076_source_57() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT t.workspace_id,t.campaign_id,t.client_id INTO n_ws,n_campaign,n_client FROM reports_reporttemplate t WHERE t.id=NEW.template_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_schedule',NEW."id"::text,'created',ARRAY['template_id','created_by_id','format','frequency','timezone_name','local_time','weekday','month_day','period_mode','rolling_days','is_active','name']::text[],'{}'::jsonb,jsonb_build_object('template_id',NEW."template_id",'created_by_id',NEW."created_by_id",'format',NEW."format",'frequency',NEW."frequency",'timezone_name',NEW."timezone_name",'local_time',NEW."local_time",'weekday',NEW."weekday",'month_day',NEW."month_day",'period_mode',NEW."period_mode",'rolling_days',NEW."rolling_days",'is_active',NEW."is_active"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT t.workspace_id,t.campaign_id,t.client_id INTO o_ws,o_campaign,o_client FROM reports_reporttemplate t WHERE t.id=OLD.template_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_schedule',OLD."id"::text,'deleted',ARRAY['template_id','created_by_id','format','frequency','timezone_name','local_time','weekday','month_day','period_mode','rolling_days','is_active','name']::text[],jsonb_build_object('template_id',OLD."template_id",'created_by_id',OLD."created_by_id",'format',OLD."format",'frequency',OLD."frequency",'timezone_name',OLD."timezone_name",'local_time',OLD."local_time",'weekday',OLD."weekday",'month_day',OLD."month_day",'period_mode',OLD."period_mode",'rolling_days',OLD."rolling_days",'is_active',OLD."is_active"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."template_id" IS DISTINCT FROM NEW."template_id" THEN
        v_fields := array_append(v_fields, 'template_id');
        v_before := v_before || jsonb_build_object('template_id', OLD."template_id");
        v_after := v_after || jsonb_build_object('template_id', NEW."template_id");
    END IF;
    IF OLD."created_by_id" IS DISTINCT FROM NEW."created_by_id" THEN
        v_fields := array_append(v_fields, 'created_by_id');
        v_before := v_before || jsonb_build_object('created_by_id', OLD."created_by_id");
        v_after := v_after || jsonb_build_object('created_by_id', NEW."created_by_id");
    END IF;
    IF OLD."format" IS DISTINCT FROM NEW."format" THEN
        v_fields := array_append(v_fields, 'format');
        v_before := v_before || jsonb_build_object('format', OLD."format");
        v_after := v_after || jsonb_build_object('format', NEW."format");
    END IF;
    IF OLD."frequency" IS DISTINCT FROM NEW."frequency" THEN
        v_fields := array_append(v_fields, 'frequency');
        v_before := v_before || jsonb_build_object('frequency', OLD."frequency");
        v_after := v_after || jsonb_build_object('frequency', NEW."frequency");
    END IF;
    IF OLD."timezone_name" IS DISTINCT FROM NEW."timezone_name" THEN
        v_fields := array_append(v_fields, 'timezone_name');
        v_before := v_before || jsonb_build_object('timezone_name', OLD."timezone_name");
        v_after := v_after || jsonb_build_object('timezone_name', NEW."timezone_name");
    END IF;
    IF OLD."local_time" IS DISTINCT FROM NEW."local_time" THEN
        v_fields := array_append(v_fields, 'local_time');
        v_before := v_before || jsonb_build_object('local_time', OLD."local_time");
        v_after := v_after || jsonb_build_object('local_time', NEW."local_time");
    END IF;
    IF OLD."weekday" IS DISTINCT FROM NEW."weekday" THEN
        v_fields := array_append(v_fields, 'weekday');
        v_before := v_before || jsonb_build_object('weekday', OLD."weekday");
        v_after := v_after || jsonb_build_object('weekday', NEW."weekday");
    END IF;
    IF OLD."month_day" IS DISTINCT FROM NEW."month_day" THEN
        v_fields := array_append(v_fields, 'month_day');
        v_before := v_before || jsonb_build_object('month_day', OLD."month_day");
        v_after := v_after || jsonb_build_object('month_day', NEW."month_day");
    END IF;
    IF OLD."period_mode" IS DISTINCT FROM NEW."period_mode" THEN
        v_fields := array_append(v_fields, 'period_mode');
        v_before := v_before || jsonb_build_object('period_mode', OLD."period_mode");
        v_after := v_after || jsonb_build_object('period_mode', NEW."period_mode");
    END IF;
    IF OLD."rolling_days" IS DISTINCT FROM NEW."rolling_days" THEN
        v_fields := array_append(v_fields, 'rolling_days');
        v_before := v_before || jsonb_build_object('rolling_days', OLD."rolling_days");
        v_after := v_after || jsonb_build_object('rolling_days', NEW."rolling_days");
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_fields := array_append(v_fields, 'is_active');
        v_before := v_before || jsonb_build_object('is_active', OLD."is_active");
        v_after := v_after || jsonb_build_object('is_active', NEW."is_active");
    END IF;
    IF OLD."name" IS DISTINCT FROM NEW."name" THEN
        v_fields := array_append(v_fields, 'name');
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT t.workspace_id,t.campaign_id,t.client_id INTO o_ws,o_campaign,o_client FROM reports_reporttemplate t WHERE t.id=OLD.template_id;
    SELECT t.workspace_id,t.campaign_id,t.client_id INTO n_ws,n_campaign,n_client FROM reports_reporttemplate t WHERE t.id=NEW.template_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_schedule',OLD."id"::text,'moved_out',ARRAY['template_id','created_by_id','format','frequency','timezone_name','local_time','weekday','month_day','period_mode','rolling_days','is_active','name']::text[],jsonb_build_object('template_id',OLD."template_id",'created_by_id',OLD."created_by_id",'format',OLD."format",'frequency',OLD."frequency",'timezone_name',OLD."timezone_name",'local_time',OLD."local_time",'weekday',OLD."weekday",'month_day',OLD."month_day",'period_mode',OLD."period_mode",'rolling_days',OLD."rolling_days",'is_active',OLD."is_active"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_schedule',NEW."id"::text,'moved_in',ARRAY['template_id','created_by_id','format','frequency','timezone_name','local_time','weekday','month_day','period_mode','rolling_days','is_active','name']::text[],'{}'::jsonb,jsonb_build_object('template_id',NEW."template_id",'created_by_id',NEW."created_by_id",'format',NEW."format",'frequency',NEW."frequency",'timezone_name',NEW."timezone_name",'local_time',NEW."local_time",'weekday',NEW."weekday",'month_day',NEW."month_day",'period_mode',NEW."period_mode",'rolling_days',NEW."rolling_days",'is_active',NEW."is_active"));
        RETURN NEW;
    END IF;
    IF OLD."is_active" IS DISTINCT FROM NEW."is_active" THEN
        v_action := CASE WHEN NEW."is_active" THEN 'activated' ELSE 'deactivated' END;
    END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_schedule',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "template_id", "created_by_id", "format", "frequency", "timezone_name", "local_time", "weekday", "month_day", "period_mode", "rolling_days", "is_active", "name" OR DELETE ON reports_reportschedule FOR EACH ROW EXECUTE FUNCTION cf076_source_57();""",
    r"""CREATE FUNCTION cf076_source_58() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT t.workspace_id,t.campaign_id,t.client_id INTO n_ws,n_campaign,n_client FROM reports_reportschedule s JOIN reports_reporttemplate t ON t.id=s.template_id WHERE s.id=NEW.schedule_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_schedule_recipient',NEW."id"::text,'created',ARRAY['schedule_id','member_id','granted_as_guest']::text[],'{}'::jsonb,jsonb_build_object('schedule_id',NEW."schedule_id",'member_id',NEW."member_id",'granted_as_guest',NEW."granted_as_guest"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT t.workspace_id,t.campaign_id,t.client_id INTO o_ws,o_campaign,o_client FROM reports_reportschedule s JOIN reports_reporttemplate t ON t.id=s.template_id WHERE s.id=OLD.schedule_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_schedule_recipient',OLD."id"::text,'deleted',ARRAY['schedule_id','member_id','granted_as_guest']::text[],jsonb_build_object('schedule_id',OLD."schedule_id",'member_id',OLD."member_id",'granted_as_guest',OLD."granted_as_guest"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."schedule_id" IS DISTINCT FROM NEW."schedule_id" THEN
        v_fields := array_append(v_fields, 'schedule_id');
        v_before := v_before || jsonb_build_object('schedule_id', OLD."schedule_id");
        v_after := v_after || jsonb_build_object('schedule_id', NEW."schedule_id");
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF OLD."granted_as_guest" IS DISTINCT FROM NEW."granted_as_guest" THEN
        v_fields := array_append(v_fields, 'granted_as_guest');
        v_before := v_before || jsonb_build_object('granted_as_guest', OLD."granted_as_guest");
        v_after := v_after || jsonb_build_object('granted_as_guest', NEW."granted_as_guest");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT t.workspace_id,t.campaign_id,t.client_id INTO o_ws,o_campaign,o_client FROM reports_reportschedule s JOIN reports_reporttemplate t ON t.id=s.template_id WHERE s.id=OLD.schedule_id;
    SELECT t.workspace_id,t.campaign_id,t.client_id INTO n_ws,n_campaign,n_client FROM reports_reportschedule s JOIN reports_reporttemplate t ON t.id=s.template_id WHERE s.id=NEW.schedule_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_schedule_recipient',OLD."id"::text,'moved_out',ARRAY['schedule_id','member_id','granted_as_guest']::text[],jsonb_build_object('schedule_id',OLD."schedule_id",'member_id',OLD."member_id",'granted_as_guest',OLD."granted_as_guest"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_schedule_recipient',NEW."id"::text,'moved_in',ARRAY['schedule_id','member_id','granted_as_guest']::text[],'{}'::jsonb,jsonb_build_object('schedule_id',NEW."schedule_id",'member_id',NEW."member_id",'granted_as_guest',NEW."granted_as_guest"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_schedule_recipient',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "schedule_id", "member_id", "granted_as_guest" OR DELETE ON reports_reportschedulerecipient FOR EACH ROW EXECUTE FUNCTION cf076_source_58();""",
    r"""CREATE FUNCTION cf076_source_59() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_run',NEW."id"::text,'created',ARRAY['workspace_id','template_id','template_revision','schedule_id','scheduled_for','client_id','campaign_id','requested_by_id','report_type','audience','date_from','date_to','format','status','manual_retries','finished_at','expires_at','file_size']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'template_id',NEW."template_id",'template_revision',NEW."template_revision",'schedule_id',NEW."schedule_id",'scheduled_for',NEW."scheduled_for",'client_id',NEW."client_id",'campaign_id',NEW."campaign_id",'requested_by_id',NEW."requested_by_id",'report_type',NEW."report_type",'audience',NEW."audience",'date_from',NEW."date_from",'date_to',NEW."date_to",'format',NEW."format",'status',NEW."status",'manual_retries',NEW."manual_retries",'finished_at',NEW."finished_at",'expires_at',NEW."expires_at",'file_size',NEW."file_size"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_run',OLD."id"::text,'deleted',ARRAY['workspace_id','template_id','template_revision','schedule_id','scheduled_for','client_id','campaign_id','requested_by_id','report_type','audience','date_from','date_to','format','status','manual_retries','finished_at','expires_at','file_size']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'template_id',OLD."template_id",'template_revision',OLD."template_revision",'schedule_id',OLD."schedule_id",'scheduled_for',OLD."scheduled_for",'client_id',OLD."client_id",'campaign_id',OLD."campaign_id",'requested_by_id',OLD."requested_by_id",'report_type',OLD."report_type",'audience',OLD."audience",'date_from',OLD."date_from",'date_to',OLD."date_to",'format',OLD."format",'status',OLD."status",'manual_retries',OLD."manual_retries",'finished_at',OLD."finished_at",'expires_at',OLD."expires_at",'file_size',OLD."file_size"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."workspace_id" IS DISTINCT FROM NEW."workspace_id" THEN
        v_fields := array_append(v_fields, 'workspace_id');
        v_before := v_before || jsonb_build_object('workspace_id', OLD."workspace_id");
        v_after := v_after || jsonb_build_object('workspace_id', NEW."workspace_id");
    END IF;
    IF OLD."template_id" IS DISTINCT FROM NEW."template_id" THEN
        v_fields := array_append(v_fields, 'template_id');
        v_before := v_before || jsonb_build_object('template_id', OLD."template_id");
        v_after := v_after || jsonb_build_object('template_id', NEW."template_id");
    END IF;
    IF OLD."template_revision" IS DISTINCT FROM NEW."template_revision" THEN
        v_fields := array_append(v_fields, 'template_revision');
        v_before := v_before || jsonb_build_object('template_revision', OLD."template_revision");
        v_after := v_after || jsonb_build_object('template_revision', NEW."template_revision");
    END IF;
    IF OLD."schedule_id" IS DISTINCT FROM NEW."schedule_id" THEN
        v_fields := array_append(v_fields, 'schedule_id');
        v_before := v_before || jsonb_build_object('schedule_id', OLD."schedule_id");
        v_after := v_after || jsonb_build_object('schedule_id', NEW."schedule_id");
    END IF;
    IF OLD."scheduled_for" IS DISTINCT FROM NEW."scheduled_for" THEN
        v_fields := array_append(v_fields, 'scheduled_for');
        v_before := v_before || jsonb_build_object('scheduled_for', OLD."scheduled_for");
        v_after := v_after || jsonb_build_object('scheduled_for', NEW."scheduled_for");
    END IF;
    IF OLD."client_id" IS DISTINCT FROM NEW."client_id" THEN
        v_fields := array_append(v_fields, 'client_id');
        v_before := v_before || jsonb_build_object('client_id', OLD."client_id");
        v_after := v_after || jsonb_build_object('client_id', NEW."client_id");
    END IF;
    IF OLD."campaign_id" IS DISTINCT FROM NEW."campaign_id" THEN
        v_fields := array_append(v_fields, 'campaign_id');
        v_before := v_before || jsonb_build_object('campaign_id', OLD."campaign_id");
        v_after := v_after || jsonb_build_object('campaign_id', NEW."campaign_id");
    END IF;
    IF OLD."requested_by_id" IS DISTINCT FROM NEW."requested_by_id" THEN
        v_fields := array_append(v_fields, 'requested_by_id');
        v_before := v_before || jsonb_build_object('requested_by_id', OLD."requested_by_id");
        v_after := v_after || jsonb_build_object('requested_by_id', NEW."requested_by_id");
    END IF;
    IF OLD."report_type" IS DISTINCT FROM NEW."report_type" THEN
        v_fields := array_append(v_fields, 'report_type');
        v_before := v_before || jsonb_build_object('report_type', OLD."report_type");
        v_after := v_after || jsonb_build_object('report_type', NEW."report_type");
    END IF;
    IF OLD."audience" IS DISTINCT FROM NEW."audience" THEN
        v_fields := array_append(v_fields, 'audience');
        v_before := v_before || jsonb_build_object('audience', OLD."audience");
        v_after := v_after || jsonb_build_object('audience', NEW."audience");
    END IF;
    IF OLD."date_from" IS DISTINCT FROM NEW."date_from" THEN
        v_fields := array_append(v_fields, 'date_from');
        v_before := v_before || jsonb_build_object('date_from', OLD."date_from");
        v_after := v_after || jsonb_build_object('date_from', NEW."date_from");
    END IF;
    IF OLD."date_to" IS DISTINCT FROM NEW."date_to" THEN
        v_fields := array_append(v_fields, 'date_to');
        v_before := v_before || jsonb_build_object('date_to', OLD."date_to");
        v_after := v_after || jsonb_build_object('date_to', NEW."date_to");
    END IF;
    IF OLD."format" IS DISTINCT FROM NEW."format" THEN
        v_fields := array_append(v_fields, 'format');
        v_before := v_before || jsonb_build_object('format', OLD."format");
        v_after := v_after || jsonb_build_object('format', NEW."format");
    END IF;
    IF OLD."status" IS DISTINCT FROM NEW."status" THEN
        v_fields := array_append(v_fields, 'status');
        v_before := v_before || jsonb_build_object('status', OLD."status");
        v_after := v_after || jsonb_build_object('status', NEW."status");
    END IF;
    IF OLD."manual_retries" IS DISTINCT FROM NEW."manual_retries" THEN
        v_fields := array_append(v_fields, 'manual_retries');
        v_before := v_before || jsonb_build_object('manual_retries', OLD."manual_retries");
        v_after := v_after || jsonb_build_object('manual_retries', NEW."manual_retries");
    END IF;
    IF OLD."finished_at" IS DISTINCT FROM NEW."finished_at" THEN
        v_fields := array_append(v_fields, 'finished_at');
        v_before := v_before || jsonb_build_object('finished_at', OLD."finished_at");
        v_after := v_after || jsonb_build_object('finished_at', NEW."finished_at");
    END IF;
    IF OLD."expires_at" IS DISTINCT FROM NEW."expires_at" THEN
        v_fields := array_append(v_fields, 'expires_at');
        v_before := v_before || jsonb_build_object('expires_at', OLD."expires_at");
        v_after := v_after || jsonb_build_object('expires_at', NEW."expires_at");
    END IF;
    IF OLD."file_size" IS DISTINCT FROM NEW."file_size" THEN
        v_fields := array_append(v_fields, 'file_size');
        v_before := v_before || jsonb_build_object('file_size', OLD."file_size");
        v_after := v_after || jsonb_build_object('file_size', NEW."file_size");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT OLD.workspace_id, OLD.campaign_id, OLD.client_id INTO o_ws,o_campaign,o_client;
    SELECT NEW.workspace_id, NEW.campaign_id, NEW.client_id INTO n_ws,n_campaign,n_client;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_run',OLD."id"::text,'moved_out',ARRAY['workspace_id','template_id','template_revision','schedule_id','scheduled_for','client_id','campaign_id','requested_by_id','report_type','audience','date_from','date_to','format','status','manual_retries','finished_at','expires_at','file_size']::text[],jsonb_build_object('workspace_id',OLD."workspace_id",'template_id',OLD."template_id",'template_revision',OLD."template_revision",'schedule_id',OLD."schedule_id",'scheduled_for',OLD."scheduled_for",'client_id',OLD."client_id",'campaign_id',OLD."campaign_id",'requested_by_id',OLD."requested_by_id",'report_type',OLD."report_type",'audience',OLD."audience",'date_from',OLD."date_from",'date_to',OLD."date_to",'format',OLD."format",'status',OLD."status",'manual_retries',OLD."manual_retries",'finished_at',OLD."finished_at",'expires_at',OLD."expires_at",'file_size',OLD."file_size"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_run',NEW."id"::text,'moved_in',ARRAY['workspace_id','template_id','template_revision','schedule_id','scheduled_for','client_id','campaign_id','requested_by_id','report_type','audience','date_from','date_to','format','status','manual_retries','finished_at','expires_at','file_size']::text[],'{}'::jsonb,jsonb_build_object('workspace_id',NEW."workspace_id",'template_id',NEW."template_id",'template_revision',NEW."template_revision",'schedule_id',NEW."schedule_id",'scheduled_for',NEW."scheduled_for",'client_id',NEW."client_id",'campaign_id',NEW."campaign_id",'requested_by_id',NEW."requested_by_id",'report_type',NEW."report_type",'audience',NEW."audience",'date_from',NEW."date_from",'date_to',NEW."date_to",'format',NEW."format",'status',NEW."status",'manual_retries',NEW."manual_retries",'finished_at',NEW."finished_at",'expires_at',NEW."expires_at",'file_size',NEW."file_size"));
        RETURN NEW;
    END IF;
    IF OLD.status IS DISTINCT FROM NEW.status THEN v_action := 'status_changed'; END IF;
    PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_run',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "workspace_id", "template_id", "template_revision", "schedule_id", "scheduled_for", "client_id", "campaign_id", "requested_by_id", "report_type", "audience", "date_from", "date_to", "format", "status", "manual_retries", "finished_at", "expires_at", "file_size" OR DELETE ON reports_reportrun FOR EACH ROW EXECUTE FUNCTION cf076_source_59();""",
    r"""CREATE FUNCTION cf076_source_60() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    o_ws uuid; o_campaign uuid; o_client uuid;
    n_ws uuid; n_campaign uuid; n_client uuid;
    v_fields text[] := ARRAY[]::text[];
    v_before jsonb := '{}'::jsonb; v_after jsonb := '{}'::jsonb;
    v_action text := 'updated';
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT t.workspace_id,t.campaign_id,t.client_id INTO n_ws,n_campaign,n_client FROM reports_reportrun t WHERE t.id=NEW.run_id;
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_recipient',NEW."id"::text,'created',ARRAY['run_id','member_id','granted_as_guest']::text[],'{}'::jsonb,jsonb_build_object('run_id',NEW."run_id",'member_id',NEW."member_id",'granted_as_guest',NEW."granted_as_guest"));
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        SELECT t.workspace_id,t.campaign_id,t.client_id INTO o_ws,o_campaign,o_client FROM reports_reportrun t WHERE t.id=OLD.run_id;
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_recipient',OLD."id"::text,'deleted',ARRAY['run_id','member_id','granted_as_guest']::text[],jsonb_build_object('run_id',OLD."run_id",'member_id',OLD."member_id",'granted_as_guest',OLD."granted_as_guest"),'{}'::jsonb);
        RETURN OLD;
    END IF;
    IF OLD."run_id" IS DISTINCT FROM NEW."run_id" THEN
        v_fields := array_append(v_fields, 'run_id');
        v_before := v_before || jsonb_build_object('run_id', OLD."run_id");
        v_after := v_after || jsonb_build_object('run_id', NEW."run_id");
    END IF;
    IF OLD."member_id" IS DISTINCT FROM NEW."member_id" THEN
        v_fields := array_append(v_fields, 'member_id');
        v_before := v_before || jsonb_build_object('member_id', OLD."member_id");
        v_after := v_after || jsonb_build_object('member_id', NEW."member_id");
    END IF;
    IF OLD."granted_as_guest" IS DISTINCT FROM NEW."granted_as_guest" THEN
        v_fields := array_append(v_fields, 'granted_as_guest');
        v_before := v_before || jsonb_build_object('granted_as_guest', OLD."granted_as_guest");
        v_after := v_after || jsonb_build_object('granted_as_guest', NEW."granted_as_guest");
    END IF;
    IF cardinality(v_fields)=0 AND OLD."id" IS NOT DISTINCT FROM NEW."id" THEN RETURN NEW; END IF;
    SELECT t.workspace_id,t.campaign_id,t.client_id INTO o_ws,o_campaign,o_client FROM reports_reportrun t WHERE t.id=OLD.run_id;
    SELECT t.workspace_id,t.campaign_id,t.client_id INTO n_ws,n_campaign,n_client FROM reports_reportrun t WHERE t.id=NEW.run_id;
    IF ROW(o_ws,o_campaign,o_client,OLD."id") IS DISTINCT FROM ROW(n_ws,n_campaign,n_client,NEW."id") THEN
        -- Never store the new workspace's values in the old workspace's event, or vice versa.
        PERFORM cf076_emit(o_ws,o_campaign,o_client,'report_recipient',OLD."id"::text,'moved_out',ARRAY['run_id','member_id','granted_as_guest']::text[],jsonb_build_object('run_id',OLD."run_id",'member_id',OLD."member_id",'granted_as_guest',OLD."granted_as_guest"),'{}'::jsonb);
        PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_recipient',NEW."id"::text,'moved_in',ARRAY['run_id','member_id','granted_as_guest']::text[],'{}'::jsonb,jsonb_build_object('run_id',NEW."run_id",'member_id',NEW."member_id",'granted_as_guest',NEW."granted_as_guest"));
        RETURN NEW;
    END IF;

    PERFORM cf076_emit(n_ws,n_campaign,n_client,'report_recipient',NEW."id"::text,v_action,v_fields,v_before,v_after);
    RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf076_audit AFTER INSERT OR UPDATE OF "id", "run_id", "member_id", "granted_as_guest" OR DELETE ON reports_reportrecipient FOR EACH ROW EXECUTE FUNCTION cf076_source_60();""",
]

REVERSE = ['DROP TRIGGER IF EXISTS cf076_audit ON organization_workspace;',
 'DROP FUNCTION IF EXISTS cf076_source_01();',
 'DROP TRIGGER IF EXISTS cf076_audit ON organization_workspacemember;',
 'DROP FUNCTION IF EXISTS cf076_source_02();',
 'DROP TRIGGER IF EXISTS cf076_audit ON organization_workspaceinvitation;',
 'DROP FUNCTION IF EXISTS cf076_source_03();',
 'DROP TRIGGER IF EXISTS cf076_audit ON organization_workspacememberskill;',
 'DROP FUNCTION IF EXISTS cf076_source_04();',
 'DROP TRIGGER IF EXISTS cf076_audit ON organization_workspacememberavailability;',
 'DROP FUNCTION IF EXISTS cf076_source_05();',
 'DROP TRIGGER IF EXISTS cf076_audit ON organization_workspacemembertimeoff;',
 'DROP FUNCTION IF EXISTS cf076_source_06();',
 'DROP TRIGGER IF EXISTS cf076_audit ON clients_client;',
 'DROP FUNCTION IF EXISTS cf076_source_07();',
 'DROP TRIGGER IF EXISTS cf076_audit ON campaigns_campaign;',
 'DROP FUNCTION IF EXISTS cf076_source_08();',
 'DROP TRIGGER IF EXISTS cf076_audit ON tasks_task;',
 'DROP FUNCTION IF EXISTS cf076_source_09();',
 'DROP TRIGGER IF EXISTS cf076_audit ON tasks_taskdependency;',
 'DROP FUNCTION IF EXISTS cf076_source_10();',
 'DROP TRIGGER IF EXISTS cf076_audit ON tasks_taskcomment;',
 'DROP FUNCTION IF EXISTS cf076_source_11();',
 'DROP TRIGGER IF EXISTS cf076_audit ON content_contentplatform;',
 'DROP FUNCTION IF EXISTS cf076_source_12();',
 'DROP TRIGGER IF EXISTS cf076_audit ON content_contentformat;',
 'DROP FUNCTION IF EXISTS cf076_source_13();',
 'DROP TRIGGER IF EXISTS cf076_audit ON content_contentitem;',
 'DROP FUNCTION IF EXISTS cf076_source_14();',
 'DROP TRIGGER IF EXISTS cf076_audit ON documents_taskattachment;',
 'DROP FUNCTION IF EXISTS cf076_source_15();',
 'DROP TRIGGER IF EXISTS cf076_audit ON documents_documenttemplate;',
 'DROP FUNCTION IF EXISTS cf076_source_16();',
 'DROP TRIGGER IF EXISTS cf076_audit ON documents_documenttemplateversion;',
 'DROP FUNCTION IF EXISTS cf076_source_17();',
 'DROP TRIGGER IF EXISTS cf076_audit ON documents_document;',
 'DROP FUNCTION IF EXISTS cf076_source_18();',
 'DROP TRIGGER IF EXISTS cf076_audit ON documents_documenttable;',
 'DROP FUNCTION IF EXISTS cf076_source_19();',
 'DROP TRIGGER IF EXISTS cf076_audit ON documents_documenttablerow;',
 'DROP FUNCTION IF EXISTS cf076_source_20();',
 'DROP TRIGGER IF EXISTS cf076_audit ON documents_documentversion;',
 'DROP FUNCTION IF EXISTS cf076_source_21();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_taskapproval;',
 'DROP FUNCTION IF EXISTS cf076_source_22();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_clientrevieweraccess;',
 'DROP FUNCTION IF EXISTS cf076_source_23();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_approvalworkflow;',
 'DROP FUNCTION IF EXISTS cf076_source_24();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_approvalworkflowstage;',
 'DROP FUNCTION IF EXISTS cf076_source_25();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_approvalworkflowstagereviewer;',
 'DROP FUNCTION IF EXISTS cf076_source_26();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_approvalrequest;',
 'DROP FUNCTION IF EXISTS cf076_source_27();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_approvalrequeststage;',
 'DROP FUNCTION IF EXISTS cf076_source_28();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_approvalrequestreviewer;',
 'DROP FUNCTION IF EXISTS cf076_source_29();',
 'DROP TRIGGER IF EXISTS cf076_audit ON approvals_approvaldecision;',
 'DROP FUNCTION IF EXISTS cf076_source_30();',
 'DROP TRIGGER IF EXISTS cf076_audit ON comments_commentthread;',
 'DROP FUNCTION IF EXISTS cf076_source_31();',
 'DROP TRIGGER IF EXISTS cf076_audit ON comments_comment;',
 'DROP FUNCTION IF EXISTS cf076_source_32();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_mediablob;',
 'DROP FUNCTION IF EXISTS cf076_source_33();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_mediaasset;',
 'DROP FUNCTION IF EXISTS cf076_source_34();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_mediaassetversion;',
 'DROP FUNCTION IF EXISTS cf076_source_35();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_mediacollection;',
 'DROP FUNCTION IF EXISTS cf076_source_36();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_mediacollectionentry;',
 'DROP FUNCTION IF EXISTS cf076_source_37();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_mediapostingplan;',
 'DROP FUNCTION IF EXISTS cf076_source_38();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_mediapostingplanslot;',
 'DROP FUNCTION IF EXISTS cf076_source_39();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_creativetaskmapping;',
 'DROP FUNCTION IF EXISTS cf076_source_40();',
 'DROP TRIGGER IF EXISTS cf076_audit ON media_taskmediaattachment;',
 'DROP FUNCTION IF EXISTS cf076_source_41();',
 'DROP TRIGGER IF EXISTS cf076_audit ON imports_importjob;',
 'DROP FUNCTION IF EXISTS cf076_source_42();',
 'DROP TRIGGER IF EXISTS cf076_audit ON exports_exportjob;',
 'DROP FUNCTION IF EXISTS cf076_source_43();',
 'DROP TRIGGER IF EXISTS cf076_audit ON optimizer_optimizationrun;',
 'DROP FUNCTION IF EXISTS cf076_source_44();',
 'DROP TRIGGER IF EXISTS cf076_audit ON utm_utmtemplate;',
 'DROP FUNCTION IF EXISTS cf076_source_45();',
 'DROP TRIGGER IF EXISTS cf076_audit ON utm_utmlink;',
 'DROP FUNCTION IF EXISTS cf076_source_46();',
 'DROP TRIGGER IF EXISTS cf076_audit ON utm_utmlinkversion;',
 'DROP FUNCTION IF EXISTS cf076_source_47();',
 'DROP TRIGGER IF EXISTS cf076_audit ON analytics_financesettings;',
 'DROP FUNCTION IF EXISTS cf076_source_48();',
 'DROP TRIGGER IF EXISTS cf076_audit ON analytics_expensecategory;',
 'DROP FUNCTION IF EXISTS cf076_source_49();',
 'DROP TRIGGER IF EXISTS cf076_audit ON analytics_expense;',
 'DROP FUNCTION IF EXISTS cf076_source_50();',
 'DROP TRIGGER IF EXISTS cf076_audit ON analytics_memberhourlyrate;',
 'DROP FUNCTION IF EXISTS cf076_source_51();',
 'DROP TRIGGER IF EXISTS cf076_audit ON analytics_tasklaborcost;',
 'DROP FUNCTION IF EXISTS cf076_source_52();',
 'DROP TRIGGER IF EXISTS cf076_audit ON analytics_performancerecord;',
 'DROP FUNCTION IF EXISTS cf076_source_53();',
 'DROP TRIGGER IF EXISTS cf076_audit ON notifications_notificationpreference;',
 'DROP FUNCTION IF EXISTS cf076_source_54();',
 'DROP TRIGGER IF EXISTS cf076_audit ON notifications_notificationremindersettings;',
 'DROP FUNCTION IF EXISTS cf076_source_55();',
 'DROP TRIGGER IF EXISTS cf076_audit ON reports_reporttemplate;',
 'DROP FUNCTION IF EXISTS cf076_source_56();',
 'DROP TRIGGER IF EXISTS cf076_audit ON reports_reportschedule;',
 'DROP FUNCTION IF EXISTS cf076_source_57();',
 'DROP TRIGGER IF EXISTS cf076_audit ON reports_reportschedulerecipient;',
 'DROP FUNCTION IF EXISTS cf076_source_58();',
 'DROP TRIGGER IF EXISTS cf076_audit ON reports_reportrun;',
 'DROP FUNCTION IF EXISTS cf076_source_59();',
 'DROP TRIGGER IF EXISTS cf076_audit ON reports_reportrecipient;',
 'DROP FUNCTION IF EXISTS cf076_source_60();',
 'DROP TRIGGER IF EXISTS cf076_immutable_row ON audit_auditevent;',
 'DROP FUNCTION IF EXISTS cf076_immutable();',
 'DROP FUNCTION IF EXISTS cf076_emit(uuid,uuid,uuid,text,text,text,text[],jsonb,jsonb);']

def install(apps, schema_editor):
    connection = schema_editor.connection
    if connection.vendor != "postgresql":
        raise RuntimeError("CF-076 requires PostgreSQL.")
    with connection.cursor() as cursor:
        tables = set(connection.introspection.table_names(cursor))
        for table, columns in REQUIRED_COLUMNS.items():
            if table not in tables:
                raise RuntimeError(f"CF-076 source table missing: {table}")
            actual = {column.name for column in connection.introspection.get_table_description(cursor, table)}
            missing = set(columns) - actual
            if missing:
                raise RuntimeError(f"CF-076 source columns missing on {table}: {sorted(missing)}")
    for statement in FORWARD:
        schema_editor.execute(statement, params=None)


def uninstall(apps, schema_editor):
    for statement in REVERSE:
        schema_editor.execute(statement, params=None)


class Migration(migrations.Migration):
    dependencies = [('audit', '0001_initial'), ('organization', '0001_initial'), ('campaigns', '0001_initial'), ('clients', '0001_initial'), ('tasks', '0001_initial'), ('content', '0002_contentitem_approval_revision_and_more'), ('documents', '0001_initial'), ('approvals', '0002_approvalrequest_approvalrequeststage_and_more'), ('comments', '0001_initial'), ('media', '0001_initial'), ('imports', '0001_initial'), ('exports', '0001_initial'), ('optimizer', '0001_initial'), ('utm', '0002_protect_history'), ('analytics', '0002_protect_history'), ('notifications', '0003_reporting_events'), ('reports', '0002_immutable_history')]
    operations = [migrations.RunPython(install, uninstall)]
