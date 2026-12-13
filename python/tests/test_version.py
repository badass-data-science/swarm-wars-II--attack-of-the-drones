"""The simulation version fingerprint (research/version.py)."""

from __future__ import annotations

import unittest

from swarmwars.research.version import JS_FINAL, PKG, SIM_FILES, SIM_PACKAGES, from_golden, sim_version


class TestVersion(unittest.TestCase):
    """The fingerprint covers every simulation module and stands in for the browser's in golden outputs."""

    def test_covers_simulation_modules(self) -> None:
        """Every module of a simulation package is in SIM_FILES, and every listed file exists."""
        listed = set(SIM_FILES)
        missing = [
            str(f.relative_to(PKG))
            for pkg in SIM_PACKAGES
            for f in sorted((PKG / pkg).glob("*.py"))
            if f.name != "__init__.py" and str(f.relative_to(PKG)) not in listed
        ]
        self.assertEqual(missing, [], "add to SIM_FILES in research/version.py")
        self.assertEqual([f for f in SIM_FILES if not (PKG / f).is_file()], [])

    def test_id(self) -> None:
        """The id names the Python sources and the config, and replaces the browser's in golden text."""
        v = sim_version()
        self.assertRegex(v["id"], r"^py-[0-9a-f]{8}-cfg-[0-9a-f]{8}$")
        self.assertEqual(v["files"], len(SIM_FILES))
        self.assertEqual(from_golden(f'{{"simVersion":"{JS_FINAL}"}}'), f'{{"simVersion":"{v["id"]}"}}')


if __name__ == "__main__":
    unittest.main()
