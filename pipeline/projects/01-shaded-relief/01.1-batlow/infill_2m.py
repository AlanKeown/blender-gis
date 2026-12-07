"""Infill Batlow's 2 m source gaps from DATA_97617.zip.

Run in QGIS Python with the Batlow project open. Extracts only missing files,
verifies duplicates, averages aligned 1 m cells to 2 m, and preserves valid
original 2 m values. Outputs retain EPSG:28355; project CRS remains EPSG:7855.
Requires GDAL and NumPy. Refuses to overwrite derived outputs.
"""
import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone

import numpy as np
from osgeo import gdal
from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer

def infill_batlow():
    project = QgsProject.instance()
    assert os.path.basename(project.fileName()) == "01.1-batlow.qgz"
    assert project.crs().authid() == "EPSG:7855"
    directory = os.path.dirname(project.fileName())
    root = os.path.dirname(os.path.dirname(directory))
    source_root = os.path.join(root, "sources", "elevation", "batlow")
    archive = os.path.join(root, "sources", "elevation", "DATA_97617.zip")
    derived = os.path.join(directory, "derived")
    resampled_dir = os.path.join(derived, "DATA_97617-resampled-2m")
    original_vrt = os.path.join(derived, "batlow-2m-source-mosaic.vrt")
    composite_vrt = os.path.join(derived, "batlow-2m-infilled.vrt")
    dem_path = os.path.join(derived, "batlow-2m-infilled.tif")
    mask_path = os.path.join(derived, "batlow-2m-infill-mask.tif")
    audit_path = os.path.join(derived, "batlow-2m-infill-audit.json")
    backup = project.fileName() + ".pre-DATA_97617"
    for path in [resampled_dir, composite_vrt, dem_path, mask_path, audit_path, backup]:
        if os.path.exists(path):
            raise RuntimeError("Refusing to overwrite: " + path)
    gdal.UseExceptions()
    extracted, duplicate, archive_tiles = [], [], []
    with zipfile.ZipFile(archive) as z:
        pending = []
        for info in z.infolist():
            if info.is_dir():
                continue
            assert info.filename.startswith("NSW Government - Spatial Services/DEM/1 Metre/")
            assert ".." not in info.filename.split("/")
            path = os.path.join(source_root, *info.filename.split("/"))
            content = z.read(info)
            if info.filename.endswith(".tif"):
                archive_tiles.append(path)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    assert hashlib.sha256(f.read()).digest() == hashlib.sha256(content).digest()
                duplicate.append(info.filename)
            else:
                pending.append((path, content))
                extracted.append(info.filename)
        assert len(archive_tiles) == 18
        shutil.copy2(project.fileName(), backup)
        for path, content in pending:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "xb") as f:
                f.write(content)
        for info in z.infolist():
            if not info.is_dir():
                with open(os.path.join(source_root, *info.filename.split("/")), "rb") as f:
                    assert hashlib.sha256(f.read()).digest() == hashlib.sha256(z.read(info)).digest()

    os.makedirs(resampled_dir)
    resampled = []
    for path in sorted(archive_tiles):
        source = gdal.Open(path)
        gt = source.GetGeoTransform()
        assert gt[1] == 1 and gt[5] == -1 and gt[2] == gt[4] == 0
        assert source.RasterXSize == source.RasterYSize == 2000
        assert QgsCoordinateReferenceSystem(source.GetProjection()).authid() == "EPSG:28355"
        output_path = os.path.join(resampled_dir, os.path.basename(path).replace("_1m.tif", "_2m-from-1m.tif"))
        output = gdal.Translate(
            output_path, source, width=1000, height=1000,
            outputType=gdal.GDT_Float32, resampleAlg="average",
            creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"],
        )
        assert output is not None
        assert output.GetGeoTransform() == (gt[0], 2.0, 0.0, gt[3], 0.0, -2.0)
        # Independently verify the aggregation, ignoring source no-data values.
        values = source.ReadAsArray().reshape(1000, 2, 1000, 2)
        nodata = source.GetRasterBand(1).GetNoDataValue()
        valid = (values != nodata) & np.isfinite(values)
        n = valid.sum(axis=(1, 3))
        sums = np.where(valid, values, 0).sum(axis=(1, 3), dtype=np.float64)
        expected = np.full((1000, 1000), nodata, dtype=np.float32)
        np.divide(sums, n, out=expected, where=n > 0, casting="unsafe")
        assert np.allclose(output.ReadAsArray(), expected, atol=0.0002, rtol=0)
        output.GetRasterBand(1).SetUnitType("m")
        output.SetMetadataItem("SOURCE_RESOLUTION_M", "1")
        output.SetMetadataItem("RESAMPLING", "Average of aligned 2x2 source cells; nodata excluded")
        output = None
        source = None
        resampled.append(output_path)

    # Last valid input wins: original 2 m data always takes priority.
    mosaic = gdal.BuildVRT(
        composite_vrt, resampled + [original_vrt],
        options=gdal.BuildVRTOptions(resolution="user", xRes=2, yRes=2, srcNodata=-9999, VRTNodata=-9999),
    )
    assert mosaic is not None
    gt = mosaic.GetGeoTransform()
    original = gdal.Open(original_vrt)
    assert original.GetGeoTransform() == gt
    assert (original.RasterXSize, original.RasterYSize) == (mosaic.RasterXSize, mosaic.RasterYSize)
    output = gdal.Translate(
        dem_path, mosaic, outputType=gdal.GDT_Float32,
        creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"],
    )
    assert output is not None
    output.SetMetadataItem("INFILL_SOURCE", "DATA_97617.zip / Yarrangobilly201312 1 m DEM")
    output.SetMetadataItem("INFILL_METHOD", "Average to 2 m; use only where original 2 m source is nodata")
    output.GetRasterBand(1).SetUnitType("m")
    output = None
    filled = gdal.Open(dem_path)
    mask = gdal.GetDriverByName("GTiff").Create(
        mask_path, filled.RasterXSize, filled.RasterYSize, 1, gdal.GDT_Byte,
        options=["TILED=YES", "COMPRESS=DEFLATE"],
    )
    mask.SetGeoTransform(gt)
    mask.SetProjection(filled.GetProjection())
    mask.GetRasterBand(1).SetDescription("0=nodata; 1=original 2m; 2=infill averaged from 1m")
    mask.GetRasterBand(1).SetNoDataValue(0)
    counts = {"original": 0, "infill": 0, "remaining_nodata": 0}
    for y in range(0, filled.RasterYSize, 256):
        height = min(256, filled.RasterYSize - y)
        a = original.ReadAsArray(0, y, filled.RasterXSize, height)
        b = filled.ReadAsArray(0, y, filled.RasterXSize, height)
        valid_original = (a != -9999) & np.isfinite(a)
        valid_output = (b != -9999) & np.isfinite(b)
        assert np.array_equal(a[valid_original], b[valid_original])
        infill = ~valid_original & valid_output
        flags = np.zeros(b.shape, dtype=np.uint8)
        flags[valid_original] = 1
        flags[infill] = 2
        mask.GetRasterBand(1).WriteArray(flags, 0, y)
        counts["original"] += int(valid_original.sum())
        counts["infill"] += int(infill.sum())
        counts["remaining_nodata"] += int((~valid_output).sum())
    mask = None
    assert counts["infill"] > 0
    # Check all cells in the requested 10 km square, without clipping outer coverage.
    target = gdal.Translate("", filled, format="MEM", projWin=[599000, 6074000, 609000, 6064000])
    target_values = target.ReadAsArray()
    target_nodata = int(((target_values == -9999) | ~np.isfinite(target_values)).sum())
    assert target.RasterXSize == target.RasterYSize == 5000
    assert target_nodata == 0
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "archive": "DATA_97617.zip", "archive_1m_tiles": len(archive_tiles),
        "newly_extracted_files": extracted, "identical_files_skipped": len(duplicate),
        "resampled_tiles": [os.path.basename(p) for p in resampled],
        "resampling": "Average of aligned 2x2 valid 1m cells",
        "native_crs": "EPSG:28355", "project_crs": "EPSG:7855", "resolution_m": 2,
        "original_valid_cells_unchanged": True, "counts": counts,
        "target_10km_bounds_epsg28355": [599000, 6064000, 609000, 6074000],
        "target_10km_nodata_cells": target_nodata,
        "source_priority": "Original 2m DEM values take priority over resampled 1m data",
        "limitations": "Mixed 2013 and 2017/2018 acquisitions; seams and temporal differences may remain. No blending applied.",
    }
    with open(audit_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    existing = list(project.mapLayers().values())
    old_elevation = next(l for l in existing if l.name() == "batlow — elevation 2 m (AHD)")
    old_shade = next(l for l in existing if l.name() == "batlow — hillshade 2 m")
    group = project.layerTreeRoot().findGroup("Derived terrain")
    elevation = QgsRasterLayer(dem_path, "Batlow — infilled elevation 2 m (AHD)", "gdal")
    shade = QgsRasterLayer(dem_path, "Batlow — infilled hillshade 2 m", "gdal")
    flags = QgsRasterLayer(mask_path, "Batlow — 2 m provenance (1 original, 2 resampled)", "gdal")
    for layer in [elevation, shade, flags]:
        assert layer.isValid()
        project.addMapLayer(layer, False)
    elevation.setRenderer(old_elevation.renderer().clone())
    shade.setRenderer(old_shade.renderer().clone())
    shade.setBlendMode(old_shade.blendMode())
    group.insertLayer(0, elevation)
    group.insertLayer(0, shade)
    group.addLayer(flags).setItemVisibilityChecked(False)
    for layer in existing:
        if layer.name().startswith("batlow —"):
            project.layerTreeRoot().findLayer(layer.id()).setItemVisibilityChecked(False)
    assert project.write()
    reopened = QgsProject()
    assert reopened.read(project.fileName())
    assert reopened.crs().authid() == "EPSG:7855"
    assert all(l.isValid() for l in reopened.mapLayers().values())
    iface.mapCanvas().refresh()
    print(json.dumps(report, indent=2))
    return report

if __name__ == "__main__":
    infill_batlow()
