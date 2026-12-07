# blender-gis

A showcase of what Blender can usefully do with geospatial data: 20 documented
projects, a reproducible Windows 11 + Ubuntu-on-WSL2 environment, and a
documentation site that will hold each project's results.

**Approach:** QGIS first (ArcGIS Pro optional) for preparing and checking data; Blender
5.2 LTS for geometry, light, motion and output; everything scriptable and config-driven.

## Read the guide

The guide is the SveltePress site in [`apps/docs/`](apps/docs/src/routes/+page.md):

| Start here                                                                         |                                                                   |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| [What can be achieved](apps/docs/src/routes/guide/capabilities/+page.md)           | The capability map, including what Blender does badly             |
| [Toolchain](apps/docs/src/routes/guide/toolchain/+page.md)                         | Add-ons, apps and MCP servers, with their status in November 2026 |
| [Conventions](apps/docs/src/routes/guide/conventions/+page.md)                     | CRS, local origin, vertical datum, hand-off formats               |
| [Setup](apps/docs/src/routes/setup/+page.md)                                       | Windows host, WSL2, VS Code, repository, AI/MCP, ArcGIS Pro       |
| [Project catalogue](apps/docs/src/routes/projects/+page.md)                        | The 20 projects and a suggested build order                       |
| [Research validation](apps/docs/src/routes/reference/research-validation/+page.md) | Claim-by-claim check of `research.txt`                            |
| [Decision records](apps/docs/src/routes/decisions/+page.md)                        | Why the environment and repository are set up as they are         |

## Shaded-relief demonstrations

[01 Shaded-relief map](apps/docs/src/routes/projects/01-shaded-relief/+page.md) includes
three demonstrations with working directories under
`C:\Projects\GISData\blender-gis\01-shaded-relief`:

- **01.1 Batlow:** `01.1-batlow`
- **01.2 Lobs Hole:** `01.2-lobs-hole`
- **01.3 Blowering Reservoir:** `01.3-blowering-reservoir`

These data and working files live outside the Git repository. The project page records
the full Windows and WSL paths. Each directory now contains a QGIS project named
after the directory, using **GDA2020 / MGA zone 55 (EPSG:7855)**. Elevation mosaics and
hillshade are loaded from the shared `sources/elevation/` directories. Batlow's first
Blender preview and A2 print map are complete: a 10 km orthographic relief rendered from
the 2 m DEM, with a 40 cm map frame at 1:25,000. The print scene uses 4 m geometry and
2 m residual surface shading.

Three-way crop studies now compare detailed relief, generalisation and cartographic
shading for **both Batlow models, Lobs Hole and Blowering**. Their A3 comparison sheets
are combined in Batlow's `results/shaded-relief-style-studies.pdf`. The existing A2 map
is retained as the technical baseline.

**Full-map cartographic refinements are now rendered for all four models.** They use
finer ridge definition, soft shadow tones, aerial perspective and distinct water colour.
The combined print PDF is Batlow's `results/cartographic-full-maps.pdf`: three A2 pages
and one A1 page for Lobs Hole's full 12 km extent. Batlow 1 m is 1:12,500; the other
full maps are 1:25,000. Print at **100% / actual size**, choosing paper by PDF page size.
Independent editable QGIS projects and packed Blender scenes accompany each map.

Print the comparison PDF on **A3 landscape at 100% / actual size**. Batlow 1 m uses
**1:12,500**; the other studies use **1:25,000**. The project page includes previews,
model extents, output paths, validation results and reproduction instructions.

## Run the docs site locally

In WSL, with nvm installed:

```bash
git clone --recurse-submodules https://github.com/AlanKeown/blender-gis.git
cd blender-gis
nvm install          # reads .nvmrc
corepack enable pnpm # pnpm version comes from package.json
pnpm install
pnpm dev:docs
```

In an existing clone, run `git submodule update --init` first.

## Status

Project 01 is **complete**. The user accepted the full-map visual and print review on
**7 December 2026**. Source-specific licence evidence and print attribution are recorded:
the rendered NSW DEMs use **CC BY 3.0 Australia**, while GA's general website policy
is recorded separately for its comparison data. See the project page for the supplied
notices and the extraction dates recorded from the source TIFF Modified properties.
The three shaded-relief QGIS projects
contain elevation data and hillshade. Batlow's 10 km / 2 m DEM export, Blender scene,
preview and A2 print map are complete. All four models now have reprojected DEM exports
and three-way Blender crop studies, plus full-map colour masters and scaled print PDFs.
Source hashes, extents, lighting, packed scenes and physical print scales were verified.
See the
[catalogue](apps/docs/src/routes/projects/+page.md).
