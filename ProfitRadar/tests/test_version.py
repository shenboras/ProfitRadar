import subprocess
import sys
import unittest

from profitradar import DISPLAY_VERSION


class VersionTests(unittest.TestCase):
    def test_entry_points(self) -> None:
        for module in ("profitradar", "profitradar.gui", "profitradar.pilot", "profitradar.license_cli"):
            with self.subTest(module=module):
                result = subprocess.run([sys.executable, "-m", module, "--version"],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), f"ProfitRadar {DISPLAY_VERSION}")
