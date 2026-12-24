from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from campaignflow.audit.resources import SOURCE_TABLES


class Command(BaseCommand):
    help = "Check that the CF-076 PostgreSQL row triggers exist and are enabled."

    def add_arguments(self, parser):
        parser.add_argument("--database", default="default")

    def handle(self, *args, **options):
        connection=connections[options["database"]]
        if connection.vendor!="postgresql":
            raise CommandError("CF-076 requires PostgreSQL.")
        expected={(table,"cf076_audit") for table in SOURCE_TABLES}
        expected.add(("audit_auditevent","cf076_immutable_row"))
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT c.relname,t.tgname,t.tgenabled
                FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
                WHERE NOT t.tgisinternal AND pg_table_is_visible(c.oid)
                  AND t.tgname IN ('cf076_audit','cf076_immutable_row')
            """)
            enabled={(table,name) for table,name,status in cursor.fetchall() if status in ("O","A")}
        missing=sorted(expected-enabled)
        if missing:
            raise CommandError("Missing or disabled audit triggers: "+", ".join(f"{a}.{b}" for a,b in missing))
        self.stdout.write(self.style.SUCCESS(f"{len(expected)} audit triggers installed and enabled."))
