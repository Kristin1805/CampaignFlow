from django.db import migrations

TABLES = ("analytics_financesettings", "analytics_memberhourlyrate", "analytics_financerevision")


def protect(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute("""
        CREATE FUNCTION cf_finance_immutable_record() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Financial history is append-only' USING ERRCODE = '23514';
        END;
        $$ LANGUAGE plpgsql
    """)
    for table in TABLES:
        schema_editor.execute(f'CREATE TRIGGER cf_finance_immutable BEFORE UPDATE OR DELETE ON "{table}" FOR EACH ROW EXECUTE FUNCTION cf_finance_immutable_record()')


def unprotect(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in TABLES:
        schema_editor.execute(f'DROP TRIGGER IF EXISTS cf_finance_immutable ON "{table}"')
    schema_editor.execute("DROP FUNCTION IF EXISTS cf_finance_immutable_record()")


class Migration(migrations.Migration):
    dependencies = [("analytics", "0001_initial")]
    operations = [migrations.RunPython(protect, unprotect)]
