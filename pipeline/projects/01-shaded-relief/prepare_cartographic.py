"""QGIS Python: prepare_cartographic(WORKDIR, config_text).

Prepare full-extent refined terrain, world-space normals and compact tonal masks.
All derivatives are separate from the authoritative exported DEM and earlier studies.
"""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import tomllib

import numpy as np
from osgeo import gdal
from scipy.ndimage import gaussian_filter, label, map_coordinates


def file_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def prepare_cartographic(working_directory, config_text):
    cfg = tomllib.loads(config_text)
    settings = cfg["cartographic"]
    root = Path(working_directory)
    final = root / settings["output_directory"]
    if final.exists():
        raise FileExistsError(final)
    source_path = root / cfg["raster"]["output_directory"] / "terrain.tif"
    export = json.loads(source_path.with_name("export.json").read_text(encoding="utf-8"))
    checksum = file_hash(source_path)
    assert checksum == export["terrain_sha256"]
    gdal.UseExceptions()
    source = gdal.Open(str(source_path))
    values = source.ReadAsArray()
    assert np.isfinite(values).all() and not (values == -9999).any()
    gt = source.GetGeoTransform()
    resolution = cfg["raster"]["resolution_m"]
    assert gt[1] == resolution and gt[5] == -resolution
    low, high = np.percentile(values[::16, ::16], [10, 90])
    fine_sigma, broad_sigma = settings["generalisation_sigma_m"]
    fine = gaussian_filter(values, fine_sigma / resolution, mode="nearest")
    broad = gaussian_filter(values, broad_sigma / resolution, mode="nearest")
    # Restore mid-scale ridge definition while continuing to suppress native-cell noise.
    general = fine + settings["ridge_gain"] * (fine - broad)
    del fine, broad
    water = np.zeros(values.shape, dtype=bool)
    if "water_level_m" in settings:
        candidates = np.abs(values - settings["water_level_m"]) <= settings["water_tolerance_m"]
        components, _ = label(candidates)
        areas = np.bincount(components.ravel());areas[0] = 0
        water = components == int(areas.argmax())
        assert int(water.sum()) * resolution ** 2 > 100000
        general[water] = values[water]
        del candidates, components, areas
    delta_range = [float((general - values).min()), float((general - values).max())]
    del values
    staging = Path(tempfile.mkdtemp(prefix=".cartographic-", dir=final.parent))
    try:
        def raster(path, bands, dtype):
            dataset = gdal.GetDriverByName("GTiff").Create(str(path), source.RasterXSize,
                source.RasterYSize, bands, dtype,
                options=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=" + ("3" if dtype == gdal.GDT_Float32 else "2")])
            dataset.SetGeoTransform(gt);dataset.SetProjection(source.GetProjection())
            return dataset

        dem = raster(staging / "generalised-dem.tif", 1, gdal.GDT_Float32)
        dem.GetRasterBand(1).WriteArray(general)
        dem.GetRasterBand(1).SetUnitType("m")
        dem.FlushCache()
        mask = raster(staging / "water-core.tif", 1, gdal.GDT_Byte)
        mask.GetRasterBand(1).WriteArray(water.astype(np.uint8));mask = None
        water_cells = int(water.sum())
        del water
        dy, dx = np.gradient(general, resolution)
        exaggeration = cfg["vertical"]["exaggeration"]
        length = np.sqrt(1 + (dx * exaggeration) ** 2 + (dy * exaggeration) ** 2)
        normal_path = staging / "normals.tif"
        normals = raster(normal_path, 3, gdal.GDT_UInt16)
        for band in range(1, 4):
            component = (-dx * exaggeration if band == 1 else dy * exaggeration if band == 2 else np.ones_like(dx)) / length
            encoded = np.rint(np.clip(component * 0.5 + 0.5, 0, 1) * 65535).astype(np.uint16)
            normals.GetRasterBand(band).WriteArray(encoded)
        normals = None
        del dx, dy, length, component, encoded
        image = gdal.Translate(str(staging / "world-normals.png"), str(normal_path), format="PNG")
        image = None
        normal_path.unlink()
        bounds = export["terrain_bbox"]
        frame = export["render_frame_bbox"]
        step = settings["mesh_spacing_m"]
        columns = int(np.ceil((bounds[2] - bounds[0]) / step)) + 1
        rows = int(np.ceil((bounds[3] - bounds[1]) / step)) + 1
        # Evaluate vertices in strips to keep full-map memory use bounded.
        heights = np.empty((rows, columns), dtype=np.float32)
        x = np.linspace(-0.5, source.RasterXSize - 0.5, columns)
        y = np.linspace(-0.5, source.RasterYSize - 0.5, rows)
        for first in range(0, rows, 128):
            yy, xx = np.meshgrid(y[first:first + 128], x, indexing="ij")
            heights[first:first + 128] = map_coordinates(general, [yy, xx], order=1,
                mode="nearest", prefilter=False)
        heights.astype("<f4").tofile(staging / "heights.f32")
        del heights, xx, yy

        # Lighting masks vary over 50–100 m. Store them on a 10–20 m grid and
        # renormalise after upsampling, avoiding large native-resolution mask arrays.
        mask_step = settings["lighting_mask_smoothing_m"] / 5
        cols = round((bounds[2] - bounds[0]) / mask_step)
        nrows = round((bounds[3] - bounds[1]) / mask_step)
        coarse_ds = gdal.Translate("", dem, format="MEM", width=cols, height=nrows, resampleAlg="average")
        coarse = coarse_ds.ReadAsArray()
        cgt = coarse_ds.GetGeoTransform()
        cdy, cdx = abs(cgt[5]), cgt[1]
        macro = gaussian_filter(coarse, sigma=(settings["lighting_mask_smoothing_m"] / (2 * cdy),
                                              settings["lighting_mask_smoothing_m"] / (2 * cdx)))
        sy, sx = np.gradient(macro, cdy, cdx)
        normal = np.stack([-sx * exaggeration, sy * exaggeration, np.ones_like(sx)])
        normal /= np.linalg.norm(normal, axis=0)
        slope = np.sqrt(normal[0] ** 2 + normal[1] ** 2)
        el = np.radians(settings["lighting_elevation_degrees"])
        scores = []
        for angle in settings["lighting_azimuths_degrees"]:
            az = np.radians(angle)
            light = [np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)]
            illumination = np.einsum("i,ijk->jk", light, normal)
            scores.append(np.abs(illumination - np.sin(el)) / (slope + 0.03))
        scores = np.stack(scores) * settings["lighting_selection_strength"]
        weights = np.exp(scores - scores.max(axis=0));weights /= weights.sum(axis=0)
        weights = np.stack([gaussian_filter(w, (settings["lighting_mask_smoothing_m"] / cdy,
                                                settings["lighting_mask_smoothing_m"] / cdx)) for w in weights])
        weights /= weights.sum(axis=0)
        lo_contrast, hi_contrast = settings["aerial_contrast_range"]
        aerial = lo_contrast + (hi_contrast - lo_contrast) * np.clip((coarse - low) / (high - low), 0, 1)
        masks = gdal.GetDriverByName("GTiff").Create(str(staging / "tonal-masks.tif"),
            cols, nrows, 4, gdal.GDT_Float32, options=["COMPRESS=DEFLATE", "PREDICTOR=3"])
        masks.SetGeoTransform(cgt);masks.SetProjection(source.GetProjection())
        for band in range(3):masks.GetRasterBand(band + 1).WriteArray(weights[band])
        masks.GetRasterBand(4).WriteArray(aerial);masks = None
        assert np.allclose(weights.sum(axis=0), 1, atol=1e-6)
        dem = None
        assert file_hash(source_path) == checksum
        metadata = {"config": cfg, "rows": rows, "columns": columns,
            "terrain_bbox": bounds, "render_frame_bbox": frame, "origin": cfg["blender"]["origin"],
            "native_resolution_m": resolution, "source_sha256": checksum,
            "heights_sha256": file_hash(staging / "heights.f32"),
            "normals_sha256": file_hash(staging / "world-normals.png"),
            "aerial_reference_elevations_m": [float(low), float(high)],
            "generalisation_delta_range_m": delta_range, "water_core_cells": water_cells,
            "source_unchanged": True,
            "methods": ["Finer Gaussian generalisation with mid-scale ridge enhancement",
                "Native-resolution world-space normal texture includes the recorded Z exaggeration",
                "Three local-lighting passes; no cast shadows or specular reflection",
                "Nearest-value derivative/filter boundary treatment where external context is unavailable"],
            "water_method": "Largest connected elevation-window component; inferred water core, not a surveyed shoreline" if water_cells else None,
            "limitations": ([text for text in export["limitations"] if not text.startswith("Render settings")]
                if isinstance(export.get("limitations"), list) else
                export.get("limitations", "No terrain context north of Batlow 2 m AOI"))}
        (staging / "map.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        (staging / "config.toml").write_text(config_text, encoding="utf-8")
        staging.rename(final)
    except Exception:
        shutil.rmtree(staging)
        raise
    print(json.dumps({k: v for k, v in metadata.items() if k != "config"}, indent=2))
    return metadata
