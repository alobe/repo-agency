"""Independent existence-based checks on all combinations of synthetic memberships."""
from itertools import product

from access import may_view
from billing import units

USERS = ("alex", "bea")
ROWS = tuple(product(("a", "b"), USERS, ("owner", "admin", "member", "guest"), (True, False)))


def check():
    for members in product(ROWS, repeat=2):
        authorized = any(("a", "alex", role, True) in members for role in ("owner", "admin"))
        if may_view(members, "a", "alex") is not authorized:
            raise AssertionError(members)
    for members in product(ROWS, repeat=3):
        expected = sum(
            any(("a", user, role, True) in members for role in ("owner", "admin", "member"))
            for user in USERS
        )
        if units(members, "a") != expected:
            raise AssertionError(members)
    print(f"{len(ROWS)**2} access cases and {len(ROWS)**3} billing cases passed.")


if __name__ == "__main__":
    check()
