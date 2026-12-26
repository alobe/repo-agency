"""End-to-end handoff boundaries. The browser never sends a command or starts an executor."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from repo_agency import dashboard, iteration, project, relay
from tests.test_workflow import ProjectCase


class HandoffTests(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")

    def test_handoff_to_existing_implementation_binds_real_author(self):
        data = dict(
            request="复核源文件",
            criteria=["x 等于 1"],
            paths=["source.py"],
            existing={"by": "owner", "note": "source.py 提供 x"},
        )
        preview = dashboard.work_request(self.root, dict(action="preview", **data))
        self.assertFalse(preview["tasks"])
        self.assertFalse((self.root / iteration.ACTIVE).exists())
        with self.assertRaises(ValueError):
            dashboard.work_request(
                self.root,
                dict(
                    data,
                    action="create",
                    preview=preview["preview"],
                    existing={"by": "other", "note": "source.py 提供 x"},
                ),
            )
        with patch("repo_agency.runtimes.run") as run:
            dashboard.work_request(self.root, dict(action="create", preview=preview["preview"], **data))
            run.assert_not_called()
        status = self.call("status")
        self.assertTrue(status["existing"] and status["delivery"]["enabled"])
        self.assertEqual(status["phase"], "review")
        self.call(
            "record",
            next(iter(status["reviews"])),
            "--at",
            status["candidate"],
            "--by",
            "owner",
            "--note",
            "checked code",
            code=2,
        )
        self.assertEqual(self.path.read_text(), "x = 1")

    def test_one_shot_receiver_returns_only_versioned_reference(self):
        self.call("start", "private123", "--accept", "当前页面")
        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(relay.receive, self.root, "codex", 10)
            for _ in range(100):
                if relay.waiting(self.root):
                    break
                time.sleep(0.02)
            model = dashboard.model(self.root, live=True)
            slot = model["receiver"]
            self.assertEqual(slot["host"], "codex")
            self.assertIsNone(dashboard.model(self.root)["receiver"])
            with self.assertRaises(ValueError):
                relay.receive(self.root, "agent", 1)
            current = model["current"]
            with project.lock(self.root):
                for receiver, candidate, revision in (
                    ("old", current["summary"]["candidate"], current["ticket"]),
                    (slot["id"], "wrong", current["ticket"]),
                    (slot["id"], current["summary"]["candidate"], "old"),
                ):
                    with self.assertRaises(ValueError):
                        relay.send(self.root, receiver, candidate, revision)
                relay.send(self.root, slot["id"], current["summary"]["candidate"], current["ticket"])
                self.assertIsNone(relay.waiting(self.root))
            result = job.result(timeout=12)
            self.assertTrue(result["received"])
            self.assertEqual(result["candidate"], current["summary"]["candidate"])
            self.assertNotIn("private123", json.dumps(result))
        self.assertFalse(project.safe(self.root, relay.SLOT).exists())
        self.assertEqual(self.call("status")["phase"], "build")

    def test_receiver_expires_without_mutating_project(self):
        self.assertFalse(self.call("receive", "--timeout", "1")["received"])
        self.assertFalse(project.safe(self.root, relay.SLOT).exists())
        self.assertFalse(project.safe(self.root, iteration.ACTIVE).exists())
        self.call("receive", "--timeout", "901", code=2)

    def test_customer_page_is_inert_and_offline(self):
        payload = {"title": "</script><em>冒用</em>", "items": []}
        page = dashboard.customer_page(payload)
        self.assertNotIn(payload["title"], page)
        self.assertIn(r"\u003c/script>", page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("X-Agency-Token", page)
        self.assertNotIn("fetch(", page)
        self.assertNotIn("__CUSTOMER_PACKET__", page)
