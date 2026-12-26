"""Rebuild only the pinned Agency Agents snapshot, without network access."""

import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml  # Build dependency only.


COMMIT = "da7d0e86cf249f9912e9352c0e882ad52b7d8b54"
UPSTREAM = "https://github.com/msitarzewski/agency-agents"
DESTINATION = Path(__file__).resolve().parents[1] / "repo_agency" / "data"


def snapshot(source: Path) -> dict[str, bytes]:
    """Read Git objects, not possibly modified files, untracked data, or symlinks."""

    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", "--no-replace-objects", "-C", source, *args])

    def blob(path: str) -> bytes:
        return git("cat-file", "blob", f"{COMMIT}:{path}")

    divisions = json.loads(blob("divisions.json"))["divisions"]
    files = {"LICENSE-agency-agents.txt": blob("LICENSE")}
    catalog = {}
    names = git("ls-tree", "-r", "-z", "--name-only", COMMIT).decode().split("\0")
    for name in sorted(names):
        division = name.partition("/")[0]
        if division not in divisions or not name.endswith(".md"):
            continue
        raw = blob(name)
        text = raw.decode("utf-8")
        if not text.startswith("---\n"):
            continue
        header, _, body = text[4:].partition("\n---\n")
        meta = yaml.safe_load(header)
        role_id = Path(name).stem
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", role_id) or role_id in catalog:
            raise ValueError(f"Invalid or duplicate role ID in {name}")
        if (
            not body.strip()
            or not isinstance(meta, dict)
            or not all(isinstance(meta.get(k), str) and meta[k].strip() for k in ("name", "description"))
        ):
            raise ValueError(f"Invalid role metadata or empty body in {name}")
        catalog[role_id] = {
            "name": meta["name"].strip(),
            "description": " ".join(meta["description"].split()),
            "division": division,
            "source": name,
        }
        files[f"{role_id}.md"] = raw
    if not catalog:
        raise ValueError("No role definitions found")
    index = {"repository": UPSTREAM, "commit": COMMIT, "roles": catalog}
    files["catalog.json"] = (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode()
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Local agency-agents Git repository")
    parser.add_argument("--check", action="store_true", help="Compare the bundled files without writing")
    args = parser.parse_args()
    try:
        files = snapshot(args.source)
    except (subprocess.CalledProcessError, OSError, ValueError, yaml.YAMLError) as exc:
        parser.error(f"Cannot read the pinned tree {COMMIT}: {exc}")
    stale = {p.name for p in DESTINATION.glob("*.md")} - files.keys()
    if stale:
        parser.error(f"Review obsolete roles before rebuilding: {sorted(stale)}")
    if args.check:
        for name, raw in files.items():
            target = DESTINATION / name
            if not target.is_file() or target.read_bytes() != raw:
                parser.error(f"Missing or changed snapshot file: {name}")
    else:
        DESTINATION.mkdir(exist_ok=True)
        for name, raw in files.items():
            (DESTINATION / name).write_bytes(raw)
    print(f"{COMMIT}  {len(files) - 2} roles")


if __name__ == "__main__":
    main()
