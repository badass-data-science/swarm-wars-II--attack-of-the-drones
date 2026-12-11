"""The windowed front end (Panda3D): the game rendered from the Python simulation.

The simulation (swarmwars.game) knows nothing about rendering. This package reads its state each frame and draws
it; pilot input reaches the simulation only through `Game.input` and `Game.act`, as in the browser, so every
run is recorded and replays exactly. Coordinates are converted at the boundary (coords.py).
"""
