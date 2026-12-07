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
hillshade are loaded from the shared `sources/elevation/` directories; Blender renders
are still planned.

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

Blender demonstration results are **planned**. The three shaded-relief QGIS projects
now contain elevation data and hillshade; AOI selection and Blender exports remain. See the
[catalogue](apps/docs/src/routes/projects/+page.md).
