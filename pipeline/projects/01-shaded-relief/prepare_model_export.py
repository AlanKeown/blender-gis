"""QGIS Python: prepare_model_export(WORKDIR, config_text).

Read the demonstration's saved QGIS datum operation without switching live projects.
Export Float32 terrain and a target-CRS AOI to a new directory; leave sources unchanged.
"""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import tomllib

import numpy as np
from osgeo import gdal, ogr, osr
from qgis.core import QgsProject, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsPointXY


def file_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def prepare_model_export(working_directory, config_text):
    cfg = tomllib.loads(config_text)
    directory = Path(working_directory)
    final = directory / cfg["raster"]["output_directory"]
    if final.exists():
        raise FileExistsError(final)
    project = QgsProject()
    assert project.read(str(directory / cfg["project"]["filename"]))
    src_crs = QgsCoordinateReferenceSystem(cfg["aoi"]["source_crs"])
    dst_crs = QgsCoordinateReferenceSystem(cfg["aoi"]["crs"])
    assert project.crs() == dst_crs
    operation = project.transformContext().calculateCoordinateOperation(src_crs, dst_crs)
    assert operation and not project.transformContext().allowFallbackTransform(src_crs, dst_crs)
    transform = QgsCoordinateTransform(src_crs, dst_crs, project)
    centre = transform.transform(QgsPointXY(*cfg["aoi"]["source_centre"]))
    width, height = cfg["aoi"]["width_m"], cfg["aoi"]["height_m"]
    frame = [centre.x() - width / 2, centre.y() - height / 2,
             centre.x() + width / 2, centre.y() + height / 2]
    west, south, east, north = cfg["raster"]["padding_west_south_east_north_m"]
    bounds = [frame[0] - west, frame[1] - south, frame[2] + east, frame[3] + north]
    source_path = directory / cfg["raster"]["source"]
    gdal.UseExceptions()
    source = gdal.Open(str(source_path))
    assert QgsCoordinateReferenceSystem(source.GetProjection()) == src_crs
    manifest = {path: file_hash(path) for path in source.GetFileList()
                if Path(path).suffix.lower() in (".tif", ".vrt")}
    staging = Path(tempfile.mkdtemp(prefix=".model-export-", dir=final.parent))
    try:
        output = gdal.Warp(str(staging / "terrain.tif"), source,
            srcSRS=src_crs.authid(), dstSRS=dst_crs.authid(), coordinateOperation=operation,
            outputBounds=bounds, xRes=cfg["raster"]["resolution_m"], yRes=cfg["raster"]["resolution_m"],
            resampleAlg="bilinear", srcNodata=-9999, dstNodata=-9999,
            outputType=gdal.GDT_Float32, errorThreshold=0,
            creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"])
        output.GetRasterBand(1).SetUnitType("m")
        output.SetMetadataItem("VERTICAL_DATUM", cfg["vertical"]["datum"])
        output = None
        output = gdal.Open(str(staging / "terrain.tif"))
        missing, low, high = 0, float("inf"), -float("inf")
        for row in range(0, output.RasterYSize, 256):
            values = output.ReadAsArray(0, row, output.RasterXSize, min(256, output.RasterYSize - row))
            valid = np.isfinite(values) & (values != -9999)
            missing += int((~valid).sum())
            if valid.any():
                low, high = min(low, float(values[valid].min())), max(high, float(values[valid].max()))
        if missing:
            raise RuntimeError(f"Model export has {missing} missing cells")
        size = [output.RasterXSize, output.RasterYSize]
        output = None
        assert all(file_hash(path) == checksum for path, checksum in manifest.items())
        dataset = ogr.GetDriverByName("GPKG").CreateDataSource(str(staging / "aoi.gpkg"))
        srs = osr.SpatialReference();srs.SetFromUserInput(dst_crs.authid())
        layer = dataset.CreateLayer("aoi", srs, ogr.wkbPolygon)
        ring = ogr.Geometry(ogr.wkbLinearRing)
        for x, y in [(frame[0], frame[1]), (frame[2], frame[1]), (frame[2], frame[3]),
                     (frame[0], frame[3]), (frame[0], frame[1])]:
            ring.AddPoint_2D(x, y)
        polygon = ogr.Geometry(ogr.wkbPolygon);polygon.AddGeometry(ring)
        feature = ogr.Feature(layer.GetLayerDefn());feature.SetGeometry(polygon)
        assert layer.CreateFeature(feature) == 0
        feature, layer, dataset = None, None, None
        report = {"config": cfg, "horizontal_operation": operation,
            "render_frame_bbox": frame, "terrain_bbox": bounds, "size_pixels": size,
            "local_origin": cfg["blender"]["origin"], "elevation_min_m": low,
            "elevation_max_m": high, "nodata_cells": missing, "source_files_sha256": manifest,
            "source_unchanged": True, "terrain_sha256": file_hash(staging / "terrain.tif"),
            "limitations": cfg["raster"].get("limitations", "Bilinear reprojection; original vertical datum retained")}
        (staging / "export.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        (staging / "config.toml").write_text(config_text, encoding="utf-8")
        staging.rename(final)
    except Exception:
        shutil.rmtree(staging)
        raise
    print(json.dumps({k: v for k, v in report.items() if k not in ("config", "source_files_sha256")}, indent=2))
    return report
