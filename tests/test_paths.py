"""Test where the package writes files (swarmwars/paths.py): a checkout's .smoke/, or XDG directories."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from swarmwars import paths

REPO = Path(__file__).resolve().parents[1]


class TestPaths(unittest.TestCase):
    """The checkout and installed cases."""

    def test_checkout(self) -> None:
        """Run from the repository, files go to its .smoke/ and the game starts through scripts/play_py.sh."""
        self.assertEqual(paths.checkout(), REPO)
        self.assertEqual(paths.data_dir(), REPO / ".smoke")
        self.assertEqual(paths.cache_dir(), REPO / ".smoke")
        self.assertEqual(paths.play_command(), [str(REPO / "scripts" / "play_py.sh")])

    def test_installed(self) -> None:
        """Installed (no pyproject.toml above the package), files go to the XDG directories."""
        with tempfile.TemporaryDirectory() as site:
            env = {"XDG_DATA_HOME": f"{site}/data", "XDG_CACHE_HOME": ""}
            with mock.patch.object(paths, "_ABOVE", Path(site)), mock.patch.dict(os.environ, env):
                self.assertIsNone(paths.checkout())
                self.assertEqual(paths.data_dir(), Path(site) / "data" / "swarm-wars-ii")
                self.assertEqual(paths.cache_dir(), Path.home() / ".cache" / "swarm-wars-ii")
                self.assertEqual(paths.play_command(), ["swarmwars-play"])


if __name__ == "__main__":
    unittest.main()
