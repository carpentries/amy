from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps

DOMAIN = "carpentries.org/community-events/"
FULLNAME = "Carpentries Community Events"


def create_organization_with_account(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    Organization = apps.get_model("workshops", "Organization")
    Account = apps.get_model("offering", "Account")
    ContentType = apps.get_model("contenttypes", "ContentType")

    organization, _ = Organization.objects.get_or_create(domain=DOMAIN, defaults={"fullname": FULLNAME})
    Account.objects.get_or_create(
        generic_relation_content_type=ContentType.objects.get_for_model(Organization),
        generic_relation_pk=organization.pk,
        defaults={"account_type": "organisation"},
    )


class Migration(migrations.Migration):
    """Data migration that creates the organization used for events imported from Pretix, and its account."""

    initial = True

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("offering", "0009_alter_benefit_options"),
        ("workshops", "0306_event_pretix_subevent_id"),
    ]

    operations = [
        # Not removed on rollback: events may already be using the organization.
        migrations.RunPython(create_organization_with_account, migrations.RunPython.noop),
    ]
