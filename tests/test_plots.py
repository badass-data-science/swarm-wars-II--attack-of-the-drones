"""Publication figures (swarmwars.plots) and the lab notebook's tables and exports (swarmwars.lab_ui)."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

HAVE_MPL = importlib.util.find_spec("matplotlib") is not None


@unittest.skipUnless(HAVE_MPL, "matplotlib not installed (pip install -e '.[analysis]')")
class TestPlots(unittest.TestCase):
    """Figures are print-ready: embedded TrueType fonts in vector files, 600 dpi rasters, journal widths."""

    lab: Any = None
    sweep: Any = None

    @classmethod
    def setUpClass(cls) -> None:
        """Run one small lab with a sweep and one without (shared by the tests)."""
        import matplotlib

        matplotlib.use("Agg")
        from swarmwars.lab import Lab

        cls.lab = Lab("drones=0,4&orders=defend,screen&seeds=3&raiders=3&maxTime=30", jobs=1)
        cls.lab.run()
        cls.sweep = Lab(
            "drones=0,4&orders=defend&seeds=3&raiders=3&maxTime=30&sweepParam=droneG&sweepValues=8,16", jobs=1
        )
        cls.sweep.run()

    def test_print_files(self) -> None:
        """PDF has TrueType (Type 42) fonts embedded and no Type 3; PNG is 600 dpi at double-column width."""
        from PIL import Image

        from swarmwars import plots

        fig = plots.lab_figure(self.lab.frame())
        self.assertAlmostEqual(fig.get_figwidth(), plots.DOUBLE)
        with tempfile.TemporaryDirectory() as d:
            files = plots.save(fig, Path(d) / "overview", ("pdf", "png", "svg", "tiff"))
            pdf = files[0].read_bytes()
            self.assertIn(b"/FontFile2", pdf)
            self.assertNotIn(b"/Type3", pdf)
            with Image.open(files[1]) as im:
                self.assertAlmostEqual(im.info["dpi"][0], 600, places=0)
                self.assertLessEqual(abs(im.size[0] / 600 * 25.4 - 183), 3)  # tight bbox trims a little
            self.assertIn(b"<text", files[2].read_bytes())  # SVG text stays text
            self.assertTrue(files[3].stat().st_size > 0)

    def test_every_plot(self) -> None:
        """Each plot draws from the trials frame; colours follow the condition, the baseline is grey."""
        from swarmwars import plots

        df = self.lab.frame()
        cols = plots.colors(df)
        self.assertEqual(cols["0 drones"], plots.BASELINE)
        self.assertEqual(list(cols.values())[1:], plots.PALETTE[:2])
        for fig in (
            plots.plot_rates(df),
            plots.plot_rates(df, "loss"),
            plots.plot_paired(df, "leaderDamage"),
            plots.plot_paired(df, "time", interval="boot"),
            plots.plot_distribution(df, "time"),
        ):
            self.assertAlmostEqual(fig.get_figwidth(), plots.SINGLE)
        sw = self.sweep.frame()
        fig = plots.lab_figure(sw, "droneG", "drone G-limit (g)")
        ax = fig.axes[2]  # paired differences at each sweep value
        self.assertEqual([t.get_text() for t in ax.get_xticklabels()], ["8", "16"])
        self.assertEqual(len(ax.get_lines()), 2)  # zero line + one condition

    def test_tables_and_exports(self) -> None:
        """The notebook's tables and CSV/JSON exports match the lab page's layout."""
        from swarmwars.lab_ui import CSV_COLUMNS, paired_table, results_table, trials_csv, trials_json

        out = self.lab.out
        t = results_table(self.lab, out)
        self.assertEqual(len(t), 3)  # 0 drones, 4 defend, 4 screen
        self.assertEqual(list(t.columns[:4]), ["drones", "order", "comms", "n"])
        self.assertEqual(t.iloc[0]["order"], "—")
        p = paired_table(out)
        self.assertEqual(len(p), 2)
        self.assertEqual(p.iloc[0]["condition"], "4 drones defend/ideal")
        lines = trials_csv(self.lab).split("\n")
        self.assertEqual(lines[0].split(","), CSV_COLUMNS)
        self.assertEqual(len(lines), 1 + 9)
        self.assertTrue(all(len(x.split(",")) == len(CSV_COLUMNS) for x in lines))
        j = json.loads(trials_json(self.lab))
        self.assertEqual(len(j["trials"]), 9)
        self.assertEqual(j["design"]["drones"], [0, 4])


if __name__ == "__main__":
    unittest.main()
