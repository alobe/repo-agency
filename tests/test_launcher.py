"""Exercise the actual zipapp, with no access to any installed host skills."""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from urllib.request import ProxyHandler, build_opener

from repo_agency import __version__, launcher, project


class LauncherTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.source = root / "repo-agency.pyz"
        self.source.write_bytes(project.bundle())
        self.home, self.root = root / "temporary home", root / "业务 仓库"
        self.home.mkdir()
        self.root.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))

    def command(self, *args, program=None, cwd=None):
        return [sys.executable, "-I", "-S", str(program or self.source), *args], {
            "cwd": cwd or self.root,
            "env": self.env,
        }

    def call(self, *args, fail=False, **opts):
        argv, kwargs = self.command(*args, **opts)
        run = subprocess.run(argv, **kwargs, capture_output=True, timeout=20)
        self.assertEqual(run.returncode, 2 if fail else 0, run.stderr)
        if not fail:
            return json.loads(run.stdout)

    def test_personal_skill_works_in_another_project_without_download(self):
        for host in project.HOSTS:
            install = ["skill", "install", "--host", host]
            result = self.call(*install, "--dry-run", "--launch")
            self.assertFalse(result["installed"])
            self.assertFalse(list(self.home.iterdir()))
            self.assertFalse(list(self.root.iterdir()))
            target = self.home / Path(project.skill_path(host)).parent
            self.assertTrue(self.call(*install)["installed"])
            self.assertEqual(self.call(*install)["files"], [])
            status = self.call("skill", "status", "--host", host)
            self.assertEqual(status["version"], __version__)
            self.assertEqual(status["modified"], [])
            program = target / launcher.PROGRAM
            text = (target / "SKILL.md").read_text(encoding="utf8")
            self.assertIn(project.digest(program.read_bytes()), text)
            self.assertIn(Path(project.skill_path(host)).parent.as_posix(), text)
            self.assertFalse(self.call("workbench", "status", program=program)["running"])
            self.assertFalse(self.call("skill", "remove", "--host", host)["installed"])
            self.assertFalse(target.exists())
            self.assertFalse(list(self.root.iterdir()))
            # Test the next host against a fresh home.
            self.home = self.home / host
            self.home.mkdir()
            self.env.update(HOME=str(self.home), USERPROFILE=str(self.home))

    def test_personal_install_refuses_modified_or_unmanaged_files(self):
        host = ["--host", "claude"]
        self.call("skill", "install", *host)
        skill = self.home / project.skill_path("claude")
        skill.write_bytes(b"mine")
        self.assertEqual(self.call("skill", "status", *host)["modified"], ["SKILL.md"])
        self.call("skill", "install", *host, "--upgrade", fail=True)
        self.call("skill", "remove", *host, fail=True)
        (skill.parent / launcher.RECEIPT).unlink()
        self.call("skill", "install", *host, "--upgrade", fail=True)
        self.assertEqual(skill.read_bytes(), b"mine")

    @unittest.skipIf(os.name == "nt", "symlink permissions vary")
    def test_refuses_symlink(self):
        (self.home / ".agents").symlink_to(self.root, target_is_directory=True)
        self.call("skill", "install", "--host", "codex", fail=True)
        self.assertFalse(list(self.root.iterdir()))

    def test_install_and_launch_reuse_stop_and_relaunch(self):
        self.addCleanup(self.call, "workbench", "stop")
        first = self.call("skill", "install", "--host", "codex", "--launch", "--no-open")
        self.assertTrue(first["workbench"]["initialized"])
        self.assertEqual(project.read(self.root, project.MANIFEST)["hosts"], [])
        url = first["url"]
        self.assertRegex(url, r"^http://127\.0\.0\.1:\d+$")
        # A first-use installer usually lives in a temporary download directory.
        download = self.source
        self.source = self.root / ".agency/agency.pyz"
        download.unlink()
        with build_opener(ProxyHandler({})).open(url, timeout=5) as response:
            self.assertEqual(response.status, 200)
        program = Path(first["path"]) / launcher.PROGRAM
        nested = self.root / "src"
        nested.mkdir()
        with project.lock(self.root):
            again = self.call("workbench", "open", "--no-open", cwd=nested, program=program)
            self.assertTrue(again["reused"])
            self.assertEqual(again["url"], url)
            self.assertEqual(self.call("workbench", "status")["url"], url)
        self.assertFalse(self.call("workbench", "stop")["running"])
        self.assertFalse(self.call("workbench", "stop")["running"])
        project.write(self.root, launcher.STATE, b'{"port":1,"version":"stale","pid":1}')
        self.assertFalse(self.call("workbench", "status")["running"])
        self.assertFalse(self.call("workbench", "--no-open", program=program)["reused"])

    def test_no_writes_on_invalid_port_or_idle_status(self):
        self.call("workbench", "--port", "-1", fail=True)
        self.assertFalse(self.call("workbench", "status")["running"])
        self.assertFalse(self.call("workbench", "stop")["running"])
        self.assertFalse(list(self.root.iterdir()))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen()
            self.call("workbench", "--no-open", "--port", str(sock.getsockname()[1]), fail=True)
            self.assertFalse(self.call("workbench", "status")["running"])

    def test_foreground_and_chat_share_one_workbench(self):
        argv, opts = self.command("ui", "--no-open")
        with subprocess.Popen(argv, **opts, stdout=subprocess.PIPE) as foreground:
            try:
                url = foreground.stdout.readline().split()[-1].decode()
                again = self.call("workbench", "--no-open")
                self.assertTrue(again["reused"])
                self.assertEqual(again["url"], url)
                out = subprocess.run(argv, **opts, capture_output=True, timeout=8, check=True)
                self.assertIn(url.encode(), out.stdout)
                self.assertFalse(self.call("workbench", "stop")["running"])
                self.assertEqual(foreground.wait(timeout=5), 0)
            finally:
                if foreground.poll() is None:
                    foreground.terminate()
                self.call("workbench", "stop")
