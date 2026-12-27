"""Offline desktop kit checks. The release workflow exercises real signed-hash runtimes separately."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from tools import portable


class PortableTests(unittest.TestCase):
    def test_every_platform_uses_a_specific_bundled_interpreter(self):
        self.assertEqual(set(portable.TARGETS), {"windows-x64", "linux-x64", "macos-x64", "macos-arm64"})
        for target, (_, digest) in portable.TARGETS.items():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            name, data = portable.entry(target)
            self.assertIn(b"repo-agency.pyz", data)
            self.assertIn(b"desktop", data)
            self.assertIn(b"-I -B -S", data)
            self.assertIn(b"TCL_LIBRARY", data)
            self.assertIn(b"TK_LIBRARY", data)
            if name.endswith(".cmd"):
                self.assertIn(b"runtime\\pythonw.exe", data)
                self.assertIn(b"runtime\\python.exe", data)
                self.assertIn(b"\r\n", data)
            else:
                self.assertIn(b"runtime/bin/python3.13", data)
                self.assertIn(b'"$@"', data)

    def test_sample_uses_only_the_selected_source_and_rejects_incomplete_copies(self):
        with TemporaryDirectory() as tmp:
            tree = Path(tmp)
            # A previous release has no example at all. Never borrow a newer one.
            self.assertEqual(portable.sample_entries(tree, required=False), {})
            with self.assertRaisesRegex(ValueError, "example"):
                portable.sample_entries(tree)
            sample = tree / portable.SAMPLE
            shutil.copytree(portable.ROOT / portable.SAMPLE, sample)
            (sample / ".agency").mkdir()
            (sample / ".agency/session").write_text("private")
            (sample / "local.txt").write_text("sensitive")
            entries = portable.sample_entries(tree)
            self.assertEqual(set(entries), {portable.SAMPLE + "/" + f for f in portable.SAMPLE_FILES})
            self.assertIn("次日", entries[portable.SAMPLE + "/报价表.csv"].decode())
            (sample / "需求单.md").unlink()
            with self.assertRaisesRegex(ValueError, "需求单"):
                portable.sample_entries(tree, required=False)
            if os.name != "nt":
                (sample / "需求单.md").symlink_to("local.txt")
                with self.assertRaisesRegex(ValueError, "需求单"):
                    portable.sample_entries(tree)

    def test_extracted_sample_executes_both_rules_without_path_or_model_accounts(self):
        with TemporaryDirectory() as tmp:
            sample = Path(tmp) / "New folder" / portable.SAMPLE
            sample.mkdir(parents=True)
            for name, data in portable.sample_entries(portable.ROOT).items():
                (sample / Path(name).name).write_bytes(data)
            env = {
                k: v for k, v in os.environ.items() if k.upper() in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP")
            }
            env.update(PATH=str(sample / "no-system-python"), PYTHONUTF8="1")
            portable.check_sample(sys.executable, sample, env)
            self.assertEqual((sample / "policy.txt").read_text().strip(), "same_day")
            (sample / "index.html").write_text("stale")
            with self.assertRaises(subprocess.CalledProcessError):
                portable.check_sample(sys.executable, sample, env)

    def test_cache_or_download_corruption_fails_before_use(self):
        with TemporaryDirectory() as tmp, patch.object(portable, "urlopen") as fetch:
            path = Path(tmp) / "archive"
            expected = hashlib.sha256(b"correct").hexdigest()
            path.write_bytes(b"correct")
            self.assertEqual(portable.pinned(path, "unused", expected), path)
            path.write_bytes(b"incorrect")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                portable.pinned(path, "unused", expected)
            fetch.assert_not_called()
            path.unlink()
            bad = io.BytesIO(b"incorrect")
            bad.url = "https://example.invalid/"
            fetch.return_value = bad
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                portable.pinned(path, "unused", expected)
            self.assertFalse(path.exists())

    def test_zipped_macos_and_linux_launchers_remain_executable(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as kit:
            for name in ("../other", "/absolute", r"a\b", "a:b", "a//b", "a/../b", "\0"):
                with self.assertRaises(ValueError):
                    portable.add(kit, name, b"content")
            for target in ("macos-arm64", "linux-x64"):
                name, data = portable.entry(target)
                portable.add(kit, name, data, True)
                with self.assertRaises(ValueError):
                    portable.add(kit, name, data, True)
        with zipfile.ZipFile(stream) as kit:
            for item in kit.infolist():
                self.assertEqual(item.create_system, 3)
                self.assertEqual(item.external_attr >> 16, 0o100755)

    def test_runtime_links_are_never_extracted_and_missing_tk_prevents_build(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "runtime.tgz"
            with tarfile.open(source, "w:gz") as archive:
                link = tarfile.TarInfo("python/bin/evil")
                link.type = tarfile.SYMTYPE
                link.linkname = "../outside"
                archive.addfile(link)
                for name in (
                    "bin/python3.13",
                    "lib/tcl9.0/init.tcl",
                    "lib/tk9.0/tk.tcl",
                    "lib/python3.13/LICENSE.txt",
                ):
                    archive.addfile(tarfile.TarInfo("python/" + name))
            with zipfile.ZipFile(io.BytesIO(), "w") as kit:
                with self.assertRaisesRegex(ValueError, "Tk"):
                    portable.add_runtime(kit, source, "linux-x64")
                self.assertNotIn("Repo Agency/runtime/bin/evil", kit.namelist())
                self.assertEqual(
                    kit.getinfo("Repo Agency/runtime/bin/python3.13").external_attr >> 16, 0o100755
                )
                with self.assertRaisesRegex(ValueError, "license"):
                    portable.add_notices(kit, source)

    def test_wrong_architecture_never_counts_as_native_smoke(self):
        with patch.object(portable, "native_target", return_value="macos-arm64"):
            with self.assertRaisesRegex(ValueError, "architecture"):
                portable.smoke("macos-x64", Path("absent.zip"), "none")
