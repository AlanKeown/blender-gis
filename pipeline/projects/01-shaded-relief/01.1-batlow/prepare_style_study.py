"""QGIS Python: prepare_style_study(WORKDIR, config_text).

Derive a cartographic generalisation without modifying the authoritative DEM.
The 3 km comparison crop has identical EPSG:7855 footprints for all treatments.
"""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import tomllib

import numpy as np
from osgeo import gdal
from scipy.ndimage import gaussian_filter, map_coordinates, label


def prepare_style_study(working_directory, config_text):
    directory = Path(working_directory)
    cfg = tomllib.loads(config_text)
    study = cfg["style_study"]
    final = directory / "results" / study.get("output_directory", "batlow-style-study")
    if final.exists():
        raise FileExistsError(final)
    source_path = directory / cfg["raster"]["output_directory"] / "terrain.tif"
    export = json.loads(source_path.with_name("export.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    assert digest == export["terrain_sha256"]
    assert study["crs"] == cfg["aoi"]["crs"]
    west, south, east, north = study["crop_bbox"]
    pad = study["padding_m"]
    bounds = [west - pad, south - pad, east + pad, north + pad]
    resolution = cfg["raster"]["resolution_m"]
    halo = int(max(study["generalisation_sigma_m"]) * 4)
    process_bounds = [bounds[0] - halo, bounds[1] - halo,
                      bounds[2] + halo, bounds[3] + halo]
    source = gdal.Warp("", str(source_path), format="MEM", outputBounds=process_bounds,
                       xRes=resolution, yRes=resolution, resampleAlg="bilinear", dstNodata=-9999)
    values = source.ReadAsArray()
    assert np.isfinite(values).all() and not (values == -9999).any()
    assert study["generalisation_weights"] == [0.8, 0.2]
    generalised = sum(weight * gaussian_filter(values, sigma=sigma / resolution, mode="nearest")
        for sigma, weight in zip(study["generalisation_sigma_m"], study["generalisation_weights"]))
    water = np.zeros(values.shape, dtype=bool)
    if "preserve_water_level_m" in study:
        candidates = np.abs(values - study["preserve_water_level_m"]) <= study["water_level_tolerance_m"]
        components, _ = label(candidates)
        areas = np.bincount(components.ravel());areas[0] = 0
        water = components == int(areas.argmax())
        assert int(water.sum()) * resolution ** 2 > 100000
        generalised[water] = values[water]
    inset = halo // resolution
    generalised = generalised[inset:-inset, inset:-inset]
    original = values[inset:-inset, inset:-inset]
    water = water[inset:-inset, inset:-inset]
    step = study["mesh_spacing_m"]
    columns = int(round((bounds[2] - bounds[0]) / step)) + 1
    rows = int(round((bounds[3] - bounds[1]) / step)) + 1
    xx, yy = np.meshgrid(np.linspace(-0.5, generalised.shape[1] - 0.5, columns),
                         np.linspace(-0.5, generalised.shape[0] - 0.5, rows))
    heights = map_coordinates(generalised, [yy, xx], order=1, mode="nearest", prefilter=False)
    staging = Path(tempfile.mkdtemp(prefix=".style-study-", dir=final.parent))
    try:
        heights.astype("<f4").tofile(staging / "heights.f32")
        dem = gdal.GetDriverByName("GTiff").Create(str(staging / "generalised-dem.tif"),
            generalised.shape[1], generalised.shape[0], 1, gdal.GDT_Float32,
            options=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=3"])
        dem.SetProjection(source.GetProjection())
        dem.SetGeoTransform([bounds[0], resolution, 0, bounds[3], 0, -resolution])
        dem.GetRasterBand(1).WriteArray(generalised)
        dem.GetRasterBand(1).SetUnitType("m")
        dem = None
        master = None
        if study.get("baseline_mode", "existing") == "render":
            original.astype("<f4").tofile(staging / "detailed-heights.f32")
        else:
            master = directory / "results" / "batlow-10km-2m-print-georeferenced.tif"
            baseline = gdal.Warp(str(staging / "A-current.tif"), str(master),
                outputBounds=study["crop_bbox"], width=study["resolution"][0],
                height=study["resolution"][1], resampleAlg="bilinear",
                creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=2"])
            baseline = None
        # Evaluate all compositing masks at the exact output-pixel centres.
        nx, ny = study["resolution"]
        x = west + (np.arange(nx) + 0.5) * (east - west) / nx
        y = north - (np.arange(ny) + 0.5) * (north - south) / ny
        xx, yy = np.meshgrid((x - bounds[0]) / resolution - 0.5, (bounds[3] - y) / resolution - 0.5)
        elevation = map_coordinates(generalised, [yy, xx], order=1, mode="nearest", prefilter=False)
        dy, dx = np.gradient(gaussian_filter(generalised,
            sigma=study["lighting_mask_smoothing_m"] / (2 * resolution)), resolution)
        # Raster row direction is south: convert derivatives to east/north coordinates.
        normals = np.stack([-dx * cfg["vertical"]["exaggeration"],
                             dy * cfg["vertical"]["exaggeration"], np.ones_like(dx)])
        normals /= np.linalg.norm(normals, axis=0)
        slope = np.sqrt(normals[0] ** 2 + normals[1] ** 2)
        el = np.radians(study["lighting_elevation_degrees"])
        contrasts = []
        for azimuth in study["lighting_azimuths_degrees"]:
            az = np.radians(azimuth)
            light = [np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)]
            illumination = np.einsum("i,ijk->jk", light, normals)
            contrasts.append(np.abs(illumination - np.sin(el)) / (slope + 0.03))
        scores = np.stack(contrasts) * study["lighting_selection_strength"]
        weights = np.exp(scores - scores.max(axis=0))
        weights /= weights.sum(axis=0)
        weights = np.stack([gaussian_filter(w, study["lighting_mask_smoothing_m"] / resolution)
                            for w in weights])
        weights /= weights.sum(axis=0)
        masks = np.stack([map_coordinates(w, [yy, xx], order=1, mode="nearest", prefilter=False)
                          for w in weights])
        full = gdal.Open(str(source_path)).ReadAsArray()[::16, ::16]
        low, high = np.percentile(full, [10, 90])
        lo_contrast, hi_contrast = study["aerial_contrast_range"]
        aerial = lo_contrast + (hi_contrast - lo_contrast) * np.clip((elevation - low) / (high - low), 0, 1)
        assert np.allclose(masks.sum(axis=0), 1, atol=1e-6)
        np.savez_compressed(staging / "composite-masks.npz", weights=masks.astype(np.float32),
                            aerial=aerial.astype(np.float32),
                            water=map_coordinates(water.astype(np.float32), [yy, xx],
                                order=0, mode="nearest", prefilter=False) > 0.5)
        metadata = {"config": cfg, "rows": rows, "columns": columns,
            "terrain_bbox": bounds, "render_frame_bbox": study["crop_bbox"],
            "origin": cfg["blender"]["origin"],
            "source_terrain_sha256": digest,
            "heights_sha256": hashlib.sha256((staging / "heights.f32").read_bytes()).hexdigest(),
            "baseline_master_sha256": hashlib.sha256(master.read_bytes()).hexdigest() if master else None,
            "native_resolution_m": resolution,
            "detailed_rows": original.shape[0], "detailed_columns": original.shape[1],
            "detailed_bbox": [bounds[0] + resolution / 2, bounds[1] + resolution / 2,
                              bounds[2] - resolution / 2, bounds[3] - resolution / 2],
            "detailed_heights_sha256": hashlib.sha256((staging / "detailed-heights.f32").read_bytes()).hexdigest() if not master else None,
            "water_core_cells_preserved": int(water.sum()),
            "water_core_method": "Largest connected area within configured elevation window; inferred core only, not a surveyed shoreline" if water.any() else None,
            "aerial_reference_elevations_m": [float(low), float(high)],
            "source_unchanged": hashlib.sha256(source_path.read_bytes()).hexdigest() == digest,
            "method": "B: generalised Cycles surface; C: locally weighted shadow-free directional passes and elevation-dependent contrast",
            "limitations": "Gaussian generalisation is a first study, not manual ridge editing. C models slope shading without cast shadows; geographically important small features may be suppressed."}
        assert metadata["source_unchanged"]
        (staging / "study.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        (staging / "config.toml").write_text(config_text, encoding="utf-8")
        staging.rename(final)
    except Exception:
        shutil.rmtree(staging)
        raise
    print(json.dumps(metadata, indent=2))
    return metadata
