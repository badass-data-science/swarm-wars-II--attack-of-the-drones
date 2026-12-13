"""Return where the game and the Swarm Lab write files, in a source checkout or in a pip installation.

Run from a clone of the repository (src/swarmwars under a directory with pyproject.toml), working files go
to the repository's git-ignored .smoke/, as they always have: recordings in .smoke/replays, the rendered sound
cache in .smoke/sounds, and exports there when ~/Downloads does not exist. Installed with pip, the package
sits in site-packages, where nothing should be written, so the same files go to the user's XDG directories:
$XDG_DATA_HOME/swarm-wars-ii (default ~/.local/share/swarm-wars-ii) and $XDG_CACHE_HOME/swarm-wars-ii
(default ~/.cache/swarm-wars-ii). Settings ($XDG_CONFIG_HOME) and study sessions ($XDG_DATA_HOME/…/studies)
use the XDG directories in both cases.
"""

from __future__ import annotations

import os
from pathlib import Path

# The directory two levels above the package: the repository root in a source checkout (src/swarmwars).
_ABOVE = Path(__file__).resolve().parents[2]
APP = "swarm-wars-ii"


def checkout() -> Path | None:
    """Return the repository root if the package is running from a source checkout, else None."""
    if (_ABOVE / "pyproject.toml").is_file() and (_ABOVE / "src" / "swarmwars").is_dir():
        return _ABOVE
    return None


def _xdg(var: str, default: Path) -> Path:
    """Return $var/swarm-wars-ii, or default/swarm-wars-ii when $var is unset or empty."""
    return Path(os.environ.get(var) or default) / APP


def data_dir() -> Path:
    """Return the directory for files the user keeps: the checkout's .smoke/, or $XDG_DATA_HOME/…."""
    root = checkout()
    return root / ".smoke" if root else _xdg("XDG_DATA_HOME", Path.home() / ".local" / "share")


def cache_dir() -> Path:
    """Return the directory for files that can be rebuilt: the checkout's .smoke/, or $XDG_CACHE_HOME/…."""
    root = checkout()
    return root / ".smoke" if root else _xdg("XDG_CACHE_HOME", Path.home() / ".cache")


def downloads() -> Path:
    """Return where exports go: ~/Downloads if it exists (as a browser would), else data_dir()."""
    d = Path.home() / "Downloads"
    return d if d.is_dir() else data_dir()


def play_command() -> list[str]:
    """Return the command that starts the 3D front end: play_py.sh in a checkout, else swarmwars-play.

    Installed with pip, swarmwars-play is the console script pyproject.toml declares.
    """
    root = checkout()
    return [str(root / "scripts" / "play_py.sh")] if root else ["swarmwars-play"]
