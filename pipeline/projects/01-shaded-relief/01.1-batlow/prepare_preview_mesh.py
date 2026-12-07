"""Run in QGIS Python: prepare_preview_mesh(working_directory).

Sample the validated 2 m export at 10 m grid vertices for the first Blender preview.
Requires NumPy, SciPy and GDAL. Source cell-centre samples are bilinearly interpolated;
the half-cell perimeter uses the nearest available elevation, without extending coverage.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from osgeo import gdal
from scipy.ndimage import map_coordinates


def prepare_preview_mesh(working_directory):
    directory = Path(working_directory)
    export = directory / "derived" / "blender-10km-2m"
    output = export / "preview-mesh-10m"
    if output.exists():
        raise FileExistsError(output)
    report = json.loads((export / "export.json").read_text(encoding="utf-8"))
    terrain = export / "terrain.tif"
    digest = hashlib.sha256(terrain.read_bytes()).hexdigest()
    assert digest == report["terrain_sha256"]
    source = gdal.Open(str(terrain))
    values = source.ReadAsArray()
    assert np.isfinite(values).all() and not (values == -9999).any()
    west, south, east, north = report["terrain_bbox"]
    step = 10
    columns = round((east - west) / step) + 1
    rows = round((north - south) / step) + 1
    # Coordinates are pixel-centre indices, with rows running north to south.
    x = np.linspace(-0.5, source.RasterXSize - 0.5, columns)
    y = np.linspace(-0.5, source.RasterYSize - 0.5, rows)
    yy, xx = np.meshgrid(y, x, indexing="ij")
    heights = map_coordinates(values, [yy, xx], order=1, mode="nearest", prefilter=False)
    assert np.isfinite(heights).all()
    output.mkdir()
    heights.astype("<f4").tofile(output / "heights.f32")
    metadata = {
        "rows": rows, "columns": columns, "spacing_m": step,
        "byte_order": "little", "row_order": "north_to_south",
        "terrain_bbox": report["terrain_bbox"],
        "render_frame_bbox": report["render_frame_bbox"],
        "origin": report["local_origin"], "config": report["config"],
        "source_terrain_sha256": digest,
        "heights_sha256": hashlib.sha256((output / "heights.f32").read_bytes()).hexdigest(),
        "interpolation": "bilinear; nearest elevation within the outer half source cell",
        "elevation_range_m": [float(heights.min()), float(heights.max())],
        "purpose": "10 m mesh for preview only; authoritative input DEM remains 2 m",
    }
    (output / "mesh.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metadata, indent=2))
    return metadata


if __name__ == "__main__":
    prepare_preview_mesh(sys.argv[1])
