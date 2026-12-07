---
title: Blender for GIS
---

A showcase of what Blender can usefully do with geospatial data, and of how to build a
reproducible Windows + WSL2 environment to do it.

Blender is not a GIS. It has no attribute table, no topology rules and, out of the box, no
coordinate reference system. What it does have is physically based rendering, real cameras
and lights, displacement, Geometry Nodes, simulation, animation and a complete Python API.
The work here pairs a proper GIS (QGIS first, ArcGIS Pro optionally) for preparing and
checking data with Blender for geometry, light, motion and output.

> **Status**
>
> Project **01 Shaded relief is complete**. The user accepted all four full-map
> outputs on **7 December 2026**; source licence evidence and attribution are recorded.
> The [results](/projects/01-shaded-relief/) include maps, print PDFs, editable projects
> and source-specific publication notes. Other projects remain planned.

## Where to start

- **[Guide](/guide/)**: What Blender adds to a GIS workflow, the toolchain, and the coordinate rules that keep everything aligned.

- **[Setup](/setup/)**: Windows 11 for Blender, QGIS and ArcGIS Pro; Ubuntu on WSL2 for the open-source pipeline; VS Code and Git across both.

- **[Projects](/projects/)**: Twenty projects, from shaded relief and 3D-printed terrain to LiDAR, flood animation, headless batch rendering and AI-driven pipelines.

- **[Research validation](/reference/research-validation/)**: A claim-by-claim check of the original research notes, with corrections as at November 2026.

## Results gallery

| Project                                                 | Status                              | Preview                                     |
| ------------------------------------------------------- | ----------------------------------- | ------------------------------------------- |
| [01 Shaded relief](/projects/01-shaded-relief/)         | Complete — reviewed 7 December 2026 | [View results](/projects/01-shaded-relief/) |
| [02 Terrain diorama](/projects/02-terrain-diorama/)     | Planned                             | —                                           |
| [05 OSM city](/projects/05-osm-city/)                   | Planned                             | —                                           |
| [09 Flood inundation](/projects/09-flood-inundation/)   | Planned                             | —                                           |
| [13 Route fly-through](/projects/13-route-flythrough/)  | Planned                             | —                                           |
| [14 LiDAR point cloud](/projects/14-lidar-point-cloud/) | Planned                             | —                                           |

Project 01's full-map review PDF contains three A2 pages and one A1 page, printed at
100% / actual size. The earlier A3 style comparisons remain available separately.
See its project page for paths, scales and inferred-water limitations.
