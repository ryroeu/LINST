"""Desktop registration and activation are independent checks."""

import tempfile
import unittest
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from xml.etree import ElementTree as ET

from test_registry import FLATPAK

from linst.applications.desktop import SHARED, registrations
from linst.applications.launch import launch_argv
from linst.applications.launcher import publish
from linst.applications.registry import Conflict, open_registry


class DesktopTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.folder = root / "Applications"
        self.folder.mkdir(mode=0o700)
        self.db = stack.enter_context(open_registry(root / "test/db", create=True))
        self.row = self.db.record_install(**FLATPAK)

    def test_literal_names_and_shared_type(self):
        row = replace(self.row, launcher="A & B <2>.linstapp")
        xml, entry, mapping = registrations(
            [row], exact=True, executable="/usr/bin/true"
        )
        (glob,) = ET.fromstring(xml).findall(".//{*}glob")
        self.assertEqual(glob.get("pattern"), row.launcher)
        self.assertEqual(glob.get("case-sensitive"), "true")
        self.assertIn(mapping[row.install_id] + ";", entry)
        self.assertNotIn(row.launcher, entry)
        self.assertIn("Exec=/usr/bin/true %f\n", entry)
        xml, _, mapping = registrations([row], exact=False, executable="/usr/bin/true")
        self.assertEqual(mapping[row.install_id], SHARED)
        self.assertEqual(len(ET.fromstring(xml)), 0)

    def test_globs_and_case_collisions_fall_back(self):
        names = ["Circle", "cIRClE", "a[b]", "a?", "*.other", "a:b", "A\\B"]
        rows = [
            replace(self.row, launcher=x + ".linstapp", install_id=str(uuid4()))
            for x in names
        ]
        xml, _, mapping = registrations(rows, exact=True, executable="/usr/bin/true")
        self.assertEqual(len(ET.fromstring(xml)), 0)
        self.assertEqual(set(mapping.values()), {SHARED})

    def test_executable_is_fixed(self):
        for value in ("true", "/usr/bin/true %U", "/../x", "/usr/bin/test\nExec=bad"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                registrations([self.row], exact=True, executable=value)

    @patch("linst.applications.launch.command")
    def test_activation_rechecks_backend_and_marker(self, command):
        path = publish(self.folder, self.row, association_ready=lambda _: True)
        command.return_value = self.row.target
        self.assertEqual(
            launch_argv(self.db, self.folder, path),
            ["/usr/bin/flatpak", "run", "--user", self.row.target],
        )
        command.return_value = "app/org.example.Other/aarch64/stable"
        with self.assertRaises(Conflict):
            launch_argv(self.db, self.folder, path)

        def change(*args):
            path.write_text("{}")
            return self.row.target

        command.side_effect = change
        with self.assertRaises(ValueError):
            launch_argv(self.db, self.folder, path)

    @patch("linst.applications.launch.command")
    def test_reject_unsafe_record_before_backend_call(self, command):
        row = self.db.record_install(
            **(FLATPAK | {"launcher": "Other.linstapp", "target": "--command=other"})
        )
        path = publish(self.folder, row, association_ready=lambda _: True)
        with self.assertRaises(Conflict):
            launch_argv(self.db, self.folder, path)
        command.assert_not_called()

    def test_content_rules_are_independent_of_sorted_names(self):
        from linst.applications.launcher import encode

        rows = [
            self.row,
            replace(self.row, launcher="Other.linstapp", install_id=str(uuid4())),
        ]

        def render(records):
            return registrations(records, content=True, executable="/usr/bin/true")

        xml, desktop, types = render(rows)
        self.assertEqual(
            render([rows[1], replace(rows[0], launcher="Orbit [2026].linstapp")]),
            (xml, desktop, types),
        )
        for row in rows:
            self.assertNotIn(row.launcher.encode(), xml)
            self.assertIn(types[row.install_id] + ";", desktop)
            match = ET.fromstring(xml).find(
                f".//{{*}}mime-type[@type='{types[row.install_id]}']/{{*}}magic/{{*}}match"
            )
            self.assertEqual(
                match.get("value").encode() + b"\n", encode(row.install_id)
            )
        with self.assertRaises(ValueError):
            registrations(rows, exact=True, content=True, executable="/usr/bin/true")
