---
title: 01 Shaded-relief map
---

|                             |                                                                                                 |
| --------------------------- | ----------------------------------------------------------------------------------------------- |
| **Group**                   | Terrain & cartography                                                                           |
| **Showcases**               | Cartographic relief rendering; DEM → displacement; orthographic map camera                      |
| **Level**                   | Introductory                                                                                    |
| **Status**                  | In progress — all four model style studies complete; Batlow 2 m A2 baseline complete            |
| **Data**                    | DEM (Copernicus GLO-30, SRTM, or 1–5 m LiDAR DEM from ELVIS for Australian sites); AOI boundary |
| **Tools**                   | QGIS / GDAL, Blender (Cycles), optional BlenderGIS                                              |
| **Suggested code location** | `pipeline/projects/01-shaded-relief/`                                                           |

## Goal

Produce a print-quality, exaggerated shaded-relief map of a mountain range or catchment, in the tradition of hand-drawn relief cartography, and export it at a known scale.

## Demonstrations

This project includes three demonstrations of the workflow below. Their working
directories and QGIS projects are set up outside the Git repository. Elevation data
and hillshade are loaded; Batlow's 2 m Blender render and A2 print map are complete.
Three-way Blender crop studies are also complete for Batlow 1 m, Lobs Hole and Blowering.

The completed A2 map is the technical baseline. The hand-drawn cartographic treatment
is being evaluated through the crop studies; full-map cartographic prints remain the
next stage.

| Demonstration                | Windows working directory                                                   | Status                                             |
| ---------------------------- | --------------------------------------------------------------------------- | -------------------------------------------------- |
| **01.1 Batlow**              | `C:\Projects\GISData\blender-gis\01-shaded-relief\01.1-batlow`              | 2 m A2 baseline; both model style studies complete |
| **01.2 Lobs Hole**           | `C:\Projects\GISData\blender-gis\01-shaded-relief\01.2-lobs-hole`           | DEM export and style study complete                |
| **01.3 Blowering Reservoir** | `C:\Projects\GISData\blender-gis\01-shaded-relief\01.3-blowering-reservoir` | DEM export and style study complete                |

From WSL, the same directories are available under
`/mnt/c/Projects/GISData/blender-gis/01-shaded-relief/`, with the same directory names.

### Results at a glance

| Model         | DEM export / model extent          | Completed print or comparison               | Study print scale | Study directory, relative to its working directory |
| ------------- | ---------------------------------- | ------------------------------------------- | ----------------- | -------------------------------------------------- |
| Batlow 2 m    | 10 × 10 km, plus available context | A2 baseline map; A/B/C study of a 3 km crop | 1:25,000          | `results/batlow-style-study/`                      |
| Batlow 1 m    | 5 × 5 km, plus 450 m context       | A/B/C study of a 1.5 km crop                | 1:12,500          | `results/batlow-1m-style-study/`                   |
| Lobs Hole 2 m | 12 × 12 km source coverage         | A/B/C study of a 3 km crop                  | 1:25,000          | `results/lobs-hole-style-study/`                   |
| Blowering 2 m | 10 × 10 km source coverage         | A/B/C study of a 3 km crop                  | 1:25,000          | `results/blowering-style-study/`                   |

**Review all four:** open
`C:\Projects\GISData\blender-gis\01-shaded-relief\01.1-batlow\results\shaded-relief-style-studies.pdf`.
Print **A3 landscape at 100% / actual size**, with fit-to-page disabled. Each panel
is 120 mm wide and each page states its scale. The full Batlow 2 m baseline is
`01.1-batlow/results/batlow-10km-2m-A2-25000.pdf`, printed on A2 at 100%.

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
into the project's **EPSG:7855** CRS; the original mosaics retain their native CRS.
Separate Float32 exports in EPSG:7855 now serve all four Blender model studies.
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
available (see below). Both Batlow model AOIs and the supplied Lobs Hole and Blowering
coverage have now been exported separately for Blender, with zero missing cells.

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

Prepared the 10 × 10 km / 2 m Blender hand-off: saved the AOI, reprojected the infilled
DEM into EPSG:7855, and exported a validated Float32 GeoTIFF with its config and audit.
Built and rendered the first Blender scene from this export using a 10 m preview mesh.
Then rendered the print version with 4 m geometry and 2 m residual surface detail,
and exported a 40 cm square map at 1:25,000 on A2.
The separate 5 × 5 km / 1 m hand-off and a three-way Blender crop study are also complete.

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
It requires GDAL and NumPy and refuses to overwrite derived outputs.

#### Blender hand-off: 10 × 10 km / 2 m

The export is saved under `derived/blender-10km-2m/` in the Batlow working directory:

| File          | Purpose                                                                        |
| ------------- | ------------------------------------------------------------------------------ |
| `terrain.tif` | Float32 DEM in EPSG:7855, bilinear resampling at 2 m; AHD heights retained     |
| `aoi.gpkg`    | Original 10 km source boundary transformed into EPSG:7855                      |
| `config.toml` | Snapshot of portable AOI, raster, origin and proposed render settings          |
| `export.json` | Actual extent, elevation range, coordinate operation, checksums and validation |

The render frame is a **10,000 × 10,000 m square** centred on the transformed source
centre: **E 604000.531449, N 6069001.429144** in EPSG:7855. Its corners differ from the
transformed source AOI corners by less than 2 mm. The terrain includes **250 m padding
on the west, south and east**, with **no northern padding** because the source coverage
ends there. Northern edge lighting must be checked in the test render.

The exported terrain is **5,250 × 5,125 pixels**, spanning 10,500 × 10,250 m.
Its elevation range is **377.949158–1042.106689 m AHD**. All **26,906,250 cells** are
valid; no-data remains defined as `-9999`. The explicit EPSG:8048 horizontal operation
matches QGIS at the four corners and centre; no vertical datum transformation is applied.
Bilinear resampling changes cell values, while the source DEM's SHA-256 is unchanged.

The shared Blender origin is **[604000, 6069000, 0] in EPSG:7855**, with one Blender unit
equal to one metre. Subtract that origin before building geometry. Proposed first-render
settings are **1.5× vertical exaggeration**, sun azimuth **315°**, elevation **30°**, and
a **1024 × 1024** preview. These settings were used for the first render below.

The saved QGIS project includes the AOI and exported DEM as switched-off layers, retaining
the existing elevation and hillshade view. The project was backed up as
`01.1-batlow.qgz.pre-blender-10km-2m` and reopened separately to verify all layers.

Portable files are in `pipeline/projects/01-shaded-relief/01.1-batlow/`:
`config.toml` and `prepare_blender_dem.py`. Run the script in QGIS Python with the saved,
unmodified Batlow project open; it reads the sibling config and refuses to overwrite
existing outputs. The output directory also contains the exact config used for this run.

#### First Blender preview

![Batlow shaded relief: north-up orthographic Cycles preview with north-west illumination](/images/projects/01-shaded-relief/batlow-10km-2m-preview.webp)

The first **1024 × 1024** preview was rendered in **Blender 5.2.4 LTS / Cycles** with
32 samples and denoising. The scene has a north-up orthographic camera covering exactly
10 km, a 315° / 30° sun, neutral grey terrain and soft world fill. Vertical exaggeration
is **1.5×**, applied explicitly as the terrain object's Z scale.

For this preview, the **2 m DEM is sampled onto a 10 m mesh** with 1,078,326 vertices
and 1,076,250 quads. Heights use bilinear interpolation, with nearest available elevations
within the outer half source cell. The authoritative DEM remains at 2 m; this scene is
not a full-resolution terrain build or print-quality output.

The rendered image was visually checked: relief and cast shadows are visible, and no
background gap or bright strip is apparent along the unpadded northern edge. This does
not establish shadows from terrain outside the supplied northern coverage. The saved
scene was reopened in a separate background Blender process to check the camera scale,
mesh counts, metre units, exaggeration and sun direction. It has no external image
dependencies.

| Output, relative to the working directory   | Purpose                                                           |
| ------------------------------------------- | ----------------------------------------------------------------- |
| `batlow-10km-2m-preview.blend`              | Self-contained preview scene                                      |
| `batlow-10km-2m-preview.georef.json`        | CRS, local origin, extent and exaggeration                        |
| `results/batlow-10km-2m-preview.png`        | 16-bit RGB render                                                 |
| `results/batlow-10km-2m-preview.json`       | Render settings, geometry counts and checksums                    |
| `results/batlow-10km-2m-preview.log`        | Background Blender build and render log                           |
| `derived/blender-10km-2m/preview-mesh-10m/` | Sampled heights, mesh metadata and executed build-script snapshot |

To reproduce, use `prepare_preview_mesh.py` from the Batlow pipeline directory in QGIS
Python, calling `prepare_preview_mesh(working_directory)`. Then run Blender with:

```text
blender --background --factory-startup --python-exit-code 1 --python build_preview.py -- WORKDIR
```

`WORKDIR` is the Batlow working directory, and `build_preview.py` is the sibling portable
script. Both scripts refuse to overwrite their outputs. Background rendering was used
because the live Blender MCP connection was unavailable.

#### A2 print map — 1:25,000

![Batlow A2 print layout with shaded relief, north arrow, scale bar and source information](/images/projects/01-shaded-relief/batlow-10km-2m-A2-print.webp)

The print map covers the same 10 km square in a **400 × 400 mm map frame**, on a
**420 × 594 mm A2 portrait page**. Print the PDF at **100% / actual size**, with
fit-to-page disabled, to preserve **1:25,000**. The layout includes a 2 km scale bar,
north arrow, datum, source information and the **1.5× vertical exaggeration** statement.

The **4,724 × 4,724 pixel, 16-bit RGB** master was rendered with **128 Cycles samples**,
denoising and the approved 315° / 30° sunlight. It provides **299.974 dpi** when placed
at 400 mm; the fractional difference from 300 dpi comes from rounding to whole pixels.
Rendering used the NVIDIA GPU through OptiX.

To fit available memory, the terrain uses **4 m geometry** (6,733,064 vertices and
6,727,875 quads), with a **2 m, 16-bit residual bump texture** for finer surface shading.
The residual is the DEM minus the interpolated geometry heights, avoiding duplicate
slopes. Its quantisation interval is about **0.000116 m**. Fine detail affects shading;
cast shadows and silhouettes follow the 4 m geometry. The texture is packed into the
saved scene. The original 2 m DEM is unchanged.

The final PDF was rasterised and visually checked, including its northern edge.
No background gap is apparent; shadows from terrain beyond the northern data boundary
remain unavailable. Acquisition seams have not been blended. The PDF records the pending
source-licence confirmation.

The QGIS project contains the georeferenced render and a saved **Batlow — A2 / 1-25000**
layout. The portable PDF export script corrects Qt/QGIS's small physical-size rounding:
the initial map frame measured 400.07138 mm, then was normalised to 400 mm with an exact
A2 page box. Use the finished PDF below for printing; the original exporter PDF is kept
for audit. The project backup is `01.1-batlow.qgz.pre-A2-print`.

| Output, relative to the working directory        | Purpose                                                         |
| ------------------------------------------------ | --------------------------------------------------------------- |
| `results/batlow-10km-2m-A2-25000.pdf`            | Finished A2 print map; print at 100%                            |
| `results/batlow-10km-2m-print.png`               | 16-bit master render                                            |
| `results/batlow-10km-2m-print-georeferenced.tif` | Georeferenced render in EPSG:7855                               |
| `batlow-10km-2m-print.blend`                     | Self-contained print scene with packed residual texture         |
| `batlow-10km-2m-print.georef.json`               | Scene CRS, origin, extent and exaggeration                      |
| `results/batlow-10km-2m-print.json`              | Render settings, geometry counts and checksums                  |
| `results/batlow-10km-2m-A2-25000.json`           | Page dimensions, scale, normalisation and checksums             |
| `derived/blender-10km-2m/print-mesh-4m/`         | Geometry heights, residual texture, config and executed scripts |

Portable scripts beside `config.toml` reproduce this stage: call
`prepare_print_assets(working_directory, config_text)` from `prepare_print_assets.py`
in QGIS, then run Blender with `build_print.py` using the same arguments as the preview
command. Keep `build_preview.py` beside it. Finally call
`export_print_layout(working_directory)` from `export_print_layout.py` in QGIS; this also
uses OSGeo4W's `pypdf` to normalise the PDF's physical size. Existing outputs are protected.

#### Cartographic style study

The A2 render above establishes the geometry, scale and print workflow. The goal's
hand-drawn relief character remains an artistic refinement target. A three-way study
compares the existing render with generalisation and manual-inspired tonal treatment:

![Batlow style study comparing the current render, generalised terrain, and cartographic shading](/images/projects/01-shaded-relief/batlow-style-study.webp)

| Treatment              | What changes                                                                                                        | Assessment                                                                                  |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| **A — Current render** | Crop of the existing A2 master, including 2 m residual bump and cast shadows                                        | Detailed technical baseline; small surface features compete with major landforms            |
| **B — Generalised**    | Terrain is an 80% / 20% blend of Gaussian smoothing at σ15 m / σ50 m; reference grey material and lighting retained | Quieter terrain with fewer small irregularities; some ridge definition is softened          |
| **C — Cartographic**   | Generalised terrain with locally blended directional shading, aerial perspective and soft highlight compression     | Closer to manual relief's light background and terrain hierarchy; still a first style study |

All panels show the same **3 × 3 km** footprint, **E 604500–607500, N 6068500–6071500**
in EPSG:7855, with north up and **1.5× vertical exaggeration**. Each is **1,417 × 1,417
pixels**, placed at **120 × 120 mm** on an **A3 landscape comparison PDF**. Print it at
**100% / actual size** to compare all three at **1:25,000**.

B and C use a new generalised surface with 500 m terrain padding and a further 200 m
processing halo. The 4 m mesh has 1,002,001 vertices and 1,000,000 quads. B is a Cycles
render; C combines shadow-free slope-illumination passes computed from the same mesh
normals at **285°, 315° and 345° azimuth**, all at **30° elevation**. Local masks favour
stronger landform contrast and are smoothed over 100 m to avoid abrupt lighting changes.
C omits cast shadows and specular reflections. This helps communicate landform shape,
while departing deliberately from physical illumination.

C's aerial-perspective mask increases contrast from 0.45 to 1.15 across the full DEM's
10th–90th percentile elevation range, approximately **640–934 m AHD**. The highlight
curve retains subtle variation on light-facing slopes. The initial tonal trial, which
clipped many slopes to white, is retained under `tonal-pass-01/` for comparison.

This is an algorithmic study of manual relief principles, not hand-painted artwork.
Smoothing can remove small geographic features; the next stylistic refinement should
check ridge and valley definition at print size. The source DEM, full A2 map and print
scene remain unchanged. The study follows principles illustrated by
[Patterson's manual relief](https://shadedrelief.com/manual_relief/) and
[ETH's local illumination adjustments](https://ikgrelief.ethz.ch/analytical/local-adjustments/).

The working directory's `results/batlow-style-study/` contains `comparison.pdf`,
`comparison.webp`, the three `A-current.png`, `B-generalised.png`, `C-cartographic.png`
panels, matching georeferenced TIFFs, `comparison.qpt`, separate Blender scenes and
lighting passes, config snapshots and audit JSON. Outputs were checked for matching
CRS, extent and pixel dimensions. The finished PDF was rasterised for visual review;
its physical page and panel dimensions are normalised to preserve the stated scale.

Reproduce with `prepare_style_study.py` in QGIS, calling
`prepare_style_study(working_directory, config_text)`, then run
`render_style_study.py` in background Blender using the same command pattern as above.
Finally call `assemble_style_study(working_directory)` from `assemble_style_study.py`
in QGIS. Settings are in the demonstration config's `[style_study]` section.

#### Batlow 5 × 5 km / 1 m style study

![Batlow 1 m comparison of native-grid detail, generalised terrain and cartographic shading](/images/projects/01-shaded-relief/batlow-1m-style-study.webp)

The original 1 m mosaic was reprojected into EPSG:7855 for the recorded 5 km model,
retaining the shared **[604000, 6069000, 0]** origin. The new
`derived/blender-5km-1m/terrain.tif` includes **450 m terrain context** on all sides:
**5,900 × 5,900 Float32 pixels**, zero no-data cells, elevation range
**524.573–985.606 m AHD**. `aoi.gpkg`, `export.json` and the config snapshot accompany it.
The source mosaic and its 12 tile checksums are unchanged.

The study uses a **1.5 × 1.5 km** crop at **E 604500–606000, N 6070000–6071500**,
within that model. Each **1,417-pixel** panel is 120 mm wide at **1:12,500** on A3.
This is the scale of a 5 km model at 40 cm width; it is a crop study rather than a
completed full-model print map.

A is newly rendered with **1 m native-grid geometry** (4,000,000 vertices).
B and C use a **2 m generalised mesh**, with smoothing scales halved to **σ7.5 m / σ25 m**
so their effect on paper matches the 2 m study. Lighting-mask smoothing is 50 m.
All variants retain **1.5× exaggeration** and the three-way method above.
C reduces surface clutter but softens some gullies and ridge transitions.

Files are under `results/batlow-1m-style-study/`; print `comparison.pdf` on A3 at 100%.
The portable config is `pipeline/projects/01-shaded-relief/01.1-batlow/config-1m.toml`.

### 01.2 Lobs Hole

#### Process so far

Combined the supplied 2 m elevation tiles into a virtual mosaic and displayed them in GDA2020 / MGA zone 55. Added elevation colours and hillshade and checked that all source layers load correctly.

#### DEM export and style study

![Lobs Hole comparison of detailed, generalised and cartographic relief](/images/projects/01-shaded-relief/lobs-hole-style-study.webp)

The full **12 × 12 km** source coverage is now exported into EPSG:7855 under
`derived/blender-12km-2m/`: **6,000 × 6,000 Float32 pixels**, zero no-data cells,
**541.864–1232.981 m AHD**. The local origin is **[624000, 6040000, 0]**. No terrain
outside the supplied coverage is added. All 36 source tile checksums are unchanged.

The comparison crop spans **E 620500–623500, N 6040500–6043500** in EPSG:7855,
covering the branching lowland and adjacent ridges. All three **3 × 3 km** panels are
**1,417 × 1,417 pixels**, printed at 120 mm and **1:25,000** on A3.
A uses newly rendered 2 m native-grid geometry; B and C use the same **4 m mesh**,
**σ15 m / σ50 m** generalisation and local-lighting method as the Batlow 2 m study.
Each retains **1.5× exaggeration**.

The stronger relief makes the illumination differences clear. C produces a lighter
cartographic treatment, while fine ridge definition still warrants refinement at print
size. Files are in `results/lobs-hole-style-study/`; the portable config is
`pipeline/projects/01-shaded-relief/01.2-lobs-hole/config.toml`. Full-map print output
remains a later stage.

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

#### DEM export and style study

![Blowering comparison of detailed terrain, generalisation and cartographic shading with a preserved flat-water core](/images/projects/01-shaded-relief/blowering-style-study.webp)

The water-filled DEM is now separately exported into EPSG:7855 under
`derived/blender-10km-2m/`: **5,000 × 5,000 Float32 pixels**, zero no-data cells,
**286.708–1285.856 m AHD**. The local origin is **[615000, 6079000, 0]**. The full
10 km coverage is retained without extra external padding. The water-filled source
file's SHA-256 is unchanged, including the previously documented synthetic gap fill.

The **3 × 3 km** comparison crop spans **E 615000–618000, N 6077500–6080500**,
showing reservoir water and the adjoining slopes. It uses the same **1:25,000**,
1,417-pixel / 120 mm A3 panels as Lobs Hole, with **1.5× exaggeration**.
A uses 2 m native-grid geometry; B and C use 4 m generalised geometry.

To avoid artificial water relief, the largest connected area within **370.7 ± 0.3 m**
in the padded study DEM is treated as an **inferred flat-water core**. Its existing
elevations are retained during generalisation: **1,206,907 source cells** in the
4 km terrain context. C gives its **489,882 output pixels** a uniform light tone.
This is an illustrative mask derived from elevation, not a validated shoreline or
new historical reservoir-level estimate. Shoreline transition pixels remain a review
area. A separate water colour would help distinguish water from bright land slopes
in a final cartographic map.

Files are under `results/blowering-style-study/`; the portable config is
`pipeline/projects/01-shaded-relief/01.3-blowering-reservoir/config.toml`. The study
does not replace the original QGIS layers or the water-fill provenance mask.

### Reproducing and reviewing all four studies

The combined four-page review PDF is
`01.1-batlow/results/shaded-relief-style-studies.pdf`, relative to the shaded-relief
working root. Pages are Batlow 2 m, Batlow 1 m, Lobs Hole and Blowering; each states
its scale. **Print A3 landscape at 100% / actual size**, with fit-to-page disabled.

Each new study directory contains `comparison.pdf`, `comparison.webp`, A/B/C PNG and
georeferenced TIFF panels, `comparison.qpt`, separate `detailed.blend`,
`generalised.blend` and `directional.blend` scenes, lighting passes, settings and
audit records. The new detailed baselines have **4,000,000 vertices / 3,996,001 quads**;
the generalised meshes have **1,002,001 vertices / 1,000,000 quads**.

Shared portable scripts under `pipeline/projects/01-shaded-relief/` are
`prepare_model_export.py`, `validate_style_study.py`, `validate_blender_study.py` and
`combine_style_studies.py`. The reusable preparation, rendering and assembly scripts
remain in `01.1-batlow/` and now accept the other configurations and study directory names.
To reproduce a new study:

1. In QGIS Python, call `prepare_model_export(working_directory, config_text)` and
   `prepare_style_study(working_directory, config_text)` with its config.
2. Run `render_style_study.py` in background Blender, passing `WORKDIR STUDY_NAME`
   after `--`.
3. In QGIS, call `assemble_style_study(working_directory, study_name)` and
   `validate_style_study(working_directory, study_name)`.
4. Run `validate_blender_study.py` in background Blender with the same arguments
   to reopen and verify the three saved scenes.

All three new exports were independently checked for missing cells. All variants have
matching CRS, extent and pixel dimensions; their A3 PDFs have normalised page and panel
sizes. All nine Blender scenes were reopened to verify geometry, camera scale, metre
units, origin and exaggeration. Source checksums remained unchanged. The original QGIS
projects were read without replacing the user's open project; the standalone study
layouts are saved as templates rather than added to those projects.

**Next:** refine treatment C's ridge and valley definition at print size, choose a
distinct water tone for the reservoir maps, and apply the preferred treatment to the
full map extents. The crop studies establish the comparison; full cartographic print
maps for the other three models remain to be produced.

## Data and licences

| Demonstration            | Dataset                                                                         | Source                                                       | Licence                                      |
| ------------------------ | ------------------------------------------------------------------------------- | ------------------------------------------------------------ | -------------------------------------------- |
| 01.1 Batlow              | Tumut 2013 / Yarrangobilly 2013, 1 m; Tumut 2017 / Yarrangobilly 2018, 2 m DEMs | Supplied NSW Spatial Services tiles and metadata             | Confirm supplied licence before publication  |
| 01.2 Lobs Hole           | Yarrangobilly 2018, 2 m DEM                                                     | Supplied NSW Spatial Services tiles and metadata             | Confirm supplied licence before publication  |
| 01.3 Blowering Reservoir | Tumut 2017, 2 m DEM; three GA 1-second comparison DEMs                          | Supplied NSW Spatial Services and Geoscience Australia files | Confirm supplied licences before publication |

## Notes

_Build log, settings that mattered, and any AI-assisted steps._
