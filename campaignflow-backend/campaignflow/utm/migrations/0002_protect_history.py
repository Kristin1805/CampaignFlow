from django.db import migrations


# PostgreSQL also rejects direct SQL or base-manager UPDATE/DELETE of history.
# TRUNCATE remains reserved for administrative reset / Django test flushing.
FUNCTION = "utm_reject_history_mutation"
TABLES = ("utm_utmlinkversion", "utm_utmbatchreceipt")


def protect_history(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(f"""
        CREATE FUNCTION {FUNCTION}() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'UTM history is append-only' USING ERRCODE = '55000';
        END;
        $$;
    """)
    for table in TABLES:
        schema_editor.execute(f"CREATE TRIGGER utm_history_immutable BEFORE UPDATE OR DELETE ON {schema_editor.quote_name(table)} FOR EACH ROW EXECUTE FUNCTION {FUNCTION}();")


def unprotect_history(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    for table in TABLES:
        schema_editor.execute(f"DROP TRIGGER IF EXISTS utm_history_immutable ON {schema_editor.quote_name(table)};")
    schema_editor.execute(f"DROP FUNCTION IF EXISTS {FUNCTION}();")


class Migration(migrations.Migration):
    dependencies = [("utm", "0001_initial")]
    operations = [migrations.RunPython(protect_history, unprotect_history)]
