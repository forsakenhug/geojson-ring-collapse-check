import argparse
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import sys

OTHER = {"Point", "MultiPoint", "LineString", "MultiLineString"}


def array(value, path, nonempty=False):
    if not isinstance(value, list) or (nonempty and not value):
        raise ValueError(f"{path}: expected an array" + (" with entries" if nonempty else ""))
    return value


def rings(node, path="$"):
    if not isinstance(node, dict):
        raise ValueError(f"{path}: expected a GeoJSON object")
    kind = node.get("type")
    if kind == "FeatureCollection" or kind == "GeometryCollection":
        name = "features" if kind == "FeatureCollection" else "geometries"
        for i, item in enumerate(array(node.get(name), f"{path}.{name}")):
            yield from rings(item, f"{path}.{name}[{i}]")
    elif kind == "Feature":
        if "geometry" not in node:
            raise ValueError(f"{path}: missing geometry")
        if node["geometry"] is not None:
            yield from rings(node["geometry"], f"{path}.geometry")
    elif kind in ("Polygon", "MultiPolygon"):
        coord_path = f"{path}.coordinates"
        coords = array(node.get("coordinates"), coord_path, nonempty=True)
        polygons = [coords] if kind == "Polygon" else coords
        for p, polygon in enumerate(polygons):
            prefix = f"{coord_path}[{p}]" if kind == "MultiPolygon" else coord_path
            for i, ring in enumerate(array(polygon, prefix, nonempty=True)):
                yield f"{prefix}[{i}]", ring
    elif not isinstance(kind, str) or kind not in OTHER:
        raise ValueError(f"{path}: unsupported GeoJSON type")


def issue(ring, path):
    positions = []
    for item in array(ring, path):
        position = array(item, path)
        if len(position) < 2 or not all(isinstance(n, Decimal) and n.is_finite() for n in position[:2]):
            raise ValueError(f"{path}: expected finite numeric XY coordinates")
        if any(len(n.as_tuple().digits) > 100 or abs(n.as_tuple().exponent) > 200 for n in position[:2]):
            raise ValueError(f"{path}: unsupported coordinate precision")
        positions.append(tuple(Fraction(n) for n in position[:2]))
    if len(positions) < 4 or positions[0] != positions[-1]:
        return "not_closed_or_short"
    if len(set(positions[:-1])) < 3:
        return "fewer_than_three_distinct_vertices"
    area_twice = sum(x1 * y2 - x2 * y1
                     for (x1, y1), (x2, y2) in zip(positions, positions[1:]))
    return "zero_signed_area" if area_twice == 0 else None


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), parse_int=Decimal, parse_float=Decimal)


def main():
    cli = argparse.ArgumentParser(description="Find polygon rings that degenerate between two GeoJSON snapshots.")
    cli.add_argument("before", type=Path)
    cli.add_argument("after", type=Path)
    args = cli.parse_args()
    try:
        before = {key: issue(value, key) for key, value in rings(load(args.before))}
        after = {key: issue(value, key) for key, value in rings(load(args.after))}
        if not before:
            raise ValueError("baseline contains no polygon rings")
    except (OSError, ValueError, RecursionError) as error:
        print(error, file=sys.stderr)
        return 2
    changes = []
    for key, old in before.items():
        if key not in after:
            changes.append({"ring": key, "reason": "missing_ring"})
        elif old is None and after[key] is not None:
            changes.append({"ring": key, "reason": after[key]})
    for key in sorted(after.keys() - before.keys()):
        changes.append({"ring": key, "reason": "unexpected_ring"})
    report = {"baseline_count": len(before), "output_count": len(after), "changes": changes,
              "baseline_problems": [{"ring": key, "reason": old} for key, old in before.items() if old]}
    print(json.dumps(report, indent=2))
    return 1 if changes else (2 if report["baseline_problems"] else 0)


if __name__ == "__main__":
    sys.exit(main())
