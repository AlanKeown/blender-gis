---
title: 01 Shaded-relief map
---

|                             |                                                                                                 |
| --------------------------- | ----------------------------------------------------------------------------------------------- |
| **Group**                   | Terrain & cartography                                                                           |
| **Showcases**               | Cartographic relief rendering; DEM → displacement; orthographic map camera                      |
| **Level**                   | Introductory                                                                                    |
| **Status**                  | Planned                                                                                         |
| **Data**                    | DEM (Copernicus GLO-30, SRTM, or 1–5 m LiDAR DEM from ELVIS for Australian sites); AOI boundary |
| **Tools**                   | QGIS / GDAL, Blender (Cycles), optional BlenderGIS                                              |
| **Suggested code location** | `pipeline/projects/01-shaded-relief/`                                                           |

## Goal

Produce a print-quality, exaggerated shaded-relief map of a mountain range or catchment, in the tradition of hand-drawn relief cartography, and export it at a known scale.

## Demonstrations

This project includes three demonstrations of the workflow below. Their working
directories and QGIS projects are set up outside the Git repository. Elevation data
and hillshade are loaded; Blender renders are still planned.

| Demonstration                | Windows working directory                                                   | Status  |
| ---------------------------- | --------------------------------------------------------------------------- | ------- |
| **01.1 Batlow**              | `C:\Projects\GISData\blender-gis\01-shaded-relief\01.1-batlow`              | Planned |
| **01.2 Lobs Hole**           | `C:\Projects\GISData\blender-gis\01-shaded-relief\01.2-lobs-hole`           | Planned |
| **01.3 Blowering Reservoir** | `C:\Projects\GISData\blender-gis\01-shaded-relief\01.3-blowering-reservoir` | Planned |

From WSL, the same directories are available under
`/mnt/c/Projects/GISData/blender-gis/01-shaded-relief/`, with the same directory names.

Keep each demonstration's inputs, derived data, working scenes and full-resolution
renders in its own working directory. Portable scripts and configs belong under
`pipeline/projects/01-shaded-relief/`, with a separate config for each demonstration
so its AOI, CRS, origin and render settings can be reproduced. Store machine-specific
paths in `config/local.toml`; see [Repository](/setup/repository/) and
[Conventions](/guide/conventions/).

### QGIS project setup

Each working directory contains a saved QGIS project:

| Demonstration            | Project file                   |
| ------------------------ | ------------------------------ |
| 01.1 Batlow              | `01.1-batlow.qgz`              |
| 01.2 Lobs Hole           | `01.2-lobs-hole.qgz`           |
| 01.3 Blowering Reservoir | `01.3-blowering-reservoir.qgz` |

All three use **GDA2020 / MGA zone 55 (EPSG:7855)**, metre distance units,
square-metre area units and relative project data paths. Each has layer groups for
**AOI**, **Source data**, **Derived terrain** and **Blender exports**, and sibling
`raw/`, `derived/` and `results/` directories for working files.

The projects were saved and reopened to verify their CRS and valid elevation layers.
They open at the supplied tile coverage, with elevation colours and north-west
hillshade (azimuth 315°, altitude 35°). PNG previews are saved in each `results/`
directory as `<source-name>-qgis-preview.png`.

### Loaded elevation data

Source files remain under `C:\Projects\GISData\blender-gis\sources\elevation\`.
Virtual mosaics (`derived/*-source-mosaic.vrt`) reference the original tiles without
copying them. Keep the source directories available: the projects are not self-contained,
and the VRTs currently reference the Windows source paths.

| Demonstration            | Source directory | NSW DEM tiles loaded                                                      |
| ------------------------ | ---------------- | ------------------------------------------------------------------------- |
| 01.1 Batlow              | `batlow`         | 12 × 1 m in the original mosaic; 18 × 2 m, plus 18 resampled infill tiles |
| 01.2 Lobs Hole           | `lobs-hole`      | 36 × 2 m                                                                  |
| 01.3 Blowering Reservoir | `blowering`      | 25 × 2 m                                                                  |

The NSW tiles use **GDA94 / MGA zone 55 (EPSG:28355)**. QGIS transforms their display
into the project's **EPSG:7855** CRS; the mosaics have not been reprojected for Blender.
Each project explicitly saves the **GDA94 to GDA2020 (1), EPSG:8048** seven-parameter
conformal operation between EPSG:28355 and EPSG:7855, with fallback disabled. This
avoids the coordinate-operation selection dialog when loading or rendering the tiles.
It applies to horizontal coordinates; AHD elevations remain unchanged. This choice is
for the terrain demonstrations, not a validation of survey accuracy. For survey work,
confirm whether the original positioning used GNSS or local survey control and review
[NSW transformation guidance](https://www.nsw.gov.au/environment-land-and-water/surveying/geodesy-and-geocentric-datum-of-australia/transformation-methods)
to determine whether a distortion grid is required.

The supplied NSW metadata identifies the vertical datum as **AHD71 using a local geoid
model**. The mosaics retain the source no-data value of `-9999`.

Blowering also includes the supplied Geoscience Australia 1-second DEM, smoothed DEM
and hydro-enforced DEM as comparison layers, switched off by default. These files report
EPSG:7855 and approximately 25.3 × 30.7 m pixels.

The original Batlow 2 m mosaic has a gap between the southern strip and northern
coverage. A derived DEM now fills it using resampled 1 m data (see below). The original
Blowering mosaic retains its no-data patches; a separate water-filled DEM is now
available (see below). Choose an AOI and address any remaining coverage needs before
exporting a reprojected DEM for Blender.

Each original empty project was backed up as `<project>.qgz.pre-elevation` before
loading the data.

## Why Blender

Cycles computes real cast shadows and soft ambient occlusion. A GIS hillshade only models local illumination per cell, so the Blender version reads as a physical surface.

## Workflow

1. **GIS:** reproject the DEM to the project CRS, clip to the AOI plus a margin, fill voids, and export as Float32 GeoTIFF. Record min/max elevation.
2. **GIS (optional):** export a 16-bit normalised PNG for a pure-displacement build, and a hypsometric tint or land-cover raster at the same extent.
3. **Blender:** add a plane sized to the DEM extent in metres; use _Subdivision_ (adaptive at render time in Cycles) or a dense grid; add a _Displace_ modifier using the DEM image (Non-Color, Extend), with strength = (max − min) × exaggeration.
4. **Light:** a Sun lamp at 25–35° elevation from the north-west (the cartographic convention), with a small angle for soft shadows; optionally a faint fill.
5. **Camera:** orthographic, top-down, ortho scale equal to the AOI width; render resolution chosen for the print size at 300 dpi.
6. **Composite:** multiply the relief over a tint layer in Blender's compositor or in QGIS.

## Key techniques

- Adaptive subdivision / microdisplacement
- Image texture colour space = Non-Color
- Orthographic camera scale ↔ map scale
- Sun angle conventions for relief

## Pitfalls

- 8-bit heightmaps produce visible terracing
- Edge artefacts if the DEM isn't padded beyond the AOI
- Vertical exaggeration must be recorded, or the map misleads

## Outputs

High-resolution PNG/TIFF; optional georeferenced GeoTIFF via BlenderGIS (see project 18)

## Results

### 01.1 Batlow

#### Process so far

Loaded the supplied elevation tiles and displayed them in GDA2020 / MGA zone 55. Filled gaps in the 2 m model using additional 1 m data averaged to 2 m, preserving existing valid elevations. Added elevation colours and hillshade, and verified complete coverage of the intended 10 × 10 km area.

#### Processing details

`DATA_97617.zip` provides 18 Yarrangobilly 2013 1 m tiles covering the missing 2 m
positions. Ten tiles and ten metadata files were newly extracted into the Batlow
`DEM/1 Metre/` source directory; eight tiles and their metadata were already present
and were verified identical. All extracted archive files were checked using SHA-256.
The original 1 m mosaic retains its original tile list and extent.

Each of the 18 archive tiles was averaged from aligned 2 × 2 source cells to a
**2 m Float32 GeoTIFF**, ignoring source no-data cells. These resampled tiles supply
only missing cells in the original 2 m mosaic; existing valid 2 m elevations take
priority. The native **EPSG:28355** grid is retained and QGIS displays it in EPSG:7855.

| Output, relative to the working directory     | Purpose                                                          |
| --------------------------------------------- | ---------------------------------------------------------------- |
| `derived/DATA_97617-resampled-2m/`            | 18 resampled tiles, kept separate from measured 2 m source tiles |
| `derived/batlow-2m-infilled.vrt`              | Composite with original 2 m data taking priority                 |
| `derived/batlow-2m-infilled.tif`              | Combined 2 m DEM displayed in the project                        |
| `derived/batlow-2m-infill-mask.tif`           | Provenance: 0 = no-data, 1 = original 2 m, 2 = resampled 1 m     |
| `derived/batlow-2m-infill-audit.json`         | Extraction, method, cell counts and validation record            |
| `results/batlow-2m-infilled-qgis-preview.png` | QGIS preview                                                     |
| `01.1-batlow.qgz.pre-DATA_97617`              | Project backup before infill                                     |

**Validation:** all 18,000,000 original valid 2 m cells are unchanged. Resampling was
independently checked against the average of each valid 2 × 2 source block. The infill
supplies 17,999,996 cells. Four no-data cells remain at the outer western edge, outside
the intended 10 × 10 km extent; there are **zero missing cells within that extent**.
The full mosaic is retained, rather than clipped.

The shared model centre is **E 604000, N 6069000 in EPSG:28355**, the midpoint of the
original 1 m coverage. Intended model bounds in that source CRS are:

| Model           | West   | South   | East   | North   |
| --------------- | ------ | ------- | ------ | ------- |
| 1 m: 5 × 5 km   | 601500 | 6066500 | 606500 | 6071500 |
| 2 m: 10 × 10 km | 599000 | 6064000 | 609000 | 6074000 |

The infilled elevation and hillshade layers are visible in the saved project. Original
layers and the provenance mask remain available but switched off. The saved view shows
the intended 10 km area. Different acquisition dates (2013 infill versus 2017/2018
original 2 m data) may cause seams or temporal differences; no blending or adjustment
of the original values was applied.

The reproducible QGIS Python script is
[`pipeline/projects/01-shaded-relief/01.1-batlow/infill_2m.py`](https://github.com/AlanKeown/blender-gis/blob/main/pipeline/projects/01-shaded-relief/01.1-batlow/infill_2m.py).
It requires GDAL and NumPy and refuses to overwrite derived outputs. Blender render
planned.

### 01.2 Lobs Hole

#### Process so far

Combined the supplied 2 m elevation tiles into a virtual mosaic and displayed them in GDA2020 / MGA zone 55. Added elevation colours and hillshade and checked that all source layers load correctly.

_QGIS elevation and hillshade preview saved in the working directory. Blender render planned._

### 01.3 Blowering Reservoir

#### Process so far

Combined the supplied 2 m elevation tiles and displayed them in GDA2020 / MGA zone 55. Filled four gaps over the reservoir with an estimated flat water surface at 370.7 m AHD, preserving existing valid elevations. Added elevation colours and hillshade and retained a mask identifying the filled cells.

#### Processing details

The four no-data patches were inspected against Esri World Imagery and adjacent valid
DEM pixels. All fall over reservoir water, including the 48-cell strip at the dataset
boundary. A separate DEM fills only these cells with a constant **370.7 m AHD**,
estimated from surrounding valid water elevations. This is a synthetic water surface,
not bathymetry or a verified historical reservoir level. The imagery check establishes
land/water context, not the shoreline at the LiDAR acquisition date.

| Output, relative to the working directory         | Purpose                                                                         |
| ------------------------------------------------- | ------------------------------------------------------------------------------- |
| `derived/blowering-2m-water-filled.tif`           | Filled Float32 DEM; native 2 m EPSG:28355 grid retained                         |
| `derived/blowering-2m-water-fill-mask.tif`        | Byte mask: 1 = synthetic water fill, 0 = unchanged original cell                |
| `derived/blowering-2m-water-fill-audit.json`      | Patch extents, surrounding elevation statistics, imagery URL, method and checks |
| `results/blowering-water-filled-qgis-preview.png` | QGIS preview with the gaps closed                                               |
| `01.3-blowering-reservoir.pre-water-fill.qgz`     | Project backup before adding the filled layers                                  |

**Validation:** 70,567 cells (282,268 m²) filled across four patches; zero no-data cells
remain. Every original valid cell is unchanged, and all filled cells have the same
height. Across the valid pixels within 10 m of the gaps, the median absolute difference
from the chosen level is 0.050 m and the 95th percentile is 0.141 m. A few original
pixels differ by up to 1.227 m; their values have been preserved. The QGIS hillshade
preview was checked for visible gap-edge artefacts.

The saved project displays the filled elevation and hillshade layers. The original
layers and fill mask are switched off but retained for comparison. Project CRS remains
EPSG:7855, using the saved EPSG:8048 operation for the native EPSG:28355 rasters.

The reproducible script is
[`pipeline/projects/01-shaded-relief/01.3-blowering-reservoir/fill_water.py`](https://github.com/AlanKeown/blender-gis/blob/main/pipeline/projects/01-shaded-relief/01.3-blowering-reservoir/fill_water.py).
It runs in QGIS Python with the Blowering project open, requires GDAL, NumPy and SciPy,
checks the expected four patch sizes and refuses to overwrite existing outputs.

Blender render planned.

## Data and licences

| Demonstration            | Dataset                                                                         | Source                                                       | Licence                                      |
| ------------------------ | ------------------------------------------------------------------------------- | ------------------------------------------------------------ | -------------------------------------------- |
| 01.1 Batlow              | Tumut 2013 / Yarrangobilly 2013, 1 m; Tumut 2017 / Yarrangobilly 2018, 2 m DEMs | Supplied NSW Spatial Services tiles and metadata             | Confirm supplied licence before publication  |
| 01.2 Lobs Hole           | Yarrangobilly 2018, 2 m DEM                                                     | Supplied NSW Spatial Services tiles and metadata             | Confirm supplied licence before publication  |
| 01.3 Blowering Reservoir | Tumut 2017, 2 m DEM; three GA 1-second comparison DEMs                          | Supplied NSW Spatial Services and Geoscience Australia files | Confirm supplied licences before publication |

## Notes

_Build log, settings that mattered, and any AI-assisted steps._
