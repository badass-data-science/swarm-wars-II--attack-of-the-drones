"""Swarm Wars II in Python: the simulation, Swarm Lab, analysis and Panda3D front end.

Ported from the browser game (JavaScript, removed after commit 3dd4889) and held bit-identical to it
until 2026-12-16, when its math and random numbers moved to NumPy; the golden outputs (tests/golden/ in
the repository) pin its results. Installed with pip, ``swarmwars-play`` starts the game and
``swarmwars-lab`` the Swarm Lab.
"""

# The distribution's version (pyproject.toml reads it from here).
__version__ = "0.0.4"
