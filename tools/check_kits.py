"""Bind native build outputs to a single release, independent of OS zip metadata."""

import io
from pathlib import Path
import shutil
import sys
import zipfile

from portable import TARGETS, entry, sample_entries


def application(src):
    with zipfile.ZipFile(src) as z:
        names = z.namelist()
        if not names or len(set(names)) != len(names):
            raise ValueError("Invalid application archive")
        return {k: z.read(k) for k in names}


def check(source, dist):
    expected = application(dist / "repo-agency.pyz")
    sample = sample_entries(Path(__file__).resolve().parents[1])
    selected = []
    for target, (_, runtime_hash) in TARGETS.items():
        name = "repo-agency-" + target
        path = source / name / (name + ".zip")
        launch, body = entry(target)
        with zipfile.ZipFile(path) as z:
            if z.testzip() or len(z.namelist()) != len(set(z.namelist())):
                raise ValueError(f"Damaged or duplicated entries in {name}")
            app = application(io.BytesIO(z.read("Repo Agency/repo-agency.pyz")))
            guide = z.read("Repo Agency/README.txt").decode("utf-8")
            if app != expected or runtime_hash not in guide or target not in guide:
                raise ValueError(f"Unexpected application or runtime for {name}")
            for file, data in {**sample, launch: body}.items():
                if z.read("Repo Agency/" + file) != data:
                    raise ValueError(f"Mismatched {file} in {name}")
            selected.append(path)
    for path in selected:
        shutil.copyfile(path, dist / path.name)
        print("Verified native application and sample", path.name)


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
