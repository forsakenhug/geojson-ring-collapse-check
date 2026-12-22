# GeoJSON Ring Collapse Check

Compare original and generated GeoJSON before replacing a polygon dataset.
A rounded ring may still contain four coordinate pairs while having only two
distinct vertices. That is a structural regression even though its shape
passes a simple array-length check.

    python geojson_ring_collapse_check.py original.geojson rounded.geojson
    python -B -m unittest -v

The checker reports ring paths that disappeared, appeared, stopped closing,
have fewer than three distinct XY vertices, or now have zero signed area.
It reads actual output coordinates and does not implement a rounding policy.
Pairing uses array positions, so keep feature, polygon, and hole order fixed.
Nonpolygon geometries are ignored. No rewrite or third-party dependency.

Exit 0 means basic ring checks pass, 1 identifies changed ring structure, and
2 means invalid input or a problematic baseline. This is not a replacement
for a topology validator: self-intersections with nonzero signed area, hole
containment, and antimeridian geometry need a separate check.

Synthetic fixtures cover the collapsed-hole class from
[Name Suggestion Index #13479](https://github.com/osmlab/name-suggestion-index/issues/13479).
