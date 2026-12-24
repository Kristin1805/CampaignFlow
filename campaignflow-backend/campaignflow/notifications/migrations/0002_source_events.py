from django.db import migrations


FORWARD = [
    r"""CREATE FUNCTION cf074_emit(ws uuid, et text, rt text, rid uuid, aud text, actor uuid, recipient uuid, data jsonb)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF ws IS NULL OR rid IS NULL OR aud IS NULL THEN RETURN; END IF;
    INSERT INTO notifications_notificationevent (workspace_id, event_type, resource_type, resource_id, audience, actor_id, recipient_hint, payload, dedupe_key, status, attempts, available_at, created_at, processed_at, error_code)
    VALUES (ws, et, rt, rid, aud, actor, recipient, data, NULL, 'pending', 0, statement_timestamp(), statement_timestamp(), NULL, '');
END;
$$;""",
    r"""CREATE FUNCTION cf074_mentions(body text) RETURNS jsonb LANGUAGE sql IMMUTABLE AS $$
    SELECT COALESCE(jsonb_agg(x ORDER BY x), '[]'::jsonb) FROM (
        SELECT DISTINCT lower(parts[1]) AS x
        FROM regexp_matches(COALESCE(body,''), '@\[([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\]', 'g') AS matches(parts)
        ORDER BY x LIMIT 50
    ) AS ids;
$$;""",
    r"""CREATE FUNCTION cf074_new_mentions(before_body text, after_body text) RETURNS jsonb LANGUAGE sql IMMUTABLE AS $$
    SELECT COALESCE(jsonb_agg(value ORDER BY value), '[]'::jsonb)
    FROM jsonb_array_elements_text(cf074_mentions(after_body)) AS e(value)
    WHERE NOT (cf074_mentions(before_body) ? value);
$$;""",
    r"""CREATE FUNCTION cf074_source_01() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF NEW.assignee_id IS NOT NULL AND (TG_OP = 'INSERT' OR OLD.assignee_id IS DISTINCT FROM NEW.assignee_id) THEN
PERFORM cf074_emit((SELECT workspace_id FROM campaigns_campaign WHERE id = NEW.campaign_id), 'task_assigned', 'task', NEW.id, 'internal', NULL, NEW.assignee_id, '{}'::jsonb);
END IF;
IF TG_OP = 'UPDATE' AND OLD.status IS DISTINCT FROM NEW.status THEN
PERFORM cf074_emit((SELECT workspace_id FROM campaigns_campaign WHERE id = NEW.campaign_id), 'task_status', 'task', NEW.id, 'internal', NULL, NEW.assignee_id, jsonb_build_object('status', NEW.status));
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON tasks_task FOR EACH ROW EXECUTE FUNCTION cf074_source_01();""",
    r"""CREATE FUNCTION cf074_source_02() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF NEW.assignee_id IS NOT NULL AND (TG_OP = 'INSERT' OR OLD.assignee_id IS DISTINCT FROM NEW.assignee_id) THEN
PERFORM cf074_emit((SELECT workspace_id FROM campaigns_campaign WHERE id = NEW.campaign_id), 'content_assigned', 'content', NEW.id, 'internal', NEW.updated_by_id, NEW.assignee_id, '{}'::jsonb);
END IF;
IF TG_OP = 'UPDATE' AND OLD.status IS DISTINCT FROM NEW.status THEN
PERFORM cf074_emit((SELECT workspace_id FROM campaigns_campaign WHERE id = NEW.campaign_id), 'content_status', 'content', NEW.id, 'internal', NEW.updated_by_id, NEW.assignee_id, jsonb_build_object('status', NEW.status));
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON content_contentitem FOR EACH ROW EXECUTE FUNCTION cf074_source_02();""",
    r"""CREATE FUNCTION cf074_source_03() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF NEW.owner_id IS NOT NULL AND (TG_OP = 'INSERT' OR OLD.owner_id IS DISTINCT FROM NEW.owner_id) THEN
PERFORM cf074_emit((SELECT workspace_id FROM campaigns_campaign WHERE id = NEW.campaign_id), 'document_assigned', 'document', NEW.id, 'internal', NEW.updated_by_id, NEW.owner_id, '{}'::jsonb);
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON documents_document FOR EACH ROW EXECUTE FUNCTION cf074_source_03();""",
    r"""CREATE FUNCTION cf074_source_04() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
PERFORM cf074_emit((SELECT c.workspace_id FROM documents_document d JOIN campaigns_campaign c ON c.id=d.campaign_id WHERE d.id=NEW.document_id), 'document_version', 'document', NEW.document_id, 'internal', NEW.created_by_id, NULL, jsonb_build_object('version_id', NEW.id));
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT ON documents_documentversion FOR EACH ROW EXECUTE FUNCTION cf074_source_04();""",
    r"""CREATE FUNCTION cf074_source_05() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF TG_OP = 'INSERT' THEN
PERFORM cf074_emit(NEW.workspace_id, 'approval_requested', 'approval', NEW.id, 'internal', NEW.requested_by_id, NULL, jsonb_build_object('status', NEW.status));
END IF;
IF TG_OP = 'UPDATE' AND OLD.status IS DISTINCT FROM NEW.status THEN
IF NEW.status = 'approved' THEN
PERFORM cf074_emit(NEW.workspace_id, 'approval_approved', 'approval', NEW.id, 'client_allowed', NULL, NULL, jsonb_build_object('status', NEW.status));
END IF;
IF NEW.status = 'changes_requested' THEN
PERFORM cf074_emit(NEW.workspace_id, 'approval_changes', 'approval', NEW.id, 'client_allowed', NULL, NULL, jsonb_build_object('status', NEW.status));
END IF;
IF NEW.status = 'cancelled' THEN
PERFORM cf074_emit(NEW.workspace_id, 'approval_cancelled', 'approval', NEW.id, 'client_allowed', NULL, NULL, jsonb_build_object('status', NEW.status));
END IF;
IF NEW.status = 'superseded' THEN
PERFORM cf074_emit(NEW.workspace_id, 'approval_superseded', 'approval', NEW.id, 'client_allowed', NULL, NULL, jsonb_build_object('status', NEW.status));
END IF;
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON approvals_approvalrequest FOR EACH ROW EXECUTE FUNCTION cf074_source_05();""",
    r"""CREATE FUNCTION cf074_source_06() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF NEW.status = 'pending' AND NEW.activated_at IS NOT NULL AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM NEW.status) THEN
PERFORM cf074_emit((SELECT r.workspace_id FROM approvals_approvalrequeststage s JOIN approvals_approvalrequest r ON r.id=s.request_id WHERE s.id=NEW.stage_id), 'approval_review', 'review', NEW.id, 'client_allowed', NULL, NEW.member_id, jsonb_build_object('stage_id', NEW.stage_id));
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON approvals_approvalrequestreviewer FOR EACH ROW EXECUTE FUNCTION cf074_source_06();""",
    r"""CREATE FUNCTION cf074_source_07() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
PERFORM cf074_emit((SELECT a.workspace_id FROM approvals_approvalrequestreviewer v JOIN approvals_approvalrequeststage s ON s.id=v.stage_id JOIN approvals_approvalrequest a ON a.id=s.request_id WHERE v.id=NEW.reviewer_id), 'approval_decision', 'approval', (SELECT s.request_id FROM approvals_approvalrequestreviewer r JOIN approvals_approvalrequeststage s ON s.id=r.stage_id WHERE r.id=NEW.reviewer_id), 'internal', NEW.decided_by_id, NULL, jsonb_build_object('decision', NEW.decision));
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT ON approvals_approvaldecision FOR EACH ROW EXECUTE FUNCTION cf074_source_07();""",
    r"""CREATE FUNCTION cf074_source_08() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF TG_OP = 'INSERT' AND NEW.status = 'pending' THEN
PERFORM cf074_emit((SELECT c.workspace_id FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id), 'task_approval_review', 'task_approval', NEW.id, 'internal', NEW.requested_by_id, NEW.reviewer_id, '{}'::jsonb);
END IF;
IF TG_OP = 'UPDATE' AND OLD.status IS DISTINCT FROM NEW.status AND NEW.status IN ('approved','changes_requested','cancelled') THEN
PERFORM cf074_emit((SELECT c.workspace_id FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id), 'task_approval_result', 'task_approval', NEW.id, 'internal', NEW.decided_by_id, NULL, jsonb_build_object('status', NEW.status));
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON approvals_taskapproval FOR EACH ROW EXECUTE FUNCTION cf074_source_08();""",
    r"""CREATE FUNCTION cf074_source_09() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF NOT NEW.is_deleted THEN
IF TG_OP = 'INSERT' THEN
IF NEW.is_initial THEN
PERFORM cf074_emit((SELECT workspace_id FROM comments_commentthread WHERE id=NEW.thread_id), 'comment', 'comment', NEW.id, (SELECT CASE WHEN visibility='client' THEN 'client_allowed' ELSE 'internal' END FROM comments_commentthread WHERE id=NEW.thread_id), NEW.author_id, NULL, jsonb_build_object('mentions', cf074_mentions(NEW.body)));
END IF;
IF NOT NEW.is_initial THEN
PERFORM cf074_emit((SELECT workspace_id FROM comments_commentthread WHERE id=NEW.thread_id), 'reply', 'comment', NEW.id, (SELECT CASE WHEN visibility='client' THEN 'client_allowed' ELSE 'internal' END FROM comments_commentthread WHERE id=NEW.thread_id), NEW.author_id, NULL, jsonb_build_object('mentions', cf074_mentions(NEW.body)));
END IF;
IF jsonb_array_length(cf074_mentions(NEW.body)) > 0 THEN
PERFORM cf074_emit((SELECT workspace_id FROM comments_commentthread WHERE id=NEW.thread_id), 'mention', 'comment', NEW.id, (SELECT CASE WHEN visibility='client' THEN 'client_allowed' ELSE 'internal' END FROM comments_commentthread WHERE id=NEW.thread_id), NEW.author_id, NULL, jsonb_build_object('mentions', cf074_mentions(NEW.body)));
END IF;
END IF;
IF TG_OP = 'UPDATE' AND OLD.body IS DISTINCT FROM NEW.body THEN
IF jsonb_array_length(cf074_new_mentions(OLD.body, NEW.body)) > 0 THEN
PERFORM cf074_emit((SELECT workspace_id FROM comments_commentthread WHERE id=NEW.thread_id), 'mention', 'comment', NEW.id, (SELECT CASE WHEN visibility='client' THEN 'client_allowed' ELSE 'internal' END FROM comments_commentthread WHERE id=NEW.thread_id), NEW.author_id, NULL, jsonb_build_object('mentions', cf074_new_mentions(OLD.body, NEW.body)));
END IF;
END IF;
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON comments_comment FOR EACH ROW EXECUTE FUNCTION cf074_source_09();""",
    r"""CREATE FUNCTION cf074_source_10() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF NOT NEW.is_deleted THEN
IF TG_OP = 'INSERT' THEN
PERFORM cf074_emit((SELECT c.workspace_id FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id), 'comment', 'task_comment', NEW.id, 'internal', NEW.author_id, NULL, jsonb_build_object('mentions', cf074_mentions(NEW.content)));
IF jsonb_array_length(cf074_mentions(NEW.content)) > 0 THEN
PERFORM cf074_emit((SELECT c.workspace_id FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id), 'mention', 'task_comment', NEW.id, 'internal', NEW.author_id, NULL, jsonb_build_object('mentions', cf074_mentions(NEW.content)));
END IF;
END IF;
IF TG_OP = 'UPDATE' AND OLD.content IS DISTINCT FROM NEW.content THEN
IF jsonb_array_length(cf074_new_mentions(OLD.content, NEW.content)) > 0 THEN
PERFORM cf074_emit((SELECT c.workspace_id FROM tasks_task t JOIN campaigns_campaign c ON c.id=t.campaign_id WHERE t.id=NEW.task_id), 'mention', 'task_comment', NEW.id, 'internal', NEW.author_id, NULL, jsonb_build_object('mentions', cf074_new_mentions(OLD.content, NEW.content)));
END IF;
END IF;
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT OR UPDATE ON tasks_taskcomment FOR EACH ROW EXECUTE FUNCTION cf074_source_10();""",
    r"""CREATE FUNCTION cf074_source_11() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
IF OLD.preview_status IS DISTINCT FROM NEW.preview_status AND NEW.preview_status IN ('ready','failed') THEN
INSERT INTO notifications_notificationevent (workspace_id, event_type, resource_type, resource_id, audience, actor_id, recipient_hint, payload, dedupe_key, status, attempts, available_at, created_at, processed_at, error_code)
SELECT NEW.workspace_id, CASE WHEN NEW.preview_status='ready' THEN 'media_ready' ELSE 'media_failed' END, 'media', v.id, 'internal', NULL, NULL, '{}'::jsonb, NULL, 'pending', 0, statement_timestamp(), statement_timestamp(), NULL, ''
FROM media_mediaassetversion v JOIN media_mediaasset a ON a.id=v.asset_id
WHERE v.blob_id=NEW.id AND a.workspace_id=NEW.workspace_id AND NOT a.is_archived;
END IF;
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER UPDATE ON media_mediablob FOR EACH ROW EXECUTE FUNCTION cf074_source_11();""",
    r"""CREATE FUNCTION cf074_source_12() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
PERFORM cf074_emit(NEW.workspace_id, 'member_joined', 'membership', NEW.id, 'personal', NULL, NEW.id, '{}'::jsonb);
RETURN NEW;
END;
$$;""",
    r"""CREATE TRIGGER cf074_notify AFTER INSERT ON organization_workspacemember FOR EACH ROW EXECUTE FUNCTION cf074_source_12();""",
]
REVERSE = [
    r"""DROP TRIGGER IF EXISTS cf074_notify ON tasks_task;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_01();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON content_contentitem;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_02();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON documents_document;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_03();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON documents_documentversion;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_04();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON approvals_approvalrequest;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_05();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON approvals_approvalrequestreviewer;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_06();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON approvals_approvaldecision;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_07();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON approvals_taskapproval;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_08();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON comments_comment;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_09();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON tasks_taskcomment;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_10();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON media_mediablob;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_11();""",
    r"""DROP TRIGGER IF EXISTS cf074_notify ON organization_workspacemember;""",
    r"""DROP FUNCTION IF EXISTS cf074_source_12();""",
    r"""DROP FUNCTION IF EXISTS cf074_new_mentions(text, text);""",
    r"""DROP FUNCTION IF EXISTS cf074_mentions(text);""",
    r"""DROP FUNCTION IF EXISTS cf074_emit(uuid, text, text, uuid, text, uuid, uuid, jsonb);""",
]


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        raise RuntimeError('CF-074 requires PostgreSQL.')
    for statement in FORWARD:
        schema_editor.execute(statement)


def uninstall(apps, schema_editor):
    for statement in REVERSE:
        schema_editor.execute(statement)


class Migration(migrations.Migration):
    dependencies = [('notifications', '0001_initial'), ('approvals', '0002_approvalrequest_approvalrequeststage_and_more'), ('comments', '0001_initial'), ('content', '0002_contentitem_approval_revision_and_more'), ('documents', '0001_initial'), ('tasks', '0001_initial'), ('media', '0001_initial')]
    operations = [migrations.RunPython(install, uninstall)]
