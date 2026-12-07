"""Fill the four inspected Blowering water gaps from the open QGIS project.

Run in QGIS's Python console or through its MCP execute_code tool. Requires GDAL,
NumPy and SciPy in QGIS Python. The source tiles and original mosaic are unchanged.
The inspected patch counts are deliberate guards against applying this decision
to a different dataset. Outputs retain the native EPSG:28355 grid; the QGIS
project continues to use EPSG:7855.
"""
import json
import os
import shutil
from datetime import datetime, timezone

import numpy as np
from osgeo import gdal
from scipy import ndimage
from qgis.core import QgsProject, QgsRasterLayer

WATER_LEVEL_M = 370.7
EXPECTED_PATCH_CELLS = [48, 9011, 25101, 36407]
IMAGERY_URL = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/export"
    "?bbox=610000%2C6074000%2C620000%2C6084000&bboxSR=28355"
    "&imageSR=28355&size=1200%2C1200&format=jpg&f=image"
)


def fill_blowering_water():
    """Create, verify, and display the derived DEM; refuse to overwrite outputs."""
    project = QgsProject.instance()
    project_path = project.fileName()
    if os.path.basename(project_path) != "01.3-blowering-reservoir.qgz":
        raise RuntimeError("Open the Blowering project first")
    assert project.crs().authid() == "EPSG:7855"
    directory = os.path.dirname(project_path)
    derived = os.path.join(directory, "derived")
    source_path = os.path.join(derived, "blowering-2m-source-mosaic.vrt")
    filled_path = os.path.join(derived, "blowering-2m-water-filled.tif")
    mask_path = os.path.join(derived, "blowering-2m-water-fill-mask.tif")
    audit_path = os.path.join(derived, "blowering-2m-water-fill-audit.json")
    backup_path = os.path.join(directory, "01.3-blowering-reservoir.pre-water-fill.qgz")
    for path in [filled_path, mask_path, audit_path, backup_path]:
        if os.path.exists(path):
            raise RuntimeError("Refusing to overwrite: " + path)

    gdal.UseExceptions()
    source = gdal.Open(source_path)
    a = source.ReadAsArray()
    band = source.GetRasterBand(1)
    nodata = band.GetNoDataValue()
    gt = source.GetGeoTransform()
    assert gt[1] == 2 and gt[5] == -2 and gt[2] == gt[4] == 0
    missing = (a == nodata) | ~np.isfinite(a)
    labels, count = ndimage.label(missing)
    sizes = np.bincount(labels.ravel())
    assert count == 4 and sorted(sizes[1:].tolist()) == EXPECTED_PATCH_CELLS
    rows = []
    ring_samples = []
    for label, (sy, sx) in enumerate(ndimage.find_objects(labels), 1):
        py = slice(max(0, sy.start - 20), min(a.shape[0], sy.stop + 20))
        px = slice(max(0, sx.start - 20), min(a.shape[1], sx.stop + 20))
        patch = labels[py, px] == label
        ring = ndimage.binary_dilation(patch, iterations=5) & ~patch & ~missing[py, px]
        values = a[py, px][ring]
        assert abs(float(np.median(values)) - WATER_LEVEL_M) < 0.2
        ring_samples.append(values)
        rows.append({
            "id": label, "cells": int(sizes[label]),
            "area_m2": int(sizes[label] * 4),
            "bounds_epsg28355": [
                gt[0] + sx.start * 2, gt[3] - sy.stop * 2,
                gt[0] + sx.stop * 2, gt[3] - sy.start * 2,
            ],
            "touches_dataset_edge": bool(
                sy.start == 0 or sx.start == 0 or
                sy.stop == a.shape[0] or sx.stop == a.shape[1]
            ),
            "surrounding_10m_ring_percentiles_m": np.percentile(
                values, [0, 10, 50, 90, 100]
            ).tolist(),
            "decision": "Fill: imagery places patch over reservoir; adjacent elevations support water",
        })
    shutil.copy2(project_path, backup_path)

    driver = gdal.GetDriverByName("GTiff")
    options = ["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"]
    output = driver.CreateCopy(filled_path, source, options=options)
    filled = a.copy()
    filled[missing] = np.float32(WATER_LEVEL_M)
    output.GetRasterBand(1).WriteArray(filled)
    output.GetRasterBand(1).SetUnitType("m")
    # Remove statistics inherited by CreateCopy, then calculate actual output statistics.
    output.GetRasterBand(1).SetMetadata({})
    output.GetRasterBand(1).ComputeStatistics(False)
    output.SetMetadataItem("WATER_FILL_LEVEL_M_AHD", str(WATER_LEVEL_M))
    output.SetMetadataItem("WATER_FILL_METHOD", "Constant level in four inspected no-data patches only")
    output.SetMetadataItem("SYNTHETIC_CELL_COUNT", str(int(missing.sum())))
    output.SetMetadataItem("VERTICAL_DATUM", "AHD71 - source metadata, local geoid model")
    output.SetMetadataItem("NOTES", "Estimated water surface, not bathymetry or a verified historical level")
    output = None

    mask = driver.Create(
        mask_path, source.RasterXSize, source.RasterYSize, 1, gdal.GDT_Byte,
        options=["TILED=YES", "COMPRESS=DEFLATE"],
    )
    mask.SetGeoTransform(gt)
    mask.SetProjection(source.GetProjection())
    mask.GetRasterBand(1).WriteArray(missing.astype(np.uint8))
    mask.GetRasterBand(1).SetDescription("0=unchanged original cell; 1=synthetic water fill")
    mask.SetMetadataItem("WATER_FILL_LEVEL_M_AHD", str(WATER_LEVEL_M))
    mask = None

    check = gdal.Open(filled_path)
    b = check.ReadAsArray()
    assert check.GetGeoTransform() == gt and check.GetProjection() == source.GetProjection()
    assert np.array_equal(a[~missing], b[~missing])
    assert np.all(b[missing] == np.float32(WATER_LEVEL_M))
    assert not np.any((b == nodata) | ~np.isfinite(b))
    mask_check = gdal.Open(mask_path)
    assert np.array_equal(mask_check.ReadAsArray(), missing.astype(np.uint8))
    ring_values = np.concatenate(ring_samples)
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": os.path.basename(source_path),
        "filled_dem": os.path.basename(filled_path),
        "fill_mask": os.path.basename(mask_path),
        "water_level_m_ahd": WATER_LEVEL_M,
        "water_level_basis": "Rounded estimate from valid adjacent DEM water pixels",
        "imagery_check": {"service": "Esri World Imagery", "url": IMAGERY_URL,
                          "limitation": "Visual land/water check; imagery is not acquisition-date evidence"},
        "native_crs": "EPSG:28355", "project_crs": "EPSG:7855",
        "resolution_m": 2, "filled_cells": int(missing.sum()),
        "filled_area_m2": int(missing.sum() * 4),
        "patches": rows,
        "validation": {
            "original_valid_cells_bitwise_unchanged": True,
            "remaining_nodata_cells": 0,
            "fill_flatness_range_m": float(np.ptp(b[missing])),
            "surrounding_ring_abs_difference_p50_p95_max_m": np.percentile(
                np.abs(ring_values - WATER_LEVEL_M), [50, 95, 100]
            ).tolist(),
        },
        "limitations": "Synthetic water surface only. No bathymetry inferred; valid cells not flattened.",
    }
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    originals = list(project.mapLayers().values())
    original_elevation = next(l for l in originals if l.name() == "blowering — elevation 2 m (AHD)")
    original_shade = next(l for l in originals if l.name() == "blowering — hillshade 2 m")
    group = project.layerTreeRoot().findGroup("Derived terrain")
    elevation = QgsRasterLayer(filled_path, "Blowering — filled elevation 2 m (AHD)", "gdal")
    shade = QgsRasterLayer(filled_path, "Blowering — filled hillshade 2 m", "gdal")
    audit_layer = QgsRasterLayer(mask_path, "Water fill mask — 1 = synthetic water", "gdal")
    for layer in [elevation, shade, audit_layer]:
        assert layer.isValid() and layer.crs().authid() == "EPSG:28355"
        project.addMapLayer(layer, False)
    elevation.setRenderer(original_elevation.renderer().clone())
    shade.setRenderer(original_shade.renderer().clone())
    shade.setBlendMode(original_shade.blendMode())
    group.insertLayer(0, elevation)
    group.insertLayer(0, shade)
    node = group.addLayer(audit_layer)
    node.setItemVisibilityChecked(False)
    for layer in [original_elevation, original_shade]:
        project.layerTreeRoot().findLayer(layer.id()).setItemVisibilityChecked(False)
    assert project.write()
    reopened = QgsProject()
    assert reopened.read(project_path)
    assert reopened.crs().authid() == "EPSG:7855"
    assert all(l.isValid() for l in reopened.mapLayers().values())
    iface.mapCanvas().refresh()
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    fill_blowering_water()
