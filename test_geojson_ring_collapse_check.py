import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).with_name("geojson_ring_collapse_check.py")
OUTER = [[0,0],[3,0],[3,3],[0,3],[0,0]]
HOLE = [[1,1],[1.00004,1.000004],[1.000003,1.000002],[1,1]]
COLLAPSED = [[1,1],[1.00004,1],[1,1],[1,1]]


def polygon(*rings):
    return {"type":"Polygon","coordinates":rings}


class CollapseTests(unittest.TestCase):
    def call(self, before, after, code):
        with tempfile.TemporaryDirectory() as root:
            a = Path(root) / "before.json"
            b = Path(root) / "after.json"
            a.write_text(json.dumps(before), encoding="utf-8")
            b.write_text(json.dumps(after), encoding="utf-8")
            exit = subprocess.run([sys.executable, "-B", str(CLI), str(a), str(b)],
                                  text=True, capture_output=True, check=False)
        self.assertEqual(exit.returncode, code, exit.stderr)
        return json.loads(exit.stdout) if exit.stdout else exit.stderr

    def test_hole_collapses_without_shortening_coordinate_array(self):
        report = self.call(polygon(OUTER, HOLE), polygon(OUTER, COLLAPSED), 1)
        self.assertEqual(report["changes"], [
            {"ring":"$.coordinates[1]", "reason":"fewer_than_three_distinct_vertices"}])

    def test_collinear_four_distinct_points(self):
        self.assertEqual(self.call(polygon(OUTER), polygon([[0,0],[1,1],[2,2],[3,3],[0,0]]), 1)
                         ["changes"][0]["reason"], "zero_signed_area")

    def test_reversed_ring_preserves_area_magnitude(self):
        self.call(polygon(OUTER), polygon(OUTER[::-1]), 0)

    def test_unclosed_polygon(self):
        self.assertEqual(self.call(polygon(OUTER), polygon(OUTER[:-1]), 1)["changes"][0]["reason"],
                         "not_closed_or_short")

    def test_hole_removed(self):
        self.assertEqual(self.call(polygon(OUTER, HOLE), polygon(OUTER), 1)["changes"][0]["reason"],
                         "missing_ring")

    def test_multipolygon_path(self):
        def wrap(rings):
            return {"type":"FeatureCollection","features":[{"type":"Feature","geometry":{
                "type":"MultiPolygon","coordinates":[rings]}}]}
        report = self.call(wrap([OUTER, HOLE]), wrap([OUTER, COLLAPSED]), 1)
        self.assertEqual(report["changes"][0]["ring"], "$.features[0].geometry.coordinates[0][1]")

    def test_preexisting_issue_is_not_a_passing_baseline(self):
        report = self.call(polygon(COLLAPSED), polygon(COLLAPSED), 2)
        self.assertEqual(report["changes"], [])
        self.assertEqual(len(report["baseline_problems"]), 1)

    def test_no_polygon_and_invalid_xy(self):
        point = {"type":"Point","coordinates":[0,0]}
        self.assertIn("no polygon rings", self.call(point, point, 2))
        self.assertIn("numeric XY", self.call(polygon(OUTER), polygon([[False,0]]), 2))
