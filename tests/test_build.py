import hashlib
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

from permit_data import ROOT


class BuildTest(unittest.TestCase):
    def test_offline_run_writes_valid_deterministic_artifacts(self):
        with TemporaryDirectory() as first, TemporaryDirectory() as second:
            builds = [Path(first), Path(second)]
            for output in builds:
                run([sys.executable, str(ROOT / 'build.py'), '--out', str(output)], check=True, capture_output=True)
            paths = {'metrics.json', 'state_changes.csv', 'dashboard.svg'}
            for directory in builds:
                self.assertEqual({p.name for p in directory.iterdir()}, paths)
            for name in paths:
                self.assertEqual(*(hashlib.sha256((b / name).read_bytes()).digest() for b in builds))
            dashboard = ElementTree.parse(builds[0] / 'dashboard.svg')
            texts = ' '.join(dashboard.getroot().itertext())
            self.assertIn('1,431,616', texts)
            self.assertIn('Florida', texts)
