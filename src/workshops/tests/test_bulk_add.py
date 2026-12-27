from datetime import date, timedelta
from io import StringIO
from typing import Any, Literal

from django.contrib.sessions.serializers import JSONSerializer
from django.urls import reverse
from django.utils.http import urlencode

from src.workshops.models import Event, Organization, Person, Role, Tag, Task
from src.workshops.tests.base import TestBase
from src.workshops.utils.person_upload import (
    PersonTaskEntry,
    upload_person_task_csv,
    verify_upload_person_task,
)


class UploadPersonTaskCSVTestCase(TestBase):
    def compute_from_string(
        self, csv_str: str
    ) -> tuple[list[PersonTaskEntry], set[Literal["personal", "family", "email"]]]:
        """wrap up buffering the raw string & parsing"""
        csv_buf = StringIO(csv_str)
        # compute and return
        return upload_person_task_csv(csv_buf)

    def test_basic_parsing(self) -> None:
        """See Person.PERSON_UPLOAD_FIELDS for field ordering"""
        csv = """personal,family,email
john,doe,johndoe@email.com
jane,doe,janedoe@email.com"""
        person_tasks, _ = self.compute_from_string(csv)

        # assert
        self.assertEqual(len(person_tasks), 2)

        person = person_tasks[0]
        self.assertTrue(set(person.keys()).issuperset(Person.PERSON_UPLOAD_FIELDS))

    def test_csv_without_required_field(self) -> None:
        """All fields in Person.PERSON_UPLOAD_FIELDS must be in csv"""
        bad_csv = """personal,family
john,doe"""
        person_tasks, empty_fields = self.compute_from_string(bad_csv)
        self.assertTrue("email" in empty_fields)

    def test_csv_with_mislabeled_field(self) -> None:
        """It pays to be strict"""
        bad_csv = """personal,family,emailaddress
john,doe,john@doe.com"""
        person_tasks, empty_fields = self.compute_from_string(bad_csv)
        self.assertTrue("email" in empty_fields)

    def test_csv_with_empty_lines(self) -> None:
        csv = """personal,family,emailaddress
john,doe,john@doe.com
,,"""
        person_tasks, empty_fields = self.compute_from_string(csv)
        self.assertEqual(len(person_tasks), 1)
        person = person_tasks[0]
        self.assertEqual(person["personal"], "john")

    def test_empty_field(self) -> None:
        """Ensure we don't mis-order fields given blank data"""
        csv = """personal,family,email
john,,johndoe@email.com"""
        person_tasks, _ = self.compute_from_string(csv)
        person = person_tasks[0]
        self.assertEqual(person["family"], "")

    def test_serializability_of_parsed(self) -> None:
        csv = """personal,family,email
john,doe,johndoe@email.com
jane,doe,janedoe@email.com"""
        person_tasks, _ = self.compute_from_string(csv)

        try:
            serializer = JSONSerializer()
            serializer.dumps(person_tasks)
        except TypeError:
            self.fail("Dumping person_tasks to JSON unexpectedly failed!")

    def test_malformed_CSV_with_proper_header_row(self) -> None:
        csv = """personal,family,email
This is a malformed CSV
        """
        person_tasks, empty_fields = self.compute_from_string(csv)
        self.assertEqual(person_tasks[0]["personal"], "This is a malformed CSV")
        self.assertEqual(set(empty_fields), set(["family", "email"]))


class CSVBulkUploadTestBase(TestBase):
    """
    Simply provide necessary setUp and make_data functions that are used in two
    different TestCases
    """

    def setUp(self) -> None:
        super().setUp()
        test_host = Organization.objects.create(domain="example.com", fullname="Test Organization")

        Role.objects.create(name="instructor")
        Role.objects.create(name="learner")
        Event.objects.create(start=date.today(), host=test_host, slug="foobar")

        self._setUpUsersAndLogin()

    def make_csv_data(self) -> str:
        """
        Sample CSV data
        """
        return """personal,family,email,airport_iata,event,role
John,Doe,notin@db.com,LAX,foobar,instructor
"""

    def make_data(self) -> list[PersonTaskEntry]:
        csv_str = self.make_csv_data()
        # upload_person_task_csv gets thoroughly tested in
        # UploadPersonTaskCSVTestCase
        data, _ = upload_person_task_csv(StringIO(csv_str))
        return data


class VerifyUploadPersonTask(CSVBulkUploadTestBase):
    """Scenarios to test:
    - Everything is good
    - no 'person' key
    - event DNE
    - role DNE
    - email already exists
    """

    def test_verify_with_good_data(self) -> None:
        good_data = self.make_data()
        has_errors = verify_upload_person_task(good_data, match=True)
        self.assertFalse(has_errors)
        # make sure 'errors' wasn't set
        # 'errors' may be an empty list, which evaluates to False
        self.assertFalse(good_data[0]["errors"])

    def test_verify_without_email_doesnt_match_person_without_email(self) -> None:
        """Regression: `Person.objects.get(email=None)` used to match a person with no email."""
        Person.objects.create(personal="No", family="Email", username="no_email")
        data = self.make_data()
        data[0]["email"] = None
        has_errors = verify_upload_person_task(data, match=True)
        self.assertFalse(has_errors, data[0]["errors"])
        self.assertFalse(data[0]["person_exists"])
        self.assertEqual(data[0]["personal"], "John")

    def test_verify_event_doesnt_exist(self) -> None:
        bad_data = self.make_data()
        bad_data[0]["event"] = "no-such-event"
        has_errors = verify_upload_person_task(bad_data, match=True)
        self.assertTrue(has_errors)

        errors = bad_data[0]["errors"]
        self.assertEqual(len(errors), 1)
        self.assertTrue("Event with slug" in errors[0])

    def test_verify_role_doesnt_exist(self) -> None:
        bad_data = self.make_data()
        bad_data[0]["role"] = "foobar"

        has_errors = verify_upload_person_task(bad_data, match=True)
        self.assertTrue(has_errors)

        errors = bad_data[0]["errors"]
        self.assertTrue(len(errors) == 1)
        self.assertTrue("Role with name" in errors[0])

    def test_verify_airport_doesnt_exist(self) -> None:
        bad_data = self.make_data()
        bad_data[0]["airport_iata"] = "foobar"

        has_errors = verify_upload_person_task(bad_data, match=True)
        self.assertTrue(has_errors)

        errors = bad_data[0]["errors"]
        self.assertTrue(len(errors) == 1)
        self.assertTrue('Airport with IATA code "foobar" does not exist' in errors[0])

    def test_verify_email_caseinsensitive_matches(self) -> None:
        bad_data = self.make_data()
        # test both matching and case-insensitive matching
        for email in ("harry@hogwarts.edu", "HARRY@hogwarts.edu"):
            bad_data[0]["email"] = email
            bad_data[0]["personal"] = "Harry"
            bad_data[0]["family"] = "Potter"

            has_errors = verify_upload_person_task(bad_data, match=True)
            self.assertFalse(has_errors, f"Bad email: {email}")

    def test_email_missing(self) -> None:
        """This tests against regression in:
        https://github.com/swcarpentry/amy/issues/1394

        The issue: entries without emails (email=None) were caught in
        `Person.objects.get(email=email)`, which returned multiple objects
        (because we have many users with empty emails, and it doesn't violate
        UNIQUE constraint."""

        # make existing users loose their emails
        usernames = ["potter_harry", "granger_hermione", "weasley_ron"]
        Person.objects.filter(username__in=usernames).update(email=None)

        bad_data: list[PersonTaskEntry] = [
            {
                "email": None,
                "personal": "Harry",
                "family": "Potter",
                "username": "potter_harry2",
                "airport_iata": "",
                "event": "foobar",
                "role": "learner",
                "errors": [],
                "info": [],
            },
            {
                "email": None,
                "personal": "Hermione",
                "family": "Granger",
                "username": "granger_hermione2",
                "airport_iata": "",
                "event": "foobar",
                "role": "learner",
                "errors": [],
                "info": [],
            },
            {
                "email": None,
                "personal": "Ron",
                "family": "Weasley",
                "username": "weasley_ron2",
                "airport_iata": "",
                "event": "foobar",
                "role": "learner",
                "errors": [],
                "info": [],
            },
        ]
        # test for first occurrence of the error
        has_errors = verify_upload_person_task(bad_data, match=True)
        self.assertFalse(has_errors)
        # test for second occurrence of the error
        has_errors = verify_upload_person_task(bad_data, match=False)
        self.assertFalse(has_errors)

    def test_verify_existing_user_has_workshop_role_provided(self) -> None:
        bad_data: list[PersonTaskEntry] = [
            {
                "email": "harry@hogwarts.edu",
                "personal": "Harry",
                "family": "Potter",
                "airport_iata": "",
                "event": "",
                "role": "",
                "errors": [],
                "info": [],
            }  # type: ignore[typeddict-item]
        ]
        has_errors = verify_upload_person_task(bad_data, match=True)
        self.assertTrue(has_errors)
        errors = bad_data[0]["errors"]
        self.assertEqual(len(errors), 2)
        self.assertIn("Must have a role", errors[0])
        self.assertIn("Must have an event", errors[1])

    def test_username_from_existing_person(self) -> None:
        """Make sure the username is being changed for correct one."""
        data: list[PersonTaskEntry] = [
            {
                "personal": "Harry",
                "family": "Potter",
                "username": "wrong_username",
                "email": "harry@hogwarts.edu",
                "airport_iata": "",
                "event": "",
                "role": "",
                "errors": [],
                "info": [],
                "existing_person_id": Person.objects.get(email="harry@hogwarts.edu").pk,
            }
        ]
        verify_upload_person_task(data)
        self.assertEqual("potter_harry", data[0]["username"])

    def test_username_from_nonexisting_person(self) -> None:
        """Make sure the username is not being changed."""
        data: list[PersonTaskEntry] = [
            {
                "personal": "Harry",
                "family": "Frotter",
                "username": "supplied_username",
                "email": "h.frotter@hogwarts.edu",
                "airport_iata": "",
                "event": "",
                "role": "",
                "errors": [],
                "info": [],
                "existing_person_id": None,
            }
        ]
        verify_upload_person_task(data)
        self.assertEqual("supplied_username", data[0]["username"])

    def test_matched_similar_persons(self) -> None:
        """Ensure function finds matching persons."""
        data: list[PersonTaskEntry] = [
            {
                "personal": "Harry",
                "family": "Potter",
                "username": "supplied_username",
                "email": "h.frotter@hogwarts.edu",
                "airport_iata": "",
                "event": "",
                "role": "",
                "errors": [],
                "info": [],
            },
            {
                "personal": "Romuald",
                "family": "Weazel",
                "username": "",
                "email": "rweasley@ministry.gov.uk",
                "airport_iata": "",
                "event": "",
                "role": "",
                "errors": [],
                "info": [],
            },
        ]
        verify_upload_person_task(data)

        self.assertEqual(len(data[0]["similar_persons"]), 1)
        self.assertEqual(len(data[1]["similar_persons"]), 1)

        self.assertEqual(data[0]["similar_persons"][0][0], self.harry.pk)
        self.assertEqual(data[1]["similar_persons"][0][0], self.ron.pk)

    def test_duplicate_errors(self) -> None:
        """Ensure errors about duplicate person in the database are present."""
        data = self.make_data()
        data[0]["personal"] = "Harry"
        data[0]["family"] = "Potter"
        data[0]["email"] = "harry@hogwarts.edu"
        verify_upload_person_task(data)
        self.assertEqual(len(data[0]["errors"]), 2)
        self.assertIn("Person with this email address already exists.", data[0]["errors"])
        self.assertIn("Person with this username already exists.", data[0]["errors"])


class BulkUploadUsersViewTestCase(CSVBulkUploadTestBase):
    def setUp(self) -> None:
        super().setUp()
        Role.objects.create(name="Helper")

    def test_event_name_dropped(self) -> None:
        """
        Test for regression:
        test whether event name is really getting empty when user changes it
        from "foobar" to empty.
        """
        data = self.make_data()

        # self.client is authenticated user so we have access to the session
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()

        # send exactly what's in 'data', except for the 'event' field: leave
        # this one empty
        payload = {
            "personal": data[0]["personal"],
            "family": data[0]["family"],
            "username": data[0]["username"],
            "email": data[0]["email"],
            "airport_iata": data[0]["airport_iata"],
            "event": "",
            "role": "",
            "selected": ["0"],
            "verify": "Verify",
        }
        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload)
        self.assertEqual(rv.status_code, 200)
        content = rv.content.decode("utf-8")
        self.assertNotIn("foobar", content)

    def test_upload_existing_user(self) -> None:
        """
        Check if uploading existing users ends up with them having new role
        assigned.

        This is a special case of upload feature: if user uploads a person that
        already exists we should only assign new role and event to that person.
        """
        csv = """personal,family,email,airport_iata,event,role
Harry,Potter,harry@hogwarts.edu,LAX,foobar,Helper
"""
        data, _ = upload_person_task_csv(StringIO(csv))

        # simulate user clicking "Use this user" next to matched person
        data[0]["existing_person_id"] = Person.objects.get(email="harry@hogwarts.edu").pk

        # self.client is authenticated user so we have access to the session
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()

        # send exactly what's in 'data'
        payload = {
            "personal": data[0]["personal"],
            "family": data[0]["family"],
            "email": data[0]["email"],
            "airport_iata": data[0]["airport_iata"],
            "event": data[0]["event"],
            "role": data[0]["role"],
            "selected": ["0"],
            "confirm": "Confirm",
        }

        people_pre = set(Person.objects.all())
        tasks_pre = set(Task.objects.filter(person=self.harry, event__slug="foobar"))

        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload, follow=True)
        self.assertEqual(rv.status_code, 200)

        people_post = set(Person.objects.all())
        tasks_post = set(Task.objects.filter(person=self.harry, event__slug="foobar"))

        # make sure no-one new was added
        self.assertSetEqual(people_pre, people_post)

        # make sure that Harry was assigned a new role
        self.assertNotEqual(tasks_pre, tasks_post)

    def test_upload_existing_user_existing_task(self) -> None:
        """
        Check if uploading existing user and assigning existing task to that
        user is silent (ie. no Task nor Person is being created).
        """
        foobar = Event.objects.get(slug="foobar")
        instructor = Role.objects.get(name="instructor")
        Task.objects.create(person=self.harry, event=foobar, role=instructor)

        csv = """personal,family,email,airport_iata,event,role
Harry,Potter,harry@hogwarts.edu,LAX,foobar,instructor
"""
        data, _ = upload_person_task_csv(StringIO(csv))

        # self.client is authenticated user so we have access to the session
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()

        # send exactly what's in 'data'
        payload = {
            "personal": data[0]["personal"],
            "family": data[0]["family"],
            "email": data[0]["email"],
            "airport_iata": data[0]["airport_iata"],
            "event": data[0]["event"],
            "role": data[0]["role"],
            "selected": ["0"],
            "confirm": "Confirm",
        }

        tasks_pre = set(Task.objects.filter(person=self.harry, event__slug="foobar"))
        users_pre = set(Person.objects.all())

        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload, follow=True)

        tasks_post = set(Task.objects.filter(person=self.harry, event__slug="foobar"))
        users_post = set(Person.objects.all())
        self.assertEqual(tasks_pre, tasks_post)
        self.assertEqual(users_pre, users_post)
        self.assertEqual(rv.status_code, 200)

    def test_attendance_increases(self) -> None:
        """
        Check if uploading tasks with role "learner" increase event's
        attendance.
        """
        foobar = Event.objects.get(slug="foobar")
        self.assertEqual(foobar.attendance, 0)
        foobar.save()

        csv = """personal,family,email,airport_iata,event,role
Harry,Potter,harry@hogwarts.edu,LAX,foobar,learner
"""
        data, _ = upload_person_task_csv(StringIO(csv))

        # simulate user clicking "Use this user" next to matched person
        data[0]["existing_person_id"] = Person.objects.get(email="harry@hogwarts.edu").pk

        # self.client is authenticated user so we have access to the session
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()

        # send exactly what's in 'data'
        payload = {
            "personal": data[0]["personal"],
            "family": data[0]["family"],
            "username": data[0]["username"],
            "email": data[0]["email"],
            "airport_iata": data[0]["airport_iata"],
            "event": data[0]["event"],
            "role": data[0]["role"],
            "selected": ["0"],
            "confirm": "Confirm",
        }

        self.client.post(reverse("person_bulk_add_confirmation"), payload, follow=True)

        # instead of refreshing, we have to get a "fresh" object, because
        # `attendance` is a cached property
        foobar = Event.objects.get(slug="foobar")
        self.assertEqual(foobar.attendance, 1)


class BulkUploadSelectEntriesViewTestCase(CSVBulkUploadTestBase):
    def setUp(self) -> None:
        super().setUp()
        self.csv = """personal,family,email,airport_iata,event,role
Cho,Chang,cho@example.org,LAX,foobar,learner
Cedric,Diggory,cedric@example.org,,foobar,learner
Oliver,Wood,oliver@example.org,JFK,foobar,learner
"""

    def make_payload(self, data: list[PersonTaskEntry], selected: list[str], action: str) -> dict[str, Any]:
        return {
            "personal": [entry["personal"] for entry in data],
            "family": [entry["family"] for entry in data],
            "username": [entry["username"] for entry in data],
            "email": [entry["email"] or "" for entry in data],
            "airport_iata": [entry["airport_iata"] for entry in data],
            "event": [entry["event"] or "" for entry in data],
            "role": [entry["role"] or "" for entry in data],
            "selected": selected,
            action: action,
        }

    def store_data(self, data: list[PersonTaskEntry]) -> list[PersonTaskEntry]:
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()
        # Display the confirmation page once, like a user would, so that usernames get generated.
        self.client.get(reverse("person_bulk_add_confirmation"))
        entries: list[PersonTaskEntry] = self.client.session["bulk-add-people"]
        return entries

    def test_all_entries_selected_by_default(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        self.store_data(data)

        # Act
        rv = self.client.get(reverse("person_bulk_add_confirmation"))

        # Assert
        self.assertEqual(rv.status_code, 200)
        self.assertContains(rv, 'id="bulk-add-select-all"')
        self.assertContains(rv, 'name="selected"', count=3)
        self.assertContains(rv, 'x-model="selected" checked>', count=3)

    def test_verify_stores_selection(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data = self.store_data(data)
        payload = self.make_payload(data, selected=["0", "2"], action="verify")

        # Act
        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload)

        # Assert
        self.assertEqual(rv.status_code, 200)
        entries = self.client.session["bulk-add-people"]
        self.assertEqual([entry["selected"] for entry in entries], [True, False, True])
        self.assertContains(rv, 'x-model="selected" checked>', count=2)

    def test_confirm_saves_only_selected_entries(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data = self.store_data(data)
        payload = self.make_payload(data, selected=["0", "2"], action="confirm")

        # Act
        self.client.post(reverse("person_bulk_add_confirmation"), payload)

        # Assert
        self.assertTrue(Person.objects.filter(email="cho@example.org").exists())
        self.assertFalse(Person.objects.filter(email="cedric@example.org").exists())
        self.assertTrue(Person.objects.filter(email="oliver@example.org").exists())
        self.assertEqual(Task.objects.filter(event__slug="foobar").count(), 2)

    def test_errors_in_deselected_entries_dont_block_saving(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data[1]["role"] = "nonexistent-role"
        data = self.store_data(data)
        payload = self.make_payload(data, selected=["0", "2"], action="confirm")

        # Act
        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload)

        # Assert
        self.assertRedirects(rv, reverse("person_bulk_add"))
        self.assertEqual(Task.objects.filter(event__slug="foobar").count(), 2)

    def test_errors_in_selected_entries_block_saving(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data[1]["role"] = "nonexistent-role"
        data = self.store_data(data)
        payload = self.make_payload(data, selected=["0", "1", "2"], action="confirm")

        # Act
        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload)

        # Assert
        self.assertEqual(rv.status_code, 200)
        self.assertTrue(rv.context["any_errors"])
        self.assertEqual(Task.objects.filter(event__slug="foobar").count(), 0)

    def test_confirm_with_no_entries_selected(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data = self.store_data(data)
        payload = self.make_payload(data, selected=[], action="confirm")

        # Act
        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload)

        # Assert
        self.assertEqual(rv.status_code, 200)
        self.assertContains(rv, "No entries selected.")
        self.assertEqual(Task.objects.filter(event__slug="foobar").count(), 0)
        self.assertEqual(len(self.client.session["bulk-add-people"]), 3)

    def test_confirm_redirects_to_next_url(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data = self.store_data(data)
        payload = self.make_payload(data, selected=["0"], action="confirm")
        next_url = reverse("event_details", args=["foobar"])

        # Act
        rv = self.client.post(f"{reverse('person_bulk_add_confirmation')}?{urlencode({'next': next_url})}", payload)

        # Assert
        self.assertRedirects(rv, next_url, fetch_redirect_response=False)

    def test_cancel_redirects_to_next_url(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data = self.store_data(data)
        payload = self.make_payload(data, selected=["0"], action="cancel")
        next_url = reverse("event_details", args=["foobar"])

        # Act
        rv = self.client.post(f"{reverse('person_bulk_add_confirmation')}?{urlencode({'next': next_url})}", payload)

        # Assert
        self.assertRedirects(rv, next_url, fetch_redirect_response=False)
        self.assertIsNone(self.client.session["bulk-add-people"])

    def test_unsafe_next_url_ignored(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        data = self.store_data(data)
        payload = self.make_payload(data, selected=["0"], action="cancel")

        # Act
        rv = self.client.post(
            f"{reverse('person_bulk_add_confirmation')}?{urlencode({'next': 'https://evil.example.com/'})}", payload
        )

        # Assert
        self.assertRedirects(rv, reverse("person_bulk_add"))


class BulkUploadMatchPersonViewTestCase(CSVBulkUploadTestBase):
    def setUp(self) -> None:
        super().setUp()
        Role.objects.create(name="Helper")
        self.csv = """personal,family,email,airport_iata,event,role
Harry,Potter,harry@hogwarts.edu,LAX,foobar,learner
Hermione,Granger,hermione@hogwarts.edu,,foobar,learner
Ron,Weasley,ron@hogwarts.edu,JFK,foobar,learner
"""

    def test_match_person_keeps_next_url(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()
        next_url = reverse("event_details", args=["foobar"])
        url = reverse("person_bulk_add_match_person", args=[0, self.harry.pk])

        # Act
        rv = self.client.get(f"{url}?{urlencode({'next': next_url})}")

        # Assert
        self.assertRedirects(
            rv,
            f"{reverse('person_bulk_add_confirmation')}?{urlencode({'next': next_url})}",
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session["bulk-add-people"][0]["existing_person_id"], self.harry.pk)

    def test_confirmation_page_passes_next_url_to_match_links(self) -> None:
        # Arrange
        data, _ = upload_person_task_csv(StringIO(self.csv))
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()
        next_url = reverse("event_details", args=["foobar"])

        # Act
        rv = self.client.get(f"{reverse('person_bulk_add_confirmation')}?{urlencode({'next': next_url})}")

        # Assert
        match_url = reverse("person_bulk_add_match_person", args=[0, self.harry.pk])
        self.assertContains(rv, f"{match_url}?next={next_url}")


class TestBulkUploadAddsTasks(CSVBulkUploadTestBase):
    def setUp(self) -> None:
        super().setUp()
        Role.objects.create(name="host")

        Tag.objects.bulk_create(
            [
                Tag(name="SWC"),
                Tag(name="DC"),
                Tag(name="LC"),
                Tag(name="automated-email"),
            ]
        )
        Organization.objects.bulk_create(
            [
                Organization(domain="librarycarpentry.org", fullname="Library Carpentry"),
                Organization(domain="carpentries.org", fullname="Instructor Training"),
            ]
        )
        test_event_1 = Event.objects.create(
            slug="test-event",
            host=Organization.objects.all()[0],
            administrator=Organization.objects.get(domain="librarycarpentry.org"),
            start=date.today() + timedelta(days=7),
            end=date.today() + timedelta(days=8),
            country="GB",
            venue="Ministry of Magic",
            address="Underground",
            latitude=20.0,
            longitude=20.0,
            url="https://test-event.example.com",
        )
        test_event_1.tags.set(Tag.objects.filter(name__in=["SWC", "DC", "LC", "automated-email"]))

        self.csv = """personal,family,email,airport_iata,event,role
Harry,Potter,harry@hogwarts.edu,LAX,test-event,host
Hermione,Granger,hermione@hogwarts.edu,,test-event,instructor
Ron,Weasley,ron@hogwarts.edu,JFK,test-event,instructor
"""

    def test_tasks_created(self) -> None:
        data, _ = upload_person_task_csv(StringIO(self.csv))

        # simulate user clicking "Use this user" next to matched person
        data[0]["existing_person_id"] = Person.objects.get(email="harry@hogwarts.edu").pk
        data[1]["existing_person_id"] = Person.objects.get(email="hermione@granger.co.uk").pk
        data[2]["existing_person_id"] = Person.objects.get(email="rweasley@ministry.gov.uk").pk

        # self.client is authenticated user so we have access to the session
        store = self.client.session
        store["bulk-add-people"] = data
        store.save()

        # send exactly what's in 'data'
        payload = {
            "personal": [data[0]["personal"], data[1]["personal"], data[2]["personal"]],
            "family": [data[0]["family"], data[1]["family"], data[2]["family"]],
            "email": [data[0]["email"], data[1]["email"], data[2]["email"]],
            "username": [data[0]["username"], data[1]["username"], data[2]["username"]],
            "airport_iata": [data[0]["airport_iata"], data[1]["airport_iata"], data[2]["airport_iata"]],
            "event": [data[0]["event"], data[1]["event"], data[2]["event"]],
            "role": [data[0]["role"], data[1]["role"], data[2]["role"]],
            "selected": ["0", "1", "2"],
            "confirm": "Confirm",
        }

        # empty tasks
        tasks_pre = Task.objects.filter(
            person__in=Person.objects.filter(
                email__in=[
                    "harry@hogwarts.edu",
                    "hermione@granger.co.uk",
                    "rweasley@ministry.gov.uk",
                ]
            ),
            event__slug="test-event",
        )
        self.assertQuerySetEqual(tasks_pre, [])

        # send data in
        rv = self.client.post(reverse("person_bulk_add_confirmation"), payload, follow=True)
        self.assertEqual(rv.status_code, 200)

        # 3 tasks created
        tasks_post = Task.objects.filter(
            person__in=Person.objects.filter(
                email__in=[
                    "harry@hogwarts.edu",
                    "hermione@granger.co.uk",
                    "rweasley@ministry.gov.uk",
                ]
            ),
            event__slug="test-event",
        )
        self.assertEqual(len(tasks_post), 3)
