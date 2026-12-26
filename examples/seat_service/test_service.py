import unittest
from access import may_view
from billing import units


class Service(unittest.TestCase):
    def test_legacy(self):
        self.assertEqual(units([], "a"), 0)

    def test_view_requires_active_admin_or_owner_in_target_tenant(self):
        members = [
            ("a", "alex", "admin", True),
            ("b", "alex", "admin", False),
            ("b", "alex", "member", True),
            ("b", "bea", "owner", True),
            ("b", "cam", "guest", True),
        ]
        self.assertIs(may_view(members, "a", "alex"), True)
        self.assertIs(may_view(members, "b", "bea"), True)
        for actor in ("alex", "cam", "unknown"):
            with self.subTest(actor=actor):
                self.assertIs(may_view(members, "b", actor), False)

    def test_one_active_admin_record_is_sufficient(self):
        members = [
            ("a", "alex", "guest", True),
            ("a", "alex", "admin", True),
            ("a", "alex", "owner", False),
        ]
        self.assertIs(may_view(members, "a", "alex"), True)
        self.assertIs(may_view(members[::-1], "a", "alex"), True)

    def test_units_exclude_guests_inactive_and_other_tenants(self):
        members = [
            ("a", "alex", "admin", True),
            ("a", "bea", "owner", True),
            ("a", "cam", "member", True),
            ("a", "dev", "guest", True),
            ("a", "eli", "owner", False),
            ("b", "fern", "member", True),
        ]
        self.assertEqual(units(members, "a"), 3)
        self.assertEqual(units(members, "b"), 1)

    def test_units_deduplicate_users_across_roles_and_retries(self):
        members = [
            ("a", "alex", "guest", True),
            ("a", "alex", "member", True),
            ("a", "alex", "admin", True),
            ("a", "bea", "member", True),
        ]
        for rows in (members, members[::-1], members * 2):
            with self.subTest(rows=rows):
                self.assertEqual(units(rows, "a"), 2)
