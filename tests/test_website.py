"""Verify the buildless site remains portable alongside the project."""

from html.parser import HTMLParser
from pathlib import Path
from unittest import TestCase
from xml.etree import ElementTree

from repo_agency import __version__


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = []
        self.resources = []
        self.controls = []

    def handle_starttag(self, tag, attrs):
        node = dict(attrs)
        if "id" in node:
            self.ids.append(node["id"])
        if "aria-controls" in node:
            self.controls.extend(node["aria-controls"].split())
        if tag == "a":
            self.links.append(node["href"])
        if tag in {"script", "img", "link"}:
            self.resources.append(node.get("src") or node["href"])


class Website(TestCase):
    def test_site_assets_and_public_links(self):
        root = Path(__file__).resolve().parents[1]
        site = root / "website"
        markup = Markup()
        document = (site / "index.html").read_text(encoding="utf-8")
        markup.feed(document)
        self.assertIn("v" + __version__, document)
        self.assertEqual(len(markup.ids), len(set(markup.ids)))
        self.assertIn(
            "https://github.com/alobe/repo-agency/releases/latest/download/repo-agency.pyz", markup.links
        )
        for control in markup.controls:
            self.assertIn(control, markup.ids)
        for link in markup.links:
            if link.startswith("#"):
                self.assertIn(link[1:], markup.ids)
            else:
                self.assertTrue(link.startswith("https://"), link)
                for marker in ("/blob/main/", "/tree/main/"):
                    if marker in link:
                        self.assertTrue((root / link.split(marker)[1]).exists(), link)
        for resource in markup.resources:
            self.assertTrue(resource.startswith("./"), resource)
            self.assertTrue((site / resource).is_file(), resource)
            if resource.endswith(".svg"):
                ElementTree.parse(site / resource)
