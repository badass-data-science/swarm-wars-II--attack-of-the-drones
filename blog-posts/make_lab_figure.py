"""Draw blog-posts/images/10-swarm-lab.png: the Swarm Lab's overview figure for a six-seed demonstration run.

Usage: PYTHONPATH=src python3 blog-posts/make_lab_figure.py [OUT.png]
"""

import sys
from pathlib import Path

from swarmwars import analysis, plots
from swarmwars.lab import Lab

QUERY = "drones=12&orders=defend,screen&seeds=6&raiders=2&locusts=32"

if __name__ == "__main__":  # the lab starts worker processes
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "images" / "10-swarm-lab.png"
    lab = Lab(QUERY)
    lab.run()
    df = analysis.trials_frame(lab.trials)
    print(analysis.rates(df, "win"), analysis.compare(df, "leaderDamage"), sep="\n")
    plots.save(plots.lab_figure(df), out.with_suffix(""), formats=("png",), dpi=220)
