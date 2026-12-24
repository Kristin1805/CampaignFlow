from django.core.checks import ERROR
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction
from django.db.migrations.executor import MigrationExecutor

from ...checks import integration_issues, storage_issues, production_issues
from ...integrity import find_violations


class Command(BaseCommand):
    help = "Check API integration, deployment configuration, migrations, audit triggers and tenant integrity."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--database", default="default")
        parser.add_argument("--development", action="store_true", help="Skip production-only settings checks.")
        parser.add_argument("--configuration-only", action="store_true", help="Do not access the database.")
        parser.add_argument("--sample-limit", type=int, default=20)
        parser.add_argument("--statement-timeout-ms", type=int, default=15000)
        parser.add_argument("--show-ids", action="store_true", help="Include affected internal row IDs (operator only).")

    def handle(self, *args, **options):
        sample_limit = options["sample_limit"]
        timeout = options["statement_timeout_ms"]
        if not 1 <= sample_limit <= 100 or not 1 <= timeout <= 120000:
            raise CommandError("Invalid sample limit or statement timeout.")
        issues = integration_issues() + storage_issues()
        if not options["development"]:
            issues += production_issues()
        for issue in issues:
            self.stderr.write(str(issue))
        failures = sum(issue.level >= ERROR for issue in issues)
        if not options["configuration_only"]:
            alias = options["database"]
            connection = connections[alias]
            if connection.vendor != "postgresql":
                raise CommandError("CampaignFlow requires PostgreSQL.")
            executor = MigrationExecutor(connection)
            if executor.migration_plan(executor.loader.graph.leaf_nodes()):
                raise CommandError("Apply pending migrations before running integrity checks.")
            # Read-only, consistent snapshot, bounded SQL statement time.
            with transaction.atomic(using=alias):
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                    cursor.execute("SELECT set_config('statement_timeout', %s, true)", [str(timeout)])
                call_command("check_audit_triggers", database=alias, stdout=self.stdout, stderr=self.stderr)
                for rule, ids, truncated in find_violations(using=alias, sample_limit=sample_limit):
                    failures += 1
                    msg = f"Tenant integrity violation: {rule.name} ({len(ids)}{'+' if truncated else ''} sample rows)"
                    if options["show_ids"]:
                        msg += ": " + ", ".join(map(str, ids))
                    self.stderr.write(self.style.ERROR(msg))
        if failures:
            raise CommandError(f"Security verification failed: {failures} failed checks.")
        self.stdout.write(self.style.SUCCESS("CampaignFlow security checks passed for the requested scope."))
