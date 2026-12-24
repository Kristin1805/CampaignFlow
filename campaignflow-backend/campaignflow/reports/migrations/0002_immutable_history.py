from django.db import migrations


FORWARD = """
CREATE FUNCTION rpt_immutable_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Immutable report snapshot' USING ERRCODE = 'check_violation';
END;
$$;
CREATE TRIGGER rpt_snapshot_immutable BEFORE UPDATE OR DELETE ON reports_reportsnapshot
FOR EACH ROW EXECUTE FUNCTION rpt_immutable_snapshot();
CREATE TRIGGER rpt_campaign_immutable BEFORE UPDATE OR DELETE ON reports_reportruncampaign
FOR EACH ROW EXECUTE FUNCTION rpt_immutable_snapshot();

CREATE FUNCTION rpt_identity_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'reports_reporttemplate' THEN
        IF ROW(OLD.id, OLD.workspace_id, OLD.client_id, OLD.campaign_id, OLD.report_type, OLD.audience, OLD.created_by_id, OLD.created_at)
        IS DISTINCT FROM ROW(NEW.id, NEW.workspace_id, NEW.client_id, NEW.campaign_id, NEW.report_type, NEW.audience, NEW.created_by_id, NEW.created_at)
        THEN RAISE EXCEPTION 'Immutable report template scope' USING ERRCODE = 'check_violation'; END IF;
    ELSIF TG_TABLE_NAME = 'reports_reportrun' THEN
        IF ROW(OLD.id, OLD.workspace_id, OLD.template_id, OLD.template_revision, OLD.schedule_id, OLD.scheduled_for, OLD.client_id, OLD.campaign_id,
            OLD.requested_by_id, OLD.report_type, OLD.audience, OLD.name, OLD.config, OLD.date_from, OLD.date_to, OLD.format, OLD.request_id, OLD.request_hash, OLD.created_at)
        IS DISTINCT FROM ROW(NEW.id, NEW.workspace_id, NEW.template_id, NEW.template_revision, NEW.schedule_id, NEW.scheduled_for, NEW.client_id, NEW.campaign_id,
            NEW.requested_by_id, NEW.report_type, NEW.audience, NEW.name, NEW.config, NEW.date_from, NEW.date_to, NEW.format, NEW.request_id, NEW.request_hash, NEW.created_at)
        THEN RAISE EXCEPTION 'Immutable report run parameters' USING ERRCODE = 'check_violation'; END IF;
        IF OLD.status IS DISTINCT FROM NEW.status AND NOT (
            (OLD.status = 'queued' AND NEW.status IN ('running','cancelled')) OR
            (OLD.status = 'running' AND NEW.status IN ('queued','ready','failed','cancelled')) OR
            (OLD.status = 'failed' AND NEW.status = 'queued') OR
            (OLD.status = 'ready' AND NEW.status = 'expired')
        ) THEN RAISE EXCEPTION 'Invalid report status transition' USING ERRCODE = 'check_violation'; END IF;
        IF OLD.status IN ('ready', 'expired') AND ROW(OLD.file_sha256, OLD.file_size, OLD.finished_at, OLD.expires_at)
        IS DISTINCT FROM ROW(NEW.file_sha256, NEW.file_size, NEW.finished_at, NEW.expires_at)
        THEN RAISE EXCEPTION 'Immutable report file metadata' USING ERRCODE = 'check_violation'; END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER rpt_template_guard BEFORE UPDATE ON reports_reporttemplate
FOR EACH ROW EXECUTE FUNCTION rpt_identity_guard();
CREATE TRIGGER rpt_run_guard BEFORE UPDATE ON reports_reportrun
FOR EACH ROW EXECUTE FUNCTION rpt_identity_guard();
"""

REVERSE = """
DROP TRIGGER IF EXISTS rpt_run_guard ON reports_reportrun;
DROP TRIGGER IF EXISTS rpt_template_guard ON reports_reporttemplate;
DROP FUNCTION IF EXISTS rpt_identity_guard();
DROP TRIGGER IF EXISTS rpt_campaign_immutable ON reports_reportruncampaign;
DROP TRIGGER IF EXISTS rpt_snapshot_immutable ON reports_reportsnapshot;
DROP FUNCTION IF EXISTS rpt_immutable_snapshot();
"""


class Migration(migrations.Migration):
    dependencies = [("reports", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
