"""QGIS Python: prepare_print_assets(WORKDIR, config_text).

Prepare 4 m geometry and a native-resolution residual bump map from the 2 m DEM.
The residual avoids applying terrain slopes twice. All outputs are new files.
"""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import tomllib

import numpy as np
from osgeo import gdal
from scipy.ndimage import map_coordinates


def prepare_print_assets(working_directory, config_text):
    cfg = tomllib.loads(config_text)
    root = Path(working_directory) / cfg["raster"]["output_directory"]
    final = root / "print-mesh-4m"
    if final.exists():
        raise FileExistsError(final)
    report = json.loads((root / "export.json").read_text(encoding="utf-8"))
    terrain = root / "terrain.tif"
    digest = hashlib.sha256(terrain.read_bytes()).hexdigest()
    assert digest == report["terrain_sha256"]
    source = gdal.Open(str(terrain))
    values = source.ReadAsArray()
    assert np.isfinite(values).all() and not (values == -9999).any()
    west, south, east, north = report["terrain_bbox"]
    step = cfg["print"]["mesh_spacing_m"]
    # Round upwards to ensure that no grid interval exceeds the requested spacing.
    columns = int(np.ceil((east - west) / step)) + 1
    rows = int(np.ceil((north - south) / step)) + 1
    dx, dy = (east - west) / (columns - 1), (north - south) / (rows - 1)
    xx, yy = np.meshgrid(np.linspace(-0.5, source.RasterXSize - 0.5, columns),
                         np.linspace(-0.5, source.RasterYSize - 0.5, rows))
    heights = map_coordinates(values, [yy, xx], order=1, mode="nearest", prefilter=False)
    del xx, yy
    staging = Path(tempfile.mkdtemp(prefix=".print-mesh-", dir=root))
    try:
        heights.astype("<f4").tofile(staging / "heights.f32")
        residual_path = staging / "residual.tif"
        residual = gdal.GetDriverByName("GTiff").Create(
            str(residual_path), source.RasterXSize, source.RasterYSize, 1, gdal.GDT_Float32,
            options=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"])
        residual.SetGeoTransform(source.GetGeoTransform())
        residual.SetProjection(source.GetProjection())
        rmin, rmax = float("inf"), -float("inf")
        max_reconstruction_error = 0
        for row in range(0, source.RasterYSize, 128):
            count = min(128, source.RasterYSize - row)
            # Source cell centres, expressed in the geometry grid's vertex indices.
            xx, yy = np.meshgrid((np.arange(source.RasterXSize) + 0.5) * 2 / dx,
                                 (np.arange(row, row + count) + 0.5) * 2 / dy)
            base = map_coordinates(heights, [yy, xx], order=1, mode="nearest", prefilter=False)
            detail = values[row:row + count] - base
            max_reconstruction_error = max(max_reconstruction_error,
                float(np.abs(base + detail - values[row:row + count]).max()))
            rmin, rmax = min(rmin, float(detail.min())), max(rmax, float(detail.max()))
            residual.GetRasterBand(1).WriteArray(detail, 0, row)
        residual = None
        png = gdal.Translate(str(staging / "residual-2m.png"), str(residual_path),
            format="PNG", outputType=gdal.GDT_UInt16,
            scaleParams=[[rmin, rmax, 0, 65535]])
        png = None
        residual_path.unlink()
        png = gdal.Open(str(staging / "residual-2m.png"))
        assert png.GetRasterBand(1).DataType == gdal.GDT_UInt16
        assert [png.RasterXSize, png.RasterYSize] == report["size_pixels"]
        assert max_reconstruction_error < 0.0002
        png = None
        metadata = {
            "rows": rows, "columns": columns, "spacing_m": step,
            "actual_spacing_xy_m": [dx, dy], "row_order": "north_to_south",
            "byte_order": "little", "terrain_bbox": report["terrain_bbox"],
            "render_frame_bbox": report["render_frame_bbox"],
            "origin": report["local_origin"], "config": cfg,
            "source_terrain_sha256": digest,
            "heights_sha256": hashlib.sha256((staging / "heights.f32").read_bytes()).hexdigest(),
            "residual_sha256": hashlib.sha256((staging / "residual-2m.png").read_bytes()).hexdigest(),
            "residual_range_m": [rmin, rmax],
            "residual_quantisation_step_m": (rmax - rmin) / 65535,
            "max_reconstruction_error_m": max_reconstruction_error,
            "residual_method": "2 m DEM minus bilinearly interpolated 4 m geometry heights",
            "elevation_range_m": [float(heights.min()), float(heights.max())],
            "limitations": "4 m geometry casts shadows; residual bump affects shading, not silhouettes or cast shadows. No northern padding.",
        }
        (staging / "mesh.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        (staging / "config.toml").write_text(config_text, encoding="utf-8")
        staging.rename(final)
    except Exception:
        shutil.rmtree(staging)
        raise
    print(json.dumps(metadata, indent=2))
    return metadata
