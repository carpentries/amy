from datetime import UTC, datetime

from django.http import QueryDict
from django.test import TestCase

from src.emails.filters import ScheduledEmailFilter
from src.emails.models import EmailTemplate, ScheduledEmail, ScheduledEmailStatus


class TestScheduledEmailFilter(TestCase):
    def setUp(self) -> None:
        self.template_a = self.create_template("A template")
        self.template_b = self.create_template("B template")

        self.first = self.create_scheduled_email(
            template=self.template_b,
            state=ScheduledEmailStatus.SCHEDULED,
            scheduled_at=datetime(2030, 1, 2, 0, 0, tzinfo=UTC),
            to_header=["bob@example.org"],
            from_header="workshops@example.org",
            subject="Beta",
        )
        self.second = self.create_scheduled_email(
            template=self.template_a,
            state=ScheduledEmailStatus.CANCELLED,
            scheduled_at=datetime(2030, 1, 3, 23, 59, tzinfo=UTC),
            to_header=["alice@example.org", "zed@example.org"],
            from_header="team@example.org",
            subject="Gamma",
        )
        self.third = self.create_scheduled_email(
            template=None,
            state=ScheduledEmailStatus.FAILED,
            scheduled_at=datetime(2030, 1, 1, 12, 0, tzinfo=UTC),
            to_header=[],
            from_header="instructors@example.org",
            subject="Alpha",
        )

    def create_template(self, name: str) -> EmailTemplate:
        return EmailTemplate.objects.create(
            name=name,
            signal=name.lower().replace(" ", "_"),
            from_header="workshops@example.org",
            cc_header=[],
            bcc_header=[],
            subject="Greetings",
            body="Hello!",
        )

    def create_scheduled_email(
        self,
        template: EmailTemplate | None,
        state: ScheduledEmailStatus,
        scheduled_at: datetime,
        to_header: list[str],
        from_header: str,
        subject: str,
    ) -> ScheduledEmail:
        return ScheduledEmail.objects.create(
            template=template,
            state=state,
            scheduled_at=scheduled_at,
            to_header=to_header,
            from_header=from_header,
            cc_header=[],
            bcc_header=[],
            subject=subject,
            body="Hello!",
        )

    def filter(self, query: str) -> list[ScheduledEmail]:
        return list(ScheduledEmailFilter(QueryDict(query), ScheduledEmail.objects.order_by("-created_at")).qs)

    def test_order_by(self) -> None:
        # Arrange
        first, second, third = self.first, self.second, self.third
        expected = {
            # original order of the queryset
            "": [third, second, first],
            "nonexisting": [third, second, first],
            "state": [second, third, first],
            "-state": [first, third, second],
            "scheduled_at": [third, first, second],
            "-scheduled_at": [second, first, third],
            "from_header": [third, second, first],
            "-from_header": [first, second, third],
            "subject": [third, first, second],
            "-subject": [second, first, third],
            # rows without a value go last regardless of the direction
            "template__name": [second, first, third],
            "-template__name": [first, second, third],
            "to_header": [second, first, third],
            "-to_header": [first, second, third],
        }

        for order_by, emails in expected.items():
            with self.subTest(order_by=order_by):
                # Act
                result = self.filter(f"order_by={order_by}")

                # Assert
                self.assertEqual(result, emails)

    def test_filters(self) -> None:
        # Arrange
        first, second, third = self.first, self.second, self.third
        expected = {
            f"template={self.template_a.pk}": [second],
            "name=b+temp": [first],
            "state=failed": [third],
            "subject=alph": [third],
            # both dates are inclusive
            "scheduled_after=2030-01-02": [second, first],
            "scheduled_before=2030-01-03": [third, second, first],
            "scheduled_before=2030-01-02": [third, first],
            "scheduled_after=2030-01-02&scheduled_before=2030-01-02": [first],
            "scheduled_after=2030-01-02&order_by=scheduled_at": [first, second],
        }

        for query, emails in expected.items():
            with self.subTest(query=query):
                # Act
                result = self.filter(query)

                # Assert
                self.assertEqual(result, emails)
