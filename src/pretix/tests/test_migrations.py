from django_test_migrations.contrib.unittest_case import MigratorTestCase

DOMAIN = "carpentries.org/community-events/"


class BaseTestPretix0001(MigratorTestCase):
    migrate_from = ("pretix", None)
    migrate_to = ("pretix", "0001_create_community_events_organization")

    def assert_organization_with_account(self) -> None:
        organization = self.new_state.apps.get_model("workshops", "Organization").objects.get(domain=DOMAIN)
        self.assertEqual(organization.fullname, "Carpentries Community Events")
        account = self.new_state.apps.get_model("offering", "Account").objects.get(
            generic_relation_content_type__app_label="workshops",
            generic_relation_content_type__model="organization",
            generic_relation_pk=organization.pk,
        )
        self.assertEqual(account.account_type, "organisation")


class TestPretix0001NewOrganization(BaseTestPretix0001):
    def test_organization_and_account_created(self) -> None:
        # Assert
        self.assert_organization_with_account()


class TestPretix0001ExistingOrganization(BaseTestPretix0001):
    def prepare(self) -> None:
        # Arrange
        Organization = self.old_state.apps.get_model("workshops", "Organization")
        Organization.objects.get_or_create(domain=DOMAIN, defaults={"fullname": "Carpentries Community Events"})

    def test_account_added_to_existing_organization(self) -> None:
        # Assert
        self.assert_organization_with_account()
