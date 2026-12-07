"""Run in QGIS Python with the saved Batlow project open (GDAL + NumPy).

prepare_blender_dem(config_text) accepts the sibling config.toml as a string.
The command-line entry point reads that file beside this script. All data paths
are relative to the open project's directory. Existing outputs are never replaced.
"""
import hashlib
import json
import math
from pathlib import Path
import shutil
import tempfile
import tomllib
from datetime import datetime, timezone

import numpy as np
from osgeo import gdal, ogr, osr
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsPointXY,
    QgsProject, QgsRasterLayer, QgsVectorLayer,
)


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def prepare_blender_dem(config_text):
    cfg = tomllib.loads(config_text)
    project = QgsProject.instance()
    project_path = Path(project.fileName())
    if project_path.name != cfg["project"]["filename"] or project.isDirty():
        raise RuntimeError("Open the saved, unmodified Batlow project first")
    aoi, raster = cfg["aoi"], cfg["raster"]
    if project.crs().authid() != aoi["crs"]:
        raise RuntimeError("Unexpected project CRS")
    directory = project_path.parent
    source_path = directory / raster["source"]
    final = directory / raster["output_directory"]
    backup = Path(str(project_path) + ".pre-blender-10km-2m")
    for path in (final, backup):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite {path}")

    gdal.UseExceptions()
    source = gdal.Open(str(source_path))
    src_crs = QgsCoordinateReferenceSystem(aoi["source_crs"])
    dst_crs = QgsCoordinateReferenceSystem(aoi["crs"])
    if QgsCoordinateReferenceSystem(source.GetProjection()) != src_crs:
        raise RuntimeError("Unexpected DEM CRS")
    context = project.transformContext()
    operation = context.calculateCoordinateOperation(src_crs, dst_crs)
    if not operation or context.allowFallbackTransform(src_crs, dst_crs):
        raise RuntimeError("A saved, explicit no-fallback datum operation is required")
    transform = QgsCoordinateTransform(src_crs, dst_crs, project)
    centre = transform.transform(QgsPointXY(*aoi["source_centre"]))
    cx, cy = centre.x(), centre.y()
    width, height = aoi["width_m"], aoi["height_m"]
    frame = [cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2]
    west, south, east, north = raster["padding_west_south_east_north_m"]
    bounds = [frame[0] - west, frame[1] - south, frame[2] + east, frame[3] + north]
    res = raster["resolution_m"]
    expected_size = [round((bounds[2] - bounds[0]) / res), round((bounds[3] - bounds[1]) / res)]
    if any(abs(n * res - span) > 1e-6 for n, span in zip(
        expected_size, [bounds[2] - bounds[0], bounds[3] - bounds[1]]
    )):
        raise ValueError("Bounds must contain whole pixels")

    # Check the explicit GDAL operation against QGIS before resampling.
    src_srs, dst_srs = osr.SpatialReference(), osr.SpatialReference()
    src_srs.SetFromUserInput(aoi["source_crs"])
    dst_srs.SetFromUserInput(aoi["crs"])
    for srs in (src_srs, dst_srs):
        srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    options = osr.CoordinateTransformationOptions()
    options.SetOperation(operation)
    coordinate_transform = osr.CreateCoordinateTransformation(src_srs, dst_srs, options)
    xmin, ymin, xmax, ymax = aoi["source_bbox"]
    corners = [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax), (xmin, ymin)]
    errors = []
    for x, y in corners + [tuple(aoi["source_centre"])]:
        gx, gy, _ = coordinate_transform.TransformPoint(x, y)
        qp = transform.transform(QgsPointXY(x, y))
        errors.append(math.hypot(gx - qp.x(), gy - qp.y()))
    if max(errors) > 1e-6:
        raise RuntimeError("GDAL and QGIS coordinate operations disagree")

    source_hash = sha256(source_path)
    staging = Path(tempfile.mkdtemp(prefix=".blender-10km-2m-", dir=final.parent))
    try:
        dem = gdal.Warp(
            str(staging / "terrain.tif"), source,
            srcSRS=aoi["source_crs"], dstSRS=aoi["crs"],
            coordinateOperation=operation, outputBounds=bounds,
            xRes=res, yRes=res, resampleAlg=raster["resampling"],
            srcNodata=raster["nodata"], dstNodata=raster["nodata"],
            outputType=gdal.GDT_Float32, errorThreshold=0,
            creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"],
        )
        dem.GetRasterBand(1).SetUnitType("m")
        dem.SetMetadataItem("VERTICAL_DATUM", cfg["vertical"]["datum"])
        dem.SetMetadataItem("HORIZONTAL_OPERATION", operation)
        dem = None
        dem = gdal.Open(str(staging / "terrain.tif"))
        assert [dem.RasterXSize, dem.RasterYSize] == expected_size
        assert dem.GetRasterBand(1).DataType == gdal.GDT_Float32
        assert QgsCoordinateReferenceSystem(dem.GetProjection()) == dst_crs
        assert np.allclose(dem.GetGeoTransform(), [bounds[0], res, 0, bounds[3], 0, -res], rtol=0, atol=1e-7)
        minimum, maximum, missing, count = math.inf, -math.inf, 0, 0
        for row in range(0, dem.RasterYSize, 256):
            values = dem.ReadAsArray(0, row, dem.RasterXSize, min(256, dem.RasterYSize - row))
            valid = np.isfinite(values) & (values != raster["nodata"])
            missing += int((~valid).sum())
            count += int(valid.sum())
            if valid.any():
                minimum = min(minimum, float(values[valid].min()))
                maximum = max(maximum, float(values[valid].max()))
        if missing:
            raise RuntimeError(f"Export has {missing} missing cells; adjust padding before proceeding")
        dem = None
        assert sha256(source_path) == source_hash

        # Store the actual source AOI transformed into GDA2020, preserving its boundary.
        gpkg = ogr.GetDriverByName("GPKG").CreateDataSource(str(staging / "aoi.gpkg"))
        layer = gpkg.CreateLayer("aoi", dst_srs, ogr.wkbPolygon)
        layer.CreateField(ogr.FieldDefn("name", ogr.OFTString))
        ring = ogr.Geometry(ogr.wkbLinearRing)
        for x, y in corners:
            point = transform.transform(QgsPointXY(x, y))
            ring.AddPoint_2D(point.x(), point.y())
        polygon = ogr.Geometry(ogr.wkbPolygon)
        polygon.AddGeometry(ring)
        feature = ogr.Feature(layer.GetLayerDefn())
        feature.SetField("name", aoi["name"])
        feature.SetGeometry(polygon)
        assert layer.CreateFeature(feature) == 0
        feature, layer, gpkg = None, None, None

        report = {
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "config": cfg, "source_sha256": source_hash,
            "horizontal_operation": operation,
            "coordinate_operation_max_check_error_m": max(errors),
            "render_frame_bbox": frame, "transformed_centre": [cx, cy],
            "terrain_bbox": bounds, "size_pixels": expected_size,
            "elevation_min_m": minimum, "elevation_max_m": maximum,
            "valid_cells": count, "nodata_cells": missing,
            "source_unchanged": True, "terrain_sha256": sha256(staging / "terrain.tif"),
            "local_origin": cfg["blender"]["origin"],
            "local_coordinate_rule": "XYZ_local = XYZ_projected - origin; apply exaggeration to local Z only",
            "limitations": [
                "No northern terrain padding: source coverage ends at the AOI boundary.",
                "Render frame is a 10 km target-CRS square about the transformed centre; differs from the transformed source polygon by less than 2 mm at corners.",
                "Bilinear resampling changes elevations; AHD heights receive no vertical datum transformation.",
                "Mixed 2013 and 2017/2018 acquisitions; original seams may remain.",
                "Render settings are proposed defaults; Blender scene has not yet been built.",
            ],
            "gdal_version": gdal.VersionInfo(),
        }
        (staging / "export.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (staging / "config.toml").write_text(config_text, encoding="utf-8")
        staging.rename(final)
    except Exception:
        shutil.rmtree(staging)
        raise

    shutil.copy2(project_path, backup)
    elevation = QgsRasterLayer(str(final / "terrain.tif"), "Batlow — Blender DEM 10 km / 2 m (GDA2020)", "gdal")
    boundary = QgsVectorLayer(str(final / "aoi.gpkg") + "|layername=aoi", "Batlow — 10 km AOI (GDA2020)", "ogr")
    assert elevation.isValid() and boundary.isValid()
    existing = next(l for l in project.mapLayers().values() if l.name() == "Batlow — infilled elevation 2 m (AHD)")
    elevation.setRenderer(existing.renderer().clone())
    for layer, group_name in [(elevation, "Blender exports"), (boundary, "AOI")]:
        project.addMapLayer(layer, False)
        project.layerTreeRoot().findGroup(group_name).addLayer(layer).setItemVisibilityChecked(False)
    assert project.write()
    reopened = QgsProject()
    assert reopened.read(str(project_path))
    assert all(l.isValid() for l in reopened.mapLayers().values())
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    prepare_blender_dem(Path(__file__).with_name("config.toml").read_text(encoding="utf-8"))
