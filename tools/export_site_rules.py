"""Generate the website's offline routing data from a clean installation."""

import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "website" / "rules.js"
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from repo_agency import agents, project, roles  # noqa: E402


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def render():
    # The checkout's .agency directory may contain private project overrides.
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        project.install(root, [])
        config = project.read(root, project.CONFIG)
        catalog = roles.load_catalog(root)
        writers = agents.writable_roles(root, config)

    rules = config["rules"]
    roles.validate_rules(rules, catalog)
    fields = ("id", "role", "keywords", "paths", "acceptance")
    rows = []
    for rule in rules:
        row = {field: rule.get(field, []) for field in fields}
        row["name"] = catalog[rule["role"]]["name"]
        row["writable"] = rule["role"] in writers
        rows.append("  " + _json(row))

    def specialist(role):
        return {"role": role, "name": catalog[role]["name"]}

    defaults = {
        "writer": specialist(config["implementer"]),
        "reviewer": specialist(config["reviewer"]),
        "backend": specialist("engineering-backend-architect"),
    }
    return (
        "const agencyRules = [\n"
        + ",\n".join(rows)
        + "\n];\n"
        + "const agencyDefaults = "
        + _json(defaults)
        + ";\n"
    )


if __name__ == "__main__":
    OUTPUT.write_bytes(render().encode("utf-8"))
