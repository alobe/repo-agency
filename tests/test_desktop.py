"""Exercise the desktop launch kit on machines without a graphic display."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from repo_agency import cli, desktop, launcher, project
from tools import build_desktop


class DesktopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.home, self.root = base / "home", base / "本地 Project"
        self.home.mkdir()
        self.root.mkdir()

    def test_gui_command_does_not_initialize_current_directory(self):
        with patch.object(desktop, "main", return_value=0) as show:
            self.assertEqual(cli.main(["-C", str(self.root), "desktop"]), 0)
            show.assert_called_once_with()
        self.assertFalse(list(self.root.iterdir()))

    def test_first_install_requires_explicit_selection_and_uses_git_root(self):
        (self.root / ".git").mkdir()
        folder = self.root / "nested"
        folder.mkdir()
        self.assertEqual(desktop.target(folder), (self.root, True))
        with self.assertRaises(ValueError):
            desktop.manage(self.home, self.root, "open")
        with self.assertRaises(ValueError):
            desktop.manage(self.home, folder, "open", install=True)
        self.assertFalse((self.root / ".agency").exists())
        self.assertFalse((folder / ".agency").exists())
        with patch("pathlib.Path.home", return_value=self.home), self.assertRaises(ValueError):
            desktop.target(self.home)
        with self.assertRaises(ValueError):
            desktop.target(Path(self.root.anchor))

    def test_recent_items_are_limited_deduplicated_and_removable(self):
        paths = [self.root / str(i) for i in range(desktop.MAX_PROJECTS + 1)]
        for entry in [*paths, paths[1]]:
            desktop.remember(self.home, entry)
        self.assertEqual(desktop.recent(self.home), [paths[1], *reversed(paths[2:])])
        desktop.remember(self.home, paths[1], remove=True)
        self.assertEqual(desktop.recent(self.home), list(reversed(paths[2:])))
        bad = b'["../../not-a-valid-project"]'
        project.write(self.home, desktop.RECENT, bad)
        with self.assertRaises(ValueError):
            desktop.remember(self.home, self.root)
        self.assertEqual((self.home / desktop.RECENT).read_bytes(), bad)

    @unittest.skipIf(os.name == "nt", "symlink creation requires privileges on Windows")
    def test_symlinks_are_not_followed_from_recents_or_home(self):
        project.install(self.root, [])
        linked = self.root.parent / "formerly a project"
        linked.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            desktop.manage(self.home, linked, "open")
        (self.home / ".repo-agency").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            desktop.remember(self.home, self.root)
        self.assertFalse((self.root / "projects.json").exists())

    def test_open_reuse_remove_and_stop(self):
        self.addCleanup(launcher.workbench, self.root, "stop", 0, True)
        with patch.object(launcher, "_browse") as browser:
            first = desktop.manage(self.home, self.root, "open", install=True)
            self.assertEqual(desktop.target(self.root), (self.root, False))
            again = desktop.manage(self.home, self.root, "open")
            self.assertTrue(again["reused"])
            self.assertEqual(first["url"], again["url"])
            self.assertEqual(browser.call_count, 2)
        self.assertEqual(desktop.recent(self.home), [self.root])
        self.assertEqual(project.read(self.root, project.MANIFEST)["hosts"], [])
        project.write(self.root, desktop.iteration.ACTIVE, project.encode({"schema": 1, "request": "a\nb"}))
        project.write(
            self.root,
            desktop.backlog.STORE,
            project.encode(
                {
                    "schema": 1,
                    "limit": 3,
                    "items": [{"status": tag} for tag in ("queued", "merged", "queued")],
                }
            ),
        )
        with patch("subprocess.Popen", side_effect=AssertionError("must not run project code")):
            info = desktop.describe(self.root)
        self.assertIn("a b", info["request"])
        self.assertEqual(info["queued"], 2)
        desktop.remember(self.home, self.root, remove=True)
        self.assertTrue(desktop.describe(self.root)["running"])
        self.assertFalse(desktop.manage(self.home, self.root, "stop")["running"])
        self.assertEqual(desktop.recent(self.home), [])
        self.assertTrue((self.root / desktop.iteration.ACTIVE).is_file())

    def _version(self, version):
        manifest = project.read(self.root, project.MANIFEST)
        manifest["version"] = version
        project.write(self.root, project.MANIFEST, project.encode(manifest))

    def test_upgrade_requires_exact_confirmation_and_preserves_user_files(self):
        self.addCleanup(launcher.workbench, self.root, "stop", 0, True)
        project.install(self.root, ["codex"])
        self._version("2.4.0")
        config = project.read(self.root, project.CONFIG)
        config["rules"] = []
        project.write(self.root, project.CONFIG, project.encode(config))
        self.assertEqual(desktop._open_state(self.root), ("2.4.0", False))
        with patch.object(launcher, "_browse") as browser:
            for consent in (None, "2.3.0"):
                with self.assertRaises(ValueError):
                    desktop.manage(self.home, self.root, "open", upgrade_from=consent)
            self.assertEqual(project.read(self.root, project.MANIFEST)["version"], "2.4.0")
            browser.assert_not_called()
            self.assertFalse(desktop.recent(self.home))
            result = desktop.manage(self.home, self.root, "open", upgrade_from="2.4.0")
            browser.assert_called_once_with(result["url"])
        self.assertEqual(result["project_version"], desktop.__version__)
        self.assertEqual(result["version"], desktop.__version__)
        self.assertEqual(project.read(self.root, project.MANIFEST)["hosts"], ["codex"])
        self.assertEqual(project.read(self.root, project.CONFIG), config)

    def test_block_downgrade_running_server_and_modified_files(self):
        project.install(self.root, [])
        with patch.object(launcher, "_browse") as browser:
            for version in ("3.10.0", "9999.0.0", "unknown", None):
                self._version(version)
                with self.assertRaises(ValueError):
                    desktop.manage(self.home, self.root, "open", upgrade_from=version)
                self.assertEqual(project.read(self.root, project.MANIFEST)["version"], version)
            self._version("2.4.0")
            with patch.object(
                launcher, "_running", return_value={"version": "2.4.0", "url": "http://127.0.0.1:1234"}
            ):
                self.assertEqual(desktop._open_state(self.root), ("2.4.0", True))
                with self.assertRaisesRegex(ValueError, "停止"):
                    desktop.manage(self.home, self.root, "open", upgrade_from="2.4.0")
            project.write(self.root, ".agency/agency.pyz", b"custom")
            with self.assertRaisesRegex(ValueError, "保留已有文件"):
                desktop.manage(self.home, self.root, "open", upgrade_from="2.4.0")
            self.assertEqual((self.root / ".agency/agency.pyz").read_bytes(), b"custom")
            self.assertEqual(project.read(self.root, project.MANIFEST)["version"], "2.4.0")
            browser.assert_not_called()

    def test_bundle_reproducible_with_executable_posix_launchers(self):
        path = self.home / "desktop.zip"
        build_desktop.build(path)
        before = path.read_bytes()
        build_desktop.build(path)
        self.assertEqual(before, path.read_bytes())
        with zipfile.ZipFile(path) as bundle:
            self.assertIsNone(bundle.testzip())
            self.assertEqual(bundle.read("Repo Agency/repo-agency.pyz"), project.bundle())
            compile(bundle.read("Repo Agency/Repo Agency.pyw"), "Repo Agency.pyw", "exec")
            for script in ("repo-agency.sh", "Repo Agency.command"):
                member = bundle.getinfo("Repo Agency/" + script)
                self.assertEqual(member.external_attr >> 16, 0o100755)
                if os.name == "posix":
                    subprocess.run(["sh", "-n"], input=bundle.read(member), check=True)
            app = bundle.extract("Repo Agency/repo-agency.pyz", self.home)
            self.assertIn("examples/subscription", bundle.read("Repo Agency/README.txt").decode())
            for entry in bundle.namelist():
                if entry.startswith("Repo Agency/examples/subscription/"):
                    bundle.extract(entry, self.home)
        sample = Path(app).parent / "examples/subscription"
        self.assertEqual(desktop.target(sample), (sample.resolve(), True))
        subprocess.run(
            [sys.executable, "-E", "-S", "-B", "-X", "utf8", "verify.py"], cwd=sample, check=True
        )
        self.assertTrue((sample / "需求单.md").is_file())
        self.assertTrue((sample / "报价表.csv").is_file())
        result = subprocess.check_output([sys.executable, "-I", "-S", app, "--help"])
        self.assertIn(b"desktop", result)
        self.assertEqual(list(self.root.iterdir()), [])
