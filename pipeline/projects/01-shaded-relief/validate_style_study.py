"""QGIS Python: validate_style_study(WORKDIR, study_name).

Check saved model files, source hashes, registered variants, masks and print scale.
This checks disk artifacts independently of the rendering process.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from osgeo import gdal
from pypdf import PdfReader
from qgis.core import QgsCoordinateReferenceSystem


def file_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_style_study(working_directory, study_name):
    root = Path(working_directory)
    study = root / "results" / study_name
    metadata = json.loads((study / "study.json").read_text(encoding="utf-8"))
    comparison = json.loads((study / "comparison.json").read_text(encoding="utf-8"))
    cfg = metadata["config"]
    export_dir = root / cfg["raster"]["output_directory"]
    export = json.loads((export_dir / "export.json").read_text(encoding="utf-8"))
    for name, checksum in export["source_files_sha256"].items():
        assert file_hash(name) == checksum, name
    assert file_hash(export_dir / "terrain.tif") == export["terrain_sha256"] == metadata["source_terrain_sha256"]
    terrain = gdal.Open(str(export_dir / "terrain.tif"))
    assert QgsCoordinateReferenceSystem(terrain.GetProjection()).authid() == "EPSG:7855"
    assert terrain.GetRasterBand(1).DataType == gdal.GDT_Float32
    missing = 0
    for row in range(0, terrain.RasterYSize, 256):
        values = terrain.ReadAsArray(0, row, terrain.RasterXSize, min(256, terrain.RasterYSize - row))
        missing += int(((values == -9999) | ~np.isfinite(values)).sum())
    assert missing == 0
    geotransforms = []
    for variant in ("A-current", "B-generalised", "C-cartographic"):
        source = gdal.Open(str(study / (variant + ".tif")))
        assert [source.RasterXSize, source.RasterYSize] == cfg["style_study"]["resolution"]
        assert QgsCoordinateReferenceSystem(source.GetProjection()).authid() == "EPSG:7855"
        assert source.GetRasterBand(1).DataType == gdal.GDT_UInt16
        geotransforms.append(source.GetGeoTransform())
        assert file_hash(study / (variant + ".png")) == comparison["variant_sha256"][variant]
    assert np.allclose(geotransforms, geotransforms[0], rtol=0, atol=1e-8)
    masks = np.load(study / "composite-masks.npz")
    assert np.isfinite(masks["weights"]).all() and np.isfinite(masks["aerial"]).all()
    assert np.allclose(masks["weights"].sum(axis=0), 1, atol=1e-6)
    assert comparison["statistics"]["C-cartographic"]["white_fraction"] < 0.01
    bbox = cfg["style_study"]["crop_bbox"]
    measured_width = (bbox[2] - bbox[0]) / cfg["style_study"]["scale_denominator"] * 1000
    assert abs(measured_width - 120) < 1e-8
    page = PdfReader(str(study / "comparison.pdf")).pages[0]
    page_mm = [float(page.mediabox.width) * 25.4 / 72, float(page.mediabox.height) * 25.4 / 72]
    assert np.allclose(page_mm, [420, 297], rtol=0, atol=0.0001)
    record = {"source_files_unchanged": True, "source_files_checked": len(export["source_files_sha256"]),
        "export_nodata_cells": missing, "variants_registered": True,
        "page_mm": page_mm, "panel_width_mm": measured_width,
        "scale_denominator": cfg["style_study"]["scale_denominator"],
        "white_fraction_C": comparison["statistics"]["C-cartographic"]["white_fraction"]}
    if "preserve_water_level_m" in cfg["style_study"]:
        image = gdal.Open(str(study / "C-cartographic.tif")).ReadAsArray()
        water = masks["water"]
        assert water.any()
        expected = round(cfg["style_study"]["paper_tone"] * 65535)
        assert np.all(image[water] == expected)
        record["flat_water_pixels_verified"] = int(water.sum())
    path = study / "validation.json"
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return record
