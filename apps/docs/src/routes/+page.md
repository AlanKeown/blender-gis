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
> Project **01 Shaded relief is in progress**: Batlow's 2 m A2 baseline map and
> three-way style studies for both Batlow models, Lobs Hole and Blowering Reservoir
> are complete. The [project results](/projects/01-shaded-relief/) include previews,
> output locations and reproducible settings. Refining the hand-drawn style and
> producing the remaining full-map prints are next. Other projects remain planned.

## Where to start

- **[Guide](/guide/)**: What Blender adds to a GIS workflow, the toolchain, and the coordinate rules that keep everything aligned.

- **[Setup](/setup/)**: Windows 11 for Blender, QGIS and ArcGIS Pro; Ubuntu on WSL2 for the open-source pipeline; VS Code and Git across both.

- **[Projects](/projects/)**: Twenty projects, from shaded relief and 3D-printed terrain to LiDAR, flood animation, headless batch rendering and AI-driven pipelines.

- **[Research validation](/reference/research-validation/)**: A claim-by-claim check of the original research notes, with corrections as at November 2026.

## Results gallery

| Project                                                 | Status                                           | Preview                                     |
| ------------------------------------------------------- | ------------------------------------------------ | ------------------------------------------- |
| [01 Shaded relief](/projects/01-shaded-relief/)         | In progress — A2 baseline and four style studies | [View results](/projects/01-shaded-relief/) |
| [02 Terrain diorama](/projects/02-terrain-diorama/)     | Planned                                          | —                                           |
| [05 OSM city](/projects/05-osm-city/)                   | Planned                                          | —                                           |
| [09 Flood inundation](/projects/09-flood-inundation/)   | Planned                                          | —                                           |
| [13 Route fly-through](/projects/13-route-flythrough/)  | Planned                                          | —                                           |
| [14 LiDAR point cloud](/projects/14-lidar-point-cloud/) | Planned                                          | —                                           |

Project 01's A3 comparison sheets are available as a four-page review PDF in the
external working directory; see its project page for paths and print scales.
